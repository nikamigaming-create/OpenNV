using System.Buffers.Binary;
using OpenNV.Runtime.Content.Definitions;

namespace OpenNV.Runtime.Content;

/// <summary>
/// What people are good at whose record leaves that to be worked out and whose level goes with the player's: what the record holds is
/// true for one level only. Asked of the original New Vegas at two player levels; Fallout 3's own records hold the same sums, with a
/// whole point of intelligence counting where New Vegas counts half.
/// </summary>
internal static class FalloutActorSkills
{
    internal static readonly IReadOnlyList<(int Value, string Name, string Setting, int Attribute)> NewVegas =
    [
        (32, "Barter", "Barter", 8), (34, "EnergyWeapons", "EnergyWeapons", 6), (35, "Explosives", "Explosives", 6),
        (36, "Lockpick", "Lockpick", 6), (37, "Medicine", "Medicine", 9), (38, "MeleeWeapons", "MeleeWeapons", 5),
        (39, "Repair", "Repair", 9), (40, "Science", "Science", 9), (41, "Guns", "SmallGuns", 10),
        (42, "Sneak", "Sneak", 10), (43, "Speech", "Speech", 8), (44, "Survival", "Survival", 7), (45, "Unarmed", "Unarmed", 7)
    ];

    internal static readonly IReadOnlyList<(int Value, string Name, string Setting, int Attribute)> Fallout3 =
        [.. NewVegas.Where(skill => skill.Value != 44).Select(skill => skill.Value == 41 ? (skill.Value, "SmallGuns", skill.Setting, skill.Attribute) : skill), (33, "BigGuns", "BigGuns", 7)];

    /// <summary>The skill at a level, or nothing where the record's own number stands.</summary>
    internal static float? AtLevel(FalloutPluginStack records, FalloutPluginRecord stats, FalloutPluginRecord traits, int value, int? playerLevel)
    {
        if (stats.Signature != "NPC_" || playerLevel is null) return null;
        var acbs = stats.ReadSubrecords().Single(field => field.Signature == "ACBS").Data.Span;
        if ((BinaryPrimitives.ReadUInt32LittleEndian(acbs) & 0x90) != 0x90) return null;
        var skill = (records.IsStandaloneFallout3 ? Fallout3 : NewVegas).FirstOrDefault(skill => skill.Value == value);
        if (skill.Name is null) return null;
        var data = stats.ReadSubrecords().Single(field => field.Signature == "DATA").Data.Span;
        if (data.Length != 11) throw new InvalidDataException("NPC attribute extent is invalid.");
        float Setting(string name) => FalloutGameSettingFloats.Read(records, name);
        var result = Setting("fAVDSkill" + skill.Setting + "Base") + MathF.Floor(Setting("fAVDSkillPrimaryBonusMult") * data[skill.Attribute - 1]) +
            MathF.Ceiling(Setting("fAVDSkillLuckBonusMult") * data[10]);
        if (Favoured(records, traits).Contains(value))
        {
            // A person has a third of what the player would have to give away at each level put on each of the three things they do.
            var points = 10 + (records.IsStandaloneFallout3 ? data[8] : data[8] / 2);
            result += Setting("fAVDTagSkillBonus") + (FalloutActorLevel.Resolve(acbs, playerLevel) - 1) * points / 3;
        }
        return Math.Min(100, result);
    }

    private static IReadOnlyList<int> Favoured(FalloutPluginStack records, FalloutPluginRecord traits)
    {
        var link = traits.ReadSubrecords().FirstOrDefault(field => field.Signature == "CNAM").Data;
        if (link.Length != 4 || traits.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(link.Span)) is not { } form ||
            !records.TryGetEffective(form, out var kind) || kind.Signature != "CLAS") return [];
        var data = kind.ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data;
        return data.Length < 16 ? [] : [.. Enumerable.Range(0, 4).Select(index => BinaryPrimitives.ReadInt32LittleEndian(data.Span[(index * 4)..]))];
    }
}
