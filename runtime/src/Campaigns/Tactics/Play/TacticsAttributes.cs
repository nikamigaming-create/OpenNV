using System.Buffers.Binary;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

internal enum TacticsStat { Strength, Perception, Endurance, Charisma, Intelligence, Agility, Luck }

/// <summary>In the order in which the game keeps them.</summary>
internal enum TacticsSkill
{
    SmallGuns, BigGuns, EnergyWeapons, Unarmed, MeleeWeapons, Throwing, FirstAid, Doctor, Sneak,
    Lockpick, Steal, Traps, Science, Repair, Pilot, Barter, Gambling, Outdoorsman,
}

/// <summary>What a blow does harm with.</summary>
internal enum TacticsHarm { Normal, Energy, Fire, Gas, Explode, Electrical }

/// <summary>
/// The numbers of a person, or what a piece of armour or a chem adds to them. The names and places of these numbers follow from entities
/// that the install holds twice, once written out by name and once packed.
/// </summary>
internal sealed class TacticsAttributes
{
    // Where each group begins among the packed numbers.
    private const int MaxHitPoints = 18, MaxActionPoints = 20, ArmorClass = 23, Threshold = 26, Resist = 32, Skills = 44;
    // The tagged skills follow the skills, one byte each.
    private const int Tags = 62 * sizeof(int);
    private const string Label = "<attribs>";

    private readonly byte[] _packed;

    private TacticsAttributes(byte[] packed) => _packed = packed;

    internal static TacticsAttributes None { get; } = new([]);

    internal int Special(TacticsStat stat) => At((int)stat);
    internal int ExtraHitPoints => At(MaxHitPoints);
    internal int ExtraActionPoints => At(MaxActionPoints);
    internal int ExtraArmorClass => At(ArmorClass);
    internal int ThresholdAgainst(TacticsHarm harm) => At(Threshold + (int)harm);
    internal int ResistAgainst(TacticsHarm harm) => At(Resist + (int)harm);
    internal int Learned(TacticsSkill skill) => At(Skills + (int)skill);
    internal bool IsTagged(TacticsSkill skill) => Tags + (int)skill < _packed.Length && _packed[Tags + (int)skill] != 0;

    /// <summary>Somebody who has only these seven numbers and has learned nothing.</summary>
    internal static TacticsAttributes Of(int strength, int perception, int endurance, int charisma, int intelligence, int agility, int luck)
    {
        int[] special = [strength, perception, endurance, charisma, intelligence, agility, luck];
        return new(System.Runtime.InteropServices.MemoryMarshal.AsBytes(special.AsSpan()).ToArray());
    }

    /// <summary>Reads one of the lists of numbers an entity has. An entity without the list has nothing in it.</summary>
    internal static TacticsAttributes Read(IReadOnlyDictionary<string, byte[]> values, string name)
    {
        if (!values.Inner(name).TryGetValue("esbin", out var bytes) || bytes.Length <= sizeof(int)) return None;
        var reader = new TacticsReader(bytes, name);
        // Its length, which is also known from the value itself.
        reader.Int();
        if (reader.Part(Label) != 3) throw reader.Wrong("the numbers have an unknown version");
        return new(reader.Take(reader.Left).ToArray());
    }

    private int At(int number) =>
        (number + 1) * sizeof(int) <= _packed.Length ? BinaryPrimitives.ReadInt32LittleEndian(_packed.AsSpan(number * sizeof(int))) : 0;
}
