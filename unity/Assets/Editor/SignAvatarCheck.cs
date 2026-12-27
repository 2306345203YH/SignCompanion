using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Video;

[InitializeOnLoad]
public static class SignAvatarCheck
{
    const string Flag="SignAvatarCheck";
    static int stage, frame, sample;
    static double deadline;
    static readonly float[] Samples={.04f,.85f,1.9f,2.22f,2.44f,2.65f,3.81f,4.06f,4.37f};
    static readonly string[] Dates={"星期一","星期二","星期三","星期四","星期五","星期六","星期日",
        "一月","二月","三月","四月","五月","六月","七月","八月","九月","十月","十一月","十二月"};
    static readonly string Folder=Path.GetFullPath("../.work/phrase060/");

    static SignAvatarCheck()
    {
        if (SessionState.GetBool(Flag,false)) Watch();
    }

    public static void Run()
    {
        EditorSceneManager.OpenScene("Assets/Scenes/Main.unity");
        SessionState.SetBool(Flag,true);
        Watch();
        EditorApplication.EnterPlaymode();
    }

    static void Watch()
    {
        deadline=EditorApplication.timeSinceStartup+80;
        EditorApplication.update-=Check;
        EditorApplication.update+=Check;
    }

    static void Save(RenderTexture rt,string name)
    {
        var image=new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);
        var prev=RenderTexture.active;
        RenderTexture.active=rt;
        image.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);
        image.Apply();
        RenderTexture.active=prev;
        File.WriteAllBytes(Path.Combine(Folder,name+".jpg"),image.EncodeToJPG(92));
        UnityEngine.Object.Destroy(image);
    }

    static void Require(bool ok,string reason)
    {
        if (!ok) throw new InvalidOperationException(reason);
    }

    static void Click(string name) => GameObject.Find("Button "+name).GetComponent<Button>().onClick.Invoke();

    static void Check()
    {
        try
        {
            if (EditorApplication.timeSinceStartup>deadline) throw new TimeoutException("Stage "+stage);
            if (!EditorApplication.isPlaying || !GameObject.Find("Playback")) return;
            var app=UnityEngine.Object.FindAnyObjectByType<SignAppController>();
            var player=app.GetComponent<VideoPlayer>();
            var avatar=UnityEngine.Object.FindAnyObjectByType<SignAnimator>();
            if (!avatar) return;
            if (stage==0)
            {
                Directory.CreateDirectory(Folder);
                var field=GameObject.Find("Query").GetComponent<InputField>();
                field.text="你叫什么名字？";
                Click("播放");
                Click("暂停");
                Require(!player.isPlaying && avatar.Duration>5,"Input did not animate");
                Debug.Log("AVATAR duration "+avatar.Duration);
                Directory.CreateDirectory(Path.Combine(Folder,"render"));
                avatar.Seek(0);
                frame=Time.frameCount;
                stage=-1;
                return;
            }
            if (stage==-1)
            {
                if (frame==Time.frameCount && frame>0) return;
                var portrait=avatar.GetComponentInChildren<Camera>();
                portrait.Render();
                Save(portrait.targetTexture,"render/"+sample.ToString("D3"));
                deadline=EditorApplication.timeSinceStartup+30;
                if (++sample<Mathf.CeilToInt(avatar.Duration*24))
                {
                    avatar.Seek(sample/24f);
                    frame=Time.frameCount;
                    return;
                }
                avatar.Seek(Samples[0]);
                stage=1;
                return;
            }
            var camera=avatar.GetComponentInChildren<Camera>();
            var model=avatar.GetComponentInChildren<SignCharacter>();
            if (stage<=Samples.Length)
            {
                Require(avatar.Word==(stage<=2 ? 0 : stage<=6 ? 1 : 2),"Incorrect sign order");
                Require(Mathf.Abs(avatar.Clock-Samples[stage-1])<.001f,"pause failed");
                camera.Render();
                Save(camera.targetTexture,"phrase"+stage);
                if (stage>=4 && stage<=6)
                {
                    string finger=new[]{"中","薬","小"}[stage-4];
                    float gap=Vector3.Distance(model.Bone("右人指先").position,model.Bone("左"+finger+"指先").position);
                    Debug.Log("AVATAR name finger gap "+gap);
                    Require(gap<.06f,"Fingers did not meet");
                }
                if(stage<Samples.Length) avatar.Seek(Samples[stage]);
                stage++;
                return;
            }
            if(stage==Samples.Length+1)
            {
                Click("慢放");
                Require(Mathf.Abs(avatar.Clock-Samples[Samples.Length-1]-1f/24)<.001f,"Single frame step");
                Click("转视角");
                Require(avatar.Alternate,"Angle control");
                camera.Render();
                Save(camera.targetTexture,"angle");
                Click("转视角");
                app.Translate("你好");
                avatar.Seek(.88f);
                Click("暂停");
                stage++;
                return;
            }
            if(stage==Samples.Length+2)
            {
                camera.Render();
                Save(camera.targetTexture,"point");
                avatar.Seek(1.98f);
                stage++;
                return;
            }
            int date=stage-Samples.Length-3;
            if(date>=0 && date<=Dates.Length)
            {
                if (frame==Time.frameCount) return;
                camera.Render();
                Save(camera.targetTexture,date==0 ? "thumb" : "date"+date.ToString("D2"));
                if(date<Dates.Length)
                {
                    app.Translate(Dates[date]);
                    Require(!player.clip && avatar.gameObject.activeSelf,"Date unavailable "+Dates[date]);
                    avatar.Seek(1.23f);
                    Click("暂停");
                    frame=Time.frameCount;
                    stage++;
                    return;
                }
            }
            foreach (var (phrase,words) in new[]{("十一月星期日",2),("星期二谢谢",2),("周二谢谢",2),
                ("周天谢谢",2),("你好，你叫什么名字？",4),("你叫什么名字？谢谢",4)})
            {
                app.Translate(phrase);
                avatar.Seek(avatar.Duration-.65f);
                Require(!player.clip && avatar.gameObject.activeSelf && avatar.Word==words-1,"Phrase failed "+phrase);
            }
            var right=model.Bone("右手首");
            var arms=new[]{"左","右"}.Select(s=>(elbow:model.Bone(s+"ひじ"),wrist:model.Bone(s+"手首"),
                middle:model.Bone(s+"中指１"))).ToArray();
            int count=0;
            foreach(var e in app.catalog.Where(e=>e.kind!="missing"))
            {
                app.Translate(e.term);
                Require(avatar.gameObject.activeSelf && !player.clip && avatar.Duration>0,"Missing "+e.term);
                for(float t=.1f;t<avatar.Duration;t+=.1f)
                {
                    avatar.Seek(t);
                    Require(float.IsFinite(right.position.sqrMagnitude),"invalid pose "+e.term);
                    foreach(var arm in arms)
                        Require(Vector3.Angle(arm.wrist.position-arm.elbow.position,
                            arm.middle.position-arm.wrist.position)<80.1f,"Wrist angle "+e.term);
                }
                count++;
            }
            Require(count==317,"Incomplete motion coverage");
            app.Translate("姓名");
            Require(avatar.gameObject.activeSelf && !player.clip && avatar.Word==0,"Standalone name");
            app.Translate("你好听不见");
            Require(!avatar.gameObject.activeSelf && !player.clip,"Stale avatar");
            app.Translate("你好");
            Click("真人对照");
            Require(player.clip && !avatar.gameObject.activeSelf,"Missing reference mode");
            app.Translate("名字");
            Require(player.clip && player.clip.name=="5584","Missing reference for name");
            app.Translate("周二");
            Require(avatar.gameObject.activeSelf && !player.clip && !player.isPlaying,"Unrequested online mode");
            app.Translate("你好");
            Click("真人对照");
            Click("真人对照");
            Require(!player.clip && avatar.gameObject.activeSelf,"Missing avatar mode");
            Debug.Log("AVATAR PASS 317 entries");
            Finish(0);
        }
        catch(Exception e)
        {
            Debug.LogException(e);
            Finish(1);
        }
    }

    static void Finish(int code)
    {
        EditorApplication.update-=Check;
        SessionState.EraseBool(Flag);
        EditorApplication.Exit(code);
    }
}
