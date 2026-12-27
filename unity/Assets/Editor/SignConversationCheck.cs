using System;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;

[InitializeOnLoad]
public static class SignConversationCheck
{
    const string Pending="SignConversationCheck";
    static bool Portrait => SessionState.GetBool("SignConversationPortrait",false);
    static string Folder => Path.GetFullPath(Portrait ? "../.work/phrase060/portrait/" : "../.work/phrase060/");
    static int stage, requests;
    static double deadline;
    static Camera display;
    static float now=1;
    static SignCamera capture;
    const BindingFlags Private=BindingFlags.Instance|BindingFlags.NonPublic;

    static SignConversationCheck()
    {
        if (SessionState.GetBool(Pending,false)) Watch();
    }
    static void CountRequest(string line,string stack,LogType type)
    {
        if(line=="SYFANYI SPEECH_REQUEST") requests++;
    }

    static void Watch()
    {
        Application.logMessageReceived-=CountRequest;
        Application.logMessageReceived+=CountRequest;
        deadline=EditorApplication.timeSinceStartup+75;
        EditorApplication.update-=Check;
        EditorApplication.update+=Check;
    }
    public static void Run() => Begin(false);
    public static void RunPortrait() => Begin(true);
    static void Begin(bool portrait)
    {
        SessionState.SetBool("SignConversationPortrait",portrait);
        EditorSceneManager.OpenScene("Assets/Scenes/Main.unity");
        SessionState.SetBool(Pending,true);
        Watch();
        EditorApplication.EnterPlaymode();
    }

    static void Set(string key,object value) => typeof(SignCamera).GetField(key,Private).SetValue(capture,value);
    static void Invoke(string key,params object[] args) => typeof(SignCamera).GetMethod(key,Private).Invoke(capture,args);
    static void Require(bool valid,string message)
    {
        if (!valid) throw new InvalidOperationException(message);
    }

    static void Draw(string output)
    {
        Canvas.ForceUpdateCanvases();
        display.Render();
        var prev=RenderTexture.active;
        RenderTexture.active=display.targetTexture;
        var image=new Texture2D(display.targetTexture.width,display.targetTexture.height,TextureFormat.RGB24,false);
        image.ReadPixels(new Rect(0,0,image.width,image.height),0,0);
        image.Apply();
        File.WriteAllBytes(Path.Combine(Folder,output+".jpg"),image.EncodeToJPG(95));
        if (output=="skeleton-screen")
        {
            int blue=image.GetPixels32().Count(c=>c.r<100 && c.b>235 && c.g>162 && c.g<212);
            Debug.Log("SKELETON BLUE "+blue);
            Require(blue>110,"Skeleton pixels missing");
        }
        RenderTexture.active=prev;
        UnityEngine.Object.Destroy(image);
    }

    static void Frame(string id,int n)
    {
        using var reader=new BinaryReader(File.OpenRead(Path.Combine(Folder,id+".bin")));
        reader.BaseStream.Position=n*262*4;
        var row=new float[262];
        for (int j=0;j<row.Length;j++) row[j]=reader.ReadSingle();
        int count=row[1]==0 ? 0 : row[66]==0 ? 1 : 2;
        var hands=new float[1+count*65];
        hands[0]=count;
        Array.Copy(row,0,hands,1,65*count);
        var image=new Texture2D(2,2,TextureFormat.RGB24,false);
        Require(image.LoadImage(File.ReadAllBytes(Path.Combine(Folder,id+"-"+n+(Portrait ? ".png" : ".jpg")))),"Missing image");
        Set("colors",image.GetPixels32());
        UnityEngine.Object.Destroy(image);
        Invoke("ShowFrame",hands);
        now+=Portrait ? 1f/6 : .1f;
        Invoke("Observe",hands,row[130..],now);
        var graph=UnityEngine.Object.FindAnyObjectByType<HandSkeleton>();
        Require(graph && graph.enabled==(count>0),"Skeleton visibility");
    }

    static void Check()
    {
        try
        {
            if(EditorApplication.timeSinceStartup>deadline) throw new TimeoutException("Stage "+stage);
            if(!EditorApplication.isPlaying || !GameObject.Find("Main")) return;
            var group=GameObject.Find("Main").GetComponent<CanvasGroup>();
            if(!group.interactable || group.alpha<.999f) return;
            var app=UnityEngine.Object.FindAnyObjectByType<SignAppController>();
            if(stage==0)
            {
                var root=GameObject.Find("SafeArea").GetComponent<RectTransform>();
                var canvas=root.GetComponentInParent<Canvas>();
                canvas.GetComponent<CanvasScaler>().enabled=false;
                display=new GameObject("PreviewOutput").AddComponent<Camera>();
                display.orthographic=true;
                display.cullingMask=1;
                display.backgroundColor=Color.white;
                display.clearFlags=CameraClearFlags.SolidColor;
                display.targetTexture=new RenderTexture(Mathf.RoundToInt(root.rect.width*2),Mathf.RoundToInt(root.rect.height*2),24);
                canvas.renderMode=RenderMode.ScreenSpaceCamera;
                canvas.worldCamera=display;
                canvas.scaleFactor=2;
                root.anchoredPosition=new Vector2(root.rect.width,-root.rect.height)*.5f;
                app.Translate("谢谢");
                GameObject.Find("Query").GetComponent<InputField>().text="你叫什么名字";
                stage++;
                return;
            }
            if(stage==1)
            {
                var avatar=UnityEngine.Object.FindAnyObjectByType<SignAnimator>();
                if (avatar.Duration<5 || avatar.Word!=1 || avatar.Clock<2.36f) return;
                Debug.Log("LIVE INPUT PASS");
                Draw("input-screen");
                GameObject.Find("Button 手语识别").GetComponent<Button>().onClick.Invoke();
                stage++;
                return;
            }
            if(!GameObject.Find("Recognition")) return;
            if(stage==2)
            {
                capture=app.GetComponent<SignCamera>();
                Set("recognizer",new SignRecognizer(Resources.Load<TextAsset>("SignModel").bytes));
                Set("snapshot",new Texture2D(Portrait ? 640 : 256,Portrait ? 480 : 256,TextureFormat.RGBA32,false));
                Set("aspect",Portrait ? .75f : 1f);
                Set("pendingAngle",Portrait ? 90 : 0);
                Set("<Ready>k__BackingField",true);
                Set("<CanSwitchCamera>k__BackingField",true);
                capture.GetType().GetProperty("FrontFacing").SetValue(capture,false);
                Invoke("ResetGuide");
                if (Portrait) for (int i=0;i<4;i++) Frame("calibrate",i);
                else Frame("1325",4);
                Require(!capture.HandsReady && !capture.Recording,"Single hand started recognition");
                if (Portrait) for (int i=4;i<=8;i++) Frame("calibrate",i);
                else for(int i=6;i<=8;i++) Frame("5094",i);
                Require(capture.HandsReady && !capture.Recording,"Calibration failed");
                stage++;
                return;
            }
            if(stage==3)
            {
                var graph=UnityEngine.Object.FindAnyObjectByType<HandSkeleton>();
                var image=capture.preview;
                Canvas.ForceUpdateCanvases();
                var mesh=graph.canvasRenderer.GetMesh();
                Debug.Log($"SKELETON pos={graph.rectTransform.position} size={graph.rectTransform.rect} renderer={graph.canvasRenderer.cull} alpha={graph.canvasRenderer.GetAlpha()} depth={graph.depth} mesh={(mesh ? mesh.vertexCount : -1)} bounds={(mesh ? mesh.bounds.center : Vector3.zero)} raw={image.rectTransform.position} size={image.rectTransform.rect} depth={image.depth}");
                Draw("skeleton-screen");
                if (Portrait)
                {
                    Require(mesh && mesh.vertexCount==1092,"Missing second skeleton");
                    for (int i=0;i<7;i++) Frame("rest",i);
                    Require(!graph.enabled && !capture.Recording && app.SpokenText==null,"Stale calibration result");
                    for (int i=0;i<20;i++) Frame("thanks",i);
                }
                else
                {
                    Frame("5094",0);
                    for(int i=0;i<12;i++) Frame("1325",i);
                    for(int i=0;i<8;i++) Frame("1325",11);
                }
                Require(app.SpokenText=="谢谢","First caption "+app.SpokenText);
                stage++;
                return;
            }
            if(stage==4)
            {
                var label=GameObject.Find("Recognition").GetComponentsInChildren<Text>().Single(t=>t.text=="谢谢" && t.fontSize==24);
                if (label.canvasRenderer.GetAlpha()<.99f) return;
                Require(requests==1,"Expected one speech request for thanks");
                Draw("thanks-screen");
                if (Portrait) for (int i=0;i<15;i++) Frame("help",i);
                else
                {
                    for(int i=0;i<14;i++) Frame("5094",i);
                    for(int i=0;i<8;i++) Frame("5094",13);
                }
                Require(app.SpokenText=="帮助","Second caption "+app.SpokenText);
                stage++;
                return;
            }
            if (stage==6)
            {
                var label=GameObject.Find("Recognition").GetComponentsInChildren<Text>().Single(t=>t.text=="你好" && t.fontSize==24);
                if (label.canvasRenderer.GetAlpha()<.99f) return;
                Require(requests==3,"Expected one speech request for greeting");
                Draw("hello-screen");
                Debug.Log("PORTRAIT PASS 70 frames, two hands and three sequential captions with voice requests");
                Finish(0);
                return;
            }
            if (GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text=="帮助" && t.canvasRenderer.GetAlpha()<.99f)) return;
            Require(requests==2,"Expected one speech request for help");
            Draw("help-screen");
            Require(GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text=="帮助" && t.fontSize==24),"Missing caption");
            if (Portrait)
            {
                for(int i=0;i<19;i++) Frame("hello",i);
                Require(app.SpokenText=="你好","Greeting caption "+app.SpokenText);
                stage++;
                return;
            }
            Debug.Log("CONVERSATION PASS two hands, skeleton, sequential thanks/help captions and voice request");
            Finish(0);
        }
        catch(Exception e)
        {
            Debug.LogException(e);
            Finish(1);
        }
    }
    static void Finish(int exit)
    {
        Application.logMessageReceived-=CountRequest;
        SessionState.EraseBool(Pending);
        SessionState.EraseBool("SignConversationPortrait");
        EditorApplication.update-=Check;
        EditorApplication.Exit(exit);
    }
}
