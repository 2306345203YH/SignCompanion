import android.app.Activity;
import android.os.Handler;
import android.speech.tts.TextToSpeech;
import android.speech.tts.Voice;
import com.syfanyi.signcompanion.SignVoice;
import java.util.*;

public final class VoiceCheck {
    static SignVoice voice;
    static TextToSpeech start() {
        voice = new SignVoice(new Activity());
        assert voice.status()==0;
        Handler.drain();
        return TextToSpeech.instance;
    }
    static void ready(TextToSpeech t) {
        t.init.onInit(TextToSpeech.SUCCESS);
        Handler.drain();
    }
    static void events(int... expected) {
        Handler.drain();
        for (int e : expected) {
            int value=voice.poll();
            if (value!=e) throw new AssertionError("Expected "+e+", got "+value);
        }
        assert voice.poll()==0;
    }
    static void close(TextToSpeech t) {
        voice.close();
        voice.close();
        Handler.drain();
        Handler.timeout();
        assert t.shutdowns==1 && t.stops>=1;
        events();
    }
    static void unavailable(TextToSpeech t) {
        assert voice.status()==-1 && t.spoken.isEmpty();
        events(-1);
        close(t);
    }
    static void queueAndCallbacks() {
        var t = start();
        voice.speak("好");
        voice.speak("你好");
        ready(t);
        assert voice.status()==1 && t.spoken.equals(List.of("好"));
        events();
        String first=t.current;
        t.listener.onStart(first);
        t.listener.onStart(first);
        t.listener.onDone(first);
        events(1,2);
        assert !t.current.equals(first) && t.spoken.equals(List.of("好","你好"));
        t.listener.onError(first);
        t.listener.onStop(first,true);
        t.listener.onDone(first);
        t.listener.onStart(t.current);
        events(1);
        voice.speak("取消");
        t.listener.onStop(t.current,true);
        events(-3);
        assert t.spoken.size()==2;
        voice.speak("谢谢");
        Handler.drain();
        t.listener.onStart(t.current);
        Handler.drain();
        voice.stop();
        t.listener.onDone(t.current);
        t.listener.onError(t.current);
        events();
        assert t.stops==1;
        int spoken=t.spoken.size();
        voice.speak("不应出声");
        voice.stop();
        events();
        assert t.spoken.size()==spoken;
        voice.speak("静音后恢复");
        Handler.drain();
        assert t.spoken.get(spoken).equals("静音后恢复");
        voice.speak("排队的词");
        t.listener.onDone(t.current);
        voice.stop();
        events();
        assert t.spoken.size()==spoken+1;
        t.failStop=t.failShutdown=true;
        close(t);

        t=start();
        voice.speak("取消");
        voice.stop();
        ready(t);
        assert t.spoken.isEmpty();
        close(t);
        t=start();
        voice.speak("不要播放");
        close(t);
        ready(t);
        voice.speak("已关闭");
        events();
        assert t.spoken.isEmpty();
    }
    static void offlineVoice() {
        Voice online = new Voice("zh-CN",true), english = new Voice("en-US",false);
        Voice missing = new Voice("zh-CN",false), hk = new Voice("zh-HK",false);
        missing.features=Set.of(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED);
        Voice chinese = new Voice("zh-CN",false);
        var t=start();
        t.voice=null;
        ready(t);
        unavailable(t);
        t=start();
        t.voice=online;
        t.voices=Set.of(online,english,hk,missing);
        ready(t);
        unavailable(t);
        t=start();
        t.voice=english;
        t.voices=Set.of(chinese);
        t.choice=TextToSpeech.ERROR;
        ready(t);
        unavailable(t);
        t=start();
        t.voice=new Voice("zh-TW",false);
        t.voices=new LinkedHashSet<>(List.of(english,online,missing,chinese));
        ready(t);
        voice.speak("成功");
        events();
        assert t.voice==chinese && voice.status()==1 && t.spoken.equals(List.of("成功"));
        voice.retry();
        Handler.drain();
        assert t.shutdowns==0;
        close(t);
    }
    static void recovery() {
        TextToSpeech.missing=true;
        var t=start();
        events(-1);
        assert voice.status()==-1;
        TextToSpeech.missing=false;
        voice.retry();
        voice.retry();
        events();
        assert t.shutdowns==1 && voice.status()==0;
        t=TextToSpeech.instance;
        ready(t);
        voice.speak("好");
        Handler.drain();
        t.listener.onError(t.current,TextToSpeech.ERROR_NOT_INSTALLED_YET);
        events(-1);
        voice.speak("再见");
        Handler.drain();
        assert t.shutdowns==1 && voice.status()==0;
        t=TextToSpeech.instance;
        ready(t);
        assert t.spoken.equals(List.of("再见"));
        t.listener.onError(t.current);
        events(-2);
        assert voice.status()==-2;
        close(t);

        TextToSpeech.failCreate=true;
        start();
        events(-2);
        TextToSpeech.failCreate=false;
        voice.retry();
        Handler.drain();
        close(TextToSpeech.instance);
        t=start();
        t.failGet=true;
        ready(t);
        events(-2);
        close(t);
        t=start();
        t.attach=TextToSpeech.ERROR;
        ready(t);
        events(-2);
        close(t);
        for(boolean throwsException:new boolean[]{true,false}) {
            t=start();
            ready(t);
            t.speech=TextToSpeech.ERROR;
            t.failSpeak=throwsException;
            voice.speak("试");
            events(-2);
            close(t);
        }
    }
    static void timeouts() {
        var t=start();
        Handler.timeout();
        events(-2);
        voice.retry();
        Handler.drain();
        ready(t);
        assert voice.status()==0;
        t=TextToSpeech.instance;
        ready(t);
        voice.speak("试");
        Handler.drain();
        Handler.timeout();
        events(-2);
        t.listener.onDone(t.current);
        events();
        close(t);
    }
    public static void main(String[] args) {
        queueAndCallbacks();
        offlineVoice();
        recovery();
        timeouts();
        System.out.println("PASS SDK 36 + D8 API 28, offline Chinese only, FIFO, started/done/error/stop, "
            +"mute, retry, missing data, stale callbacks, timeouts, close");
    }
}
