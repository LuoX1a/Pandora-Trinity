using UnityEngine;
using UnityEngine.XR.OpenXR.Features;
#if UNITY_EDITOR
using UnityEditor;
using UnityEditor.XR.OpenXR.Features;
[OpenXRFeature(UiName = "Pandora session focus", BuildTargetGroups = new[] { BuildTargetGroup.Standalone },
    Company = "Pandora Trinity", Desc = "Gates samples on real OpenXR session focus.", Version = "1.0.0",
    FeatureId = "pandora.trinity.focus")]
#endif
public sealed class FocusState : OpenXRFeature
{
    public static int State { get; private set; }
    public static bool Focused => State == 5;
    protected override void OnSessionStateChange(int oldState, int newState) { State = newState; Debug.Log("OpenXR session "+oldState+" -> "+newState); }
    protected override void OnSessionEnd(ulong session) { State = 0; }
}

