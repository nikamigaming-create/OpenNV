namespace OpenNV.Runtime.Content;

internal sealed record FalloutPlacedLight(
    FalloutFormKey Reference,
    FalloutFormKey Base,
    float RadiusGameUnits,
    byte[] ColorRgb,
    float Intensity,
    float[] ShaderColorRgb,
    FalloutFormKey? Emittance,
    uint AnimationFlags);

internal static class FalloutPlacedLightResolver
{
    internal const uint DynamicFlag = 1;
    // Vault 101 has the only lamp with a cone, a full right angle wide. Its cone is not drawn yet: it shines all round, and says so.
    private const uint SpotFlags = 0x600;
    private static readonly System.Collections.Concurrent.ConcurrentDictionary<FalloutFormKey, bool> Rounded = [];
    private const int StaticDuration = -1;
    private const float StaticFieldOfViewDegrees = 90.0f;
    private const uint StaticNearClip = 0;
    private const float StaticPeriod = 0.0f;
    private const byte StaticColorAlpha = 0;

    internal static FalloutPlacedLight Resolve(
        FalloutPlacedReference reference,
        FalloutBaseObjectDefinition baseObject,
        FalloutPluginStack? records = null,
        Func<FalloutFormKey, float[]>? regionEmittance = null)
    {
        if (baseObject.Signature != "LIGH" || baseObject.Light is not { } source)
            throw new InvalidDataException(
                $"Native light reference {reference.FormKey} does not target decoded LIGH data.");
        if (reference.Base != baseObject.FormKey)
            throw new InvalidDataException(
                $"Native light reference {reference.FormKey} base identity differs.");
        if (!float.IsFinite(reference.Scale) || reference.Scale <= 0)
            throw new InvalidDataException(
                $"Native light reference {reference.FormKey} has invalid XSCL {reference.Scale:R}.");
        RequirePoint(source, baseObject.FormKey);
        // Immutable point parameters are independent of model construction.
        // The presentation builder requires the actual source model owner.
        // XESP belongs to the shared reference world and native presentation.
        // Resolving immutable light parameters must not replace that authority.
        var adjustment = reference.RadiusAdjustmentGameUnits ?? 0.0f;
        // The source reference radius adjustment is additive, including signed values.
        var radius = source.RadiusGameUnits + adjustment;
        if (!float.IsFinite(adjustment) || !float.IsFinite(radius) || radius <= 0.0f)
            throw new InvalidDataException(
                $"Native light reference {reference.FormKey} has invalid effective radius {radius:R}.");
        float[]? emittance = null;
        if (reference.Emittance is { } form)
        {
            if (records is null) throw new InvalidDataException($"Light {reference.FormKey} has no XEMI source resolver.");
            emittance = new FalloutExternalEmittance(records, form, regionEmittance).Sample();
        }
        return new FalloutPlacedLight(reference.FormKey, baseObject.FormKey, radius, source.ColorRgb,
            source.Intensity, ModulateColor(source.ColorRgb, emittance), reference.Emittance, source.Flags & (FalloutLightFlicker.Flags | FalloutLightPulse.Flags));
    }

    // Existing non-placed consumers must opt into their actual animation owner.
    internal static void RequireStaticPoint(FalloutLightDefinition source, FalloutFormKey form)
    {
        RequirePoint(source, form);
        if (source.Flags != 0) throw new NotSupportedException($"Animated LIGH {form} requires its point-light lifetime owner.");
    }

    internal static void RequirePoint(FalloutLightDefinition source, FalloutFormKey form)
    {
        if (source.Duration != StaticDuration || (source.Flags & ~(DynamicFlag | SpotFlags | FalloutLightFlicker.Flags | FalloutLightPulse.Flags)) != 0 ||
            // The exponent, the angle and the near plane shape a spot's cone; a point light fades by its radius alone.
            !float.IsFinite(source.Falloff) || !float.IsFinite(source.FieldOfViewDegrees) || !float.IsFinite(source.Period) || source.ColorAlpha != StaticColorAlpha)
            throw new NotSupportedException(
                $"Native LIGH {form} is outside the qualified point-light contract: " +
                $"duration={source.Duration} flags=0x{source.Flags:x8} falloff={source.Falloff:R} " +
                $"fov={source.FieldOfViewDegrees:R} near={source.NearClip} period={source.Period:R} " +
                $"alpha={source.ColorAlpha}.");
        if ((source.Flags & SpotFlags) != 0 && Rounded.TryAdd(form, true)) Console.WriteLine($"OPENNV_LIGHT_DIVERGENCE light={form} flags=0x{source.Flags:x} cone=not-drawn shines=all-round");
        if (!float.IsFinite(source.Intensity) || source.Intensity <= 0.0f)
            throw new InvalidDataException(
                $"Native LIGH {form} has invalid intensity {source.Intensity:R}.");
    }

    // REFR.XEMI modulates the base light's encoded RGB. The emittance record's
    // radius and dimmer do not replace or multiply the placed light's values.
    internal static float[] ComposeColor(IReadOnlyList<byte> source, IReadOnlyList<byte>? emittance)
        => ModulateColor(source, emittance is null ? null : NormalizeLightColor(emittance));

    internal static float[] NormalizeLightColor(IReadOnlyList<byte> color) => ModulateColor(color, null);

    internal static float[] ModulateColor(IReadOnlyList<byte> source, IReadOnlyList<float>? emittance)
    {
        if (source.Count != 3 || emittance is not null && emittance.Count != 3)
            throw new InvalidDataException("Light RGB requires three source channels.");
        if (emittance is not null && emittance.Any(value => !float.IsFinite(value) || value < 0))
            throw new InvalidDataException("Light emittance is non-finite or negative.");
        // The light colour conversion retains the engine's Float32 reciprocal
        // and extended multiplication until the final channel store.
        const float reciprocal = 1.0f / byte.MaxValue;
        return Enumerable.Range(0, 3).Select(index => (float)(source[index] * (double)reciprocal *
            (emittance is null ? 1.0f : emittance[index]))).ToArray();
    }
}
