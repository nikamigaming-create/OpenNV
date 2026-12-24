using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    private const uint Silencer = 11, Silent = 2;
    private (long Revision, FalloutDetection Rules)? _detectionRules;
    private FalloutFriendlyHits? _friendlyHits;

    /// <summary>Who notices whom, by the settings as they are now.</summary>
    internal FalloutDetection DetectionRules
    {
        get
        {
            if (_detectionRules is not { } kept || kept.Revision != records.NumericSettings.Revision)
                _detectionRules = kept = (records.NumericSettings.Revision, FalloutDetection.Read(records));
            return kept.Rules;
        }
    }

    internal FalloutNoises Noises { get; } = new();
    internal FalloutFriendlyHits FriendlyHits => _friendlyHits ??= new(records);

    private void AdvanceSenses(float seconds)
    {
        FriendlyHits.Advance(seconds);
        Noises.Advance(seconds, records.NumericSettings.Float("fDetectionEventExpireTime"));
    }

    /// <summary>What a script lets be heard, where it lets it be heard.</summary>
    internal void Hear(FalloutDetectionEventRequest request) =>
        Noises.Make(request.Owner, request.Position[0], request.Position[1], request.Position[2], request.SoundLevel, false, request.Cell);

    /// <summary>How loud a weapon is as it is now: its record says so, and a silencer on it hushes it.</summary>
    internal int Loudness(FalloutFormKey? weapon, byte mods = 0)
    {
        if (weapon is not { } form || records.GetEffective(form) is not { Signature: "WEAP" } source) return FalloutNoises.Loudness(records, Silent);
        if (mods != 0 && FalloutWeaponModifications.Read(records, form).Any(mod => mod.Effect == Silencer && (mods & (1 << mod.Slot)) != 0)) return FalloutNoises.Loudness(records, Silent);
        var level = source.ReadSubrecords().FirstOrDefault(field => field.Signature == "VNAM").Data;
        return FalloutNoises.Loudness(records, level.Length == 4 ? BinaryPrimitives.ReadUInt32LittleEndian(level.Span) : 1);
    }

    /// <summary>What the clothes and armor weigh that somebody has on.</summary>
    internal float WornWeight(FalloutPlayerInventory? things) => things?.Items.Where(item => item.RecordType == "ARMO" && things.IsEquipped(records, item.FormKey)).Sum(item => item.Weight ?? 0) ?? 0;
}
