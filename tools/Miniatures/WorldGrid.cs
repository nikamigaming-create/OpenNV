using Godot;
using System.Text.Json;

// Origin counts in the loaded record graph. Do not infer draw visibility,
// navigation or population behaviour from this grid.
internal static class WorldGrid
{
    private sealed class Cell
    {
        internal int Count, Actors, Disabled, Unknown;
        internal readonly List<string> Places = [];
    }

    internal static void Write(Landscape land)
    {
        var cells = new Dictionary<(int X, int Y), Cell>();
        Cell At((int, int) key)
        {
            if (!cells.TryGetValue(key, out var cell)) cells[key] = cell = new();
            return cell;
        }
        Cell Position(float x, float y) => At((Mathf.FloorToInt(x), Mathf.FloorToInt(y)));
        foreach (var key in land.Tiles.Keys) At(key);
        foreach (var key in land.CellForms.Keys) At(key);
        foreach (var (name, p) in land.Places) Position(p.X, p.Y).Places.Add(name);
        foreach (var p in land.References)
        {
            var cell = Position(p.Position.X / 4096, p.Position.Y / 4096);
            cell.Count++;
            if (land.Actors.Contains(p.Reference)) cell.Actors++;
            switch (land.Enabled(p.Reference))
            {
                case false: cell.Disabled++; break;
                case null: cell.Unknown++; break;
            }
        }
        foreach (var item in land.Objects)
        {
            var cell = Position(item.Pose[0] / 8192, item.Pose[1] / 8192);
            cell.Count++;
            if (land.Kinds.GetValueOrDefault(item.Id) is "NPC_" or "CREA") cell.Actors++;
        }

        int width = land.Side, units = width == 65 ? 8192 : 4096;
        GD.Print("Grid " + JsonSerializer.Serialize(new
        {
            world = land.Name,
            units,
            cells = cells.Count,
            places = land.Places.Count,
            placements = land.References.Count + land.Objects.Count,
            missing = land.Missing,
            noTransform = land.MissingTransforms
        }));
        foreach (var (key, cell) in cells.OrderByDescending(c => c.Key.Y).ThenBy(c => c.Key.X))
        {
            land.Tiles.TryGetValue(key, out var h);
            float? Seam(int dx, int dy)
            {
                if (h == null || !land.Tiles.TryGetValue((key.X + dx, key.Y + dy), out var next)) return null;
                return Difference(h, next, width, dx == 1) * units;
            }
            GD.Print("Square " + JsonSerializer.Serialize(new
            {
                x = key.X,
                y = key.Y,
                places = cell.Places,
                refs = cell.Count,
                actors = cell.Actors,
                disabled = cell.Disabled,
                unknown = cell.Unknown,
                low = h?.Min() * units,
                high = h?.Max() * units,
                east = Seam(1, 0),
                north = Seam(0, 1)
            }));
        }
    }

    internal static float Difference(float[] current, float[] next, int side, bool east)
    {
        if (side < 2 || current.Length != side * side || next.Length != current.Length)
            throw new InvalidDataException("Incomplete terrain edge");
        int step = east ? side : 1, end = east ? side - 1 : (side - 1) * side;
        float worst = 0;
        for (int k = 0; k < side * step; k += step)
            worst = Math.Max(worst, Math.Abs(current[end + k] - next[k]));
        return worst;
    }
}
