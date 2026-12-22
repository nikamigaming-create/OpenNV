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
        var bytes = player.Catalog.Read(path, out _);
        return (ClassicNativeIntReader.Read(bytes, path), ClassicPremadeReader.Hash(bytes));
    }

    internal void DispatchMapUpdate(uint script)
    {
        var site = Current.Single(site => site.Slot.ScriptId == script);
        Deliver(site, 23);
        if (_entries[(player.MapPath, script)].Failure is { } failure) throw new NotSupportedException(failure);
    }

    internal bool Step()
    {
        foreach (var site in Current.Where(site => site.Elevation == player.Elevation &&
            ClassicHexGrid.Distance(site.Tile, player.Tile) <= site.Radius)) Deliver(site, 2);
        return Elevator is not null;
    }

    private void Deliver(ClassicSpatialSite site, int action)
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
                var result = player.Doors.SpatialEvent(site, program, entry.State, entry.Activations == 0, Request, action);
                _entries[key] = entry with { Activations = checked(entry.Activations + 1), State = result.State };
                if (pending is not null) Elevator = pending;
            }
            catch (Exception error) when (error is InvalidOperationException or NotSupportedException or InvalidDataException or FileNotFoundException or OverflowException)
            {
                _entries[key] = entry with { Failure = $"Spatial {program.Identity} at {site.Tile}: {error.Message}" };
            }
        }
    }

    // Only accept an unambiguous three-stop vault. The three MAP spatial
    // triggers supply the destination hexes. Their adjacent cabin doors
    // supply the exit directions. Never infer a different MAP or floor.
    private ClassicElevator ResolveElevator(ClassicSpatialSite current, int type)
    {
        player.Combat.RequireExploration();
        var sites = Current.Where(site => site.Slot.ScriptProgramIndex == current.Slot.ScriptProgramIndex)
            .OrderBy(site => site.Elevation).ToArray();
        if (type < 0 || sites.Any(site => site.Radius != 0) ||
            !sites.Select(site => site.Elevation).SequenceEqual(new[] { 0, 1, 2 }))
            throw new NotSupportedException($"Elevator {type} requires a different stop layout.");
        var stops = new List<ClassicMapExit>();
        foreach (var site in sites)
        {
            var doors = player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == site.Elevation &&
                row.Tile >= 0 && (row.Flags & 1) == 0 && ClassicDoorWorld.IsDoor(row) &&
                ClassicHexGrid.Distance(site.Tile, row.Tile) == 1).ToArray();
            if (doors.Length != 1 || !Path.GetFileName(Fallout1NativePrototypeReader.ResolveArt(player.Catalog, doors[0].Fid).Replace('\\', '/'))
                .StartsWith("velev", StringComparison.OrdinalIgnoreCase))
                throw new NotSupportedException($"Elevator {type} has no unique adjacent vault cabin door on {site.Elevation}.");
            stops.Add(new(player.MapPath, site.Elevation, site.Tile, ClassicHexGrid.Rotation(site.Tile, doors[0].Tile)));
        }
        return new(type, "art/intrface/el_vault.frm", current.Elevation, [.. stops]);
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
