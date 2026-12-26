using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Content;

internal enum FalloutIdleGroupKeyKind { TimedAction, GroupMarker, NonmatchingGroupMarker, TransitionMetadata }

// Group compilation is immutable source preparation, independent of playback.
// A marker belonging to another group is not a universal ignored text key.
internal sealed class FalloutIdleGroupTextKeys
{
    private readonly IReadOnlyList<IReadOnlyList<FalloutIdleGroupKeyKind>> _kinds;
    internal string Group { get; }
    internal FalloutIdleTransition.Metadata Blend { get; }
    // Paired locomotion sequences name their cycle landmarks with m: keys.
    // Map the phase within the surrounding interval, including R -> L across
    // a wrap. A turn with no landmarks starts the next walk at its own origin.
    internal readonly record struct Marker(string Name, float Time);
    private readonly IReadOnlyList<Marker> _markers;
    internal bool HasSynchronization => _markers.Count != 0;

    private (string Name, double Seconds)[] Cycle(double start, double frequency, double duration)
    {
        if (!double.IsFinite(frequency) || frequency <= 0 || !double.IsFinite(start) ||
            !double.IsFinite(duration) || duration <= 0) throw new InvalidDataException("Invalid locomotion clock.");
        var points = _markers.Select(m => (m.Name, Seconds: (m.Time - start) / frequency)).OrderBy(m => m.Seconds).ToArray();
        for (int i = 0; i < points.Length; i++)
        {
            if (!double.IsFinite(points[i].Seconds) || points[i].Seconds < 0 || points[i].Seconds > duration + 1e-6 ||
                i > 0 && points[i].Seconds <= points[i - 1].Seconds)
                throw new InvalidDataException("Movement phase markers are coincident or outside the controller.");
        }
        if (points.Length > 0 && points[^1].Seconds - points[0].Seconds >= duration - 1e-6)
            throw new NotSupportedException("Movement cycle has coincident markers at its boundary.");
        return points;
    }

    internal void CheckMovement(double start, double frequency, double duration) => _ = Cycle(start, frequency, duration);

    internal double MovementPhase(double elapsed, double sourceStart, double sourceFrequency, double sourceDuration,
        FalloutIdleGroupTextKeys next, double start, double frequency, double duration)
    {
        var from = Cycle(sourceStart, sourceFrequency, sourceDuration);
        var to = next.Cycle(start, frequency, duration);
        if (!double.IsFinite(elapsed) || elapsed < 0) throw new InvalidDataException("Invalid outgoing movement phase.");
        if (from.Length == 0 || to.Length == 0) return 0;
        if (from.Length != to.Length) throw new NotSupportedException("Movement cycles have different marker sets.");
        var at = elapsed % sourceDuration;
        var a = Array.FindLastIndex(from, key => key.Seconds <= at);
        if (a < 0)
        {
            a = from.Length - 1;
            at += sourceDuration;
        }
        var b = (a + 1) % from.Length;
        int paired = -1;
        for (int i = 0; i < to.Length; i++)
        {
            if (!Enumerable.Range(0, to.Length).All(k =>
                from[(a + k) % from.Length].Name.Equals(to[(i + k) % to.Length].Name, StringComparison.OrdinalIgnoreCase))) continue;
            if (paired >= 0) throw new NotSupportedException("Ambiguous movement marker cycle.");
            paired = i;
        }
        if (paired < 0) throw new NotSupportedException("Movement phase order differs across controllers.");
        var finish = (paired + 1) % to.Length;
        var offset = (at - from[a].Seconds) / (from[b].Seconds + (b == 0 ? sourceDuration : 0) - from[a].Seconds);
        var span = to[finish].Seconds + (finish == 0 ? duration : 0) - to[paired].Seconds;
        return (to[paired].Seconds + offset * span) % duration;
    }

    private FalloutIdleGroupTextKeys(string group, IReadOnlyList<IReadOnlyList<FalloutIdleGroupKeyKind>> kinds,
        FalloutIdleTransition.Metadata blend, IReadOnlyList<Marker> synchronization)
    {
        Group = group;
        _kinds = kinds;
        Blend = blend;
        _markers = synchronization;
    }

    internal FalloutIdleGroupKeyKind Kind(int key, int segment) => _kinds[key][segment];

    internal static FalloutIdleGroupTextKeys Read(string sequenceName, IReadOnlyList<FalloutNifTextKey> keys)
    {
        ArgumentNullException.ThrowIfNull(sequenceName);
        ArgumentNullException.ThrowIfNull(keys);
        var separator = sequenceName.IndexOf('_');
        var group = separator < 0 ? sequenceName : sequenceName[..separator];
        var specialIdle = group.All(value => value <= 127) && group.Equals("SpecialIdle", StringComparison.OrdinalIgnoreCase);
        byte blend = 0, blendIn = 0, blendOut = 0;
        var metadata = new Dictionary<string, byte>(StringComparer.OrdinalIgnoreCase);
        var synchronization = new List<Marker>();
        var expected = 0;
        var kinds = new List<IReadOnlyList<FalloutIdleGroupKeyKind>>(keys.Count);
        foreach (var key in keys)
        {
            var segments = new List<FalloutIdleGroupKeyKind>();
            foreach (var text in key.Value.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries).Select(value => value.Trim()))
            {
                var kind = FalloutIdleGroupKeyKind.TimedAction;
                if (text.Any(value => value > 127))
                {
                    segments.Add(kind);
                    continue;
                }
                if (text.StartsWith("m:", StringComparison.OrdinalIgnoreCase))
                {
                    var name = text[2..].Trim();
                    if (name.Length == 0 || name.Any(char.IsControl)) throw new InvalidDataException("Empty movement marker.");
                    synchronization.Add(new(name, key.Time));
                    kind = FalloutIdleGroupKeyKind.TransitionMetadata;
                }
                var colon = text.IndexOf(':');
                var field = colon < 0 ? "" : text[..colon];
                if (field.Equals("Blend", StringComparison.OrdinalIgnoreCase) ||
                    field.Equals("BlendIn", StringComparison.OrdinalIgnoreCase) || field.Equals("BlendOut", StringComparison.OrdinalIgnoreCase))
                {
                    // Some owned clips repeat the same declaration on separate keys.
                    // Preserve both key indices for playback and reject ambiguous values.
                    if (!byte.TryParse(text.AsSpan(colon + 1).Trim(), System.Globalization.NumberStyles.None,
                        System.Globalization.CultureInfo.InvariantCulture, out var count) ||
                        metadata.TryGetValue(field, out var prior) && prior != count)
                        throw new NotSupportedException("Idle blend metadata needs a consistent byte value per field.");
                    metadata[field] = count;
                    if (field.Equals("Blend", StringComparison.OrdinalIgnoreCase)) blend = count;
                    else if (field.Equals("BlendIn", StringComparison.OrdinalIgnoreCase)) blendIn = count;
                    else blendOut = count;
                    kind = FalloutIdleGroupKeyKind.TransitionMetadata;
                }
                else if (specialIdle && expected < 4)
                {
                    if (FalloutIdleGroupTiming.TryConsume(text, ref expected, out _))
                        kind = FalloutIdleGroupKeyKind.GroupMarker;
                    else if (expected is 1 or 2 && text.Equals("Attach", StringComparison.OrdinalIgnoreCase))
                    {
                        // Attach is an authored marker in other group classes.
                        // Here the valid intermediate SpecialIdle slot does not
                        // match it and compiles no timing or runtime action.
                        kind = FalloutIdleGroupKeyKind.NonmatchingGroupMarker;
                    }
                }
                segments.Add(kind);
            }
            kinds.Add(segments.AsReadOnly());
        }
        return new(group, kinds.AsReadOnly(), new(blend, blendIn, blendOut), synchronization.AsReadOnly());
    }
}
