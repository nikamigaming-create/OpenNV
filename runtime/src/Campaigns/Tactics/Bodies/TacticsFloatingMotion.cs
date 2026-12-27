using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>
/// Measures the centre of a suspended rigid body in all painted directions. The shadow is on the
/// ground, so the bottom of the outline cannot measure the height. Opposite views cancel depth
/// in the top edge. Lateral offsets in each view project onto the two horizontal axes.
/// </summary>
internal sealed class TacticsFloatingMotion
{
    private static readonly float Across = TacticsCamera.Across * MathF.Sqrt(2);
    private readonly Dictionary<string, TacticsFloatPoint[]> _sequences = new(StringComparer.OrdinalIgnoreCase);

    internal TacticsFloatingMotion(TacticsSprite sprite)
    {
        var centre = TacticsCamera.Dot(sprite.Size.X / 2f, 0, sprite.Size.Z / 2f);
        var top = sprite.FootY + centre.Down;
        var x = sprite.FootX + centre.Right;
        var idle = sprite.Sequences.FirstOrDefault(s => s.Name.Equals("StandBreathe", StringComparison.OrdinalIgnoreCase))
            ?? throw new InvalidDataException("A suspended actor has no resting pose.");
        var still = Animation(sprite, idle);
        Diameter = (float)still.Outlines.Average(o => o.Right - o.Left) * TacticsPoint.Metres / Across;
        if (!float.IsFinite(Diameter) || Diameter <= 0) throw new InvalidDataException("Invalid width on a suspended actor.");
        foreach (var sequence in sprite.Sequences)
        {
            var animation = Animation(sprite, sequence);
            var poses = new TacticsFloatPoint[sequence.Frames.Count];
            for (var i = 0; i < poses.Length; i++)
            {
                var frame = sequence.Frames[i];
                var right = 0d;
                var forward = 0d;
                var up = 0d;
                for (var side = 0; side < animation.Directions; side++)
                {
                    var box = animation.Outlines[frame * animation.Directions + side];
                    var theta = Math.Tau * side / animation.Directions - Math.PI / 4;
                    var horizontal = ((box.Left + (double)box.Right) / 2 - x) * TacticsPoint.Metres / Across;
                    right += 2 * horizontal * Math.Cos(theta);
                    forward += 2 * horizontal * Math.Sin(theta);
                    up += (top - box.Top) * TacticsPoint.Metres / TacticsCamera.Up;
                }
                var n = animation.Directions;
                poses[i] = new((float)(right / n), Math.Max(Diameter / 2, (float)(up / n) - Diameter / 2), (float)(forward / n));
            }
            if (!_sequences.TryAdd(sequence.Name, poses)) throw new InvalidDataException($"Duplicate suspended sequence {sequence.Name}.");
        }
    }

    internal float Diameter { get; }

    internal TacticsFloatPoint At(string name, double step, bool repeat)
    {
        if (!_sequences.TryGetValue(name, out var poses)) throw new InvalidDataException($"Missing suspended sequence {name}.");
        var cursor = repeat ? Math.Max(0, step) % poses.Length : Math.Clamp(step, 0, poses.Length - 1);
        var frame = (int)cursor;
        var a = poses[frame];
        var b = poses[(frame + 1) % poses.Length];
        var share = (float)(cursor - frame);
        return new(a.Right + (b.Right - a.Right) * share, a.Up + (b.Up - a.Up) * share, a.Forward + (b.Forward - a.Forward) * share);
    }

    private static TacticsAnimation Animation(TacticsSprite sprite, TacticsSequence sequence)
    {
        if ((uint)sequence.Animation >= sprite.Animations.Count) throw new InvalidDataException($"Unknown suspended clip {sequence.Animation}.");
        var clip = sprite.Animations[sequence.Animation];
        if (clip.Directions < 3 || clip.Outlines.Count != (long)clip.Directions * clip.Frames ||
            sequence.Frames.Count == 0 || sequence.Frames.Any(n => (uint)n >= clip.Frames))
            throw new InvalidDataException($"Insufficient views for suspended sequence {sequence.Name}.");
        return clip;
    }
}

internal readonly record struct TacticsFloatPoint(float Right, float Up, float Forward);
