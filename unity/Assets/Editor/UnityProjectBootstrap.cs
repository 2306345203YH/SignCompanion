using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using System.Linq;
using UnityEngine.Video;

public static class UnityProjectBootstrap
{
    private const string ScenePath = "Assets/Scenes/Main.unity";
    private const string OutputPath = "build/ChineseSignCompanion.apk";

    [MenuItem("Sign Companion/Configure Android and Build APK")]
    public static void ConfigureAndBuild()
    {
        ConfigurePlayer();
        AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        EnsureScene();
        AssetDatabase.SaveAssets();
        AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

        var absoluteOutput = Path.GetFullPath(OutputPath);
        Directory.CreateDirectory(Path.GetDirectoryName(absoluteOutput));
        var options = new BuildPlayerOptions
        {
            scenes = new[] { ScenePath },
            locationPathName = absoluteOutput,
            target = BuildTarget.Android,
            options = BuildOptions.None,
        };
        var report = BuildPipeline.BuildPlayer(options);
        var summary = report.summary;
        File.WriteAllText("unity-build-report.txt", $"result={summary.result}\nplatform={summary.platform}\noutput={summary.outputPath}\nsize={(summary.result == BuildResult.Succeeded ? new FileInfo(absoluteOutput).Length : 0)}\nerrors={summary.totalErrors}\nwarnings={summary.totalWarnings}\n");
        if (summary.result != BuildResult.Succeeded)
        {
            throw new Exception($"Unity Android build failed: {summary.result}, errors={summary.totalErrors}");
        }
        Debug.Log($"Android APK created: {summary.outputPath} ({new FileInfo(absoluteOutput).Length} bytes)");
    }

    private static void ConfigurePlayer()
    {
        EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.Android, BuildTarget.Android);
        PlayerSettings.companyName = "SYFANYI";
        PlayerSettings.productName = "手语随行";
        PlayerSettings.bundleVersion = "0.5.4";
        PlayerSettings.Android.bundleVersionCode = 27;
        PlayerSettings.allowedAutorotateToPortrait = true;
        PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
        PlayerSettings.allowedAutorotateToLandscapeLeft = false;
        PlayerSettings.allowedAutorotateToLandscapeRight = false;
        PlayerSettings.Android.minSdkVersion = AndroidSdkVersions.AndroidApiLevel28;
        PlayerSettings.Android.forceInternetPermission = false;
        PlayerSettings.Android.forceSDCardPermission = false;
        PlayerSettings.SetApplicationIdentifier(UnityEditor.Build.NamedBuildTarget.Android, "com.syfanyi.signcompanion");
    }

    private static void EnsureScene()
    {
        Directory.CreateDirectory("Assets/Scenes");
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var controllerObject = new GameObject("SignAppController");
        var controller = controllerObject.AddComponent<SignAppController>();
        controller.chineseFont = AssetDatabase.LoadAssetAtPath<Font>("Assets/Resources/Fonts/NotoSansSC-Regular.ttf");
        var json = File.ReadAllText("Assets/StreamingAssets/catalog/sign_catalog_300.json");
        controller.catalog = JsonUtility.FromJson<SignAppController.Catalog>(json).records;
        var sideJson = File.ReadAllText("Assets/StreamingAssets/catalog/side_views.json");
        var sides = JsonUtility.FromJson<SignAppController.SideViews>(sideJson).views;
        foreach (var view in sides)
        {
            var clip = AssetDatabase.LoadAssetAtPath<VideoClip>("Assets/" + view.video_file);
            if (!clip || clip.width != 256 || clip.height != 256 || clip.frameCount != (ulong)view.frames)
                throw new InvalidDataException("Invalid side view " + view.video_file);
            var entries = controller.catalog.Where(e => e.recognition_id == view.recognition_id).ToArray();
            if (entries.Length == 0 || entries.Any(e => e.side))
                throw new InvalidDataException("Missing or duplicate side mapping " + view.recognition_id);
            foreach (var entry in entries) entry.side = clip;
        }
        if (controller.catalog.Length != 300 || controller.catalog.Select(e => e.term).Distinct().Count() != 300)
            throw new InvalidDataException("Expected 300 unique daily words");
        var extra = File.ReadAllText("Assets/StreamingAssets/catalog/phrases.json");
        var phrases = JsonUtility.FromJson<SignAppController.Catalog>(extra).records;
        controller.catalog = controller.catalog.Concat(phrases).ToArray();
        if (phrases.Length != 15 || phrases.Any(e => !string.IsNullOrEmpty(e.recognition_id)) ||
            controller.catalog.Select(e => e.term).Distinct().Count() != controller.catalog.Length)
            throw new InvalidDataException("Invalid supplementary phrases");
        var sensesJson = File.ReadAllText("Assets/StreamingAssets/catalog/senses.json");
        var senses = JsonUtility.FromJson<SignAppController.Catalog>(sensesJson).records;
        foreach (var sense in senses)
        {
            var original = controller.catalog.First(e => e.recognition_id == sense.recognition_id);
            if (sense.video_file != original.video_file || string.IsNullOrEmpty(sense.recognition_id))
                throw new InvalidDataException("Invalid shared sign " + sense.term);
            sense.side = original.side;
        }
        controller.catalog = controller.catalog.Concat(senses).ToArray();
        if (senses.Length != 4 || controller.catalog.Select(e => e.term).Distinct().Count() != controller.catalog.Length)
            throw new InvalidDataException("Invalid shared terms");
        foreach (var entry in controller.catalog)
        {
            if (entry.kind == "missing" || entry.kind == "online") continue;
            entry.clip = AssetDatabase.LoadAssetAtPath<VideoClip>("Assets/" + entry.video_file);
            if (!entry.clip || entry.clip.length <= 0 || entry.clip.width != 256 || entry.clip.height != 256)
                throw new InvalidDataException(entry.term + " invalid clip " + entry.video_file);
        }
        var model = AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Resources/SignModel.bytes");
        if (!model || !controller.chineseFont) throw new InvalidDataException("Missing model or font");
        var labels = new SignRecognizer(model.bytes).Labels;
        var mapped = controller.catalog.Where(e => !string.IsNullOrEmpty(e.recognition_id)).ToArray();
        if (mapped.Any(e => !e.clip) ||
            !labels.OrderBy(s=>s).SequenceEqual(mapped.Select(e=>e.recognition_id).Distinct().OrderBy(s=>s)))
            throw new InvalidDataException("Recognition labels and playable entries disagree");
        Debug.Log($"Catalog: {controller.catalog.Count(e=>e.clip)} playable, {controller.catalog.Length} total");
        EditorUtility.SetDirty(controller);
        EditorSceneManager.SaveScene(scene, ScenePath);
        EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
    }
}
