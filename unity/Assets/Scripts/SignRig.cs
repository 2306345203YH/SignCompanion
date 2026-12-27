using UnityEngine;

// A pose is expressed in shoulder widths, looking at the signer from -Z.
public sealed class SignRig
{
    public sealed class Pose
    {
        public Vector3 wrist, pole;
        public Quaternion hand;
        public readonly Quaternion[] joints = new Quaternion[15];

        public void Blend(Pose a, Pose b, float t)
        {
            wrist=Vector3.Lerp(a.wrist,b.wrist,t);
            pole=Vector3.Lerp(a.pole,b.pole,t);
            hand=Quaternion.Slerp(a.hand,b.hand,t);
            for (int i=0;i<15;i++) joints[i]=Quaternion.Slerp(a.joints[i],b.joints[i],t);
        }
    }

    readonly Transform upper, elbow, wrist;
    readonly Transform[] fingers = new Transform[15];
    readonly Vector3[] axes = new Vector3[15];
    readonly Vector3 upperAxis, lowerAxis, along, palm, thumb;
    readonly Quaternion inverseBind;
    readonly float sign;
    readonly Vector3 outward;
    readonly Pose sample = new Pose();

    public SignRig(SignCharacter model,bool right)
    {
        sign=right ? -1 : 1;
        outward=Vector3.right*sign;
        string side=right ? "右" : "左";
        upper=model.Bone(side+"腕");
        elbow=model.Bone(side+"ひじ");
        wrist=model.Bone(side+"手首");
        upperAxis=elbow.position-upper.position;
        lowerAxis=wrist.position-elbow.position;
        string[] names={"親指","人指","中指","薬指","小指"};
        for(int i=0;i<5;i++)
        {
            string prefix=side+names[i];
            Transform next=model.Bone(prefix+"先");
            for(int j=2;j>=0;j--)
            {
                int k=3*i+j;
                fingers[k]=model.Bone(prefix+(char)('０'+j+(i==0 ? 0 : 1)));
                axes[k]=next.position-fingers[k].position;
                next=fingers[k];
            }
        }
        for(int i=0;i<5;i++) baseOffsets[i]=fingers[i*3].position-wrist.position;
        along=(fingers[6].position-wrist.position).normalized;
        palm=-sign*Vector3.Cross(along,fingers[3].position-fingers[12].position).normalized;
        thumb=-sign*Vector3.Cross(palm,along);
        inverseBind=Quaternion.Inverse(Quaternion.LookRotation(along,palm));
    }

    public Pose Make(Vector3 position,Vector3 direction,Vector3 normal,float index,float others,float raisedThumb=0)
    {
        var p=new Pose {wrist=position, pole=outward*.52f+Vector3.down,
            hand=Quaternion.LookRotation(direction,normal)*inverseBind};
        var bend=Vector3.Cross(along,palm);
        for (int i=1;i<=4;i++)
        {
            float curl=i==1 ? index : others;
            p.joints[3*i]=Quaternion.AngleAxis(curl==1 ? 83 : curl*72,bend);
            p.joints[3*i+1]=Quaternion.AngleAxis(curl==1 ? 97 : curl*92,bend);
            p.joints[3*i+2]=Quaternion.AngleAxis(curl==1 ? 60 : curl*58,bend);
        }
        var thumbDir=Vector3.Lerp(along*.75f+palm*.56f+thumb*.26f,thumb+along*.12f,raisedThumb);
        p.joints[0]=Quaternion.FromToRotation(axes[0],thumbDir);
        p.joints[1]=Quaternion.AngleAxis(22*(1-raisedThumb),Vector3.Cross(axes[1],-thumb).normalized);
        p.joints[2]=Quaternion.AngleAxis(20*(1-raisedThumb),Vector3.Cross(axes[2],-thumb).normalized);
        return p;
    }

    public Pose Rest() => Make(outward*.69f+new Vector3(0,-1.87f,-.66f),
        Vector3.down+Vector3.back*.4f,-outward,.14f,.22f);

    // Use the actual PMX bone lengths when the fingers need to touch.
    public Vector3 Tip(Pose p,int digit)
    {
        int k=digit*3;
        var tip=baseOffsets[digit];
        var q=Quaternion.identity;
        for (int j=k;j<k+3;j++)
        {
            q*=p.joints[j];
            tip+=q*axes[j];
        }
        return p.wrist+p.hand*tip;
    }

    readonly Vector3[] baseOffsets=new Vector3[5];

    // Calendar variants. Bits from thumb to little finger indicate extended digits.
    static readonly int[] CalendarDigits={0,2,6,28,30,31,17,7,3,2,6};
    public Pose CalendarNumber(int number, Vector3 position, bool weekday)
    {
        int mask=CalendarDigits[number];
        var direction=weekday ? new Vector3(.14f,1,.26f) : Vector3.right;
        if (!weekday && number==6) direction=new Vector3(.52f,.86f,0);
        var p=Make(position,direction,Vector3.forward,1,1,(mask&1)==0 ? 0 : 1);
        p.pole=new Vector3(-1.1f,-1,0);
        for(int i=1;i<5;i++)
        {
            if ((mask&(1<<i))==0) continue;
            float spread=(mask==2 || mask==3) ? 0 : (2.5f-i)*9;
            if (number==10) spread=i==1 ? -15 : 10;
            p.joints[3*i]=Quaternion.AngleAxis(spread,palm);
            p.joints[3*i+1]=p.joints[3*i+2]=Quaternion.identity;
        }
        if (number==10)
            p.joints[3]*=Quaternion.AngleAxis(-30,Vector3.Cross(along,palm));
        if (number==9)
        {
            var bend=Vector3.Cross(along,palm);
            p.joints[4]=Quaternion.AngleAxis(87,bend);
            p.joints[5]=Quaternion.AngleAxis(58,bend);
        }
        return p;
    }

    public Pose NameHand()
    {
        var p=Make(new Vector3(.55f,-.17f,-1.22f),new Vector3(-1,.2f,0),Vector3.forward,.67f,0);
        p.pole=new Vector3(1.25f,-1,0);
        Vector3 contact=Quaternion.Inverse(p.hand)*(Tip(p,1)-p.wrist)-baseOffsets[0];
        var dir=contact.normalized;
        float len=axes[0].magnitude, end=axes[1].magnitude+axes[2].magnitude;
        float reach=Mathf.Clamp(contact.magnitude,Mathf.Abs(len-end)+.001f,len+end);
        float x=(len*len-end*end+reach*reach)/(2*reach);
        var joint=dir*x+Vector3.ProjectOnPlane(thumb,dir).normalized*Mathf.Sqrt(Mathf.Max(0,len*len-x*x));
        p.joints[0]=Quaternion.FromToRotation(axes[0],joint);
        p.joints[1]=Quaternion.FromToRotation(axes[1],Quaternion.Inverse(p.joints[0])*(contact-joint));
        p.joints[2]=Quaternion.identity;
        return p;
    }

    public Pose FromCapture(float confidence,Vector3[] points)
    {
        Vector3 w=points[2];
        float raised=Mathf.SmoothStep(0,1,Mathf.InverseLerp(-1.53f,-.82f,w.y));
        Vector3 target=new Vector3(w.x*1.22f,w.y*(w.y<0 ? 1.19f : 1.32f),
            Mathf.Lerp(-.57f,Mathf.Clamp(w.z*1.32f-.26f,-1.75f,-.91f),raised));
        var p=Rest();
        p.wrist=target;
        p.pole=outward*.38f+Vector3.down*.7f+(points[1]-points[0])*.72f;
        var d=points[11]-w;
        var normal=-sign*Vector3.Cross(d,points[7]-points[19]);
        if (confidence<=0 || normal.sqrMagnitude<.000001f) return p;
        var hand=Quaternion.LookRotation(d,normal)*inverseBind;
        p.hand=Quaternion.Slerp(p.hand,hand,Mathf.Lerp(.1f,1,raised));
        if (raised<.01f) return p;
        for(int i=0;i<5;i++)
        {
            var parent=hand;
            for(int j=0;j<3;j++)
            {
                int k=3*i+j, idx=3+4*i+j;
                Vector3 to=Quaternion.Inverse(parent)*(points[idx+1]-points[idx]);
                if (to.sqrMagnitude<.000001f) break;
                Quaternion joint;
                if (i==0) joint=Quaternion.RotateTowards(Quaternion.identity,Quaternion.FromToRotation(axes[k],to),j==0 ? 85 : 70);
                else
                {
                    var hinge=Vector3.Cross(along,palm);
                    float flex=Mathf.Clamp(Vector3.SignedAngle(axes[k],Vector3.ProjectOnPlane(to,hinge),hinge),
                        j==0 ? -22 : -5,j==1 ? 105 : 85);
                    joint=Quaternion.AngleAxis(flex,hinge);
                    if (j==0)
                    {
                        float spread=Mathf.Clamp(Vector3.SignedAngle(axes[k],Vector3.ProjectOnPlane(to,palm),palm),-24,24);
                        joint*=Quaternion.AngleAxis(spread,palm);
                    }
                }
                parent*=joint;
                p.joints[k]=Quaternion.Slerp(p.joints[k],joint,raised);
            }
        }
        return p;
    }

    public void Apply(Pose from,Pose to,float blend)
    {
        sample.Blend(from,to,blend);
        // Analytic two-bone IK. Elbow pole faces down/out, shoulder never stretches.
        var delta=sample.wrist-upper.position;
        float a=upperAxis.magnitude,b=lowerAxis.magnitude;
        float dist=Mathf.Clamp(delta.magnitude,.24f,a+b-.005f);
        var dir=delta.normalized;
        float x=(dist*dist+a*a-b*b)/(2*dist);
        var pole=Vector3.ProjectOnPlane(sample.pole,dir).normalized;
        var u=x*dir+Mathf.Sqrt(Mathf.Max(0,a*a-x*x))*pole;
        upper.rotation=Quaternion.FromToRotation(upperAxis,u);
        elbow.rotation=Quaternion.FromToRotation(lowerAxis,dir*dist-u);
        var forearm=(dir*dist-u).normalized;
        var aim=sample.hand*along;
        var limited=Vector3.RotateTowards(forearm,aim,80*Mathf.Deg2Rad,0);
        wrist.rotation=Quaternion.FromToRotation(aim,limited)*sample.hand;
        for(int i=0;i<15;i++) fingers[i].localRotation=sample.joints[i];
    }
}
