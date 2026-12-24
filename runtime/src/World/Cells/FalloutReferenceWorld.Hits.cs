using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Cells;

/// <summary>What a blow or shot comes to once it is known who gives it, with what and to whom.</summary>
internal readonly record struct FalloutStrike(float Amount, float LimbMultiplier, float ThresholdPassed, bool Critical, bool Unseen, bool KnocksDown, IReadOnlyList<(FalloutFormKey Spell, bool OnlyWhenKilled)> Effects);

/// <summary>A blow that has landed on somebody, and what it did.</summary>
internal sealed record FalloutBlow(FalloutFormKey Victim, FalloutFormKey Attacker, FalloutFormKey? Weapon, int Limb, float Damage,
    bool Critical, bool KnockedDown, bool Crippled, bool Died, bool Blast, bool Unprovoked);

/// <summary>What a weapon does when it hits badly: how much more, how often, and what else.</summary>
internal sealed record FalloutWeaponCritical(int Damage, float Multiplier, bool OnlyWhenKilled, FalloutFormKey? Effect, bool Melee)
{
    internal static FalloutWeaponCritical? Read(FalloutPluginRecord weapon)
    {
        var fields = weapon.ReadSubrecords().ToArray();
        var data = fields.SingleOrDefault(field => field.Signature == "CRDT").Data.Span;
        if (data.IsEmpty) return null;
        if (data.Length != 16) throw new NotSupportedException($"Weapon critical extent {data.Length} is unbound.");
        var stats = fields.Single(field => field.Signature == "DNAM").Data.Span;
        var often = BinaryPrimitives.ReadSingleLittleEndian(data[4..]);
        // A weapon that keeps firing has its chance spread over the shots of a second.
        var rate = BinaryPrimitives.ReadSingleLittleEndian(stats[64..]) * BinaryPrimitives.ReadSingleLittleEndian(stats[60..]);
        if ((stats[12] & 2) != 0 && rate > 1) often /= rate;
        if (!float.IsFinite(often) || often < 0) throw new InvalidDataException("Weapon critical multiplier is invalid.");
        return new(BinaryPrimitives.ReadUInt16LittleEndian(data), often, (data[8] & 1) != 0,
            weapon.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data[12..])), BinaryPrimitives.ReadUInt32LittleEndian(stats) <= 2);
    }
}

internal sealed partial class FalloutReferenceWorld
{
    private readonly Dictionary<FalloutFormKey, FalloutWeaponCritical?> _criticals = [];
    private FalloutPerkEffects? _perkEffects;

    /// <summary>The perks that the player has, from whoever keeps them.</summary>
    internal Func<IReadOnlyList<FalloutPerkEntry>>? PlayerPerkEntries { get; set; }
    /// <summary>One of the player's values as it is now.</summary>
    internal Func<int, float>? PlayerValue { get; set; }
    internal Func<bool>? PlayerSneaking { get; set; }
    /// <summary>Gives somebody what comes with a bad hit.</summary>
    internal Action<FalloutFormKey, FalloutFormKey, FalloutFormKey>? ReceiveSpell { get; set; }
    /// <summary>Tells the player of a hit out of the ordinary.</summary>
    internal Action<string>? SayOfHit { get; set; }

    /// <summary>Told of every blow that lands on somebody.</summary>
    internal Action<FalloutBlow>? Struck { get; set; }
    /// <summary>Has somebody say something about an occasion: who, which occasion, to whom, and how much it matters. False when they say nothing.</summary>
    internal Func<FalloutFormKey, string, FalloutFormKey?, int, bool>? Shout { get; set; }
    /// <summary>Told when somebody is killed other than by a blow, and by whom.</summary>
    internal Action<FalloutFormKey, FalloutFormKey?>? Slain { get; set; }
    /// <summary>Counts one of the deeds that the player looks back on.</summary>
    internal Action<string, int>? Tally { get; set; }

    /// <summary>Told when an aimed shot of the player's kills.</summary>
    internal Action? KilledByAim { get; set; }

    /// <summary>A number from nothing to one that says whether a hit is a bad one.</summary>
    internal Func<float> HitRoll { get; set; } = Random.Shared.NextSingle;

    internal FalloutPerkEffects Perks => _perkEffects ??= new(records, who => who == _enginePlayer ? PlayerPerkEntries?.Invoke() ?? [.. PerkEntries(who)] : PerkEntries(who),
        (who, condition) => (ActorEffectCondition ?? throw new NotSupportedException("Perk questions have nobody to answer them."))(who, condition), FormLists);

    internal FalloutStrike Strike(FalloutWeaponDamage damage, FalloutFormKey attacker, FalloutFormKey target, FalloutFormKey? weapon, bool explosion, bool unaware)
    {
        var amount = weapon is null ? damage.Amount : Perks.Apply(FalloutPerkPoint.WeaponDamage, damage.Amount, attacker, weapon, target, aboutOther: true);
        var limb = Perks.Apply(FalloutPerkPoint.LimbDamage, damage.LimbMultiplier, target, weapon, attacker);
        var passed = weapon is null ? 0 : Perks.Apply(FalloutPerkPoint.ThresholdOfTarget, 0, attacker, weapon, target);
        FalloutWeaponCritical? critical = null;
        if (weapon is { } held && !explosion && !_criticals.TryGetValue(held, out critical)) _criticals.Add(held, critical = FalloutWeaponCritical.Read(records.GetEffective(held)));
        if (weapon is null && !explosion) critical = ClawCritical(attacker);
        var player = attacker == _enginePlayer;
        var effects = new List<(FalloutFormKey, bool)>();
        var falls = !explosion && HitRoll() < Perks.Apply(FalloutPerkPoint.KnockdownChance, 0, attacker, weapon, target);
        // An aimed bare fist can leave somebody unable to move.
        if (!explosion && player && damage.Aimed && UsesFists(weapon) && Perks.Has(FalloutPerkPoint.ParalyzingPalm, attacker) &&
            HitRoll() < records.NumericSettings.Float("fVATSParalyzePalmChance") && DefaultObject(5) is { } palm) { effects.Add((palm, false)); Tally?.Invoke("Paralyzing Punches", 1); }
        if (explosion || critical is null) return new(amount, limb, passed, false, false, falls, effects);
        var unseen = player && unaware && PlayerSneaking?.Invoke() == true;
        var chance = Perks.Apply(FalloutPerkPoint.CriticalChance, player ? PlayerValue?.Invoke(14) ?? 0 : ActorCriticalChance(attacker), attacker, weapon, target) * critical.Multiplier;
        if (player && damage.Aimed) chance += records.NumericSettings.Float("fVATSCriticalChanceBonus");
        chance = Perks.Apply(FalloutPerkPoint.EnemyCriticalChance, chance, target, weapon, attacker);
        // What can never hit badly does not from hiding either. Every pellet that does brings the whole of it, and ammunition that hits harder makes more of it too.
        var badly = critical.Multiplier > 0 && (unseen || HitRoll() * 100 < chance);
        // Hiding multiplies what the weapon does; what a bad hit does more comes on top of that.
        if (unseen) amount *= records.NumericSettings.Float(critical.Melee ? "fCombatDamageBonusMeleeSneakingMult" : "fCombatDamageBonusSneakingMult");
        if (badly) amount += Perks.Apply(FalloutPerkPoint.CriticalDamage, critical.Damage, attacker, weapon, target) * FalloutAmmoEffect.DamageScale(damage.AmmoEffects);
        if (badly && player)
            SayOfHit?.Invoke($"{FalloutGameSettingStrings.Read(records, unseen ? "sSneakAttackCriticalStrike" : "sCriticalStrike")} {ActorDisplayName(target)}");
        if (badly && critical.Effect is { } worse) effects.Add((worse, critical.OnlyWhenKilled));
        return new(Math.Max(0, amount), Math.Max(0, limb), Math.Max(0, passed), badly, unseen, falls, effects);
    }

    // A beast's own claws and teeth hit badly for twice what they do anyway.
    private FalloutWeaponCritical? ClawCritical(FalloutFormKey attacker)
    {
        if (attacker == _enginePlayer || !_instances.TryGetValue(attacker, out var actor)) return null;
        var source = records.GetEffective(actor.Base);
        if (source.Signature != "CREA") return null;
        var data = FalloutActorTemplateOwner.Resolve(records, source, 2, actor.Templates).ReadSubrecords().Single(field => field.Signature == "DATA").Data;
        if (data.Length != 17) throw new InvalidDataException("Creature attack stat extent is invalid.");
        return new(2 * Math.Max((short)0, BinaryPrimitives.ReadInt16LittleEndian(data.Span[8..])), 1, false, null, true);
    }

    private readonly Dictionary<FalloutFormKey, int?> _resistedBy = [];

    /// <summary>What is left of a direct hit once whoever suffers it has withstood fire, cold, poison or whatever else the weapon does it with.</summary>
    internal float Withstood(float damage, FalloutFormKey target, FalloutFormKey? weapon, int level, FalloutGlobalState? globals)
    {
        if (weapon is not { } held || damage <= 0) return damage;
        if (!_resistedBy.TryGetValue(held, out var value)) _resistedBy.Add(held, value = FalloutHitRules.ResistedBy(records.GetEffective(held)));
        if (value is not { } against) return damage;
        return FalloutHitRules.Resisted(damage, target == _enginePlayer ? PlayerValue?.Invoke(against) ?? 0 : ActorResistance(target, against, level, globals));
    }

    /// <summary>What reaches the body of a blow that armour has let through: what is not withstood, more or less of it by how hard the game was asked to be.</summary>
    internal float Arrives(float damage, FalloutFormKey? attacker, FalloutFormKey target, FalloutFormKey? weapon, bool blast, int level, FalloutGlobalState? globals) =>
        (blast ? damage : Withstood(damage, target, weapon, level, globals)) * records.Difficulty.Share(attacker == _enginePlayer, target == _enginePlayer);

    /// <summary>What somebody other than the player has to strike with: what strength gives (17), what fists do (56) and how whole the weapon arm is (28).</summary>
    internal float StrikingValue(FalloutFormKey reference, int value)
    {
        if (value == FalloutHitRules.WeaponArm) return BodyParts(reference).LimbCondition(value, Math.Max(1, Health(reference).Base), Actor(reference).Injury?.LimbDamage);
        var settings = records.NumericSettings;
        var made = value switch
        {
            17 => settings.Float("fAVDMeleeDamageStrengthOffset") + ActorValue(reference, "strength") * settings.Float("fAVDMeleeDamageStrengthMult"),
            56 => settings.Float("fAVDUnarmedDamageBase") + ActorValue(reference, "unarmed") * settings.Float("fAVDUnarmedDamageMult"),
            _ => throw new NotSupportedException($"Actor value {value} is nothing to strike with."),
        };
        foreach (var effect in PerkModifiers(reference).Where(effect => effect.ActorValue == value))
            if (effect.Conditions.Count == 0 || ActorEffectCondition is { } ask && FalloutCondition.AllPass(effect.Conditions, condition => ask(reference, condition), evaluateRunOn: true)) made += effect.Amount;
        return Math.Max(0, made + ActorTimed(reference, value));
    }

    private const int UnarmedSkill = 45, EnergySkill = 34;
    private int WeaponSkill(FalloutFormKey weapon) => BinaryPrimitives.ReadInt32LittleEndian(records.GetEffective(weapon).ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span[104..]);
    private bool UsesFists(FalloutFormKey? weapon) => weapon is null || WeaponSkill(weapon.Value) == UnarmedSkill;

    /// <summary>One of the things that the games name for their own use, by its place in the list.</summary>
    internal FalloutFormKey? DefaultObject(int index)
    {
        var source = records.EffectiveRecords("DOBJ").FirstOrDefault();
        var data = source?.ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data ?? default;
        return source is null || data.Length < (index + 1) * 4 ? null : source.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data.Span[(index * 4)..]));
    }

    /// <summary>Keeps what somebody died of: 0 a blast, 1 a shot, 2 a blow with something, 3 bare hands.</summary>
    internal void KeepCause(FalloutFormKey dead, FalloutFormKey? weapon, bool blast)
    {
        var kind = weapon is { } held && records.GetEffective(held) is { Signature: "WEAP" } source
            ? BinaryPrimitives.ReadUInt32LittleEndian(source.ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span) : 0;
        SetScriptFact(FalloutScriptFactKind.DeathCause, dead, blast ? 0 : kind switch { 0 => 3, 1 or 2 => 2, _ => 1 });
    }

    /// <summary>Whoever is killed with an energy weapon by somebody who knows how bursts there and then.</summary>
    internal void Killed(FalloutFormKey attacker, FalloutFormKey dead, FalloutFormKey? weapon)
    {
        if (weapon is not { } held || records.GetEffective(held).Signature != "WEAP" || WeaponSkill(held) != EnergySkill || !Perks.Has(FalloutPerkPoint.Meltdown, attacker) ||
            DefaultObject(24) is not { } blast) return;
        _ = TransientExplosions.Function(() => dead).InvokeValue([new(FalloutScriptValue.Form(records.RuntimeFormId(blast)))]);
    }

    // As with the player: what luck brings, and whatever works on it.
    private float ActorCriticalChance(FalloutFormKey actor) => records.NumericSettings.Float("fAVDCritLuckBase") +
        ActorValue(actor, "luck", FalloutActorValueRead.Current) * records.NumericSettings.Float("fAVDCritLuckMult") +
        PerkModifiers(actor).Where(effect => effect.ActorValue == 14 && effect.Conditions.Count == 0).Sum(effect => effect.Amount) + ActorTimed(actor, 14);

    /// <summary>What somebody's armour and body stop of a blow, once the perks of both have had their say.</summary>
    internal FalloutActorDefense Against(FalloutActorDefense defense, FalloutStrike strike, FalloutFormKey target, FalloutFormKey attacker, FalloutFormKey? weapon) =>
        records.IsStandaloneFallout3 ? defense : defense with
        { Threshold = Math.Max(0, Perks.Apply(FalloutPerkPoint.ThresholdOfOwner, defense.Threshold, target, weapon, attacker) - strike.ThresholdPassed) };
}
