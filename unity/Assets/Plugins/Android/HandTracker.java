// Adapted from the Google MediaPipe HandLandmarkerHelper and PoseLandmarkerHelper examples.
// Copyright 2023 The TensorFlow Authors. Licensed under Apache-2.0.
// https://github.com/google-ai-edge/mediapipe-samples/tree/main/examples/hand_landmarker/android
// Unity supplies RGBA frames. Process one at a time and return normalized landmarks via JNI.
package com.syfanyi.signcompanion;

import android.app.Activity;
import android.content.Context;
import android.os.SystemClock;
import com.google.mediapipe.framework.image.ByteBufferImageBuilder;
import com.google.mediapipe.framework.image.MPImage;
import com.google.mediapipe.tasks.core.BaseOptions;
import com.google.mediapipe.tasks.vision.core.RunningMode;
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarker;
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarkerResult;
import com.google.mediapipe.tasks.vision.poselandmarker.PoseLandmarker;
import com.google.mediapipe.tasks.vision.poselandmarker.PoseLandmarkerResult;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class HandTracker {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Context context;
    private CompletableFuture<Void> initialization;
    private HandLandmarker hands;
    private PoseLandmarker body;
    private CompletableFuture<float[][]> pending;
    private float[] lastPose;
    private ByteBuffer buffer;
    private final HandCrop crop = new HandCrop();
    private int[] oriented;
    private long lastTimestamp;

    public HandTracker(Activity activity) {
        context = activity.getApplicationContext();
        initialization = CompletableFuture.runAsync(() -> {
            var options = HandLandmarker.HandLandmarkerOptions.builder()
                .setBaseOptions(BaseOptions.builder().setModelAssetPath("hand_landmarker.task").build())
                .setRunningMode(RunningMode.IMAGE)
                .setNumHands(2)
                .setMinHandDetectionConfidence(.30f)
                .setMinHandPresenceConfidence(.30f)
                .build();
            hands = HandLandmarker.createFromOptions(context, options);
            createPose();
        }, worker);
    }

    private void createPose() {
        var options = PoseLandmarker.PoseLandmarkerOptions.builder()
            .setBaseOptions(BaseOptions.builder().setModelAssetPath("pose_landmarker_lite.task").build())
            .setRunningMode(RunningMode.VIDEO)
            .setNumPoses(1)
            .build();
        body = PoseLandmarker.createFromOptions(context, options);
    }

    // VIDEO mode keeps tracking history. Queue a manual reset behind the prior frame.
    public void beginCapture() {
        if (worker.isShutdown() || !initialization.isDone())
            throw new IllegalStateException("Tracker is not initialized");
        initialization.join();
        initialization = CompletableFuture.runAsync(() -> {
            body.close();
            body = null;
            createPose();
        }, worker);
    }

    // Called on Unity's main thread. Surface worker errors through JNI, never as "no hand".
    public boolean ready() {
        if (worker.isShutdown() || !initialization.isDone()) return false;
        initialization.join();
        return pending == null;
    }

    public void submit(int[] rgba, int width, int height, int rotation, boolean verticallyMirrored,
                       boolean mirrorX, boolean trackHands) {
        if (!ready()) throw new IllegalStateException("Hand tracker is not ready");
        if (width <= 0 || height <= 0 || rgba.length != width * height)
            throw new IllegalArgumentException("Invalid camera dimensions");
        long timestamp = Math.max(SystemClock.uptimeMillis(), lastTimestamp + 1);
        lastTimestamp = timestamp;
        pending = CompletableFuture.supplyAsync(() -> {
            if (buffer == null || oriented.length != rgba.length) {
                buffer = ByteBuffer.allocateDirect(rgba.length * 4).order(ByteOrder.LITTLE_ENDIAN);
                oriented = new int[rgba.length];
            }
            orient(rgba, oriented, width, height, rotation, verticallyMirrored, mirrorX);
            buffer.asIntBuffer().put(oriented);
            boolean swap = rotation == 90 || rotation == 270;
            int w = swap ? height : width, h = swap ? width : height;
            float[] pose;
            try (MPImage image = new ByteBufferImageBuilder(buffer, w, h, MPImage.IMAGE_FORMAT_RGBA).build()) {
                pose = packPose(body.detectForVideo(image, timestamp));
                if (!trackHands || Math.min(w,h) < 32) return new float[][] { new float[1], pose };
                // A person may show only their hands while positioning the phone.
                // Draw them over the preview. Recognition still needs both shoulders.
                if (!crop.locate(pose, w, h))
                    return new float[][] { pack(hands.detect(image), null), pose };
            }
            try (MPImage image = new ByteBufferImageBuilder(crop.copy(oriented), crop.size, crop.size,
                    MPImage.IMAGE_FORMAT_RGBA).build()) {
                return new float[][] { pack(hands.detect(image), crop), pose };
            }
        }, worker);
    }

    // Unity pixels start at bottom left. Correct the vertical flip in sensor coordinates
    // before the clockwise rotation. Apply any selfie reflection in upright coordinates.
    static void orient(int[] src, int[] dst, int width, int height, int rotation,
                       boolean verticallyMirrored, boolean mirrorX) {
        int outWidth = rotation == 90 || rotation == 270 ? height : width;
        int sign = mirrorX ? -1 : 1;
        for (int row = 0; row < height; row++) {
            int y = verticallyMirrored ? row : height - 1 - row;
            int start, step;
            switch (rotation) {
                case 0:   start = y * width; step = sign; break;
                case 90:  start = mirrorX ? y : height - 1 - y; step = height; break;
                case 180: start = (height - 1 - y) * width; step = -sign; break;
                case 270: start = (width - 1) * height + (mirrorX ? height - 1 - y : y);
                          step = -height; break;
                default: throw new IllegalArgumentException("Invalid camera rotation");
            }
            if (step == -1) start += outWidth - 1;
            int end = (row + 1) * width;
            for (int i = row * width; i < end; i++, start += step) dst[start] = src[i];
        }
    }

    // Match tools/research/extract_hands.py in upright pixel coordinates.
    static final class HandCrop {
        int x, y, size, width, height;
        ByteBuffer pixels;

        boolean locate(float[] pose, int width, int height) {
            if (pose.length == 0 || pose[47] < .5f || pose[51] < .5f) return false;
            this.width = width;
            this.height = height;
            double lx = (double)pose[44]*width, ly = (double)pose[45]*height;
            double rx = (double)pose[48]*width, ry = (double)pose[49]*height;
            int side = (int)(3.25 * Math.hypot(lx-rx, ly-ry) + .5);
            size = Math.min(Math.min(width, height), side);
            if (size < 32) return false;
            x = Math.max(0, Math.min(width-size, (int)((lx+rx-size)*.5 + .5)));
            y = Math.max(0, Math.min(height-size, (int)((ly+ry-size)*.5 + .5)));
            return true;
        }

        ByteBuffer copy(int[] full) {
            int bytes = size * size * 4;
            if (pixels == null || pixels.capacity() < bytes)
                pixels = ByteBuffer.allocateDirect(Math.min(width, height) * Math.min(width, height) * 4);
            // MediaPipe checks capacity as well as remaining bytes, so limit then slice.
            pixels.limit(bytes);
            var image = pixels.slice().order(ByteOrder.LITTLE_ENDIAN);
            var out = image.asIntBuffer();
            for (int i = 0; i < size; i++) out.put(full, (y+i)*width+x, size);
            return image;
        }

        void restore(float[] dst, int offset, float px, float py, float pz) {
            dst[offset] = (float)(((double)px*size+x)/width);
            dst[offset+1] = (float)(((double)py*size+y)/height);
            dst[offset+2] = (float)((double)pz*size/width);
        }
    }

    // [count, (raw side 0=Left/1=Right, side score, 21 xyz triples) per hand].
    // The score concerns handedness, not recognition of a sign.
    private static float[] pack(HandLandmarkerResult result, HandCrop crop) {
        int count = result.landmarks().size();
        float[] frame = new float[1 + count * 65];
        frame[0] = count;
        int p = 1;
        for (int i = 0; i < count; i++) {
            var side = result.handedness().get(i).get(0);
            frame[p++] = switch (side.categoryName()) {
                case "Left" -> 0f;
                case "Right" -> 1f;
                default -> throw new IllegalStateException("Unknown handedness label");
            };
            frame[p++] = side.score();
            var points = result.landmarks().get(i);
            if (points.size() != 21) throw new IllegalStateException("Unexpected landmark count");
            for (var point : points) {
                if (crop == null) {
                    frame[p] = point.x();
                    frame[p+1] = point.y();
                    frame[p+2] = point.z();
                } else crop.restore(frame, p, point.x(), point.y(), point.z());
                p += 3;
            }
        }
        return frame;
    }

    private static float[] packPose(PoseLandmarkerResult result) {
        if (result.landmarks().isEmpty()) return new float[0];
        var points = result.landmarks().get(0);
        if (points.size() != 33) throw new IllegalStateException("Unexpected pose landmark count");
        float[] frame = new float[33 * 4];
        int p = 0;
        for (var point : points) {
            frame[p++] = point.x();
            frame[p++] = point.y();
            frame[p++] = point.z();
            frame[p++] = point.visibility().orElseThrow(() -> new IllegalStateException("Missing visibility"));
        }
        return frame;
    }

    public float[] poll() {
        if (pending == null || !pending.isDone()) return new float[0];
        var complete = pending;
        pending = null;
        var frame = complete.join();
        lastPose = frame[1];
        return frame[0];
    }

    public float[] pose() {
        if (lastPose == null) throw new IllegalStateException("Call poll() until a frame is available");
        return lastPose;
    }

    public void close() {
        if (worker.isShutdown()) return;
        pending = null;
        lastPose = null;
        worker.execute(() -> {
            if (hands != null) hands.close();
            if (body != null) body.close();
            buffer = null;
            crop.pixels = null;
            oriented = null;
        });
        worker.shutdown();
    }
}
