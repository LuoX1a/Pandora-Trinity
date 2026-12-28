using UnityEngine;
using System;

// Batch entry point for the real Unity vector implementation, without an XR session.
public static class TestFlight
{
    public static void Run()
    {
        Vector3 origin = new Vector3(.72f, 1.64f, -.33f);
        int paths = 0;
        int samples = 0;
        float edgeMax = 0f, maxError = 0f;
        foreach (float from in new[]{.8f,1.5f,3f})
        foreach (float to in new[]{.8f,1.5f,3f})
        foreach (float yaw in new[]{-28f,0f,28f})
        foreach (float pitch in new[]{-17f,0f,17f})
        {
            Quaternion q = Quaternion.Euler(0,41,0);
            Vector3 a = origin + q * Vector3.forward * from;
            Vector3 b = origin + q * Quaternion.Euler(pitch,yaw,0) * Vector3.forward * to;
            if(ObservatoryVR.Flight(origin,a,b,0)!=a || ObservatoryVR.Flight(origin,a,b,1)!=b)
                throw new Exception("Incorrect endpoint");
            float previous = float.PositiveInfinity;
            for(int i=0;i<=100;i++)
            {
                float t = i*.01f;
                Vector3 p = ObservatoryVR.Flight(origin,a,b,t);
                float d = (p-b).magnitude;
                float r = (p-origin).magnitude;
                if(float.IsNaN(d) || d>previous+.00001f || r<Mathf.Min(from,to)-1e-5f || r>Mathf.Max(from,to)+1e-5f)
                    throw new Exception("Non-monotone path or overshoot");
                previous = d;
                if(i==1 || i==99) edgeMax=Mathf.Max(edgeMax,i==1 ? (p-a).magnitude : d);
                if(i==100) maxError=Mathf.Max(maxError,d);
                samples++;
            }
            paths++;
        }
        if(edgeMax>.0001f || maxError>0) throw new Exception("Endpoint discontinuity");
        Debug.Log($"R10 Flight PASS paths={paths} samples={samples} edgeMax_m={edgeMax} endpointError_m={maxError}");
    }
}
