using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Video;
using System.Linq;

[InitializeOnLoad]
public static class SignPlaybackCheck
{
    const string Pending = "SignPlaybackCheck.Pending";
    static int stage;
    static long pausedFrame;
    static int checkedClips;
    static int checkedSides;
    static bool checkingSide;
    static bool sawFirstStep;
    static bool sawLamp;
    static bool compared;
    static bool timeChecked;
    static bool sharedChecked;
    static bool questionChecked;
    static int singleChecked;
    static SignAppController.SignEntry[] local;
    static double deadline;

    static SignPlaybackCheck()
    {
        if (SessionState.GetBool(Pending,false)) Watch();
    }

    public static void Run()
    {
        EditorSceneManager.OpenScene("Assets/Scenes/Main.unity");
        SessionState.SetBool(Pending,true);
        Watch();
        EditorApplication.EnterPlaymode();
    }

    static void Watch()
    {
        deadline = EditorApplication.timeSinceStartup + 60;
        EditorApplication.update -= Check;
        EditorApplication.update += Check;
    }

    static bool FramingChecks()
    {
        if (!SignCamera.CaptureHint(7,7).Contains("太少") ||
            !SignCamera.CaptureHint(8,7).Contains("双肩") ||
            SignCamera.CaptureHint(8,8)!=null) return false;
        var pose=new float[132];
        pose[47]=pose[51]=1;
        pose[45]=pose[49]=.42f;
        bool Suggest(float center,float span,float aspect,string expected)
        {
            pose[44]=center+span*.5f;
            pose[48]=center-span*.5f;
            return SignCamera.FramingHint(pose,aspect).Contains(expected);
        }
        if (!SignCamera.FramingHint(System.Array.Empty<float>(),.75f).Contains("双肩") ||
            !Suggest(.5f,.26f,.75f,"合适") || !Suggest(.5f,.51f,.75f,"后退") ||
            !Suggest(.5f,.12f,.75f,"靠近") || !Suggest(.78f,.26f,.75f,"中央") ||
            !Suggest(.5f,.16f,1.6f,"合适")) return false;
        pose[46]=.3f;
        if (!Suggest(.5f,.12f,.75f,"转身") || !Suggest(.5f,.09f,1.6f,"转身") ||
            !Suggest(.5f,.25f,.75f,"合适")) return false;
        pose[46]=0;
        pose[45]=pose[49]=.15f;
        if (!Suggest(.5f,.26f,.75f,"向上") || !Suggest(.5f,.16f,1.6f,"向上")) return false;
        pose[45]=pose[49]=.8f;
        if (!Suggest(.5f,.26f,.75f,"向下") || !Suggest(.5f,.16f,1.6f,"向下")) return false;
        pose[45]=.54f;
        pose[49]=.42f;
        if (!Suggest(.5f,.26f,.75f,"摆正")) return false;
        pose[51]=.3f;
        return SignCamera.FramingHint(pose,.75f).Contains("双肩");
    }

    static void Check()
    {
        if (EditorApplication.timeSinceStartup > deadline) { Finish($"Timeout at stage {stage}, checked {checkedClips} clips"); return; }
        if (!EditorApplication.isPlaying || !GameObject.Find("Main")) return;
        var controller = UnityEngine.Object.FindAnyObjectByType<SignAppController>();
        var player = controller.GetComponent<VideoPlayer>();
        if (stage==0 && UnityEngine.Object.FindAnyObjectByType<SignAnimator>())
        {
            controller.Translate("你好");
            GameObject.Find("Button 真人对照").GetComponent<Button>().onClick.Invoke();
            return;
        }
        if (stage == 13)
        {
            if (!player.isPlaying || player.frame<1) return;
            if (player.clip.name=="3299") { sawLamp=true; return; }
            if (!sawLamp || player.clip.name!="5421" ||
                !GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text.EndsWith("2/2")))
            { Finish("Wrong video order for 电灯多少钱"); return; }
            Debug.Log("Verified phrase playback and price order");
            controller.Translate("你好谢谢");
            stage=2;
            return;
        }
        if (stage == 12)
        {
            if (EditorApplication.timeSinceStartup>deadline-1)
            { Finish($"Frame step from {pausedFrame} reached {player.frame}, paused {player.isPaused}"); return; }
            if (player.frame==pausedFrame) return;
            var step=GameObject.Find("Button 慢放").GetComponent<Button>();
            if (!step.interactable) return;
            if (!player.isPaused || player.frame!=pausedFrame+1)
            { Finish("Paused video did not move exactly one frame"); return; }
            GameObject.Find("Button 暂停").GetComponent<Button>().onClick.Invoke();
            if (step.GetComponentInChildren<Text>().text!="半速播放")
            { Finish("Speed control did not return"); return; }
            deadline=EditorApplication.timeSinceStartup+60;
            Debug.Log("Verified single frame step on greeting");
            stage=1;
            controller.Translate("不明白");
            return;
        }
        if (stage == 9)
        {
            var image=GameObject.Find("Sign").GetComponent<RawImage>();
            if (!player.isPlaying || player.frame < 1 || !image.enabled || !image.texture) return;
            var entry=local[checkedClips];
            bool startsSide=entry.recognition_id=="9001";
            bool isSide=checkingSide!=startsSide;
            var crop=startsSide ? new Rect(isSide ? .04296875f : .125f,.21875f,.75f,.75f) : new Rect(0,0,1,1);
            var framing=GameObject.Find("Button 看全幅");
            if (image.uvRect!=crop || (framing!=null)!=startsSide)
            { Finish("Unexpected framing " + entry.term); return; }
            if (startsSide)
            {
                framing.GetComponent<Button>().onClick.Invoke();
                if (image.uvRect!=new Rect(0,0,1,1) || framing.GetComponentInChildren<Text>().text!="放大手势")
                { Finish("Full frame missing"); return; }
                framing.GetComponent<Button>().onClick.Invoke();
                if (image.uvRect!=crop || framing.GetComponentInChildren<Text>().text!="看全幅")
                { Finish("Zoom lost the current angle"); return; }
            }
            if (player.clip != (isSide ? entry.side : entry.clip) || image.texture.width!=256 || image.texture.height!=256)
            { Finish("Wrong local video " + local[checkedClips].term); return; }
            var angle=GameObject.Find("Button 看侧面");
            if ((angle!=null)!=(entry.side!=null)) { Finish("Wrong angle visibility " + entry.term); return; }
            if (entry.side && !checkingSide)
            {
                if (angle.GetComponentInChildren<Text>().text!=(startsSide ? "看正面" : "看侧面")) { Finish("Stale side view"); return; }
                checkingSide=true;
                angle.GetComponent<Button>().onClick.Invoke();
                return;
            }
            if (checkingSide)
            {
                if (angle.GetComponentInChildren<Text>().text!=(startsSide ? "看侧面" : "看正面") || (isSide && player.clip.name!=entry.recognition_id))
                { Finish("Wrong reverse angle button " + entry.term); return; }
                bool changedSigner=entry.recognition_id=="1188" || entry.recognition_id=="1902" || entry.recognition_id=="1201";
                if (changedSigner!=GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text.StartsWith("另一位示范者")))
                { Finish("Incorrect side performer note " + entry.term); return; }
                angle.GetComponent<Button>().onClick.Invoke();
                if (player.clip!=(startsSide ? entry.side : entry.clip)) { Finish("Failed to restore initial angle"); return; }
                checkedSides++;
                checkingSide=false;
            }
            checkedClips++;
            if (checkedClips%50==0 || checkedClips==local.Length) Debug.Log("Verified local playback " + checkedClips);
            if (checkedClips == local.Length)
            {
                Debug.Log("Verified side playback " + checkedSides);
                Finish(checkedSides==73 ? null : "Incorrect side entry count");
                return;
            }
            deadline=EditorApplication.timeSinceStartup+15;
            controller.Translate(local[checkedClips].term);
            return;
        }
        if (stage >= 4)
        {
            if (!GameObject.Find("Main").GetComponent<CanvasGroup>().interactable) return;
            switch(stage++)
            {
                case 4:
                    if (!GameObject.Find("Words") || player.isPlaying) { Finish("Library failed"); return; }
                    if (!GameObject.Find("Words").GetComponentsInChildren<Text>().Any(t=>t.text.StartsWith("全部词  320 条")))
                    { Finish("Supplementary phrases missing from library"); return; }
                    GameObject.Find("Button 识别词").GetComponent<Button>().onClick.Invoke();
                    break;
                case 5:
                    var texts = GameObject.Find("Words").GetComponentsInChildren<Text>();
                    if (!texts.Any(t=>t.text.StartsWith("识别词  260 条"))) { Finish("Wrong recognition list"); return; }
                    GameObject.Find("Button 下一页").GetComponent<Button>().onClick.Invoke();
                    break;
                case 6:
                    if (!FramingChecks()) { Finish("Incorrect framing guidance"); return; }
                    Debug.Log("Verified camera framing guidance");
                    if (!GameObject.Find("Words").GetComponentsInChildren<Text>().Any(t=>t.text.EndsWith("2 / 15")))
                    { Finish("Page mismatch"); return; }
                    GameObject.Find("Button 手语识别").GetComponent<Button>().onClick.Invoke();
                    break;
                case 7:
                    if (!GameObject.Find("Recognition") || controller.GetComponent<SignCamera>().Opening)
                    { Finish("Camera panel failed"); return; }
                    var result=controller.GetComponent<SignCamera>().result;
                    void show(string id,float score) => result(id,score,null);
                    show("1325",.93f);
                    if(controller.SpokenText!="谢谢" || !GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text=="谢谢" && t.fontSize==24))
                    { Finish("Missing caption or speech request"); return; }
                    var voice=GameObject.Find("Button 播报开").GetComponent<Button>();
                    voice.onClick.Invoke();
                    show("1325",.91f);
                    if(controller.SpokenText!=null) { Finish("Voice disabled"); return; }
                    voice.onClick.Invoke();
                    show("2009",.7f);
                    if(controller.SpokenText!=null) { Finish("Ambiguous word spoken"); return; }
                    result("9001",.9f,"你好");
                    if(controller.SpokenText!="你好") { Finish("Greeting speech missing"); return; }
                    Debug.Log("Verified captions, speech requests, mute and ambiguity");
                    var hand=GameObject.Find("Button 惯用右手").GetComponent<Button>();
                    hand.onClick.Invoke();
                    if (!controller.GetComponent<SignCamera>().LeftHanded || hand.GetComponentInChildren<Text>().text!="惯用左手")
                    { Finish("Left hand selection failed"); return; }
                    hand.onClick.Invoke();
                    if (controller.GetComponent<SignCamera>().LeftHanded) { Finish("Right hand selection failed"); return; }
                    foreach (var pair in new[]{("0881","害怕"),("5513","多少"),("1325","好"),("2092","谢谢"),
                        ("2310","起床"),("5716","热"),("1779","贵"),("4489","知道"),("3587","完成"),
                        ("1830","不是"),("6514","睡觉"),("3185","困"),("0396","妈妈"),("2832","爸爸"),("5421","钱"),("3505","价格"),
                        ("5128","祝福"),("1062","恭喜"),("2462","不喜欢"),("1201","喜欢"),("3556","十二月"),("2958","不能"),("3670","下班"),
                        ("0198","不是"),("4758","第二"),("0963","头"),("5575","他"),("1925","那里"),("6418","身体"),
                        ("3993","卖"),("6254","买"),("1928","我们"),("0488","我"),
                        ("3388","二"),("2694","吃饭"),("2455","辛苦"),("0911","累"),("1188","难过")})
                    {
                        show(pair.Item1,.7f);
                        var choice=GameObject.Find("Button 对照1");
                        if (!choice || !choice.GetComponentInChildren<Text>().text.Contains(pair.Item2) ||
                            (GameObject.Find("Button 对照2")!=null)!=(pair.Item2=="不是") || !GameObject.Find("Button 回看示范").GetComponent<Button>().interactable)
                        { Finish("Missing contrast " + pair.Item1); return; }
                    }
                    show("2009",.7f);
                    if (GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text!="没关系" ||
                        GameObject.Find("Button 对照2").GetComponentInChildren<Text>().text!="没有关联" ||
                        GameObject.Find("Button 回看示范").GetComponent<Button>().interactable ||
                        !GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>
                            t.text.Contains("未确认") && t.text.Contains("拉开两次") && !t.text.Contains("匹配分")))
                    { Finish("Related signs need both examples without a prediction"); return; }
                    show("3439",.7f);
                    if (!GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("表情和语境")) ||
                        !GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text.EndsWith("是") ||
                        !GameObject.Find("Button 对照2").GetComponentInChildren<Text>().text.EndsWith("是不是"))
                    { Finish("Missing negative or question contrast"); return; }
                    foreach (var meaning in new[]{("0477","快 / 马上 / 快一点"),("0109","什么 / 哪里"),("6304","数量 / 多少")})
                    {
                        show(meaning.Item1,.7f);
                        if (!GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains(meaning.Item2)))
                        { Finish("Missing meaning " + meaning.Item2); return; }
                    }
                    show("0109",.7f);
                    if (GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text!="哪些" ||
                        GameObject.Find("Button 对照2").GetComponentInChildren<Text>().text!="哪几个" ||
                        !GameObject.Find("Button 回看示范").GetComponent<Button>().interactable)
                    { Finish("Missing question examples"); return; }
                    Debug.Log("Verified shared meanings and question contrasts");
                    Debug.Log("Verified handedness and contrast choices");
                    show("5648",.7f);
                    if (!GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("客户 / 客厅")))
                    { Finish("Missing shared meaning"); return; }
                    if (!sharedChecked)
                    {
                        stage=14;
                        GameObject.Find("Button 回看示范").GetComponent<Button>().onClick.Invoke();
                        break;
                    }
                    show("1931",.7f);
                    if (!GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("容易弯食指两次")))
                    { Finish("Missing finger motion guidance"); return; }
                    show("5742",.7f);
                    if (!GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("你指向对方，那里朝地点点两下")))
                    { Finish("Missing pointing guidance"); return; }
                    show(null,0);
                    if (GameObject.Find("Button 回看示范").GetComponent<Button>().interactable)
                    { Finish("Review enabled for rejected gesture"); return; }
                    if (singleChecked<5)
                    {
                        var captureCheck=controller.GetComponent<SignCamera>();
                        if (singleChecked==0) captureCheck.suggest("3153");
                        else if (singleChecked>=3)
                        {
                            captureCheck.partialWord("0198");
                            if (GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text!="是" ||
                                GameObject.Find("Button 对照2").GetComponentInChildren<Text>().text!="十" ||
                                !GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("未确认") && t.text.Contains("叠指下顿")))
                            { Finish("Missing partial affirmative contrast"); return; }
                            captureCheck.partialWord(singleChecked==3 ? "0109" : "2498");
                            string names=singleChecked==3 ? "什么/哪里" : "可以/能";
                            bool question=singleChecked==3;
                            if (GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text!=(question ? names : "看相似示范 · "+names) ||
                                (question ? GameObject.Find("Button 对照2").GetComponentInChildren<Text>().text!="哪些" ||
                                    GameObject.Find("Button 对照3").GetComponentInChildren<Text>().text!="哪几个" : GameObject.Find("Button 对照2")!=null) ||
                                GameObject.Find("Button 回看示范").GetComponent<Button>().interactable ||
                                !GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("未确认") && t.text.Contains("片段")))
                            { Finish("Partial word shown as a match " + names); return; }
                        }
                        else
                        {
                            var partial=singleChecked==1 ? "你好" : "早上好";
                            captureCheck.partialGreeting(partial);
                            if (GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text!="看相似示范 · "+partial ||
                                GameObject.Find("Button 回看示范").GetComponent<Button>().interactable ||
                                !GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("未确认") && t.text.Contains(partial)))
                            { Finish("Unconfirmed greeting shown as a result " + partial); return; }
                        }
                        stage=16;
                        GameObject.Find("Button 对照1").GetComponent<Button>().onClick.Invoke();
                        break;
                    }
                    if (!questionChecked)
                    {
                        var suggest=controller.GetComponent<SignCamera>().suggest;
                        suggest("3153");
                        if (GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text!="看相似示范 · 生病" ||
                            GameObject.Find("Button 对照2") || GameObject.Find("Button 回看示范").GetComponent<Button>().interactable)
                        { Finish("Unconfirmed sign shown as a match"); return; }
                        foreach (var pair in new[]{("3388","吃饭/饭","二","向嘴边拨"),("2455","累","辛苦/辛苦了","嘴边捻指"),
                                                   ("1188","害怕","难过","胸前绕圈")})
                        {
                            suggest(pair.Item1);
                            if (GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text!=pair.Item2 ||
                                GameObject.Find("Button 对照2").GetComponentInChildren<Text>().text!=pair.Item3 ||
                                GameObject.Find("Button 回看示范").GetComponent<Button>().interactable ||
                                !GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>
                                    t.text.Contains("未确认") && t.text.Contains(pair.Item4) && !t.text.Contains("匹配分")))
                            { Finish("Contradictory movement shown as a prediction " + pair.Item1); return; }
                        }
                        Debug.Log("Verified mouth and chest trajectory comparisons");
                        suggest("5742");
                        if (GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text!="那里" ||
                            GameObject.Find("Button 对照2").GetComponentInChildren<Text>().text!="你" ||
                            GameObject.Find("Button 回看示范").GetComponent<Button>().interactable)
                        { Finish("Short pointing motion needs both examples"); return; }
                        suggest("3439");
                        if (GameObject.Find("Button 对照2").GetComponentInChildren<Text>().text!="是不是")
                        { Finish("Missing question in suggested example"); return; }
                        controller.GetComponent<SignCamera>().partialGreeting("你好");
                        if (GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text!="看相似示范 · 你好" ||
                            !GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("未确认") &&
                                t.text.Contains("片段可能有") && t.text.Contains("食指朝向") && t.text.Contains("赞许")) ||
                            GameObject.Find("Button 对照2") || GameObject.Find("Button 回看示范").GetComponent<Button>().interactable)
                        { Finish("Local greeting shown as a full match"); return; }
                        show(null,0);
                        if (GameObject.Find("Button 对照1")) { Finish("Stale example"); return; }
                        Debug.Log("Verified single example and local greeting");
                        var options=controller.GetComponent<SignCamera>().compare;
                        foreach (var pair in new[]{("6304","2133","张开五指交替动","麻烦/麻烦你"),
                                                   ("2659","6149","左右轻晃","卫生间/厕所"),
                                                   ("3903","3153","指尖按腕","生病"),
                                                   ("2102","1284","再搭屋顶","医院"),
                                                   ("1167","1879","食指贴下唇","水"),
                                                   ("6571","2441","先指侧方","他们"),
                                                   ("4466","2187","捏指往后","刚才"),
                                                   ("6618","5716","现在下移","高兴/开心"),
                                                   ("2832","5504","竖食指贴唇","一"),
                                                   ("1658","0198","叠指停住","是"),
                                                   ("0317","5610","收一下或两下","需要"),
                                                   ("5984","1682","嘴边左右晃","疼")})
                        {
                            options(new[]{pair.Item1,pair.Item2});
                            if (GameObject.Find("Button 对照2").GetComponentInChildren<Text>().text!=pair.Item4 ||
                                !GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>
                                    t.text.Contains("尚未确认") && t.text.Contains(pair.Item3)))
                            { Finish("Missing comparison " + pair.Item1); return; }
                        }
                        options(new[]{"0109","0999"});
                        if (GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text!="什么/哪里")
                        { Finish("Ambiguous location lost a meaning"); return; }
                        foreach (var pair in new[]{("0198","是向下一顿"),("1830","同事分指再碰拳")})
                        {
                            options(new[]{pair.Item1,"3439"});
                            if (!GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>
                                t.text.Contains("尚未确认") && t.text.Contains("表情") && t.text.Contains(pair.Item2)))
                            { Finish("Missing negative candidate guidance " + pair.Item1); return; }
                        }
                        options(new[]{"3439","0198"});
                        if (!GameObject.Find("Button 对照3") ||
                            GameObject.Find("Button 对照3").GetComponentInChildren<Text>().text!="是不是" ||
                            !GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("尚未确认") &&
                                t.text.Contains("表情") && t.text.Contains("是向下一顿")))
                        { Finish("Question example missing from uncertain pair"); return; }
                        Debug.Log("Verified negative candidate motion and expression guidance");
                        stage=15;
                        GameObject.Find("Button 对照3").GetComponent<Button>().onClick.Invoke();
                        break;
                    }
                    if (!compared)
                    {
                        var compare=controller.GetComponent<SignCamera>().compare;
                        compare(new[]{"2092","1325"});
                        if (!GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("尚未确认") && t.text.Contains("谢谢向前弯两次")) ||
                            !GameObject.Find("Button 对照1").GetComponentInChildren<Text>().text.Contains("好") ||
                            !GameObject.Find("Button 对照2").GetComponentInChildren<Text>().text.Contains("谢谢") ||
                            GameObject.Find("Button 回看示范").GetComponent<Button>().interactable)
                        { Finish("Ambiguous result presented as a match"); return; }
                        show(null,0);
                        if (GameObject.Find("Button 对照1")) { Finish("Stale comparisons"); return; }
                        compare(new[]{"2092","1325"});
                        stage=10;
                        GameObject.Find("Button 对照2").GetComponent<Button>().onClick.Invoke();
                        break;
                    }
                    foreach (string term in new[]{"你好","早上好","下午好","晚上好"})
                    {
                        result("9001",.8f,term);
                        var labels=GameObject.Find("Recognition").GetComponentsInChildren<Text>();
                        if (!labels.Any(t=>t.text.Contains($"可能是「{term}」")) ||
                            (term=="你好" && !labels.Any(t=>t.text.Contains("指向对方再竖拇指") && t.text.Contains("赞许"))) ||
                            !labels.Any(t=>t.text==$"看「{term}」") ||
                            labels.Count(t=>t.text==term)!=1 || !labels.Any(t=>t.text==term && t.fontSize==24) ||
                            controller.SpokenText!=term)
                        { Finish("Wrong greeting review " + term); return; }
                    }
                    Debug.Log("Verified four greeting choices");
                    show("9001",.8f);
                    if (!GameObject.Find("Recognition").GetComponentsInChildren<Text>().Any(t=>t.text.Contains("可能是问候")) ||
                        GameObject.Find("Button 对照3").GetComponentInChildren<Text>().text!="晚上好")
                    { Finish("Missing greeting guidance"); return; }
                    if (!timeChecked)
                    {
                        stage=11;
                        GameObject.Find("Button 对照2").GetComponent<Button>().onClick.Invoke();
                        break;
                    }
                    GameObject.Find("Button 回看示范").GetComponent<Button>().onClick.Invoke();
                    break;
                case 14:
                    stage=14;
                    if (!player.isPlaying || player.frame<1) return;
                    if (player.clip.name!="5648" ||
                        !GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text=="客户 / 客厅"))
                    { Finish("Review lost a shared meaning"); return; }
                    sharedChecked=true;
                    stage=7;
                    GameObject.Find("Button 手语识别").GetComponent<Button>().onClick.Invoke();
                    break;
                case 16:
                    stage=16;
                    if (!player.isPlaying || player.frame<1) return;
                    string word=new[]{"生病","你好","早上好","什么","可以"}[singleChecked];
                    string shortcut=singleChecked==3 ? "什么/哪里" : singleChecked==4 ? "可以/能" : word;
                    if (player.clip.name!=new[]{"3153","1925-2092","1224-2092","0109","2498"}[singleChecked] ||
                        !GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text=="未确认 · 正面") ||
                        GameObject.Find("Button 你好").GetComponentInChildren<Text>().text!=shortcut ||
                        (singleChecked==3 ? GameObject.Find("Button 谢谢").GetComponentInChildren<Text>().text!="哪些" ||
                            GameObject.Find("Button 再见").GetComponentInChildren<Text>().text!="哪几个" : GameObject.Find("Button 谢谢")!=null))
                    { Finish("Lost single example or its uncertainty " + word); return; }
                    if (word=="早上好")
                    {
                        if (GameObject.Find("Button 看侧面") || GameObject.Find("Button 看全幅"))
                        { Finish("Stale controls on morning greeting"); return; }
                        Debug.Log("Verified uncertain morning playback");
                    }
                    else
                    {
                        GameObject.Find("Button 看侧面").GetComponent<Button>().onClick.Invoke();
                        if (player.clip!=controller.catalog.First(e=>e.term==word).side ||
                            !GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text=="未确认 · 侧面"))
                        { Finish("Angle switch confirmed an uncertain sign"); return; }
                        Debug.Log("Verified uncertain playback and side view " + word);
                    }
                    singleChecked++;
                    stage=7;
                    GameObject.Find("Button 手语识别").GetComponent<Button>().onClick.Invoke();
                    break;
                case 15:
                    stage=15;
                    if (!player.isPlaying || player.frame<1) return;
                    if (player.clip.name!="2384" ||
                        !GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text.StartsWith("未确认")))
                    { Finish("Question playback lost uncertainty"); return; }
                    GameObject.Find("Button 你好").GetComponent<Button>().onClick.Invoke();
                    if (player.clip.name!="3439") { Finish("Lost negative candidate"); return; }
                    GameObject.Find("Button 谢谢").GetComponent<Button>().onClick.Invoke();
                    if (player.clip.name!="0198") { Finish("Lost affirmative candidate"); return; }
                    Debug.Log("Verified shared sign review and three uncertain examples");
                    questionChecked=true;
                    stage=7;
                    GameObject.Find("Button 手语识别").GetComponent<Button>().onClick.Invoke();
                    break;
                case 11:
                    stage=11;
                    if (!player.isPlaying || player.frame<1) return;
                    if (player.clip.name!="3645-2092") { Finish("Wrong afternoon greeting"); return; }
                    if (GameObject.Find("Button 帮助").GetComponentInChildren<Text>().text!="晚上好")
                    { Finish("Missing time shortcuts"); return; }
                    GameObject.Find("Button 你好").GetComponent<Button>().onClick.Invoke();
                    if (player.clip.name!="1925-2092") { Finish("Cannot compare greetings"); return; }
                    timeChecked=true;
                    stage=7;
                    GameObject.Find("Button 手语识别").GetComponent<Button>().onClick.Invoke();
                    break;
                case 10:
                    stage=10;
                    if (!player.isPlaying || player.frame<1) return;
                    if (player.clip.name!="1325" || player.clip.frameCount!=20)
                    { Finish("Wrong comparison clip"); return; }
                    if (!GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text.StartsWith("未确认")) ||
                        GameObject.Find("Button 再见") || GameObject.Find("Button 你好").GetComponentInChildren<Text>().text!="好")
                    { Finish("Uncertain pair lost in playback"); return; }
                    GameObject.Find("Button 你好").GetComponent<Button>().onClick.Invoke();
                    if (player.clip.name!="2092") { Finish("Wrong first candidate"); return; }
                    GameObject.Find("Button 谢谢").GetComponent<Button>().onClick.Invoke();
                    if (player.clip.name!="1325") { Finish("Wrong second candidate"); return; }
                    controller.Translate("我");
                    if (player.clip.name!="1928" || !GameObject.Find("Button 再见") ||
                        GameObject.Find("Button 你好").GetComponentInChildren<Text>().text!="你好")
                    { Finish("Comparison state persisted into new query"); return; }
                    Debug.Log("Verified switchable comparison playback");
                    compared=true;
                    stage=7;
                    GameObject.Find("Button 手语识别").GetComponent<Button>().onClick.Invoke();
                    break;
                default:
                    stage=8;
                    if (!player.isPlaying || player.frame<1) return;
                    if (player.clip.name!="1925-2092") { Finish("Wrong review clip"); return; }
                    local=controller.catalog.Where(e=>e.clip).ToArray();
                    if (local.Length!=301) { Finish("Missing offline clips"); return; }
                    stage=9;
                    controller.Translate(local[0].term);
                    break;
            }
            return;
        }
        if (!GameObject.Find("Sign")) return;
        var output = GameObject.Find("Sign").GetComponent<RawImage>();
        if (!player.isPlaying || player.frame < 2 || !output.enabled || !output.texture) return;
        if (stage==0)
        {
            var words=GameObject.Find("Playback").GetComponentsInChildren<Text>();
            if (player.frame<6)
            {
                if (words.Any(t=>t.text.Contains("伸出食指，指向对方"))) sawFirstStep=true;
                return;
            }
            if (!sawFirstStep) return;
            if (!words.Any(t=>t.text.Contains("收起食指，竖起拇指"))) return;
            Debug.Log("Verified pointing and thumb cues in side view");
        }
        string name = player.clip.name;
        if (stage == 3 && name == "1925-2092") return;
        Debug.Log($"Playback check {stage} {name} frame {player.frame} width {output.texture.width}");
        string expected = new[]{"9001","4639","1925-2092","1325"}[stage];
        if (name != expected || output.texture.width != 256) { Finish("Bad video at stage " + stage); return; }
        switch (stage++)
        {
            case 0:
                GameObject.Find("Button 暂停").GetComponent<Button>().onClick.Invoke();
                var stepButton=GameObject.Find("Button 慢放").GetComponent<Button>();
                if (!player.isPaused || !stepButton.interactable ||
                    stepButton.GetComponentInChildren<Text>().text!="下一帧")
                { Finish("Missing frame step on greeting"); return; }
                pausedFrame=player.frame;
                var zoom=GameObject.Find("Button 看全幅").GetComponent<Button>();
                var original=output.uvRect;
                zoom.onClick.Invoke();
                if (!player.isPaused || player.frame!=pausedFrame || output.uvRect!=new Rect(0,0,1,1))
                { Finish("Full view moved paused frame"); return; }
                zoom.onClick.Invoke();
                if (!player.isPaused || player.frame!=pausedFrame || output.uvRect!=original)
                { Finish("Zoom moved paused frame"); return; }
                Debug.Log("Verified paused full frame and zoom");
                stage=12;
                deadline=EditorApplication.timeSinceStartup+12;
                stepButton.onClick.Invoke();
                break;
            case 1:
                foreach (var query in new [] {"不明白呀","谢谢，听不见","","你好 词外","你好听不见","手机会","二十一月","十二","我不吃饭","一百二","一千一百","电灯多少钱救命"})
                {
                    controller.Translate(query);
                    if (player.clip || player.isPlaying || output.enabled || output.texture || GameObject.Find("Button 看侧面") || GameObject.Find("Button 看全幅"))
                    {
                        Finish("Stale video after " + query);
                        return;
                    }
                }
                foreach (var query in new[]{("什么","0109"),("客户","5648"),("快","0477"),("数量","6304")})
                {
                    controller.Translate(query.Item1);
                    if (!player.clip || player.clip.name!=query.Item2 ||
                        !GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text==query.Item1 && t.fontSize==23))
                    { Finish("Query changed sense " + query.Item1); return; }
                }
                Debug.Log("Verified four shared queries");
                foreach (var query in new[]{("多少钱","5421"),("电灯","3299"),("一百","0831"),("一千","1996"),
                    ("是不是","2384"),("是否","2384"),("热水","6596"),("热爱","0703"),("疼爱","0956"),
                    ("想念","3330"),("思念","3330"),("怀念","3330"),("思考","4489"),
                    ("回到家","2940"),("没有关联","3423"),("水笔","5482"),("药水","6323"),("二手市场","2802"),("跳蚤市场","2802")})
                {
                    controller.Translate(query.Item1);
                    if (!player.clip || player.clip.name!=query.Item2 ||
                        GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text.StartsWith("逐词")))
                    { Finish("Incorrect fixed phrase " + query.Item1); return; }
                }
                foreach (var query in new[]{("想你","3330"),("想回家","0317"),("想 你","4489"),
                    ("想要水","0317"),("想念你","3330"),("多少 钱","6304"),("热 水","2899"),("是不是你","2384"),
                    ("一千谢谢","1996"),("多少钱谢谢","5421"),("是否你好","2384")})
                {
                    controller.Translate(query.Item1);
                    if (!player.clip || player.clip.name!=query.Item2 ||
                        !GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text.EndsWith("1/2")))
                    { Finish("Incorrect phrase boundary " + query.Item1); return; }
                }
                Debug.Log("Verified thinking, missing someone and wanting");
                controller.Translate("我不明白");
                if (!player.clip || player.clip.name!="1928" ||
                    !GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text.EndsWith("1/2")))
                { Finish("Negative word split incorrectly"); return; }
                foreach (var query in new [] {"你好，谢谢","你好　谢谢","你好谢谢"})
                {
                    controller.Translate(query);
                    if (!player.clip || player.clip.name!="1925-2092" ||
                        !GameObject.Find("Playback").GetComponentsInChildren<Text>().Any(t=>t.text=="逐词 · 分词示范  1/2"))
                    { Finish("Incorrect word boundary " + query); return; }
                }
                deadline=EditorApplication.timeSinceStartup+30;
                stage=13;
                controller.Translate("电灯多少钱");
                break;
            case 3:
                var pause = GameObject.Find("Button 暂停").GetComponent<Button>();
                pause.onClick.Invoke();
                if (!player.isPaused) { Finish("Pause failed"); return; }
                pause.onClick.Invoke();
                GameObject.Find("Button 慢放").GetComponent<Button>().onClick.Invoke();
                if (player.canSetPlaybackSpeed && player.playbackSpeed != .5f) { Finish("Speed failed"); return; }
                GameObject.Find("Button 词库").GetComponent<Button>().onClick.Invoke();
                break;
        }
    }

    static void Finish(string error)
    {
        EditorApplication.update -= Check;
        SessionState.EraseBool(Pending);
        if (error == null) Debug.Log("PLAYBACK PASS");
        else Debug.LogError("PLAYBACK FAIL " + error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}
