using System.Runtime.InteropServices;
using System.Text.Json.Nodes;
using OpenNV.Runtime.SharedContent;
using OpenNV.Runtime.Tools.SharedContent;

namespace OpenNV.SharedContent;

/// <summary>
/// Whether an open land holds together for somebody who builds it from the export alone: every cell has its ground, every way
/// lies on it, and a road that leaves it says so. Schemas cannot tell any of this.
/// </summary>
internal sealed class LandCheck(string folder)
{
    // Between two cells the ground may bend, and the edge of a town lies between cells.
    private const float Bend = 1.5f, SameSpot = .01f;

    internal IEnumerable<string> Complaints(JsonNode document)
    {
        var schema = (string?)document["Schema"];
        if (schema == SharedDocument.Kind(typeof(WorldLand)).Schema) return OfLand(SharedDocument.Read<WorldLand>(document));
        if (schema == SharedDocument.Kind(typeof(WorldProvince)).Schema) return OfProvince(SharedDocument.Read<WorldProvince>(document));
        return [];
    }

    private IEnumerable<string> OfLand(WorldLand land)
    {
        var cells = land.Cells;
        var expected = land.Width * land.Height;
        foreach (var array in new[] { cells.Heights, cells.Road, cells.Water, cells.Washes, cells.Hollow, cells.Rugged, cells.Colours, cells.Covered }.OfType<SharedArray>())
            if (array.Count != expected) yield return $"a list of cells has {array.Count} rows for {expected} cells.";
        if (cells.Heights.Count != expected) yield break;
        var heights = Numbers<float>(cells.Heights);
        if (heights.Any(height => !float.IsFinite(height))) yield return "a cell has no height.";

        foreach (var town in land.Towns.Where(town => town.Stands is not null))
            foreach (var complaint in OfStrip(town.Name, town.Stands!.Strip)) yield return complaint;
        foreach (var way in land.Roads.SelectMany(road => road.Way).Where(at => !IsInside(land, at))) yield return $"a road goes to {way[0]}, {way[1]}, which is not in the land.";

        var ends = land.Roads.SelectMany(road => new[] { road.Way[0], road.Way[^1] }).ToArray();
        foreach (var passage in land.Passages ?? [])
        {
            var name = $"the passage to {passage.Mission ?? passage.Way ?? "nowhere"} at {passage.At[0]}, {passage.At[1]}";
            if (passage.Mission is null && passage.Way is null) yield return $"{name} leads nowhere.";
            if (!IsInside(land, passage.At)) yield return $"{name} is not in the land.";
            else if (Math.Abs(HeightAt(land, heights, passage.At) - passage.Place[1]) > Bend) yield return $"{name} is not on the ground.";
            if (passage.Kind == WorldPassageKind.Out && !ends.Any(end => IsSame(end, passage.At))) yield return $"{name} has no road.";
        }
    }

    private IEnumerable<string> OfStrip(string town, DistrictMesh strip)
    {
        var order = Numbers<int>(strip.Order);
        if (order.Length == 0 || order.Length % 3 != 0 || order.Any(corner => corner < 0 || corner >= strip.Points.Count)) yield return $"the ground round {town} is not made of triangles.";
        if (strip.Normals.Count != strip.Points.Count) yield return $"the ground round {town} does not say which way it faces.";
    }

    private static IEnumerable<string> OfProvince(WorldProvince land)
    {
        var known = land.Places.Select(place => place.Mission).ToHashSet();
        if (known.Count != land.Places.Length) yield return "a place lies in the land twice.";
        foreach (var name in land.Roads.SelectMany(road => new[] { road.From, road.To }).Concat(land.Leaving.Select(way => way.From)).Concat(land.Pieces.SelectMany(piece => piece.Towns.Concat(piece.Under))).Distinct().Where(name => !known.Contains(name)))
            yield return $"nobody knows where {name} lies.";
        var reached = new HashSet<string> { land.Places[0].Mission };
        while (land.Roads.FirstOrDefault(road => reached.Contains(road.From) != reached.Contains(road.To)) is { } road) reached.UnionWith([road.From, road.To]);
        foreach (var name in known.Except(reached)) yield return $"no road goes to {name}.";
    }

    private static bool IsInside(WorldLand land, float[] at) => at[0] >= 0 && at[1] >= 0 && at[0] <= land.Width - 1 && at[1] <= land.Height - 1;

    private static bool IsSame(float[] one, float[] other) => Math.Abs(one[0] - other[0]) < SameSpot && Math.Abs(one[1] - other[1]) < SameSpot;

    private static float HeightAt(WorldLand land, float[] heights, float[] at)
    {
        int x = Math.Min((int)at[0], land.Width - 2), y = Math.Min((int)at[1], land.Height - 2);
        float Cell(int right, int down) => heights[(y + down) * land.Width + x + right];
        return float.Lerp(float.Lerp(Cell(0, 0), Cell(1, 0), at[0] - x), float.Lerp(Cell(0, 1), Cell(1, 1), at[0] - x), at[1] - y);
    }

    private T[] Numbers<T>(SharedArray array) where T : unmanaged
    {
        using var file = File.OpenRead(Path.Combine(folder, array.File));
        file.Position = array.Offset;
        var bytes = new byte[array.Count * SharedArrays.ElementSize(array.Type)];
        file.ReadExactly(bytes);
        return MemoryMarshal.Cast<byte, T>(bytes).ToArray();
    }
}
