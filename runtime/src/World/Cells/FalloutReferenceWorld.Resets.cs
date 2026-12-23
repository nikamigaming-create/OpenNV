using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

/// <summary>When the player last left a place, or last looked at what a merchant has for sale. In hours of game time.</summary>
internal sealed record FalloutPlaceLeft(FalloutFormKey Place, double Hour);

/// <summary>
/// Places come back to life. After three days away, whoever is marked to return is alive again, and boxes marked to refill are full; scripts hear of it.
/// A place whose encounter zone never resets stays as it was left. What was picked up from a table stays gone, and so does whoever carries no such mark.
/// </summary>
internal sealed partial class FalloutReferenceWorld
{
    private const uint ReturnsFlag = 8; private const byte RefillsFlag = 2, NeverResetsFlag = 1;
    private readonly Dictionary<FalloutFormKey, double> _left = [];
    private HashSet<FalloutFormKey> _around = [];
    private float? _hoursToReset; private int[]? _restockDays;

    /// <summary>The hours that have passed since the game began.</summary>
    internal Func<double>? HoursPassed { get; set; }

    /// <summary>The places that are around the player from now on. The others have been left.</summary>
    internal void StandIn(IEnumerable<FalloutFormKey> cells)
    {
        if (HoursPassed?.Invoke() is not { } now) return;
        var around = cells.ToHashSet();
        foreach (var gone in _around) if (!around.Contains(gone)) _left[gone] = now;
        foreach (var here in around) _left.Remove(here);
        _around = around;
    }

    /// <summary>Resets each of these places that has been left alone for long enough. To be asked before anything of it is put together.</summary>
    internal (int Places, int Returned, int Refilled) ResetDue(IEnumerable<FalloutFormKey> cells)
    {
        if (HoursPassed?.Invoke() is not { } now || _left.Count == 0) return default;
        var due = cells.Where(cell => _left.TryGetValue(cell, out var hour) && !_around.Contains(cell) &&
            now - hour >= (_hoursToReset ??= (int)records.NumericSettings.Read("iHoursToRespawnCell")) && Resets(cell)).ToHashSet();
        if (due.Count == 0) return default;
        foreach (var cell in due) _left.Remove(cell);
        int returned = 0, refilled = 0;
        foreach (var instance in _instances.Values.ToArray())
        {
            // What a script put there is no part of the place, and what was struck out stays out.
            if (FalloutPluginStack.IsPlaced(instance.Reference) || instance.Deleted || instance.DeletePending || IsResident(instance.Reference) || !due.Contains(HomeCell(instance))) continue;
            var now_ = instance;
            if (Returns(instance)) { now_ = Renew(instance); returned++; }
            else if (Refills(instance)) { Refill(instance); refilled++; }
            now_.Happen("OnReset");
        }
        return (due.Count, returned, refilled);
    }

    /// <summary>Merchants get new goods on two days of the week. What they bought is sold by then.</summary>
    internal bool Restock(FalloutFormKey container)
    {
        if (HoursPassed?.Invoke() is not { } now) return false;
        var today = (long)Math.Floor(now / 24); var before = _left.TryGetValue(container, out var hour) ? (long)Math.Floor(hour / 24) : today;
        _left[container] = now;
        var instance = Get(container); if (!Refills(instance)) return false;
        _restockDays ??= [(int)records.NumericSettings.Read("iMerchantRespawnDay1"), (int)records.NumericSettings.Read("iMerchantRespawnDay2")];
        for (var day = Math.Max(before + 1, today - 6); day <= today; day++) if (_restockDays.Contains((int)(day % 7))) { Refill(instance); return true; }
        return false;
    }

    private bool Resets(FalloutFormKey cell)
    {
        if (CellEncounterZone(cell) is not { } zone) return true;
        return ScriptFact(FalloutScriptFactKind.ZoneRespawns, zone) is { } told ? told.Number != 0 : (FalloutEncounterZone.Read(records.GetEffective(zone)).Flags & NeverResetsFlag) == 0;
    }

    // Where the game's files put it, whatever became of it since.
    private FalloutFormKey HomeCell(FalloutReferenceInstance instance)
    {
        var record = records.GetEffective(instance.Cell);
        if ((record.Flags & 0x400) == 0 || FalloutCellSceneReader.ParentWorldspace(record) is not { } world) return instance.Cell;
        var data = records.GetEffective(instance.Reference).ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data;
        if (data.Length < 8) return instance.Cell;
        try { return (_encounterGrid ??= new(records)).SpatialCell(world, BinaryPrimitives.ReadSingleLittleEndian(data.Span), BinaryPrimitives.ReadSingleLittleEndian(data.Span[4..])); }
        catch (InvalidDataException) { return instance.Cell; } // beyond the land
    }

    private bool Returns(FalloutReferenceInstance instance) => instance.Injury?.Dead == true && BaseFlags(instance, "ACBS") is { Length: >= 4 } flags &&
        (BinaryPrimitives.ReadUInt32LittleEndian(flags.Span) & ReturnsFlag) != 0 && !instance.PlayerTeammate;

    private bool Refills(FalloutReferenceInstance instance) => records.TryGetEffective(instance.Base, out var box) && box.Signature == "CONT" &&
        BaseFlags(instance, "DATA") is { Length: > 0 } flags && (flags.Span[0] & RefillsFlag) != 0;

    private ReadOnlyMemory<byte> BaseFlags(FalloutReferenceInstance instance, string field) => !records.TryGetEffective(instance.Base, out var thing) ? default :
        thing.ReadSubrecords().FirstOrDefault(row => row.Signature == field).Data;

    private static void Refill(FalloutReferenceInstance instance) { instance.Inventory = null; instance.Unlocked = false; instance.LockState = null; }

    // Somebody new in the same place. The script goes on from where it was, and the dead are still counted.
    private FalloutReferenceInstance Renew(FalloutReferenceInstance old)
    {
        var at = _actorInstances.IndexOf(old); _instances.Remove(old.Reference); if (at >= 0) _actorInstances.RemoveAt(at);
        _enableWork.Remove(old.WorldRegistrationOrder); _activationWork.Remove(old.WorldRegistrationOrder);
        var fresh = CreateInstance(old.Reference, old.WorldRegistrationOrder);
        fresh.DeathCount = old.DeathCount; fresh.Enabled = old.Enabled; fresh.ReferenceEssential = old.ReferenceEssential; fresh.NoFade = old.NoFade;
        if (fresh.Script is { } script && old.Script?.Record.FormKey == script.Record.FormKey) foreach (var (index, value) in old.Variables) fresh.Variables[index] = value;
        foreach (var kind in new[] { FalloutScriptFactKind.CriticalStage, FalloutScriptFactKind.Eaten }) ForgetScriptFact(kind, old.Reference);
        return fresh;
    }

    internal IReadOnlyList<FalloutPlaceLeft>? CapturePlacesLeft() => _left.Count == 0 ? null : [.. _left.OrderBy(row => row.Key.ToString(), StringComparer.Ordinal).Select(row => new FalloutPlaceLeft(row.Key, row.Value))];

    internal void RestorePlacesLeft(IReadOnlyList<FalloutPlaceLeft>? saved)
    {
        var read = new Dictionary<FalloutFormKey, double>();
        foreach (var row in saved ?? [])
            if (row is null || !double.IsFinite(row.Hour) || records.GetEffective(row.Place).Signature is not ("CELL" or "REFR") || !read.TryAdd(row.Place, row.Hour))
                throw new InvalidDataException("A saved place that was left is invalid or repeats.");
        _left.Clear(); foreach (var (place, hour) in read) _left.Add(place, hour);
        _around = [];
    }
}
