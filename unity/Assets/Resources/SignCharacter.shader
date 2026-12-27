Shader "SignCompanion/Character"
{
    Properties
    {
        _MainTex ("Texture", 2D) = "white" {}
        _Color ("Tint", Color) = (1,1,1,1)
        _Shade ("Shade", Float) = 1
        _Cull ("Culling", Float) = 2
    }
    SubShader
    {
        Tags { "Queue"="AlphaTest" "RenderType"="TransparentCutout" }
        Cull [_Cull]
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            half4 _Color;
            half _Shade;
            struct Varyings
            {
                float4 clipPos : SV_POSITION;
                half3 normal : TEXCOORD0;
                float2 uv : TEXCOORD1;
            };
            Varyings vert(appdata_base input)
            {
                Varyings o;
                o.clipPos = UnityObjectToClipPos(input.vertex);
                o.normal = mul((float3x3)UNITY_MATRIX_IT_MV, input.normal);
                o.uv = input.texcoord.xy;
                return o;
            }
            half4 frag(Varyings input) : SV_Target
            {
                half4 tex = tex2D(_MainTex, input.uv) * _Color;
                clip(tex.a - .25h);
                half3 n = normalize(input.normal);
                half key = dot(n, half3(-.38h, .61h, .695h));
                half shadow = .8h - .55h * smoothstep(.02h, .27h, key) - .25h * key;
                half edge = 1 - smoothstep(.05h, .48h, abs(n.z));
                half3 shading = 1 - _Shade * (shadow * half3(.24h, .22h, .16h) + edge * .22h);
                return half4(tex.rgb * shading, 1);
            }
            ENDCG
        }
    }
}
