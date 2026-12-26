using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>What a perk can have a say in, by the number that the games give it.</summary>
internal enum FalloutPerkPoint : byte
{
    WeaponDamage = 0, CriticalChance = 1, CriticalDamage = 2, MineChance = 4, LimbDamage = 6, HitChance = 8, Experience = 9, SkillPoints = 10,
    BookPoints = 11, HealingTaken = 12, BuyPrice = 17, IgnoreLockedTerminal = 20, LeftOnTheDead = 21, CarryWeight = 22, AddictionChance = 23, AddictionLength = 24,
    ChemLength = 25, DrunkRadiation = 26, Activate = 27, MysteriousStranger = 28, ParalyzingPalm = 29, HackingSkill = 30, IgnoreRunning = 31, IgnoreBrokenLock = 32,
    ConcentratedFire = 33, Spread = 34, KillActionPoints = 35, EnemyCriticalChance = 36, ReloadSpeed = 37, EquipSpeed = 38, ActionPointRecovery = 39,
    ActionPointCost = 40, MissFortune = 41, RunSpeed = 42, AttackSpeed = 43, RadiationConsumed = 44, Meltdown = 46, SeesHealth = 47, JuryRigging = 48,
    AlwaysFastTravel = 51, KnockdownChance = 52, StrengthNeeded = 53, AimingMoveSpeed = 54, LightItems = 55, ThresholdOfOwner = 56, AmmunitionReturned = 57,
    ThresholdOfTarget = 58, ThrowSpeed = 59, ForwardMove = 61, BackMove = 62, CrouchedMove = 63, CounterMove = 64,
    LeftMove = 65, RightMove = 66, HelperChance = 67, ItemWear = 68, KeenSenses = 69, SpotsFoes = 70, SpotsThings = 71, BlastRadius = 72,
}

/// <summary>
/// The perks of anybody at work: which of them hold now, for a weapon and against somebody, and what they make of a number.
/// A perk's questions are put to its owner, to the weapon or to whoever stands opposite, as its entry point has it.
/// </summary>
internal sealed class FalloutPerkEffects(FalloutPluginStack records, Func<FalloutFormKey, IEnumerable<FalloutPerkEntry>> entries,
    Func<FalloutFormKey, FalloutCondition, float> ask, IFalloutFormLists? lists = null)
{
    private readonly HashSet<(byte Entry, int Function)> _unanswered = [];

    internal float Apply(FalloutPerkPoint point, float value, FalloutFormKey owner, FalloutFormKey? weapon = null, FalloutFormKey? other = null, bool? aboutOther = null)
    {
        foreach (var entry in Holding(point, owner, weapon, other, aboutOther))
            value = entry.Function switch
            {
                1 => entry.Value,
                2 => value + entry.Value,
                3 => value * entry.Value,
                _ => throw new NotSupportedException($"Perk entry {entry.Entry} function {entry.Function} is unbound."),
            };
        return float.IsFinite(value) ? value : throw new InvalidDataException($"Perk entry {point} makes no finite number.");
    }

    internal bool Has(FalloutPerkPoint point, FalloutFormKey owner, FalloutFormKey? weapon = null, FalloutFormKey? other = null) => Apply(point, 0, owner, weapon, other) > 0;

    /// <summary>
    /// The entries that hold now, with their questions already answered. With aboutOther false, those that ask about somebody opposite are left out;
    /// with aboutOther true only those are given, so that a number made in two steps is not changed twice.
    /// </summary>
    internal IReadOnlyList<FalloutPerkEntry> Holding(FalloutPerkPoint point, FalloutFormKey owner, FalloutFormKey? weapon = null, FalloutFormKey? other = null, bool? aboutOther = null)
    {
        List<FalloutPerkEntry>? result = null;
        foreach (var entry in entries(owner))
        {
            if (entry.Entry != (byte)point) continue;
            var groups = entry.ConditionGroups ?? new Dictionary<byte, IReadOnlyList<FalloutCondition>> { [0] = entry.Conditions };
            var asksOther = groups.Any(group => group.Value.Count != 0 && Side(point, group.Key) == 2);
            if (aboutOther is { } wanted && asksOther != wanted || !Holds(point, groups, owner, weapon, other)) continue;
            (result ??= []).Add(entry with { Conditions = [], ConditionGroups = null });
        }
        return result is null ? [] : result.Count == 1 ? result : [.. result.OrderBy(entry => entry.Priority)];
    }

    private bool Holds(FalloutPerkPoint point, IReadOnlyDictionary<byte, IReadOnlyList<FalloutCondition>> groups, FalloutFormKey owner, FalloutFormKey? weapon, FalloutFormKey? other)
    {
        foreach (var (tab, conditions) in groups)
        {
            if (conditions.Count == 0) continue;
            var side = Side(point, tab);
            if (side == 1 && weapon is null || side == 2 && other is null) return false;
            try
            {
                if (!FalloutCondition.AllPass(conditions, condition => side == 1 ? OfWeapon(owner, weapon!.Value, condition) : ask(side == 0 ? owner : other!.Value, condition), evaluateRunOn: true)) return false;
            }
            catch (NotSupportedException error)
            {
                // What cannot be asked does not hold; it is said once and nobody's shot is lost for it.
                if (_unanswered.Add(((byte)point, conditions[0].Function))) Console.WriteLine($"OPENNV_PERK_UNBOUND entry={(byte)point} tab={tab} reason={error.Message}");
                return false;
            }
        }
        return true;
    }

    // 0 whoever has the perk, 1 a weapon or thing, 2 whoever stands opposite.
    private static int Side(FalloutPerkPoint point, byte tab) => tab == 0 ? 0 : (byte)point switch
    {
        // Entries about being hit: first who hits, then with what.
        6 or 36 or 56 => tab == 1 ? 2 : 1,
        4 or 14 or 15 or 16 or 17 or 21 or 27 or 52 => 2,
        _ => tab,
    };

    private float OfWeapon(FalloutFormKey owner, FalloutFormKey weapon, FalloutCondition condition)
    {
        if (condition.RunOn != 0) throw new NotSupportedException("Weapon perk question is put to somebody else.");
        var source = records.GetEffective(weapon);
        return condition.Function switch
        {
            72 => weapon == condition.FormArgument1 ? 1 : 0,
            108 => source.Signature == "WEAP" ? FalloutWeaponPresentation.ReadScriptAnimationType(source) : 0,
            109 => source.Signature == "WEAP" ? BinaryPrimitives.ReadInt32LittleEndian(source.ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span[104..]) : -1,
            224 or 235 or 408 => ask(owner, condition),
            372 => FalloutFormList.Entries(records, condition.FormArgument1, lists).Any(entry => entry == weapon) ? 1 : 0,
            _ => FalloutPlatformConditions.Evaluate(condition) ?? throw new NotSupportedException($"Weapon perk question {condition.Function} is unbound."),
        };
    }
}
