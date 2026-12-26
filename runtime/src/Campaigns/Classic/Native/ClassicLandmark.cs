using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A building the original painted whole on its roof tiles, walls and all, as it looks from the one side anybody ever saw it. Laid flat
/// that is a smear, so a model of the building stands there instead. Row and Column are the square its doorstep lies on.
/// </summary>
internal sealed record ClassicLandmark(string Map, int Level, string Cover, string Model, float Row, float Column)
{
    private static readonly ClassicLandmark[] All = [new("childrn1", 0, "bld", "own:cathedral", 39.9f, 47.25f)];

    internal static ClassicLandmark? Of(string map, int level) =>
        All.FirstOrDefault(landmark => landmark.Level == level && landmark.Map.Equals(Path.GetFileNameWithoutExtension(map.TrimEnd('\0')), StringComparison.OrdinalIgnoreCase));

    internal bool Covers(string art) => Path.GetFileName(art).StartsWith(Cover, StringComparison.OrdinalIgnoreCase);

    internal Node3D Raise(ClassicOwnedWorldAssets assets, uint layers)
    {
        Vector3 here = Fo1HexMath.FloorPatchCenter((int)Row * 100 + (int)Column), next = Fo1HexMath.FloorPatchCenter(((int)Row + 1) * 100 + (int)Column + 1);
        var model = assets.Placed(Model);
        model.Name = "Landmark";
        model.Position = new(Mathf.Lerp(here.X, next.X, Column % 1), 0, Mathf.Lerp(here.Z, next.Z, Row % 1));
        foreach (var shown in model.FindChildren("*", "VisualInstance3D", true, false).OfType<VisualInstance3D>().Where(shown => shown.Layers != 0)) shown.Layers = layers;
        return model;
    }
}
