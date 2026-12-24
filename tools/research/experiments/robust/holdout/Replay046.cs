using System;
using System.IO;
using System.Linq;
using System.Text.Json;

// Compile this driver against both unmodified phone classifiers. The historical
// single-clip benchmark scores all clips. Check the phone visibility gate separately.
var model = new SignRecognizer(File.ReadAllBytes(args[0]));
using var input = new BinaryReader(Console.OpenStandardInput());
while (true)
{
    byte[] size = input.ReadBytes(4);
    if (size.Length == 0) break;
    int n = BitConverter.ToInt32(size);
    model.Reset();
    if (model.GreetingTerm!=null || model.Comparison.Length!=0)
        throw new InvalidDataException("Previous answer retained");
#if NEW_HINTS
    if (model.PartialGreeting || model.Suggestion!=null)
        throw new InvalidDataException("Previous hint retained");
#endif
    int good=0, detected=0;
    for (int i=0; i<n; i++)
    {
        var row = new float[262];
        for (int j=0; j<row.Length; j++) row[j]=input.ReadSingle();
        int count = row[1]==0 ? 0 : row[66]==0 ? 1 : 2;
        var hands = new float[1+65*count];
        hands[0] = count;
        Array.Copy(row, 0, hands, 1, 65*count);
        var pose = row[133]==0 ? Array.Empty<float>() : row[130..];
        model.Add(hands,pose,.75f);
        if (pose.Length>0 && pose[47]>=.5f && pose[51]>=.5f) good++;
        if (count>0) detected++;
    }
    string id = model.Classify(out float score,out var top,out float gap,out float nearest);
    var comparison = model.Comparison.ToArray();
    var term = model.GreetingTerm;
#if NEW_HINTS
    string first = model.Suggestion;
    if (model.PartialGreeting) throw new InvalidDataException("Partial before prediction");
#endif
    string predict = model.Predict(out var displayed, out var retry);
    if (predict!=id || score!=displayed || !comparison.SequenceEqual(model.Comparison) ||
        term!=model.GreetingTerm || (id==null)!=!string.IsNullOrWhiteSpace(retry) ||
        (term!=null && id!="9001") ||
        (comparison.Length!=0 && (predict!=null || comparison.Length!=2 || !comparison.SequenceEqual(top.Take(2)))))
        throw new InvalidDataException("Inconsistent classifier result");
#if NEW_HINTS
    bool partial = model.PartialGreeting;
    string suggestion = model.Suggestion;
    if ((partial && suggestion!=null) ||
        ((partial || suggestion!=null) && (id!=null || term!=null || comparison.Length!=0)) ||
        (suggestion!=null && (suggestion=="9001" || top.Length==0 || top[0]!=suggestion)))
        throw new InvalidDataException("Unexpected or conflicting hint");
    if (partial || suggestion!=null)
    {
        if (model.Classify(out _,out _,out _,out _)!=null || model.PartialGreeting || model.Suggestion!=first)
            throw new InvalidDataException("Classify did not reproduce current hints");
        if (model.Predict(out _,out _)!=null || model.PartialGreeting!=partial || model.Suggestion!=suggestion)
            throw new InvalidDataException("Second prediction changed the hint");
    }
#endif
    Console.WriteLine(JsonSerializer.Serialize(new { n,good,detected,id,top,score,gap,nearest,comparison,term
#if NEW_HINTS
        ,partial,suggestion
#endif
    }));
}
