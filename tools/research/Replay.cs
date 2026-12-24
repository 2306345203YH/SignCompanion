using System;
using System.IO;
using System.Text;

// Binary test harness runs the identical feature and classification code as Unity.
internal static class Replay
{
    static float[] ReadFloats(BinaryReader stream, int length)
    {
        var result = new float[length];
        Buffer.BlockCopy(stream.ReadBytes(length*4), 0, result, 0, length*4);
        return result;
    }

    static void Main(string[] args)
    {
        bool classify = args.Length >= 3;
        float aspect = args.Length == 4 ? float.Parse(args[3], System.Globalization.CultureInfo.InvariantCulture) : 1f;
        var recognizer = classify ? new SignRecognizer(File.ReadAllBytes(args[2])) : new SignRecognizer();
        using (var input = new BinaryReader(File.OpenRead(args[0])))
        using (var output = new BinaryWriter(File.Create(args[1])))
        {
            while (input.BaseStream.Position < input.BaseStream.Length)
            {
                recognizer.Reset();
                int n = input.ReadInt32();
                for (int t = 0; t < n; ++t)
                {
                    var raw = ReadFloats(input, 130);
                    var pose = ReadFloats(input, 132);
                    var hands = new float[raw[1] == 0 ? 1 : raw[66] == 0 ? 66 : 131];
                    hands[0] = (hands.Length-1)/65;
                    Array.Copy(raw, 0, hands, 1, hands.Length-1);
                    recognizer.Add(hands, pose[3] == 0 ? Array.Empty<float>() : pose, aspect);
                }
                if (classify)
                {
                    string guess = recognizer.Classify(out float score, out string[] top, out float gap, out float nearest);
                    var prediction = recognizer.Predict(out float displayed, out string guidance);
                    if (prediction != guess || displayed != score || (guess == null) != !string.IsNullOrWhiteSpace(guidance))
                        throw new InvalidDataException("Prediction, score or retry guidance differs from classifier output");
                    bool compare=recognizer.Comparison.Length>0;
                    if (compare && (guess!=null || recognizer.Comparison[0]!=top[0] || recognizer.Comparison[1]!=top[1]))
                        throw new InvalidDataException("Manual comparison conflicts with classification");
                    output.Write(guess != null);
                    output.Write(Encoding.ASCII.GetBytes(top.Length == 0 ? "------------" : string.Concat(top)));
                    output.Write(score);
                    output.Write(gap);
                    output.Write(nearest);
                    output.Write(compare);
                }
                else
                {
                    var feature = recognizer.Features();
                    output.Write(feature != null);
                    if (feature != null)
                        foreach (float value in feature) output.Write(value);
                }
            }
        }
    }
}
