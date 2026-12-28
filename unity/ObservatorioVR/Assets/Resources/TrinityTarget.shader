Shader "Pandora/TrinityTarget"
{
    Properties { _Color ("Color", Color) = (1,1,1,1) }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Pass
        {
            Cull Back ZWrite On ZTest LEqual
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            fixed4 _Color;
            struct InputVertex { float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Projected { float4 pos : SV_POSITION; UNITY_VERTEX_OUTPUT_STEREO };
            Projected vert(InputVertex v) {
                Projected o;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_OUTPUT(Projected, o);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.pos = UnityObjectToClipPos(v.vertex);
                return o;
            }
            fixed4 frag(Projected p) : SV_Target {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(p);
                return _Color;
            }
            ENDCG
        }
    }
    Fallback "Unlit/Color"
}
