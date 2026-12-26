using Godot;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>The numbers a material goes by, while the film goes on.</summary>
internal sealed class SurfaceWatch
{
    private readonly (string Name, Func<float[]> Read, TrackLine Line)[] _values;

    internal SurfaceWatch(Material material, SharedSurfaces surfaces)
    {
        Material = material;
        _values = [.. (material switch
        {
            ShaderMaterial { Shader: { } shader } made => surfaces.Uniforms(shader).Where(uniform => IsNumber(uniform.Type)).Select(uniform => (uniform.Name, Reader(made, uniform))),
            BaseMaterial3D plain => Plain(plain),
            _ => [],
        }).Select(value => (value.Item1, value.Item2, new TrackLine(value.Item2().Length)))];
    }

    internal Material Material { get; }
    internal bool Changes => _values.Any(value => value.Line.Changes);

    private static bool IsNumber(string type) => type is "float" or "vec2" or "vec3" or "vec4";

    private static Func<float[]> Reader(ShaderMaterial made, SharedUniform uniform)
    {
        var none = uniform.Usual switch
        {
            float[] row => row,
            float number => [number],
            _ => new float[uniform.Type == "float" ? 1 : uniform.Type[^1] - '0'],
        };
        return () => made.GetShaderParameter(uniform.Name) is var value && value.VariantType != Variant.Type.Nil ? Row(value) : none;
    }

    private static float[] Row(Variant value) => value.VariantType switch
    {
        Variant.Type.Vector2 => value.AsVector2().Row(),
        Variant.Type.Vector3 => value.AsVector3().Row(),
        Variant.Type.Vector4 => value.AsVector4().Row(),
        Variant.Type.Color => value.AsColor().Row(),
        _ => [value.AsSingle()],
    };

    private static IEnumerable<(string, Func<float[]>)> Plain(BaseMaterial3D plain)
    {
        yield return ("Tint", () => plain.AlbedoColor.Row());
        if (plain.EmissionEnabled) yield return ("glow", () => (plain.Emission.SrgbToLinear() * plain.EmissionEnergyMultiplier).Row()[..3]);
    }

    internal void Add(int sample)
    {
        foreach (var (_, read, line) in _values) line.Add(sample, read());
    }

    internal FilmSurface Write(int number, SharedArrays file, FilmBounds bounds)
    {
        var moving = new SortedDictionary<string, FilmTrack>(StringComparer.Ordinal);
        foreach (var (name, _, line) in _values)
            if (line.Changes) moving[name] = line.Write(file, bounds.Share);
        return new(number, moving);
    }
}

/// <summary>One of the airs of a film, while the film goes on.</summary>
internal sealed class AirWatch(Godot.Environment air)
{
    private readonly SortedDictionary<string, TrackLine> _lines = new(StringComparer.Ordinal);

    internal bool Of(Godot.Environment other) => air.GetInstanceId() == other.GetInstanceId();

    internal void Add(int sample)
    {
        foreach (var (name, value) in SharedAir.Read(air))
        {
            if (!_lines.TryGetValue(name, out var line)) _lines[name] = line = new(value.Length);
            line.Add(sample, value);
        }
    }

    internal FilmAir Write(SharedArrays file, FilmBounds bounds)
    {
        var values = new SortedDictionary<string, FilmTrack>(StringComparer.Ordinal);
        foreach (var (name, line) in _lines) values[name] = line.Write(file, bounds.Share);
        return new(values);
    }
}
