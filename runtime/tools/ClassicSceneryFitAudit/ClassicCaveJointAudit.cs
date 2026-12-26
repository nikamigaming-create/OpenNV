using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Tools;

internal static class ClassicCaveJointAudit
{
    internal static void Check(ClassicWorldPreview world, int elevation)
    {
        var canopy = world.GetNodeOrNull<MeshInstance3D>("ClassicCaveCeiling");
        if (canopy is null) return;
        var walls = world.GetNode<MeshInstance3D>("SourceJoinedWallBlockout");
        var extension = walls.GetNode<MeshInstance3D>("RockCeilingJoint");
        var faces = extension.Mesh.GetFaces();
        var roof = canopy.Mesh.GetFaces();
        var basePoints = walls.Mesh.GetFaces().ToHashSet();
        if (faces.Length != 6 * walls.GetMeta("boundary_edges").AsInt32() || faces.Length == 0 ||
            extension.Layers != ClassicWorldPreview.CaveCeilingLayer || (extension.Layers & world.Camera.CullMask) != 0)
            throw new InvalidDataException("A cave wall is missing its eye-level connection or the roof is visible overhead.");
        var starts = new Dictionary<int, int>();
        for (var i = 0; i < roof.Length; i += 18)
            starts.Add(Fo1HexMath.NearestTile(roof[i]), i);

        static Vector2 Xz(Vector3 point) => new(point.X, point.Z);
        float Height(Vector3 point)
        {
            var tile = Fo1HexMath.NearestTile(point);
            if (!starts.TryGetValue(tile, out var start))
                throw new InvalidDataException($"Cave boundary lacks a roof triangle at {point} tile={tile}.");
            for (var j = start; j < start + 18; j += 3)
            {
                var a = roof[j];
                var b = roof[j + 1];
                var c = roof[j + 2];
                var ab = Xz(b - a);
                var ac = Xz(c - a);
                var ap = Xz(point - a);
                var x = ap.Cross(ac) / ab.Cross(ac);
                var y = ab.Cross(ap) / ab.Cross(ac);
                if (x >= -.0002f && y >= -.0002f && x + y <= 1.0002f)
                    return a.Y + x * (b.Y - a.Y) + y * (c.Y - a.Y);
            }
            throw new InvalidDataException($"Cave boundary has no covering triangle at {point} tile={tile}.");
        }

        var used = 0;
        float widest = 0;
        for (var index = 0; index < faces.Length; index += 6)
        {
            var a = faces[index];
            var b = faces[index + 4];
            var highA = faces[index + 2];
            var highB = faces[index + 1];
            if (!basePoints.Contains(a) || !basePoints.Contains(b) || faces[index + 3] != a || faces[index + 5] != highB ||
                Xz(a) != Xz(highA) || Xz(b) != Xz(highB))
                throw new InvalidDataException("Detached or non-vertical cave seam.");
            foreach (var t in new[] { .01f, .25f, .5f, .75f, .99f })
            {
                var basePoint = a.Lerp(b, t);
                var ceiling = Height(basePoint);
                if (highA.Lerp(highB, t).Y < ceiling)
                    throw new InvalidDataException($"Gap above cave rim {basePoint}.");
                var gap = ceiling - basePoint.Y;
                if (gap > .001f)
                {
                    widest = Math.Max(widest, gap);
                    used++;
                }
            }
        }
        GD.Print($"OPENNV_ROCK_CONTACT floor={elevation} checks={5 * faces.Length / 6} extended={used} widest={widest:F3} open=0");
    }
}
