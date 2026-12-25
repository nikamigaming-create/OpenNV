using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    internal bool GetBroadcastState(FalloutFormKey reference)
    {
        var station = FalloutRadioStation.Read(records, records.GetEffective(reference));
        return Get(reference).BroadcastState ?? station.Continuous;
    }

    internal void SetNpcRadio(FalloutFormKey reference, bool on, FalloutFormKey station)
    {
        if (records.GetEffective(reference).Signature is not ("ACHR" or "ACRE"))
            throw new InvalidDataException("An actor radio requires a placed character or creature.");
        if (on) _ = FalloutRadioStation.Read(records, records.GetEffective(station));
        // A receiver keeps its current station until explicitly switched off.
        // Stopping ignores the station argument and leaves the transmitter alone.
        var actor = Get(reference);
        if (on) actor.NpcRadioStation ??= station;
        else actor.NpcRadioStation = null;
        if (on) _radioCarriers.Add(actor); else _radioCarriers.Remove(actor);
    }

    private readonly HashSet<FalloutReferenceInstance> _radioCarriers = [];
    /// <summary>Those here who carry a radio that is on.</summary>
    internal IEnumerable<FalloutReferenceInstance> RadioCarriers => _radioCarriers.Where(actor => IsResident(actor.Reference) && !actor.Deleted && actor.Injury?.Dead != true);

    internal void SetBroadcastState(FalloutFormKey reference, double value)
    {
        var broadcast = value switch
        {
            0 => false,
            1 => true,
            _ => throw new InvalidDataException("Radio broadcast state must be zero or one."),
        };
        _ = FalloutRadioStation.Read(records, records.GetEffective(reference));
        Get(reference).BroadcastState = broadcast;
    }
}
