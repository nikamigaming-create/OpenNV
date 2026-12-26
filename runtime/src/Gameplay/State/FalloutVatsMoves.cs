using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>A special blow that can be queued instead of the ordinary one: its movement, its cost and what it does.</summary>
internal sealed record FalloutVatsMove(string Name, string Group, float Cost, float Share, FalloutVatsAction Action, bool Fells = false, double Dazes = 0, FalloutFormKey? Effect = null);

/// <summary>
/// Which special blows somebody can make with what they hold. New Vegas writes the move of a weapon into its record; bare fists
/// have those that skill brings and those that people teach. Fallout 3 has none.
/// </summary>
internal static class FalloutVatsMoves
{
    /// <summary>What a taught move does; the same as when it is made outside of aiming.</summary>
    internal readonly record struct Taught(FalloutPerkPoint Point, string Group, float Share, bool Fells, double Dazes);

    internal static IReadOnlyList<FalloutVatsMove> Of(FalloutPluginStack records, FalloutFormKey weapon, bool fists, float skill, float ordinaryCost, bool modified, bool lying,
        IReadOnlyList<Taught> taught)
    {
        if (records.IsStandaloneFallout3) return [];
        var moves = new List<FalloutVatsMove>();
        float Setting(string name) => records.NumericSettings.Float(name);
        if (fists)
        {
            if (lying) moves.Add(new(FalloutGameSettingStrings.Read(records, "sVatsUnarmedAttackGround"), "attackpower", ordinaryCost, Setting("fGroundAttackVatsMultiplier"), FalloutVatsAction.SpecialUnarmed));
            if (skill >= Setting("fUpperCutThreshold")) moves.Add(new(FalloutGameSettingStrings.Read(records, "sVatsUnarmedAttack1"), "attackforwardpower", Setting("fUpperCutAPCost"), Setting("fUpperCutVatsMultiplier"), FalloutVatsAction.SpecialUnarmed));
            if (skill >= Setting("fCrossThreshold")) moves.Add(new(FalloutGameSettingStrings.Read(records, "sVatsUnarmedAttack2"), "attackrightpower", Setting("fCrossAPCost"), Setting("fCrossVatsMultiplier"), FalloutVatsAction.SpecialUnarmed));
            foreach (var move in taught)
                moves.Add(new(NameOf(records, move.Point), move.Group, ordinaryCost * Setting("fActionPointsPowerAttackMult"), move.Share, FalloutVatsAction.SpecialUnarmed, move.Fells, move.Dazes));
        }
        var source = records.GetEffective(weapon);
        var fields = source.ReadSubrecords().ToArray();
        var own = fields.FirstOrDefault(field => field.Signature == "VATS").Data.Span;
        var name = fields.FirstOrDefault(field => field.Signature == "VANM").Data.Span;
        if (own.Length < 18 || name.Length < 2) return moves;
        var needed = BinaryPrimitives.ReadSingleLittleEndian(own[4..]);
        var share = BinaryPrimitives.ReadSingleLittleEndian(own[8..]);
        var cost = BinaryPrimitives.ReadSingleLittleEndian(own[12..]);
        if (!float.IsFinite(needed) || !float.IsFinite(share) || !float.IsFinite(cost) || share < 0 || cost < 0) throw new InvalidDataException($"{weapon} has an invalid special attack.");
        if (skill < needed || own[17] != 0 && !modified) return moves;
        var data = fields.Single(field => field.Signature == "DNAM").Data.Span;
        var animation = data.Length >= 168 ? BinaryPrimitives.ReadUInt32LittleEndian(data[164..]) : 255;
        moves.Add(new(FalloutDialogueTopic.Text(name), animation is >= 97 and <= 101 ? $"attackcustom{animation - 96}power" : "attackpower", cost, share, FalloutVatsAction.SpecialWeapon,
            Effect: source.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(own))));
        return moves;
    }

    /// <summary>A taught move is called what the perk is called that teaches it.</summary>
    private static string NameOf(FalloutPluginStack records, FalloutPerkPoint point)
    {
        foreach (var perk in records.EffectiveRecords("PERK"))
        {
            var fields = perk.ReadSubrecords().ToArray();
            if (Enumerable.Range(1, Math.Max(0, fields.Length - 1)).Any(at => fields[at] is { Signature: "DATA", Data.Length: 3 } && fields[at - 1] is { Signature: "PRKE" } kind && kind.Data.Span[0] == 2 && fields[at].Data.Span[0] == (byte)point) &&
                fields.FirstOrDefault(field => field.Signature == "FULL").Data is { IsEmpty: false } name) return FalloutDialogueTopic.Text(name.Span);
        }
        return point.ToString();
    }
}
