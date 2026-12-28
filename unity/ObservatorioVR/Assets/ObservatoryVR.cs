using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SpatialTracking;
using UnityEngine.XR;
using UnityEngine.XR.Management;
using UnityEngine.XR.OpenXR.Input;

public sealed class ObservatoryVR : MonoBehaviour
{
    public HeadStability stability = new HeadStability();
    Camera view;
    TrinityLink link;
    Cue cue;
    GameObject orb;
    TextMesh caption, fading, help, letter;
    LineRenderer ring, approved, guide;
    double lastMeasured = -1;
    Vector3 demoLocal;
    // An outline is a fixation aid, never a scored target or a gaze reading.
    static LineRenderer OpenGuide()
    {
        var g=new GameObject("Referencia").AddComponent<LineRenderer>();
        g.useWorldSpace=false; g.loop=true; g.positionCount=48;
        g.material=new Material(Shader.Find("Unlit/Color"));
        g.material.color=new Color(.55f,.63f,.75f);
        g.widthMultiplier=.0038f;
        for(int i=0;i<48;i++) {
            float a=i*Mathf.PI/24;
            g.SetPosition(i,new Vector3(Mathf.Cos(a),Mathf.Sin(a),0)*.0285f);
        }
        g.enabled=false;
        return g;
    }
    int frontRevision;
    bool previousAlignTrigger;
    int retrySeq=-1, retryPressed=-1;
    double retryDown, demoVisible, exitRead;
    bool exitNotice, demoReady;
    bool textVisible;
    double orbSince;
    AudioSource speaker;
    AudioClip ok, retry;
    int audioAck;
    bool waitingSound;
    double visualTime;
    static readonly Vector3 ReadingOffset=new Vector3(0,-.18f,1.35f);
    bool AudioReady => ok != null && retry != null && speaker && speaker.enabled && AudioSettings.outputSampleRate>0 && !AudioListener.pause && AudioListener.volume>0;
    void Sound(string id, int number)
    {
        if(!AudioReady) { Debug.LogError("Audio unavailable"); return; }
        speaker.PlayOneShot(id=="ok"?ok:retry);
        audioAck=number;
        Debug.Log("Audio "+number+" "+id+" dsp="+AudioSettings.dspTime);
    }
    InputAction a,x,rt,lt;
    Vector3 anchor, destination, from;
    Vector3 demoVelocity;
    Material orbMaterial;
    TargetWitness witness;
    int lastDraw=-8, drawSequence=-1;
    bool drewReady;
    Vector3 levelForward;
    // The room's +Z can be behind a seated player. Filter yaw during instructions
    // only. Once established, the calibration frame is fixed in world space.
    public static Quaternion Level(Vector3 forward)
    {
        Vector3 flat=Vector3.ProjectOnPlane(forward,Vector3.up);
        return flat.sqrMagnitude<.01f ? Quaternion.identity : Quaternion.LookRotation(flat,Vector3.up);
    }
    static bool Inside(Vector3 p) => p.z>.04f && p.x>.035f && p.x<.965f && p.y>.035f && p.y<.965f;
    void PostRender(Camera cam)
    {
        if(cam!=view || !orb || !orb.activeInHierarchy || witness.last!=Time.frameCount) return;
        lastDraw=Time.frameCount; drawSequence=sequence; drewReady=actionReady;
    }
    static readonly Color ActionColor = new Color(.25f,1f,.54f,1f);
    float travelDuration;
    bool actionReady;
    Quaternion axes;
    bool anchored, hint, prevKey, moving, stable, controls, tracked, stereo, requestedXR, checkLink, presentedStereo;
    XRManagerSettings manager;
    int sequence=-1;
    string command="", lastText="", heldKey="", triggerHand="";
    double pressed, triggerStart, lastFrame, born, textChanged;
    readonly List<XRDisplaySubsystem> displays=new List<XRDisplaySubsystem>();
    static double Now => TrinityLink.Now;
    static InputAction Action(string name,string hand,string control)
    {
        var action=new InputAction(name,InputActionType.Button,"<XRController>{"+hand+"}/"+control);
        action.Enable(); return action;
    }
    void Start()
    {
        born=Now;
        var rig=new GameObject("HMD");
        rig.AddComponent<AudioListener>();
        speaker=rig.AddComponent<AudioSource>();
        speaker.spatialBlend=0; speaker.playOnAwake=false;
        ok=Resources.Load<AudioClip>("cue_ok");
        retry=Resources.Load<AudioClip>("cue_retry");
        Debug.Log("Trinity 15 audio assets "+(ok?ok.samples:0)+" / "+(retry?retry.samples:0));
        view=rig.AddComponent<Camera>(); view.tag="MainCamera"; view.nearClipPlane=.04f; view.farClipPlane=80;
        view.clearFlags=CameraClearFlags.SolidColor; view.backgroundColor=Color.black;
        view.stereoTargetEye=StereoTargetEyeMask.Both;
        rig.AddComponent<TrackedPoseDriver>().SetPoseSource(TrackedPoseDriver.DeviceType.GenericXRDevice,TrackedPoseDriver.TrackedPose.Center);
        a=Action("A","RightHand","primaryButton"); x=Action("X","LeftHand","primaryButton");
        rt=Action("Salir derecha","RightHand","triggerPressed"); lt=Action("Salir izquierda","LeftHand","triggerPressed");
        caption=Text("Instrucción",.013f); help=Text("Aviso",.008f); letter=Text("Botón",.011f);
        fading=Text("Disolución del texto",.013f);
        checkLink=Environment.GetEnvironmentVariable("PANDORA_VR_LINK_CHECK")=="1";
        orb=GameObject.CreatePrimitive(PrimitiveType.Sphere); orb.name="Objetivo";
        Destroy(orb.GetComponent<Collider>()); orb.transform.localScale=Vector3.one*.04f;
        var shader=Resources.Load<Shader>("TrinityTarget");
        if(!shader || !shader.isSupported) shader=Shader.Find("Unlit/Color");
        orbMaterial=new Material(shader); orbMaterial.color=Color.white;
        witness=orb.AddComponent<TargetWitness>(); witness.view=view;
        Camera.onPostRender+=PostRender;
        orb.GetComponent<Renderer>().sharedMaterial=orbMaterial; orb.SetActive(false);
        guide=OpenGuide();
        ring=new GameObject("Progreso circular").AddComponent<LineRenderer>();
        ring.material=new Material(Shader.Find("Unlit/Color")); ring.material.color=Color.white;
        ring.widthMultiplier=.0022f; ring.useWorldSpace=false; ring.enabled=false;
        // A single green check, independent of system fonts and language.
        approved=new GameObject("Confirmación").AddComponent<LineRenderer>();
        approved.material=new Material(Shader.Find("Sprites/Default"));
        approved.useWorldSpace=false; approved.positionCount=3; approved.widthMultiplier=.009f;
        approved.numCornerVertices=5; approved.numCapVertices=5;
        approved.SetPositions(new[]{new Vector3(-.035f,.001f,0),new Vector3(-.010f,-.023f,0),new Vector3(.035f,.026f,0)});
        approved.enabled=false;
        if(checkLink && Environment.GetEnvironmentVariable("PANDORA_VR_DOT_CHECK")=="1")
        {
            enabled=false;
            DotProbe();
            return;
        }
        var port=Environment.GetEnvironmentVariable("PANDORA_VR_PORT");
        if(int.TryParse(port,out int n)) link=new TrinityLink(n,Environment.GetEnvironmentVariable("PANDORA_VR_TOKEN"));
        else { Debug.LogError("Inicia el Observatorio desde Trinity"); Application.Quit(2); return; }
        Application.onBeforeRender+=BeforeRender;
    }
    TextMesh Text(string name,float size)
    {
        var t=new GameObject(name).AddComponent<TextMesh>();
        t.font=Font.CreateDynamicFontFromOSFont(new[]{"Yu Gothic UI","Meiryo","MS Gothic","Noto Sans CJK JP","Microsoft YaHei","Arial"},80);
        if(!t.font) t.font=Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        t.GetComponent<Renderer>().material=t.font.material;
        t.fontSize=80; t.characterSize=size; t.anchor=TextAnchor.MiddleCenter;
        t.alignment=TextAlignment.Center; t.color=Color.white;
        // TextMesh characterSize scales the font's pixel height (one tenth of fontSize).
        t.transform.localScale=Vector3.one*.52f;
        return t;
    }
    HandInput leftInput=new HandInput(), rightInput=new HandInput();
    static HandInput ReadHand(XRNode node, InputAction primary, InputAction trigger)
    {
        var device=InputDevices.GetDeviceAtXRNode(node);
        bool pose=device.TryGetFeatureValue(UnityEngine.XR.CommonUsages.trackingState,out var flags)
            && (flags & (InputTrackingState.Position|InputTrackingState.Rotation)) ==
                        (InputTrackingState.Position|InputTrackingState.Rotation);
        return new HandInput {connected=device.isValid, pose=pose,
            primaryAction=OpenXRInput.GetActionIsActive(primary), triggerAction=OpenXRInput.GetActionIsActive(trigger),
            primaryDown=primary.IsPressed(), triggerDown=trigger.IsPressed()};
    }
    bool TriggerCancel => !(leftInput.connected && leftInput.primaryAction || rightInput.connected && rightInput.primaryAction);
    bool IsTracked()
    {
        var head=InputDevices.GetDeviceAtXRNode(XRNode.Head);
        return head.TryGetFeatureValue(UnityEngine.XR.CommonUsages.trackingState,out var flags) &&
            (flags & (InputTrackingState.Position|InputTrackingState.Rotation))==(InputTrackingState.Position|InputTrackingState.Rotation);
    }
    IEnumerator StartHeadset()
    {
        manager=XRGeneralSettings.Instance.Manager;
        yield return manager.InitializeLoader();
        if(manager.activeLoader==null) { command="xr_failed"; yield break; }
        manager.StartSubsystems();
    }
    static Color TargetColor(bool direct, bool actionReady)
    {
        return direct ? Color.white : actionReady ? ActionColor : Color.white;
    }
    static string Wrap(string text)
    {
        if(text.Contains("\n")) return string.Join("\n", Array.ConvertAll(text.Split('\n'), Wrap));
        int limit=System.Text.RegularExpressions.Regex.IsMatch(text,@"[\u3000-\u9fff]")?18:34;
        if(text.Length<=limit) return text;
        int split=text.LastIndexOf(' ',limit);
        if(split<1) split=limit;
        return text.Substring(0,split)+"\n"+Wrap(text.Substring(split).TrimStart());
    }
    // Straight angular arc with an independent distance change. Quintic timing
    // keeps velocity and acceleration continuous at both fixation endpoints.
    public static Vector3 Flight(Vector3 origin,Vector3 start,Vector3 end,float progress)
    {
        if(progress<=0) return start;
        if(progress>=1) return end;
        Vector3 a=start-origin, b=end-origin;
        float u=progress*progress*progress*(10f+progress*(-15f+6f*progress));
        return origin+Vector3.Slerp(a.normalized,b.normalized,u)*
            Mathf.Lerp(a.magnitude,b.magnitude,u);
    }
    void Update()
    {
        if(link==null)return;
        cue=link.Latest();
        guide.enabled=false;
        if(link.error!=null || (cue!=null && Now-cue.received>2))
        {
            if(waitingSound) { Sound("retry",-1); waitingSound=false; }
            orb.SetActive(false); textVisible=true; help.text=letter.text=""; ring.enabled=approved.enabled=false;
            fading.text="";
            caption.text=Wrap(cue?.waitLink ?? ""); caption.color=Color.white;
            caption.transform.SetPositionAndRotation(view.transform.TransformPoint(ReadingOffset),view.transform.rotation);
            if(link.error!=null && !speaker.isPlaying) { Debug.LogError("Trinity IPC: "+link.error); Application.Quit(3); }
            return;
        }
        waitingSound=cue!=null && cue.closing;
        if(cue!=null && cue.soundId>audioAck && cue.soundId>0 && !string.IsNullOrEmpty(cue.sound))
            Sound(cue.sound,cue.soundId);
        if(cue?.mode=="exit") { Application.Quit(); return; }
        if(!requestedXR)
        {
            requestedXR=true;
            if(!checkLink) StartCoroutine(StartHeadset());
        }
        SubsystemManager.GetInstances(displays);
        stereo=view.stereoEnabled && displays.Exists(d=>d.running);
        tracked=IsTracked();
        leftInput=ReadHand(XRNode.LeftHand,x,lt);
        rightInput=ReadHand(XRNode.RightHand,a,rt);
        controls=leftInput.Usable || rightInput.Usable;
        presentedStereo |= stereo;
        if(!presentedStereo && Now-born>(checkLink?2:35)) { command="xr_failed"; }
        bool demo=cue?.mode=="demo";
        // A/X can still cancel if the free dot has never been rendered.
        if(cue?.mode!="saved" && FocusState.Focused && controls) Buttons(demo && (!cue.direct || demoReady));
        else { prevKey=false; pressed=triggerStart=0; heldKey=""; ring.enabled=false; hint=false; }
        var h=view.transform;
        bool sweep=cue?.mode=="sweep" && cue.meters>0;
        bool exercise=cue?.mode=="exercise" && cue.meters>0;
        bool align=(sweep || exercise) && cue.align && !TriggerCancel;
        bool trigger=rt.IsPressed() || lt.IsPressed();
        bool direct=cue!=null && cue.direct;
        bool ready=tracked && stereo && FocusState.Focused && (controls || direct) && string.IsNullOrEmpty(cue?.problem);
        bool retryInput=cue!=null && cue.retryInput && tracked && stereo && FocusState.Focused && controls;
        if(!retryInput || hint) retryPressed=-1;
        else if(trigger && !previousAlignTrigger) { retryPressed=cue.seq; retryDown=Now; }
        else if(!trigger && previousAlignTrigger && retryPressed==cue.seq && Now-retryDown<.45) {
            retrySeq=cue.seq; retryPressed=-1;
        }
        Vector3 horizontal=Vector3.ProjectOnPlane(h.forward,Vector3.up);
        if(ready && !anchored && horizontal.sqrMagnitude>.25f)
            levelForward=levelForward.sqrMagnitude<.1f ? horizontal.normalized :
                Vector3.Slerp(levelForward,horizontal.normalized,1f-Mathf.Exp(-Time.unscaledDeltaTime/.32f));
        if(!anchored && ready && (exercise || sweep || (cue?.mode=="step" && cue.meters>0)))
        {
            anchor=h.position; axes=direct?Level(levelForward):Quaternion.identity;
            anchored=true; frontRevision++;
        }
        if(align && ready && anchored && orb.activeSelf && !hint && trigger && !previousAlignTrigger)
        {
            // Explicit, local yaw adjustment only. No runtime recenter call.
            Vector3 front=Vector3.ProjectOnPlane(h.forward,Vector3.up);
            if(front.sqrMagnitude>.5f) {
                anchor=h.position; axes=Quaternion.LookRotation(front,Vector3.up);
                frontRevision++; orbSince=Now;
            }
        }
        previousAlignTrigger=trigger;
        if(cue!=null && cue.seq!=sequence)
        {
            sequence=cue.seq; visualTime=0; from=orb.activeSelf?orb.transform.position:anchor+axes*Vector3.forward*1.5f;
            destination=anchor+axes*(new Vector3(cue.x*.45f,-cue.y*.32f,1).normalized*cue.meters);
            float arc=Vector3.Angle(from-anchor,destination-anchor);
            float change=Mathf.Abs((from-anchor).magnitude-cue.meters);
            travelDuration=Mathf.Clamp(.48f+arc*.019f+change*.14f,.58f,1.32f);
            demoVelocity=Vector3.zero; lastMeasured=-1;
        }
        // A single world-space reference for every head turn and return.
        // Never multiply this position by the live headset rotation.
        bool probe=sweep && direct;
        if((sweep && !probe) || exercise) destination=anchor+axes*Vector3.forward*1.5f;
        bool fixation=(cue?.mode=="step" && cue.meters>0) || probe;
        if(ready && !hint)visualTime+=Math.Min(.05,Time.unscaledDeltaTime);
        string txt=cue?.text ?? "";
        if(align && !direct && !string.IsNullOrEmpty(cue.alignHelp)) txt=cue.alignHelp;
        if(cue!=null && cue.readSeconds>0 && visualTime>=cue.readSeconds) txt="";
        if(demo) {
            // Let the wearer test live gaze before the save instruction.
            if(ready && cue.gaze && orb.activeSelf && drawSequence==sequence && lastDraw>=Time.frameCount-1 && !hint && !ring.enabled && Now-cue.received<.18) {
                demoVisible+=Math.Min(.05,Time.unscaledDeltaTime);
                demoReady=true;
            }
            if(demoVisible>=4.0) exitNotice=true;
            if(exitNotice && ready) exitRead+=Math.Min(.05,Time.unscaledDeltaTime);
            txt=""; // Exit help uses the low secondary label, never the central caption.
        }
        if(!string.IsNullOrEmpty(cue?.problem)) txt=cue.problem;
        if(hint) txt="";
        moving=visualTime<(fixation ? travelDuration+.18f : .55f);
        // Wait until the outgoing caption is fully transparent, including
        // cancellation UI and the old caption on sequence boundaries.
        textVisible=txt.Length>0 || hint || ring.enabled || lastText.Length>0 ||
            (fading.text.Length>0 && Now-textChanged<.25);
        bool showOrb=ready && !textVisible && anchored && (exercise || sweep || fixation);
        if(demo)
        {
            bool live=ready && !textVisible && cue.gaze && Now-cue.received<.18;
            // Smooth in view coordinates. Head motion must not cause gaze lag.
            if(live) {
                var p=new Vector3(cue.gx*.45f,-cue.gy*.32f,1)*1.5f;
                if(lastMeasured<0 || Now-lastMeasured>.22) {
                    demoVelocity=Vector3.zero; demoLocal=p;
                } else {
                    demoLocal=Vector3.SmoothDamp(demoLocal,p,ref demoVelocity,.085f,5.5f,
                                                Mathf.Min(Time.unscaledDeltaTime,.05f));
                }
                lastMeasured=cue.received;
            }
            showOrb=live;
            if(live) orb.transform.position=h.TransformPoint(demoLocal);
            // A brief dropout is an outline at the last location, never a valid sample.
            if(!live && ready && !textVisible && !cue.gaze && Now-cue.received<.18 && cue.edgeOnly) {
                var edgePosition=new Vector3(cue.edgeX*.45f,-cue.edgeY*.32f,1)*1.5f;
                guide.transform.SetPositionAndRotation(h.TransformPoint(edgePosition),h.rotation);
                guide.enabled=true;
            }
            else if(!live && ready && !textVisible && !cue.gaze && Now-cue.received<.18 && lastMeasured>=0 && Now-lastMeasured<=.22) {
                guide.transform.SetPositionAndRotation(h.TransformPoint(demoLocal),h.rotation);
                guide.enabled=true;
            }
            if(!ready || Now-cue.received>=.18) lastMeasured=-1;
        }
        else if((sweep && !probe) || exercise) orb.transform.position=destination;
        else if(fixation) orb.transform.position=Flight(anchor,from,destination,(float)visualTime/travelDuration);
        if(ready && direct && cue.waitOpen && cue.mode=="exercise" && !textVisible && Now-cue.received<.18) {
            Vector3 center=anchor+axes*Vector3.forward*1.5f;
            guide.transform.SetPositionAndRotation(anchored && Inside(view.WorldToViewportPoint(center))
                ? center : h.TransformPoint(Vector3.forward*1.5f),h.rotation);
            guide.enabled=true;
        }
        if(showOrb && !orb.activeSelf) orbSince=Now;
        if(showOrb && !(direct && exercise) && Now-orbSince<.35) moving=true;
        actionReady=showOrb && !moving && !hint && (Now-textChanged>=.50 || (direct && exercise)) && !demo &&
                    !cue.waitOpen && (!fixation || stable);
        orbMaterial.color=TargetColor(direct,actionReady);
        // The direct flow uses a single white angular target throughout.
        float diameter=actionReady ? .044f : .040f;
        if(direct) diameter=Mathf.Clamp((orb.transform.position-h.position).magnitude,.6f,3.6f)*
            .038f;
        orb.transform.localScale=Vector3.one*diameter;
        orb.SetActive(showOrb);
        if(txt!=lastText)
        {
            if(lastText.Length>0)
            {
                fading.text=caption.text;
                fading.transform.SetPositionAndRotation(caption.transform.position,caption.transform.rotation);
            }
            else fading.text="";
            caption.text=txt=="\u2713" ? "" : Wrap(txt); lastText=txt; textChanged=Now;
        }
        // The turn and return instructions share the user's level, trigger-defined
        // reference. Status and cancellation help remain readable after tracking loss.
        bool worldPrompt=sweep && anchored && ready && !align;
        if(worldPrompt)
            caption.transform.SetPositionAndRotation(anchor+axes*new Vector3(0,-.10f,1.5f),axes);
        else
            caption.transform.SetPositionAndRotation(h.TransformPoint(ReadingOffset),h.rotation);
        float passage=(float)(Now-textChanged);
        approved.enabled=txt=="\u2713" && ready;
        if(approved.enabled) {
            approved.transform.SetPositionAndRotation(h.TransformPoint(ReadingOffset),h.rotation);
            float alpha=Mathf.SmoothStep(0,1,(passage-.16f)/.22f)*(1-Mathf.SmoothStep(0,1,(passage-.82f)/.24f));
            approved.startColor=approved.endColor=new Color(ActionColor.r,1,ActionColor.b,alpha);
        }
        fading.color=new Color(1,1,1,Mathf.Clamp01(1-passage*4));
        caption.color=new Color(1,1,1,Mathf.Clamp01((passage-.25f)*4));
        help.text=hint?(TriggerCancel?cue?.cancelTrigger:cue?.cancel):
            (demo && ready && !textVisible && exitNotice && exitRead<4.5 ? cue.exitLabel : "");
        help.transform.SetPositionAndRotation(h.TransformPoint(new Vector3(0,-.34f,1.2f)),h.rotation);
        letter.text=(!demo || !demoReady) && hint?(TriggerCancel?"T":heldKey=="X" || !rightInput.Usable?"X":"A"):"";
        letter.transform.SetPositionAndRotation(h.TransformPoint(new Vector3(0,-.27f,1.2f)),h.rotation);
        ring.transform.SetPositionAndRotation(letter.transform.position,h.rotation);
        if(!stereo || Now-lastFrame>.10) PublishPose(false);
    }
    void Buttons(bool demo)
    {
        bool down=a.IsPressed() || x.IsPressed() || (TriggerCancel && (rt.IsPressed() || lt.IsPressed()));
        if(demo)
        {
            ring.enabled=false; hint=false;
            string hand=rt.IsPressed()?"R":lt.IsPressed()?"L":"";
            if(hand=="" || (cue.direct && !demoReady)) { triggerStart=0; command=""; }
            else if(triggerStart==0 || hand!=triggerHand) triggerStart=Now;
            else if(Now-triggerStart>=1.5 && (!cue.direct || demoReady)) command="finish";
            triggerHand=hand;
        }
        else
        {
            string key=a.IsPressed()?"A":x.IsPressed()?"X":rt.IsPressed()?"RT":lt.IsPressed()?"LT":"";
            if(down && (!prevKey || key!=heldKey)) { pressed=Now; heldKey=key; }
            if(!down && prevKey && Now-pressed<.45 && !(cue!=null && cue.retryInput && TriggerCancel)) hint=!hint;
            if(down && Now-pressed>=.45) hint=true;
            float fill=down?Mathf.Clamp01((float)(Now-pressed)/2):0;
            ring.enabled=fill>0;
            if(fill>0)
            {
                int segments=Mathf.CeilToInt(fill*64); ring.positionCount=segments+1;
                for(int i=0;i<=segments;i++){ float angle=i/(float)segments*fill*Mathf.PI*2;
                    ring.SetPosition(i,new Vector3(Mathf.Sin(angle),Mathf.Cos(angle),0)*.026f); }
            }
            if(fill>=1)command="cancel";
        }
        prevKey=down;
    }
    void BeforeRender() { PublishPose(true); }
    void PublishPose(bool rendered)
    {
        var t=Now;
        if(link==null || t-lastFrame<.012)return;
        lastFrame=t;
        var h=view.transform;
        if(!tracked || !FocusState.Focused) { stability.Lost(); stable=false; }
        else stable=stability.Observe(h.position,h.rotation,t);
        var left=h.position; var right=h.position;
        if(stereo)
        {
            left=view.GetStereoViewMatrix(Camera.StereoscopicEye.Left).inverse.MultiplyPoint3x4(Vector3.zero);
            right=view.GetStereoViewMatrix(Camera.StereoscopicEye.Right).inverse.MultiplyPoint3x4(Vector3.zero);
        }
        var device=InputDevices.GetDeviceAtXRNode(XRNode.Head);
        bool v=device.TryGetFeatureValue(UnityEngine.XR.CommonUsages.deviceVelocity,out Vector3 vel);
        bool w=device.TryGetFeatureValue(UnityEngine.XR.CommonUsages.deviceAngularVelocity,out Vector3 omega);
        bool acc=device.TryGetFeatureValue(UnityEngine.XR.CommonUsages.deviceAcceleration,out Vector3 acceleration);
        var l=Vector3.zero; var r=Vector3.zero;
        if(orb.activeSelf && stereo) {
            l=view.WorldToViewportPoint(orb.transform.position,Camera.MonoOrStereoscopicEye.Left);
            r=view.WorldToViewportPoint(orb.transform.position,Camera.MonoOrStereoscopicEye.Right);
        }
        bool inside=Inside(l) && Inside(r);
        // A pre-render callback alone proves neither visibility nor colour.
        bool drawn=orb.activeSelf && drawSequence==sequence && lastDraw>=Time.frameCount-1 &&
                   drewReady==actionReady && orbMaterial.shader.isSupported;
        bool visible=inside && drawn && rendered;
        link.Publish(new Frame{seq=sequence,retrySeq=retrySeq,t=t,audioReady=AudioReady,audioAck=audioAck,xrState=FocusState.State,head=h.position,rotation=h.rotation,left=left,right=right,
            hasHeadVelocity=v,headVelocity=vel,hasHeadAngularVelocity=w,headAngularVelocity=omega,hasHeadAcceleration=acc,headAcceleration=acceleration,
            frontOrigin=anchor,frontRotation=axes,anchored=anchored,frontRevision=frontRevision,orbVisible=visible,rendered=rendered,textVisible=textVisible,actionReady=actionReady && visible,
            targetInView=inside,targetDrawn=drawn,screenLeft=l,screenRight=r,
            target=orb.transform.position,focused=FocusState.Focused,controllers=controls,leftHand=leftInput,rightHand=rightInput,stereo=stereo,
            tracked=tracked,stable=stable,settled=rendered && !moving && !hint && (Now-textChanged>=.50 || (cue!=null && cue.direct && cue.mode=="exercise" && orb.activeSelf)) && (cue==null || cue.meters<=0 || (orb.activeSelf && !textVisible)),
            command=command,headset=device.name,
            linear=stability.Linear,angular=stability.Angular});
    }
    // Explicit graphics self-test only. No link, XR tracking, camera samples or profiles.
    void DotProbe()
    {
        var rtTest=new RenderTexture(256,256,24);
        var pixel=new Texture2D(1,1,TextureFormat.RGB24,false);
        var old=RenderTexture.active;
        bool pass=true;
        try {
            view.enabled=false; view.targetTexture=rtTest; view.aspect=1;
            orb.SetActive(true); orb.transform.localScale=Vector3.one*.06f;
            foreach(float yaw in new[]{0f,142f,-135f}) {
                view.transform.rotation=Quaternion.Euler(0,yaw,0);
                orb.transform.position=view.transform.position+Level(view.transform.forward)*Vector3.forward*1.5f;
                foreach(bool readyState in new[]{false,true}) {
                    actionReady=readyState; sequence++; lastDraw=-8; witness.last=-8;
                    orbMaterial.color=TargetColor(true,actionReady);
                    view.Render();
                    RenderTexture.active=rtTest;
                    pixel.ReadPixels(new Rect(128,128,1,1),0,0); pixel.Apply();
                    Color c=pixel.GetPixel(0,0);
                    bool okPixel=c.g>.9f && c.r>.9f && c.b>.9f;
                    pass &= okPixel && drawSequence==sequence && drewReady==readyState && lastDraw==Time.frameCount;
                    Debug.Log($"DOT_RENDER yaw={yaw} ready={readyState} white={okPixel} pixel={c} drawn={drawSequence==sequence}");
                }
                orb.SetActive(false);
                guide.transform.SetPositionAndRotation(orb.transform.position,view.transform.rotation);
                guide.enabled=true;
                view.Render(); RenderTexture.active=rtTest;
                var crop=new Texture2D(20,20,TextureFormat.RGB24,false);
                crop.ReadPixels(new Rect(118,118,20,20),0,0); crop.Apply();
                int lit=0;
                foreach(var sample in crop.GetPixels()) if(sample.b>.15f) lit++;
                bool outline=lit>4 && crop.GetPixel(10,10).b<.10f;
                Debug.Log($"GUIDE_RENDER yaw={yaw} outline={outline} pixels={lit}");
                pass &= outline;
                Destroy(crop); guide.enabled=false; orb.SetActive(true);
            }
        }
        finally {
            RenderTexture.active=old; view.targetTexture=null; rtTest.Release();
            Destroy(rtTest); Destroy(pixel); Application.Quit(pass?0:2);
        }
    }
    void OnDestroy()
    {
        Camera.onPostRender-=PostRender;
        if(orbMaterial!=null) Destroy(orbMaterial);
        Application.onBeforeRender-=BeforeRender;
        link?.Dispose(); a?.Dispose(); x?.Dispose(); rt?.Dispose(); lt?.Dispose();
        if(manager!=null && manager.activeLoader!=null) {manager.StopSubsystems(); manager.DeinitializeLoader();}
    }
}

// Attached to the sphere, so a culled target cannot acknowledge a presentation.
public sealed class TargetWitness : MonoBehaviour
{
    public Camera view;
    public int last=-8;
    void OnWillRenderObject() { if(Camera.current==view) last=Time.frameCount; }
}

