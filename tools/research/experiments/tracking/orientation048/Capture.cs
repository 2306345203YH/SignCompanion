using System;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.UI;
// Desktop stand-ins capture arguments sent to Android. SignCamera and SignRecognizer are compiled unchanged.
namespace UnityEngine {
    public struct Color32 {public byte r,g,b,a; }
    public class MonoBehaviour { protected void Destroy(object obj) {} }
    public class AndroidJavaObject : IDisposable {
        public object[] submitted;
        public T Call<T>(string method) => method switch {
            "ready" => (T)(object)true,
            "poll" => (T)(object)Array.Empty<float>(),
            _ => throw new Exception(method)
        };
        public void Call(string m,params object[] args) {
            if(m=="submit") submitted=args;
            else if(m!="beginCapture"&&m!="close") throw new Exception(m);
        }
        public void Dispose() {}
    }
    public class AndroidJavaException:Exception{}
    public class Debug {
        public static void Log(string m){}
        public static void LogException(Exception ex)=>throw ex;
    }
    public class WebCamTexture {
        public int videoRotationAngle,width,height;
        public bool videoVerticallyMirrored,didUpdateThisFrame;
        public static implicit operator bool(WebCamTexture a) => a!=null;
        public void GetPixels32(Color32[] a) {
            var data=MemoryMarshal.Cast<Color32,int>(a.AsSpan());
            for(int j=0;j<data.Length;++j)data[j]=1+j;
        }
        public void Stop() {}
    }
    public class RectTransform {
        public RectTransform parent; public T GetComponent<T>() => (T)(object)this;
        public Vector2 sizeDelta; public Quaternion localRotation;
        public Rect rect;
    }
    public record struct Rect(float x,float y,float width,float height);
    public record struct Vector2(float x,float y);
    public record struct Quaternion(float z) { public static Quaternion Euler(float x,float y,float z)=>new Quaternion(z); }
    public static class Time {public static float unscaledTime;}
    public static class Mathf {
        public static int CeilToInt(float v)=>(int)MathF.Ceiling(v);
        public static float Sqrt(float v)=> MathF.Sqrt(v);
        public static float Abs(float v)=> MathF.Abs(v);
        public static float Min(float x,float y)=> MathF.Min(x,y);
    }
}
namespace UnityEngine.UI {
    public class RawImage {
        public Rect uvRect; public object texture; public bool enabled;
        public RectTransform rectTransform;
        public static implicit operator bool(RawImage a) => a!=null;
    }
}
class Tests {
    static readonly BindingFlags flags=BindingFlags.Instance|BindingFlags.NonPublic;
    static void Main() {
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
            Check(false);
            cam.Capture();
            Tick(1.1f);
            Tick(1.95f);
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
}
