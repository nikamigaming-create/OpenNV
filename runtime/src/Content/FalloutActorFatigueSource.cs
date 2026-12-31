using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

// Standalone Fallout 3 stores the fatigue pool in the actor's ACBS. The
// New Vegas derived settings belong to that engine, including a TTW stack.
internal static class FalloutActorFatigueSource
{
    private sealed record AuthoredPool(ushort Value);
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<FalloutPluginRecord, AuthoredPool> Pools = new();

    internal static float Player(FalloutPluginStack records, float endurance, int level)
    {
        if (records.IsStandaloneFallout3)
            return Authored(records.GetEffective(records.RuntimeFormKey(7)));
        return Checked(Setting(records, "fAVDFatigueBase") + endurance * (double)Setting(records, "fAVDFatigueEnduranceMult") +
            Math.Max(0, level - 1) * (double)Setting(records, "fAVDFatigueLevelMult"));
    }

    private static ushort Authored(FalloutPluginRecord actor) => Pools.GetValue(actor, static source =>
    {
        if (source.Signature is not ("NPC_" or "CREA"))
            throw new InvalidDataException("Fatigue source is not an actor.");
        var acbs = source.ReadSubrecords().Single(field => field.Signature == "ACBS").Data.Span;
        if (acbs.Length != 24) throw new InvalidDataException("Invalid Fallout 3 actor base stats.");
        return new(BinaryPrimitives.ReadUInt16LittleEndian(acbs[4..]));
    }).Value;

    internal static float Actor(FalloutPluginStack records, FalloutFormKey actor, FalloutActorTemplateSelection? selection,
        float? permanentEndurance = null, int? playerLevel = null)
    {
        var source = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(actor), 2, selection);
        if (records.IsStandaloneFallout3) return Authored(source);
        if (source.Signature == "CREA") return 0;
        if (source.Signature != "NPC_") throw new InvalidDataException("Fatigue source is not an actor.");
        var fields = source.ReadSubrecords().ToArray();
        var acbs = fields.Single(field => field.Signature == "ACBS").Data.Span;
        var data = fields.Single(field => field.Signature == "DATA").Data.Span;
        if (acbs.Length != 24 || data.Length != 11) throw new InvalidDataException("NPC fatigue source extents are invalid.");
        var endurance = data[6];
        if ((BinaryPrimitives.ReadUInt32LittleEndian(acbs) & 0x10) == 0)
            return Checked(Setting(records, "fAVDNPCFatigueBase") + Math.Clamp(permanentEndurance ?? endurance, 1, 10) *
                (double)Setting(records, "fAVDNPCFatigueEnduranceMult"));
        var authored = BinaryPrimitives.ReadUInt16LittleEndian(acbs[4..]);
        if (authored == 0) return 0;
        var level = FalloutActorLevel.Resolve(acbs, playerLevel ?? selection?.Level);
        return Checked(Math.Max(0, Math.Truncate(authored + endurance * (double)Setting(records, "fAVDNPCFatigueEnduranceMult") +
            level * (double)Setting(records, "fAVDNPCFatigueLevelMult"))));
    }

    private static float Setting(FalloutPluginStack records, string name) =>
        FalloutGameSettingFloats.ReadRetained(records, name, nameof(FalloutActorFatigueSource));

    private static float Checked(double value) => double.IsFinite(value) && value >= 0 && value <= float.MaxValue
        ? (float)value : throw new InvalidDataException("Source fatigue base is invalid.");
}
