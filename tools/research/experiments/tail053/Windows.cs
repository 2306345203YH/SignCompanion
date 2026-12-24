using System;
using System.IO;
using System.Text.Json;

var weights=File.ReadAllBytes(args[0]);
var prior=new Previous.SignRecognizer(weights);
var current=new SignRecognizer(weights);
using var input=new BinaryReader(Console.OpenStandardInput());
while (true)
{
    byte[] size=input.ReadBytes(4);
    if (size.Length==0) break;
    prior.Reset();
    current.Reset();
    if (current.PartialWord!=null) throw new InvalidDataException("Stale partial word");
    int n=BitConverter.ToInt32(size), good=0;
    for (int i=0;i<n;i++)
    {
        var row=new float[262];
        for (int j=0;j<row.Length;j++) row[j]=input.ReadSingle();
        int count=row[1]==0 ? 0 : row[66]==0 ? 1 : 2;
        var hands=new float[1+65*count];
        hands[0]=count;
        Array.Copy(row,0,hands,1,65*count);
        var pose=row[133]==0 ? Array.Empty<float>() : row[130..];
        prior.Add(hands,pose,.75f);
        current.Add(hands,pose,.75f);
        if (pose.Length>0 && pose[47]>=.5f && pose[51]>=.5f) good++;
    }
    if (n<8 || good<8)
    {
        Console.WriteLine(JsonSerializer.Serialize(new { n,good,insufficient=true }));
        continue;
    }
    string before=prior.Predict(out var a,out var message);
    string predict=current.Predict(out var score,out var guidance);
    string word=current.PartialWord;
    if (predict!=before || score!=a || current.PartialGreeting!=prior.PartialGreeting ||
        current.GreetingTerm!=prior.GreetingTerm || current.PartialTerm!=prior.PartialTerm ||
        current.Suggestion!=prior.Suggestion || !current.Comparison.AsSpan().SequenceEqual(prior.Comparison) ||
        (word==null ? message!=guidance : before!=null || prior.PartialGreeting ||
        prior.Suggestion!=null || prior.Comparison.Length!=0 || guidance!="仅识别到相似片段，请对照示范"))
        throw new InvalidDataException("Previous output changed");
    Console.WriteLine(JsonSerializer.Serialize(new { n,good,predict,score,word,current.PartialTerm,
        current.Suggestion,current.Comparison,current.PartialGreeting,current.GreetingTerm,message,guidance }));
}
