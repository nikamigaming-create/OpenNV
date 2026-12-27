using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Contact for loose objects in one site. The worker forgets the assembly when it
/// moves on to the next root. Only local geometry and poses are retained, never scene nodes.</summary>
internal sealed partial class ClassicSiteSupport
{
    private readonly List<(ClassicSiteSurface Shape, Transform3D Pose, Aabb World)> _parts = [];

    internal void Add(ClassicSiteSurface shape, Transform3D pose)
    {
        if (shape.Faces.Length != 0) _parts.Add((shape, pose, pose * shape.Bounds));
    }

    internal static bool Suspended(string model) => model is "own:hanging_rope" or "own:hoist_ropes" || model.StartsWith("own:strung_", StringComparison.Ordinal);

    internal Transform3D Place(ClassicSiteThing thing, ClassicSiteSurface shape, Transform3D initial, Func<Vector2, float> ground)
    {
        if (shape.Faces.Length == 0 || ClassicPropPiece.IsLaidOut(thing.Model)) return initial;
        if (thing.Model == "own:hanging_rope") return Hang(shape, initial, ground);
        if (thing.Model.StartsWith("own:strung_", StringComparison.Ordinal)) return Festoon(shape, initial, ground);
        if (thing.Model.StartsWith("meshes/clutter/skeleton/", StringComparison.OrdinalIgnoreCase))
        {
            // A burial is relative to the bottom of the bones, even if a
            // tilted skeleton has its pivot high above the contact point.
            var bone = Rest(shape, initial, ground, thing.Value(3) > 0);
            bone.Origin += Vector3.Up * Math.Min(0, thing.Value(3));
            return bone;
        }
        // The lift of a stacked wreck or a railway car is a search height. Once the model
        // has been centred at its feet there is no second pivot correction to apply.
        var loose = thing.Model is "own:sharpened_pole" or "own:clay_bowl" or "own:clay_pot" or "own:clay_vase" or
            "own:folded_robe" or "own:cans_a" or "own:cans_b" or "own:knife" or "own:medic_bag" or "own:crates_stacked";
        if (thing.Value(3) < 0 || (!loose && !thing.Model.StartsWith("meshes/vehicles/", StringComparison.OrdinalIgnoreCase))) return initial;
        var stacked = thing.Value(3) > 0;
        var balance = !loose && thing.Value(5) == 0 && thing.Value(6) == 0;
        return Rest(shape, initial, ground, stacked, balance);
    }

    private Transform3D Rest(ClassicSiteSurface shape, Transform3D pose, Func<Vector2, float> ground, bool stacked, bool balance = false)
    {
        var origin = pose.Origin;
        var box = pose * shape.Bounds;
        var surfaces = stacked ? Beneath(box, .35f) : [];
        var need = float.NegativeInfinity;
        var probes = new HashSet<Vector3>();
        var feet = new List<Vector3>();
        foreach (var vertex in shape.Faces)
        {
            if (!probes.Add(vertex)) continue;
            var offset = pose.Basis * vertex;
            var at = Flat(origin + offset);
            var high = ground(at);
            if (stacked && surfaces.TryGetValue(Key(at), out var beneath))
            {
                foreach (var triangle in beneath)
                    if (triangle.At(at, out var level) && level <= origin.Y + offset.Y + .35f) high = Math.Max(high, level);
            }
            need = Math.Max(need, high - offset.Y);
            if (balance) feet.Add(new(offset.X, high - offset.Y, offset.Z));
        }
        if (balance)
        {
            // A rigid body supported by one point can still tip. Find the supporting
            // plane with the lowest centre. The explicit pitch and roll of crashes
            // and intentional stacks remain in the recipe's frame.
            var tilt = Balance(feet, need);
            if (tilt.LengthSquared() > .000001f)
            {
                var normal = new Vector3(-tilt.X, 1, -tilt.Y).Normalized();
                var turn = new Basis(new Quaternion(Vector3.Up, normal));
                // Rotation moves the feet in XZ too. Recast them at their final position.
                return Rest(shape, new(turn * pose.Basis, origin), ground, stacked);
            }
        }
        return new(pose.Basis, new(origin.X, need, origin.Z));
    }

    internal static Vector2 Balance(List<Vector3> feet, float highest)
    {
        const float limit = .23f;
        var active = feet.Where(p => p.Y + limit * Flat(p).Length() >= highest - .6f).ToArray();
        var tilt = Vector2.Zero;
        var best = highest;
        for (var step = .1f; step > .00012f; step *= .5f)
        {
            var current = tilt;
            for (var x = -1; x <= 1; x++)
                for (var z = -1; z <= 1; z++)
                {
                    if (x == 0 && z == 0) continue;
                    var trial = (current + new Vector2(x, z) * step).LimitLength(limit);
                    var score = float.NegativeInfinity;
                    foreach (var foot in active)
                    {
                        score = Math.Max(score, foot.Y - trial.Dot(Flat(foot)));
                        if (score >= best) break;
                    }
                    if (score >= best) continue;
                    best = score;
                    tilt = trial;
                }
        }
        return tilt;
    }

    private static Vector2 Flat(Vector3 v) => new(v.X, v.Z);
    private static Vector2I Key(Vector2 at) => new(Mathf.FloorToInt(at.X), Mathf.FloorToInt(at.Y));

    private readonly record struct Triangle(Vector3 A, Vector3 B, Vector3 C)
    {
        internal bool At(Vector2 at, out float height)
        {
            height = 0;
            var b = Flat(B - A);
            var c = Flat(C - A);
            var area = b.Cross(c);
            if (Math.Abs(area) < .0000001f) return false;
            var offset = at - Flat(A);
            var u = offset.Cross(c) / area;
            var v = b.Cross(offset) / area;
            if (u < -.0001f || v < -.0001f || u + v > 1.0001f) return false;
            height = A.Y + (B.Y - A.Y) * u + (C.Y - A.Y) * v;
            return true;
        }
    }

    private Dictionary<Vector2I, List<Triangle>> Beneath(Aabb box, float allowance)
    {
        var found = new Dictionary<Vector2I, List<Triangle>>();
        var low = Key(Flat(box.Position));
        var high = Key(Flat(box.End));
        foreach (var (part, location, world) in _parts)
        {
            if (world.Position.Y > box.End.Y + allowance ||
                world.Position.X > box.End.X || world.End.X < box.Position.X ||
                world.Position.Z > box.End.Z || world.End.Z < box.Position.Z) continue;
            var faces = part.Faces;
            for (var i = 0; i + 2 < faces.Length; i += 3)
            {
                Vector3 a = location * faces[i], b = location * faces[i + 1], c = location * faces[i + 2];
                var first = Key(Flat(a.Min(b).Min(c))).Max(low);
                var last = Key(Flat(a.Max(b).Max(c))).Min(high);
                for (var x = first.X; x <= last.X; x++)
                    for (var z = first.Y; z <= last.Y; z++)
                    {
                        var key = new Vector2I(x, z);
                        if (!found.TryGetValue(key, out var list)) found.Add(key, list = []);
                        list.Add(new(a, b, c));
                    }
            }
        }
        return found;
    }

    private Transform3D Hang(ClassicSiteSurface shape, Transform3D pose, Func<Vector2, float> ground)
    {
        // The placed mark describes the attachment end. Find its actual tip after import,
        // since the knot at the opposite end makes the centre of the bounding box asymmetric.
        var top = shape.Faces.Max(p => p.Y);
        var tip = Vector3.Zero;
        var count = 0;
        foreach (var point in shape.Faces)
            if (point.Y >= top - .025f) { tip += point; count++; }
        tip /= count;
        tip.Y = top;
        var length = (tip.Y - shape.Faces.Min(p => p.Y)) * pose.Basis.Y.Length();
        var target = pose.Origin;
        var reach = length * 2.15f;
        var best = float.PositiveInfinity;
        var anchor = Vector3.Zero;
        foreach (var (part, location, world) in _parts)
        {
            if (world.End.Y < target.Y - length || target.DistanceTo(target.Clamp(world.Position, world.End)) > reach) continue;
            var faces = part.Faces;
            for (var i = 0; i + 2 < faces.Length; i += 3)
            {
                Vector3 a = location * faces[i], b = location * faces[i + 1], c = location * faces[i + 2];
                Consider(a, b);
                Consider(b, c);
                Consider(c, a);
            }
        }
        if (!float.IsFinite(best))
        {
            // Nothing to tie it to. A loose line lies on its side.
            var sideways = pose.Basis * new Basis(Vector3.Right, Mathf.Pi / 2);
            return Rest(shape, new(sideways, target - sideways * shape.Bounds.GetCenter()), ground, false);
        }
        var drop = anchor.Y - ground(Flat(anchor)) - .05f;
        var basis = pose.Basis * Basis.FromScale(new(1, Math.Min(1, drop / length), 1));
        return new(basis, anchor - basis * tip + Vector3.Up * .012f);

        void Consider(Vector3 a, Vector3 b)
        {
            var edge = b - a;
            var point = a + edge * Math.Clamp((target - a).Dot(edge) / Math.Max(edge.LengthSquared(), .0000001f), 0, 1);
            var cost = point.DistanceSquaredTo(target);
            if (cost >= best || cost > reach * reach) return;
            var room = point.Y - ground(Flat(point)) - .05f;
            if (room < .32f * length) return;
            // Prefer the eave to a low peg close to the survey mark.
            cost += 2 * MathF.Pow(Math.Max(0, length - room), 2);
            if (cost >= best) return;
            anchor = point;
            best = cost;
        }
    }
}
