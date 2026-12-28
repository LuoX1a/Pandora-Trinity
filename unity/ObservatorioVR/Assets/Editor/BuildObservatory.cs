using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEditor.XR.Management;
using UnityEditor.XR.Management.Metadata;
using UnityEditor.XR.OpenXR.Features;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.XR.Management;
using UnityEngine.XR.OpenXR;

public static class BuildObservatory
{
    public static void Build()
    {
        var group = BuildTargetGroup.Standalone;
        XRGeneralSettingsPerBuildTarget settings;
        if (!EditorBuildSettings.TryGetConfigObject(XRGeneralSettings.k_SettingsKey, out settings))
        {
            settings = ScriptableObject.CreateInstance<XRGeneralSettingsPerBuildTarget>();
            AssetDatabase.CreateAsset(settings, "Assets/PCVR.asset");
            EditorBuildSettings.AddConfigObject(XRGeneralSettings.k_SettingsKey, settings, true);
        }
        if (!settings.HasSettingsForBuildTarget(group)) settings.CreateDefaultSettingsForBuildTarget(group);
        if (!settings.HasManagerSettingsForBuildTarget(group)) settings.CreateDefaultManagerSettingsForBuildTarget(group);
        var general=settings.SettingsForBuildTarget(group);
        general.InitManagerOnStart=false;
        EditorUtility.SetDirty(general);
        if (!XRPackageMetadataStore.AssignLoader(settings.ManagerSettingsForBuildTarget(group),
            "UnityEngine.XR.OpenXR.OpenXRLoader", group)) throw new Exception("OpenXR loader unavailable");
        FeatureHelpers.RefreshFeatures(group);
        var xr = OpenXRSettings.GetSettingsForBuildTargetGroup(group);
        foreach (var f in xr.GetFeatures())
        {
            var name = f.GetType().Name;
            f.enabled = name == "FocusState" || name == "OculusTouchControllerProfile" ||
                name == "MetaQuestTouchProControllerProfile" || name == "MetaQuestTouchPlusControllerProfile";
            EditorUtility.SetDirty(f);
        }
        if (xr.GetFeature<FocusState>() == null || !xr.GetFeature<FocusState>().enabled)
            throw new Exception("OpenXR session focus feature unavailable");
        if (FeatureHelpers.GetFeatureWithIdForBuildTarget(group,"com.unity.openxr.feature.input.metaquestplus")?.enabled != true)
            throw new Exception("Quest Touch Plus interaction profile unavailable");
        EditorUtility.SetDirty(xr);
        var player = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset")[0]);
        player.FindProperty("activeInputHandler").intValue = 1;
        player.ApplyModifiedPropertiesWithoutUndo();
        PlayerSettings.productName = "Pandora Observatory VR";
        PlayerSettings.companyName = "Pandora Trinity";
        PlayerSettings.runInBackground = true;
        PlayerSettings.fullScreenMode = FullScreenMode.FullScreenWindow;
        PlayerSettings.defaultScreenWidth = 800;
        PlayerSettings.defaultScreenHeight = 450;
        PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.StandaloneWindows64, false);
        PlayerSettings.SetGraphicsAPIs(BuildTarget.StandaloneWindows64, new[]{GraphicsDeviceType.Direct3D11});
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene);
        new GameObject("Observatorio VR").AddComponent<ObservatoryVR>();
        var scenePath = "Assets/Observatory.unity";
        EditorSceneManager.SaveScene(scene, scenePath);
        EditorBuildSettings.scenes = new[]{new EditorBuildSettingsScene(scenePath,true)};
        // Keep runtime-created particle and font materials in the Windows player.
        foreach (var shaderName in new[]{"Standard","Unlit/Color","GUI/Text Shader","Sprites/Default"})
        {
            var shader = Shader.Find(shaderName);
            if (shader == null) continue;
            Directory.CreateDirectory("Assets/Resources");
            string path = "Assets/Resources/" + shaderName.Replace('/','_') + ".mat";
            if (!File.Exists(path)) AssetDatabase.CreateAsset(new Material(shader),path);
        }
        AssetDatabase.SaveAssets();
        var output = Environment.GetEnvironmentVariable("PANDORA_BUILD_PATH") ?? "Build/PandoraObservatory.exe";
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(output)));
        var report = BuildPipeline.BuildPlayer(new[]{scenePath}, output, BuildTarget.StandaloneWindows64, BuildOptions.None);
        if (report.summary.result != BuildResult.Succeeded) throw new Exception(report.summary.result.ToString());
    }
}

