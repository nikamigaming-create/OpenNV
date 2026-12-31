using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Some markings belong on a fence, a train wagon or another instanced object.
/// Their final position is unknown until those models have been fitted to the terrain.</summary>
internal sealed class TacticsModelPaint
{
    private readonly Dictionary<TacticsPlacement, List<TacticsWallPaint.Mark>> _subjects = [];
    private readonly Dictionary<TacticsPlacement, (TacticsWallPaint.Mark Mark, string Name, TacticsLook Look)> _waiting = [];

    internal bool Pending(TacticsPlacement tile) => _waiting.ContainsKey(tile);
    internal bool Needs(TacticsPlacement tile) => _subjects.ContainsKey(tile);
    internal int Count => _waiting.Count;

    internal bool Track(TacticsWallPaint.Mark mark, string name, TacticsLook original, List<TacticsStandingThing> things)
    {
        var found = false;
        foreach (var thing in things)
        {
            if (thing.Origin is not { } at || thing.Row.Plant || thing.Row.Loose || !mark.Near(at)) continue;
            if (!_subjects.TryGetValue(at, out var list)) _subjects[at] = list = [];
            list.Add(mark);
            found = true;
        }
        if (found) _waiting[mark.Placed] = (mark, name, original);
        return found;
    }

    internal void Place(TacticsPlacement tile, Transform3D pose, ReadOnlySpan<Vector3> faces)
    {
        if (!_subjects.TryGetValue(tile, out var marks)) return;
        if (faces.Length % 3 != 0) throw new InvalidDataException("Incomplete receiving surface.");
        for (int p = 0; p < faces.Length; p += 3)
        {
            var a = pose * faces[p];
            var b = pose * faces[p + 1];
            var c = pose * faces[p + 2];
            var normal = (c - a).Cross(b - a);
            if (normal.LengthSquared() < 1e-12f) continue;
            normal = normal.Normalized();
            foreach (var mark in marks) mark.OnTriangle(a, b, c, normal);
        }
    }

    // Preserve the same source rendering and an explicit diagnostic if no
    // eligible triangle existed. Never count this as a painted model.
    internal IEnumerable<(int Sheet, TacticsLook Look, TacticsSurface Surface)> Finish(Action<string> missing)
    {
        foreach (var (mark, name, look) in _waiting.Values)
        {
            if (mark.Surface.Corners.Count > 0)
            {
                yield return (mark.Sheet, TacticsLook.WallPaint, mark.Surface);
                continue;
            }
            missing($"No model supports {name} at {mark.Placed.From}");
            var surface = new TacticsSurface();
            if (look == TacticsLook.Card) TacticsWorldShape.AddCard(surface, mark.Placed, mark.Picture);
            else TacticsWorldShape.AddBox(surface, mark.Placed, mark.Picture);
            yield return (mark.Sheet, look, surface);
        }
    }
}
