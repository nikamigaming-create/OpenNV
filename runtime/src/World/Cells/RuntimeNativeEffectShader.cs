using Godot;
using OpenNV.Runtime.SceneGraph;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

/// <summary>
/// The glow a script lays over somebody or something: a cloak, a teleport, a pulse. The source gives its colours, how sharply the edge stands
/// out, and how it comes and goes. The source's particles and moving picture are not drawn.
/// </summary>
internal sealed partial class RuntimeNativeEffectShader : Node
{
    private const string Body = """
        uniform vec4 fill = vec4(0.0); uniform vec4 edge = vec4(0.0); uniform float falloff = 1.0;
        void fragment() {
            float rim = pow(1.0 - clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0), max(falloff, 0.05));
            float glow = clamp(edge.a * rim, 0.0, 1.0), flat_part = clamp(fill.a, 0.0, 1.0);
            ALPHA = clamp(glow + flat_part, 0.0, 1.0);
            ALBEDO = ALPHA > 0.0 ? (edge.rgb * glow + fill.rgb * flat_part) / (glow + flat_part) : vec3(0.0);
        }
        """;
    private static readonly Lazy<Shader> Added = new(() => NativeShare.Share(new Shader { Code = "shader_type spatial;\nrender_mode unshaded, blend_add, depth_draw_never, cull_back, shadows_disabled;\n" + Body }));
    private static readonly Lazy<Shader> Mixed = new(() => NativeShare.Share(new Shader { Code = "shader_type spatial;\nrender_mode unshaded, blend_mix, depth_draw_never, cull_back, shadows_disabled;\n" + Body }));
    private FalloutEffectShader _source = null!;
    private ShaderMaterial _material = null!;
    private GeometryInstance3D[] _parts = [];
    private double _seconds, _lasts;

    internal static void Play(Node3D target, FalloutEffectShader source, double seconds)
    {
        Stop(target, source.Form);
        if (!source.HasMembrane) return;
        // A destination blend of one adds light; anything else paints over.
        var glow = new RuntimeNativeEffectShader
        {
            Name = "EffectShader",
            _source = source,
            _lasts = seconds,
            _material = new ShaderMaterial { Shader = (source.Membrane.Blend.Destination == 2 ? Added : Mixed).Value },
            _parts = [.. target.FindChildren("*", "", true, false).OfType<GeometryInstance3D>().Where(part => part is MeshInstance3D or MultiMeshInstance3D && part.MaterialOverlay is null)],
        };
        glow._material.SetShaderParameter("falloff", source.Membrane.EdgeFalloff);
        glow.Show(0);
        foreach (var part in glow._parts) part.MaterialOverlay = glow._material;
        target.AddChild(glow);
    }

    internal static bool Shows(Node3D target, FalloutFormKey form) =>
        target.GetChildren().OfType<RuntimeNativeEffectShader>().Any(glow => glow._source.Form == form && !glow.IsQueuedForDeletion());

    internal static void Stop(Node3D target, FalloutFormKey form)
    {
        foreach (var glow in target.GetChildren().OfType<RuntimeNativeEffectShader>().Where(glow => glow._source.Form == form && !glow.IsQueuedForDeletion())) glow.End();
    }

    private void End()
    {
        foreach (var part in _parts) if (IsInstanceValid(part) && part.MaterialOverlay == _material) part.MaterialOverlay = null;
        QueueFree();
    }

    public override void _Process(double delta)
    {
        _seconds += delta;
        if (_lasts >= 0 && _seconds >= _lasts) End(); else Show(_seconds);
    }

    private void Show(double at)
    {
        var membrane = _source.Membrane;
        _material.SetShaderParameter("fill", Tint(membrane.FillColor, Strength(membrane.FillAlpha, membrane.FillPulse, at)));
        _material.SetShaderParameter("edge", Tint(membrane.EdgeColor, Strength(membrane.EdgeAlpha, membrane.EdgePulse, at)));
    }

    private static Color Tint(FalloutEffectShaderColor color, float alpha) => new(color.Red / 255f, color.Green / 255f, color.Blue / 255f, alpha);

    // Rises to its full strength, holds it, and sinks to what stays.
    internal static float Strength(FalloutEffectShaderEnvelope envelope, FalloutEffectShaderPulse pulse, double at)
    {
        var strength = at < envelope.FadeIn ? envelope.Full * (float)(at / envelope.FadeIn)
            : at < envelope.FadeIn + envelope.FullTime ? envelope.Full
            : envelope.FadeOut > 0 && at < envelope.FadeIn + envelope.FullTime + envelope.FadeOut
                ? Mathf.Lerp(envelope.Full, envelope.Persistent, (float)((at - envelope.FadeIn - envelope.FullTime) / envelope.FadeOut)) : envelope.Persistent;
        return Math.Clamp(strength + pulse.Amplitude * MathF.Sin((float)(at * pulse.Frequency * Math.Tau)), 0, 1);
    }
}
