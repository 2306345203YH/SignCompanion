using System;
using System.IO;
using System.Text.Json;

// Read an upright hand/pose stream and call exactly the public entry points used by SignCamera.
var recognizer = new SignRecognizer(File.ReadAllBytes(args[0]));
using var file = new BinaryReader(File.OpenRead(args[1]));
while (file.BaseStream.Position < file.BaseStream.Length)
{
    recognizer.Reset();
    float aspect = file.ReadSingle();
    int length = file.ReadInt32();
    for (int i = 0; i < length; i++)
    {
        float[] row = new float[262];
        for (int j = 0; j < row.Length; j++) row[j] = file.ReadSingle();
        int n = row[1] == 0 ? 0 : row[66] == 0 ? 1 : 2;
        var hands = new float[1 + 65*n];
        hands[0] = n;
        Array.Copy(row, 0, hands, 1, 65*n);
        recognizer.Add(hands, row[133] == 0 ? Array.Empty<float>() : row[130..], aspect);
    }
    var predict = recognizer.Predict(out float score, out string retry);
    Console.WriteLine(JsonSerializer.Serialize(new { predict, score, retry, comparison=recognizer.Comparison,
        shown = predict == null ? null : $"{score:0.00}" }));
}
