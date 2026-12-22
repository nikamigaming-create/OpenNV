using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicActorWalk(string Map, string MapSha256, int Serial, int Pid,
    uint Fid, int Tile, int Elevation, int Rotation, int Destination, string Path, string PathSha256,
    int[] Remaining, double Fraction, int Frame, double FrameSeconds, string? Failure, bool Started, int? ObstacleSerial = null);

/// <summary>Source script walking owns the live hex and FRM clock; presentation only consumes it.</summary>
internal sealed class ClassicActorMotion(ClassicPlayerSession player)
{
    private readonly Dictionary<(string Map, int Serial), ClassicActorWalk> _walks = [];
    private readonly Dictionary<string, Fallout1NativeFrmFrame[][]> _frames = new(StringComparer.Ordinal);
    internal event Action? Changed;
    internal IEnumerable<string> Failures => _walks.Values.Where(row => row.Map == player.MapPath && row.Failure is not null)
        .Select(row => $"Actor {row.Serial} walk: {row.Failure}");
    internal IEnumerable<ClassicActorWalk> ObstacleContacts => _walks.Values.Where(row =>
        row.Map == player.MapPath && row.ObstacleSerial.HasValue);

    // An idle walk can request a blocked target. Preserve that request and
    // its collider, but never let it move the actor or cross a static wall or fixture.
    private static int? ObstacleAt(ClassicMapLevel level, int elevation, int target) =>
        level.Objects.TopLevelObjects.FirstOrDefault(row => row.Elevation == elevation && row.Tile >= 0 &&
            row.Prototype.ObjectType is 2 or 3 && !ClassicDoorWorld.IsDoor(row) && (row.Flags & 0x11) == 0 &&
            (row.Tile == target || (row.Flags & 0x800) != 0 && ClassicHexGrid.Distance(row.Tile, target) == 1))?.Serial;

    internal int Tile(string map, Fallout1NativeMapObject source) =>
        _walks.TryGetValue((map, source.Serial), out var row) ? row.Tile : player.Actors?.Tile(map, source) ?? source.Tile;
    internal int CurrentTile(Fallout1NativeMapObject actor) => Tile(player.MapPath, actor);
    internal void Relocate(Fallout1NativeMapObject source, int tile)
    {
        var key = (player.MapPath, source.Serial);
        if (_walks.TryGetValue(key, out var walk))
            _walks[key] = walk with { Tile = tile, Remaining = [], Destination = tile, Fraction = 0, Frame = 0, FrameSeconds = 0, Started = false, Failure = null, ObstacleSerial = null };
        player.Combat.PublishActorLocation(source.Serial, tile, Rotation(player.MapPath, source));
    }
    internal int Rotation(string map, Fallout1NativeMapObject source) =>
        _walks.TryGetValue((map, source.Serial), out var row) ? row.Rotation :
            player.Actors?.Trait(map, source.Serial, 10, source.Rotation) ?? source.Rotation;
    internal void Rotate(string map, int serial, int rotation)
    { if (_walks.TryGetValue((map, serial), out var row)) _walks[(map, serial)] = row with { Rotation = rotation }; }
    internal ClassicActorWalk? Pose(int serial) => _walks.GetValueOrDefault((player.MapPath, serial));
    internal bool Visible(Fallout1NativeMapObject actor) => player.Actors.Visible(player.MapPath, actor);
    internal bool Moving(int serial) => Pose(serial) is { Remaining.Length: > 0, Failure: null };

    private Fallout1NativeFrmFrame[][] Frames(string path, string hash)
    {
        if (_frames.TryGetValue(path, out var result)) return result;
        var bytes = player.Catalog.Read(path, out _);
        if (ClassicPremadeReader.Hash(bytes) != hash) throw new InvalidDataException("Actor walk art changed.");
        var first = Fallout1NativeFrmReader.ReadFirstFrame(bytes);
        if (first.StoredFps == 0 || first.FramesPerDirection <= 0)
            throw new NotSupportedException("Actor walk requires an authored frame clock.");
        result = Enumerable.Range(0, 6).Select(direction => Enumerable.Range(0, first.FramesPerDirection)
            .Select(frame => Fallout1NativeFrmReader.ReadFrame(bytes, direction, frame)).ToArray()).ToArray();
        if (result.Any(direction => direction.Sum(frame => Math.Abs((int)frame.FrameX)) == 0 ||
            direction.Any(frame => frame.StoredFps != first.StoredFps || frame.FramesPerDirection != first.FramesPerDirection)))
            throw new InvalidDataException("Actor walk directions have inconsistent clocks or no source displacement.");
        _frames.Add(path, result); return result;
    }

    private sealed record Floor(ClassicMapNavigation Passages, Fallout1NativeMapObject[] Actors);
    private readonly Dictionary<int, Floor> _floors = [];
    internal void InvalidatePassages() => _floors.Clear();

    private Floor At(int elevation)
    {
        if (_floors.TryGetValue(elevation, out var floor)) return floor;
        var level = player.Level;
        var passages = new ClassicMapNavigation(level.Map, level.Objects, elevation,
            source => source.Prototype.ObjectType == 1 ? false : player.Doors.Blocks(source));
        var actors = level.Objects.TopLevelObjects.Where(source => source.Elevation == elevation &&
            source.Prototype.ObjectType == 1 && source.Tile >= 0 && (source.Flags & 0x11) == 0).ToArray();
        return _floors[elevation] = new(passages, actors);
    }

    private HashSet<int> Occupied(Floor floor, Fallout1NativeMapObject? mover)
    {
        var occupied = new HashSet<int>();
        foreach (var actor in floor.Actors)
        {
            if (actor.Serial == mover?.Serial || player.Combat.Dead(actor.Serial)) continue;
            var tile = Tile(player.MapPath, actor);
            occupied.Add(tile);
            if ((actor.Flags & 0x800) != 0) occupied.UnionWith(ClassicHexGrid.Neighbors(tile));
        }
        if (mover is not null && player.Elevation == mover.Elevation)
        {
            occupied.Add(player.Tile);
            if (player.Moving) occupied.Add(player.NextTile);
        }
        return occupied;
    }

    internal ClassicMapNavigation Passages => At(player.Elevation).Passages;

    internal ClassicMapNavigation PlayerNavigation()
    {
        var floor = At(player.Elevation);
        return new(floor.Passages, Occupied(floor, null));
    }

    private Func<int, bool> Clearance(Fallout1NativeMapObject mover)
    {
        var floor = At(mover.Elevation);
        var occupied = Occupied(floor, mover);
        bool Free(int tile) => floor.Passages.Walkable.Contains(tile) && !occupied.Contains(tile);
        if ((mover.Flags & 0x800) == 0) return Free;
        return tile => Free(tile) && ClassicHexGrid.Neighbors(tile).All(Free);
    }

    // A normal animate_move_obj_to_tile cannot interrupt a busy sequence.
    // Keep the incumbent walk and still commit the script's timer and roll.
    internal int BusyRequests { get; private set; }
    internal int UnreachableRequests { get; private set; }

    internal static int? ValidateRegistration(IReadOnlyList<ClassicIntMovement> movements,
        IReadOnlyList<ClassicIntAnimationCommand> commands)
    {
        if (commands.Count == 0) return null;
        if (commands.All(row => row.SuppressedByCombat) && movements.Count == 0) return null;
        var begin = commands.Count - 2;
        if (movements.Count == 0 && commands.All(row => !row.SuppressedByCombat && row.ObjectHandle == 0))
        {
            // A source condition can decline the walk after registration has
            // already opened. An earlier clear still takes effect.
            if (commands is [{ Command: 1, Parameter: 1 }, { Command: 3, Parameter: 0 }]) return null;
            if (commands is [{ Command: 2, Parameter: > 0 }, { Command: 1, Parameter: 1 }, { Command: 3, Parameter: 0 }]
                or [{ Command: 2, Parameter: > 0 }]) return commands[0].Parameter;
        }
        if (movements is not [var walk] || begin is not (0 or 1) ||
            commands.Any(row => row.SuppressedByCombat || row.ObjectHandle != 0) ||
            commands[begin] is not { Command: 1, Parameter: 1 } ||
            commands[^1] is not { Command: 3, Parameter: 0 } ||
            walk.PriorAnimationCommands != begin + 1 || walk.Speed != 0 || walk.DestinationElevation is not null ||
            (begin == 1 && (commands[0].Command != 2 || commands[0].Parameter != walk.ObjectHandle)))
            throw new NotSupportedException("Unsupported actor animation transaction. Commands=" +
                string.Join(",", commands.Select(row => $"{row.Command}/{row.Parameter}/{row.ObjectHandle}/{row.SuppressedByCombat}")) +
                " movements=" + string.Join(",", movements.Select(row => $"{row.ObjectHandle}/{row.Speed}/{row.PriorAnimationCommands}")));
        return begin == 1 ? walk.ObjectHandle : null;
    }

    internal Action Prepare(IReadOnlyList<ClassicIntMovement> movements, IReadOnlyList<ClassicIntAnimationCommand> commands)
    {
        var clear = ValidateRegistration(movements, commands);
        if (movements.Count == 0 && clear is null) return () => { };
        if (player.Combat.Active != false)
            throw new NotSupportedException("Script walk during combat requires its AP/turn movement owner.");
        if (movements.Count == 0 && clear is { } handle)
        {
            if (!player.Level.Objects.TopLevelObjects.Any(row => row.Serial + 1 == handle && row.Prototype.ObjectType == 1))
                throw new NotSupportedException("Actor animation clear requires a source critter.");
            var key = (player.MapPath, handle - 1);
            if (!_walks.TryGetValue(key, out var previous)) return () => { };
            var stopped = previous with
            {
                Remaining = [],
                Destination = previous.Tile,
                Fraction = 0,
                Frame = 0,
                FrameSeconds = 0,
                Failure = null,
                Started = false
            };
            return () => { _walks[key] = stopped; Changed?.Invoke(); };
        }
        var busy = 0;
        var unreachable = 0;
        var prepared = new Dictionary<(string, int), ClassicActorWalk>();
        foreach (var command in movements)
        {
            var source = player.Level.Objects.TopLevelObjects.SingleOrDefault(row => row.Serial + 1 == command.ObjectHandle)
                ?? throw new InvalidDataException("Script walk target is absent from the active MAP.");
            // MAP timers run for every resident elevation. A walk stays on
            // the mover's floor even while the player's camera is elsewhere.
            if (source.Prototype.ObjectType != 1 || !player.Level.Map.Elevations.ContainsKey(source.Elevation) ||
                (source.Flags & 1) != 0 || command.Speed != 0 || command.DestinationElevation is not null || command.DestinationTile is < 0 or >= ClassicHexGrid.Count)
                throw new NotSupportedException("Script movement requires a visible critter walking on its source floor.");
            if (player.Combat.Injuries(player.MapPath, source.Serial) != 0 || ClassicCritterInstance.Read(source) is { Results: not 0 } or { Dead: true } || ((source.Fid >> 16) & 0xff) != 0)
                throw new NotSupportedException("Actor status or stored action requires its own locomotion admission.");
            var key = (player.MapPath, source.Serial);
            // CLEAR cancels the pending motion at its last authoritative tile.
            // Build and validate the entire replacement before publishing it.
            if (prepared.ContainsKey(key))
                throw new NotSupportedException("Multiple walk commands for the same actor require ordered animation registration.");
            var tile = Tile(player.MapPath, source);
            if (command.SourceTile != tile || player.Combat.Dead(source.Serial))
                throw new InvalidOperationException("Actor walk source pose is stale or dead.");
            if (Moving(source.Serial) && clear != command.ObjectHandle)
            { busy++; continue; }
            var fid = (source.Fid & ~0x00ff0000u) | 0x00010000u;
            var path = ClassicArtCache.ResolveCritter(path => player.Catalog.Read(path, out _), fid, 0).Path;
            if (!path.EndsWith(".frm", StringComparison.OrdinalIgnoreCase))
                throw new NotSupportedException("Split-direction walking requires a retained per-direction art identity.");
            var bytes = player.Catalog.Read(path, out _); var hash = ClassicPremadeReader.Hash(bytes);
            Frames(path, hash);
            var walkable = Clearance(source);
            var route = ClassicHexGrid.Path(tile, command.DestinationTile, walkable);
            var refused = tile != command.DestinationTile && route.Length == 0;
            var obstacle = refused && At(source.Elevation).Passages.Blocked.Contains(command.DestinationTile)
                ? ObstacleAt(player.Level, source.Elevation, command.DestinationTile) : null;
            // Without a route the source animation ends before its first step.
            // The script continues; only the count records the refused walk.
            var stranded = refused && obstacle is null;
            if (stranded) unreachable++;
            prepared.Add(key, new(player.MapPath, player.Level.Sha256, source.Serial, source.Pid, source.Fid,
                tile, source.Elevation, route.Length == 0 ? Rotation(player.MapPath, source) : ClassicHexGrid.Rotation(tile, route[0]),
                stranded ? tile : command.DestinationTile, path, hash, route, 0, 0, 0, null, false, obstacle));
        }
        return () =>
        {
            BusyRequests += busy;
            UnreachableRequests += unreachable;
            foreach (var (key, value) in prepared) _walks[key] = value;
        };
    }

    internal void Advance(double seconds)
    {
        if (!double.IsFinite(seconds) || seconds < 0) throw new ArgumentOutOfRangeException(nameof(seconds));
        foreach (var key in _walks.Keys.Where(key => key.Map == player.MapPath).ToArray())
        {
            var row = _walks[key];
            if (row.Failure is not null || row.Remaining.Length == 0) continue;
            if (!row.Started) { _walks[key] = row with { Started = true }; continue; }
            if (player.Combat.Dead(row.Serial))
            { _walks[key] = row with { Remaining = [], Destination = row.Tile, Fraction = 0, Frame = 0, FrameSeconds = 0 }; Changed?.Invoke(); continue; }
            if (player.Combat.Active != false) continue;
            var frames = Frames(row.Path, row.PathSha256); var elapsed = row.FrameSeconds + seconds;
            if (elapsed < 1.0 / frames[row.Rotation][row.Frame].StoredFps)
            { _walks[key] = row with { FrameSeconds = elapsed }; continue; }
            var source = At(row.Elevation).Actors.SingleOrDefault(item => item.Serial == row.Serial) ??
                player.Level.Objects.TopLevelObjects.Single(item => item.Serial == row.Serial);
            var free = Clearance(source);
            while (elapsed >= 1.0 / frames[row.Rotation][row.Frame].StoredFps && row.Remaining.Length != 0)
            {
                if (!free(row.Remaining[0]))
                {
                    var rerouted = ClassicHexGrid.Path(row.Tile, row.Destination, free);
                    if (rerouted.Length == 0)
                    {
                        row = row with
                        {
                            Failure = "A live blocker prevented this walk.",
                            Remaining = [],
                            Frame = 0,
                            Fraction = 0
                        };
                        break;
                    }
                    row = row with
                    {
                        Remaining = rerouted,
                        Rotation = ClassicHexGrid.Rotation(row.Tile, rerouted[0]),
                        Fraction = 0,
                        Frame = 0
                    };
                }
                var frame = frames[row.Rotation][row.Frame]; elapsed -= 1.0 / frame.StoredFps;
                var fraction = row.Fraction + Math.Abs((int)frame.FrameX) / (row.Rotation is 1 or 4 ? 32.0 : 16.0);
                while (fraction >= 1 && row.Remaining.Length != 0)
                {
                    row = row with { Tile = row.Remaining[0], Remaining = row.Remaining[1..] }; fraction -= 1;
                    if (row.Remaining.Length != 0) row = row with { Rotation = ClassicHexGrid.Rotation(row.Tile, row.Remaining[0]) };
                    _walks[key] = row; player.Combat.PublishActorLocation(row.Serial, row.Tile, row.Rotation); Changed?.Invoke();
                    if (row.Remaining.Length != 0 && !free(row.Remaining[0])) { fraction = 0; break; }
                }
                row = row with
                {
                    Fraction = row.Remaining.Length == 0 || row.Failure is not null ? 0 : fraction,
                    Frame = row.Remaining.Length == 0 ? 0 : (row.Frame + 1) % frames[row.Rotation].Length
                };
                if (row.Failure is not null) break;
            }
            _walks[key] = row with { FrameSeconds = row.Remaining.Length == 0 ? 0 : elapsed };
        }
    }

    internal ClassicActorWalk[] Save() => _walks.Values.Select(row => row with { Remaining = [.. row.Remaining] }).ToArray();
    internal void Restore(ClassicActorWalk[] saved)
    {
        foreach (var row in saved)
        {
            var level = player.Residents.Load(row.Map);
            var source = level.Objects.TopLevelObjects.Single(item => item.Serial == row.Serial);
            var frames = Frames(row.Path, row.PathSha256);
            var expectedPath = ClassicArtCache.ResolveCritter(path => player.Catalog.Read(path, out _),
                (source.Fid & ~0x00ff0000u) | 0x00010000u, 0).Path;
            if (level.Sha256 != row.MapSha256 || source.Prototype.ObjectType != 1 || source.Pid != row.Pid || source.Fid != row.Fid || source.Elevation != row.Elevation ||
                row.Path != expectedPath || row.Remaining is null || row.Destination is < 0 or >= ClassicHexGrid.Count ||
                row.Tile is < 0 or >= ClassicHexGrid.Count || row.Rotation is < 0 or >= 6 ||
                !double.IsFinite(row.Fraction) || row.Fraction is < 0 or >= 1 || !double.IsFinite(row.FrameSeconds) ||
                row.FrameSeconds < 0 || row.Frame < 0 || row.Frame >= frames[row.Rotation].Length ||
                row.FrameSeconds >= 1.0 / frames[row.Rotation][row.Frame].StoredFps && row.Failure is null ||
                !row.Started && (row.Fraction != 0 || row.Frame != 0 || row.FrameSeconds != 0) ||
                row.Remaining.Length == 0 && (row.Fraction != 0 || row.Frame != 0 || row.FrameSeconds != 0) ||
                row.Remaining.Length != 0 && row.Rotation != ClassicHexGrid.Rotation(row.Tile, row.Remaining[0]) ||
                row.ObstacleSerial is { } blocker && (row.Tile == row.Destination || row.Failure is not null || row.Started ||
                    row.Remaining.Length != 0 || ObstacleAt(level, row.Elevation, row.Destination) != blocker) ||
                row.Failure is not null && row.Remaining.Length != 0 ||
                row.Failure is null && row.ObstacleSerial is null && (row.Remaining.Length == 0 ? row.Tile : row.Remaining[^1]) != row.Destination ||
                row.Remaining.Prepend(row.Tile).Zip(row.Remaining).Any(pair => ClassicHexGrid.Distance(pair.First, pair.Second) != 1) ||
                !_walks.TryAdd((row.Map, row.Serial), row with { Remaining = [.. row.Remaining] }))
                throw new InvalidDataException("Actor walk source, clock or route receipt is invalid.");
        }
    }
}
