using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutCombatStyle(FalloutFormKey Form, uint WeaponRestriction, float MinimumRangeMultiplier,
    float MaximumRangeMultiplier, float MinimumFiringDelayMultiplier, float MaximumFiringDelayMultiplier,
    byte BlockChance = 0, byte HeavyBlowChance = 0)
{
    internal static FalloutCombatStyle Read(FalloutPluginRecord record)
    {
        if (record.Signature != "CSTY") throw new InvalidDataException("Combat style is not CSTY.");
        var data = record.ReadSubrecords().Single(field => field.Signature == "CSSD").Data.Span;
        if (data.Length != 64) throw new NotSupportedException("Combat-style simple data extent is unbound.");
        var melee = record.ReadSubrecords().FirstOrDefault(field => field.Signature == "CSTD").Data;
        var result = new FalloutCombatStyle(record.FormKey, BinaryPrimitives.ReadUInt32LittleEndian(data[40..]),
            BinaryPrimitives.ReadSingleLittleEndian(data[32..]), BinaryPrimitives.ReadSingleLittleEndian(data[44..]),
            BinaryPrimitives.ReadSingleLittleEndian(data[56..]), BinaryPrimitives.ReadSingleLittleEndian(data[60..]),
            melee.Length > 52 ? melee.Span[36] : (byte)0, melee.Length > 52 ? melee.Span[52] : (byte)0);
        // General Oliver's rangers have the nearest and the farthest the wrong way round.
        if (result.MinimumRangeMultiplier > result.MaximumRangeMultiplier)
            result = result with { MinimumRangeMultiplier = result.MaximumRangeMultiplier, MaximumRangeMultiplier = result.MinimumRangeMultiplier };
        if (result.WeaponRestriction > 2 || new[] { result.MinimumRangeMultiplier, result.MaximumRangeMultiplier,
                result.MinimumFiringDelayMultiplier, result.MaximumFiringDelayMultiplier }.Any(value => !float.IsFinite(value) || value < 0) ||
            result.MinimumRangeMultiplier > result.MaximumRangeMultiplier || result.MinimumFiringDelayMultiplier > result.MaximumFiringDelayMultiplier)
            throw new InvalidDataException("Combat-style range, delay or weapon restriction is invalid.");
        return result;
    }
}
