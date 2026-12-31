namespace OpenNV.Runtime.Formats.Gamebryo;

internal enum FalloutNifBlendMode { Opaque, SourceAlpha, Add, Premultiplied, Multiply, AddOne, Replace }

internal readonly record struct FalloutNifFogBlend(bool Additive, bool DestinationColor)
{
    // The no-lighting constant owner examines the authored destination factor,
    // independently of the blend-enable bit and the source factor.
    internal static FalloutNifFogBlend Read(ushort? flags) => flags is { } value
        ? new(((value >> 5) & 15) == 0, ((value >> 5) & 15) == 2) : default;

    internal const string ShaderSource = """
        vec3 owned_no_light_fog(vec3 color, vec3 fog_color, float factor, vec2 toggles) {
            vec3 ordinary = mix(color, fog_color, factor);
            vec3 additive = color * (1.0 - factor);
            vec3 selected = mix(ordinary, additive, toggles.x);
            vec3 destination_color = mix(color, vec3(1.0), clamp(factor * 1.5, 0.0, 1.0));
            return mix(selected, destination_color, toggles.y);
        }
        """;
}

internal readonly record struct FalloutNifAlphaState(
    FalloutNifBlendMode Blend, bool TestEnabled, byte TestFunction, byte Threshold, bool Sort)
{
    /// <summary>How solid the picture is says where there is nothing.</summary>
    internal bool Gaps => TestEnabled || Blend != FalloutNifBlendMode.Opaque;

    /// <summary>The threshold as shader source, always a floating-point literal.</summary>
    internal string ShaderThreshold
    {
        get
        {
            var value = (Threshold / 255f).ToString("R", System.Globalization.CultureInfo.InvariantCulture);
            return value.Contains('.') || value.Contains('E') ? value : value + ".0";
        }
    }

    internal string ShaderTest(string alpha)
    {
        // NIF TestFunction (not the stencil enum) has ALWAYS=0, NEVER=7.
        // Both extrema are floating-point comparisons in Godot shading language.
        var value = ShaderThreshold;
        return TestFunction switch
        {
            0 => "true",
            1 => $"{alpha} < {value}",
            2 => $"{alpha} == {value}",
            3 => $"{alpha} <= {value}",
            4 => $"{alpha} > {value}",
            5 => $"{alpha} != {value}",
            6 => $"{alpha} >= {value}",
            7 => "false",
            _ => throw new InvalidDataException("Invalid NIF alpha test function."),
        };
    }

    internal static FalloutNifAlphaState ForLighting(FalloutNifShaderProperty shader, FalloutNifAlphaProperty? property)
    {
        var state = property is null ? new FalloutNifAlphaState(FalloutNifBlendMode.Opaque, false, 0, 0, true)
            : Read(property.Flags, property.Threshold);
        // Dynamic alpha enables the shader's material-opacity channel without
        // requiring a separate NiAlphaProperty. Keep authored tests and any
        // explicit blend factors while the source controller changes opacity.
        return state.Blend == FalloutNifBlendMode.Opaque && (shader.ShaderFlags & (1U << 19)) != 0
            ? state with { Blend = FalloutNifBlendMode.SourceAlpha } : state;
    }

    internal static FalloutNifAlphaState ForNoLighting(
        FalloutNifNoLightingProperty shader, FalloutNifAlphaProperty? property)
    {
        var state = property is null
            ? new FalloutNifAlphaState(FalloutNifBlendMode.Opaque, false, 0, 0, true)
            : Read(property.Flags, property.Threshold);
        // The no-lighting falloff pass participates in the alpha/decal batches
        // even with the default (blend-disabled) NiAlphaProperty. Its computed
        // opacity includes the authored vertex and angle-falloff channels.
        // Explicit non-opaque blend factors and independent tests still apply.
        return state.Blend == FalloutNifBlendMode.Opaque && (shader.ShaderFlags & (1U << 6)) != 0
            ? state with { Blend = FalloutNifBlendMode.SourceAlpha }
            : state;
    }

    // NiAlphaProperty.AlphaFlags uses independent blend and test fields. An
    // enabled test does not remove the source's fractional-alpha blending.
    internal static FalloutNifAlphaState Read(ushort flags, byte threshold)
    {
        var source = (flags >> 1) & 15;
        var destination = (flags >> 5) & 15;
        if (source > 10 || destination > 10)
            throw new InvalidDataException("NIF alpha property contains an unknown blend factor.");
        var blend = (flags & 1) == 0 ? FalloutNifBlendMode.Opaque : (source, destination) switch
        {
            (6, 7) => FalloutNifBlendMode.SourceAlpha,
            (6, 0) => FalloutNifBlendMode.Add,
            (0, 0) => FalloutNifBlendMode.AddOne,
            (0, 1) => FalloutNifBlendMode.Replace,
            (0, 7) => FalloutNifBlendMode.Premultiplied,
            (1, 2) or (4, 1) => FalloutNifBlendMode.Multiply,
            // The remaining pairs keep the half that decides the look: what the destination keeps.
            (_, 0) => FalloutNifBlendMode.Add,
            (_, 2) or (4, _) => FalloutNifBlendMode.Multiply,
            (_, 1) => FalloutNifBlendMode.Replace,
            _ => FalloutNifBlendMode.SourceAlpha,
        };
        if ((flags & 0x8000) != 0)
            throw new NotSupportedException("NIF alpha threshold requires an external controller owner.");
        return new(blend, (flags & 0x200) != 0, (byte)((flags >> 10) & 7), threshold, (flags & 0x2000) == 0);
    }
}

internal readonly record struct FalloutNifAngleFalloff(float StartCosine, float StopCosine, float StartOpacity, float StopOpacity)
{
    internal const string ShaderSource = """
        float owned_angle_opacity(float cosine, vec4 endpoints) {
            float span = endpoints.y - endpoints.x;
            if (span == 0.0) return abs(cosine) < endpoints.x ? endpoints.w : endpoints.z;
            float fraction = clamp((abs(cosine) - endpoints.x) / span, 0.0, 1.0);
            float smooth_fraction = fraction * fraction * (3.0 - 2.0 * fraction);
            return mix(endpoints.z, endpoints.w, smooth_fraction);
        }
        """;

    internal static FalloutNifAngleFalloff Read(FalloutNifNoLightingProperty source)
    {
        var result = new FalloutNifAngleFalloff(source.FalloffStartAngle, source.FalloffStopAngle,
            source.FalloffStartOpacity, source.FalloffStopOpacity);
        if (!float.IsFinite(result.StartCosine) || !float.IsFinite(result.StopCosine) ||
            !float.IsFinite(result.StartOpacity) || !float.IsFinite(result.StopOpacity) ||
            Math.Abs(result.StartCosine) > 1 || Math.Abs(result.StopCosine) > 1 ||
            result.StartOpacity is < 0 or > 1 || result.StopOpacity is < 0 or > 1)
            throw new InvalidDataException("NIF angle-falloff endpoints are outside their source ranges.");
        return result;
    }

    internal float Sample(float cosine)
    {
        if (!float.IsFinite(cosine)) throw new ArgumentOutOfRangeException(nameof(cosine));
        // Both ends at one angle is a hard edge.
        if (StartCosine == StopCosine) return MathF.Abs(cosine) < StartCosine ? StopOpacity : StartOpacity;
        var fraction = Math.Clamp((MathF.Abs(cosine) - StartCosine) / (StopCosine - StartCosine), 0, 1);
        if (fraction == 0) return StartOpacity;
        if (fraction == 1) return StopOpacity;
        var smoothFraction = fraction * fraction * (3 - 2 * fraction);
        return StartOpacity + (StopOpacity - StartOpacity) * smoothFraction;
    }
}
