using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.UI;
#if UNITY_ANDROID && !UNITY_EDITOR
using UnityEngine.Android;
#endif

// Only request camera access when the user opens recognition.
public sealed class SignCamera : MonoBehaviour
{
    public RawImage preview;
    public Action<string> status;
    public Action<string,float,string> result;
    public Action<string[]> compare;
    public Action<string> suggest, partialGreeting, partialWord;
    public bool Recording { get; private set; }
    public bool Ready { get; private set; }
    public bool HandsReady { get; private set; }
    public int DetectedHands { get; private set; }
    public bool FrontFacing { get; private set; } = true;
    public bool CanSwitchCamera { get; private set; }
    public bool Opening => accepting && !Ready;
    public bool LeftHanded
    {
        get => leftHanded;
        set
        {
            if (leftHanded == value) return;
            leftHanded = value;
            if (Ready) ResetGuide();
        }
    }

    WebCamTexture cameraTexture;
    Texture2D snapshot;
    HandSkeleton skeleton;
    SignRecognizer recognizer;
    AndroidJavaObject tracker;
    Color32[] colors;
    int[] pixels;
    float opened, started, sent, aspect, lastFrame, lastPerson, lastRaised;
    bool accepting, leftHanded, armed, pendingLeft, pendingFlip;
    int stable, receivedFrames, goodFrames, pendingAngle;
    int activeFrames, handFrames;
    string lastHint;
    const float Duration = 3.6f;
    const string ShowHands = "请举起双手，掌心朝向镜头";
    readonly Queue<(float[] hands, float[] pose)> lead = new Queue<(float[],float[])>(4);

    public void Open()
    {
        Close();
        result(null,0,null);
        accepting = true;
#if UNITY_ANDROID && !UNITY_EDITOR
        if (!Permission.HasUserAuthorizedPermission(Permission.Camera))
        {
            var cb = new PermissionCallbacks();
            cb.PermissionGranted += _ => { if (accepting) StartPreview(); };
            cb.PermissionDenied += _ =>
            {
                if (!accepting) return;
                accepting = false;
                status("相机未获许可，可在系统设置中开启后重试");
            };
            status("请允许使用相机");
            Permission.RequestUserPermission(Permission.Camera, cb);
            return;
        }
#endif
        StartPreview();
    }

    public void SwitchCamera()
    {
        if (!Ready || !CanSwitchCamera) return;
        FrontFacing = !FrontFacing;
        Open();
    }

    void StartPreview()
    {
#if UNITY_ANDROID && !UNITY_EDITOR
        var devices = WebCamTexture.devices;
        if (devices.Length == 0) { accepting = false; status("未找到相机"); return; }
        int front = Array.FindIndex(devices, d => d.isFrontFacing);
        int rear = Array.FindIndex(devices, d => !d.isFrontFacing);
        CanSwitchCamera = front >= 0 && rear >= 0;
        if (!CanSwitchCamera) FrontFacing = front >= 0;
        int device = FrontFacing ? front : rear;
        status(FrontFacing ? "正在打开前置相机，请举起双手" : "正在打开后置相机，请举起双手");
        try
        {
            if (recognizer == null) recognizer = new SignRecognizer(Resources.Load<TextAsset>("SignModel").bytes);
            using (var unity = new AndroidJavaClass("com.unity3d.player.UnityPlayer"))
            using (var activity = unity.GetStatic<AndroidJavaObject>("currentActivity"))
                tracker = new AndroidJavaObject("com.syfanyi.signcompanion.HandTracker", activity);
            opened = Time.unscaledTime;
            cameraTexture = new WebCamTexture(devices[device].name, 640, 480, 24);
            cameraTexture.Play();
        }
        catch (AndroidJavaException ex) { OnError(ex); }
#else
        accepting = false;
        status("请在 Android 手机上使用相机识别");
#endif
    }

    // Restart calibration on demand. No button press is needed between words.
    public void Capture()
    {
        if (!Ready || Recording) return;
        if (!HandsReady) { status(ShowHands); return; }
        try { tracker.Call("beginCapture"); }
        catch (AndroidJavaException ex) { OnError(ex); return; }
        ResetGuide();
    }

    void ResetGuide()
    {
        Recording = HandsReady = armed = false;
        DetectedHands = stable = 0;
        lastHint = null;
        lead.Clear();
        recognizer.Reset();
        if (skeleton) skeleton.enabled = false;
        result(null,0,null);
        status(ShowHands);
    }

    public static string CaptureHint(int received, int visible)
    {
        if (received < 8) return "采集画面太少，请稍后重试";
        if (visible < 8) return "请正对相机，保持双肩完整入镜";
        return null;
    }

    // The guide only suggests a better frame. A user can start at any distance.
    public static string FramingHint(float[] pose, float aspect)
    {
        if (pose.Length == 0 || pose[47] < .5f || pose[51] < .5f)
            return "请正对相机，让双肩完整入镜";
        float dx = (pose[44] - pose[48]) * aspect;
        float dy = pose[45] - pose[49];
        float span = Mathf.Sqrt(dx*dx + dy*dy);
        float width = span / Mathf.Min(1, aspect);
        float cx = (pose[44] + pose[48]) * .5f;
        if (width > .40f) return "请稍微后退，给双手留出活动空间";
        if (width < .17f && Mathf.Abs(pose[46]-pose[50])*aspect > 2*span)
            return "请转身正对相机，露出双肩";
        if (width < .17f) return "请靠近一点，让手形更清楚";
        if (cx < .32f || cx > .68f) return "请移到画面中央";
        if (Mathf.Abs(dy) > .4663f * Mathf.Abs(dx)) return "请摆正手机，保持双肩水平";
        // Leave room above the shoulders for the face and below for lowered hands.
        float cy = (pose[45] + pose[49]) * .5f;
        if (cy < span) return "头部靠近上沿，请把镜头向上抬";
        if (1 - cy < 1.4f * span) return "双手容易出画，请把镜头向下移";
        return "距离合适，保持头部和双手入镜";
    }

    void Update()
    {
        if (tracker == null) return;
        try { Tick(); }
        catch (AndroidJavaException ex) { OnError(ex); }
    }

    void Tick()
    {
        float now = Time.unscaledTime;
        if (!Ready && now - opened > 12) { Close(); status("相机启动超时，请重试"); return; }
        if (Ready && now - lastFrame > 4) { Close(); status("相机处理超时，请重新打开"); return; }
        if (cameraTexture.width < 32 || cameraTexture.height < 32) return;
        if (!Ready)
        {
            if (!cameraTexture.didUpdateThisFrame || !tracker.Call<bool>("ready")) return;
            Ready = true;
            lastFrame = now;
            Debug.Log(FrontFacing ? "SYFANYI CAMERA_FRONT" : "SYFANYI CAMERA_REAR");
            Debug.Log("SYFANYI CAMERA_READY");
            status(ShowHands);
        }
        var hands = tracker.Call<float[]>("poll");
        // Discard late replies before they can revive an old skeleton or finish a word.
        if (hands.Length > 0 && now - sent <= .5f)
        {
            lastFrame = now;
            var pose = tracker.Call<float[]>("pose");
            if (pendingLeft == LeftHanded && pendingAngle == cameraTexture.videoRotationAngle &&
                pendingFlip == cameraTexture.videoVerticallyMirrored)
            {
                ShowFrame(hands);
                Observe(hands, pose, sent);
            }
        }
        if (now - lastFrame > .5f)
        {
            if (skeleton) skeleton.enabled = false;
            DetectedHands = stable = 0;
            if (HandsReady && now - lastFrame > 1) ResetGuide();
        }
        if (!cameraTexture.didUpdateThisFrame || now - sent < .05f || !tracker.Call<bool>("ready")) return;
        int w = cameraTexture.width, h = cameraTexture.height;
        int angle = cameraTexture.videoRotationAngle;
        bool flip = cameraTexture.videoVerticallyMirrored;
        if (colors == null || snapshot.width != w || snapshot.height != h)
        {
            if (snapshot) { Destroy(snapshot); ResetGuide(); }
            snapshot = new Texture2D(w, h, TextureFormat.RGBA32, false);
            colors = new Color32[w*h];
            pixels = new int[w*h];
        }
        if (HandsReady && (angle != pendingAngle || flip != pendingFlip)) ResetGuide();
        sent = now;
        pendingAngle = angle;
        pendingFlip = flip;
        pendingLeft = LeftHanded;
        aspect = angle == 90 || angle == 270 ? (float)h/w : (float)w/h;
        cameraTexture.GetPixels32(colors);
        MemoryMarshal.Cast<Color32,int>(colors.AsSpan()).CopyTo(pixels);
        tracker.Call("submit", pixels, w, h, angle, flip, pendingLeft, true);
    }

    // Paint the exact submitted frame beneath its landmarks. The live texture may
    // already be several frames ahead by the time the inference thread returns.
    void ShowFrame(float[] hands)
    {
        snapshot.SetPixels32(colors);
        snapshot.Apply(false);
        preview.texture = snapshot;
        preview.enabled = true;
        var rect = preview.rectTransform;
        var lens = rect.parent.GetComponent<RectTransform>();
        int w = snapshot.width, h = snapshot.height;
        bool swap = pendingAngle == 90 || pendingAngle == 270;
        float scale = Mathf.Min(lens.rect.width / (swap ? h : w), lens.rect.height / (swap ? w : h));
        rect.sizeDelta = new Vector2(w * scale, h * scale);
        rect.localRotation = Quaternion.Euler(0, 0, -pendingAngle);
        preview.uvRect = pendingFlip ? new Rect(0, 1, 1, -1) : new Rect(0, 0, 1, 1);
        if (!skeleton) skeleton = HandSkeleton.Create(lens);
        skeleton.Show(hands, (swap ? h : w)*scale, (swap ? w : h)*scale, pendingLeft);
    }

    // Match the two raised hands to different body wrists, in either detection order.
    bool BothRaised(float[] hands, float[] pose)
    {
        if (DetectedHands!=2) return false;
        float dx=(pose[44]-pose[48])*aspect, dy=pose[45]-pose[49];
        float span=Mathf.Sqrt(dx*dx+dy*dy);
        float limit=(pose[45]+pose[49])*.5f+span;
        if (pose[61]>=limit || pose[65]>=limit || hands[4]>=limit || hands[69]>=limit) return false;
        if (Mathf.Abs(hands[3]-hands[68])+Mathf.Abs(hands[4]-hands[69])<=.06f) return false;
        bool AtWrist(int hand,int wrist)
        {
            float x=(hands[hand]-pose[wrist])*aspect, y=hands[hand+1]-pose[wrist+1];
            return x*x+y*y < .62f*.62f*span*span;
        }
        return (AtWrist(3,60) && AtWrist(68,64)) || (AtWrist(3,64) && AtWrist(68,60));
    }

    void Observe(float[] hands, float[] pose, float now)
    {
        DetectedHands = (int)hands[0];
        bool visible = pose.Length > 0 && pose[47] >= .5f && pose[51] >= .5f;
        if (!HandsReady)
        {
            bool both = visible && BothRaised(hands,pose);
            stable = both ? stable+1 : 0;
            if (stable >= 3)
            {
                HandsReady = true;
                lastPerson = now;
                Debug.Log("SYFANYI HANDS_READY");
                status("已识别双手，请先放下双手");
                return;
            }
            string hint = both ? "已看到双手，请保持" : FramingHint(pose, aspect);
            if (!both) hint = (DetectedHands == 1 ? "还差一只手，请举起双手" : ShowHands)
                + (hint == "距离合适，保持头部和双手入镜" ? "" : "\n" + hint);
            if (hint == lastHint) status(hint);
            lastHint = hint;
            return;
        }
        if (!visible)
        {
            if (now-lastPerson > 1) ResetGuide();
            else if (Recording) receivedFrames++;
            return;
        }
        lastPerson = now;
        float dx = (pose[44] - pose[48]) * aspect, dy = pose[45] - pose[49];
        float span = Mathf.Sqrt(dx*dx + dy*dy);
        float wrist = Mathf.Min(pose[61],pose[65]) - .5f*(pose[45]+pose[49]);
        if (!Recording)
        {
            if (!armed && wrist > span)
            {
                armed = true;
                status("抬手做一个词，做完放下双手");
            }
            // Retain the approach to the .82 shoulder-width crossing used by SignRecognizer.
            if (!armed) return;
            if (wrist > .92f * span)
            {
                if (lead.Count == 4) lead.Dequeue();
                lead.Enqueue((hands, pose));
                return;
            }
            result(null,0,null);
            recognizer.Reset();
            foreach (var frame in lead) recognizer.Add(frame.hands, frame.pose, aspect);
            receivedFrames = goodFrames = lead.Count;
            lead.Clear();
            activeFrames = handFrames = 0;
            started = lastRaised = now;
            Recording = true;
            Debug.Log("SYFANYI CAPTURE_STARTED");
            status("正在识别，做完请放下双手");
        }
        recognizer.Add(hands, pose, aspect);
        receivedFrames++;
        goodFrames++;
        activeFrames++;
        if (wrist <= span)
        {
            lastRaised = now;
            if (DetectedHands > 0) handFrames++;
        }
        if (now-started < Duration && (now-lastRaised < .24f || goodFrames < 8)) return;
        Recording = false;
        armed = wrist > span;
        string retry = CaptureHint(receivedFrames, goodFrames);
        if (retry != null)
        {
            Debug.Log($"SYFANYI CAPTURE_INSUFFICIENT {receivedFrames} {goodFrames}");
            status(retry);
            return;
        }
        string id = recognizer.Predict(out float score, out string guidance);
        Debug.Log("SYFANYI CAPTURE_DONE");
        // Pre-roll and lowered hands cannot supply a missing handshape. At a slow
        // sample rate keep a weak match for comparison only, without speaking it.
        if (id != null && handFrames < 3 && score < .55f && now-started > (activeFrames-1)*.18f)
        {
            suggest(id);
            status("手形画面较少，结果未确认\n请放慢动作再做一次");
            return;
        }
        if (id != null) { result(id, score, recognizer.GreetingTerm); return; }
        status(guidance);
        if (recognizer.Comparison.Length > 0) compare(recognizer.Comparison);
        else if (recognizer.PartialGreeting)
        {
            // QuickHello and ContainsHello only test for 你好.
            if (recognizer.PartialTerm == null) partialGreeting("你好");
            else partialGreeting(recognizer.PartialTerm);
        }
        else if (recognizer.Suggestion != null) suggest(recognizer.Suggestion);
        else if (recognizer.PartialWord != null) partialWord(recognizer.PartialWord);
    }

    void OnError(AndroidJavaException ex)
    {
        Debug.LogException(ex);
        Close();
        status("相机识别启动失败，请重试");
    }

    public void Close()
    {
        bool wasReady = Ready;
        accepting = Recording = Ready = HandsReady = armed = CanSwitchCamera = false;
        DetectedHands = stable = 0;
        lead.Clear();
        if (skeleton) skeleton.enabled = false;
        if (snapshot) { Destroy(snapshot); snapshot = null; }
        lastHint = null;
        if (preview) { preview.texture = null; preview.enabled = false; }
        if (cameraTexture) { cameraTexture.Stop(); Destroy(cameraTexture); cameraTexture = null; }
        if (tracker != null)
        {
            using (var old = tracker) { tracker = null; old.Call("close"); }
        }
        recognizer?.Reset();
        colors = null;
        pixels = null;
        if (wasReady) Debug.Log("SYFANYI CAMERA_CLOSED");
    }

    void OnApplicationPause(bool paused)
    {
        if (paused && tracker != null)
        {
            Close();
            result(null, 0, null);
            status("相机已暂停，点击重新打开");
        }
    }

    void OnDestroy() => Close();
}
