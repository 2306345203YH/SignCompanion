using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

// Isolated-sign inference. Keep training and phone feature extraction identical.
public sealed class SignRecognizer
{
    const int Samples = 8, HandFeatures = 74;
    internal const int Dimension = Samples * (30 + 2 * HandFeatures);
    List<Frame> frames = new List<Frame>();
    readonly string[] labels;
    public IReadOnlyList<string> Labels => labels;
    readonly float[] examples, coefficients, scales;
    readonly float kernelWidth, minScore, minGap, maxDistance;
    readonly int count;
    const int HelloDimension = Samples * 28;
    readonly short[] helloExamples;
    readonly float[] helloWeights;
    const int TemporalSize = 268612;
    readonly float[] temporal;
    readonly float[] outsideExamples, outsideWeights;
    readonly float outsideWidth;

    struct Frame
    {
        public float[] Pose, Hands;
        public float Aspect;
        public bool MouthVisible;
    }

    public SignRecognizer(byte[] model)
    {
        using (var reader = new BinaryReader(new MemoryStream(model, false)))
        {
            if (reader.ReadUInt32() != 0x334c5343 || reader.ReadInt32() != Dimension)
                throw new InvalidDataException("Incompatible sign model");
            count = reader.ReadInt32();
            int classes = reader.ReadInt32();
            kernelWidth = reader.ReadSingle();
            minScore = reader.ReadSingle();
            minGap = reader.ReadSingle();
            maxDistance = reader.ReadSingle();
            long modelEnd = 32L + 4L*(classes+(long)Dimension) + 4L*count*(Dimension+(long)classes);
            if (classes < 3 || count < classes || count > model.Length || kernelWidth <= 0 ||
                model.Length < modelEnd)
                throw new InvalidDataException("Invalid sign model size");
            labels = new string[classes];
            for (int i = 0; i < classes; i++)
                labels[i] = Encoding.ASCII.GetString(reader.ReadBytes(4));
            scales = new float[Dimension];
            for (int j=0; j<Dimension; j++)
            {
                scales[j] = reader.ReadSingle();
                if (!(scales[j] > 0) || float.IsInfinity(scales[j]))
                    throw new InvalidDataException("Invalid feature scale");
            }
            examples = new float[count * Dimension];
            coefficients = new float[count * classes];
            Buffer.BlockCopy(model, (int)reader.BaseStream.Position, examples, 0, examples.Length * 4);
            Buffer.BlockCopy(model, (int)modelEnd - coefficients.Length * 4, coefficients, 0, coefficients.Length * 4);
            if (modelEnd < model.Length)
            {
                reader.BaseStream.Position = modelEnd;
                if (model.Length - modelEnd < 12 || reader.ReadUInt32() != 0x314f4c48) // HLO1
                    throw new InvalidDataException("Invalid greeting section");
                int size = reader.ReadInt32();
                long end = modelEnd + 12 + size * (2L * HelloDimension + 4);
                if (size <= 0 || reader.ReadInt32() != HelloDimension || end > model.Length)
                    throw new InvalidDataException("Invalid greeting section size");
                helloExamples = new short[size * HelloDimension];
                helloWeights = new float[size];
                Buffer.BlockCopy(model, (int)modelEnd + 12, helloExamples, 0, helloExamples.Length * 2);
                Buffer.BlockCopy(model, (int)end - size * 4, helloWeights, 0, size * 4);
                if (end < model.Length)
                {
                    reader.BaseStream.Position = end;
                    if (model.Length < end + 16 + 4 * TemporalSize || classes != 237 ||
                        reader.ReadUInt32() != 0x314e4354 || reader.ReadInt32() != Samples ||
                        reader.ReadInt32() != classes+1 || reader.ReadInt32() != TemporalSize)
                        throw new InvalidDataException("Invalid temporal model section");
                    temporal = new float[TemporalSize];
                    Buffer.BlockCopy(model,(int)end+16,temporal,0,4*TemporalSize);
                    for (int i=0; i<temporal.Length; i++)
                        if (float.IsNaN(temporal[i]) || float.IsInfinity(temporal[i]) ||
                            (i>=178 && i<356 && temporal[i]<=0))
                            throw new InvalidDataException("Invalid temporal weights");
                    end += 16 + 4 * TemporalSize;
                    if (end < model.Length)
                    {
                        reader.BaseStream.Position=end;
                        if (model.Length-end<12 || reader.ReadUInt32()!=0x3154554f) // OUT1
                            throw new InvalidDataException("Invalid outside model");
                        int extra=reader.ReadInt32();
                        outsideWidth=reader.ReadSingle();
                        if (extra<=0 || !(outsideWidth>0) || float.IsInfinity(outsideWidth) ||
                            model.Length!=end+12+4L*(count+extra*(Dimension+1L)))
                            throw new InvalidDataException("Invalid outside model size");
                        outsideExamples=new float[extra*Dimension];
                        outsideWeights=new float[count+extra];
                        Buffer.BlockCopy(model,(int)end+12,outsideExamples,0,4*outsideExamples.Length);
                        Buffer.BlockCopy(model,model.Length-4*outsideWeights.Length,outsideWeights,0,4*outsideWeights.Length);
                        foreach (float[] data in new[]{outsideExamples,outsideWeights})
                            foreach (float value in data)
                                if (float.IsNaN(value) || float.IsInfinity(value))
                                    throw new InvalidDataException("Invalid outside model weights");
                    }
                }
            }
        }
    }

    internal SignRecognizer() {} // Feature extraction for the offline trainer.

    public string[] Comparison { get; private set; } = Array.Empty<string>();

    public string PartialWord { get; private set; }
    public string PartialTerm { get; private set; }
    public bool PartialGreeting { get; private set; }
    public string Suggestion { get; private set; }
    public string GreetingTerm { get; private set; }
    bool possibleHello;

    public void Reset()
    {
        frames.Clear();
        possibleHello=false;
        GreetingTerm=null;
        PartialGreeting=false;
        PartialTerm=null;
        PartialWord=null;
        Suggestion=null;
        Comparison=Array.Empty<string>();
    }

    public void Add(float[] hands, float[] pose, float aspect)
    {
        if (hands.Length < 1 || hands.Length > 131 || hands[0] != (int)hands[0] ||
            hands.Length != 1 + 65 * hands[0] || (pose.Length != 132 && pose.Length != 0) ||
            !(aspect > 0) || float.IsInfinity(aspect))
            throw new ArgumentException("Invalid landmark frame");
        if (pose.Length == 0 || pose[11*4+3] < .5f || pose[12*4+3] < .5f) return;
        var body = new float[23*3];
        for (int i = 9; i < 23; i++)
        {
            body[i*3] = pose[i*4] * aspect;
            body[i*3+1] = pose[i*4+1];
            body[i*3+2] = pose[i*4+2] * aspect;
        }
        frames.Add(new Frame { Pose = body, Hands = hands, Aspect = aspect,
            MouthVisible=pose[39]>=.5f && pose[43]>=.5f });
    }

    static float Length(float x, float y, float z = 0) => (float)Math.Sqrt(x*x + y*y + z*z);

    // Assignment by wrist position avoids unstable Left/Right labels near crossed hands.
    static void MatchHands(Frame frame, int t, float shoulderY, float scale, float[][][] tracks)
    {
        float[] hands = frame.Hands;
        int usedSide = -1, usedHand = -1;
        for (int pair = 0; pair < hands[0]; pair++)
        {
            int hand = -1, side = -1;
            float nearest = .62f * scale;
            for (int k = 0; k < 2; k++)
            {
                if (k == usedSide) continue;
                int wrist = (15 + k) * 3;
                for (int h = 0; h < hands[0]; h++)
                {
                    if (h == usedHand) continue;
                    int offset = 3 + h * 65;
                    float distance = Length(frame.Pose[wrist] - hands[offset]*frame.Aspect,
                                            frame.Pose[wrist+1] - hands[offset+1]);
                    if (distance < nearest) { nearest = distance; side = k; hand = h; }
                }
            }
            if (hand < 0) break;
            usedSide = side;
            usedHand = hand;
            if (frame.Pose[(15+side)*3+1] - shoulderY >= 1.25f * scale) continue;
            int start = 3 + hand * 65;
            var shape = new float[63];
            float sum = 0;
            for (int i = 3; i < shape.Length; i++)
            {
                float value = (hands[start+i] - hands[start+i%3]) * (i%3 == 1 ? 1 : frame.Aspect);
                sum += value*value;
                shape[i] = value;
            }
            if (sum < .01f * scale * scale) continue;
            float norm = (float)Math.Sqrt(sum);
            for (int i = 3; i < shape.Length; i++) shape[i] /= norm;
            tracks[side][t] = shape;
        }
    }

    static float Distance(float[] v, int tip, int other)
    {
        int i = tip * 3, j = other * 3;
        return Length(v[i]-v[j], v[i+1]-v[j+1], v[i+2]-v[j+2]);
    }

    // Bridge short detection gaps. A completely absent hand has no encoded shape.
    static void EncodeHand(float[][] track, float time, float[] output, ref int pos)
    {
        int a = (int)time, b = (int)Math.Ceiling(time);
        while (a >= 0 && track[a] == null) a--;
        while (b < track.Length && track[b] == null) b++;
        if (a < 0 && b == track.Length) { pos += HandFeatures; return; }
        if (a < 0) a = b;
        if (b == track.Length) b = a;
        float w = a == b ? 0 : (time - a) / (b - a);
        var shape = new float[63];
        for (int i = 3; i < shape.Length; i++)
        {
            shape[i] = (1-w)*track[a][i] + w*track[b][i];
            int parent = i/3 % 4 == 1 ? i%3 : i - 3;
            output[pos++] = shape[i] - shape[parent];
        }
        for (int tip = 4; tip <= 20; tip += 4)
        {
            output[pos++] = 1.5f * ((1-w)*Distance(track[a], tip, tip-3) + w*Distance(track[b], tip, tip-3));
            output[pos++] = 2 * Distance(shape, tip, 0);
            if (tip > 4) output[pos++] = .5f * Distance(shape, tip, 4);
        }
    }

    internal float[] Features() => Features(frames, out _, out _, out _, out _);

    // Estimate one camera roll for the whole gesture. Do not straighten individual
    // frames: that would erase shoulder motion. Work on copies so replay is idempotent.
    static List<Frame> LevelFrames(List<Frame> frames)
    {
        float dx = 0, dy = 0;
        foreach (var frame in frames)
        {
            dx += frame.Pose[33] - frame.Pose[36];
            dy += frame.Pose[34] - frame.Pose[37];
        }
        double angle = Math.Atan2(dy, dx);
        double degrees = Math.Abs(angle) * 180 / Math.PI;
        if (degrees < 6 || degrees > 25) return frames;
        float c = (float)Math.Cos(angle), s = (float)Math.Sin(angle);
        void Rotate(float[] points, int start, int end, float aspect, float centerX)
        {
            for (int j = start; j < end; j += 3)
            {
                float x = points[j] * aspect - centerX, y = points[j+1] - .5f;
                points[j] = (centerX + c*x + s*y) / aspect;
                points[j+1] = .5f - s*x + c*y;
            }
        }
        var aligned = new List<Frame>(frames.Count);
        foreach (var frame in frames)
        {
            float centerX = frame.Aspect * .5f;
            var body = (float[])frame.Pose.Clone();
            var hands = (float[])frame.Hands.Clone();
            Rotate(body, 33, body.Length, 1, centerX);
            for (int h = 0; h < hands[0]; h++)
                Rotate(hands, 3+65*h, 66+65*h, frame.Aspect, centerX);
            aligned.Add(new Frame { Pose = body, Hands = hands, Aspect = frame.Aspect });
        }
        return aligned;
    }

    static float[] Features(List<Frame> frames, out int handFrames, out bool raisedThumb, out int first, out int last)
    {
        first = frames.Count;
        last = -1;
        raisedThumb = false;
        handFrames = 0;
        int n = frames.Count;
        if (n < 4) return null;
        var aligned = LevelFrames(frames);
        float scale = 0;
        var center = new float[3];
        foreach (var frame in aligned)
        {
            float[] p = frame.Pose;
            scale += Length(p[33]-p[36], p[34]-p[37]);
            for (int i = 0; i < 3; i++) center[i] += .5f*(p[33+i]+p[36+i]);
        }
        scale /= n;
        if (!(scale > .05f)) return null;
        for (int i = 0; i < 3; i++) center[i] /= n;
        float Height(int i)
        {
            float[] p = aligned[i].Pose;
            return (Math.Min(p[46], p[49]) - center[1])/scale;
        }
        float low = float.MaxValue, high = float.MinValue;
        for (int i = 0; i < n; i++)
        {
            float y = Height(i);
            if (y < .82f) { first = Math.Min(first, i); last = i; }
            low = Math.Min(low, y);
            high = Math.Max(high, y);
        }
        if (first >= last || high - low < .25f) return null;
        var tracks = new[] { new float[n][], new float[n][] };
        for (int i = first; i <= last; i++)
        {
            MatchHands(aligned[i], i, center[1], scale, tracks);
            // Check the final handshape on observed frames before interpolation.
            // Tip 4 is relative to the wrist. Up is negative in image coordinates.
            if (2 * (i - first) >= last - first)
                for (int side = 0; side < 2; side++)
                    if (tracks[side][i] != null && tracks[side][i][4*3+1] <= -.25f)
                        raisedThumb = true;
            if (tracks[0][i] != null || tracks[1][i] != null) handFrames++;
        }
        if (handFrames == 0) return null;
        // Align elbow/wrist positions to the estimated threshold crossings.
        // Speeds and hand shapes still use the original span of observed frames.
        float start = first, end = last;
        if (first > 0)
            start -= (.82f - Height(first)) / (Height(first - 1) - Height(first));
        if (last + 1 < n)
            end += (.82f - Height(last)) / (Height(last + 1) - Height(last));

        var result = new float[Dimension];
        var pose = new float[23*3];
        var prev = new float[4];
        int pos = 0;
        for (int j = 0; j < Samples; j++)
        {
            float time = first + (last-first)*j/(Samples-1f);
            float[] a = aligned[(int)time].Pose, b = aligned[(int)Math.Ceiling(time)].Pose;
            float w = time - (int)time;
            for (int i = 45; i < pose.Length; i++)
                pose[i] = ((1-w)*a[i] + w*b[i] - center[i%3])/scale;
            float armTime = Math.Min(end, start + (end-start)*j/(Samples-1f));
            var before = aligned[(int)armTime].Pose;
            var after = aligned[(int)Math.Ceiling(armTime)].Pose;
            float fraction = armTime - (int)armTime;
            for (int i = 39; i < 51; i++)
            {
                float value = ((1-fraction)*before[i] + fraction*after[i] - center[i%3])/scale;
                result[pos++] = value * (i%3 == 2 ? .175f : i < 45 ? .7f : 1);
            }
            for (int i = 0; i < 4; i++)
            {
                float v = pose[45 + i/2*3 + i%2];
                result[pos++] = j == 0 ? 0 : .5f*(v-prev[i]);
                prev[i] = v;
            }
            for (int i = 51; i < 69; i++)
                if (i%3 != 2) result[pos++] = .6f*(pose[i] - pose[45 + (i-51)%6]);
            result[pos++] = 2*(pose[48]-pose[45]);
            result[pos++] = 2*(pose[49]-pose[46]);
            EncodeHand(tracks[0], time, result, ref pos);
            EncodeHand(tracks[1], time, result, ref pos);
        }
        // Keep the elbow/wrist trajectory and a quarter of its absolute offset.
        // Full centering would discard differences between signs made at different heights.
        const int stride = Dimension / Samples;
        for (int c = 0; c < 12; c++)
        {
            float sum = 0;
            for (int t = 0; t < Samples; t++) sum += result[t * stride + c];
            for (int t = 0; t < Samples; t++) result[t * stride + c] -= .75f * sum / Samples;
        }
        return result;
    }

    // A long pause can hide another low sign between pointing and a raised thumb.
    bool LongPause(out int cut)
    {
        cut = 0;
        int n = frames.Count;
        float y = 0, width = 0;
        foreach (var frame in frames)
        {
            var p = frame.Pose;
            y += .5f * (p[34]+p[37]);
            width += Length(p[33]-p[36],p[34]-p[37]);
        }
        if (!(width > .05f*n)) return false;
        float limit = (y + .82f*width)/n;
        int first = n, last = -1, gap = 1;
        for (int i=0; i<n; i++)
        {
            var p = frames[i].Pose;
            if (Math.Min(p[46],p[49]) >= limit) continue;
            int pause = i-last-1;
            if (last >= 0 && pause >= gap)
            {
                cut = pause==gap ? 0 : (last+i+1)/2;
                gap = pause;
            }
            first=Math.Min(first,i);
            last=i;
        }
        return gap >= 5 && 4*gap >= last-first+1;
    }

    // Locate a two-part greeting inside a longer capture. Only suggest the
    // observed fragment, since the surrounding signs may change its meaning.
    string SpotGreeting(List<Frame> aligned,float y,float width,float[][][] tracks)
    {
        int n=aligned.Count;
        for (int side=0;side<2;side++)
        {
            int arm=45+3*side, other=45+3*(1-side);
            float Height(int i) => (aligned[i].Pose[arm+1]-y)/width;
            bool ThumbUp(int i)
            {
                var h=tracks[side][i];
                if (h==null || h[13]>-.28f || Distance(h,4,0)<.30f || Distance(h,4,1)<.20f) return false;
                float top=Math.Min(Math.Min(h[25],h[37]),Math.Min(h[49],h[61]));
                return top-h[13]>=.14f && Distance(h,8,0)-(Distance(h,12,0)+Distance(h,16,0)+Distance(h,20,0))/3<.13f;
            }
            for (int i=2;i+1<n;i++)
            {
                if (!ThumbUp(i) || !ThumbUp(i+1) || ThumbUp(i-1)) continue;
                int end=i+1;
                while (end+1<n && ThumbUp(end+1) && Height(end+1)<.65f) end++;
                int start=i, points=0, open=0, firstOpen=-1;
                for (int j=i-1;j>=0 && i-j<=Math.Max(6,n/4);j--)
                {
                    if (Height(j)>.82f || ThumbUp(j)) break;
                    start=j;
                    var h=tracks[side][j];
                    if (h==null) continue;
                    float rest=(Distance(h,12,0)+Distance(h,16,0)+Distance(h,20,0))/3;
                    if (Height(j)>=0 && h[26]<-.05f && h[13]>-.25f && h[25]<h[13]-.06f &&
                        Distance(h,8,0)-rest>=.15f) points++;
                    if (Height(j)<-.15f && rest>.255f && h[25]<-.20f) { open++; firstOpen=j; }
                }
                bool morning=open>=2 && points==0;
                if (!morning && (points<2 || open>0)) continue;
                // Place the thumb in front of the torso, not at the side.
                // For a point, also require the wrist to keep rising into the change.
                if (!morning)
                {
                    var p=aligned[i].Pose;
                    if (Math.Abs(p[arm]-.5f*(p[33]+p[36]))>.65f*width ||
                        Height(i-1)>Height(i-2)+.04f) continue;
                }
                else
                {
                    int onset=firstOpen;
                    for (int j=firstOpen-1;j>=start && firstOpen-j<=Math.Max(3,n/10);j--)
                        if (Height(j)>Height(onset)) onset=j;
                    start=onset;
                    end=Math.Min(end,i+(i-start));
                }
                if (Height(end)<0 || Height(end)>.65f || Height(start)-Height(i-1)<.15f) continue;
                bool single=true;
                for (int j=start;j<=end;j++)
                    if (aligned[j].Pose[other+1]<y+.50f*width) single=false;
                if (!single) continue;
                if (end+1<n && Height(end+1)>.50f) end++;
                // The enclosing capture passed the eight-frame gate. A fast
                // transition can occupy only six of those frames.
                if (end-start+1<6) continue;
                var part=(SignRecognizer)MemberwiseClone();
                part.frames=frames.GetRange(start,end-start+1);
                if (side==0) part=part.Mirror();
                var feature=part.Features();
                if (feature==null) continue;
                var scores=Scores(feature,out float nearest);
                if (nearest>maxDistance || scores[Array.IndexOf(labels,"9001")]<.18) continue;
                if (!morning && Leads(scores,"9001",true) && HelloSupport(feature)>=.30) return "你好";
                if (morning)
                {
                    var left=part.Part(0,i-start);
                    var right=part.Part(i-start-1,end-i+2);
                    bool First(double[] v,string key)
                    {
                        if (v==null) return false;
                        double value=v[Array.IndexOf(labels,key)];
                        foreach (double rival in v) if (rival>value) return false;
                        return value>=.17;
                    }
                    if (First(left,"1224") && (First(right,"2092") || First(part.Part(i-start,end-i+1),"2092")))
                        return "早上好";
                }
            }
        }
        return null;
    }

    // Only observed transitions on a single raised hand. Either side can lead a phrase.
    bool QuickHello(bool spot=false)
    {
        int n=frames.Count;
        if (n<8) return false;
        var aligned=LevelFrames(frames);
        float y=0, width=0;
        foreach (var frame in aligned)
        {
            var p=frame.Pose;
            y+=.5f*(p[34]+p[37]);
            width+=Length(p[33]-p[36],p[34]-p[37]);
        }
        y/=n;
        width/=n;
        if (width<=.05f) return false;
        var tracks=new[] { new float[n][], new float[n][] };
        for (int i=0;i<n;i++) MatchHands(aligned[i],i,y,width,tracks);
        if (spot)
        {
            PartialTerm=SpotGreeting(aligned,y,width,tracks);
            if (PartialTerm!=null) return true;
        }
        for (int side=0;side<2;side++)
        {
            int arm=45+3*side, other=45+3*(1-side);
            int points=0, thumbs=0, last=-1;
            for (int i=0;i<n;i++)
            {
                var p=aligned[i].Pose;
                var h=tracks[side][i];
                float x=(p[33]+p[36])*.5f;
                if (h==null || Math.Abs(p[arm]-x)>.70f*width || p[arm+1]>y+.65f*width ||
                    p[other+1]<y+.70f*width)
                {
                    points=thumbs=0;
                    continue;
                }
                float rest=(Distance(h,12,0)+Distance(h,16,0)+Distance(h,20,0))/3;
                float index=Distance(h,8,0)-rest;
                // Index tip ahead of the wrist in depth and higher than the thumb.
                if (p[arm+1]>=y && index>=.15f && h[26]<-.05f && h[13]>-.25f && h[25]<h[13]-.06f)
                {
                    if (thumbs>0 || i-last>1) points=thumbs=0;
                    points++;
                    last=i;
                    continue;
                }
                if (points<2 || i-last>4) { points=thumbs=0; continue; }
                float highest=Math.Min(Math.Min(h[25],h[37]),Math.Min(h[49],h[61]));
                if (h[13]<=-.28f && highest-h[13]>=.15f && Distance(h,4,0)>=.30f &&
                    Distance(h,4,1)>=.20f && index<.10f)
                {
                    if (++thumbs>=2)
                    {
                        var a=aligned[last].Pose;
                        // The pointing wrist rises before the change of hand shape.
                        // A sideways or lowering point can qualify the following noun.
                        if (aligned[last-1].Pose[arm+1]-a[arm+1]>.03f*width &&
                            p[arm+1]>=y && Math.Abs(p[arm]-a[arm])<.22f*width) return true;
                    }
                }
                else thumbs=0;
            }
        }
        return false;
    }

    // Only a unique pause with at least eight valid frames per side can yield a hint.
    bool ContainsHello()
    {
        int n = frames.Count;
        if (n < 16) return false;
        LongPause(out int cut);
        if (cut < 8 || n-cut < 8) return false;
        // The clone shares the read-only model, but not the frame lists or results.
        var part = (SignRecognizer)MemberwiseClone();
        bool Matches(int start,int length)
        {
            part.frames = frames.GetRange(start,length);
            return part.Rank(out _,out _,out _,out _)=="9001" && part.GreetingTerm=="你好";
        }
        return Matches(0,cut) != Matches(cut,n-cut);
    }

    static int RightHand(Frame frame,float width)
    {
        var p=frame.Pose;
        var h=frame.Hands;
        int start=-1;
        float nearest=.62f*width;
        for (int i=3;i<h.Length;i+=65)
        {
            float d=Length(h[i]*frame.Aspect-p[48],h[i+1]-p[49]);
            if (d<nearest) { start=i; nearest=d; }
        }
        return start;
    }

    // Only show a local example after whole-sign recognition has abstained.
    // Track the observed finger motion across at most one missed frame.
    string SpotWord()
    {
        if (frames.Count<8) return null;
        int count=0, last=-3, centered=0, reversals=0, direction=0;
        float previous=0, tilt=0, min=0, max=0, startY=0, bend=0;
        string active=null, found=null;
        bool pressed=false;
        void FinishRun()
        {
            if (pressed && reversals<=1 && max-min<=.38f) found=active;
        }
        for (int t=0;t<frames.Count;t++)
        {
            var frame=frames[t];
            var p=frame.Pose;
            var h=frame.Hands;
            float width=Length(p[33]-p[36],p[34]-p[37]);
            float cx=(p[33]+p[36])/2, cy=(p[34]+p[37])/2;
            if (width<=.05f || p[49]>=cy+.8f*width) continue;
            int start=RightHand(frame,width);
            if (start<0) continue;
            float X(int i) => h[start+3*i]*frame.Aspect;
            float Y(int i) => h[start+3*i+1];
            float Z(int i) => h[start+3*i+2]*frame.Aspect;
            float Span(int a,int b) => Length(X(a)-X(b),Y(a)-Y(b),Z(a)-Z(b));
            float palm=Span(0,9);
            if (palm<.01f) continue;
            float x=(X(8)-cx)/width, y=(Y(8)-cy)/width;
            float slope=(X(8)-X(5))/palm, up=(Y(5)-Y(8))/palm, middle=(Y(9)-Y(12))/palm;
            float lead=Math.Min(Math.Min(Y(4),Y(12)),Math.Min(Y(16),Y(20)))-Y(8);
            bool otherLow=p[46]>cy+.55f*width;
            string id;
            float fingers=0;
            if (up>.55f && middle<.25f && lead>.42f*palm && x<-.15f && y>-.8f && y<.3f &&
                frame.MouthVisible && Length(X(8)-(p[27]+p[30])/2,Y(8)-(p[28]+p[31])/2)>.28f*width)
                id="0109";
            else
            {
                x=(X(9)-cx)/width;
                y=(Y(9)-cy)/width;
                if (!otherLow || x>=-.25f || y<-.4f || y>.50f || Y(0)-Y(9)<.68f*palm ||
                    up<.33f || middle<.35f || Span(8,12)>.38f*palm) continue;
                if (Span(20,0)>1.24f*palm && X(5)-X(17)>.40f*palm && x<-.50f)
                {
                    id="2498";
                    fingers=(up+middle+(Y(13)-Y(16)+Y(17)-Y(20))/palm)/4;
                }
                else if (Span(20,0)<1.20f*palm && Z(5)-Z(17)>.25f*palm)
                    id="0198";
                else continue;
            }
            if (id!=active || t-last>2)
            {
                FinishRun();
                pressed=false;
                active=id;
                count=centered=reversals=direction=0;
                previous=min=max=x;
                startY=y;
                bend=fingers;
            }
            count++;
            last=t;
            if (x<-.4f && y>-.5f && otherLow) centered++;
            min=Math.Min(min,x);
            max=Math.Max(max,x);
            float delta=x-previous;
            if (Math.Abs(delta)>.09f && (id!="0109" || delta*(slope-tilt)>.008f))
            {
                int sign=Math.Sign(delta);
                if (direction!=0 && sign!=direction) reversals++;
                direction=sign;
            }
            previous=x;
            tilt=slope;
            if (count<=3) startY=Math.Min(startY,y);
            bend=Math.Max(bend,fingers);
            if (count<6) continue;
            if (id=="0109" && 2*centered>count && reversals>=2 && max-min>.20f) return id;
            if (id=="2498" && count>=7 && max-min<.32f && y-startY>.055f && bend-fingers>.13f)
                pressed=true;
            if (id=="0198" && max-min<.32f && reversals<=1 && y-startY>.15f && y>.02f)
                pressed=true;
        }
        FinishRun();
        return found;
    }

    public string Predict(out float score, out string guidance)
    {
        var id=Classify(out score,out var top,out _,out _);
        guidance=null;
        if (id!=null) return id;
        if (Comparison.Length==0 && (possibleHello || ContainsHello() || (Suggestion==null && QuickHello(true))))
        {
            PartialGreeting=true;
            Suggestion=null;
        }
        if (temporal!=null && !PartialGreeting && Comparison.Length==0 && Suggestion==null)
            PartialWord=SpotWord();
        if (PartialWord!=null) guidance="仅识别到相似片段，请对照示范";
        else if (PartialTerm!=null) guidance=$"片段可能是「{PartialTerm}」";
        else if (Comparison.Length>0) guidance="尚未确认，可对照下方示范或重试";
        else if (top.Length==0) guidance="没有看清抬手动作，请让双手完整入镜";
        else if (Pair(top,"1325","2092")) guidance="拇指动作不清楚，请放慢速度再做一次";
        else if (Pair(top,"1925","5742")) guidance="请正对相机，清楚展示食指的指向";
        else guidance="动作未确定，请完整做一次并放下双手";
        return null;
    }

    static bool Pair(string[] top,string a,string b) =>
        top[0]==a && top[1]==b || top[0]==b && top[1]==a;

    // Reuse the weighted training distances from the word ranking.
    bool Outside(float[] feature, float[] distances)
    {
        if (outsideWeights==null) return false;
        double evidence=0;
        for (int i=0;i<count;i++)
            evidence+=outsideWeights[i]*Math.Exp(-distances[i]/outsideWidth);
        for (int i=count;i<outsideWeights.Length;i++)
        {
            int offset=(i-count)*Dimension;
            float d=0;
            for (int j=0;j<Dimension;j++)
                d+=Math.Abs(outsideExamples[offset+j]-feature[j])*scales[j];
            evidence+=outsideWeights[i]*Math.Exp(-d/outsideWidth);
        }
        return evidence>=.34;
    }

    double[] Scores(float[] feature, out float nearest, float[] distances=null)
    {
        nearest = float.MaxValue;
        var logits = new double[labels.Length];
        for (int i = 0; i < count; i++)
        {
            int offset = i * Dimension;
            float raw = 0, d = 0;
            for (int j = 0; j < Dimension; j++)
            {
                float delta = Math.Abs(examples[offset+j] - feature[j]);
                raw += delta;
                d += delta * scales[j];
            }
            nearest = Math.Min(nearest, raw);
            if (distances!=null) distances[i]=d;
            double kernel = Math.Exp(-d/kernelWidth);
            for (int c = 0; c < logits.Length; c++) logits[c] += coefficients[i*logits.Length+c]*kernel;
        }
        return logits;
    }

    // Evaluate the two observed halves without re-entering the full classifier.
    double[] Part(int start, int count)
    {
        var feature = Features(frames.GetRange(start,count),out int observed,out _,out _,out _);
        return feature == null || observed<2 ? null : Scores(feature,out _);
    }

    static string Greeting(string id)
    {
        switch (id)
        {
            case "1925": return "你好";
            case "1224": return "早上好";
            case "3645": return "下午好";
            case "1406": return "晚上好";
            default: return null;
        }
    }

    bool Leads(double[] scores, string target, bool atThumb=false)
    {
        if (scores==null) return false;
        double value = double.NegativeInfinity, rival = double.NegativeInfinity;
        for (int i=0; i<labels.Length; i++)
        {
            if (labels[i]==target) value = scores[i];
            else if (labels[i]!="9001") rival = Math.Max(rival,scores[i]);
        }
        return atThumb ? value>=.15 && value-rival>=.07 : value>=minScore && value-rival>=.10;
    }

    // Match the right arm, wrist speed, finger direction and hand shape in order.
    // The compact templates have 12 fractional bits. The last 14 lengths have double weight.
    double HelloSupport(float[] feature)
    {
        if (helloWeights == null) return 0;
        var sample = new float[HelloDimension];
        int k = 0;
        for (int t=0; t<Samples; t++)
        {
            int start = t * (Dimension / Samples);
            for (int j=3; j<12; j+=6)
                for (int i=0; i<3; i++) sample[k++] = feature[start+j+i];
            for (int j=14; j<28; j+=4)
            {
                sample[k++] = feature[start+j];
                sample[k++] = feature[start+j+1];
            }
            for (int j=164; j<178; j++) sample[k++] = 2 * feature[start+j];
        }
        double score = 0;
        k = 0;
        foreach (float weight in helloWeights)
        {
            float sum = 0;
            for (int j=0; j<sample.Length; j++)
            {
                float diff = sample[j] - helloExamples[k++] / 4096f;
                sum += diff * diff;
            }
            score += weight * Math.Exp(-Math.Sqrt(sum));
        }
        return score;
    }

    // Use observed right-hand shapes only. Left-handed capture is mirrored before tracking.
    int ThumbOnset(int first, int last, out bool continuous)
    {
        var aligned=LevelFrames(frames);
        float y=0, width=0;
        foreach (var f in aligned)
        {
            var p=f.Pose;
            y+=.5f*(p[34]+p[37]);
            width+=Length(p[33]-p[36],p[34]-p[37]);
        }
        y/=aligned.Count;
        width/=aligned.Count;
        int span=last-first+1, onset=-1, points=0, thumbs=0;
        bool lowered=false;
        continuous=false;
        var tracks=new[] { new float[frames.Count][],new float[frames.Count][] };
        for (int i=first;i<=last;i++)
        {
            if (aligned[i].Pose[49]>=y+.82f*width)
            {
                if (points>0) lowered=true;
                continue;
            }
            MatchHands(aligned[i],i,y,width,tracks);
            var hand=tracks[1][i];
            if (hand==null) continue;
            if (hand[13]>-.25f)
            {
                float rest=(Distance(hand,12,0)+Distance(hand,16,0)+Distance(hand,20,0))/3;
                if (onset<0 && 20*(i-first)<11*span && Distance(hand,8,0)-rest>=.12f) points++;
                continue;
            }
            float highest=Math.Min(Math.Min(hand[25],hand[37]),Math.Min(hand[49],hand[61]));
            if (i-first<span/3 || highest-hand[13]<.10f || Distance(hand,4,0)<.30f) continue;
            if (onset<0) onset=i;
            thumbs++;
            continuous=points>=2 && thumbs>=2 && !lowered;
        }
        return points>0 && thumbs>0 ? onset : -1;
    }

    bool CheckGreeting(int first, int last, double jointScore, double support, bool canCompare)
    {
        bool confident = jointScore >= .32;
        int middle = first + (last-first+1)/2;
        var left = Part(0,middle+1);
        var right = Part(middle,frames.Count-middle);
        if (left == null || right == null) return confident;

        double prefix = double.NegativeInfinity, next = double.NegativeInfinity;
        double suffix = double.NegativeInfinity;
        double otherLeft = double.NegativeInfinity, otherRight = double.NegativeInfinity;
        double point = double.NegativeInfinity;
        string term = null;
        for (int i=0; i<labels.Length; i++)
        {
            if (labels[i]=="9001") continue;
            string greeting = Greeting(labels[i]);
            if (labels[i]=="1925" || labels[i]=="5742") point=Math.Max(point,left[i]);
            if (greeting==null) otherLeft = Math.Max(otherLeft,left[i]);
            else if (left[i]>prefix)
            {
                next = prefix;
                prefix = left[i];
                term = greeting;
            }
            else next = Math.Max(next,left[i]);
            if (labels[i]=="2092") suffix = right[i];
            else otherRight = Math.Max(otherRight,right[i]);
        }
        // A strong competing word such as 谢谢 is evidence against a greeting.
        if ((otherLeft>=.28 && otherLeft-prefix>=.12) ||
            (otherRight>=.28 && otherRight-suffix>=.12)) return false;
        double rival = Math.Max(next,otherLeft);
        bool usual = confident || (jointScore>=.25 && term=="你好" && prefix>=.15 && suffix>=.15 &&
            prefix-.5*rival>=.05 && suffix-.5*otherRight>=.05);
        // Preserve a pending comparison. Confirm both components and veto a time-of-day rival.
        if (support>=.30 && (usual || !canCompare) && term=="你好" && prefix>next &&
            prefix>=.10 && suffix>=.10 && prefix-.5*rival>=.03 && suffix-.5*otherRight>=.03)
        {
            GreetingTerm = term;
            return true;
        }
        if (!usual)
        {
            // Pointing can also mean "there". Offer a comparison only, never a direct answer.
            if (!canCompare && support>=.15 && suffix>=.15 && suffix-.5*otherRight>=.05 &&
                point>=.10 && point>=Math.Max(prefix,otherLeft) && !LongPause(out _))
            {
                ThumbOnset(first,last,out possibleHello);
            }
            return false;
        }
        bool clearLeft = prefix>=minScore && prefix-rival>=.10;
        bool clearRight = suffix>=minScore && suffix-otherRight>=.10;
        if (clearLeft && clearRight) GreetingTerm = term;
        else if (term=="你好" && (clearLeft || clearRight))
        {
            // Only refine a generic greeting. Shorten the uncertain half by one frame,
            // then require both parts to pass again at the same new boundary.
            int cut = clearLeft ? middle+1 : middle-1;
            bool both = clearLeft
                ? Leads(Part(cut,frames.Count-cut),"2092") && Leads(Part(0,cut+1),"1925")
                : Leads(Part(0,cut+1),"1925") && Leads(Part(cut,frames.Count-cut),"2092");
            if (both) GreetingTerm = "你好";
        }
        return true;
    }

    // Gaussian error linear unit, with a polynomial approximation to erf.
    static float Gelu(float x)
    {
        double a = Math.Abs((double)x) * .7071067811865475;
        double t = 1 / (1 + .3275911*a);
        double erfc = (((((1.061405429*t-1.453152027)*t)+1.421413741)*t-.284496736)*t+.254829592)*t*Math.Exp(-a*a);
        return (float)(.5*x*(x<0 ? erfc : 2-erfc));
    }

    // Three temporal convolutions on the same eight samples. The last class
    // represents background and can only veto a decision, never supply a word.
    double TemporalSupport(float[] feature, int target, out bool agrees)
    {
        const int channels = Dimension/Samples;
        var z = new float[Dimension];
        for (int j=0; j<channels; j++)
            for (int i=0; i<Samples; i++)
                z[Samples*j+i]=Math.Clamp((feature[channels*i+j]-temporal[j])/temporal[channels+j],-6,6);
        int offset=channels*2;
        float[] Conv(float[] input, int output, int kernel)
        {
            int count=input.Length/Samples;
            var result=new float[Samples*output];
            int bias=offset+kernel*count*output;
            for (int c=0; c<output; c++)
                for (int i=0; i<Samples; i++)
                {
                    float y=temporal[bias+c];
                    int w=offset+kernel*count*c;
                    for (int s=0; s<count; s++)
                        for (int j=0; j<kernel; j++,w++)
                        {
                            int t=i+j-kernel/2;
                            if (t>=0 && t<Samples) y+=input[s*Samples+t]*temporal[w];
                        }
                    result[c*Samples+i]=Gelu(y);
                }
            offset=bias+output;
            return result;
        }
        z=Conv(z,128,1);
        z=Conv(z,160,3);
        z=Conv(z,192,3);
        // Pool the first and second halves separately to retain their order.
        for (int i=0;i<384;i++) z[i]=(z[4*i]+z[4*i+1]+z[4*i+2]+z[4*i+3])/4;
        var logits=new float[labels.Length+1];
        int winner=0;
        for (int i=0;i<logits.Length;i++)
        {
            for (int j=0;j<384;j++) logits[i]+=z[j]*temporal[offset++];
            if (logits[i]>logits[winner]) winner=i;
        }
        agrees=winner==target;
        double sum=0;
        foreach (float value in logits) sum+=Math.Exp(value-logits[target]);
        return 1/sum;
    }

    // Keep existing answers and comparisons. Only retry a lone left-hand sign
    // when the primary pass would otherwise show no example at all.
    internal string Classify(out float score, out string[] top, out float gap, out float nearest)
    {
        string id=Rank(out score,out top,out gap,out nearest);
        if (id!=null || temporal==null || frames.Count<8 || Comparison.Length>0 ||
            Suggestion!=null || possibleHello || !LeftOnly()) return id;

        var other=Mirror();
        id=other.Rank(out float s,out var order,out float margin,out float distance);
        if (id==null) return null;
        if (id=="9001")
        {
            if (s<.36f || margin<.12f || (other.GreetingTerm!=null && other.GreetingTerm!="你好") ||
                !other.QuickHello() || other.LongPause(out _) || other.HelloSupport(other.Features())<.30)
                return null;
            GreetingTerm="你好";
        }
        else if (s<.50f || margin<.32f ||
                 other.TemporalSupport(other.Features(),Array.IndexOf(labels,id),out _)<.90)
            return null;
        score=s;
        top=order;
        gap=margin;
        nearest=distance;
        return id;
    }

    SignRecognizer Mirror()
    {
        var other=(SignRecognizer)MemberwiseClone();
        other.frames=new List<Frame>(frames.Count);
        foreach (var frame in frames)
        {
            // Swap paired shoulders, elbows, wrists and finger landmarks.
            var pose=new float[frame.Pose.Length];
            for (int j=27;j<pose.Length;j+=3)
            {
                int k=j+(j%6==3 ? 3 : -3);
                pose[j]=frame.Aspect-frame.Pose[k];
                pose[j+1]=frame.Pose[k+1];
                pose[j+2]=frame.Pose[k+2];
            }
            var hands=(float[])frame.Hands.Clone();
            for (int h=0;h<hands[0];h++)
                for (int j=3+65*h;j<66+65*h;j+=3) hands[j]=1-hands[j];
            other.frames.Add(new Frame { Pose=pose, Hands=hands, Aspect=frame.Aspect, MouthVisible=frame.MouthVisible });
        }
        return other;
    }

    bool LeftOnly()
    {
        float level=0;
        foreach (var frame in frames)
        {
            var p=frame.Pose;
            level+=.5f*(p[34]+p[37])+.82f*Length(p[33]-p[36],p[34]-p[37]);
        }
        level/=frames.Count;
        int count=0;
        foreach (var frame in frames)
        {
            if (frame.Pose[49]<level) return false;
            if (frame.Pose[46]<level) count++;
        }
        return count>=3;
    }

    // Recheck the model's first choice on observed hands only. Position alone
    // cannot identify a word. Use a contradiction to request a comparison.
    bool CheckMotion(string id)
    {
        bool parent=id=="0396" || id=="2832";
        float closest=float.MaxValue, twiceArea=0, firstX=0, firstY=0, lastX=0, lastY=0;
        int visible=0, contacts=0, points=0;
        foreach (var frame in frames)
        {
            var p=frame.Pose;
            var h=frame.Hands;
            float width=Length(p[33]-p[36],p[34]-p[37]);
            float cx=(p[33]+p[36])/2, cy=(p[34]+p[37])/2;
            if (width<=.05f || p[49]>=cy+width) continue;
            int start=RightHand(frame,width);
            if (start<0) continue;
            float X(int finger) => h[start+3*finger]*frame.Aspect;
            float Y(int finger) => h[start+3*finger+1];
            if (id=="1188")
            {
                // Area enclosed by the path of the knuckles in front of the chest.
                float x=((X(5)+X(9)+X(13)+X(17))/4-cx)/width;
                float y=((Y(5)+Y(9)+Y(13)+Y(17))/4-cy)/width;
                if (Math.Abs(x)>=.60f || y<=-.25f || y>=.90f) continue;
                if (points++==0) { firstX=x; firstY=y; }
                else twiceArea+=lastX*y-lastY*x;
                lastX=x;
                lastY=y;
                continue;
            }
            if (!frame.MouthVisible) continue;
            visible++;
            int tip=id=="0396" ? 4 : 8;
            float dx=parent ? X(tip) : (X(8)+X(12))/2;
            float dy=parent ? Y(tip) : (Y(8)+Y(12))/2;
            float distance=Length(dx-(p[27]+p[30])/2,dy-(p[28]+p[31])/2)/width;
            closest=Math.Min(closest,distance);
            if (!parent || distance>.15f) continue;
            // A fingertip at the lower lip can also mean water. Only promote
            // the mother candidate when the index finger is upright.
            if (id=="2832" && Math.Abs(X(5)-dx)*4>Y(5)-dy) continue;
            float next=Y(tip==4 ? 8 : 4);
            for (int j=12;j<=20;j+=4) next=Math.Min(next,Y(j));
            if (next-dy>=.10f*width) contacts++;
        }
        if (parent) return contacts>=2;
        if (id=="1188")
            return points<5 || Math.Abs(twiceArea+lastX*firstY-lastY*firstX)<.20f;
        if (visible<3) return true;
        if (id=="3388") return closest<=.35f;
        if (id=="2455") return closest>=.20f;
        throw new ArgumentException("Unsupported motion check",nameof(id));
    }

    string Rank(out float score, out string[] top, out float gap, out float nearest)
    {
        possibleHello=false;
        Comparison=Array.Empty<string>();
        GreetingTerm=null;
        PartialGreeting=false;
        PartialTerm=null;
        PartialWord=null;
        Suggestion=null;
        score = gap = nearest = 0;
        top = Array.Empty<string>();
        float[] feature = Features(frames, out int handFrames, out bool raisedThumb, out int first, out int last);
        if (feature == null) return null;
        var distances=outsideWeights==null ? null : new float[count];
        var logits = Scores(feature, out nearest, distances);
        var ranking = (string[])labels.Clone();
        Array.Sort(logits, ranking);
        int k = labels.Length-1;
        top = new[] { ranking[k], ranking[k-1], ranking[k-2] };
        score = Math.Max(0, Math.Min(1, (float)logits[k]));
        gap = (float)(logits[k]-logits[k-1]);
        if (handFrames < 2 || nearest > maxDistance) return null;
        // A raised thumb (爸爸) or index finger (妈妈) must reach the lips.
        if ((top[0]=="0396" || top[0]=="2832") && temporal!=null && handFrames>=3 &&
            score>=.18f && gap>=.025f && nearest<=32f && CheckMotion(top[0]) &&
            TemporalSupport(feature,Array.IndexOf(labels,top[0]),out _)>=.75 && !LongPause(out _))
            return Outside(feature,distances) ? null : top[0];
        if (score < minScore) return null;
        double jointScore = logits[k] - .5 * logits[k-1];
        // A close third choice weakens the evidence for showing just the first two.
        bool canCompare = logits[k-1] >= .15 && logits[k]+logits[k-1]-logits[k-2] >= .41;
        if (gap >= minGap)
        {
            bool confident = jointScore >= .32;
            if (top[0]=="9001")
            {
                double support = raisedThumb && handFrames>=3 && (jointScore>=.25 || !canCompare)
                    ? HelloSupport(feature) : 0;
                if (raisedThumb && (jointScore>=.25 || support>=.15) &&
                    CheckGreeting(first,last,jointScore,support,canCompare))
                {
                    bool paused=LongPause(out _);
                    if (GreetingTerm==null && support>=.10 && !paused)
                    {
                        int onset=ThumbOnset(first,last,out _);
                        bool Confirms(int cut) => Leads(Part(0,cut+1),"1925",true) &&
                            Leads(Part(cut,frames.Count-cut),"2092",true);
                        if (onset>first && (Confirms(onset) || Confirms(onset-1))) GreetingTerm="你好";
                    }
                    if (GreetingTerm=="你好" && paused) GreetingTerm=null;
                    return top[0];
                }
                if (confident) return null;
            }
            // Near the decision boundary, show both likely signs when the third trails far behind.
            else
            {
                bool accept=confident && (jointScore >= .36 || logits[k-1] < .20 ||
                            logits[k-1] < 2 * logits[k-2]);
                if (temporal!=null)
                {
                    // Very short tracks do not show whether the pointing motion repeats.
                    if (top[0]=="5742" && handFrames<4)
                    {
                        Suggestion=top[0];
                        return null;
                    }
                    double support=TemporalSupport(feature,Array.IndexOf(labels,top[0]),out bool agrees);
                    bool original=accept ? agrees || support>=.10 : jointScore>=.25 && support>=.9925;
                    // Require higher temporal odds when the first two template scores are close.
                    bool Supported(double limit) => support>=1/(1+Math.Exp((jointScore-limit)/.04));
                    if (original)
                        accept=support>=.80 || (Supported(.36) && !(canCompare && Pair(top,"0356","6304")));
                    else
                    {
                        accept=false;
                        if (handFrames>=4 && nearest<=45f && support>=.95 && Supported(.41) && !LeftOnly())
                        {
                            double total=0;
                            foreach (double value in logits) total+=value;
                            accept=total>=.55;
                        }
                    }
                }
                if (accept)
                {
                    if (Outside(feature,distances)) return null;
                    if ((top[0]=="3388" || top[0]=="2455" || top[0]=="1188") && !CheckMotion(top[0]))
                    {
                        Suggestion=top[0];
                        return null;
                    }
                    return top[0];
                }
            }
        }
        if (canCompare)
            Comparison=new[] { top[0],top[1] };
        else if (top[0]!="9001" && gap>=.20f && jointScore>=.25 && nearest<=30f)
        {
            // A single video to compare, never a prediction. Low total response can
            // indicate a close match to an out-of-vocabulary training example.
            double total=0;
            foreach (double value in logits) total+=value;
            if (total>=.65) Suggestion=top[0];
        }
        return null;
    }
}
