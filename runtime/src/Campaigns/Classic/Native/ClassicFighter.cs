using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One way to use a hand: a bare fist, or either mode of the weapon in it.</summary>
internal sealed record ClassicAttackOption(ClassicInventoryEntry? Item, bool Secondary, int Type, int Range, int Cost, int Burst,
    int Minimum, int Maximum, int DamageType, int Skill)
{
    internal const int Punch = 1, Kick = 2, Swing = 3, Thrust = 4, Throw = 5, Single = 6, BurstFire = 7, Flame = 8;
    internal int Animation => Type switch { Kick => 17, Swing => 42, Thrust => 41, Throw => 18, Single => 45, BurstFire => 46, Flame => 47, _ => 16 };
    internal bool Melee => Type is >= Punch and <= Thrust;
    internal bool Loaded => Item is null || Item.Definition.Weapon!.Capacity <= 0 || Rounds > 0;
    internal int Rounds => Item?.Object.InstanceValues.Count == 2 ? Item.Object.InstanceValues[0] : 0;
    internal int Perk => Item?.Definition.Weapon?.Perk ?? -1;
    /// <summary>Hexes around the impact that share the damage.</summary>
    internal int Blast => Type == Single && DamageType == 6 ? 3 : Type == Throw && DamageType is 3 or 5 or 6 && Type == Throw ? 2 : 0;
}

/// <summary>Combat values of the player or a resident at this moment.</summary>
internal sealed class ClassicFighter
{
    internal const int Player = int.MaxValue;
    private readonly ClassicPlayerSession _player;
    private readonly byte[]? _prototype;
    private readonly Dictionary<(int, int), int>? _stats;
    private int[]? _skills;

    internal ClassicFighter(ClassicPlayerSession player, int handle)
    {
        _player = player;
        Handle = handle;
        if (handle == Player)
        {
            _stats = player.ScriptStats();
            return;
        }
        Source = player.Level.Objects.TopLevelObjects.SingleOrDefault(row => row.Serial == handle - 1 && row.Prototype.ObjectType == 1)
            ?? throw new InvalidDataException("A fighter is not on this map.");
        _prototype = player.Catalog.Read(Source.Prototype.LogicalPath!, out _);
        if (_prototype.Length is not (412 or 416)) throw new InvalidDataException("A creature prototype has an unknown size.");
    }

    internal int Handle { get; }
    internal Fallout1NativeMapObject? Source { get; }
    internal bool IsPlayer => Handle == Player;
    private int Word(int offset) => BinaryPrimitives.ReadInt32BigEndian(_prototype.AsSpan(offset));
    internal int Stat(int index) => _stats is { } mine ? mine[(Player, index)] : checked(Word(48 + index * 4) + Word(188 + index * 4) + Worn(index));
    private int Worn(int stat) => stat is 9 or >= 17 and < 31 && _player.Inventory.ResidentArmor(Handle - 1) is { } armor
        ? stat == 9 ? armor.ArmorClass : stat < 24 ? armor.Threshold[stat - 17] : armor.Resistance[stat - 24] : 0;
    internal int Skill(int index) => (_skills ??= (IsPlayer ? _player.EffectiveSkills() : _player.ResidentSkills(_prototype!))
        ?? throw new NotSupportedException("Skill rules for this campaign are unavailable."))[index];
    internal int Perk(int id) => IsPlayer ? _player.Progress.Perks.GetValueOrDefault(id) : 0;
    internal bool Trait(int id) => IsPlayer && _player.Choice.Character.Traits.Contains(id);
    internal uint Flags => IsPlayer ? 0 : unchecked((uint)Word(44));
    internal int Experience => IsPlayer ? 0 : Word(404);
    internal int? BodyType => IsPlayer ? null : Word(408);
    private int NaturalDamage => _prototype is { Length: 416 } ? Word(412) : 0;
    internal int Tile => IsPlayer ? _player.Tile : _player.ActorMotion.CurrentTile(Source!);
    internal int Breadth => IsPlayer ? 0 : ClassicActorMotion.Breadth(Source!);
    /// <summary>How far this fighter would be from another at a hex, counted between the nearest hexes the two take up.</summary>
    internal int Apart(ClassicFighter other, int? from = null) => Math.Max(0, ClassicHexGrid.Distance(from ?? Tile, other.Tile) - Breadth - other.Breadth);
    internal int Elevation => IsPlayer ? _player.Elevation : Source!.Elevation;
    internal int Rotation => IsPlayer ? _player.Rotation : _player.ActorMotion.Rotation(_player.MapPath, Source!);
    internal int HitPoints => IsPlayer ? _player.HitPoints : _player.Combat.ActorHitPoints(Handle - 1) ?? ClassicCritterInstance.Read(Source!).HitPoints;
    internal int Results => IsPlayer ? _player.Combat.PlayerResults
        : (_player.Combat.ActorResults(Handle - 1) ?? ClassicCritterInstance.Read(Source!).Results) | _player.Combat.Injuries(_player.MapPath, Handle - 1);
    internal bool Living => HitPoints > 0 && (Results & ClassicHitFlags.Dead) == 0 && (IsPlayer || (Source!.Flags & 1) == 0 && ((Source.Fid >> 16) & 0xff) is not (>= 20 and < 64));
    internal bool Conscious => Living && (Results & ClassicHitFlags.KnockedOut) == 0;
    internal int Team => IsPlayer ? 0 : _player.Actors.Trait(_player.MapPath, Handle - 1, 6, ClassicCritterInstance.Read(Source!).Team);
    internal int AiPacket => _player.Actors.Trait(_player.MapPath, Handle - 1, 5, ClassicCritterInstance.Read(Source!).AiPacket);
    internal string Name => IsPlayer ? "You" : _player.Inventory.HostName(Handle - 1);
    internal IReadOnlyList<ClassicInventoryEntry> Carried => IsPlayer ? _player.Inventory.Carried
        : _player.Inventory.At(ClassicItemLocation.Container(_player.MapPath, Handle - 1));
    internal ClassicInventoryEntry? Held => IsPlayer ? _player.Inventory.Held : _player.Inventory.ResidentHeld(Handle - 1);

    internal IEnumerable<ClassicAttackOption> Options(ClassicInventoryEntry? item)
    {
        var results = Results;
        var arms = ((results & ClassicHitFlags.LeftArm) != 0 ? 1 : 0) + ((results & ClassicHitFlags.RightArm) != 0 ? 1 : 0);
        var melee = Stat(11);
        if (item?.Definition.Weapon is not { } weapon)
        {
            var reach = (Flags & 0x2000) != 0 ? 2 : 1;
            var cost = Math.Max(1, 3 - (Perk(1) > 0 ? 1 : 0));
            yield return new(null, false, ClassicAttackOption.Punch, reach, cost, 0, 1, melee + 2, NaturalDamage, 3);
            if ((results & (ClassicHitFlags.LeftLeg | ClassicHitFlags.RightLeg)) == 0)
                yield return new(null, true, ClassicAttackOption.Kick, reach, cost, 0, 1, melee + 2, NaturalDamage, 3);
            yield break;
        }
        if (arms == 2 || arms == 1 && item.Definition.TwoHanded) yield break;
        for (var mode = 0; mode < 2; mode++)
        {
            var type = item.Definition.AttackType(mode);
            if (type is 0 or > ClassicAttackOption.Flame) continue;
            var close = type <= ClassicAttackOption.Thrust;
            var range = mode == 0 ? weapon.PrimaryRange : weapon.SecondaryRange;
            if (type == ClassicAttackOption.Throw) range = Math.Min(range, 3 * Math.Min(10, Stat(0) + 2 * Perk(35)));
            var cost = mode == 0 ? weapon.PrimaryAp : weapon.SecondaryAp;
            if (close ? Perk(1) > 0 : Perk(5) > 0) cost--;
            if (!close && Trait(7)) cost--;
            yield return new(item, mode == 1, type, Math.Max(1, range), Math.Max(1, cost), type == ClassicAttackOption.BurstFire ? weapon.BurstRounds : 0,
                weapon.MinimumDamage, weapon.MaximumDamage + (close ? melee : 0), weapon.DamageType, item.Definition.AttackSkill(type));
        }
    }
}

/// <summary>Draws from the campaign's one random stream and publishes the draws together.</summary>
internal sealed class ClassicDice(ClassicPlayerSession player)
{
    private readonly ClassicRetailRandomContract _contract = player.RandomContract ?? throw new NotSupportedException("The campaign has no random number rules.");
    private ClassicRetailRandomLifecycleState _state = player.CampaignRandom ?? throw new NotSupportedException("The campaign has no random number stream.");

    internal int Roll(int minimum, int maximum, string purpose)
    {
        if (maximum <= minimum) return minimum;
        var drawn = ClassicRetailRandom.Next(_state.RandomState, minimum, maximum, _contract);
        _state = _state with { RandomState = drawn.State, Events = [.. _state.Events, new("combat-" + purpose, player.MapPath, minimum, maximum, drawn.Value)] };
        return drawn.Value;
    }

    internal void Commit() => player.CommitRandom(_state);
}
