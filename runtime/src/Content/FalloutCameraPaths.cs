using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Runtime.CompilerServices;

namespace OpenNV.Runtime.Content;

internal enum FalloutCameraMoment : uint { Shoot = 0, Fly = 1, Hit = 2, Zoom = 3 }
internal enum FalloutCameraSubject : uint { Attacker = 0, Projectile = 1, Target = 2, Lead = 3 }

/// <summary>One view of the aimed fight: where it stands, whom it looks at, how slow time goes and for how long.</summary>
internal sealed record FalloutCameraShot(FalloutFormKey Form, string Model, FalloutCameraMoment Moment, FalloutCameraSubject Location,
    FalloutCameraSubject Target, uint Flags, float PlayerPace, float TargetPace, float WorldPace, float MaximumSeconds, float MinimumSeconds, float BetweenPercent)
{
    internal bool FollowsLocation => (Flags & 1) != 0;
    internal bool LooksAtTarget => (Flags & 2) != 0;
    internal bool WholeBody => (Flags & 4) != 0;
    internal bool ThroughTheEyes => (Flags & 8) != 0;
    internal bool FromTheStart => (Flags & 0x20) != 0;

    /// <summary>How fast the world goes. While a blow is watched, the one it hits sets the pace.</summary>
    internal float Pace => Math.Clamp(WorldPace > 0 ? WorldPace * (Moment == FalloutCameraMoment.Hit && TargetPace > 0 ? TargetPace : 1) : 1, .02f, 1);
    /// <summary>How much faster than the world the player moves.</summary>
    internal float PlayerShare => PlayerPace > 0 && WorldPace > 0 ? Math.Clamp(WorldPace * PlayerPace / Pace, 1, 1 / Pace) : 1;

    internal static FalloutCameraShot Read(FalloutPluginRecord record)
    {
        if (record.Signature != "CAMS") throw new InvalidDataException("A camera shot is not a CAMS record.");
        var fields = record.ReadSubrecords().ToArray();
        var data = fields.Single(field => field.Signature == "DATA").Data.Span;
        // Older shots end before the last number.
        if (data.Length is not (36 or 40)) throw new InvalidDataException($"{record.FormKey} has an unknown camera shot layout.");
        uint Word(ReadOnlySpan<byte> from, int at) => BinaryPrimitives.ReadUInt32LittleEndian(from[(at * 4)..]);
        float Number(ReadOnlySpan<byte> from, int at) => BinaryPrimitives.ReadSingleLittleEndian(from[(at * 4)..]) is var value && float.IsFinite(value) ? value : throw new InvalidDataException($"{record.FormKey} has a camera number that is none.");
        if (Word(data, 0) > 3 || Word(data, 1) > 3 || Word(data, 2) > 3) throw new InvalidDataException($"{record.FormKey} has an unknown camera moment or subject.");
        var model = fields.FirstOrDefault(field => field.Signature == "MODL").Data;
        return new(record.FormKey, model.IsEmpty ? "" : "meshes/" + FalloutDialogueTopic.Text(model.Span).Replace('\\', '/').ToLowerInvariant(), (FalloutCameraMoment)Word(data, 0),
            (FalloutCameraSubject)Word(data, 1), (FalloutCameraSubject)Word(data, 2), Word(data, 3), Number(data, 4), Number(data, 5), Number(data, 6), Number(data, 7), Number(data, 8),
            data.Length == 40 ? Number(data, 9) : 0);
    }
}

/// <summary>The tree of camera paths. The first branch whose conditions hold and that has a view with room for it is taken.</summary>
internal sealed class FalloutCameraPaths
{
    internal sealed record Path(FalloutPluginRecord Record, FalloutFormKey? Parent, FalloutFormKey? Previous, IReadOnlyList<FalloutCondition> Conditions, IReadOnlyList<FalloutCameraShot> Shots);
    private static readonly ConditionalWeakTable<FalloutPluginStack, FalloutCameraPaths> All = new();
    private readonly Dictionary<FalloutFormKey, Path[]> _children;
    private readonly ConcurrentDictionary<FalloutFormKey, bool> _refused = new();
    internal Path[] Roots { get; }

    internal static FalloutCameraPaths Of(FalloutPluginStack records) => All.GetValue(records, stack => new(stack));

    private FalloutCameraPaths(FalloutPluginStack records)
    {
        var shots = new Dictionary<FalloutFormKey, FalloutCameraShot>();
        var paths = new List<Path>();
        foreach (var record in records.EffectiveRecords("CAMS")) if (Kept(record, () => FalloutCameraShot.Read(record)) is { } shot) shots[record.FormKey] = shot;
        foreach (var record in records.EffectiveRecords("CPTH")) if (Kept(record, () => Read(record, shots)) is { } path) paths.Add(path);
        Roots = Order([.. paths.Where(path => path.Parent is null)]);
        _children = paths.Where(path => path.Parent is not null).GroupBy(path => path.Parent!.Value).ToDictionary(group => group.Key, group => Order([.. group]));
    }

    private static T? Kept<T>(FalloutPluginRecord record, Func<T> read) where T : class
    {
        try { return read(); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException)
        {
            Console.WriteLine($"OPENNV_CAMERA_PATH_UNREAD record={record.FormKey} {error.Message}");
            return null;
        }
    }

    private static Path Read(FalloutPluginRecord record, Dictionary<FalloutFormKey, FalloutCameraShot> shots)
    {
        var fields = record.ReadSubrecords().ToArray();
        var family = fields.FirstOrDefault(field => field.Signature == "ANAM").Data;
        FalloutFormKey? Form(int at) => family.Length < at + 4 ? null : record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(family.Span[at..]));
        return new(record, Form(0), Form(4), FalloutCondition.Read(record), [.. fields.Where(field => field.Signature == "SNAM")
            .Select(field => record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span))).Where(form => form is { } key && shots.ContainsKey(key)).Select(form => shots[form!.Value])]);
    }

    // Each names the one before it. Those whose predecessor is nowhere to be found come after all the others.
    private static Path[] Order(Path[] siblings)
    {
        var result = new List<Path>();
        var left = siblings.ToList();
        while (left.Count > 0)
        {
            var next = left.Where(path => path.Previous is null || result.Any(earlier => earlier.Record.FormKey == path.Previous)).ToArray();
            if (next.Length == 0)
            {
                result.AddRange(left);
                break;
            }
            foreach (var path in next)
            {
                result.Insert(path.Previous is null ? 0 : result.FindIndex(earlier => earlier.Record.FormKey == path.Previous) + 1, path);
                left.Remove(path);
            }
        }
        return [.. result];
    }

    /// <summary>The first path that holds, with those of its shots that <paramref name="fits"/> has room for.</summary>
    internal (Path Path, IReadOnlyList<FalloutCameraShot> Shots)? Choose(Func<FalloutCondition, float> ask, Func<FalloutCameraShot, bool> fits)
    {
        foreach (var root in Roots) if (Visit(root, [], ask, fits) is { } chosen) return chosen;
        return null;
    }

    private (Path, IReadOnlyList<FalloutCameraShot>)? Visit(Path path, HashSet<FalloutFormKey> above, Func<FalloutCondition, float> ask, Func<FalloutCameraShot, bool> fits)
    {
        if (!above.Add(path.Record.FormKey)) return null;
        try
        {
            if (!FalloutCondition.AllPass(path.Conditions, ask, evaluateRunOn: true)) return null;
        }
        catch (Exception error) when (error is NotSupportedException or KeyNotFoundException or InvalidDataException or InvalidOperationException)
        {
            // A question nobody can answer closes its branch and no other.
            if (_refused.TryAdd(path.Record.FormKey, true)) Console.WriteLine($"OPENNV_CAMERA_PATH_CLOSED path={path.Record.FormKey} {error.Message}");
            return null;
        }
        foreach (var child in _children.GetValueOrDefault(path.Record.FormKey) ?? []) if (Visit(child, [.. above], ask, fits) is { } chosen) return chosen;
        var shots = path.Shots.Where(fits).ToArray();
        return shots.Length == 0 ? null : (path, shots);
    }
}

/// <summary>
/// The shots of one path, one after the other. A shot gives way when what the next one shows begins and its own shortest time
/// is over. Times are those of the watcher and not of the slowed world.
/// </summary>
internal sealed class FalloutCameraPlayback(IReadOnlyList<FalloutCameraShot> shots, float limit)
{
    /// <summary>What a shot without any time of its own is worth.</summary>
    private const float Glance = .5f;
    private int _at;
    private float _shown, _total;
    private bool _over;
    internal FalloutCameraShot? Current => _over || _at >= shots.Count ? null : shots[_at];
    internal int Index => _at;
    /// <summary>How long the present shot has been seen.</summary>
    internal float Shown => _shown;
    /// <summary>Whether the shot has outlived its time and only waits for what comes next. Nothing is slow then.</summary>
    internal bool Waits { get; private set; }
    internal float Pace => Current is { } shot && !Waits ? shot.Pace : 1;
    internal float PlayerShare => Current is { } shot && !Waits ? shot.PlayerShare : 1;

    /// <summary>Leaves out a shot that has no room. False when none is left.</summary>
    internal bool Skip()
    {
        ++_at;
        _shown = 0;
        Waits = false;
        return !(_over = _at >= shots.Count);
    }

    /// <summary>Goes on by the watcher's seconds. True when another shot begins or the last one ends.</summary>
    internal bool Advance(float seconds, FalloutCameraMoment reached, bool over)
    {
        if (Current is not { } shot) return false;
        _shown += seconds;
        _total += seconds;
        if (_total >= limit)
        {
            _over = true;
            return true;
        }
        var last = _at == shots.Count - 1;
        var shortest = shot.MinimumSeconds > 0 ? shot.MinimumSeconds : over ? shot.MaximumSeconds > 0 ? Math.Min(shot.MaximumSeconds, Glance) : Glance : 0;
        var longest = shot.MaximumSeconds > 0 && _shown >= Math.Max(shot.MaximumSeconds, shot.MinimumSeconds);
        var due = over || !last && shots[_at + 1].Moment is var next && (next == FalloutCameraMoment.Zoom ? longest : next <= reached && (next != shot.Moment || longest));
        if (due && _shown >= shortest)
        {
            ++_at;
            _shown = 0;
            Waits = false;
            if (_at >= shots.Count) _over = true;
            return true;
        }
        Waits = longest && !over;
        return false;
    }
}
