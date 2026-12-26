using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;

internal static class ClassicLandmarkProbe
{
    internal static void Run()
    {
        string[] names = ["plain.frm", "blank.frm", "STOP000.FRM", "stop001.frm", "bld1000.frm", "bld2000.frm"];
        var tiles = Enumerable.Repeat(1u << 16, 10000).ToArray();
        void Put(int tile, uint art) => tiles[tile] = (tiles[tile] & 0xffff) | art << 16;
        Put(299, 2);
        Put(298, 3);
        Put(300, 3);
        Put(398, 3);
        Put(4189, 2);
        Put(4190, 3);
        Put(1973, 4);
        Put(2073, 5);
        var first = ClassicLandmark.Of(tiles, names, "fallout-1");
        var second = ClassicLandmark.Of(tiles, names, "fallout-2");
        if (first.Count != 7 || second.Count != 5 || first.ContainsKey(300) || first[398] != first[299] ||
            second[299] != first[299] || second[4190] == second[299] || first[2073] != first[1973] || second.ContainsKey(1973))
            throw new InvalidDataException("Roof panels did not stay with their building and campaign.");
        var shift = Fo1HexMath.FloorPatchCenter(4189) - Fo1HexMath.FloorPatchCenter(299);
        if (!(first[4190].Position - first[298].Position).IsEqualApprox(shift))
            throw new InvalidDataException("Moving the roof did not move the model by the same distance.");
        // Each entrance sits two floor columns to the right and three rows down from the first roof panel.
        foreach (var (panel, door) in new[] { (4753, 20302), (3969, 17134) })
        {
            Put(panel, 2);
            var position = ClassicLandmark.Of(tiles, names, "fallout-1")[panel].Position;
            var centre = Fo1HexMath.Center(door) + new Vector3(.03608f, 0, .0625f);
            if ((position + new Vector3(-.22f, 0, 2.56f)).DistanceTo(centre) > .001f)
                throw new InvalidDataException("The sliding doors do not line up with the entrance.");
        }
    }
}
