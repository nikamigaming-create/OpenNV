using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>
/// A model can provide one forward clip per painted movement. The mission chooses the sequence,
/// including its pauses, jumps and backward steps. Signs between frames take no time.
/// </summary>
internal sealed class TacticsFixtureClock
{
    private readonly IReadOnlyList<int> _frames;
    private readonly int _count;
    private readonly bool _repeats;

    private TacticsFixtureClock(TacticsSequence sequence, int count, bool repeats, string clip)
    {
        if (count <= 0 || sequence.Frames.Count == 0 || sequence.Frames.Any(frame => frame < 0 || frame >= count))
            throw new InvalidDataException($"{sequence.Name} cannot drive the {count} poses of {clip}.");
        (_frames, _count, _repeats, Clip) = (sequence.Frames, count, repeats, clip);
    }

    internal string Clip { get; }

    internal static TacticsFixtureClock? Bind(TacticsSprite sprite, int number, Func<string, bool> hasClip)
    {
        if ((uint)number >= sprite.Sequences.Count) throw new InvalidDataException($"No fixture sequence {number}.");
        var sequence = sprite.Sequences[number];
        var loop = $"cycle_{sequence.Animation}";
        var once = $"once_{sequence.Animation}";
        var repeats = hasClip(loop);
        if (hasClip(once))
        {
            if (repeats) throw new InvalidDataException($"Both {loop} and {once} claim {sequence.Name}.");
        }
        else if (!repeats) return null;
        if ((uint)sequence.Animation >= sprite.Animations.Count)
            throw new InvalidDataException($"{sequence.Name} refers to absent animation {sequence.Animation}.");
        return new(sequence, sprite.Animations[sequence.Animation].Frames, repeats, repeats ? loop : once);
    }

    /// <summary>Seek by absolute mission time, so a pause, a restart or loading a save cannot lose the beat.</summary>
    internal double Share(double seconds)
    {
        var cursor = Math.Max(0, seconds) * TacticsMotions.PicturesPerSecond;
        cursor = _repeats ? cursor % _frames.Count : Math.Min(cursor, _frames.Count - 1);
        var index = (int)cursor;
        var frame = _frames[index];
        var next = _frames[(index + 1) % _frames.Count];
        var change = next - frame;
        if (_repeats && Math.Abs(change) > 1 && Math.Abs(change) == _count - 1) change = -Math.Sign(change);
        // A deliberate cut skips poses. Do not tween through the skipped poses.
        var pose = frame + (Math.Abs(change) <= 1 ? change * (cursor - index) : 0);
        if (pose < 0) pose += _count;
        return pose / (_repeats ? _count : Math.Max(1, _count - 1));
    }
}
