using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A whole building painted across a connected group of roof tiles. The model is registered to a panel of that painting.
/// The same group can occur on a different level, at another position, or more than once.
/// </summary>
internal sealed record ClassicLandmark(int Anchor, string Model, Vector3 Position)
{
    private sealed record Painting(string Start, string Prefix, string Model, Vector3 Offset, string? Campaign = null);

    // Offsets are from the first panel to the origin of the mesh, in metres. The bunker leaves the sliding door to the map.
    // The two campaigns reuse the bld numbers for different paintings.
    private static readonly Painting[] Paintings =
    [
        new("bld1000", "bld", "own:cathedral", new(8.227241f, 0, 17.8f), "fallout-1"),
        new("stop000", "stop", "own:steel_bunker", new(4.62229f, 0, 4.44f)),
    ];

    internal static Dictionary<int, ClassicLandmark> Of(uint[] tiles, IReadOnlyList<string> names, string? campaign)
    {
        var pieces = new Dictionary<int, ClassicLandmark>();
        var art = new Dictionary<int, string>();
        var pending = new Queue<(int Index, Painting Painting)>();
        string Name(int index)
        {
            var id = (int)((tiles[index] >> 16) & 0xfff);
            if (id == 1 || id >= names.Count) return "";
            if (art.TryGetValue(id, out var known)) return known;
            return art[id] = Path.GetFileNameWithoutExtension(names[id]);
        }
        for (var index = 0; index < tiles.Length; index++)
        {
            var panel = Name(index);
            if (panel.Length == 0) continue;
            foreach (var painting in Paintings)
            {
                if (painting.Campaign is not null && campaign != painting.Campaign) continue;
                if (!panel.Equals(painting.Start, StringComparison.OrdinalIgnoreCase)) continue;
                pieces.Add(index, new(index, painting.Model, Fo1HexMath.FloorPatchCenter(index) + painting.Offset));
                pending.Enqueue((index, painting));
            }
        }
        const int Width = Fo1HexMath.FloorWidth;
        while (pending.TryDequeue(out var step))
        {
            var (index, painting) = step;
            Add(index - Width);
            Add(index + Width);
            if (index % Width != 0) Add(index - 1);
            if (index % Width != Width - 1) Add(index + 1);
            void Add(int next)
            {
                if ((uint)next >= tiles.Length || pieces.ContainsKey(next) || !Name(next).StartsWith(painting.Prefix, StringComparison.OrdinalIgnoreCase)) return;
                pieces.Add(next, pieces[index]);
                pending.Enqueue((next, painting));
            }
        }
        return pieces;
    }

    internal Node3D Raise(ClassicOwnedWorldAssets assets, uint layers)
    {
        var model = assets.Placed(Model);
        model.Name = "Landmark";
        model.Position = Position;
        foreach (var shown in model.FindChildren("*", "VisualInstance3D", true, false).OfType<VisualInstance3D>().Where(shown => shown.Layers != 0)) shown.Layers = layers;
        return model;
    }
}
