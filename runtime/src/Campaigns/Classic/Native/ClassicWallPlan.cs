using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The line a straight stretch of wall stands on. Walls run along X or along Z; the original shows their sides towards +Z and towards -X.</summary>
internal readonly record struct ClassicWallLine(bool AlongX, float At)
{
    internal Vector3 Way => AlongX ? Vector3.Right : Vector3.Back;
    internal Vector3 Front => AlongX ? Vector3.Back : Vector3.Left;
    internal ClassicTownLie Lie => AlongX ? ClassicTownLie.AlongX : ClassicTownLie.AlongZ;

    /// <summary>A point of the wall: so far along it, so high, and so far out on its front side.</summary>
    internal Vector3 Point(float along, float up, float out_) => AlongX ? new(along, up, At + out_) : new(At - out_, up, along);
}

/// <summary>A doorway or window: from where to where, from its sill to its head, and whether its two sides belong to this wall or to the next.</summary>
internal sealed record ClassicWallOpening(float From, float To, float Low, float High, bool LeftSide, bool RightSide, ClassicWallFeature? Shape = null)
{
    internal bool Door => Low <= 0;
}

/// <summary>
/// One stretch of wall to be built. The number makes this one differ from others of its kind. Left and Right say how it ends,
/// and World is where its own zero lies along the whole map.
/// </summary>
internal sealed record ClassicWallPlan(ClassicWallLine Line, float From, float To, float Height, ClassicWallOpening[] Openings, int Number,
    ClassicWallEnd Left = ClassicWallEnd.Straight, ClassicWallEnd Right = ClassicWallEnd.Straight, float World = 0)
{
    internal float Middle => (From + To) / 2;
    internal float Length => To - From;

    /// <summary>Keep the doorway in the original position even when the ends are extended to meet a corner.</summary>
    internal static ClassicWallPlan FromDrawing(bool alongX, Vector3 start, Vector3 end, float before, float after,
        Color[,] picture, float ground, float drawnHeight, float up, float? height, int number)
    {
        var line = new ClassicWallLine(alongX, alongX ? start.Z : start.X);
        float first = alongX ? start.X : start.Z, last = alongX ? end.X : end.Z;
        int width = picture.GetLength(0);
        float step = (last - first) / width;
        if (!float.IsFinite(step) || Math.Abs(step) < 1e-6f || up <= 0 || drawnHeight <= 0)
            throw new InvalidDataException("Invalid town wall projection.");
        float a = first - step * before, b = last + step * after;
        float from = Math.Min(a, b), to = Math.Max(a, b), high = height ?? drawnHeight / up;
        var openings = new List<ClassicWallOpening>();
        foreach (var hole in ClassicWallOpenings.Find(picture, ground, drawnHeight, 1 / Math.Abs(step), up))
        {
            float left = first + step * hole.From, right = first + step * hole.To;
            if (left > right) (left, right) = (right, left);
            bool begins = step > 0 ? hole.From > 0 : hole.To < width;
            bool ends = step > 0 ? hole.To < width : hole.From > 0;
            left = begins ? Math.Max(left, from) : from;
            right = ends ? Math.Min(right, to) : to;
            float sill = hole.Low / up, head = Math.Min(hole.High / up, high);
            if (right - left > .01f && head - sill > .01f) openings.Add(new(left, right, sill, head, begins, ends));
        }
        return new(line, from, to, high, [.. openings.OrderBy(opening => opening.From)], number);
    }

    /// <summary>A stretch whose openings are known by its picture. From and to are where it begins and ends, and at tells where a column of the picture is.</summary>
    internal static ClassicWallPlan FromList(ClassicWallLine line, float from, float to, float height, ClassicWallPiece? piece, Func<float, float> at, int number, ClassicWallEnd left, ClassicWallEnd right, float world)
    {
        ClassicWallOpening[] openings = [];
        if (piece?.Kind is { } kind)
        {
            var middle = kind != "corner" ? at(piece.Column) : right is ClassicWallEnd.Outer or ClassicWallEnd.Inner ? to : from;
            var shape = ClassicWallFeature.Of(kind, middle, line.AlongX);
            openings = [new(shape.From, shape.To, 0, 0, shape.From > from, shape.To < to, shape)];
        }
        return new(line, from, to, height, openings, number, left, right, world);
    }

    /// <summary>A dice throw of this wall, the same every time.</summary>
    internal float Dice(int throw_) => ClassicCountryMap.Hash(Number, throw_, 611);

    /// <summary>The upright strips between these places that no opening takes, each with its lower and upper end.</summary>
    internal IEnumerable<(float Left, float Right, float Low, float High)> Strips(IEnumerable<float> places, float foot)
    {
        var stops = places.Concat(Openings.SelectMany(opening => new[] { opening.From, opening.To })).Append(From).Append(To)
            .Where(place => place >= From && place <= To).Distinct().Order().ToArray();
        for (var stop = 0; stop + 1 < stops.Length; stop++)
        {
            float left = stops[stop], right = stops[stop + 1];
            if (right - left < .002f) continue;
            var low = foot;
            foreach (var opening in Openings.Where(opening => opening.From < right - .001f && opening.To > left + .001f).OrderBy(opening => opening.Low))
            {
                if (opening.Low > low) yield return (left, right, low, opening.Low);
                low = opening.High;
            }
            if (low < Height - .01f) yield return (left, right, low, Height);
        }
    }

    /// <summary>What of a level line at this height runs through the wall and not through an opening.</summary>
    internal IEnumerable<(float From, float To)> Level(float height)
    {
        var start = From;
        foreach (var opening in Openings.Where(opening => opening.Low < height && opening.High > height).OrderBy(opening => opening.From))
        {
            if (opening.From - start > .05f) yield return (start, opening.From);
            start = opening.To;
        }
        if (To - start > .05f) yield return (start, To);
    }
}

/// <summary>Finds the doorways and windows of a wall in its straightened picture.</summary>
internal static class ClassicWallOpenings
{
    // Anything narrower or lower is a crack, a gap between two boards or a slip of the brush.
    private const float Narrowest = .3f, Lowest = .3f;

    /// <summary>An opening in points of the picture: columns, and rows above the ground.</summary>
    internal readonly record struct Hole(int From, int To, float Low, float High);

    /// <param name="ground">The row of the picture on which the wall stands.</param>
    /// <param name="height">How many rows the wall is high.</param>
    /// <param name="across">How many columns make a metre.</param>
    /// <param name="up">How many rows make a metre.</param>
    internal static Hole[] Find(Color[,] picture, float ground, float height, float across, float up)
    {
        var width = picture.GetLength(0);
        var spans = new (float Low, float High)?[width];
        for (var column = 0; column < width; column++) spans[column] = Widest(picture, column, ground, height, up);
        var holes = new List<Hole>();
        for (var start = 0; start < width; start++)
        {
            if (spans[start] is not { } first) continue;
            var end = start + 1;
            while (end < width && spans[end] is { } next && Math.Min(next.High, first.High) - Math.Max(next.Low, first.Low) > Lowest * up) end++;
            if (end - start >= Narrowest * across)
            {
                var rows = spans[start..end].Select(span => span!.Value).ToArray();
                holes.Add(new(start, end, Middle(rows.Select(row => row.Low)), Middle(rows.Select(row => row.High))));
            }
            start = end - 1;
        }
        return [.. holes];
    }

    // The largest stretch of one column with nothing painted in it, below the top edge of the wall.
    private static (float Low, float High)? Widest(Color[,] picture, int column, float ground, float height, float up)
    {
        var low = Math.Min(picture.GetLength(1), (int)MathF.Round(ground));
        var top = Math.Max(0, (int)MathF.Round(ground - height));
        while (top < low && picture[column, top].A == 0) top++;
        (int From, int To) widest = (0, 0);
        var start = top;
        for (var row = top; row <= low; row++)
        {
            if (row < low && picture[column, row].A == 0) continue;
            if (row - start > widest.To - widest.From) widest = (start, row);
            start = row + 1;
        }
        if (widest.To - widest.From < Lowest * up || top == low) return null;
        // A drawn foot is a little uneven: what all but reaches the ground is a doorway.
        var sill = ground - widest.To;
        return (sill < .25f * up ? 0 : sill, ground - widest.From);
    }

    private static float Middle(IEnumerable<float> values)
    {
        var order = values.Order().ToArray();
        return order[order.Length / 2];
    }
}
