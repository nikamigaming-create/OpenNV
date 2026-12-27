using System.Numerics;
using OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Prove the room has depth, an invertible lens and finite, nondegenerate surfaces.</summary>
internal static class ClassicStageContracts
{
    internal static void Run()
    {
        string[] rooms =
        [
            "hub", "raider", "junktown", "shady", "boss", "wastelnd", "vault", "enclave", "bhood", "military",
            "master", "cath", "follow", "necro", "adobe", "cave0001", "tent", "pres", "rstymetl", "drywash"
        ];
        if (ClassicSetGeometry.Build("missing.frm") is not null) throw new InvalidDataException("Fabricated set");
        var total = 0;
        foreach (var name in rooms)
        {
            var set = ClassicSetGeometry.Build($"art/backgrnd/{name.ToUpperInvariant()}.FRM") ?? throw new InvalidDataException(name);
            if (set.Room != name || set.Triangles < 50 || set.Corners.Count % 3 != 0 || set.NearDepth < .1f ||
                !(set.FarDepth - set.NearDepth > .5f)) throw new InvalidDataException($"Invalid room volume in {name}");
            var registrations = 0;
            var frame = new Vector2(ClassicSetGeometry.Width, ClassicSetGeometry.Height);
            for (var i = 0; i < set.Corners.Count; i++)
            {
                var v = set.Corners[i];
                if (!float.IsFinite(v.Paint.LengthSquared()) || !(v.Shade >= 0) || !float.IsFinite(v.Shade)
                    || !float.IsFinite(v.Luminous) || v.Luminous < 0) throw new InvalidDataException($"Surface in {name} at {i}");
                if (name == "drywash")
                {
                    var swatch = v.Paint * frame;
                    static int Region(Vector2 uv) => uv switch
                    {
                        { X: >= 0 and <= 145.01f, Y: >= 0 and <= 73.01f } => 1,
                        { X: >= 350 and < 388, Y: >= 110 and < 124 } => 2,
                        { X: >= 0 and <= 56, Y: >= 107 and <= 136 } => 3,
                        { X: >= 0 and <= 56, Y: >= 148 and <= 183 } => 4,
                        _ => 0
                    };
                    // The entire triangle must stay in a single convex swatch, not just its corners.
                    if (Region(swatch) == 0 || Region(swatch) != Region(set.Corners[i - i % 3].Paint * frame))
                        throw new InvalidDataException($"The dry wash samples the performer at {swatch}.");
                }
                var p = v.Position;
                var pixel = ClassicSetGeometry.Project(p);
                // Return faces have a separate sample. The front and back of each wall must still register.
                if (Vector2.Distance(pixel, v.Paint * frame) < .001f) registrations++;
                if (i % 3 != 0) continue;
                var q = set.Corners[i + 1].Position;
                var r = set.Corners[i + 2].Position;
                if (!(Vector3.Cross(q - p, r - p).LengthSquared() > 0)) throw new InvalidDataException($"Degenerate in {name} at {i}");
            }
            if (registrations < 12) throw new InvalidDataException($"Missing registration in {name}");
            total += set.Triangles;
        }
        var centre = ClassicSetGeometry.Project(new(0, 0, -1));
        var side = ClassicSetGeometry.Project(new(1, 1, -2)) - centre;
        if (centre != new Vector2(194, 100) || Vector2.Distance(side, new(188.61111f, -188.61111f)) > .001f)
            throw new InvalidDataException("Incorrect perspective or image orientation");
        Console.WriteLine($"OPENNV_CLASSIC_STAGES_PASS rooms={rooms.Length} triangles={total}");
    }
}
