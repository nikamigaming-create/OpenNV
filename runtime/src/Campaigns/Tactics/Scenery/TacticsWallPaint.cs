using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Paint carried by another tile. Clip the original painted rectangle to the actual wall triangles,
/// including openings and the ragged edges of a ruin. There is no second wall and no part that turns to face the eye.</summary>
internal sealed class TacticsWallPaint
{
    private readonly List<Mark> _marks = [];
    private readonly HashSet<TacticsPlacement> _attached = [];

    internal sealed class Mark(TacticsPlacement placed, TacticsSheetPlace picture)
    {
        internal TacticsPlacement Placed => placed;
        internal int Sheet => picture.Sheet;
        internal TacticsSurface Surface { get; } = new();
        private readonly bool _across = placed.To.Z - placed.From.Z == 1;

        /// <summary>The painter looks at the front of a wall from decreasing X or Z. The paint tile
        /// occupies the last unit before that face. Some designs spread over more than one wall tile.</summary>
        internal bool Near(TacticsPlacement wall)
        {
            if (placed.To.Y <= wall.From.Y || placed.From.Y >= wall.To.Y) return false;
            return _across
                ? placed.To.X > wall.From.X && placed.From.X < wall.To.X && Math.Abs(placed.To.Z - wall.From.Z) <= 1
                : placed.To.Z > wall.From.Z && placed.From.Z < wall.To.Z && Math.Abs(placed.To.X - wall.From.X) <= 1;
        }

        internal TacticsSheetPlace Picture => picture;

        internal void OnTriangle(Vector3 a, Vector3 b, Vector3 c, Vector3 normal)
        {
            var facing = _across ? Vector3.Back : Vector3.Left;
            if (normal.Dot(facing) < .7f) return;
            var plane = -(_across ? placed.To.Z : placed.To.X) * TacticsPoint.Metres;
            if (Math.Abs(plane - facing.Dot((a + b + c) / 3)) > .38f) return;
            Cut(a, b, c, normal);
        }

        internal void On(TacticsPlacement wall, TacticsFabric mesh, int begin)
        {
            if (!Near(wall)) return;
            var normal = _across ? Vector3.Back : Vector3.Left;
            for (var at = begin; at < mesh.CornerCount; at += 3)
            {
                if (mesh.Normal(at).Dot(normal) < .7f) continue;
                Cut(mesh.Position(at), mesh.Position(at + 1), mesh.Position(at + 2), mesh.Normal(at));
            }
        }

        // The UV of a face recessed in the wall is still the UV it had at the original plane of the paint.
        private Vector2 Dot(Vector3 point)
        {
            var source = point / TacticsPoint.Metres;
            var local = new Vector3(source.X - placed.From.X, source.Y - placed.From.Y, -source.Z - placed.From.Z);
            if (_across) local.Z = 1;
            else local.X = 1;
            return picture.Dot(local);
        }

        private void Cut(Vector3 a, Vector3 b, Vector3 c, Vector3 normal)
        {
            Span<Vector3> first = stackalloc Vector3[7], second = stackalloc Vector3[7];
            first[0] = a;
            first[1] = b;
            first[2] = c;
            var least = (picture.Picture.Position + Vector2.One * .5f) / TacticsSheets.Side;
            var most = (picture.Picture.End - Vector2.One * .5f) / TacticsSheets.Side;
            var n = Clip(first[..3], second, Vector2.Right, -least.X);
            n = Clip(second[..n], first, Vector2.Left, most.X);
            n = Clip(first[..n], second, Vector2.Down, -least.Y);
            n = Clip(second[..n], first, Vector2.Up, most.Y);
            for (var i = 2; i < n; i++)
            {
                if ((first[i - 1] - first[0]).Cross(first[i] - first[0]).LengthSquared() < 1e-12f) continue;
                Add(first[0]);
                Add(first[i - 1]);
                Add(first[i]);
            }

            void Add(Vector3 point)
            {
                Surface.Corners.Add(point + normal * .003f);
                Surface.Normals.Add(normal);
                Surface.Dots.Add(Dot(point));
            }
        }

        private int Clip(ReadOnlySpan<Vector3> input, Span<Vector3> output, Vector2 axis, float bias)
        {
            if (input.IsEmpty) return 0;
            var previous = input[^1];
            var before = axis.Dot(Dot(previous)) + bias;
            var n = 0;
            foreach (var point in input)
            {
                var after = axis.Dot(Dot(point)) + bias;
                if (before < 0 && after > 0 || before > 0 && after < 0)
                    output[n++] = previous.Lerp(point, before / (before - after));
                if (after >= 0) output[n++] = point;
                previous = point;
                before = after;
            }
            return n;
        }
    }

    internal void Add(TacticsPlacement placed, TacticsSheetPlace picture)
    {
        var size = placed.To - placed.From;
        if ((size.X == 1) == (size.Z == 1)) throw new InvalidDataException($"Wall paint has no unique facing at {placed.From}.");
        _marks.Add(new(placed, picture));
    }

    internal void On(TacticsPlacement wall, TacticsFabric mesh, int begin)
    {
        foreach (var mark in _marks)
        {
            var count = mark.Surface.Corners.Count;
            mark.On(wall, mesh, begin);
            if (mark.Surface.Corners.Count > count) _attached.Add(mark.Placed);
        }
    }

    internal bool Has(TacticsPlacement placement) => _attached.Contains(placement);
    internal IEnumerable<Mark> Marks => _marks;
}
