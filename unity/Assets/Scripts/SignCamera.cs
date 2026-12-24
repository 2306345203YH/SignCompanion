using System;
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
    public bool LeftHanded { get; set; }
    public bool Opening => accepting && !Ready;
    WebCamTexture cameraTexture;
    SignRecognizer recognizer;
    AndroidJavaObject tracker;
    Color32[] colors;
    int[] pixels;
    float opened, started, sent, aspect;
    bool accepting, finishing, guiding, previewPending, preparing;
    string lastHint;
    int receivedFrames, goodFrames;
    const float Duration = 3.6f;

    public void Open()
    {
        Close();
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

    void StartPreview()
    {
#if UNITY_ANDROID && !UNITY_EDITOR
        var devices = WebCamTexture.devices;
        if (devices.Length == 0) { accepting = false; status("未找到相机"); return; }
        var device = Array.FindIndex(devices, d => d.isFrontFacing);
        if (device < 0) device = 0;
        status("正在打开相机");
        try
        {
            if (recognizer == null) recognizer = new SignRecognizer(Resources.Load<TextAsset>("SignModel").bytes);
            using (var unity = new AndroidJavaClass("com.unity3d.player.UnityPlayer"))
            using (var activity = unity.GetStatic<AndroidJavaObject>("currentActivity"))
                tracker = new AndroidJavaObject("com.syfanyi.signcompanion.HandTracker", activity);
            opened = Time.unscaledTime;
            cameraTexture = new WebCamTexture(devices[device].name, 640, 480, 24);
            preview.texture = cameraTexture;
            preview.enabled = true;
            cameraTexture.Play();
        }
        catch (AndroidJavaException ex) { OnError(ex); }
#else
        accepting = false;
        status("请在 Android 手机上使用相机识别");
#endif
    }

    public void Capture()
    {
        if (!Ready || Recording) return;
        try { tracker.Call("beginCapture"); }
        catch (AndroidJavaException ex) { OnError(ex); return; }
        guiding = false;
        result(null, 0, null);
        status("请放下双手，等提示后开始");
        recognizer.Reset();
        receivedFrames = goodFrames = 0;
        started = Time.unscaledTime;
        Recording = preparing = true;
        finishing = false;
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
        if (Recording && now - started > Duration + 4) { Close(); status("相机处理超时，请重新打开"); return; }
        if (cameraTexture.width < 32 || cameraTexture.height < 32) return;
        int w = cameraTexture.width, h = cameraTexture.height, rot = cameraTexture.videoRotationAngle;
        bool swap = rot == 90 || rot == 270;
        var rect = preview.rectTransform;
        float scale = Mathf.Min(rect.parent.GetComponent<RectTransform>().rect.width / (swap ? h : w),
                                rect.parent.GetComponent<RectTransform>().rect.height / (swap ? w : h));
        rect.sizeDelta = new Vector2(w * scale, h * scale);
        rect.localRotation = Quaternion.Euler(0, 0, -rot);
        preview.uvRect = cameraTexture.videoVerticallyMirrored ? new Rect(0, 1, 1, -1) : new Rect(0, 0, 1, 1);
        if (!Ready && cameraTexture.didUpdateThisFrame && tracker.Call<bool>("ready"))
        {
            Ready = true;
            guiding = true;
            Debug.Log("SYFANYI CAMERA_READY");
            status("正对相机，头部、上身和双手入镜");
        }
        if (!Recording && !guiding) return;
        var hands = tracker.Call<float[]>("poll");
        if (hands.Length > 0)
        {
            var pose = tracker.Call<float[]>("pose");
            if (previewPending)
            {
                previewPending = false;
                string hint = FramingHint(pose, aspect);
                if (guiding && hint == lastHint) status(hint);
                lastHint = hint;
            }
            else
            {
                receivedFrames++;
                recognizer.Add(hands, pose, aspect);
                if (pose.Length > 0 && pose[47] >= .5f && pose[51] >= .5f) goodFrames++;
            }
        }
        if (guiding) { Submit(now, w, h, rot, swap); return; }
        if (preparing)
        {
            if (!tracker.Call<bool>("ready")) return;
            preparing = false;
            started = now;
            Debug.Log("SYFANYI CAPTURE_STARTED");
        }
        float elapsed = now - started;
        if (elapsed < .75f) return;
        if (elapsed >= Duration + .75f) finishing = true;
        if (finishing)
        {
            if (!tracker.Call<bool>("ready")) return;
            Recording = false;
            string hint = CaptureHint(receivedFrames, goodFrames);
            if (hint != null)
            {
                Debug.Log($"SYFANYI CAPTURE_INSUFFICIENT {receivedFrames} {goodFrames}");
                status(hint);
                return;
            }
            string id = recognizer.Predict(out float score, out string guidance);
            Debug.Log("SYFANYI CAPTURE_DONE");
            if (id == null)
            {
                status(guidance);
                if (recognizer.Comparison.Length>0) compare(recognizer.Comparison);
                else if (recognizer.PartialGreeting)
                {
                    // QuickHello and ContainsHello only test for 你好.
                    if (recognizer.PartialTerm==null) partialGreeting("你好");
                    else partialGreeting(recognizer.PartialTerm);
                }
                else if (recognizer.Suggestion!=null) suggest(recognizer.Suggestion);
                else if (recognizer.PartialWord!=null) partialWord(recognizer.PartialWord);
                return;
            }
            result(id, score, recognizer.GreetingTerm);
            return;
        }
        status("现在做一个词，做完放下双手   " + Mathf.CeilToInt(Duration + .75f - elapsed) + " 秒");
        Submit(now, w, h, rot, swap);
    }

    void Submit(float now, int w, int h, int rot, bool swap)
    {
        if (!cameraTexture.didUpdateThisFrame || now - sent < (guiding ? .25f : .062f) || !tracker.Call<bool>("ready")) return;
        sent = now;
        if (pixels == null || pixels.Length != w*h) { colors = new Color32[w*h]; pixels = new int[w*h]; }
        cameraTexture.GetPixels32(colors);
        MemoryMarshal.Cast<Color32,int>(colors.AsSpan()).CopyTo(pixels);
        aspect = swap ? (float)h/w : (float)w/h;
        previewPending = guiding;
        tracker.Call("submit", pixels, w, h, rot, cameraTexture.videoVerticallyMirrored, LeftHanded, !guiding);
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
        accepting = Recording = Ready = guiding = previewPending = preparing = false;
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
