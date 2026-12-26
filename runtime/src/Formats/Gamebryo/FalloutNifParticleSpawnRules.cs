namespace OpenNV.Runtime.Formats.Gamebryo;

// The declaration supplies the generation limit, probability and inclusive
// copy-count range, and how far a child strays from its parent.
internal static class FalloutNifParticleSpawnRules
{
    internal static void Validate(FalloutNifParticleSpawn source)
    {
        if (!float.IsFinite(source.Probability) || !float.IsFinite(source.SpeedVariation) || !float.IsFinite(source.DirectionVariation) ||
            !float.IsFinite(source.Life) || !float.IsFinite(source.LifeVariation))
            throw new InvalidDataException($"Particle spawn modifier {source.Block.Index} has invalid source ranges.");
    }

    internal static int Copies(FalloutNifParticleSpawn source, ushort generation, double probabilitySample, double countSample)
    {
        Validate(source);
        if (!double.IsFinite(probabilitySample) || probabilitySample is < 0 or >= 1 ||
            !double.IsFinite(countSample) || countSample is < 0 or >= 1)
            throw new InvalidDataException("Particle spawn random sample is outside its unit interval.");
        // Exporters left some ranges the wrong way round; the smaller end is still the least.
        var least = Math.Min(source.Minimum, source.Maximum);
        var most = Math.Max(source.Minimum, source.Maximum);
        if (generation >= source.Generations || probabilitySample >= source.Probability || most == 0) return 0;
        return least + (int)(countSample * (most - least + 1));
    }

    /// <summary>A child leaves with its parent's pace and heading, each off by at most its declared share. The samples run from -1 to 1.</summary>
    internal static System.Numerics.Vector3 Heading(FalloutNifParticleSpawn source, System.Numerics.Vector3 parent, System.Numerics.Vector3 stray, float speedSample)
    {
        var speed = parent.Length();
        if (speed <= 0) return parent;
        var share = Math.Clamp(MathF.Abs(source.DirectionVariation), 0, 1);
        var heading = parent / speed * (1 - share) + stray * share;
        return heading.LengthSquared() < 1e-12f ? parent : System.Numerics.Vector3.Normalize(heading) * (speed * (1 + source.SpeedVariation * speedSample));
    }

    /// <summary>How long a child lives. A modifier that names no lifetime leaves it its parent's.</summary>
    internal static float Life(FalloutNifParticleSpawn source, float parent, float centred) =>
        source.Life == 0 && source.LifeVariation == 0 ? parent : Math.Max(.001f, source.Life + source.LifeVariation * centred);
}
