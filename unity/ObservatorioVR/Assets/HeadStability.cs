using System.Collections.Generic;
using UnityEngine;

[System.Serializable] public sealed class HeadStability
{
    [Min(.01f)] public float linearFloor=.18f, linearCeiling=.55f;
    [Min(1f)] public float angularFloor=25, angularCeiling=70;
    [Min(.1f)] public float recovery=.4f;
    readonly List<float> speeds=new List<float>(), turns=new List<float>();
    Vector3 previous;
    Quaternion orientation;
    double last, quietSince, learned;
    float limitV,limitW,prevV,prevW;
    public float Linear {get; private set;}
    public float Angular {get; private set;}
    public bool Ready => learned>=3;
    public void Lost() { last=0; quietSince=0; }
    static float Percentile(List<float> values)
    {
        values.Sort();
        return values[Mathf.FloorToInt((values.Count-1)*.9f)];
    }
    public bool Observe(Vector3 p, Quaternion q, double time)
    {
        float dt=(float)(time-last);
        if(last==0 || dt>.18f || dt<=0) { previous=p; orientation=q; last=time; quietSince=time; return false; }
        Linear=Vector3.Distance(previous,p)/dt; Angular=Quaternion.Angle(orientation,q)/dt;
        previous=p; orientation=q; last=time;
        if(!Ready && Linear<linearCeiling && Angular<angularCeiling)
        {
            learned+=dt; speeds.Add(Linear); turns.Add(Angular);
            if(Ready) { limitV=Mathf.Clamp(Percentile(speeds)*2.5f,linearFloor,linearCeiling);
                limitW=Mathf.Clamp(Percentile(turns)*2.5f,angularFloor,angularCeiling); }
        }
        bool fast=Linear>limitV || Angular>limitW ||
            (Linear>.8f*limitV && Linear-prevV>.65f*limitV) ||
            (Angular>.8f*limitW && Angular-prevW>.65f*limitW);
        prevV=Linear; prevW=Angular;
        if(fast || !Ready) quietSince=time;
        return Ready && time-quietSince>=recovery;
    }
}

