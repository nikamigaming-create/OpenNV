using System.Buffers.Binary;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Content;

internal enum FalloutEscortAction { ApproachTarget, Lead, WaitForTarget, Complete }

internal sealed record FalloutEscortPackage(FalloutFormKey Form, FalloutFormKey Target,
    FalloutFormKey Destination, int DestinationRadius, uint Distance, uint Flags)
{
    internal int TargetKind { get; init; }
    internal int DestinationKind { get; init; }
    internal FalloutEscortPackage Settle(World.Cells.FalloutReferenceWorld world, FalloutFormKey actor) => this with
    {
        Target = TargetKind == 1 ? world.PackagePlace(actor, 4, Target)!.Value : Target,
        TargetKind = 0,
        Destination = DestinationKind == 0 ? Destination : world.PackagePlace(actor, DestinationKind, Destination) ?? actor,
        DestinationKind = 0
    };
    internal bool Running => (Flags & 0x2000) != 0;
    internal bool WeaponDrawn => (Flags & 0x800000) != 0;

    internal static FalloutEscortPackage Read(FalloutPluginRecord record)
    {
        if (record.Signature != "PACK") throw new InvalidDataException("Escort source is not PACK.");
        var fields = record.ReadSubrecords().ToArray();
        ReadOnlyMemory<byte> Required(string name, int size)
        {
            var rows = fields.Where(field => field.Signature == name).ToArray();
            return rows.Length == 1 && rows[0].Data.Length == size ? rows[0].Data :
                throw new InvalidDataException($"Escort package has invalid {name} extent/count.");
        }
        var data = FalloutPackageData.Read(record);
        if (data.Procedure != 2) throw new InvalidDataException("Package procedure is not Escort.");
        var flags = data.Flags;
        const uint owned = 0x2 | 4 | 0x400 | 0x1000 | 0x2000 | 0x400000 | 0x800000 | 0x1000000;
        FalloutPackageParts.Manners(record, data, owned, 0, "PLD2", "PTD2");
        var location = Required("PLDT", 12).Span;
        var target = FalloutPackageTarget.Read(record);
        var place = FalloutPackageLocation.Read(record)!;
        if (target is not { Type: 0 or 1, Form: { } charge }) throw new NotSupportedException("Escort needs somebody to take along.");
        var radius = BinaryPrimitives.ReadInt32LittleEndian(location[8..]);
        if (radius < 0) throw new InvalidDataException("Escort destination radius is negative.");
        return new(record.FormKey, charge, place.Form ?? default, radius,
            BinaryPrimitives.ReadUInt32LittleEndian(Required("PKE2", 4).Span), flags)
        { TargetKind = target.Type, DestinationKind = place.Type };
    }

    internal (FalloutEscortProgress Progress, FalloutEscortAction Action) Advance(FalloutEscortProgress progress,
        float targetDistance, float destinationDistance, float targetDestinationDistance, bool destinationReached)
    {
        progress.Validate();
        if (!float.IsFinite(targetDistance) || !float.IsFinite(destinationDistance) || !float.IsFinite(targetDestinationDistance) ||
            targetDistance < 0 || destinationDistance < 0 || targetDestinationDistance < 0)
            throw new InvalidDataException("Escort observation has invalid source distances.");
        if (progress.Complete) return (progress, FalloutEscortAction.Complete);
        if (!progress.TargetAcquired && targetDistance > Distance) return (progress, FalloutEscortAction.ApproachTarget);
        progress = progress with { TargetAcquired = true };
        if (targetDistance > Distance && targetDestinationDistance >= destinationDistance)
            return (progress, FalloutEscortAction.WaitForTarget);
        return destinationReached ? (progress with { Complete = true }, FalloutEscortAction.Complete) : (progress, FalloutEscortAction.Lead);
    }
}
