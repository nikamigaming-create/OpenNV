using System.ComponentModel;
using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;
using Godot;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("What a piece is made of. The named values are what any engine can use at once; Values holds everything its kind goes by.")]
internal sealed record SharedSurface(
    string Kind,
    [property: Description("\"front\", \"back\" or \"both\": which side of a triangle is drawn. Seen from the front its corners run clockwise.")] string Sides,
    [property: Description("\"solid\", \"cut\" for solid with holes, \"mix\" for see-through, \"add\" for light that is added to what lies behind, \"multiply\".")] string Blend,
    bool Unlit,
    SortedDictionary<string, object> Values,
    string? Name = null,
    [property: Description("How solid a place has to be in its picture for anything to be there.")] float? Cut = null,
    [property: Description("The number of the picture that gives the colour, as Bumps gives the relief and Glow the light of its own.")] int? Colour = null,
    int? Bumps = null,
    int? Glow = null,
    float[]? Tint = null,
    float? Roughness = null,
    float? Metallic = null);

/// <summary>One value of a surface program, and what it is where nobody sets it.</summary>
internal readonly record struct SharedUniform(string Name, string Type, object? Usual);

/// <summary>Reads what things are made of, and collects it, each surface once.</summary>
internal sealed partial class SharedSurfaces(SharedPictures pictures)
{
    private readonly SharedSurfaceKind[] _kinds = SharedSurfaceKinds.Read().Kinds;
    private readonly Dictionary<ulong, int> _known = [];
    private readonly Dictionary<string, int> _same = [];
    private readonly Dictionary<ulong, SharedUniform[]> _uniforms = [];
    private readonly List<GodotObject> _held = [];

    internal List<SharedSurface> All { get; } = [];
    /// <summary>Programs that nobody has put into words yet, by what tells them apart.</summary>
    internal SortedSet<string> Unknown { get; } = new(StringComparer.Ordinal);

    internal int Number(Material material)
    {
        if (_known.TryGetValue(material.GetInstanceId(), out var known)) return known;
        _held.Add(material);
        return _known[material.GetInstanceId()] = Once(Read(material));
    }

    /// <summary>Gives a material that changes a surface of its own, also where another looks the same just now.</summary>
    internal int Alone(Material material)
    {
        _held.Add(material);
        All.Add(Read(material));
        return _known[material.GetInstanceId()] = All.Count - 1;
    }

    private int Once(SharedSurface surface)
    {
        var text = JsonSerializer.Serialize(surface);
        if (_same.TryGetValue(text, out var number)) return number;
        All.Add(surface);
        return _same[text] = All.Count - 1;
    }

    private SharedSurface Read(Material material) => material switch
    {
        ShaderMaterial { Shader: not null } made => Programmed(made),
        BaseMaterial3D plain => Standard(plain),
        _ => throw new NotSupportedException($"A surface is a {material.GetClass()}."),
    };

    internal int? Picture(Texture2D texture) => pictures.Number(texture);

    /// <summary>The kind of a program, or nothing where its values fit none.</summary>
    internal SharedSurfaceKind? Kind(Shader shader)
    {
        var names = Uniforms(shader).Select(value => value.Name).ToHashSet();
        return Array.Find(_kinds, kind => kind.Marks.All(mark => mark.Contains(' ') ? shader.Code.Contains(mark, StringComparison.Ordinal) : names.Contains(mark)));
    }

    internal SharedUniform[] Uniforms(Shader shader)
    {
        if (_uniforms.TryGetValue(shader.GetInstanceId(), out var known)) return known;
        _held.Add(shader);
        return _uniforms[shader.GetInstanceId()] =
            [.. Declared().Matches(shader.Code).Select(found => new SharedUniform(found.Groups["name"].Value, found.Groups["type"].Value, Usual(found.Groups["usual"].Value)))];
    }

    private SharedSurface Programmed(ShaderMaterial material)
    {
        var shader = material.Shader;
        var kind = Kind(shader);
        if (kind is null) Unknown.Add($"{Named(material) ?? "a surface"} with {string.Join(", ", Uniforms(shader).Select(value => value.Name))}");
        var values = new SortedDictionary<string, object>(StringComparer.Ordinal);
        foreach (var uniform in Uniforms(shader))
            if ((Value(material.GetShaderParameter(uniform.Name)) ?? uniform.Usual) is { } value) values[uniform.Name] = value;
        var modes = RenderModes().Match(shader.Code).Groups[1].Value;
        return new(kind?.Kind ?? "unknown", Sides(modes), Blend(shader.Code, modes), modes.Contains("unshaded", StringComparison.Ordinal), values, Named(material),
            Cut(shader.Code), Picture(kind?.Colour), Picture(kind?.Bumps), Picture(kind?.Glow), Row(kind?.Tint), Share(kind?.Roughness), Share(kind?.Metallic));

        int? Picture(string? key) => key is not null && values.GetValueOrDefault(key) is SharedPictureNumber picture ? picture.Picture : null;
        float[]? Row(string? key) => key is null ? null : values.GetValueOrDefault(key) as float[];
        float? Share(string? key) => key is null ? null : values.GetValueOrDefault(key) as float?;
    }

    private static string? Named(Resource made) => made.ResourceName is { Length: > 0 } name ? name : null;

    private static string Sides(string modes) =>
        modes.Contains("cull_disabled", StringComparison.Ordinal) ? "both" : modes.Contains("cull_front", StringComparison.Ordinal) ? "back" : "front";

    private static string Blend(string code, string modes) =>
        modes.Contains("blend_add", StringComparison.Ordinal) ? "add"
        : modes.Contains("blend_mul", StringComparison.Ordinal) ? "multiply"
        : Clears().IsMatch(code) ? "mix"
        : code.Contains("discard", StringComparison.Ordinal) || code.Contains("ALPHA_SCISSOR_THRESHOLD", StringComparison.Ordinal) ? "cut"
        : "solid";

    // The first comparison of the picture's solidity with a number is the one that opens its holes.
    private static float? Cut(string code) =>
        Compares().Match(code) is { Success: true } found ? float.Parse(found.Groups[1].Value, CultureInfo.InvariantCulture) : null;

    private object? Value(Variant value) => value.VariantType switch
    {
        Variant.Type.Bool => value.AsBool(),
        Variant.Type.Int => value.AsInt32(),
        Variant.Type.Float => value.AsSingle(),
        Variant.Type.Vector2 => value.AsVector2().Row(),
        Variant.Type.Vector3 => value.AsVector3().Row(),
        Variant.Type.Vector4 => value.AsVector4().Row(),
        Variant.Type.Color => value.AsColor().Row(),
        Variant.Type.Transform3D => value.AsTransform3D().Row(),
        Variant.Type.PackedVector4Array => value.AsVector4Array().Select(SharedNumbers.Row).ToArray(),
        Variant.Type.Object when value.AsGodotObject() is TextureLayered layered => pictures.Layers(layered),
        Variant.Type.Object when value.AsGodotObject() is Texture2D picture && pictures.Number(picture) is { } number => new SharedPictureNumber(number),
        _ => null,
    };

    private SharedSurface Standard(BaseMaterial3D plain)
    {
        var values = new SortedDictionary<string, object>(StringComparer.Ordinal) { ["scale"] = plain.Uv1Scale.Row() };
        if (plain.Uv1Triplanar) values["laid_on"] = plain.Uv1WorldTriplanar ? "world" : "model";
        if (plain.Uv1Offset != Vector3.Zero) values["offset"] = plain.Uv1Offset.Row();
        if (plain.VertexColorUseAsAlbedo) values["vertex_colour"] = true;
        if (plain.HasMeta("source_lamp_serial"))
        {
            values["source_lamp_serial"] = plain.GetMeta("source_lamp_serial").AsInt32();
            values["source_bright_frame"] = plain.GetMeta("source_bright_frame").AsInt32();
            values["source_lamp_fps"] = plain.GetMeta("source_lamp_fps").AsInt32();
            values["source_lamp_albedo"] = plain.GetMeta("source_lamp_albedo").AsColor().Row();
            values["source_lamp_emission"] = (plain.Emission.SrgbToLinear() * plain.GetMeta("source_lamp_energy").AsSingle()).Row()[..3];
        }
        if (plain.NormalEnabled) values["relief"] = plain.NormalScale;
        if (plain.EmissionEnabled) values["glow"] = (plain.Emission.SrgbToLinear() * plain.EmissionEnergyMultiplier).Row()[..3];
        if (plain.BacklightEnabled) values["shines_through"] = plain.Backlight.Light();
        if (plain.BillboardMode != BaseMaterial3D.BillboardModeEnum.Disabled) values["faces_camera"] = true;
        return new(SharedSurfaceKinds.Plain, Sides(plain), Blend(plain), plain.ShadingMode == BaseMaterial3D.ShadingModeEnum.Unshaded, values, Named(plain),
            plain.Transparency == BaseMaterial3D.TransparencyEnum.AlphaScissor ? plain.AlphaScissorThreshold : null, Picture(plain.AlbedoTexture),
            plain.NormalEnabled ? Picture(plain.NormalTexture) : null, plain.EmissionEnabled ? Picture(plain.EmissionTexture) : null,
            plain.AlbedoColor.Row(), plain.Roughness, plain.Metallic);

        int? Picture(Texture2D? texture) => texture is null ? null : pictures.Number(texture);
    }

    private static string Sides(BaseMaterial3D plain) => plain.CullMode switch
    {
        BaseMaterial3D.CullModeEnum.Disabled => "both",
        BaseMaterial3D.CullModeEnum.Front => "back",
        _ => "front",
    };

    private static string Blend(BaseMaterial3D plain) => plain.BlendMode switch
    {
        BaseMaterial3D.BlendModeEnum.Add => "add",
        BaseMaterial3D.BlendModeEnum.Mul => "multiply",
        _ => plain.Transparency switch
        {
            BaseMaterial3D.TransparencyEnum.Disabled => "solid",
            BaseMaterial3D.TransparencyEnum.AlphaScissor => "cut",
            _ => "mix",
        },
    };

    private static object? Usual(string text)
    {
        if (text.Length == 0) return null;
        if (bool.TryParse(text, out var yes)) return yes;
        var numbers = Numbers().Matches(text[(text.IndexOf('(') + 1)..]).Select(found => float.Parse(found.Value, CultureInfo.InvariantCulture)).ToArray();
        // One number fills every place of a vector.
        return Vector().Match(text) is { Success: true } vector && int.Parse(vector.Groups[1].Value, CultureInfo.InvariantCulture) is var wide
            ? numbers.Length == wide ? numbers : [.. Enumerable.Repeat(numbers[0], wide)]
            : numbers.Length == 1 ? numbers[0] : null;
    }

    [GeneratedRegex(@"uniform\s+(?:(?:lowp|mediump|highp)\s+)?(?<type>\w+)\s+(?<name>\w+)(?:\s*\[\w+\])?\s*(?::[^=;]*)?(?:=\s*(?<usual>[^;]+?)\s*)?;")]
    private static partial Regex Declared();
    [GeneratedRegex(@"render_mode\s+([^;]+);")]
    private static partial Regex RenderModes();
    // "ALPHA = 1." only sorts a surface among the see-through ones.
    [GeneratedRegex(@"\bALPHA\s*=(?!\s*1\.)")]
    private static partial Regex Clears();
    [GeneratedRegex(@"\.a\s*[<>]=?\s*(?:\(use_base_map \? leaf_least\()?(\d*\.\d+(?:E-?\d+)?)")]
    private static partial Regex Compares();
    [GeneratedRegex(@"-?\d*\.?\d+(?:e-?\d+)?")]
    private static partial Regex Numbers();
    [GeneratedRegex(@"^vec(\d)")]
    private static partial Regex Vector();
}

/// <summary>A value that is one of the document's pictures.</summary>
internal sealed record SharedPictureNumber(int Picture);
