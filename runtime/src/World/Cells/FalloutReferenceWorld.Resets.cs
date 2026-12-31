using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

/// <summary>When the player last left a place, or last looked at what a merchant has for sale. In hours of game time.</summary>
/// <param name="Asked">A script asked for the place to be set right by the next visit; the hour says nothing then.</param>
internal sealed record FalloutPlaceLeft(FalloutFormKey Place, double Hour, bool Asked = false);

/// <summary>
/// Places come back to life. After three days away, whoever is marked to return is alive again, and boxes marked to refill are full; scripts hear of it.
/// The bodies of the others are gone, unless the game marks them to be kept. A place whose encounter zone never resets stays as it was left, and
/// somebody with a zone of their own goes by that one wherever they are. What was picked up from a table stays gone.
/// </summary>
internal sealed partial class FalloutReferenceWorld
{
    private const uint ReturnsFlag = 8, QuestItemFlag = 0x400;
    private const byte RefillsFlag = 2, NeverResetsFlag = 1;
    private readonly Dictionary<FalloutFormKey, double> _left = [];
    private readonly HashSet<FalloutFormKey> _asked = [];
    private HashSet<FalloutFormKey> _around = [];
    private float? _hoursToReset;
    private int[]? _restockDays;

    /// <summary>The hours that have passed since the game began.</summary>
    internal Func<double>? HoursPassed { get; set; }

    /// <summary>The hours that a journey will have taken when it ends, while the places at its end are put together.</summary>
    internal double HoursOnTheWay { get; set; }

    /// <summary>The places that are around the player from now on. The others have been left.</summary>
    internal void StandIn(IEnumerable<FalloutFormKey> cells)
    {
        if (HoursPassed?.Invoke() is not { } now) return;
        var around = cells.ToHashSet();
        foreach (var gone in _around) if (!around.Contains(gone)) _left[gone] = now;
        foreach (var here in around) _left.Remove(here);
        _around = around;
    }

    /// <summary>Has a place set right by the next visit, however soon that is. The dead stay dead.</summary>
    internal void ResetWhenVisited(FalloutFormKey cell)
    {
        if (records.GetEffective(cell).Signature != "CELL") throw new InvalidDataException("Only a place can be reset.");
        _asked.Add(cell);
    }

    /// <summary>Resets each of these places that has been left alone for long enough. To be asked before anything of it is put together.</summary>
    internal (int Places, int Returned, int Refilled, int Gone) ResetDue(IEnumerable<FalloutFormKey> cells)
    {
        if (HoursPassed?.Invoke() is not { } now || _left.Count == 0 && _asked.Count == 0) return default;
        now += HoursOnTheWay;
        var visited = cells.Where(cell => !_around.Contains(cell)).ToHashSet();
        var away = visited.Where(cell => _left.TryGetValue(cell, out var hour) && now - hour >= (_hoursToReset ??= (int)records.NumericSettings.Read("iHoursToRespawnCell"))).ToHashSet();
        var due = away.Where(Resets).ToHashSet();
        var asked = visited.Where(_asked.Contains).ToHashSet();
        if (away.Count == 0 && asked.Count == 0) return default;
        foreach (var cell in away) _left.Remove(cell);
        foreach (var cell in asked) _asked.Remove(cell);
        int returned = 0, refilled = 0, gone = 0;
        var held = _instances.Values.Select(instance => instance.EnableParent?.Reference).OfType<FalloutFormKey>().ToHashSet();
        foreach (var instance in _instances.Values.ToArray())
        {
            // What a script put there is no part of the place, and what was struck out stays out.
            if (FalloutPluginStack.IsPlaced(instance.Reference) || instance.Deleted || instance.DeletePending || IsResident(instance.Reference)) continue;
            var home = HomeCell(instance);
            var whole = IsSomebody(instance) && FalloutEncounterZone.Assignment(records.GetEffective(instance.Reference)) is { } own ? away.Contains(home) && ZoneResets(own) : due.Contains(home);
            if (!whole && !asked.Contains(home)) continue;
            var now_ = instance;
            if (instance.Injury?.Dead == true && !instance.PlayerTeammate && Returns(instance) is { } returns)
            {
                // A body that other things hang on stays, or they would go with it.
                if (!returns && !held.Contains(instance.Reference) && (records.GetEffective(instance.Base).Flags & QuestItemFlag) == 0)
                {
                    instance.Deleted = true;
                    gone++;
                    continue;
                }
                if (returns && whole)
                {
                    now_ = Renew(instance);
                    returned++;
                }
            }
            else if (Refills(instance))
            {
                Refill(instance);
                refilled++;
            }
            now_.Happen("OnReset");
        }
        return (due.Concat(asked).Distinct().Count(), returned, refilled, gone);
    }

    /// <summary>Merchants get new goods on two days of the week. What they bought is sold by then.</summary>
    internal bool Restock(FalloutFormKey container)
    {
        if (HoursPassed?.Invoke() is not { } now) return false;
        var today = (long)Math.Floor(now / 24);
        var before = _left.TryGetValue(container, out var hour) ? (long)Math.Floor(hour / 24) : today;
        _left[container] = now;
        var instance = Get(container);
        if (!Refills(instance)) return false;
        _restockDays ??= [(int)records.NumericSettings.Read("iMerchantRespawnDay1"), (int)records.NumericSettings.Read("iMerchantRespawnDay2")];
        for (var day = Math.Max(before + 1, today - 6); day <= today; day++) if (_restockDays.Contains((int)(day % 7)))
        {
            Refill(instance);
            return true;
        }
        return false;
    }

    private bool Resets(FalloutFormKey cell) => CellEncounterZone(cell) is not { } zone || ZoneResets(zone);

    private bool ZoneResets(FalloutFormKey zone)
    {
        return ScriptFact(FalloutScriptFactKind.ZoneRespawns, zone) is { } told ? told.Number != 0 : (FalloutEncounterZone.Read(records.GetEffective(zone)).Flags & NeverResetsFlag) == 0;
    }

    // Where the game's files put it, whatever became of it since.
    private FalloutFormKey HomeCell(FalloutReferenceInstance instance)
    {
        var record = records.GetEffective(instance.Cell);
        if ((record.Flags & 0x400) == 0 || FalloutCellSceneReader.ParentWorldspace(record) is not { } world) return instance.Cell;
        var data = records.GetEffective(instance.Reference).ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data;
        if (data.Length < 8) return instance.Cell;
        try
        {
            return (_encounterGrid ??= new(records)).SpatialCell(world, BinaryPrimitives.ReadSingleLittleEndian(data.Span), BinaryPrimitives.ReadSingleLittleEndian(data.Span[4..]));
        }
        catch (InvalidDataException) { return instance.Cell; } // beyond the land
    }

    private bool IsSomebody(FalloutReferenceInstance instance) => records.TryGetEffective(instance.Base, out var source) && source.Signature is "NPC_" or "CREA";

    // Whoever is made after somebody else in this respect returns if that one does. Nothing where the game's files do not say who that is.
    private bool? Returns(FalloutReferenceInstance instance)
    {
        if (!IsSomebody(instance)) return null;
        try
        {
            var source = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(instance.Base), 128, Settled(instance));
            var flags = source.ReadSubrecords().First(field => field.Signature == "ACBS").Data;
            return (BinaryPrimitives.ReadUInt32LittleEndian(flags.Span) & ReturnsFlag) != 0;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException)
        {
            Console.Error.WriteLine($"OPENNV_RESET_UNBOUND reference={instance.Reference} {error.Message}");
            return null;
        }
    }

    private bool Refills(FalloutReferenceInstance instance) => records.TryGetEffective(instance.Base, out var box) && box.Signature == "CONT" &&
        box.ReadSubrecords().FirstOrDefault(row => row.Signature == "DATA").Data is { Length: > 0 } flags && (flags.Span[0] & RefillsFlag) != 0;

    /// <summary>Whether what is put into this box is lost one day, because the box is filled anew.</summary>
    internal bool LosesWhatIsKept(FalloutFormKey container)
    {
        var instance = Get(container);
        return Refills(instance) && Resets(HomeCell(instance));
    }

    private static void Refill(FalloutReferenceInstance instance)
    {
        instance.Inventory = null;
        instance.Unlocked = false;
        instance.LockState = null;
    }

    // Somebody new in the same place. The script goes on from where it was, and the dead are still counted.
    private FalloutReferenceInstance Renew(FalloutReferenceInstance old)
    {
        Strike(old);
        _enableWork.Remove(old.WorldRegistrationOrder);
        _activationWork.Remove(old.WorldRegistrationOrder);
        var fresh = CreateInstance(old.Reference, old.WorldRegistrationOrder);
        fresh.DeathCount = old.DeathCount;
        fresh.Enabled = old.Enabled;
        fresh.ReferenceEssential = old.ReferenceEssential;
        fresh.NoFade = old.NoFade;
        if (fresh.Script is { } script && old.Script?.Record.FormKey == script.Record.FormKey) foreach (var (index, value) in old.Variables) fresh.Variables[index] = value;
        foreach (var kind in new[] { FalloutScriptFactKind.CriticalStage, FalloutScriptFactKind.Eaten }) ForgetScriptFact(kind, old.Reference);
        return fresh;
    }

    internal IReadOnlyList<FalloutPlaceLeft>? CapturePlacesLeft() => _left.Count == 0 && _asked.Count == 0 ? null :
        [.. _left.Select(row => new FalloutPlaceLeft(row.Key, row.Value)).Concat(_asked.Select(cell => new FalloutPlaceLeft(cell, 0, true)))
            .OrderBy(row => row.Place.ToString(), StringComparer.Ordinal).ThenBy(row => row.Asked)];

    internal void RestorePlacesLeft(IReadOnlyList<FalloutPlaceLeft>? saved)
    {
        var read = new Dictionary<FalloutFormKey, double>();
        var asked = new HashSet<FalloutFormKey>();
        foreach (var row in saved ?? [])
            if (row is null || !double.IsFinite(row.Hour) || records.GetEffective(row.Place).Signature is not ("CELL" or "REFR") || !(row.Asked ? asked.Add(row.Place) : read.TryAdd(row.Place, row.Hour)))
                throw new InvalidDataException("A saved place that was left is invalid or repeats.");
        _left.Clear();
        foreach (var (place, hour) in read) _left.Add(place, hour);
        _asked.Clear();
        _asked.UnionWith(asked);
        _around = [];
    }
}
