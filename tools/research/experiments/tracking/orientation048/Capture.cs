using System;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.UI;
// Desktop stand-ins capture arguments sent to Android. SignCamera and SignRecognizer are compiled unchanged.
namespace UnityEngine {
    public record struct Color32(byte r,byte g,byte b,byte a);
    public class TextAsset { public byte[] bytes; }
    public class Resources {
        public static T Load<T>(string name) => (T)(object)new TextAsset{bytes=File.ReadAllBytes("SignModel.bytes")};
    }
    public class AndroidJavaClass:IDisposable {
        public AndroidJavaClass(string name){}
        public T GetStatic<T>(string s) => (T)(object)new AndroidJavaObject();
        public void Dispose(){}
    }
    public class CanvasRenderer { }
    public class GameObject {
        public RectTransform transform=new();
        public GameObject(string name,Type type){}
        public T AddComponent<T>() where T:new()=>new T();
    }
    public class Transform {public void SetParent(Transform t,bool world){}}
    public enum TextureFormat {RGBA32}
    public class Texture2D {
        public int width,height;
        public Color32[] displayed;
        public Texture2D(int w,int h,TextureFormat f,bool mip){width=w;height=h;}
        public void SetPixels32(Color32[] c)=>displayed=(Color32[])c.Clone();
        public void Apply(bool mip){}
        public static implicit operator bool(Texture2D t)=>t!=null;
    }
    public class MonoBehaviour { protected void Destroy(object obj) {} }
    public class AndroidJavaObject : IDisposable {
        public AndroidJavaObject(params object[] args){}
        public float[] hands=Array.Empty<float>(),pose=Array.Empty<float>();
        public bool closed;
        public object[] submitted;
        public T Call<T>(string method) => method switch {
            "ready" => (T)(object)true,
            "poll" => (T)(object)hands,
            "pose" => (T)(object)pose,
            _ => throw new Exception(method)
        };
        public void Call(string m,params object[] args) {
            if(m=="submit") submitted=args;
            else if(m=="close") closed=true;
            else if(m!="beginCapture") throw new Exception(m);
        }
        public void Dispose() {}
    }
    public class AndroidJavaException:Exception{}
    public class Debug {
        public static void Log(string m){}
        public static void LogException(Exception ex)=>throw ex;
    }
    public record struct WebCamDevice(string name,bool isFrontFacing);
    public class WebCamTexture {
        public static WebCamDevice[] devices={new("rear",false),new("front",true)};
        public WebCamTexture(){}
        public string name;
        public bool playing;
        public WebCamTexture(string n,int w,int h,int fps){name=n;width=32;height=32;}
        public void Play(){playing=didUpdateThisFrame=true;}
        public int videoRotationAngle,width,height;
        public bool videoVerticallyMirrored,didUpdateThisFrame;
        public static implicit operator bool(WebCamTexture a) => a!=null;
        public void GetPixels32(Color32[] a) {
            var data=MemoryMarshal.Cast<Color32,int>(a.AsSpan());
            for(int j=0;j<data.Length;++j)data[j]=1+j;
        }
        public void Stop() {playing=false;}
    }
    public class RectTransform:Transform {
        public RectTransform parent; public T GetComponent<T>() => (T)(object)this;
        public Vector2 sizeDelta; public Quaternion localRotation;
        public Rect rect;
    }
    public record struct Rect(float x,float y,float width,float height);
    public record struct Vector2(float x,float y) {
        public static Vector2 zero=>new(0,0);
        public Vector2 normalized=>this;
        public static Vector2 operator +(Vector2 a,Vector2 b)=>new(a.x+b.x,a.y+b.y);
        public static Vector2 operator -(Vector2 a,Vector2 b)=>new(a.x-b.x,a.y-b.y);
        public static Vector2 operator *(Vector2 a,float t)=>new(a.x*t,a.y*t);
    }
    public record struct Quaternion(float z) { public static Quaternion Euler(float x,float y,float z)=>new Quaternion(z); }
    public static class Time {public static float unscaledTime;}
    public static class Mathf {
        public const float PI=MathF.PI;
        public static float Cos(float a)=>MathF.Cos(a);
        public static float Sin(float a)=>MathF.Sin(a);
        public static float Clamp01(float x)=>Math.Clamp(x,0,1);
        public static float Sqrt(float v)=> MathF.Sqrt(v);
        public static float Abs(float v)=> MathF.Abs(v);
        public static float Min(float x,float y)=> MathF.Min(x,y);
    }
}
namespace UnityEngine.Android {
    public class PermissionCallbacks {public Action<string> PermissionGranted,PermissionDenied;}
    public static class Permission {
        public static string Camera="camera";
        public static bool HasUserAuthorizedPermission(string key)=>true;
        public static void RequestUserPermission(string key,PermissionCallbacks cb)=>throw new Exception();
    }
}
namespace UnityEngine.UI {
    public class MaskableGraphic {
        public RectTransform rectTransform=new();
        public bool enabled,raycastTarget;
        public static implicit operator bool(MaskableGraphic g)=>g!=null;
        protected virtual void OnPopulateMesh(VertexHelper m){}
        public VertexHelper mesh=new();
        public void SetVerticesDirty()=>OnPopulateMesh(mesh);
    }
    public class VertexHelper {
        public int currentVertCount;
        public int triangles;
        public void Clear(){currentVertCount=triangles=0;}
        public void AddVert(Vector2 p,Color32 c,Vector2 uv)=>currentVertCount++;
        public void AddTriangle(int a,int b,int c){
            if(Math.Max(a,Math.Max(b,c))>=currentVertCount) throw new Exception("Out of bounds");
            triangles++;
        }
    }
    public class RawImage {
        public Rect uvRect; public object texture; public bool enabled;
        public RectTransform rectTransform;
        public static implicit operator bool(RawImage a) => a!=null;
    }
}
class Tests {
    static readonly BindingFlags flags=BindingFlags.Instance|BindingFlags.NonPublic;
    static T Get<T>(SignCamera cam,string name)=>(T)typeof(SignCamera).GetField(name,flags).GetValue(cam);
    static void Main() {
        Sequence();
        using var stream=new BinaryWriter(File.Create("captures.bin"));
        int cases=0;
        foreach(var (w,h) in new[]{(47,32),(33,59),(640,480)})
        foreach(var rot in new[]{0,90,180,270})
        foreach(bool flip in new[]{false,true})foreach(bool left in new[]{false,true}) {
            var cam=new SignCamera {LeftHanded=left,status=_=>{},result=(_,_,_)=>{}};
            var jni=new AndroidJavaObject();
            var tex=new WebCamTexture{width=w,height=h,videoRotationAngle=rot,videoVerticallyMirrored=flip,didUpdateThisFrame=true};
            void Set(string name,object value)=>typeof(SignCamera).GetField(name,flags).SetValue(cam,value);
            Set("tracker",jni);Set("cameraTexture",tex);Set("recognizer",new SignRecognizer());
            var rect=new RectTransform{parent=new RectTransform{rect=new Rect(0,0,310,430)}};
            cam.preview=new RawImage{enabled=true,texture=tex,rectTransform=rect};
            void Tick(float now) {
                Time.unscaledTime=now;
                typeof(SignCamera).GetMethod("Tick",flags).Invoke(cam,null);
            }
            Tick(1);
            void Check(bool hands) {
                var args=jni.submitted;
                if ((int)args[1]!=w || (int)args[2]!=h || (int)args[3]!=rot || (bool)args[4]!=flip ||
                    (bool)args[5]!=left || (bool)args[6]!=hands) throw new Exception("Unexpected camera arguments");
            }
            Check(true);
            jni.hands=new float[66];
            jni.hands[0]=1;
            jni.hands[3]=.18f;
            jni.hands[4]=.62f;
            Tick(1.1f);
            var drawn=Get<HandSkeleton>(cam,"skeleton");
            var pos=((Vector2[])typeof(HandSkeleton).GetField("points",flags).GetValue(drawn))[0];
            var size=drawn.rectTransform.sizeDelta;
            if(!drawn.enabled || drawn.mesh.triangles!=420 ||
                Math.Abs(pos.x/size.x - (left?.32f:-.32f))>1e-6 || Math.Abs(pos.y/size.y+.12f)>1e-6)
                throw new Exception("Projected wrist");
            if(!MemoryMarshal.AsBytes(((Texture2D)cam.preview.texture).displayed.AsSpan())
                .SequenceEqual(MemoryMarshal.AsBytes(((int[])jni.submitted[0]).AsSpan()))) throw new Exception("Preview");
            jni.hands=new float[1];
            Tick(1.2f);
            if(drawn.enabled || cam.DetectedHands!=0) throw new Exception("Stale skeleton");
            Check(true);
            var aspect=(float)typeof(SignCamera).GetField("aspect",flags).GetValue(cam);
            int W=rot%180==0?w:h, H=rot%180==0?h:w;
            if(Math.Abs(aspect-(float)W/H)>1e-6)throw new Exception("aspect");
            float displayWidth=rot%180==0?rect.sizeDelta.x:rect.sizeDelta.y;
            float displayHeight=rot%180==0?rect.sizeDelta.y:rect.sizeDelta.x;
            if (displayWidth>310.001||displayHeight>430.001|| Math.Abs(displayWidth/displayHeight-aspect)>1e-6)throw new Exception("preview fit");
            var uv=cam.preview.uvRect;
            stream.Write(w);stream.Write(h);stream.Write(rot);stream.Write(flip);stream.Write(left);
            stream.Write(rect.localRotation.z);
            stream.Write(uv.x);stream.Write(uv.y);stream.Write(uv.width);stream.Write(uv.height);
            stream.Write(MemoryMarshal.AsBytes(((int[])jni.submitted[0]).AsSpan()));
            ++cases;
        }
        Console.WriteLine($"captured {cases} preview + recognition cases");
    }
    static void Sequence() {
        var reports=new System.Collections.Generic.List<string>();
        var candidates=new System.Collections.Generic.List<string>();
        var cam=new SignCamera { status=_=>{},result=(id,_,_)=>{if(id!=null)reports.Add(id);},
            compare=_=>{},suggest=candidates.Add,partialWord=_=>{},partialGreeting=_=>{} };
        cam.preview=new RawImage{rectTransform=new RectTransform{parent=new RectTransform{rect=new Rect(0,0,310,430)}}};
        void Check(bool condition,string message){if (!condition) throw new Exception(message);}
        float interval=.1f;
        void Frame(float[] hands,float[] pose) {
            var tracker=Get<AndroidJavaObject>(cam,"tracker");
            tracker.pose=pose;tracker.hands=hands;
            Time.unscaledTime+=interval;
            typeof(SignCamera).GetMethod("Tick",flags).Invoke(cam,null);
        }
        var empty=Array.Empty<float>();
        var both=new float[131];
        both[0]=2; both[3]=.26f; both[68]=.74f;
        both[4]=both[69]=.4f;
        var one=new float[66];one[0]=1;
        var none=new float[1];
        var torso=new float[132];
        torso[44]=.65f;torso[48]=.35f;torso[45]=torso[49]=.4f;
        torso[47]=torso[51]=1;
        torso[60]=.74f;torso[64]=.26f;
        torso[61]=torso[65]=.4f;
        var relaxed=(float[])torso.Clone();
        relaxed[61]=relaxed[65]=.86f;
        void Calibrate() {
            Frame(empty,empty);
            for(int i=0;i<4;i++)Frame(both,empty);
            Check(!cam.HandsReady,"Missing shoulders");
            for(int i=0;i<4;i++)Frame(one,torso);
            cam.Capture();
            Check(!cam.HandsReady&&!cam.Recording,"One hand can't calibrate");
            var wrong=(float[])both.Clone();
            wrong[68]=.37f;
            for(int i=0;i<4;i++)Frame(wrong,torso);
            Check(!cam.HandsReady,"Both hands near the same wrist");
            wrong[3]=.26f;wrong[68]=.74f;wrong[4]=wrong[69]=.86f;
            for(int i=0;i<4;i++)Frame(wrong,relaxed);
            Check(!cam.HandsReady,"Hands not raised");
            var reversed=(float[])both.Clone();
            reversed[3]=.74f;reversed[68]=.26f;
            Frame(both,torso);Frame(reversed,torso);
            Check(!cam.HandsReady,"Premature calibration");
            Frame(both,torso);
            Check(cam.HandsReady&&cam.DetectedHands==2,"Hands not ready");
            Check(Get<HandSkeleton>(cam,"skeleton").mesh.triangles==840,"Two-hand mesh");
            Frame(both,torso);Frame(both,torso);
            Check(!cam.Recording,"Calibration cannot be a sign");
            Frame(none,relaxed);
        }
        cam.Open();
        Calibrate();
        var front=Get<WebCamTexture>(cam,"cameraTexture");
        var old=Get<AndroidJavaObject>(cam,"tracker");
        Check(front.name=="front"&&cam.FrontFacing&&cam.CanSwitchCamera,"Front camera expected");
        Frame(one,torso);
        Check(cam.Recording,"No automatic start");
        // A result still in flight after a frozen frame must not reappear or finish a word.
        interval=1.2f;
        Frame(both,torso);
        Check(!cam.HandsReady && !cam.Recording && cam.DetectedHands==0 &&
              !Get<HandSkeleton>(cam,"skeleton").enabled,"Stale frame after stalled preview");
        interval=.1f;
        Calibrate();
        Frame(one,torso);
        cam.SwitchCamera();
        var rear=Get<WebCamTexture>(cam,"cameraTexture");
        Check(!cam.HandsReady&&!cam.Recording&&!cam.FrontFacing&&rear.name=="rear"&&rear.playing&&
              !front.playing&&old.closed&&!cam.preview.enabled,"Incomplete switch");
        Calibrate();
        cam.Capture();
        Check(!cam.HandsReady && !cam.Recording,"Manual reset");
        Calibrate();
        if (File.Exists("words.bin")) {
            using var reader=new BinaryReader(File.OpenRead("words.bin"));
            using var output=new StreamWriter("results.txt");
            while(reader.BaseStream.Position<reader.BaseStream.Length) {
                reports.Clear();
                candidates.Clear();
                interval=reader.ReadSingle();
                int count=reader.ReadInt32();
                for(int i=0;i<count;i++) {
                    float[] row=new float[262];
                    for(int j=0;j<row.Length;j++)row[j]=reader.ReadSingle();
                    int n=row[1]==0?0:row[66]==0?1:2;
                    var hand=new float[1+65*n];hand[0]=n;
                    Array.Copy(row,0,hand,1,65*n);
                    Frame(hand,row[130..]);
                }
                for(int i=0;i<8;i++)Frame(none,relaxed);
                output.WriteLine(string.Join(' ',reports)+"|"+string.Join(' ',candidates));
            }
        }
        interval=.1f;
        for(int i=0;i<13;i++)Frame(none,empty);
        Check(!cam.HandsReady&&!cam.Recording,"Person lost");
        cam.SwitchCamera();
        Calibrate();
        Check(cam.FrontFacing&&!rear.playing,"Back to front failed");
        typeof(SignCamera).GetMethod("OnApplicationPause",flags).Invoke(cam,new object[]{true});
        Check(!cam.Ready&&!cam.HandsReady&&!cam.preview.enabled&&!Get<HandSkeleton>(cam,"skeleton").enabled,"Pause");
        WebCamTexture.devices=new[]{new WebCamDevice("only",false)};
        cam.Open();
        Calibrate();
        Check(!cam.FrontFacing&&!cam.CanSwitchCamera,"Single camera");
        cam.Close();
        Console.WriteLine("PASS calibration, active camera switch, manual retry, person lost, pause, single camera");
    }
}
