"""Compile SignVoice against Android, then exercise its callbacks with a desktop TTS double."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[2]/'unity'
SOURCE = UNITY/'Assets/Plugins/Android/SignVoice.java'
VERSION = (UNITY/'ProjectSettings/ProjectVersion.txt').read_text().splitlines()[0].split()[1]
ANDROID = Path('C:/Program Files/Unity/Hub/Editor')/VERSION/'Editor/Data/PlaybackEngines/AndroidPlayer'
JDK = ANDROID/'OpenJDK/bin'
SDK = ANDROID/'SDK'
API = SDK/'platforms/android-36/android.jar'


def compile_and_run(path):
    run([JDK/'javac','-encoding','UTF-8','-cp',API,'-d',path,SOURCE],check=True)
    run([JDK/'java','-cp',SDK/'build-tools/36.0.0/lib/d8.jar','com.android.tools.r8.D8',
         '--min-api','28','--lib',API,'--output',path,*path.rglob('SignVoice*.class')],check=True)
    assert (path/'classes.dex').read_bytes().startswith(b'dex\n')
    assert 'android.intent.action.TTS_SERVICE' in (SOURCE.parent/'AndroidManifest.xml').read_text('utf8')

    def stub(api,body):
        package,name = api.rsplit('.',1)
        (path/f'{name}.java').write_text(f'package {package}; import java.util.*; public class {name} {{ {body} }}','utf8')

    stub('android.content.Context','')
    stub('android.app.Activity','public android.content.Context getApplicationContext(){return new android.content.Context();}')
    stub('android.os.Looper','public static Looper getMainLooper() {return new Looper();}')
    stub('android.os.Handler',"""
        private static final Queue<Runnable> queue=new ArrayDeque<>();
        private static final Queue<Runnable> timers=new ArrayDeque<>();
        public Handler(Looper loop){}
        public void postDelayed(Runnable task,long ms){timers.add(task);}
        public static void timeout(){while(!timers.isEmpty())timers.remove().run();drain();}
        public boolean post(Runnable task){return queue.add(task);}
        public static void drain(){while(!queue.isEmpty())queue.remove().run();}
    """)
    stub('android.speech.tts.Voice',"""
        private final Locale locale;
        private final boolean network;
        public Voice(String tag,boolean online){locale=Locale.forLanguageTag(tag);network=online;}
        public boolean isNetworkConnectionRequired(){return network;}
        public Locale getLocale(){return locale;}
        public Set<String> features=Set.of();
        public Set<String> getFeatures(){return features;}
    """)
    stub('android.speech.tts.UtteranceProgressListener',"""
        public void onStart(String id){}
        public void onDone(String id){}
        public void onError(String id){}
        public void onError(String id,int code){}
        public void onStop(String id,boolean interrupted){}
    """)
    stub('android.speech.tts.TextToSpeech',"""
        public static final int SUCCESS=0, QUEUE_ADD=1, ERROR=-1, ERROR_NOT_INSTALLED_YET=-9;
        public static class Engine {public static final String KEY_FEATURE_NOT_INSTALLED="notInstalled";}
        public interface OnInitListener {void onInit(int status);}
        public static TextToSpeech instance;
        public static boolean missing,failCreate;
        public boolean failSpeak,failStop,failGet,failShutdown;
        public final OnInitListener init;
        public final List<String> spoken=new ArrayList<>();
        public UtteranceProgressListener listener;
        public int speech, choice, stops, shutdowns, attach;
        public Voice voice=new Voice("zh-CN",false);
        public Set<Voice> voices;
        public String current;
        public TextToSpeech(Object context,OnInitListener init){
            if(failCreate)throw new IllegalStateException();
            instance=this;this.init=init;
            if(missing)init.onInit(ERROR);
        }

        public Voice getVoice(){return voice;}
        public Set<Voice> getVoices(){if(failGet)throw new IllegalStateException();return voices;}
        public int setVoice(Voice next){
            if(next.isNetworkConnectionRequired()||next.features.contains(Engine.KEY_FEATURE_NOT_INSTALLED))
                throw new AssertionError("Network or uninstalled voice");
            voice=next;return choice;
        }
        public int setOnUtteranceProgressListener(UtteranceProgressListener l){listener=l;return attach;}
        public int speak(CharSequence text,int mode,Object args,String id){
            if(failSpeak)throw new IllegalStateException();
            if(mode!=QUEUE_ADD||voice.isNetworkConnectionRequired()||shutdowns>0)
                throw new AssertionError("Voice or lifecycle");
            spoken.add(text.toString());current=id;return speech;
        }
        public int stop(){stops++;if(failStop)throw new IllegalStateException();return SUCCESS;}
        public void shutdown(){shutdowns++;if(failShutdown)throw new IllegalStateException();}
    """)
    run([JDK/'javac','-encoding','UTF-8','-d',path,SOURCE,HERE/'VoiceCheck.java',*path.glob('*.java')],check=True)
    run([JDK/'java','-ea','-cp',path,'VoiceCheck'],check=True,timeout=20)


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        compile_and_run(Path(tmp))
