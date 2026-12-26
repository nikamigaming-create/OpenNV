using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

/// <summary>
/// An entry of a perk that is not a number: a list from which the dead leave something more, or something that one can do with a thing or a body,
/// with the words for it and the script that does it.
/// </summary>
internal sealed record FalloutPerkAction(byte Entry, FalloutFormKey? List, string? Words, bool Directly, FalloutPluginRecord Owner,
    IReadOnlyList<FalloutPluginSubrecord> Script, IReadOnlyDictionary<byte, IReadOnlyList<FalloutCondition>> Conditions, int SourceIndex)
{
    internal const byte LeftOnTheDead = 21, Activate = 27;

    internal static FalloutPerkAction Read(FalloutPluginRecord perk, byte entry, FalloutPluginSubrecord[] fields, int index)
    {
        var conditions = new Dictionary<byte, List<FalloutCondition>>();
        byte tab = 0;
        foreach (var field in fields)
            if (field.Signature == "PRKC") tab = field.Data.Span[0];
            else if (field.Signature == "CTDA")
            {
                if (!conditions.TryGetValue(tab, out var list)) conditions.Add(tab, list = []);
                list.Add(FalloutCondition.Read(perk, field.Data.Span));
            }
        var kind = fields.Single(field => field.Signature == "EPFT").Data.Span[0];
        var value = fields.FirstOrDefault(field => field.Signature == "EPFD").Data;
        var words = fields.FirstOrDefault(field => field.Signature == "EPF2").Data;
        var flags = fields.FirstOrDefault(field => field.Signature == "EPF3").Data;
        return new(entry, kind == 3 && value.Length == 4 ? perk.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(value.Span)) : null,
            words.IsEmpty ? null : FalloutDialogueTopic.Text(words.Span), !flags.IsEmpty && (flags.Span[0] & 1) != 0, perk,
            fields.Where(field => field.Signature is "SCHR" or "SCDA" or "SCTX" or "SLSD" or "SCVR" or "SCRO" or "SCRV").ToArray(),
            conditions.ToDictionary(pair => pair.Key, pair => (IReadOnlyList<FalloutCondition>)pair.Value), index);
    }
}
