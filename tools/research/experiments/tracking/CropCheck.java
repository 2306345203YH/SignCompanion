package com.syfanyi.signcompanion;

import com.google.mediapipe.framework.image.ByteBufferExtractor;
import com.google.mediapipe.framework.image.ByteBufferImageBuilder;
import com.google.mediapipe.framework.image.MPImage;
import java.io.*;
import java.nio.*;

// Binary desktop driver over the actual Java camera helpers and MediaPipe image containers.
final class CropCheck {
    public static void main(String[] args) throws IOException, NoSuchMethodException {
        HandTracker.class.getMethod("submit", int[].class, int.class, int.class, int.class,
            boolean.class, boolean.class, boolean.class);
        var input = new DataInputStream(new BufferedInputStream(System.in));
        var out = new DataOutputStream(new BufferedOutputStream(System.out));
        var crop = new HandTracker.HandCrop();
        if (crop.locate(new float[0], 640, 480)) throw new AssertionError("Missing person");
        for (int cases = input.readInt(); cases > 0; cases--) {
            int w = input.readInt(), h = input.readInt(), rot = input.readInt();
            boolean flip = input.readBoolean(), mirror = input.readBoolean();
            float[] pose = new float[132];
            for (int i = 0; i < pose.length; i++) pose[i] = input.readFloat();
            int[] raw = new int[w*h], upright = new int[w*h];
            ByteBuffer.wrap(input.readNBytes(w*h*4)).order(ByteOrder.LITTLE_ENDIAN).asIntBuffer().get(raw);
            HandTracker.orient(raw, upright, w, h, rot, flip, mirror);
            boolean swap = rot == 90 || rot == 270;
            if (!crop.locate(pose, swap ? h : w, swap ? w : h)) {
                out.writeInt(0);
                continue;
            }
            int bytes = crop.size * crop.size * 4;
            out.writeInt(crop.size);
            var view = crop.copy(upright);
            try (var image = new ByteBufferImageBuilder(view, crop.size, crop.size, MPImage.IMAGE_FORMAT_RGBA).build()) {
                var buf = ByteBufferExtractor.extract(image);
                if (!buf.isDirect() || buf.capacity()!=bytes || buf.remaining()!=bytes || buf.position()!=0)
                    throw new AssertionError("Wrong image buffer");
                byte[] data = new byte[bytes];
                buf.get(data);
                out.write(data);
            }
            float[] restored = new float[63];
            for (int i=0; i<restored.length; i+=3)
                crop.restore(restored, i, input.readFloat(),input.readFloat(),input.readFloat());
            for (float x : restored) out.writeFloat(x);
        }
        out.flush();
    }
}
