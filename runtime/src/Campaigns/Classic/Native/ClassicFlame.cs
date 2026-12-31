using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Local flame volume on a bound sconce or burning prop, including in stereo.
/// Animated props supply the original active frame as their heat mask.</summary>
internal static class ClassicFlame
{
    private static readonly Shader FlameShader = new() { Code = """
        shader_type spatial;
        render_mode unshaded, blend_mix, cull_back, depth_draw_never;
        uniform bool has_frame = false;
        uniform sampler2D source_frame : source_color, filter_linear, repeat_disable;
        uniform float offset;
        varying vec3 local_position;
        varying vec3 local_eye;
        void vertex() {
            local_position = VERTEX;
            local_eye = (inverse(MODELVIEW_MATRIX) * vec4(0.,0.,0.,1.)).xyz;
        }
        float hash(vec3 v) {
            v = fract(v * .1031);
            v += dot(v, v.zyx + 31.32);
            return fract((v.x+v.y)*v.z);
        }
        float noise(vec3 p) {
            vec3 v = floor(p);
            vec3 f = fract(p);
            f = f*f*(3.0-2.0*f);
            vec4 lo = vec4(hash(v),hash(v+vec3(1,0,0)),hash(v+vec3(0,1,0)),hash(v+vec3(1,1,0)));
            v.z += 1.0;
            vec4 hi = vec4(hash(v),hash(v+vec3(1,0,0)),hash(v+vec3(0,1,0)),hash(v+vec3(1,1,0)));
            vec4 s = mix(lo,hi,f.z);
            return mix(mix(s.x,s.y,f.x),mix(s.z,s.w,f.x),f.y);
        }
        void fragment() {
            vec3 d = normalize(local_position - local_eye);
            vec3 end = (.5 * sign(d) - local_position) / (d + vec3(.000001));
            float step_size = min(min(end.x,end.y),end.z) / 18.0;
            vec3 p = local_position + d*step_size*.5;
            vec4 total = vec4(0.);
            float t = TIME + offset;
            for (int i=0; i<18; ++i) {
                float h = p.y+.5;
                vec3 f = vec3(p.x*5.,h*2.8-t*2.4,p.z*5.);
                float n = noise(f) * .68 + noise(f*2.93 + vec3(t*.33,0.,0.)) * .32;
                vec2 bend = vec2(sin(7.0*h-2.5*t),cos(9.*h-4.0*t)) * h*.085;
                float radius = length(p.xz-bend);
                float mask = 1.0;
                if (has_frame) {
                    vec4 frame = textureLod(source_frame,vec2(.5+p.x*.72,1.0-h),0.0);
                    mask = .66 + .29*frame.a + .28*frame.r;
                }
                float heat = ((.35-h*.36) * mask - radius + (n-.5)*.48) * 3.9;
                heat *= (1.-smoothstep(.72,1.,h))*(1.-smoothstep(.36,.49,radius));
                float opacity = 1.0 - exp(-max(0.0,heat)*step_size*9.);
                vec3 fire = mix(vec3(2.8,.12,.004),vec3(4.2,1.12,.045),smoothstep(.03,.54,heat));
                fire = mix(fire,vec3(5.4,3.42,1.13),smoothstep(.47,.99,heat));
                total += vec4(fire*opacity,opacity)*(1.-total.a);
                if (total.a > .99) break;
                p += d*step_size;
            }
            ALBEDO = total.rgb / max(total.a,.001);
            ALPHA = total.a;
        }
        """ };

    internal static ShaderMaterial Attach(Node3D model, Vector3 socket, float size, int serial, Texture2D? frame = null)
    {
        var material = NativeHold.Keep(new ShaderMaterial { Shader = FlameShader });
        material.SetShaderParameter("offset", (serial * .618034f) % 5);
        if (frame is not null)
        {
            material.SetShaderParameter("has_frame", true);
            material.SetShaderParameter("source_frame", frame);
        }
        model.AddChild(new MeshInstance3D
        {
            Name = "ClassicFlameVolume",
            Mesh = NativeHold.Keep(new BoxMesh()),
            Layers = ClassicWorldPreview.ModelLayer,
            MaterialOverride = material,
            Position = socket + Vector3.Up * (size * .56f),
            Scale = new(size, size * 1.16f, size),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            GIMode = GeometryInstance3D.GIModeEnum.Disabled
        });
        return material;
    }
}
