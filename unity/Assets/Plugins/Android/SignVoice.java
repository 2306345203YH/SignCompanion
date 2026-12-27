package com.syfanyi.signcompanion;

import android.app.Activity;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;
import java.util.ArrayDeque;
import java.util.Locale;
import java.util.concurrent.ConcurrentLinkedQueue;

// Android's main thread owns the engine and its utterance queue. Unity polls only event codes.
public final class SignVoice {
    private static final int STARTED=1, DONE=2, UNAVAILABLE=-1, ERROR=-2, STOPPED=-3;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Context context;
    private final ArrayDeque<String> pending = new ArrayDeque<>();
    private final ConcurrentLinkedQueue<Integer> events = new ConcurrentLinkedQueue<>();
    private volatile int state; // 0 loading, 1 ready, -1 no installed Chinese voice, -2 engine failure
    private volatile boolean closed;
    private volatile long stopTicket;
    private long activeTicket;
    private TextToSpeech engine;
    private String current;
    private boolean started;
    private long generation, serial;

    public SignVoice(Activity activity) {
        context = activity.getApplicationContext();
        main.post(this::connect);
    }

    private void connect() {
        if (closed) return;
        state = 0;
        long ticket = ++generation;
        try {
            TextToSpeech old = engine;
            engine = null;
            if (old != null) old.shutdown();
            engine = new TextToSpeech(context, result -> main.post(() -> {
                if (!closed && generation == ticket && state == 0) initialize(result);
            }));
        } catch (RuntimeException failure) {
            fail(ERROR);
            return;
        }
        main.postDelayed(() -> {
            if (!closed && generation == ticket && state == 0) fail(ERROR);
        }, 12000);
    }

    // setLanguage can trigger an automatic voice download. Select only installed voices.
    private static int preference(Voice voice) {
        if (voice == null || voice.isNetworkConnectionRequired() ||
                voice.getFeatures().contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED)) return 0;
        Locale locale = voice.getLocale();
        String lang = locale.getLanguage(), region = locale.getCountry();
        if (!"zh".equals(lang) && !"cmn".equals(lang)) return 0;
        if ("HK".equals(region) || "MO".equals(region)) return 0;
        return "CN".equals(region) ? 3 : "Hans".equals(locale.getScript()) ? 2 : 1;
    }

    private void initialize(int result) {
        if (result != TextToSpeech.SUCCESS) { fail(UNAVAILABLE); return; }
        try {
            Voice chosen = engine.getVoice();
            var voices = engine.getVoices();
            if (voices != null)
                for (Voice option : voices)
                    if (preference(option) > preference(chosen)) chosen = option;
            if (preference(chosen) == 0 || engine.setVoice(chosen) != TextToSpeech.SUCCESS ||
                    preference(engine.getVoice()) == 0) {
                fail(UNAVAILABLE);
                return;
            }
            var listener = new UtteranceProgressListener() {
                @Override public void onStart(String id) { report(id, STARTED); }
                @Override public void onDone(String id) { report(id, DONE); }
                @Override public void onError(String id) { report(id, ERROR); }
                @Override public void onError(String id, int code) {
                    report(id, code == TextToSpeech.ERROR_NOT_INSTALLED_YET ? UNAVAILABLE : ERROR);
                }
                @Override public void onStop(String id, boolean interrupted) { report(id, STOPPED); }
            };
            if (engine.setOnUtteranceProgressListener(listener) != TextToSpeech.SUCCESS) {
                fail(ERROR);
                return;
            }
        } catch (RuntimeException failure) {
            fail(ERROR);
            return;
        }
        state = 1;
        playNext();
    }

    private void fail(int error) {
        current = null;
        pending.clear();
        state = error;
        events.add(error);
    }

    private void report(String id, int event) {
        main.post(() -> {
            if (closed || stopTicket != activeTicket || current == null || !current.equals(id)) return;
            if (event == UNAVAILABLE || event == ERROR) { fail(event); return; }
            if (event == STARTED && started) return;
            events.add(event);
            if (event == STARTED) { started = true; return; }
            current = null;
            if (event == STOPPED) pending.clear();
            else playNext();
        });
    }

    public int status() { return state; }

    public int poll() {
        Integer event = events.poll();
        return event == null ? 0 : event;
    }

    public void retry() {
        main.post(() -> { if (state < 0) connect(); });
    }

    public void speak(String text) {
        long ticket = stopTicket;
        main.post(() -> {
            if (closed || ticket != stopTicket) return;
            pending.add(text);
            if (state < 0) connect();
            else if (state == 1) playNext();
        });
    }

    private void playNext() {
        if (pending.isEmpty() || current != null || closed || activeTicket != stopTicket) return;
        String id = Long.toString(++serial);
        current = id;
        started = false;
        try {
            if (engine.speak(pending.remove(), TextToSpeech.QUEUE_ADD, null, id) != TextToSpeech.SUCCESS) {
                fail(ERROR);
                return;
            }
        } catch (RuntimeException failure) {
            fail(ERROR);
            return;
        }
        main.postDelayed(() -> { if (!closed && id.equals(current)) fail(ERROR); }, 20000);
    }

    private void cancel(boolean release) {
        long ticket = ++stopTicket;
        events.clear();
        main.post(() -> {
            activeTicket = ticket;
            pending.clear();
            current = null;
            events.clear();
            if (engine == null) return;
            try {
                if (engine.stop() == TextToSpeech.ERROR) state = ERROR;
            } catch (RuntimeException failure) {
                state = ERROR;
            }
            if (release) {
                try { engine.shutdown(); }
                catch (RuntimeException failure) { state = ERROR; }
                engine = null;
            }
        });
    }

    public void stop() { cancel(false); }

    public void close() {
        if (closed) return;
        closed = true;
        cancel(true);
    }
}
