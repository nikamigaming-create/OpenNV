using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// A sheet that lies aslant in its box, such as a piece of roof. The box does not say which of its sides is the high one, but only one way of
/// lying looks like the picture.
/// </summary>
internal sealed class TacticsSlope
{
    // The corners of a box from above, once round it.
    private static readonly (int X, int Z)[] Round = [(0, 0), (0, 1), (1, 1), (1, 0)];

    private readonly TacticsPoint _size;
    private readonly float _thick;
    // How high each corner of the sheet's upper side lies, in units.
    private readonly float[] _heights;

    /// <param name="thick">In units.</param>
    internal TacticsSlope(TacticsTile tile, float thick)
    {
        (_size, _thick) = (tile.Shape.Size, thick);
        float[][] ways = [[0, 0, 1, 1], [1, 1, 0, 0], [0, 1, 1, 0], [1, 0, 0, 1], [1, 1, 1, 1]];
        _heights = ways.Select(way => Array.ConvertAll(way, high => Mathf.Lerp(thick, _size.Y, high))).MaxBy(heights => Likeness(tile, heights))!;
    }

    private Vector3 Corner(float[] heights, int corner, bool isUpper) =>
        new(Round[corner].X * _size.X, heights[corner] - (isUpper ? 0 : _thick), Round[corner].Z * _size.Z);

    /// <summary>How much of the picture and of the sheet's own outline is covered by both.</summary>
    private float Likeness(TacticsTile tile, float[] heights)
    {
        var dots = new Vector2[8];
        for (var corner = 0; corner < 8; corner++)
        {
            var place = Corner(heights, corner % 4, corner < 4);
            var (right, down) = TacticsCamera.Dot(place.X, place.Y, place.Z);
            dots[corner] = new(tile.Shape.Left + right, tile.Shape.Top + down);
        }
        var (both, either) = (0, 0);
        for (var row = 0; row < tile.Picture.Height; row++)
            for (var column = 0; column < tile.Picture.Width; column++)
            {
                var isPainted = tile.Picture.Rgba[(row * tile.Picture.Width + column) * 4 + 3] >= 128;
                var isInside = IsCovered(new(column + .5f, row + .5f), dots);
                if (isPainted && isInside) both++;
                if (isPainted || isInside) either++;
            }
        return both / (float)Math.Max(either, 1);
    }

    /// <summary>Whether one of the sheet's six sides covers a dot. Its first four corners are the upper ones.</summary>
    private static bool IsCovered(Vector2 dot, Vector2[] corners)
    {
        if (IsWithin(dot, corners[0], corners[1], corners[2], corners[3]) || IsWithin(dot, corners[4], corners[5], corners[6], corners[7])) return true;
        for (var corner = 0; corner < 4; corner++)
        {
            var next = (corner + 1) % 4;
            if (IsWithin(dot, corners[corner], corners[next], corners[next + 4], corners[corner + 4])) return true;
        }
        return false;
    }

    private static bool IsWithin(Vector2 dot, params ReadOnlySpan<Vector2> corners)
    {
        var (left, right) = (0, 0);
        for (var corner = 0; corner < corners.Length; corner++)
        {
            var side = (corners[(corner + 1) % corners.Length] - corners[corner]).Cross(dot - corners[corner]);
            if (side > 0) left++;
            if (side < 0) right++;
        }
        return left == 0 || right == 0;
    }

    internal void Build(TacticsFabric fabric, TacticsPlacement placed, TacticsSheetPlace picture, int stuff)
    {
        Side([0, 1, 2, 3], [true, true, true, true]);
        Side([3, 2, 1, 0], [false, false, false, false]);
        for (var corner = 0; corner < 4; corner++)
        {
            var next = (corner + 1) % 4;
            Side([next, corner, corner, next], [true, true, false, false]);
        }

        void Side(int[] corners, bool[] isUpper)
        {
            Span<Vector3> places = stackalloc Vector3[4];
            for (var one = 0; one < 4; one++) places[one] = World(Corner(_heights, corners[one], isUpper[one]));
            var normal = (places[2] - places[0]).Cross(places[1] - places[0]).Normalized();
            Span<int> points = stackalloc int[4];
            for (var one = 0; one < 4; one++)
            {
                // The underside has the colours of the upper one.
                var seen = Corner(_heights, corners[one], true);
                var (right, down) = TacticsCamera.Dot(seen.X, seen.Y, seen.Z);
                points[one] = fabric.Point(places[one], normal, (picture.Corner + new Vector2(right, down)) / TacticsSheets.Side, stuff);
            }
            fabric.Square(points[0], points[1], points[2], points[3]);
        }

        Vector3 World(Vector3 at) => TacticsWorldShape.Metres(placed.From.X + at.X, placed.From.Y + at.Y, placed.From.Z + at.Z);
    }
}
