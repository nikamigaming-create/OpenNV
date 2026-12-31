using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>One square of the survey, given in cells of the world map.</summary>
internal sealed record LandSquare(int Number, Rect2 Cells)
{
    internal Vector2 Middle => Cells.GetCenter();

    /// <summary>How far it reaches from west to east and from north to south, in metres.</summary>
    internal Vector2 Metres => Cells.Size * ClassicCountryMap.Metres;

    /// <summary>
    /// Leads from the square's own measure into the scene. There X runs east and Z south from the north-western corner, and
    /// Y is the height of the land, whatever spot of it lies at the origin of the scene.
    /// </summary>
    internal Transform3D Stands(Vector3 country)
    {
        var corner = ClassicCountryMap.Ground(Cells.Position);
        return new(new Basis(LandGrid.East, Vector3.Up, LandGrid.South), country + new Vector3(corner.X, 0, corner.Y));
    }

    /// <summary>Intersect the rotated town and the expanded survey rectangle
    /// on all four separating axes. A town beyond the grid edge can still
    /// obstruct a road approach or a wide detour.</summary>
    internal bool NearRoads(ClassicCountryPlace place)
    {
        var half = Metres * .5f + Vector2.One * LandRoads.Reach;
        var delta = (place.At - Middle).Abs() * ClassicCountryMap.Metres;
        var east = ClassicCountryMap.East.Abs();
        var south = ClassicCountryMap.South.Abs();
        if (delta.X > half.X + east.Dot(place.Half) || delta.Y > half.Y + south.Dot(place.Half)) return false;
        var gap = ClassicCountryMap.Ground(place.At - Middle).Abs() - place.Half;
        var size = east * half.X + south * half.Y;
        return gap.X <= size.X && gap.Y <= size.Y;
    }

    /// <summary>Whether some of the level ground of a place lies in the square.</summary>
    internal bool Meets(ClassicCountryPlace place) => ClassicCountryMap.Outside(place, place.At.Clamp(Cells.Position, Cells.End)) < 10;
}

/// <summary>Divides the land of a campaign into squares, numbered from one, row by row from the north-western corner.</summary>
internal sealed class LandGrid
{
    // About as long as a town and the open ground around it. It makes 110 squares of the world map of either game.
    private const float Side = 420;
    private const string Word = "grid";

    internal static readonly Vector3 East = new(ClassicCountryMap.East.X, 0, ClassicCountryMap.East.Y);
    internal static readonly Vector3 South = new(ClassicCountryMap.South.X, 0, ClassicCountryMap.South.Y);

    internal int Columns { get; }
    internal int Rows { get; }
    internal LandSquare[] Squares { get; }

    internal LandGrid(ClassicCountryMap map)
    {
        Columns = Mathf.RoundToInt(map.Width * ClassicCountryMap.Metres / Side);
        Rows = Mathf.RoundToInt(map.Height * ClassicCountryMap.Metres / Side);
        var size = new Vector2((float)map.Width / Columns, (float)map.Height / Rows);
        Squares = [.. Enumerable.Range(0, Columns * Rows).Select(index => new LandSquare(index + 1, new(new Vector2(index % Columns, index / Columns) * size, size)))];
    }

    internal static bool Asked(string words) => words == Word || words.StartsWith(Word + ":", StringComparison.Ordinal);

    /// <summary>The squares asked for: "grid" is all of them, "grid:12-30,45" those numbers.</summary>
    internal LandSquare[] Chosen(string words)
    {
        if (words == Word) return Squares;
        var numbers = new HashSet<int>();
        foreach (var part in words[(Word.Length + 1)..].Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            var ends = part.Split('-');
            int from = Number(ends[0]), to = Number(ends[^1]);
            if (ends.Length > 2 || from < 1 || to > Squares.Length || from > to) throw new ArgumentException($"There are no squares '{part}': they run from 1 to {Squares.Length}.");
            numbers.UnionWith(Enumerable.Range(from, to - from + 1));
        }
        if (numbers.Count == 0) throw new ArgumentException("No squares are named after '" + Word + ":'.");
        return [.. Squares.Where(square => numbers.Contains(square.Number))];

        static int Number(string text) => int.Parse(text, CultureInfo.InvariantCulture);
    }
}
