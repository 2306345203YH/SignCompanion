package com.syfanyi.signcompanion;

import android.app.Activity;
import java.util.*;
import java.util.concurrent.*;
import java.util.function.BooleanSupplier;

// Real HandTracker executor and futures, deterministic desktop detectors.
public final class LifecycleCheck {
    static final CountDownLatch preview = new CountDownLatch(1), releasePreview = new CountDownLatch(1);
    static final CountDownLatch resetting = new CountDownLatch(1), releaseReset = new CountDownLatch(1);
    static final CountDownLatch closing = new CountDownLatch(1), releaseClose = new CountDownLatch(1);
    static final List<String> log = new ArrayList<>();
    static Thread worker;
    static int generation;
    static final RuntimeException failure = new IllegalArgumentException("detector failure");

    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    static void await(CountDownLatch latch) {
        try { check(latch.await(5, TimeUnit.SECONDS)); }
        catch (InterruptedException e) { throw new AssertionError(e); }
    }
    static void until(BooleanSupplier done) throws InterruptedException {
        long end = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while (!done.getAsBoolean()) {
            if (System.nanoTime() > end) throw new AssertionError("Timed out");
            Thread.sleep(1);
        }
    }
    public static void event(String name) {
        if (worker == null) worker = Thread.currentThread();
        check(worker == Thread.currentThread());
        log.add(name);
    }
    public static int create() {
        int id = ++generation;
        event("create" + id);
        if (id == 2) { resetting.countDown(); await(releaseReset); }
        if (id == 4) { closing.countDown(); await(releaseClose); }
        if (id == 6) throw failure;
        return id;
    }
    public static void detect(int id) {
        event("frame" + id);
        if (id == 1) { preview.countDown(); await(releasePreview); }
        if (id == 5) throw failure;
        event("done" + id);
    }
    static void submit(HandTracker tracker, boolean capture) {
        tracker.submit(new int[1], 1, 1, 0, false, false, capture);
    }
    static void result(HandTracker tracker, int id) throws InterruptedException {
        until(() -> tracker.poll().length == 1);
        check(tracker.pose()[0] == id && tracker.poll().length == 0);
    }
    static void rejected(Runnable call) {
        try { call.run(); throw new AssertionError("Unexpectedly accepted"); }
        catch (IllegalStateException expected) {}
    }
    // Shutdown is asynchronous. Compare the exact order only after the worker has exited.
    static void stopped(HandTracker tracker, String expected) throws InterruptedException {
        tracker.close();
        tracker.close();
        worker.join(5000);
        check(!worker.isAlive() && !tracker.ready());
        rejected(tracker::beginCapture);
        String events = String.join(" ", log);
        if (!expected.equals(events)) throw new AssertionError(events);
        log.clear();
        worker = null;
    }
    public static void main(String[] args) throws InterruptedException {
        var t = new HandTracker(new Activity());
        try {
            until(t::ready);
            submit(t, false);
            await(preview);
            t.beginCapture();
            check(!t.ready() && t.poll().length == 0);
            // Leave the new detector blocked while Unity drains the old preview.
            releasePreview.countDown();
            await(resetting);
            result(t, 1);
            check(!t.ready());
            rejected(() -> submit(t, true));
            rejected(t::beginCapture);
            releaseReset.countDown();
            until(t::ready);
            submit(t, true);
            check(!t.ready());
            result(t, 2);
            t.beginCapture();
            until(t::ready);
            submit(t, true);
            result(t, 3);
            t.beginCapture();
            await(closing);
            t.close();
            releaseClose.countDown();
            stopped(t, "hands create1 frame1 done1 close1 create2 frame2 done2 close2 "
                    + "create3 frame3 done3 close3 create4 release close4");
        } finally { t.close(); }

        // Failure while detecting and failure while rebuilding must both reach Unity.
        var broken = new HandTracker(new Activity());
        try {
            until(broken::ready);
            submit(broken, false);
            try { until(() -> broken.poll().length != 0); throw new AssertionError("Missing frame error"); }
            catch (CompletionException e) { check(e.getCause() == failure); }
            broken.beginCapture();
            try { until(broken::ready); throw new AssertionError("Missing reset error"); }
            catch (CompletionException e) { check(e.getCause() == failure); }
            stopped(broken, "hands create5 frame5 close5 create6 release");
        } finally { broken.close(); }
        System.out.println("PASS pending preview, pose isolation, repeated reset, "
                + "close during reset, frame and reset errors");
    }
}
