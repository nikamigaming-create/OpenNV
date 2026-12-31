using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicSpatialSite(Fallout1NativeMapScriptRecord Slot, int Tile, int Elevation, int Radius);
internal sealed record ClassicSpatialSave(string Map, string MapSha256, uint ScriptId, string ProgramSha256,
    ClassicIntProcedureState State, int Activations, string? Failure);
internal sealed record ClassicElevator(int Type, string Panel, int Current, ClassicMapExit[] Stops);

/// <summary>Spatial INT callbacks are triggered by completed player steps, independently of camera mode.</summary>
internal sealed class ClassicSpatialTriggers(ClassicPlayerSession player)
{
    private readonly Dictionary<(string Map, uint Script), ClassicSpatialSave> _entries = [];
    private readonly Dictionary<string, ClassicSpatialSite[]> _sites = new(StringComparer.Ordinal);
    internal void Forget(string map)
    {
        foreach (var key in _entries.Keys.Where(key => key.Map == map).ToArray()) _entries.Remove(key);
    }
    internal ClassicElevator? Elevator { get; private set; }
    internal IEnumerable<string> Failures => _entries.Values.Where(row => row.Map == player.MapPath && row.Failure is not null)
        .Select(row => row.Failure!);

    internal static ClassicSpatialSite Decode(Fallout1NativeMapScriptRecord slot, byte[] source)
    {
        if (slot.ListType != 1 || slot.ScriptId >> 24 != 1 || slot.RecordBytes != 72 ||
            slot.SourceOffset < 0 || slot.SourceOffset > source.Length - slot.RecordBytes)
            throw new InvalidDataException("Invalid MAP spatial script extent.");
        var packed = BinaryPrimitives.ReadUInt32BigEndian(source.AsSpan(slot.SourceOffset + 8));
        var radius = BinaryPrimitives.ReadInt32BigEndian(source.AsSpan(slot.SourceOffset + 12));
        var tile = (int)(packed & 0x1fffffff);
        var elevation = (int)(packed >> 29);
        if (tile >= ClassicHexGrid.Count || elevation > 2 || radius < 0)
            throw new InvalidDataException($"Invalid spatial trigger {slot.ScriptId} tile={tile} elevation={elevation} radius={radius}.");
        return new(slot, tile, elevation, radius);
    }

    private ClassicSpatialSite[] Sites(ClassicMapLevel level)
    {
        if (_sites.TryGetValue(level.Path, out var cached)) return cached;
        var source = player.Catalog.Read(level.Path, out _);
        return _sites[level.Path] = level.Map.LiveScripts.Where(slot => slot.ListType == 1)
            .Select(slot => Decode(slot, source)).ToArray();
    }
    internal IReadOnlyList<ClassicSpatialSite> Current => Sites(player.Level);

    private (ClassicIntProgram Program, string Hash) Program(ClassicSpatialSite site)
    {
        var names = Fallout1NativeLists.Read(player.Catalog.Read("scripts/scripts.lst", out _));
        if ((uint)site.Slot.ScriptProgramIndex >= names.Count)
            throw new InvalidDataException("Spatial program index exceeds scripts.lst.");
        var path = ClassicMapCatalog.Canonical("scripts/" + Path.ChangeExtension(names[site.Slot.ScriptProgramIndex], ".int"));
        return player.Catalog.Script(path);
    }

    internal void DispatchMapUpdate(uint script)
    {
        var site = Current.Single(site => site.Slot.ScriptId == script);
        Deliver(site, 23);
        if (_entries[(player.MapPath, script)].Failure is { } failure) throw new NotSupportedException(failure);
    }

    /// <summary>The tripwire on this map that a script object handle stands for.</summary>
    internal ClassicSpatialSite? Owner(int handle) => Current.FirstOrDefault(site => ClassicDoorWorld.Tripwire(site.Slot.ScriptId) == handle);

    /// <summary>Wakes a tripwire that asked for it. False when it has nothing to say to that, or could not.</summary>
    internal bool DispatchTimer(ClassicSpatialSite site, ClassicIntTimerDelivery timer)
    {
        if (!ClassicIntEvents.HasHandler(Program(site).Program, player.Choice.Campaign, 22)) return false;
        Deliver(site, 22, timer);
        return _entries[(player.MapPath, site.Slot.ScriptId)].Failure is null;
    }

    internal bool Step()
    {
        foreach (var site in Current.Where(site => site.Elevation == player.Elevation &&
            ClassicHexGrid.Distance(site.Tile, player.Tile) <= site.Radius)) Deliver(site, 2);
        return Elevator is not null;
    }

    private void Deliver(ClassicSpatialSite site, int action, ClassicIntTimerDelivery? timer = null)
    {
        {
            var key = (player.MapPath, site.Slot.ScriptId);
            var (program, hash) = Program(site);
            var entry = _entries.GetValueOrDefault(key) ?? new ClassicSpatialSave(player.MapPath, player.Level.Sha256,
                site.Slot.ScriptId, hash, player.Doors.InitialSpatialState(site), 0, null);
            if (entry.Failure is not null) return;
            try
            {
                ClassicElevator? pending = null;
                void Request(int type)
                {
                    if (pending is not null || Elevator is not null)
                        throw new NotSupportedException("Concurrent elevator signals need a request queue.");
                    pending = ResolveElevator(site, type);
                }
                var result = player.Doors.SpatialEvent(site, program, entry.State, entry.Activations == 0, Request, action, timer);
                _entries[key] = entry with { Activations = checked(entry.Activations + 1), State = result.State };
                player.Doors.Keep(state => _entries[key] = _entries[key] with { State = state });
                if (pending is not null) Elevator = pending;
            }
            catch (Exception error) when (error is InvalidOperationException or NotSupportedException or InvalidDataException or FileNotFoundException or OverflowException)
            {
                _entries[key] = entry with { Failure = $"Spatial {program.Identity} at {site.Tile}: {error.Message}" };
            }
        }
    }

    private ClassicElevator ResolveElevator(ClassicSpatialSite current, int type)
    {
        player.Combat.RequireExploration();
        var lifts = player.Catalog.Elevators;
        var here = lifts.Find(current, player.MapPath, type);
        var line = lifts.Line(here.Type);
        return new(here.Type, lifts.Panel(here.Type), Array.IndexOf(line, here),
            [.. line.Select(stop => new ClassicMapExit(stop.Map, stop.Elevation, stop.Arrival, player.Rotation))]);
    }

    internal ClassicMapExit? Select(int? index)
    {
        var lift = Elevator ?? throw new InvalidOperationException("No active elevator.");
        if (index is { } requested && (uint)requested >= lift.Stops.Length)
            throw new ArgumentOutOfRangeException(nameof(index));
        Elevator = null;
        return index is null || index == lift.Current ? null : lift.Stops[index.Value];
    }

    internal ClassicSpatialSave[] Save() => [.. _entries.Values];
    internal void Restore(ClassicSpatialSave[] entries)
    {
        foreach (var saved in entries)
        {
            if (saved is null || string.IsNullOrWhiteSpace(saved.Map) || saved.State?.ValueStack is null)
                throw new InvalidDataException("Incomplete saved spatial event.");
            var level = player.Residents.Load(saved.Map);
            var site = Sites(level).SingleOrDefault(site => site.Slot.ScriptId == saved.ScriptId);
            if (level.Path != saved.Map || level.Sha256 != saved.MapSha256 || site is null ||
                Program(site).Hash != saved.ProgramSha256 || saved.State.RandomState is not null ||
                saved.State.ValueStack.Count != 0 || saved.Activations < 0 || saved.Activations == 0 && saved.Failure is null ||
                !_entries.TryAdd((saved.Map, saved.ScriptId), saved))
                throw new InvalidDataException("Saved spatial event has a different source or invalid state.");
        }
    }
}
