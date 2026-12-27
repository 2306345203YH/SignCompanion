using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.UI;
using Pose = SignRig.Pose;

// The player samples shoulder-relative motion, never video pixels.
public sealed class SignAnimator : MonoBehaviour
{
    struct Key
    {
        public float time;
        public Pose right,left;
        public Key(float t,Pose r,Pose l) { time=t; right=r; left=l; }
    }

    readonly Dictionary<string,Key[]> clips=new Dictionary<string,Key[]>();
    readonly List<Key> sequence=new List<Key>();
    readonly List<float> boundaries=new List<float>();
    SignCharacter model;
    SignRig right,left;
    Transform head, spine;
    Camera view;
    RawImage screen;
    Pose r0,l0;
    float questionStart;
    bool reduced;
    public int Word { get; private set; }
    public float TimeInWord => Clock-boundaries[Word];
    public float Clock { get; private set; }
    public float Duration => sequence[sequence.Count-1].time;
    public bool Alternate { get; private set; }

    public void Initialize(RawImage output)
    {
        screen=output;
        reduced=TouchFeedback.Reduced;
        gameObject.layer=28;
        model=SignCharacter.Load(transform);
        head=model.Bone("頭");
        spine=model.Bone("上半身2");
        right=new SignRig(model,true);
        left=new SignRig(model,false);
        r0=right.Rest();
        l0=left.Rest();
        var cameraObject=new GameObject("Portrait");
        cameraObject.transform.SetParent(transform,false);
        view=cameraObject.AddComponent<Camera>();
        view.clearFlags=CameraClearFlags.SolidColor;
        view.backgroundColor=new Color32(229,239,254,255);
        view.cullingMask=1<<28;
        view.orthographic=true;
        view.orthographicSize=1.91f;
        view.nearClipPlane=.1f;
        view.farClipPlane=16;
        view.allowHDR=false;
        view.targetTexture=new RenderTexture(768,768,24,RenderTextureFormat.ARGB32) { antiAliasing=2 };
        screen.texture=view.targetTexture;
        ReadMotion();
        Choreography();
        Calendar();
        SetAngle(false);
        Debug.Log("SYFANYI AVATAR_READY");
    }

    void ReadMotion()
    {
        using var reader=new BinaryReader(new MemoryStream(Resources.Load<TextAsset>("SignMotion").bytes));
        if (new string(reader.ReadChars(4))!="SGM1") throw new InvalidDataException("Invalid motion format");
        int count=reader.ReadInt32();
        var points=new Vector3[23];
        Pose Read(SignRig rig)
        {
            float confidence=reader.ReadSingle();
            for(int j=0;j<points.Length;j++) points[j]=new Vector3(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle());
            return rig.FromCapture(confidence,points);
        }
        for(int i=0;i<count;i++)
        {
            string id=reader.ReadString();
            int n=reader.ReadInt32();
            float fps=reader.ReadSingle();
            var frames=new Key[n];
            for(int j=0;j<n;j++) frames[j]=new Key(j/fps,Read(right),Read(left));
            clips.Add(id,frames);
        }
    }

    void Choreography()
    {
        var forward=Vector3.back;
        var point=right.Make(new Vector3(-.42f,-.18f,-1.83f),new Vector3(.34f,.15f,-1),Vector3.down,0,1);
        var lead=right.Make(new Vector3(-.65f,-.56f,-1.13f),new Vector3(.26f,.44f,-1),Vector3.down,0,1);
        var good=right.Make(new Vector3(-.49f,-.32f,-1.24f),new Vector3(.04f,0,-1),Vector3.right,1,1,1);
        var bow=right.Make(new Vector3(-.49f,-.34f,-1.24f),new Vector3(.04f,0,-1),Vector3.right,1,1,.3f);
        clips["1925"]=new[]{new Key(0,lead,l0),new Key(.38f,point,l0),new Key(.94f,point,l0)};
        clips["2092"]=new[]{new Key(0,good,l0),new Key(.8f,good,l0)};
        clips["1925-2092"]=new[]{new Key(0,lead,l0),new Key(.38f,point,l0),new Key(.89f,point,l0),
            new Key(1.36f,good,l0),new Key(2.21f,good,l0)};
        clips["1325"]=new[]{new Key(0,good,l0),new Key(.32f,bow,l0),new Key(.62f,good,l0),
            new Key(.94f,bow,l0),new Key(1.25f,good,l0),new Key(1.55f,good,l0)};
        Pose Swing(float degrees,bool open)
        {
            var axis=Quaternion.AngleAxis(degrees,Vector3.forward)*Vector3.up;
            return right.Make(new Vector3(open ? -1.04f : -.71f,open ? .04f : -.38f,-1.29f)+axis*.12f,
                axis,open ? forward : new Vector3(.46f,0,-1),0,open ? 0 : 1,open ? .55f : 0);
        }
        foreach (bool wave in new[]{false,true})
        {
            Pose a=Swing(-24,wave),b=Swing(24,wave);
            clips[wave ? "4046" : "0109"]=new[]{new Key(0,a,l0),new Key(.28f,b,l0),new Key(.57f,a,l0),
                new Key(.86f,b,l0),new Key(1.16f,a,l0),new Key(1.38f,Swing(0,wave),l0)};
        }

        // 5584: trace down the three extended fingers with the other index tip.
        var name=left.NameHand();
        Pose Trace(int digit,float offset)
        {
            var p=right.Make(Vector3.zero,new Vector3(1,.52f,-.12f),Vector3.down,0,1);
            p.wrist=left.Tip(name,digit)+new Vector3(.021f,offset,-.031f)-right.Tip(p,1);
            return p;
        }
        clips["5584"]=new[]{new Key(0,Trace(2,.12f),name),new Key(.30f,Trace(2,.12f),name),
            new Key(.5f,Trace(2,0),name),new Key(.72f,Trace(3,0),name),new Key(.93f,Trace(4,0),name),
            new Key(1.19f,Trace(4,-.22f),name),new Key(1.36f,Trace(4,-.22f),name)};
    }

    // The dictionary and printed teaching variants are listed in tools/avatar/dates.md.
    void Calendar()
    {
        var palm=left.Make(new Vector3(.34f,-.55f,-1.16f),new Vector3(-.29f,1,0),Vector3.back,0,0,.65f);
        palm.pole=new Vector3(1,-1,0);
        // The folded fingers project further out than a flat palm on this rig.
        float[] contactZ={-1.460f,-1.452f,-1.460f,-1.443f,-1.362f,-1.460f,-1.452f};
        for(int day=1;day<=7;day++)
        {
            var away=right.CalendarNumber(day,new Vector3(-.51f,-.59f,-1.55f),true);
            var near=right.CalendarNumber(day,new Vector3(.06f,-.76f,contactZ[day-1]),true);
            string key="星期"+"一二三四五六日"[day-1];
            clips.Add(key,new[]{new Key(0,away,palm),new Key(.39f,away,palm),new Key(.82f,near,palm),
                new Key(1.1f,near,palm),new Key(1.53f,away,palm)});
        }
        var upright=left.Make(new Vector3(.24f,-.61f,-1.21f),Vector3.up,Vector3.forward,0,1);
        upright.pole=new Vector3(1.08f,-1,0);
        for (int month=1;month<=12;month++)
        {
            int n=month>10 ? month-10 : month;
            var top=left.Tip(upright,1)+new Vector3(-.68f,-.06f,-.18f);
            if(n==6) top+=new Vector3(.16f,-.18f,-.02f);
            var first=right.CalendarNumber(month>10 ? 10 : n,top,false);
            var number=right.CalendarNumber(n,top,false);
            var end=right.CalendarNumber(n,top+Vector3.down*.43f,false);
            string key=month==10 ? "十月" : (month>10 ? "十" : "")+"一二三四五六七八九"[n-1]+"月";
            clips.Add(key,new[]{new Key(0,first,upright),new Key(.35f,first,upright),
                new Key(.64f,number,upright),new Key(1.22f,end,upright),new Key(1.48f,end,upright)});
        }
    }

    public bool Supports(SignAppController.SignEntry word) =>
        clips.ContainsKey(word.term) || (word.clip && clips.ContainsKey(word.clip.name));

    public void Play(List<SignAppController.SignEntry> words)
    {
        boundaries.Clear();
        sequence.Clear();
        sequence.Add(new Key(0,r0,l0));
        questionStart=100000f;
        foreach(var word in words)
        {
            if (!clips.TryGetValue(word.term,out var keys)) keys=clips[word.clip.name];
            float start=Duration+.39f;
            boundaries.Add(start-.39f);
            if (word.term=="什么" || word.term=="哪里" || word.term=="谁" || word.term=="为什么")
                questionStart=start-.34f;
            int first=0,last=keys.Length-1;
            // Trim neutral lead-in and tail for continuous compounds.
            while(first+2<last && Down(keys[first]) && Down(keys[first+1])) first++;
            while(last>first+2 && Down(keys[last]) && Down(keys[last-1])) last--;
            for(int i=first;i<=last;i++)
                sequence.Add(new Key(start+keys[i].time-keys[first].time,keys[i].right,keys[i].left));
        }
        sequence.Add(new Key(Duration+.5f,r0,l0));
        sequence.Add(new Key(Duration+.42f,r0,l0));
        screen.enabled=true;
        gameObject.SetActive(true);
        Seek(0);
        Debug.Log("SYFANYI AVATAR_PLAY");
    }

    static bool Down(Key k) => k.right.wrist.y < -1.46f && k.left.wrist.y < -1.46f;

    public void Seek(float t)
    {
        Clock=Mathf.Repeat(t,Duration);
        Word=boundaries.Count-1;
        while (Word>0 && Clock<boundaries[Word]) Word--;
        int end=1;
        while(sequence[end].time<Clock) end++;
        var a=sequence[end-1];
        var b=sequence[end];
        float u=Mathf.InverseLerp(a.time,b.time,Clock);
        if (b.time-a.time>.2f) u=Mathf.SmoothStep(0,1,u);
        float q=Mathf.SmoothStep(0,1,Mathf.InverseLerp(questionStart,questionStart+.48f,Clock))*
            Mathf.SmoothStep(0,1,(Duration-Clock)/.76f);
        float breath=reduced ? 0 : Mathf.Sin(Clock*2.6f);
        spine.localRotation=Quaternion.Euler(-q*3+breath*.6f,0,0);
        head.localRotation=Quaternion.Euler(-3*q,breath*1.3f,6*q);
        model.Morph("困る",q*.53f);
        model.Morph("あ",q*.17f);
        model.Morph("口角上げ",.22f*(1-q));
        model.Morph("まばたき",reduced ? 0 : Mathf.Clamp01(1-Mathf.Abs(Mathf.Repeat(Clock+.61f,3.2f)-.55f)/.083f));
        right.Apply(a.right,b.right,u);
        left.Apply(a.left,b.left,u);
    }

    public void SetAngle(bool alternate)
    {
        Alternate=alternate;
        var rotation=Quaternion.Euler(0,alternate ? 47 : 12,0);
        view.transform.SetPositionAndRotation(new Vector3(0,-.09f,-.48f)+rotation*Vector3.back*8,rotation);
    }

    public void Stop()
    {
        gameObject.SetActive(false);
        screen.enabled=false;
    }

    void OnDestroy()
    {
        if (!view) return;
        var texture=view.targetTexture;
        view.targetTexture=null;
        texture.Release();
        Destroy(texture);
    }
}
