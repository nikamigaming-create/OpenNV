using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>What counts when one person may notice another: where they stand to each other, what the one can do and what the other gives away.</summary>
internal readonly record struct FalloutDetectionSample(float DistanceGameUnits)
{
    internal bool Outdoors { get; init; }
    /// <summary>How much of the usual distance is left when the other wears something that hides them.</summary>
    internal float Reach { get; init; } = 1;
    internal float Perception { get; init; } = 5;
    internal bool Asleep { get; init; }
    /// <summary>On edge already, without a fight yet.</summary>
    internal bool Wary { get; init; }
    internal bool FightsThis { get; init; }
    internal bool FightsAnother { get; init; }
    /// <summary>The other stands within the view of the eyes, whatever is in between.</summary>
    internal bool Ahead { get; init; }
    internal bool ClearLine { get; init; }
    internal bool Sneaking { get; init; }
    internal float Sneak { get; init; }
    /// <summary>How many levels the one who hides is above the one who looks.</summary>
    internal int LevelsAbove { get; init; }
    internal float Light { get; init; }
    internal bool Moving { get; init; }
    internal bool Running { get; init; }
    internal bool RunsSilently { get; init; }
    internal float ArmorWeight { get; init; }
    /// <summary>How loud the last shot or blow was that is still in the air.</summary>
    internal int SoundLevel { get; init; }

    public FalloutDetectionSample() : this(0) { }
}

/// <summary>Who notices whom. The same sum answers for the player and for everybody else, for a fight, for a script and for the word on the screen.</summary>
internal sealed record FalloutDetection(float Base, float SkillMultiplier, float PerceptionLeast, float PerceptionMost, float Distance, float OutdoorDistance,
    float Attenuation, float ViewCone, float Alert, float Combat, float Sleep, float Light, float LightMoving, float LightRunning, float Sounds, float SoundUnseen,
    float Boots, float BootWeight, float BootsRunning, float Action, float LevelBonus, float Seen, float Lost, float Noticed)
{
    // A record gives no light for somebody who stands upright and does not hide: they are seen as if the place were lit this well at least.
    private const float UprightLight = 75;
    // One or two levels tell; past this many points of skill they no longer do.
    private const float MostLevelBonus = 25;

    internal static FalloutDetection Read(FalloutPluginStack records)
    {
        float Number(string name) => records.NumericSettings.Float(name);
        var rules = new FalloutDetection(Number("fSneakBaseValue"), Number("fSneakSkillMult"), Number("fSneakPerceptionSkillMin"), Number("fSneakPerceptionSkillMax"),
            Number("fSneakMaxDistance"), Number("fSneakExteriorDistanceMult"), Number("fSneakDistanceAttenuationExponent"), Number("fDetectionViewCone"),
            Number("fSneakAlertMod"), Number("fSneakCombatMod"), Number("fSneakSleepBonus"), Number("fSneakLightMult"), Number("fSneakLightMoveMult"), Number("fSneakLightRunMult"),
            Number("fSneakSoundsMult"), Number("fSneakSoundLosMult"), Number("fSneakBootWeightBase"), Number("fSneakBootWeightMult"), Number("fSneakRunningMult"), Number("fSneakActionMult"),
            records.IsStandaloneFallout3 ? 0 : unchecked((int)records.NumericSettings.IntegerBits("iSneakLevelBonus")),
            Number("fSneakSeenMin"), Number("fSneakLostMin"), Number("fSneakNoticedMin"));
        if (!float.IsFinite(rules.Distance) || rules.Distance <= 0 || !float.IsFinite(rules.OutdoorDistance) || rules.OutdoorDistance <= 0 ||
            !float.IsFinite(rules.Attenuation) || rules.Attenuation < 0 || rules.ViewCone is not (>= 0 and <= 360))
            throw new InvalidDataException("Detection distances are invalid.");
        return rules;
    }

    /// <summary>How far anybody can be noticed at all, in game units.</summary>
    internal float Reach(bool outdoors) => Distance * (outdoors ? OutdoorDistance : 1);

    /// <summary>What is left of everything over a distance: all of it close by, nothing at the edge.</summary>
    internal float Near(float distance, float reach) => reach <= 0 ? 0 : MathF.Pow(Math.Clamp((reach - distance) / reach, 0, 1), Attenuation);

    internal float PerceptionSkill(float perception) => PerceptionLeast + (PerceptionMost - PerceptionLeast) * Math.Clamp(perception, 0, 10) / 10;

    /// <summary>How much of their wits somebody has about them for this one: more when after them, less when busy with another or asleep.</summary>
    internal float Attention(bool wary, bool fightsThis, bool fightsAnother, bool asleep) =>
        Math.Max(0, 1 + (wary || fightsThis || fightsAnother ? Alert : 0) + (fightsAnother && !fightsThis ? Combat : 0) + (asleep ? Sleep : 0));

    /// <summary>What steps make of noise: the boots, what is worn on top, and running.</summary>
    internal float Steps(bool running, float armorWeight) => (Boots + BootWeight * Math.Max(0, armorWeight)) * (running ? BootsRunning : 1);

    internal float Score(in FalloutDetectionSample at)
    {
        var near = Near(at.DistanceGameUnits, Reach(at.Outdoors) * at.Reach);
        var hiding = at.Sneaking ? Math.Clamp(Math.Clamp(at.Sneak, 0, 100) + Math.Clamp(at.LevelsAbove * LevelBonus, -MostLevelBonus, MostLevelBonus), 0, 100) : 0;
        var score = Base + SkillMultiplier * (PerceptionSkill(at.Perception) * Attention(at.Wary, at.FightsThis, at.FightsAnother, at.Asleep) * near - hiding);
        var loudly = at.Running && !at.RunsSilently;
        if (at is { Ahead: true, ClearLine: true, Asleep: false })
            score += near * (at.Sneaking ? at.Light : Math.Max(at.Light, UprightLight)) * (Light + (at.Moving ? loudly ? LightRunning : LightMoving : 0));
        return MathF.Floor(score + Sound(near, at.ClearLine, (at.Moving ? Steps(loudly, at.ArmorWeight) : 0) + Action * at.SoundLevel));
    }

    // Somebody already after another is not lost as easily as they were found.
    internal bool Notices(in FalloutDetectionSample at) => at.Reach > 0 && Score(at) >= (at.FightsThis ? Lost : Seen);

    /// <summary>Whether a noise is loud enough at a distance to go and see what it was.</summary>
    internal bool Hears(float distanceGameUnits, bool outdoors, float perception, bool asleep, bool clearLine, int soundLevel)
    {
        if (soundLevel <= 0) return false;
        var near = Near(distanceGameUnits, Reach(outdoors));
        return Base + SkillMultiplier * PerceptionSkill(perception) * Attention(false, false, false, asleep) * near + Sound(near, clearLine, Action * soundLevel) >= Noticed;
    }

    private float Sound(float near, bool clearLine, float loudness) => near * (clearLine ? 1 : SoundUnseen) * Sounds * loudness;
}
