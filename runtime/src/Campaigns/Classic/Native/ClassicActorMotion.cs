using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicActorWalk(string Map, string MapSha256, int Serial, int Pid,
    uint Fid, int Tile, int Elevation, int Rotation, int Destination, string Path, string PathSha256,
    int[] Remaining, double Fraction, int Frame, double FrameSeconds, bool Started, int? ObstacleSerial = null)
{
    /// <summary>Part of a combat turn, so the fight does not pause it.</summary>
    public bool Marching { get; init; }
}

/// <summary>Source script walking owns the live hex and FRM clock; presentation only consumes it.</summary>
internal sealed class ClassicActorMotion(ClassicPlayerSession player)
{
    private readonly Dictionary<(string Map, int Serial), ClassicActorWalk> _walks = [];
    private readonly Dictionary<string, Fallout1NativeFrmFrame[][]> _frames = new(StringComparer.Ordinal);
    internal event Action? Changed;
    internal IReadOnlyList<string> Failures => player.Sequences?.Failures ?? [];
    internal void Halt(int serial)
    {
        var key = (player.MapPath, serial);
        if (!_walks.TryGetValue(key, out var row) || row.Remaining.Length == 0) return;
        _walks[key] = row with { Remaining = [], Destination = row.Tile, Fraction = 0, Frame = 0, FrameSeconds = 0, Started = false };
        Changed?.Invoke();
    }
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

    /// <summary>How many hexes something takes up on each side of its middle.</summary>
    internal static int Breadth(Fallout1NativeMapObject source) => (source.Flags & 0x800) != 0 ? 1 : 0;
    /// <summary>How far a hex is from the nearest one that something takes up.</summary>
    internal int Apart(int tile, Fallout1NativeMapObject source) => Math.Max(0, ClassicHexGrid.Distance(tile, CurrentTile(source)) - Breadth(source));
    /// <summary>The hexes from which something is within reach of a hand.</summary>
    internal IEnumerable<int> Beside(Fallout1NativeMapObject source) =>
        Enumerable.Range(1, 1 + Breadth(source)).SelectMany(steps => ClassicHexGrid.Ring(CurrentTile(source), steps));

    internal void Relocate(Fallout1NativeMapObject source, int tile)
    {
        var key = (player.MapPath, source.Serial);
        if (_walks.TryGetValue(key, out var walk))
            _walks[key] = walk with { Tile = tile, Remaining = [], Destination = tile, Fraction = 0, Frame = 0, FrameSeconds = 0, Started = false, ObstacleSerial = null };
    }
    internal void Forget(string map, int serial) => _walks.Remove((map, serial));
    internal int Rotation(string map, Fallout1NativeMapObject source) =>
        _walks.TryGetValue((map, source.Serial), out var row) ? row.Rotation :
            player.Actors?.Trait(map, source.Serial, 10, source.Rotation) ?? source.Rotation;
    internal void Rotate(string map, int serial, int rotation)
    {
        if (_walks.TryGetValue((map, serial), out var row)) _walks[(map, serial)] = row with { Rotation = rotation };
    }
    internal ClassicActorWalk? Pose(int serial) => _walks.GetValueOrDefault((player.MapPath, serial));
    internal bool Visible(Fallout1NativeMapObject actor) => player.Actors.Visible(player.MapPath, actor);
    internal bool Moving(int serial) => Pose(serial) is { Remaining.Length: > 0 };

    private Fallout1NativeFrmFrame[][] Frames(string path, string hash)
    {
        if (_frames.TryGetValue(path, out var result)) return result;
        var bytes = player.Catalog.Read(path, out _);
        if (ClassicPremadeReader.Hash(bytes) != hash) throw new InvalidDataException("Actor walk art changed.");
        var first = Fallout1NativeFrmReader.ReadFirstFrame(bytes);
        if (first.FramesPerDirection <= 0)
            throw new NotSupportedException("Actor walk requires an authored frame clock.");
        result = Enumerable.Range(0, 6).Select(direction => Enumerable.Range(0, first.FramesPerDirection)
            .Select(frame => Fallout1NativeFrmReader.ReadFrame(bytes, direction, frame)).ToArray()).ToArray();
        if (result.Any(direction => direction.Sum(frame => Math.Abs((int)frame.FrameX)) == 0 ||
            direction.Any(frame => frame.StoredFps != first.StoredFps || frame.FramesPerDirection != first.FramesPerDirection)))
            throw new InvalidDataException("Actor walk directions have inconsistent clocks or no source displacement.");
        _frames.Add(path, result);
        return result;
    }

    // Doors a character can open for itself do not stand in the way of its route.
    private sealed record Floor(ClassicMapNavigation Passages, ClassicMapNavigation ThroughDoors, Fallout1NativeMapObject[] Actors);
    private readonly Dictionary<int, Floor> _floors = [];
    internal void InvalidatePassages() => _floors.Clear();

    private Floor At(int elevation)
    {
        if (_floors.TryGetValue(elevation, out var floor)) return floor;
        var level = player.Level;
        var passages = new ClassicMapNavigation(level.Map, level.Objects, elevation,
            source => source.Prototype.ObjectType == 1 ? false : player.Doors.Blocks(source));
        var through = new ClassicMapNavigation(level.Map, level.Objects, elevation,
            source => source.Prototype.ObjectType == 1 || player.Doors.Openable(source) && !_refusedDoors.Contains((level.Path, source.Serial)) ? false : player.Doors.Blocks(source));
        var actors = level.Objects.TopLevelObjects.Where(source => source.Elevation == elevation &&
            source.Prototype.ObjectType == 1 && source.Tile >= 0 && (source.Flags & 0x11) == 0).ToArray();
        return _floors[elevation] = new(passages, through, actors);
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

    /// <summary>Whether a walk to this hex would start at all.</summary>
    internal bool CanWalk(int handle, int destination)
    {
        if (handle == int.MaxValue) return Starts(player.Tile, player.Walkable.Contains);
        var source = player.Level.Objects.TopLevelObjects.SingleOrDefault(row => row.Serial == handle - 1 && row.Prototype.ObjectType == 1);
        return source is not null && !player.Combat.Dead(source.Serial) &&
            Starts(CurrentTile(source), Clearance(source));
        // Walking up to an occupied neighbour is a walk of no steps, but it still starts.
        bool Starts(int tile, Func<int, bool> canEnter) => tile != destination &&
            (Route(tile, destination, canEnter).Length != 0 || !canEnter(destination) && ClassicHexGrid.Distance(tile, destination) == 1);
    }

    /// <summary>The way to a hex. When something stands on it the walk ends on the hex before.</summary>
    private static int[] Route(int from, int to, Func<int, bool> canEnter)
    {
        if (to is < 0 or >= ClassicHexGrid.Count) return [];
        // Whoever shares a hex with something else can still leave it.
        var path = ClassicHexGrid.Path(from, to, tile => tile == to || tile == from || canEnter(tile));
        return path.Length == 0 || canEnter(to) ? path : path[..^1];
    }

    internal void HaltAll()
    {
        foreach (var key in _walks.Keys.Where(key => key.Map == player.MapPath).ToArray()) Halt(key.Serial);
    }

    /// <summary>Walks a combatant along hexes its action points already paid for.</summary>
    internal void March(int serial, int[] route)
    {
        var source = player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
        var tile = Tile(player.MapPath, source);
        foreach (var animation in new uint[] { 0x00130000, 0x00010000 })
        {
            try
            {
                var path = ClassicArtCache.ResolveCritter(name => player.Catalog.Read(name, out _), player.Inventory.ResidentArt(source) & ~0x00ff0000u | animation, 0).Path;
                var hash = ClassicPremadeReader.Hash(player.Catalog.Read(path, out _));
                Frames(path, hash);
                _walks[(player.MapPath, serial)] = new(player.MapPath, player.Level.Sha256, source.Serial, source.Pid, source.Fid, tile, source.Elevation,
                    ClassicHexGrid.Rotation(tile, route[0]), route[^1], path, hash, route, 0, 0, 0, false)
                { Marching = true };
                return;
            }
            catch (Exception error) when (error is FileNotFoundException or NotSupportedException or InvalidDataException) { }
        }
        // A creature with no walking art still changes hexes.
        player.Actors.PreparePlacement(source, new(serial + 1, source.Pid, route[^1], source.Elevation, true))();
    }

    // Doors that stayed shut when a character tried them.
    private readonly HashSet<(string Map, int Serial)> _refusedDoors = [];
    private readonly Dictionary<int, bool> _opensDoors = [];

    /// <summary>People and robots work doors; animals and geckos do not.</summary>
    private bool OpensDoors(Fallout1NativeMapObject mover)
    {
        const int bodyType = 400, killType = 408, animal = 1, gecko = 15;
        if (_opensDoors.TryGetValue(mover.Pid, out var known)) return known;
        var bytes = mover.Prototype.LogicalPath is { } path ? player.Catalog.Read(path, out _) : [];
        int Word(int offset) => System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(offset));
        return _opensDoors[mover.Pid] = bytes.Length >= killType + 4 && Word(bodyType) != animal && Word(killType) != gecko;
    }

    internal Func<int, bool> Clearance(Fallout1NativeMapObject mover)
    {
        var floor = At(mover.Elevation);
        var occupied = Occupied(floor, mover);
        var passages = OpensDoors(mover) ? floor.ThroughDoors : floor.Passages;
        bool Free(int tile) => passages.Walkable.Contains(tile) && !occupied.Contains(tile);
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
        // Turns own every step of a fight; a script cannot walk anyone until it is over.
        if (player.Combat.Active == true) return () => { };
        if (movements.Count == 0 && clear is { } handle)
        {
            if (!player.Level.Objects.TopLevelObjects.Any(row => row.Serial + 1 == handle && row.Prototype.ObjectType == 1))
                return () => player.Sequences.Stop(handle);
            var key = (player.MapPath, handle - 1);
            if (!_walks.TryGetValue(key, out var previous)) return () => { };
            var stopped = previous with
            {
                Remaining = [],
                Destination = previous.Tile,
                Fraction = 0,
                Frame = 0,
                FrameSeconds = 0,
                Started = false,
                ObstacleSerial = null
            };
            return () =>
            {
                _walks[key] = stopped;
                Changed?.Invoke();
            };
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
                command.Speed is not (0 or 1) || command.DestinationElevation is not null)
                throw new NotSupportedException("Script movement requires a critter walking on its source floor.");
            if (command.DestinationTile is < 0 or >= ClassicHexGrid.Count)
            {
                unreachable++;
                continue;
            }
            // Nobody walks while lying down.
            if ((player.Combat.Injuries(player.MapPath, source.Serial) & (ClassicHitFlags.KnockedOut | ClassicHitFlags.KnockedDown)) != 0)
            {
                unreachable++;
                continue;
            }
            var key = (player.MapPath, source.Serial);
            // CLEAR cancels the pending motion at its last authoritative tile.
            // Build and validate the entire replacement before publishing it.
            // The first walk that can start keeps its character busy; later ones are declined.
            if (prepared.TryGetValue(key, out var earlier) && earlier.Remaining.Length != 0)
            {
                busy++;
                continue;
            }
            // The dead decline. Everybody else sets out from where the event left them.
            if (player.Combat.Dead(source.Serial))
            {
                unreachable++;
                continue;
            }
            var tile = command.SourceTile;
            if (Moving(source.Serial) && clear != command.ObjectHandle)
            {
                busy++;
                continue;
            }
            var gait = player.Inventory.ResidentArt(source) & ~0x00ff0000u;
            string path;
            // Those without a running gait walk, and those never drawn walking stay put.
            try
            {
                path = ClassicArtCache.ResolveCritter(path => player.Catalog.Read(path, out _), gait | (command.Speed == 1 ? 0x00130000u : 0x00010000u), 0).Path;
            }
            catch (FileNotFoundException)
            {
                try { path = ClassicArtCache.ResolveCritter(path => player.Catalog.Read(path, out _), gait | 0x00010000u, 0).Path; }
                catch (FileNotFoundException)
                {
                    unreachable++;
                    continue;
                }
            }
            if (!path.EndsWith(".frm", StringComparison.OrdinalIgnoreCase))
                throw new NotSupportedException("Split-direction walking requires a retained per-direction art identity.");
            var bytes = player.Catalog.Read(path, out _);
            var hash = ClassicPremadeReader.Hash(bytes);
            Frames(path, hash);
            var walkable = Clearance(source);
            var route = Route(tile, command.DestinationTile, walkable);
            var refused = tile != command.DestinationTile && route.Length == 0;
            var obstacle = refused && At(source.Elevation).Passages.Blocked.Contains(command.DestinationTile)
                ? ObstacleAt(player.Level, source.Elevation, command.DestinationTile) : null;
            // Without a route the source animation ends before its first step.
            // The script continues; only the count records the refused walk.
            var stranded = refused && obstacle is null;
            if (stranded) unreachable++;
            prepared[key] = new(player.MapPath, player.Level.Sha256, source.Serial, source.Pid, source.Fid,
                tile, source.Elevation, route.Length == 0 ? Rotation(player.MapPath, source) : ClassicHexGrid.Rotation(tile, route[0]),
                stranded ? tile : route.Length != 0 ? route[^1] : command.DestinationTile, path, hash, route, 0, 0, 0, false, obstacle);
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
            if (row.Remaining.Length == 0) continue;
            if (!row.Started)
            {
                _walks[key] = row with { Started = true };
                continue;
            }
            if (player.Combat.Dead(row.Serial))
            {
                _walks[key] = row with { Remaining = [], Destination = row.Tile, Fraction = 0, Frame = 0, FrameSeconds = 0 };
                Changed?.Invoke();
                continue;
            }
            if (player.Combat.Active != false && !row.Marching) continue;
            var frames = Frames(row.Path, row.PathSha256);
            var elapsed = row.FrameSeconds + seconds;
            if (elapsed < 1.0 / frames[row.Rotation][row.Frame].FramesPerSecond)
            {
                _walks[key] = row with { FrameSeconds = elapsed };
                continue;
            }
            var source = At(row.Elevation).Actors.SingleOrDefault(item => item.Serial == row.Serial) ??
                player.Level.Objects.TopLevelObjects.Single(item => item.Serial == row.Serial);
            var free = Clearance(source);
            while (elapsed >= 1.0 / frames[row.Rotation][row.Frame].FramesPerSecond && row.Remaining.Length != 0)
            {
                if (!free(row.Remaining[0]))
                {
                    var rerouted = ClassicHexGrid.Path(row.Tile, row.Destination, free);
                    if (rerouted.Length == 0)
                    {
                        // Somebody took the only way on. The walk ends here, like one that never had a way.
                        UnreachableRequests++;
                        row = row with { Remaining = [], Destination = row.Tile, Frame = 0, Fraction = 0 };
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
                if (player.Doors.ShutAt(row.Elevation, row.Remaining[0]) is { } door)
                {
                    // It waits for the door to swing open; one that will not is an obstacle from now on.
                    if (!player.Doors.OpenFor(door, row.Serial))
                    {
                        _refusedDoors.Add((player.MapPath, door));
                        InvalidatePassages();
                        free = Clearance(source);
                    }
                    elapsed = 0;
                    break;
                }
                var frame = frames[row.Rotation][row.Frame];
                elapsed -= 1.0 / frame.FramesPerSecond;
                var fraction = row.Fraction + Math.Abs((int)frame.FrameX) / (row.Rotation is 1 or 4 ? 32.0 : 16.0);
                while (fraction >= 1 && row.Remaining.Length != 0)
                {
                    row = row with { Tile = row.Remaining[0], Remaining = row.Remaining[1..] };
                    fraction -= 1;
                    if (row.Remaining.Length != 0) row = row with { Rotation = ClassicHexGrid.Rotation(row.Tile, row.Remaining[0]) };
                    _walks[key] = row;
                    Changed?.Invoke();
                    if (row.Remaining.Length != 0 && !free(row.Remaining[0]))
                    {
                        fraction = 0;
                        break;
                    }
                }
                row = row with
                {
                    Fraction = row.Remaining.Length == 0 ? 0 : fraction,
                    Frame = row.Remaining.Length == 0 ? 0 : (row.Frame + 1) % frames[row.Rotation].Length
                };
            }
            _walks[key] = row with { FrameSeconds = row.Remaining.Length == 0 ? 0 : elapsed };
        }
    }

    internal ClassicActorWalk[] Save() => _walks.Values.Select(row => row with { Remaining = [.. row.Remaining] }).ToArray();
    internal void Restore(ClassicActorWalk[] saved)
    {
        foreach (var stored in saved)
        {
            // Older games name a place that was never reached, or what blocked a walk that was called off since.
            var over = stored.Remaining is { Length: 0 } && (stored.ObstacleSerial is null || stored.Destination == stored.Tile);
            var row = over ? stored with { Destination = stored.Tile, ObstacleSerial = null } : stored;
            var level = player.Residents.Load(row.Map);
            var source = level.Objects.TopLevelObjects.Single(item => item.Serial == row.Serial);
            var frames = Frames(row.Path, row.PathSha256);
            if (level.Sha256 != row.MapSha256 || source.Prototype.ObjectType != 1 || source.Pid != row.Pid || source.Fid != row.Fid || source.Elevation != row.Elevation ||
                row.Remaining is null || row.Destination is < 0 or >= ClassicHexGrid.Count ||
                row.Tile is < 0 or >= ClassicHexGrid.Count || row.Rotation is < 0 or >= 6 ||
                !double.IsFinite(row.Fraction) || row.Fraction is < 0 or >= 1 || !double.IsFinite(row.FrameSeconds) ||
                row.FrameSeconds < 0 || row.Frame < 0 || row.Frame >= frames[row.Rotation].Length ||
                row.FrameSeconds >= 1.0 / frames[row.Rotation][row.Frame].FramesPerSecond ||
                !row.Started && (row.Fraction != 0 || row.Frame != 0 || row.FrameSeconds != 0) ||
                row.Remaining.Length == 0 && (row.Fraction != 0 || row.Frame != 0 || row.FrameSeconds != 0) ||
                row.Remaining.Length != 0 && row.Rotation != ClassicHexGrid.Rotation(row.Tile, row.Remaining[0]) ||
                row.ObstacleSerial is { } blocker && (row.Tile == row.Destination || row.Started ||
                    row.Remaining.Length != 0 || ObstacleAt(level, row.Elevation, row.Destination) != blocker) ||
                row.ObstacleSerial is null && (row.Remaining.Length == 0 ? row.Tile : row.Remaining[^1]) != row.Destination ||
                row.Remaining.Prepend(row.Tile).Zip(row.Remaining).Any(pair => ClassicHexGrid.Distance(pair.First, pair.Second) != 1) ||
                !_walks.TryAdd((row.Map, row.Serial), row with { Remaining = [.. row.Remaining] }))
                throw new InvalidDataException("Actor walk source, clock or route receipt is invalid.");
        }
    }
}
