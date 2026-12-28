using System;
using System.IO;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using UnityEngine;

[Serializable] public class HandInput {
    public bool connected, pose, primaryAction, triggerAction, primaryDown, triggerDown;
    public bool Usable => connected && (primaryAction || triggerAction);
}
[Serializable] public class JeoPupil {
    public string contract, reason;
    public long frame_id, source_generation;
    public double t, completed, latency_ms, quality, angle_deg;
    public float[] center, axes;
    public int[] size;
    public bool valid;
}
[Serializable] public class EyeReport {
    public JeoPupil jeo;
    public string lid_reason;
    public long capture_id, frame_id, source_generation;
    public double t, capture_t, inference_t, quality, confidence;
    public bool camera, mask, recent, anatomy, gaze, lid, iris, pupil;
    public string reason;
}
[Serializable] public class Frame
{
    public string type="frame", token, command="", headset;
    public double t, uncertainty;
    public int seq, ack, audioAck, xrState, retrySeq;
    public bool audioReady;
    public double receiptHost, eye1AgeMs, eye2AgeMs, jeo1AgeMs, jeo2AgeMs;
    public HandInput leftHand, rightHand;
    public bool stereo, tracked, focused, controllers, stable, settled;
    public Vector3 head, left, right, target;
    public Vector3 frontOrigin;
    public Quaternion frontRotation;
    public bool anchored, orbVisible, rendered, textVisible, actionReady;
    public int frontRevision;
    public bool targetInView, targetDrawn;
    public Vector3 screenLeft, screenRight;
    public bool hasHeadVelocity, hasHeadAngularVelocity, hasHeadAcceleration;
    public Vector3 headVelocity, headAngularVelocity, headAcceleration;
    public Quaternion rotation;
    public float linear, angular;
}
[Serializable] public class Cue
{
    public string mode, text, problem, sound, cancel, cancelTrigger, exitLabel, waitLink;
    public int soundId;
    public bool closing, waitOpen, direct, retryInput;
    public bool align;
    public float readSeconds;
    public string alignHelp;
    public int seq;
    public float x, y, meters;
    public double host, sent;
    public int packet;
    public EyeReport eye1, eye2;
    public bool gaze, edgeOnly;
    public float edgeX, edgeY;
    public float gx, gy;
    [NonSerialized] public double received;
}
public sealed class TrinityLink : IDisposable
{
    static readonly double Frequency = System.Diagnostics.Stopwatch.Frequency;
    public static double Now => System.Diagnostics.Stopwatch.GetTimestamp()/Frequency;
    readonly object gate = new object();
    readonly string token;
    Frame latest;
    Cue cue;
    TcpClient client;
    Thread worker;
    volatile bool stopping;
    public volatile string error;
    public TrinityLink(int port, string secret)
    {
        token=secret;
        worker=new Thread(()=>Run(port)) { IsBackground=true, Name="Trinity IPC" };
        worker.Start();
    }
    public void Publish(Frame f) { lock(gate) latest=f; }
    public Cue Latest() { lock(gate) return cue; }
    void Run(int port)
    {
        try
        {
            using (var tcp=new TcpClient())
            {
                client=tcp;
                tcp.NoDelay=true;
                tcp.ReceiveTimeout=4000;
                tcp.SendTimeout=4000;
                tcp.Connect("127.0.0.1",port);
                using (var io=tcp.GetStream())
                using (var reader=new StreamReader(io,Encoding.UTF8))
                using (var writer=new StreamWriter(io,new UTF8Encoding(false)) { AutoFlush=true })
                {
                    double best=10, offset=0, lastSync=-10;
                    int pings=0;
                    Cue acknowledged=null;
                    double receipt=0;
                    while (!stopping)
                    {
                        if (pings<5 || Now-lastSync>2)
                        {
                            double sent=Now;
                            writer.WriteLine(JsonUtility.ToJson(new Frame {type="sync",token=token}));
                            var sync=JsonUtility.FromJson<Cue>(reader.ReadLine());
                            double end=Now, rtt=end-sent;
                            if (pings%20==0) best=10;
                            if (rtt<best) { best=rtt; offset=sync.host-(sent+end)*.5; }
                            lastSync=end;
                            pings++;
                            continue;
                        }
                        Frame f;
                        lock(gate) { f=latest; latest=null; }
                        if(f==null) { Thread.Sleep(3); continue; }
                        f.t+=offset; f.uncertainty=best*.5; f.token=token;
                        if (acknowledged!=null) {
                            f.ack=acknowledged.packet;
                            f.receiptHost=receipt;
                            f.eye1AgeMs=Age(acknowledged.eye1,receipt);
                            f.eye2AgeMs=Age(acknowledged.eye2,receipt);
                            f.jeo1AgeMs=JeoAge(acknowledged.eye1,receipt);
                            f.jeo2AgeMs=JeoAge(acknowledged.eye2,receipt);
                        }
                        writer.WriteLine(JsonUtility.ToJson(f));
                        string line=reader.ReadLine();
                        if(line==null) throw new EndOfStreamException();
                        var next=JsonUtility.FromJson<Cue>(line);
                        next.received=Now;
                        acknowledged=next; receipt=next.received+offset;
                        lock(gate) cue=next;
                    }
                }
            }
        }
        catch(Exception e) { if(!stopping) error=e.GetType().Name+": "+e.Message; }
    }
    static double JeoAge(EyeReport eye,double receipt) {
        return eye?.jeo != null && eye.jeo.t>0 ? (receipt-eye.jeo.t)*1000 : -1;
    }
    static double Age(EyeReport eye,double receipt) {
        return eye!=null && eye.t>0 ? (receipt-eye.t)*1000 : -1;
    }
    public void Dispose() { stopping=true; client?.Close(); }
}

