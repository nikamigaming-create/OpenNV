using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed partial class FalloutPlayerVitals
{
    private readonly double _baseHealth;
    private readonly double _healthEndurance, _healthLevel, _apBase, _apAgility, _xpBase, _xpBump;
    private readonly int _initialLevel;
    private readonly FalloutPlayerActorValues? _actorValues;
    private readonly FalloutPluginStack _records;
    private FalloutNativeSpecialState? _lastSpecial;
    private Action? _requestAdvancement;
    private bool _advancing;
    internal event Action<int, int>? LevelChanged;
    private GameplayVitals _state = null!;
    internal GameplayVitals State
    {
        get
        {
            // What a body is whole may hang on how it is now; asked from inside that question, it is as it was.
            if (_deriving) return _state;
            _deriving = true;
            try
            {
                if (_actorValues is not null) SetDerived(GameplayVitals.Derive(Whole(16, _baseHealth), _state.Level,
                    _actorValues.ReadPermanent(7), _actorValues.ReadBoundedCurrent(10), _healthEndurance, _healthLevel,
                    Whole(12, _apBase), _apAgility, _state.ExperiencePoints, _xpBase, _xpBump));
            }
            finally { _deriving = false; }
            return _state;
        }
    }
    /// <summary>The level alone, which unlike the rest of the state does not have to be derived.</summary>
    internal int Level => _state.Level;
    /// <summary>For the player of a test, who is to see the end of a quest: no wound is the last one.</summary>
    internal bool Unfelled { get; set; }
    private GameplayVitals Kept(GameplayVitals hurt) => Unfelled && hurt.ExactHitPoints < 1 ? hurt with { HitPoints = hurt.MaximumHitPoints, HitPointFraction = 0 } : hurt;
    internal void Damage(float amount) => _state = Kept(State.Damage(amount));
    internal void Damage(float amount, byte part, float limbMultiplier) => _state = Kept(State.Damage(amount, part, limbMultiplier));
    internal void Damage(float amount, IReadOnlyDictionary<byte, float> parts) => _state = Kept(State.Damage(amount, parts));
    internal void ResetHealth()
    {
        var current = State;
        if (current.ExactHitPoints == 0)
            throw new NotSupportedException("ResetHealth cannot substitute for the player resurrection owner.");
        Publish(current with { HitPoints = current.MaximumHitPoints, HitPointFraction = 0, LimbDamage = null });
    }
    private bool _deriving;
    internal float RadiationRads => _state.RadiationRads;
    /// <summary>What everything at work on the player adds to health or action points when whole.</summary>
    internal Func<int, float>? Extra { get; set; }
    private double Whole(int value, double basis) => Math.Max(1, basis + Math.Truncate(Extra?.Invoke(value) ?? 0));

    internal void Publish(GameplayVitals state)
    {
        state.Validate();
        _state = state;
    }
    internal void RequireLevelUpOwner()
    {
        var current = State;
        if (current.ExperiencePoints < ExperienceThreshold(checked(current.Level + 1))) return;
        var cap = FalloutPlayerLevelCap.Read(_records);
        if (cap is < 1 or > ushort.MaxValue) throw new InvalidDataException("Player level cap exceeds source storage.");
        if (current.Level >= cap) return;
        (_requestAdvancement ?? throw new NotSupportedException(
            "Earned player XP requires the bound skill/perk allocation and LevelUpMenu owners."))();
    }

    internal void BindLevelUpOwner(Action requestAdvancement)
    {
        ArgumentNullException.ThrowIfNull(requestAdvancement);
        if (_requestAdvancement is not null) throw new InvalidOperationException("Player advancement is already bound.");
        _requestAdvancement = requestAdvancement;
    }

    /// <summary>Another level at once, with whatever harm was done before still done.</summary>
    internal void SetLevel(int level)
    {
        if (_advancing) throw new InvalidOperationException("Player level advancement is already publishing.");
        var before = State;
        var derived = DerivedAt(level, ExperienceThreshold(level));
        Publish(before with
        {
            Level = level,
            ExperiencePoints = derived.ExperiencePoints,
            NextLevelExperiencePoints = derived.NextLevelExperiencePoints,
            MaximumHitPoints = derived.MaximumHitPoints,
            MaximumActionPoints = derived.MaximumActionPoints,
            HitPoints = before.HitPoints <= 0 ? before.HitPoints : Math.Clamp(before.HitPoints + derived.MaximumHitPoints - before.MaximumHitPoints, 1, derived.MaximumHitPoints),
            HitPointFraction = 0,
            ActionPoints = Math.Min(before.ActionPoints, derived.MaximumActionPoints),
        });
        if (before.Level != level) LevelChanged?.Invoke(before.Level, level);
    }

    private GameplayVitals DerivedAt(int level, int points) => _actorValues is { } values ? GameplayVitals.Derive(Whole(16, _baseHealth), level,
        values.ReadPermanent(7), values.ReadBoundedCurrent(10), _healthEndurance, _healthLevel,
        Whole(12, _apBase), _apAgility, points, _xpBase, _xpBump) :
        Derive(_lastSpecial ?? throw new InvalidOperationException("Player SPECIAL is absent."), level, points);

    // The caller owns the qualified level-induced healing/AP effects. Source
    // maximums are derived here; no default heal or discarded earned XP is used.
    internal void AdvanceLevel(int level,
        Func<GameplayVitals, GameplayVitals, GameplayVitals> applyLevelEffects)
    {
        ArgumentNullException.ThrowIfNull(applyLevelEffects);
        if (_advancing) throw new InvalidOperationException("Player level advancement is already publishing.");
        var before = State;
        var cap = FalloutPlayerLevelCap.Read(_records);
        if (cap is < 1 or > ushort.MaxValue || level != checked(before.Level + 1) || level > cap ||
            before.ExperiencePoints < ExperienceThreshold(level))
            throw new InvalidOperationException("Player level advancement has no earned single-level transition.");
        var derived = DerivedAt(level, before.ExperiencePoints);
        _advancing = true;
        try
        {
            var changed = applyLevelEffects(before, derived);
            if (changed.Level != level || changed.ExperiencePoints != before.ExperiencePoints ||
                changed.NextLevelExperiencePoints != ExperienceThreshold(checked(level + 1)) ||
                changed.MaximumHitPoints != derived.MaximumHitPoints || changed.MaximumActionPoints != derived.MaximumActionPoints)
                throw new InvalidDataException("Player level effects changed source maximums, level or earned XP.");
            Publish(changed);
            LevelChanged?.Invoke(before.Level, level);
        }
        finally { _advancing = false; }
    }

    internal int ExperienceThreshold(int level)
    {
        if (level <= 1) return 0;
        var value = (level - 1) * ((level - 2) * _xpBump / 2 + _xpBase);
        if (!double.IsFinite(value) || value < 0 || value > int.MaxValue || value != Math.Truncate(value))
            throw new NotSupportedException("Source XP threshold exceeds admitted integral player storage.");
        return (int)value;
    }

    internal FalloutPlayerVitals(FalloutPluginStack records, FalloutFormKey player, FalloutNativeSpecialState special,
        GameplayVitals? restore = null) : this(records, player)
    {
        _lastSpecial = special;
        _state = restore ?? Derive(special, _initialLevel, 0);
        _state.Validate();
    }

    private FalloutPlayerVitals(FalloutPluginStack records, FalloutFormKey player)
    {
        _records = records;
        var fields = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(player), 2).ReadSubrecords().ToArray();
        var data = fields.Single(field => field.Signature == "DATA").Data;
        var actor = fields.Single(field => field.Signature == "ACBS").Data;
        if (data.Length != 11 || actor.Length != 24) throw new NotSupportedException("Player base-stat layout is unbound.");
        _baseHealth = BinaryPrimitives.ReadInt32LittleEndian(data.Span);
        _initialLevel = FalloutActorLevel.Resolve(actor.Span, null);
        _healthEndurance = FalloutGameSettingFloats.ReadRetained(records, "fAVDHealthEnduranceMult", nameof(FalloutPlayerVitals));
        _healthLevel = FalloutGameSettingFloats.ReadRetained(records, "fAVDHealthLevelMult", nameof(FalloutPlayerVitals));
        _apBase = FalloutGameSettingFloats.ReadRetained(records, "fAVDActionPointsBase", nameof(FalloutPlayerVitals));
        _apAgility = FalloutGameSettingFloats.ReadRetained(records, "fAVDActionPointsMult", nameof(FalloutPlayerVitals));
        _xpBase = FalloutGameSettingIntegers.ReadRetained(records, "iXPBase", nameof(FalloutPlayerVitals));
        _xpBump = FalloutGameSettingIntegers.ReadRetained(records, "iXPBumpBase", nameof(FalloutPlayerVitals));
    }

    internal static FalloutPlayerVitals FromActorValues(FalloutPluginStack records, FalloutPlayerActorValues actorValues,
        GameplayVitals? restore = null) => new(records, actorValues, restore);

    private FalloutPlayerVitals(FalloutPluginStack records, FalloutPlayerActorValues actorValues,
        GameplayVitals? restore) : this(records, actorValues.Source.Player)
    {
        var source = FalloutPlayerActorValueSource.Read(records);
        if (source.PlayerSha256 != actorValues.Source.PlayerSha256 || source.StatsSha256 != actorValues.Source.StatsSha256)
            throw new InvalidDataException("Player vitals and actor values have different sources.");
        _actorValues = actorValues;
        // The Endurance/level formula is a contribution to the authored base
        // health, not its replacement. HP uses permanent Endurance; AP uses
        // bounded current Agility. Retain the DATA health read by the common
        // constructor, then fold the source Endurance offset into that base.
        _baseHealth += FalloutGameSettingFloats.ReadRetained(records, "fAVDHealthEnduranceOffset", nameof(FalloutPlayerVitals)) * _healthEndurance;
        _state = restore ?? GameplayVitals.Derive(_baseHealth, actorValues.Source.Level, actorValues.ReadPermanent(7),
                actorValues.ReadBoundedCurrent(10), _healthEndurance, _healthLevel, _apBase, _apAgility, 0, _xpBase, _xpBump);
        _state.Validate();
        _ = State;
    }

    private GameplayVitals Derive(FalloutNativeSpecialState special, int level, int experience) => GameplayVitals.Derive(
        _baseHealth, level, special.Endurance, special.Agility, _healthEndurance, _healthLevel,
        _apBase, _apAgility, experience, _xpBase, _xpBump);

    internal void SetSpecial(FalloutNativeSpecialState special)
    {
        if (_actorValues is not null) throw new InvalidOperationException("Player vitals are bound to the shared actor value owner.");
        _lastSpecial = special;
        var derived = Derive(special, State.Level, State.ExperiencePoints);
        SetDerived(derived);
    }

    private void SetDerived(GameplayVitals derived)
    {
        if (_state.MaximumHitPoints == derived.MaximumHitPoints && _state.MaximumActionPoints == derived.MaximumActionPoints) return;
        _state = _state.WithDerivedMaximums(derived);
    }
}
