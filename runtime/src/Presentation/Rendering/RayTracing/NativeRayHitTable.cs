using Godot;

namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>
/// The engine takes nothing into a world of rays that does not say which program runs when it is hit. Our rays are followed inside ordinary
/// compute programs and never run one, so everything shares a single entry that does nothing. On the render thread only.
/// </summary>
internal static class NativeRayHitTable
{
    private const string Header = "#version 460\n#extension GL_EXT_ray_tracing : require\n";
    private static long? _entry;

    internal static long Entry(RenderingDevice device) => _entry ??= Build(device);

    private static long Build(RenderingDevice device)
    {
        using var source = new RDShaderSource
        {
            Language = RenderingDevice.ShaderLanguage.Glsl,
            SourceRaygen = Header + "layout(location = 0) rayPayloadEXT float carried; void main() { }",
            SourceMiss = Header + "layout(location = 0) rayPayloadInEXT float carried; void main() { }",
            SourceClosestHit = Header + "layout(location = 0) rayPayloadInEXT float carried; void main() { }"
        };
        using var compiled = device.ShaderCompileSpirVFromSource(source);
        var shader = device.ShaderCreateFromSpirV(compiled, "OpenNV_RayHitTable");
        using var stage = new RDPipelineShader { Shader = shader };
        using var group = new RDHitGroup { ClosestHitShader = stage };
        var pipeline = device.RaytracingPipelineCreate([stage], [stage], [group], 1);
        var table = device.HitSbtCreate(pipeline, 1);
        var entry = device.HitSbtRangeAlloc(table, 1);
        device.HitSbtRangeUpdate(table, entry, 0, [0]);
        return entry;
    }
}
