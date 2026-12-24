using System;
using System.Diagnostics;
using System.IO;
using System.Linq;

// Local CPU microbenchmark of a single Classify call, excluding file loading and tracking.
static class Timing
{
    static long Measure(Action predict)
    {
        var sw = Stopwatch.StartNew();
        predict();
        sw.Stop();
        return sw.ElapsedTicks;
    }
    static double Median(long[] times) => times.OrderBy(x=>x).ElementAt(times.Length/2)*1000.0/Stopwatch.Frequency;

    static void Main(string[] args)
    {
        var data=File.ReadAllBytes(args[0]);
        var before=new Baseline(data);
        var after=new Candidate(data);
        using var stream=new BinaryReader(File.OpenRead(args[1]));
        while(stream.BaseStream.Position<stream.BaseStream.Length)
        {
            string tag=stream.ReadString();
            int n=stream.ReadInt32();
            before.Reset();
            after.Reset();
            for(int i=0;i<n;i++)
            {
                var row=new float[262];
                Buffer.BlockCopy(stream.ReadBytes(262*4),0,row,0,262*4);
                var pose=row[133]==0 ? Array.Empty<float>():row[130..];
                var hands=new float[row[1]==0 ? 1:row[66]==0 ? 66:131];
                hands[0]=(hands.Length-1)/65;
                Array.Copy(row,0,hands,1,hands.Length-1);
                before.Add(hands,pose,.75f);
                after.Add(hands,pose,.75f);
            }
            Action a=()=>before.Classify(out _,out _,out _,out _);
            Action b=()=>after.Classify(out _,out _,out _,out _);
            for(int i=0;i<6;i++){ a();b(); }
            var oldTime=new long[31];
            var newTime=new long[31];
            for(int i=0;i<oldTime.Length;i++)
            {
                if(i%2==0){oldTime[i]=Measure(a);newTime[i]=Measure(b);}
                else {newTime[i]=Measure(b);oldTime[i]=Measure(a);}
            }
            Console.WriteLine($"{tag} {before.Count} {after.Count} {Median(oldTime):F2} {Median(newTime):F2}");
        }
    }
}
