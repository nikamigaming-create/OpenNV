using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>A corner of the land, which several floors share.</summary>
/// <param name="Lowest">The height of the lowest of these floors, in units.</param>
internal readonly record struct TacticsLandJoint(int Lowest, int Highest, Vector3 Place, TacticsSoil Soil)
{
    internal bool Reaches(TacticsLandJoint other, int step) => Lowest <= other.Highest + step && other.Lowest <= Highest + step;
}

/// <summary>
/// Makes open country of floors that were painted square by square. Colour and stuff flow over more than a tile, their borders wander,
/// and the ground lies in low waves. What was paved keeps its edges and stays even.
/// </summary>
/// <param name="step">Ground so little lower or higher, in units, is the same ground.</param>
/// <param name="half">How far two corners lie apart, in units.</param>
internal sealed class TacticsLandForm(Dictionary<(int X, int Z), TacticsLandJoint[]> joints, IReadOnlyList<bool> paved, int step, int half)
{
    // How often every corner takes something from its neighbours. Each time it flows on by one corner.
    private const int Softer = 3;
    // How many corners far a border strays from where it was painted.
    private const float Astray = 2.2f;
    private const float Wave = .16f;

    private static readonly (int X, int Z)[] Beside = [(1, 0), (-1, 0), (0, 1), (0, -1)];

    private Dictionary<(int X, int Z), TacticsLandJoint[]> _joints = joints;

    internal Dictionary<(int X, int Z), TacticsLandJoint[]> Made()
    {
        for (var time = 0; time < Softer; time++) Each(Soften);
        Each(Stray);
        Each(Heave);
        return _joints;
    }

    private void Each(Func<(int X, int Z), TacticsLandJoint, TacticsLandJoint> change) =>
        _joints = _joints.AsParallel().ToDictionary(corner => corner.Key, corner => Array.ConvertAll(corner.Value, joint => change(corner.Key, joint)));

    /// <summary>How much of a corner was built rather than grown.</summary>
    private float Paved(TacticsSoil soil)
    {
        var share = 0f;
        for (var stuff = 0; stuff < paved.Count; stuff++)
            if (paved[stuff]) share += soil.Share(stuff);
        return share;
    }

    /// <summary>How much of two corners is the same stuff.</summary>
    private float Alike(TacticsSoil one, TacticsSoil other)
    {
        var same = 0f;
        for (var stuff = 0; stuff < paved.Count; stuff++) same += Math.Min(one.Share(stuff), other.Share(stuff));
        return same;
    }

    private TacticsLandJoint? At(int x, int z, TacticsLandJoint near)
    {
        if (!_joints.TryGetValue((x, z), out var here)) return null;
        foreach (var joint in here) if (joint.Reaches(near, step)) return joint;
        return null;
    }

    private TacticsLandJoint Soften((int X, int Z) corner, TacticsLandJoint joint)
    {
        const float Taken = .5f;
        var built = Paved(joint.Soil);
        var (soil, height, all) = (joint.Soil, joint.Place.Y, 1f);
        foreach (var (x, z) in Beside)
        {
            if (At(corner.X + x, corner.Z + z, joint) is not { } other) continue;
            // Nothing flows across the edge of a road, nor from the road to the pavement beside it.
            var share = Taken * Math.Max(0, 1 - 2 * Math.Abs(Paved(other.Soil) - built)) * Mathf.Lerp(1, Alike(joint.Soil, other.Soil), built);
            soil += other.Soil * share;
            height += other.Place.Y * share;
            all += share;
        }
        var even = Mathf.Lerp(height / all, joint.Place.Y, built);
        return joint with { Soil = soil * (1 / all), Place = joint.Place with { Y = even } };
    }

    private TacticsLandJoint Stray((int X, int Z) corner, TacticsLandJoint joint)
    {
        if (Paved(joint.Soil) > .02f) return joint;
        var place = joint.Place / 2.3f;
        var (x, z) = (Mathf.RoundToInt(TacticsRoughness.Waves(place, 81) * Astray), Mathf.RoundToInt(TacticsRoughness.Waves(place, 91) * Astray));
        return At(corner.X + x, corner.Z + z, joint) is { } other && Paved(other.Soil) <= .02f ? joint with { Soil = other.Soil } : joint;
    }

    private TacticsLandJoint Heave((int X, int Z) corner, TacticsLandJoint joint)
    {
        var place = new Vector3(corner.X, 0, corner.Z) * half * TacticsPoint.Metres;
        // It never sinks below its floor, or walls would stand in the air.
        var wave = Wave * (.5f + TacticsRoughness.Waves(place / 5.2f, 101) * .34f + TacticsRoughness.Waves(place / 1.9f, 111) * .16f);
        return joint with { Place = joint.Place + Vector3.Up * (Math.Max(wave, 0) * (1 - Paved(joint.Soil))) };
    }
}
