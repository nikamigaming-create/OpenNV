using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>How long somebody holds their breath under water, and what it costs them once it is gone.</summary>
internal sealed class FalloutBreath
{
    private double _held;

    /// <summary>What is left of the breath, from all of it down to none, or null above the water.</summary>
    internal float? Left { get; private set; }

    /// <summary>How many seconds a breath lasts: longer from 6 points of Endurance on, and longer still from 9.</summary>
    internal static float Lasts(FalloutNumericGameSettings settings, float endurance) => settings.Float("fActorSwimBreathBase") *
        (1 + settings.Float("fActorSwimBreathMult") * (endurance < 6 ? 0 : endurance < 9 ? .5f : 1));

    /// <summary>Lets time pass, and tells what part of their whole health somebody loses in it.</summary>
    internal float Advance(FalloutNumericGameSettings settings, double seconds, bool under, float endurance)
    {
        if (!double.IsFinite(seconds) || seconds < 0) throw new ArgumentOutOfRangeException(nameof(seconds));
        if (!under)
        {
            _held = 0;
            Left = null;
            return 0;
        }
        var lasts = Lasts(settings, endurance);
        var before = _held;
        _held += seconds;
        Left = (float)Math.Clamp(1 - _held / Math.Max(1e-3, lasts), 0, 1);
        return (float)Math.Max(0, _held - Math.Max(lasts, before)) * settings.Float("fActorSwimBreathDamage");
    }
}

/// <summary>Radiation from all around: only the strongest of everything that reaches somebody counts.</summary>
internal static class FalloutRadiationAround
{
    /// <summary>What a place gives off here. It is strongest in the middle and dies away towards the edge.</summary>
    internal static float Place(float strength, float distance, float radius) => radius <= 0 || distance >= radius ? 0 : strength * (1 - distance / radius);

    /// <summary>What water gives off in a second to somebody standing or swimming in it.</summary>
    internal static float Water(FalloutNumericGameSettings settings, float rads, bool swimming) =>
        rads * settings.Float(swimming ? "fSwimRadiationDamageMult" : "fWadeRadiationDamageMult");
}
