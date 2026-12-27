using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using UnityEngine.Video;

public class SignAppController : MonoBehaviour
{
    [Serializable] public class SignEntry
    {
        public string id, term, category, kind, gloss, note, video_file, recognition_id;
        public VideoClip clip, side;
    }
    [Serializable] public class Catalog { public SignEntry[] records; }
    [Serializable] public class SideView { public string recognition_id, video_file; public int frames; }
    [Serializable] public class SideViews { public SideView[] views; }
    public SignEntry[] catalog;
    public Font chineseFont;

    static readonly Color Ink = new Color32(16, 32, 56, 255);
    static readonly Color Muted = new Color32(64, 86, 112, 255);
    static readonly Color Blue = new Color32(18, 85, 205, 255);
    static readonly Color Tint = new Color32(233, 241, 255, 255);
    static readonly Color Paper = Color.white;
    static readonly Color Wash = new Color32(244, 247, 252, 255);
    readonly Dictionary<string,SignEntry> words = new Dictionary<string,SignEntry>();
    readonly List<SignEntry> queue = new List<SignEntry>();
    readonly List<Button> cells = new List<Button>();
    SignEntry[] listed, recognizable;
    RectTransform root, body, playerBox, library, textPanel, cameraPanel;
    SignAnimator avatar;
    Button mode, turn, flip, voice;
    Text caption, detected;
    AndroidJavaObject speech;
    bool reference, speaking, speak=true;
    float nextSpeechCheck, inputDue;
    public string SpokenText { get; private set; }
    VideoPlayer player;
    RawImage video;
    SignCamera capture;
    Text title, type, hint, playText, speedText, pageText, filterText, recordText, empty, status;
    Button play, replay, speed, review, record, previous, next, toText, toCamera, angle, framing, hand;
    SignEntry match;
    readonly Button[] alternatives = new Button[3];
    readonly string[] comparison = new string[3];
    readonly Button[] shortcuts = new Button[4];
    int exampleCount;
    InputField input;
    CanvasGroup surface;
    int current, page;
    float height, width, waitUntil;
    bool cameraMode, slow, paused, switching, sideView, fullView;
    Rect safe;
    string[] hot = { "你好", "谢谢", "再见", "帮助" };

    void Awake()
    {
        foreach (var e in catalog) words.Add(e.term,e);
        words.Add("多少钱",words["价格"]);
        words.Add("电灯",words["灯"]);
        words.Add("一百",words["百"]);
        words.Add("一千",words["千"]);
        words.Add("是否",words["是不是"]);
        words.Add("跳蚤市场",words["二手市场"]);
        words.Add("思念",words["想念"]);
        words.Add("怀念",words["想念"]);
        words.Add("思考",words["想"]);
        var name=new SignEntry {term="姓名",clip=Resources.Load<VideoClip>("5584"),kind="exact",
            note="右手食指从左手中指划向小指"};
        words.Add("名字",name);
        words.Add("姓名",name);
        foreach(char d in "一二三四五六日") words.Add("周"+d,words["星期"+d]);
        words.Add("星期天",words["星期日"]);
        words.Add("周天",words["星期日"]);
        catalog=catalog.Append(name).ToArray();
        listed = catalog;
        recognizable = catalog.Where(e=>!string.IsNullOrEmpty(e.recognition_id)).ToArray();
        if (!FindAnyObjectByType<EventSystem>())
            new GameObject("Events",typeof(EventSystem),typeof(StandaloneInputModule));
        var canvas = new GameObject("Canvas",typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster));
        canvas.GetComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
        root = Box(canvas.transform,"SafeArea",Paper);
        player = gameObject.AddComponent<VideoPlayer>();
        player.playOnAwake = false;
        player.renderMode = VideoRenderMode.APIOnly;
        player.audioOutputMode = VideoAudioOutputMode.None;
        player.skipOnDrop = false;
        player.waitForFirstFrame = true;
        player.sendFrameReadyEvents = true;
        player.frameReady += Frame;
        player.loopPointReached += Ended;
        player.errorReceived += (source,error) =>
        {
            if (Animating || cameraMode || queue.Count==0) return;
            Debug.LogError(error);
            Failed("视频读取失败，请重新播放");
        };
        capture = gameObject.AddComponent<SignCamera>();
        capture.status = s => status.text = s;
        capture.result = Result;
        capture.compare = Compare;
        capture.suggest = Suggest;
        capture.partialGreeting = SuggestGreeting;
        capture.partialWord = SuggestWord;
        Layout();
        if (Resources.Load<TextAsset>("LocalCharacter/Rig"))
        {
            avatar=new GameObject("Signer").AddComponent<SignAnimator>();
            var frame=Display(playerBox,"Model");
            frame.rectTransform.sizeDelta=video.rectTransform.sizeDelta;
            avatar.Initialize(frame);
        }
        else reference=true;
        Translate(avatar ? "你叫什么名字" : "你好");
        StartCoroutine(Fade(0,1));
    }

    void Layout()
    {
        safe = Screen.safeArea;
        float scale = Mathf.Min(safe.width/390f, safe.height/635f);
        root.GetComponentInParent<CanvasScaler>().scaleFactor = scale;
        width = Mathf.Min(480, safe.width/scale);
        height = Mathf.Min(850, safe.height/scale);
        Place(root, safe.center.x/scale-width/2,(Screen.height-safe.center.y)/scale-height/2,width,height);
        float w = width-36, half = (w-8)/2;
        Label(root,"手语随行",18,8,w-90,40,21,Ink,true);
        ButtonAt(root,"词库",width-102,6,84,44,Wash,Blue,() => Switch(false,true));
        toText = ButtonAt(root,"文字转手语",18,60,half,46,Blue,Paper,() => Switch(false,false));
        toCamera = ButtonAt(root,"手语识别",26+half,60,half,46,Wash,Muted,() => Switch(true,false));
        body = Area(root,"Main",0,116,width,height-116);
        surface = body.gameObject.AddComponent<CanvasGroup>();
        float h = height-116;
        textPanel = Area(body,"Playback",0,0,width,h);
        var field = Box(textPanel,"Query",Wash);
        Place(field,18,0,w-92,49);
        input = field.gameObject.AddComponent<InputField>();
        input.textComponent = Label(field,"",12,0,w-116,49,18,Ink);
        input.textComponent.horizontalOverflow = HorizontalWrapMode.Overflow;
        input.placeholder = Label(field,"输入词语或短句",12,0,w-116,49,16,Muted);
        input.characterLimit = 60;
        input.lineType = InputField.LineType.SingleLine;
        input.onValueChanged.AddListener(_ => inputDue=Time.unscaledTime+.45f);
        input.onSubmit.AddListener(_ => Translate(input.text));
        ButtonAt(textPanel,"播放",width-102,0,84,49,Blue,Paper,() => Translate(input.text));
        float cw = (w-24)/4;
        for (int i=0; i<hot.Length; i++)
        {
            int slot = i;
            shortcuts[i] = ButtonAt(textPanel,hot[i],18+i*(cw+8),57,cw,44,Tint,Blue,() =>
            {
                StartQuery(ShortcutTerm(slot));
            });
        }
        title = Label(textPanel,"",18,107,w-143,38,23,Ink,true);
        type = Label(textPanel,"",width-157,107,139,38,14,Blue,false,TextAnchor.MiddleRight);
        mode=ButtonAt(textPanel,"真人对照",18,h-129,88,44,Tint,Blue,() => {
            reference=!reference;
            sideView=reference && queue.Count==1 && queue[0].recognition_id=="9001";
            current=0;
            StartClip();
        });
        turn=ButtonAt(textPanel,"转视角",width-106,h-129,88,44,Tint,Blue,() => {
            avatar.SetAngle(!avatar.Alternate);
            turn.GetComponentInChildren<Text>().text=avatar.Alternate ? "回正面" : "转视角";
        });
        float size = Mathf.Min(h-278, w);
        float y = 147 + (h-278-size)*.5f;
        playerBox = Box(textPanel,"Screen",Wash);
        Place(playerBox,(width-size)/2,y,size,size);
        empty = Label(playerBox,"",12,0,size-24,size,16,Muted,false,TextAnchor.MiddleCenter);
        video = Display(playerBox,"Sign");
        video.rectTransform.sizeDelta = Vector2.one*size;
        hint = Label(textPanel,"",18,h-129,w,44,15,Muted,false,TextAnchor.MiddleCenter);
        angle = ButtonAt(textPanel,"看侧面",width-108,h-129,90,44,Tint,Blue,() =>
        {
            sideView=!sideView;
            StartClip();
        });
        angle.gameObject.SetActive(false);
        framing = ButtonAt(textPanel,"看全幅",18,h-129,84,44,Tint,Blue,() =>
        {
            fullView=!fullView;
            SetFraming();
            if (TouchFeedback.Reduced) return;
            video.CrossFadeAlpha(.75f,0,true);
            video.CrossFadeAlpha(1,.14f,true);
        });
        framing.gameObject.SetActive(false);
        float third=(w-16)/3;
        replay = ButtonAt(textPanel,"重播",18,h-80,third,47,Wash,Ink,Replay);
        play = ButtonAt(textPanel,"暂停",26+third,h-80,third,47,Blue,Paper,TogglePlay);
        speed = ButtonAt(textPanel,"慢放",34+2*third,h-80,third,47,Wash,Ink,SpeedOrStep);
        playText=play.GetComponentInChildren<Text>();
        speedText=speed.GetComponentInChildren<Text>();
        Label(textPanel,"NationalCSL-DP  ·  动作待手语使用者复核",10,h-31,width-20,26,12,Muted,false,TextAnchor.MiddleCenter);

        cameraPanel = Area(body,"Recognition",0,0,width,h);
        status = Label(cameraPanel,"",18,0,w,54,16,Ink,true,TextAnchor.MiddleCenter);
        var lens = Box(cameraPanel,"Lens",Wash);
        Place(lens,18,56,w,h-264);
        caption=Label(cameraPanel,"",18,h-208,w,48,24,Ink,true,TextAnchor.MiddleCenter);
        detected=Label(cameraPanel,"",18,h-160,w,44,15,Muted,false,TextAnchor.MiddleCenter);
        capture.preview = Display(lens,"Camera");
        flip=ButtonAt(cameraPanel,"切到后置",18,h-50,third,44,Tint,Blue,() => {
            Silence();
            capture.SwitchCamera();
        });
        voice=ButtonAt(cameraPanel,"播报开",26+third,h-50,third,44,Tint,Blue,() => {
            speak=!speak;
            if (!speak) Silence();
            else EnableSpeech();
            RefreshVoice();
        });
        hand = ButtonAt(cameraPanel,"惯用右手",34+2*third,h-50,third,44,Tint,Blue,() =>
        {
            if (capture.Recording) return;
            capture.LeftHanded=!capture.LeftHanded;
            hand.GetComponentInChildren<Text>().text=capture.LeftHanded ? "惯用左手" : "惯用右手";
            Style(hand,capture.LeftHanded);
            Result(null,0);
            Silence();
        });
        for (int i=0;i<alternatives.Length;i++)
        {
            int slot=i;
            alternatives[i]=ButtonAt(cameraPanel,"对照"+(i+1),18+i*(third+8),h-155,third,44,Tint,Blue,
                () => Switch(false,false,comparison[slot]));
            alternatives[i].gameObject.SetActive(false);
        }
        record = ButtonAt(cameraPanel,"开始识别",18,h-106,half,50,Blue,Paper,() =>
        {
            Silence();
            if (capture.Ready) capture.Capture();
            else capture.Open();
        });
        recordText=record.GetComponentInChildren<Text>();
        review = ButtonAt(cameraPanel,"回看示范",26+half,h-106,half,50,Tint,Blue,() => Switch(false,false,match.term));
        review.interactable = false;

        cameraPanel.gameObject.SetActive(false);

        library = Area(body,"Words",0,0,width,h);
        pageText = Label(library,"",18,0,w-106,44,16,Ink,true);
        filterText = ButtonAt(library,"识别词",width-116,0,98,44,Tint,Blue,() =>
        {
            listed = listed == catalog ? recognizable : catalog;
            SwitchPage(0);
        }).GetComponentInChildren<Text>();
        float col = (w-16)/3;
        for (int i=0;i<18;i++)
        {
            int slot=i;
            cells.Add(ButtonAt(library,"",18+(i%3)*(col+8),52+(i/3)*54,col,46,Wash,Ink,
                () => Switch(false,false,listed[page*18+slot].term)));
        }
        Label(library,"「网」需联网播放    「缺」暂无示范",18,377,w,32,14,Muted);
        previous=ButtonAt(library,"上一页",18,h-101,half,46,Tint,Blue,() => SwitchPage(page-1));
        next=ButtonAt(library,"下一页",26+half,h-101,half,46,Tint,Blue,() => SwitchPage(page+1));
        Label(library,"Siyuan Jing · NationalCSL-DP v3 · CC BY 4.0\n正侧面剪辑   doi.org/10.6084/m9.figshare.27261843",8,h-51,width-16,48,12,Muted,false,TextAnchor.MiddleCenter);
        library.gameObject.SetActive(false);
    }

    void Update()
    {
        if (safe != Screen.safeArea && !TouchScreenKeyboard.visible && Screen.safeArea.width>0 && Screen.safeArea.height>0)
        {
            // Refit the same visual canvas on inset or orientation changes.
            safe=Screen.safeArea;
            float scale=Mathf.Min(safe.width/width,safe.height/height);
            root.GetComponentInParent<CanvasScaler>().scaleFactor=scale;
            Place(root,safe.center.x/scale-width/2,(Screen.height-safe.center.y)/scale-height/2,width,height);
        }
        if (inputDue>0 && Time.unscaledTime>=inputDue && !switching && textPanel.gameObject.activeInHierarchy &&
            string.IsNullOrEmpty(Input.compositionString))
            Translate(input.text);
        if (Animating && !paused)
        {
            avatar.Seek(avatar.Clock+Mathf.Min(Time.unscaledDeltaTime,.08f)*(slow ? .5f : 1));
            if (current!=avatar.Word || queue[current].recognition_id=="9001") ShowWord();
        }
        if (CanStep && !Animating) speed.interactable=player.frame+1<(long)player.frameCount;
        if (waitUntil>0 && Time.unscaledTime>waitUntil) Failed("视频加载超时，请重播");
        if (cameraMode)
        {
            hand.interactable = !capture.Recording;
            flip.interactable=capture.Ready && capture.CanSwitchCamera;
            flip.GetComponentInChildren<Text>().text=!capture.CanSwitchCamera && capture.Ready ? "单镜头" :
                capture.FrontFacing ? "切到后置" : "切到前置";
            if (Time.unscaledTime>=nextSpeechCheck)
            {
                RefreshVoice();
                nextSpeechCheck=Time.unscaledTime+.15f;
            }
            if (capture.Ready)
                detected.text=(capture.FrontFacing ? "前置" : "后置")+"  ·  已检测 "+capture.DetectedHands+" / 2 只手"+
                    (capture.HandsReady ? "  ·  自动识别" : "  ·  请举起双手");
            else detected.text="先让双手和双肩入镜，再按提示做一个词";
            record.interactable = !capture.Recording && !capture.Opening;
            recordText.text = capture.Recording ? "识别中" : capture.Opening ? "打开中" : capture.Ready ? "重新校准" : "重新打开";
        }
        if (Input.GetKeyDown(KeyCode.Escape) && (cameraMode || library.gameObject.activeSelf)) Switch(false,false);
    }

    void Switch(bool camera, bool list, string term = null)
    {
        if (!switching) StartCoroutine(Change(camera,list,term));
    }

    IEnumerator Change(bool camera, bool list, string term)
    {
        inputDue=0;
        switching=true;
        surface.interactable=false;
        yield return Fade(1,0);
        StopVideo();
        capture.Close();
        Silence();
        cameraMode=camera;
        textPanel.gameObject.SetActive(!camera && !list);
        cameraPanel.gameObject.SetActive(camera);
        library.gameObject.SetActive(list);
        Style(toText,!camera && !list);
        Style(toCamera,camera);
        if (camera)
        {
            EnableSpeech();
            capture.Open();
        }
        else if (list) { exampleCount=0; ShowPage(page); }
        else if (term!=null && exampleCount>0) StartQuery(term);
        else Translate(term==null ? input.text : term);
        yield return Fade(0,1);
        surface.interactable=true;
        switching=false;
    }

    IEnumerator Fade(float from,float to)
    {
        if (!TouchFeedback.Reduced)
        {
            for (float t=0;t<1;t+=Time.unscaledDeltaTime/.13f)
            {
                surface.alpha=Mathf.SmoothStep(from,to,t);
                body.localScale=Vector3.one*Mathf.Lerp(.985f,1,surface.alpha);
                yield return null;
            }
        }
        body.localScale=Vector3.one;
        surface.alpha=to;
    }

    void SwitchPage(int index)
    {
        page=index;
        Switch(false,true);
    }

    void ShowPage(int index)
    {
        int count=(listed.Length+17)/18;
        page=Mathf.Clamp(index,0,count-1);
        filterText.text=listed==catalog ? "识别词" : "全部词";
        pageText.text=(listed==catalog ? "全部词" : "识别词")+$"  {listed.Length} 条     {page+1} / {count}";
        previous.interactable=page>0;
        next.interactable=page+1<count;
        for(int i=0;i<cells.Count;i++)
        {
            int n=page*18+i;
            var cell=cells[i];
            cell.gameObject.SetActive(n<listed.Length);
            if(n>=listed.Length) continue;
            var e=listed[n];
            var label=cell.GetComponentInChildren<Text>();
            bool offline=e.clip || (avatar && avatar.Supports(e));
            label.text=offline ? e.term : e.term+(e.kind=="online" ? " · 网" : " · 缺");
            label.color=offline ? Ink : Muted;
            label.fontSize=label.text.Length>5 ? 14 : 16;
        }
    }

    string Meaning(SignEntry entry)
    {
        string id=entry.recognition_id;
        if (string.IsNullOrEmpty(id) || id=="3439") return entry.term;
        if (id=="9001") return match==null && exampleCount!=1 ? "问候" : entry.term;
        if (id=="4489") return "想（思考）";
        if (id=="0109") return "什么 / 哪里";
        if (id=="5648") return "客户 / 客厅";
        if (id=="0477") return "快 / 马上 / 快一点";
        if (id=="6304") return "数量 / 多少";
        if (id=="0911" || id=="2133" || id=="4923" || id=="0927" || id=="3504" || id=="1226")
            return entry.gloss+" / "+entry.term;
        return string.Join(" / ",catalog.Where(e=>e.recognition_id==id).Select(e=>e.term));
    }

    void Suggest(string id)
    {
        if (id=="2009") { Result(id,0); return; }
        Result(null,0);
        if (id=="3388" || id=="2455" || id=="1188")
        {
            string other=id=="3388" ? "2694" : id=="2455" ? "0911" : "0881";
            Compare(new[]{id,other});
            return;
        }
        if (id=="5742")
        {
            status.text="动作未确认\n你指向对方，那里朝地点点两下";
            ShowExamples("那里","你");
            return;
        }
        if (id=="3439")
        {
            status.text="动作未确认\n请结合表情区分陈述和疑问";
            ShowExamples("不是","是不是");
            return;
        }
        status.text="动作未确认\n可查看相似动作，或再做一次";
        ShowExamples(catalog.First(e=>e.recognition_id==id).term);
    }

    void SuggestWord(string id)
    {
        Result(null,0);
        switch (id)
        {
            case "0109":
                status.text="片段像「什么 / 哪里」　未确认\n请对照起手时是否先点向多处";
                ShowExamples("什么","哪些","哪几个");
                break;
            case "0198":
                status.text="片段像「是」　未确认\n叠指下顿是「是」，停住像「十」";
                ShowExamples("是","十");
                break;
            case "2498":
                status.text="片段像「可以 / 能」　未确认\n请核对立掌后四指是否弯动";
                ShowExamples("可以");
                break;
            default: throw new ArgumentException("Unknown partial sign",nameof(id));
        }
    }

    void SuggestGreeting(string term)
    {
        Result(null,0);
        status.text=term=="早上好" ? "未确认，片段可能有「早上好」\n请核对五指张开后是否竖起拇指"
            : "未确认，片段可能有「你好」\n请核对食指朝向，也可能是赞许";
        ShowExamples(term);
    }

    void Compare(string[] ids)
    {
        match=null;
        var terms=ids.Select(id=>catalog.First(e=>e.recognition_id==id).term).ToArray();
        bool question=terms.Contains("不是");
        status.text=question ? "尚未确认，「不是」和「是不是」要看表情" : "尚未确认，请对照示范";
        ShowContrast(terms[0],terms[1],status.text);
        if (question) ShowExamples(terms[0],terms[1],"是不是");
        else ShowExamples(terms);
    }

    void ShowExamples(params string[] terms)
    {
        exampleCount=terms.Length+(match==null ? 0 : 1);
        detected.gameObject.SetActive(false);
        float w=(width-36-8*(terms.Length-1))/terms.Length;
        for (int i=0;i<alternatives.Length;i++)
        {
            var button=alternatives[i];
            button.gameObject.SetActive(i<terms.Length);
            if (i>=terms.Length) continue;
            comparison[i]=terms[i];
            var label=button.GetComponentInChildren<Text>();
            Place(button.GetComponent<RectTransform>(),18+i*(w+8),cameraPanel.rect.height-155,w,44);
            Place(label.rectTransform,0,0,w,44);
            string name=Meaning(words[terms[i]]).Replace(" / ","/");
            string prefix=match==null ? "看相似示范 · " : "对照易混词 · ";
            label.text=terms.Length==1 ? prefix+name : name;
            label.fontSize=terms.Length==3 && name.Length>6 ? 13 : 16;
            if (TouchFeedback.Reduced) continue;
            foreach (var graphic in button.GetComponentsInChildren<Graphic>())
            {
                graphic.CrossFadeAlpha(0,0,true);
                graphic.CrossFadeAlpha(1,.13f,true);
            }
        }
    }

    static readonly string[] Greetings = { "你好","早上好","下午好","晚上好" };

    void EnableSpeech()
    {
#if UNITY_ANDROID && !UNITY_EDITOR
        if (!speak) return;
        if (speech!=null)
        {
            speech.Call("retry");
            return;
        }
        using var unity=new AndroidJavaClass("com.unity3d.player.UnityPlayer");
        using var activity=unity.GetStatic<AndroidJavaObject>("currentActivity");
        speech=new AndroidJavaObject("com.syfanyi.signcompanion.SignVoice",activity);
#endif
    }

    void RefreshVoice()
    {
        if (speech!=null)
        {
            int code;
            while ((code=speech.Call<int>("poll"))!=0)
            {
                speaking=code==1;
                switch(code)
                {
                    case 1: Debug.Log("SYFANYI SPEECH_STARTED"); break;
                    case 2: Debug.Log("SYFANYI SPEECH_DONE"); break;
                    case -1: Debug.Log("SYFANYI SPEECH_UNAVAILABLE"); break;
                    case -2: Debug.Log("SYFANYI SPEECH_ERROR"); break;
                    case -3: Debug.Log("SYFANYI SPEECH_STOPPED"); break;
                }
            }
        }
        int state=speech==null ? 0 : speech.Call<int>("status");
        voice.GetComponentInChildren<Text>().text=!speak ? "播报关" :
            state==-1 ? "缺中文语音" : state==-2 ? "播报失败" : speaking ? "播报中" : "播报开";
    }

    void Silence()
    {
        speaking=false;
        speech?.Call("stop");
    }

    void OnApplicationPause(bool pausedApp)
    {
        if (pausedApp) Silence();
    }

    void OnDestroy()
    {
        if (speech==null) return;
        speech.Call("close");
        speech.Dispose();
    }

    void Subtitle(string text)
    {
        caption.text=text;
        caption.fontSize=text.Length>12 ? 18 : 24;
        if (!TouchFeedback.Reduced)
        {
            caption.CrossFadeAlpha(0,0,true);
            caption.CrossFadeAlpha(1,.14f,true);
        }
        if (speak && cameraMode)
        {
            SpokenText=text.Replace(" / ","，或").Replace("（","，").Replace("）","");
            speech?.Call("speak",SpokenText);
            Debug.Log("SYFANYI SPEECH_REQUEST");
        }
    }

    void Result(string id,float score,string greeting=null)
    {
        exampleCount=0;
        foreach (var button in alternatives) button.gameObject.SetActive(false);
        detected.gameObject.SetActive(true);
        caption.text="";
        SpokenText=null;
        review.GetComponentInChildren<Text>().text="回看示范";
        review.interactable=id!=null && id!="2009";
        match=null;
        if(id==null) return;
        if (id=="2009")
        {
            ShowContrast("没关系","没有关联","含义未确认，请核对拉开的次数");
            ShowExamples("没关系","没有关联");
            return;
        }
        if (id=="9001")
        {
            match=words[greeting==null ? "你好" : greeting];
            review.GetComponentInChildren<Text>().text=$"看「{match.term}」";
            status.text=greeting==null
                ? $"可能是问候　匹配分 {score:0.00}\n请对照「你好」和不同时段的示范"
                : $"可能是「{greeting}」　问候匹配分 {score:0.00}\n"+
                  (greeting=="你好" ? "先指向对方再竖拇指，也可能是赞许" : "请对照示范确认");
            if (greeting!=null) Subtitle(greeting);
            else caption.text="可能是问候";
            ShowExamples(Greetings.Where(term=>term!=match.term).ToArray());
            return;
        }
        match=catalog.First(e=>e.recognition_id==id);
        var label=Meaning(match);
        if (id=="3439")
        {
            status.text=$"「不是」和「是不是」手形相近\n请结合表情和语境确认";
            review.GetComponentInChildren<Text>().text="看「不是」";
            ShowExamples("是","是不是");
            return;
        }
        if (id=="0109")
        {
            Subtitle(label);
            status.text=$"可能是 {label}，需结合问句判断\n若先点向多处，请对照下方示范";
            ShowExamples("哪些","哪几个");
            return;
        }
        Subtitle(label);
        status.text=$"可能是 {label}\n匹配分 {score:0.00}";
        ShowContrast(match.term,null,$"可能是 {label}　匹配分 {score:0.00}");
        if (exampleCount==0 && label!=match.term) exampleCount=1;
    }

    void ShowContrast(string term,string other,string title)
    {
        foreach (var pair in contrasts)
        {
            if (pair.first!=term && pair.second!=term) continue;
            var opposite=pair.first==term ? pair.second : pair.first;
            if (other!=null && other!=opposite) continue;
            status.text=title+"\n"+pair.hint;
            if (other==null)
            {
                if (opposite=="不是") ShowExamples("不是","是不是");
                else ShowExamples(opposite);
            }
            return;
        }
    }

    static readonly (string first,string second,string hint)[] contrasts =
    {
        ("价格","钱","价格在钱的动作后接多少"),
        ("爸爸","妈妈","爸爸用拇指，妈妈用食指靠近嘴唇"),
        ("恭喜","祝福","祝福在作揖后还有下巴旁的动作"),
        ("你","那里","你指向对方，那里朝地点点两下"),
        ("好","谢谢","好竖起拇指，谢谢向前弯两次"),
        ("想","知道","想在额侧绕圈，知道点两下"),
        ("难过","害怕","难过在胸前绕圈，害怕按胸"),
        ("二","吃饭","二分开两指，吃饭向嘴边拨"),
        ("累","辛苦了","累用拳捶臂，辛苦还在嘴边捻指"),
        ("起床","危险","起床用左掌托，危险用左食指撑"),
        ("五","多少","五保持手形，多少交替动手指"),
        ("菜","多少","菜撮指后张开，多少交替动手指"),
        ("困","睡觉","困从张手到握拳，睡觉用手掌贴脸"),
        ("哪里","没有","问什么或哪里时伸食指，没有时五指捏圈"),
        ("学校","客厅","学校双掌朝内，客户或客厅先交替移动"),
        ("热","高兴","热从额前抹出，高兴双手上提"),
        ("重要","贵","重要收拇指，贵在落掌时张开"),
        ("完成","全部","完成收指甩开，全部手腕靠拢"),
        ("容易","头","容易弯食指两次，头只指一次"),
        ("八","他","八张开拇指和食指，他指向侧方"),
        ("洗澡","身体","洗澡交替擦动，身体双掌一起下移"),
        ("喜欢","不喜欢","喜欢点向下巴，不喜欢从嘴角向下划"),
        ("一月","十二月","一月伸一指，十二月两指先叠再分"),
        ("不可以","不能","不可以甩食指，不能甩小指"),
        ("上班","下班","上班先向上指，下班先向下指"),
        ("是","不是","是向下一顿，不是左右摇动"),
        ("同事","不是","同事分指再碰拳，不是叠指左右摇"),
        ("第一","第二","第一碰左拇指，第二敲左食指尖"),
        ("买","卖","买往回收，卖向外送"),
        ("我","我们","我指自己，我们再横划半圈"),
        ("麻烦你","多少","麻烦在面前弯指点动，多少张开五指交替动"),
        ("三","卫生间","三伸出后三指，卫生间还要左右轻晃"),
        ("请","生病","请双掌移向一侧，生病用指尖按腕"),
        ("医生","医院","医生在额前搭十字，医院再搭屋顶"),
        ("药","疼","药从嘴移向喉部，疼在嘴边左右晃"),
        ("嘴","水","嘴沿唇绕圈，少量水用食指贴下唇"),
        ("你们","他们","你们先指对方，他们先指侧方，再划半圈"),
        ("昨天","刚才","昨天竖食指后划，刚才捏指往后动两下"),
        ("现在","高兴","掌心都朝上，现在下移，高兴上提"),
        ("妈妈","一","妈妈竖食指贴唇，一在身前竖食指"),
        ("十","是","十叠指停住，是叠指向下一顿"),
        ("要","需要","掌心朝上，收一下或两下都可表示需要"),
        ("回家","回到家","将回家向外挥，已到家向内收"),
        ("没关系","没有关联","不要紧拉开两次，无关联拉开一次"),
        ("想","想念","想念在额旁绕圈后还要拍额")
    };

    static readonly char[] Separators=" \t\n\r　，。！？、；,.!?;".ToCharArray();
    const string Numerals="零一二三四五六七八九十百千";

    // Prefer whole entries. Accept only a unique shortest path covering every character.
    bool SplitWords(string text)
    {
        int n=text.Length;
        var cost=new int[n+1];
        var next=new int[n];
        for(int i=n-1;i>=0;i--)
        {
            cost[i]=n+1;
            if(i>0 && Numerals.Contains(text[i]) && Numerals.Contains(text[i-1])) continue;
            for(int j=i+1;j<=n;j++)
            {
                if(cost[j]+1>cost[i] || !words.ContainsKey(text.Substring(i,j-i))) continue;
                next[i]=cost[j]+1==cost[i] ? 0 : j;
                cost[i]=cost[j]+1;
            }
        }
        for(int i=0;i<n;)
        {
            int end=next[i];
            if(end==0) return false;
            var word=words[text.Substring(i,end-i)];
            // Resolve a final object only inside the same unspaced phrase.
            if (word.term=="想" && end==i+1 && end<n && next[end]==n)
            {
                switch (text.Substring(end))
                {
                    case "你": case "我": case "他": case "她": case "你们": case "他们":
                    case "爸爸": case "妈妈": case "家": case "家人": case "朋友":
                        word=words["想念"];
                        break;
                    case "回家": case "喝水": case "吃饭": case "睡觉": case "休息":
                    case "水": case "咖啡": case "茶": case "牛奶":
                        word=words["想要"];
                        break;
                }
            }
            if(word.kind=="missing") return false;
            queue.Add(word);
            i=end;
        }
        return true;
    }

    // Keep both choices available after closing the camera. A new query clears them.
    string ShortcutTerm(int i)
    {
        if (exampleCount==0) return hot[i];
        if (match==null) return comparison[i];
        return i==0 ? match.term : comparison[i-1];
    }

    public void Translate(string query)
    {
        exampleCount=0;
        StartQuery(query);
    }

    void StartQuery(string query)
    {
        inputDue=0;
        int count=exampleCount==0 ? hot.Length : exampleCount;
        float w=(width-36-8*(count-1))/count;
        for (int i=0;i<shortcuts.Length;i++)
        {
            var button=shortcuts[i];
            button.gameObject.SetActive(i<count);
            if (i>=count) continue;
            Place(button.GetComponent<RectTransform>(),18+i*(w+8),57,w,44);
            var label=button.GetComponentInChildren<Text>();
            Place(label.rectTransform,0,0,w,44);
            label.text=exampleCount==0 ? ShortcutTerm(i) : Meaning(words[ShortcutTerm(i)]).Replace(" / ","/");
            label.fontSize=label.text.Length>6 ? 13 : 16;
            if (exampleCount>0) Style(button,ShortcutTerm(i)==query);
            else { button.image.color=Tint; label.color=Blue; }
        }

        StopVideo();
        sideView=false;
        fullView=false;
        Place(hint.rectTransform,18,textPanel.rect.height-129,width-36,44);
        if (input.text!=query) input.SetTextWithoutNotify(query);
        queue.Clear();
        string phrase=string.Concat(query.Split(Separators,StringSplitOptions.RemoveEmptyEntries));
        if (phrase=="你叫什么名字" || phrase=="您叫什么名字" || phrase=="你叫什么" ||
            phrase=="你的名字是什么" || phrase=="您的名字是什么" || phrase=="你叫什么名")
            query="你 姓名 什么";
        else query=query.Replace("你叫什么名字"," 你 姓名 什么 ").Replace("您叫什么名字"," 你 姓名 什么 ");
        foreach(string part in query.Split(Separators,StringSplitOptions.RemoveEmptyEntries))
        {
            if (!words.TryGetValue(part,out var entry) && SplitWords(part)) continue;
            if (entry==null || entry.kind=="missing")
            {
                string shortName = part.Length > 10 ? part.Substring(0,10)+"…" : part;
                title.text="暂无示范";
                type.text="";
                empty.text=shortName;
                hint.text=entry==null ? "无法完整分词，请用空格分开已收录的词" : entry.note;
                queue.Clear();
                return;
            }
            queue.Add(entry);
        }
        if(queue.Count==0)
        {
            title.text="输入中文";
            empty.text="可从词库选择";
            type.text=hint.text="";
            return;
        }
        current=0;
        if (avatar && queue.Any(e=>e.kind=="online")) reference=false;
        // Pointing towards the viewer is foreshortened in the front camera.
        sideView=queue.Count==1 && exampleCount==0 && queue[0].recognition_id=="9001";
        StartClip();
    }

    void StopVideo()
    {
        waitUntil=0;
        if (avatar) avatar.Stop();
        mode.gameObject.SetActive(false);
        turn.gameObject.SetActive(false);
        player.Stop();
        player.clip=null;
        video.texture=null;
        video.enabled=false;
        angle.gameObject.SetActive(false);
        framing.gameObject.SetActive(false);
        paused=false;
        play.interactable=replay.interactable=speed.interactable=false;
    }

    void SetFraming()
    {
        // Keep the same decoded frame when inspecting the full arm movement.
        video.uvRect=framing.gameObject.activeSelf && !fullView
            ? new Rect((sideView ? 11f : 32f)/256f,56f/256f,.75f,.75f) : new Rect(0,0,1,1);
        if (framing.gameObject.activeSelf)
            framing.GetComponentInChildren<Text>().text=fullView ? "放大手势" : "看全幅";
    }

    bool Animating => avatar && avatar.gameObject.activeSelf;

    void ShowWord()
    {
        current=avatar.Word;
        var e=queue[current];
        title.text=exampleCount>0 ? Meaning(e) : e.term;
        title.fontSize=title.text.Length>9 ? 18 : 23;
        string count=queue.Count>1 ? "  "+(current+1)+"/"+queue.Count : "";
        type.text=(exampleCount>0 && match==null ? "未确认" : "人物演示")+count;
        if (e.term.StartsWith("星期",StringComparison.Ordinal)) { hint.text="右手做数形，碰左掌"; return; }
        if (e.term.EndsWith("月",StringComparison.Ordinal) && e.category=="时间日期")
        {
            hint.text="右手做数形下划\n不同于部分对照示范";
            return;
        }
        switch (e.term)
        {
            case "你好": case "您好": hint.text=avatar.TimeInWord<1.45f ? "食指指向对方" : "收起四指，竖拇指"; break;
            case "你": hint.text="食指指向对方"; break;
            case "姓名": hint.text="右食指依次划过\n左手中指至小指"; break;
            case "什么": case "哪里": hint.text="食指竖起，左右摆动"; break;
            default: hint.text=e.note; break;
        }
    }

    void StartClip()
    {
        StopVideo();
        bool local=avatar && queue.All(avatar.Supports);
        mode.gameObject.SetActive(local);
        mode.GetComponentInChildren<Text>().text=reference ? "人物演示" : queue.Any(w=>w.kind=="online") ? "联网对照" : "真人对照";
        Place(mode.GetComponent<RectTransform>(),reference ? width-125 : 18,
            reference ? 105 : textPanel.rect.height-129,reference ? 107 : 88,44);
        Place(type.rectTransform,reference && local ? width-261 : width-157,107,139,38);
        Place(title.rectTransform,18,107,width-(reference && local ? 277 : 179),38);
        title.resizeTextForBestFit=reference && local;
        title.resizeTextMinSize=13;
        hint.resizeTextForBestFit=true;
        hint.resizeTextMinSize=12;
        hint.resizeTextMaxSize=15;
        if (!reference && local)
        {
            sideView=false;
            empty.text="";
            turn.gameObject.SetActive(true);
            Place(hint.rectTransform,110,textPanel.rect.height-129,width-220,44);
            play.interactable=replay.interactable=speed.interactable=true;
            playText.text="暂停";
            speedText.text=slow ? "恢复原速" : "半速播放";
            avatar.Play(queue);
            ShowWord();
            return;
        }
        SignEntry e=queue[current];
        bool greeting=e.recognition_id=="9001";
        framing.gameObject.SetActive(greeting);
        SetFraming();
        title.text=exampleCount>0 ? Meaning(e) : e.term;
        title.fontSize=title.text.Length>9 ? 18 : 23;
        title.resizeTextMaxSize=title.fontSize;
        string kind=e.kind=="online" ? "在线参考" : e.kind=="sequence" ? "分词示范" : e.kind=="alias" ? "相关词义" : "真人示范";
        type.text=queue.Count>1 ? $"逐词 · {kind}  {current+1}/{queue.Count}" : kind;
        if (sideView) type.text=queue.Count>1 ? $"侧面  {current+1}/{queue.Count}" : "侧面 · "+kind;
        if (exampleCount>0) type.text=(match==null ? "未确认" : "示范对照")+(sideView ? " · 侧面" : " · 正面");
        hint.text=e.kind=="sequence" ? e.gloss+"\n"+e.note : e.note;
        if (exampleCount>0 && e.recognition_id=="0477") hint.text=words["快"].note;
        if (exampleCount>0 && e.recognition_id=="6304") hint.text=words["数量"].note;
        if (sideView && e.recognition_id=="1188") hint.text="另一位示范者\n留意两次按胸的动作";
        if (sideView && e.recognition_id=="1902") hint.text="另一位示范者\n留意小指两次靠近胸口";
        if (sideView && e.recognition_id=="1201") hint.text="另一位示范者\n留意摇头，片中下划次数不清";
        if (sideView && e.recognition_id=="5094") hint.text="可用半速播放\n留意双手收回后再次前按";
        angle.gameObject.SetActive(e.side);
        if (e.side) angle.GetComponentInChildren<Text>().text=sideView ? "看正面" : "看侧面";
        float inset=greeting ? 92 : 0;
        Place(hint.rectTransform,18+inset,textPanel.rect.height-129,width-36-inset-(e.side ? 98 : 0),44);
        empty.text="加载中";
        if (e.kind=="online")
        {
            player.source=VideoSource.Url;
            player.url=e.video_file;
        }
        else
        {
            player.source=VideoSource.VideoClip;
            player.clip=sideView ? e.side : e.clip;
        }
        player.isLooping=queue.Count==1 && e.kind!="online";
        player.playbackSpeed=slow ? .5f : 1;
        playText.text="暂停";
        speedText.text=slow ? "恢复原速" : "半速播放";
        waitUntil=Time.unscaledTime+10;
        player.Play();
    }

    void Frame(VideoPlayer source,long index)
    {
        if(Animating || !source.texture || queue.Count==0 || cameraMode) return;
        video.texture=source.texture;
        if (queue[current].recognition_id=="9001")
        {
            // Both cuts contain six frames of 你 followed by nine of 好.
            string cue=index<6 ? "第一步  你\n伸出食指，指向对方" : "第二步  好\n收起食指，竖起拇指";
            if (hint.text!=cue) hint.text=cue;
        }
        if(waitUntil==0) return;
        float ratio=(float)source.texture.width/source.texture.height;
        float size=playerBox.rect.width;
        video.rectTransform.sizeDelta=ratio>1 ? new Vector2(size,size/ratio) : new Vector2(size*ratio,size);
        waitUntil=0;
        empty.text="";
        video.enabled=true;
        Debug.Log("SYFANYI VIDEO_READY");
        play.interactable=replay.interactable=true;
        speed.interactable=source.canSetPlaybackSpeed;
    }

    void Failed(string reason)
    {
        StopVideo();
        mode.gameObject.SetActive(reference && avatar && queue.Count>0 && queue.All(avatar.Supports));
        empty.text=reason;
        replay.interactable=queue.Count>0;
    }

    void Ended(VideoPlayer source)
    {
        if (Animating || queue.Count==0 || cameraMode) return;
        if (queue.Count==1)
        {
            if (queue[0].kind=="online")
            {
                play.interactable=speed.interactable=false;
                playText.text="已结束";
            }
            return;
        }
        current=(current+1)%queue.Count;
        sideView=false;
        StartClip();
    }

    void Replay() { if (queue.Count>1) sideView=false; current=0; StartClip(); }

    void TogglePlay()
    {
        paused=!paused;
        if (!Animating) { if(paused) player.Pause(); else player.Play(); }
        playText.text=paused ? "继续" : "暂停";
        speedText.text=CanStep ? "下一帧" : slow ? "恢复原速" : "半速播放";
        speed.interactable=Animating || (CanStep ? player.frame+1<(long)player.frameCount : player.canSetPlaybackSpeed);
    }

    bool CanStep => paused && (Animating || player.source==VideoSource.VideoClip && player.canSetTime);

    void SpeedOrStep()
    {
        if (CanStep)
        {
            if (Animating) { avatar.Seek(avatar.Clock+1f/24); ShowWord(); }
            else player.frame+=1;
            return;
        }
        slow=!slow;
        if (!Animating) player.playbackSpeed=slow ? .5f : 1;
        speedText.text=slow ? "恢复原速" : "半速播放";
    }

    static void Style(Button button,bool active)
    {
        button.image.color=active ? Blue : Wash;
        button.GetComponentInChildren<Text>().color=active ? Paper : Muted;
    }

    static RectTransform Box(Transform parent,string name,Color color)
    {
        var rect=Area(parent,name,0,0,0,0);
        rect.gameObject.AddComponent<Image>().color=color;
        return rect;
    }

    static RawImage Display(Transform parent,string name)
    {
        var rect=Area(parent,name,0,0,0,0);
        rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);
        rect.anchoredPosition=Vector2.zero;
        var image=rect.gameObject.AddComponent<RawImage>();
        image.raycastTarget=false;
        image.enabled=false;
        return image;
    }

    static RectTransform Area(Transform parent,string name,float x,float y,float w,float h)
    {
        var rect=new GameObject(name,typeof(RectTransform)).GetComponent<RectTransform>();
        rect.SetParent(parent,false);
        Place(rect,x,y,w,h);
        return rect;
    }

    static void Place(RectTransform rect,float x,float y,float w,float h)
    {
        rect.anchorMin=rect.anchorMax=new Vector2(0,1);
        rect.anchoredPosition=new Vector2(x+w/2,-y-h/2);
        rect.sizeDelta=new Vector2(w,h);
    }

    Text Label(Transform parent,string content,float x,float y,float w,float h,int size,Color color,
        bool bold=false,TextAnchor align=TextAnchor.MiddleLeft)
    {
        var label=Area(parent,"Text",x,y,w,h).gameObject.AddComponent<Text>();
        label.font=chineseFont;
        label.fontSize=size;
        label.fontStyle=bold ? FontStyle.Bold : FontStyle.Normal;
        label.color=color;
        label.text=content;
        label.alignment=align;
        label.supportRichText=false;
        label.raycastTarget=false;
        return label;
    }

    Button ButtonAt(Transform parent,string text,float x,float y,float w,float h,Color bg,Color fg,Action action)
    {
        var rect=Box(parent,"Button "+text,bg);
        Place(rect,x,y,w,h);
        var button=rect.gameObject.AddComponent<Button>();
        button.transition=Selectable.Transition.None;
        button.targetGraphic=rect.GetComponent<Image>();
        button.onClick.AddListener(()=>action());
        rect.gameObject.AddComponent<TouchFeedback>();
        Label(rect,text,0,0,w,h,16,fg,true,TextAnchor.MiddleCenter);
        return button;
    }
}
