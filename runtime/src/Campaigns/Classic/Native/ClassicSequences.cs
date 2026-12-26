using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One registered animation. Delay -1 waits for the previous step; otherwise it counts ticks from that step's start.</summary>
internal sealed record ClassicSequenceStep(int Kind, int Handle, int Value, int Delay, string? Sound = null);
internal sealed record ClassicRunningStep(int Handle, int Animation, bool Reverse, double Elapsed, bool Walking);
internal sealed record ClassicSequence(string Map, ClassicSequenceStep[] Steps, int Next, double SinceStart, ClassicRunningStep[] Running);
internal sealed record ClassicHeldPose(string Map, int Serial, int Animation, bool Reverse);
internal sealed record ClassicSequenceSave(ClassicSequence[] Sequences, ClassicHeldPose[] Held);

/// <summary>Ordered script animations of characters and scenery. Gameplay owns their clock; sprites and bodies read the pose.</summary>
internal sealed class ClassicSequences(ClassicPlayerSession player)
{
    internal const int Begin = 1, Clear = 2, End = 3, Forever = 4, Animate = 5, AnimateReversed = 6, MoveToObject = 7, Run = 8, Sound = 9, Walk = 10, RunToObject = 11, SetFrame = 12;
    private const int Stand = 0, RunningArt = 19;
    private readonly List<ClassicSequence> _active = [];
    private readonly Dictionary<(string Map, int Serial), ClassicHeldPose> _held = [];
    private readonly Dictionary<(string Map, int Serial, int Animation), ClassicActionClip?> _clips = [];
    private readonly List<string> _failures = [];
    internal IReadOnlyList<string> Failures => _failures;
    internal int BusyRequests { get; private set; }

    /// <summary>Whether an event needs ordered steps instead of one plain walk or scenery loop.</summary>
    internal static bool Owns(IReadOnlyList<ClassicIntAnimationCommand> commands, IReadOnlyList<ClassicIntMovement> movements, bool actorEvent)
    {
        if (commands.Any(row => row.Command > Forever) || movements.Any(row => row.Speed is not (null or 0) || row.Delay != -1 || row.ObjectHandle == int.MaxValue)) return true;
        if (!actorEvent) return movements.Any(row => row.PriorAnimationCommands != 0);
        try
        {
            ClassicActorMotion.ValidateRegistration(movements, commands);
            return false;
        }
        catch (NotSupportedException) { return true; }
    }

    internal bool Busy(int handle) => _active.Any(row => row.Map == player.MapPath && Involves(row, handle));
    private static bool Involves(ClassicSequence row, int handle) => row.Running.Any(step => step.Handle == handle) ||
        row.Steps.Skip(row.Next).Any(step => step.Handle == handle && step.Kind != Sound);

    internal Action Prepare(IReadOnlyList<ClassicIntAnimationCommand> commands, IReadOnlyList<ClassicIntMovement> movements)
    {
        var sequences = new List<ClassicSequenceStep[]>();
        var cleared = new List<int>();
        List<ClassicSequenceStep>? open = null;
        void Add(ClassicSequenceStep step)
        {
            if (step.Handle != int.MaxValue && !player.Level.Objects.TopLevelObjects.Any(row => row.Serial == step.Handle - 1))
                return; // Whatever left the map has nothing to play.
            if (open is not null) open.Add(step); else sequences.Add([step]);
        }
        for (var index = 0; index <= commands.Count; index++)
        {
            foreach (var move in movements.Where(row => Math.Min(row.PriorAnimationCommands, commands.Count) == index))
                Add(new(move.Speed is null or 0 ? Walk : Run, move.ObjectHandle, move.DestinationTile, move.Delay));
            if (index == commands.Count || commands[index] is not { SuppressedByCombat: false } command) continue;
            switch (command.Command)
            {
                case Begin:
                    if (open is not null) throw new NotSupportedException("Animation registration is nested.");
                    open = [];
                    break;
                case End:
                    if (open is { Count: > 0 }) sequences.Add([.. open]);
                    open = null;
                    break;
                case Clear:
                    cleared.Add(command.Parameter);
                    break;
                case >= Forever and <= SetFrame:
                    Add(new(command.Command, command.ObjectHandle, command.Parameter, command.Delay, command.Sound));
                    break;
                default: throw new NotSupportedException("Animation command has no native owner.");
            }
        }
        if (open is not null) throw new NotSupportedException("Animation registration stays open after its event.");
        foreach (var name in sequences.SelectMany(row => row).Where(row => row.Kind == Sound).Select(row => row.Sound!)) _ = player.Sounds.Prepare([name]);
        return () =>
        {
            foreach (var handle in cleared) Stop(handle);
            foreach (var steps in sequences)
            {
                if (steps.Any(step => step.Kind != Sound && (Busy(step.Handle) || player.ActorMotion.Moving(step.Handle - 1))))
                {
                    BusyRequests++;
                    continue;
                }
                _active.Add(new(player.MapPath, steps, 0, 0, []));
            }
        };
    }

    internal void Stop(int handle)
    {
        _active.RemoveAll(row => row.Map == player.MapPath && Involves(row, handle));
        if (handle != int.MaxValue) player.ActorMotion.Halt(handle - 1);
    }

    /// <summary>The next step starts once its delay or its predecessor is over.</summary>
    internal void Advance(double seconds)
    {
        if (!double.IsFinite(seconds) || seconds < 0) throw new ArgumentOutOfRangeException(nameof(seconds));
        if (player.CombatActive?.Invoke() == true) return;
        for (var index = _active.Count - 1; index >= 0; index--)
        {
            var row = _active[index];
            if (row.Map != player.MapPath)
            {
                _active.RemoveAt(index);
                continue;
            }
            var running = new List<ClassicRunningStep>();
            foreach (var step in row.Running)
            {
                if (step.Walking)
                {
                    if (step.Handle == int.MaxValue ? player.Moving : player.ActorMotion.Moving(step.Handle - 1)) running.Add(step);
                    continue;
                }
                if (Object(step.Handle) is { Prototype.ObjectType: not 1 })
                {
                    if (player.Animations.Playing(step.Handle - 1)) running.Add(step);
                    continue;
                }
                var elapsed = step.Elapsed + seconds;
                if (Clip(step.Handle, step.Animation) is { } clip && elapsed < clip.Duration)
                {
                    running.Add(step with { Elapsed = elapsed });
                    continue;
                }
                Hold(step);
            }
            row = row with { Running = [.. running], SinceStart = row.SinceStart + seconds };
            while (row.Next < row.Steps.Length)
            {
                var step = row.Steps[row.Next];
                if (step.Delay < 0 ? row.Running.Length != 0 : row.SinceStart < step.Delay / 10.0) break;
                ClassicRunningStep? started = null;
                try { started = Start(step); }
                catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException)
                { Fail($"Object {step.Handle - 1} animation: {error.Message}"); }
                row = row with { Next = row.Next + 1, SinceStart = 0, Running = started is null ? row.Running : [.. row.Running, started] };
            }
            if (row.Next == row.Steps.Length && row.Running.Length == 0) _active.RemoveAt(index); else _active[index] = row;
        }
    }

    internal int MissingPoses { get; private set; }
    private void Fail(string message)
    {
        if (!_failures.Contains(message)) _failures.Add(message);
    }
    private Fallout1NativeMapObject? Object(int handle) => handle == int.MaxValue ? null
        : player.Level.Objects.TopLevelObjects.Single(row => row.Serial == handle - 1);

    private ClassicRunningStep? Start(ClassicSequenceStep step)
    {
        switch (step.Kind)
        {
            case Sound:
                player.Sounds.Commit(player.Sounds.Prepare([step.Sound!]));
                return null;
            case Walk or Run or MoveToObject or RunToObject:
                {
                    if (step.Handle == int.MaxValue)
                    {
                        var goal = step.Kind is Walk or Run ? step.Value : ClassicHexGrid.Neighbors(player.ActorMotion.CurrentTile(Object(step.Value)!))
                            .Where(player.Walkable.Contains).OrderBy(tile => ClassicHexGrid.Distance(player.Tile, tile)).DefaultIfEmpty(player.Tile).First();
                        return player.RequestMove(goal) ? new(step.Handle, 1, false, 0, true) : null;
                    }
                    var actor = Object(step.Handle)!;
                    var target = step.Kind is Walk or Run ? step.Value : Beside(actor, step.Value);
                    if (target < 0) return null;
                    _held.Remove((player.MapPath, actor.Serial));
                    try
                    {
                        player.ActorMotion.Prepare([new(step.Handle, player.ActorMotion.CurrentTile(actor), target, step.Kind is Run or RunToObject ? 1 : 0)], [])();
                    }
                    catch (FileNotFoundException)
                    {
                        MissingPoses++;
                        return null;
                    }
                    return new(step.Handle, 1, false, 0, true);
                }
            case Forever or Animate or AnimateReversed or SetFrame when Object(step.Handle) is { Prototype.ObjectType: not 1 } scenery:
                if (step.Kind == SetFrame)
                {
                    player.Animations.SetFrame(scenery.Serial, step.Value);
                    return null;
                }
                if (step.Kind == Forever)
                {
                    player.Animations.Repeat(scenery.Serial);
                    return null;
                }
                player.Animations.PlayOnce(scenery.Serial, step.Kind == AnimateReversed);
                return new(step.Handle, step.Value, step.Kind == AnimateReversed, 0, false);
            case Animate or AnimateReversed:
                if (step.Handle == int.MaxValue) return Clip(step.Handle, step.Value) is null ? null : new(step.Handle, step.Value, step.Kind == AnimateReversed, 0, false);
                // The original skips a pose its art was never drawn for.
                if (Clip(step.Handle, step.Value) is null)
                {
                    MissingPoses++;
                    return null;
                }
                return new(step.Handle, step.Value, step.Kind == AnimateReversed, 0, false);
            default: throw new NotSupportedException($"animation request {step.Kind} has no character owner.");
        }
    }

    private int Beside(Fallout1NativeMapObject actor, int targetHandle)
    {
        var from = player.ActorMotion.CurrentTile(actor);
        var to = targetHandle == int.MaxValue ? player.Tile : player.ActorMotion.CurrentTile(Object(targetHandle)!);
        if (ClassicHexGrid.Distance(from, to) <= 1) return from;
        return ClassicHexGrid.Neighbors(to).Where(tile => player.CanPlaceActor(actor.Serial + 1, tile, actor.Elevation))
            .OrderBy(tile => ClassicHexGrid.Distance(from, tile)).DefaultIfEmpty(-1).First();
    }

    private void Hold(ClassicRunningStep step)
    {
        if (step.Handle == int.MaxValue) return;
        var key = (player.MapPath, step.Handle - 1);
        if (step.Animation == Stand) _held.Remove(key);
        else _held[key] = new(player.MapPath, step.Handle - 1, step.Animation, step.Reverse);
    }

    private ClassicActionClip? Clip(int handle, int animation)
    {
        var key = (player.MapPath, handle - 1, animation);
        if (_clips.TryGetValue(key, out var known)) return known;
        ClassicActionClip? clip = null;
        if (handle != int.MaxValue)
            try
            {
                var fid = (Object(handle)!.Fid & ~0x00ff0000u) | ((uint)animation << 16);
                clip = ClassicActionClip.Read(path => player.Catalog.Read(path, out _), ClassicArtCache.ResolveCritter(path => player.Catalog.Read(path, out _), fid, 0).Path);
            }
            catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException) { }
        return _clips[key] = clip;
    }

    internal ClassicActionPose? Pose(int serial)
    {
        if (player.ActorMotion.Moving(serial)) return null;
        var step = _active.Where(row => row.Map == player.MapPath).SelectMany(row => row.Running).LastOrDefault(row => row.Handle == serial + 1 && !row.Walking);
        if (step is null && _held.TryGetValue((player.MapPath, serial), out var held)) step = new(serial + 1, held.Animation, held.Reverse, double.MaxValue, false);
        if (step is null || Clip(serial + 1, step.Animation) is not { } clip) return null;
        var phase = Math.Min(1, step.Elapsed / clip.Duration);
        var frame = Math.Min(clip.Frames - 1, (int)(phase * clip.Frames));
        var source = Object(serial + 1)!;
        return new(clip.Path, step.Reverse ? clip.Frames - 1 - frame : frame, player.ActorMotion.Rotation(player.MapPath, source),
            step.Animation, step.Reverse ? 1 - phase : phase);
    }

    internal ClassicSequenceSave Save() => new([.. _active], [.. _held.Values]);
    internal void Restore(ClassicSequenceSave? saved)
    {
        if (saved is null) return;
        if (saved.Sequences.Any(row => row.Next < 0 || row.Next > row.Steps.Length || !double.IsFinite(row.SinceStart)))
            throw new InvalidDataException("Saved animation sequence is invalid.");
        _active.AddRange(saved.Sequences.Where(row => row.Map == player.MapPath));
        foreach (var row in saved.Held) _held[(row.Map, row.Serial)] = row;
    }
}
