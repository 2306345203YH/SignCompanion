using System;
using System.IO;
using System.Text.Json;

// One labelled recording, no on-disk video or keypoint files.
var model = new SignRecognizer(File.ReadAllBytes(args[0]));
using var input = new BinaryReader(Console.OpenStandardInput());
int n = input.ReadInt32();
int good = 0, detected = 0;
for (int i=0; i<n; i++)
{
    var row = new float[262];
    for (int j=0; j<row.Length; j++) row[j]=input.ReadSingle();
    int count = row[1] == 0 ? 0 : row[66] == 0 ? 1 : 2;
    var hands = new float[1+65*count];
    hands[0] = count;
    Array.Copy(row, 0, hands, 1, 65*count);
    var pose = row[133] == 0 ? Array.Empty<float>() : row[130..];
    model.Add(hands, pose, .75f);
    if (pose.Length > 0 && pose[47] >= .5f && pose[51] >= .5f) good++;
    if (count>0) detected++;
}
string retry = "上身入镜时间太短，请后退一步重试";
float score = 0;
string predict = good < 8 ? null : model.Predict(out score, out retry);
Console.WriteLine(JsonSerializer.Serialize(new { n, good, detected, predict, score, retry }));
