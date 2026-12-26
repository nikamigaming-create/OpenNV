using System.Buffers.Binary;
using System.Globalization;
using System.Text;

namespace OpenNV.Runtime.Formats.SpeedTree;

/// <summary>A curve of a tree file: how a value runs from one end of a branch to the other, and how far chance may take it off that.</summary>
internal sealed class FalloutSpeedTreeCurve
{
    private readonly (float X, float Y, float TangentX, float TangentY, float Reach)[] _points;
    internal float Low { get; }
    internal float High { get; }
    internal float Variance { get; }

    private FalloutSpeedTreeCurve(float low, float high, float variance, (float, float, float, float, float)[] points)
    {
        Low = low;
        High = high;
        Variance = variance;
        _points = points;
    }

    internal static FalloutSpeedTreeCurve Parse(string text)
    {
        var words = text.Split([' ', '\t', '\r', '\n', '{', '}'], StringSplitOptions.RemoveEmptyEntries);
        if (words.Length < 5 || words[0] != "BezierSpline") throw new InvalidDataException("Tree curve is not a Bezier curve.");
        float Number(int index) => float.TryParse(words[index], NumberStyles.Float, CultureInfo.InvariantCulture, out var value) && float.IsFinite(value)
            ? value : throw new InvalidDataException("Tree curve has an invalid number.");
        var count = (int)Number(4);
        if (count < 1 || words.Length < 5 + count * 5) throw new InvalidDataException("Tree curve is cut short.");
        return new(Number(1), Number(2), Number(3), Enumerable.Range(0, count)
            .Select(index => 5 + index * 5).Select(at => (Number(at), Number(at + 1), Number(at + 2), Number(at + 3), Number(at + 4))).ToArray());
    }

    /// <summary>The curve's own height, 0 to 1, at a place along it.</summary>
    internal float Shape(float x)
    {
        if (_points.Length == 1 || x <= _points[0].X) return _points[0].Y;
        for (var index = 1; index < _points.Length; index++)
        {
            var a = _points[index - 1];
            var b = _points[index];
            if (x > b.X) continue;
            float ax = a.X + a.TangentX * a.Reach, ay = a.Y + a.TangentY * a.Reach, bx = b.X - b.TangentX * b.Reach, by = b.Y - b.TangentY * b.Reach;
            float low = 0, high = 1, t = .5f;
            for (var step = 0; step < 14; step++)
            {
                t = (low + high) / 2;
                if (Cubic(a.X, ax, bx, b.X, t) < x) low = t; else high = t;
            }
            return Math.Clamp(Cubic(a.Y, ay, by, b.Y, t), 0, 1);
        }
        return _points[^1].Y;
    }

    private static float Cubic(float a, float b, float c, float d, float t)
    {
        var u = 1 - t;
        return u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d;
    }
    internal float At(float x) => Low + (High - Low) * Shape(x);
    /// <param name="chance">From -1 to 1.</param>
    internal float At(float x, float chance) => At(x) + Variance * chance;
}

/// <summary>One order of branches: the trunk, the limbs on it, the twigs on those, and last the leaves.</summary>
internal sealed record FalloutSpeedTreeLevel(FalloutSpeedTreeCurve Disturbance, FalloutSpeedTreeCurve Gravity, FalloutSpeedTreeCurve Length,
    FalloutSpeedTreeCurve Radius, FalloutSpeedTreeCurve Taper, FalloutSpeedTreeCurve StartAngle, int Sides, int Segments,
    float FirstChild, float LastChild, float ChildFrequency, float TileAround, float TileAlong, bool WholeTilesAlong);

/// <param name="Corners">Texture places of the four corners: top right, top left, bottom left, bottom right, with 1 at the top.</param>
internal sealed record FalloutSpeedTreeLeaf(string Texture, float[] Tint, float TintVariance, float PivotX, float PivotY, float Width, float Height, float[] Corners);

/// <param name="Height">Zero for a ball.</param>
internal readonly record struct FalloutSpeedTreeObstacle(float X, float Y, float Z, float Radius, float Height);

/// <summary>
/// A SpeedTree file of the game: not a mesh, but the recipe a tree is grown from. A run of numbered fields; curves are written out as text.
/// </summary>
internal sealed record FalloutSpeedTreeFile(string Bark, int Seed, float Size, float SizeVariance, IReadOnlyList<FalloutSpeedTreeLevel> Levels,
    IReadOnlyList<FalloutSpeedTreeLeaf> Leaves, float LeafSpacing, IReadOnlyList<FalloutSpeedTreeObstacle> Obstacles)
{
    internal static FalloutSpeedTreeFile Read(ReadOnlyMemory<byte> payload)
    {
        var data = payload.Span;
        var at = 0;
        uint Word(ReadOnlySpan<byte> from)
        {
            if (at + 4 > from.Length) throw new InvalidDataException("Tree file ends inside a field.");
            at += 4;
            return BinaryPrimitives.ReadUInt32LittleEndian(from[(at - 4)..]);
        }
        int Whole(ReadOnlySpan<byte> from) => (int)Word(from);
        float Real(ReadOnlySpan<byte> from)
        {
            var value = BitConverter.UInt32BitsToSingle(Word(from));
            return float.IsFinite(value) ? value : throw new InvalidDataException("Tree file has an invalid number.");
        }
        bool Flag(ReadOnlySpan<byte> from) => at < from.Length ? from[at++] != 0 : throw new InvalidDataException("Tree file ends inside a flag.");
        string Text(ReadOnlySpan<byte> from)
        {
            var length = Whole(from);
            if (length < 0 || length > from.Length - at) throw new InvalidDataException("Tree file has an invalid text length.");
            at += length;
            return Encoding.Latin1.GetString(from.Slice(at - length, length));
        }
        FalloutSpeedTreeCurve Curve(ReadOnlySpan<byte> from) => FalloutSpeedTreeCurve.Parse(Text(from));

        if (Word(data) != 1000 || !Text(data).StartsWith("__IdvSpt_", StringComparison.Ordinal)) throw new InvalidDataException("Not a tree file.");
        string? bark = null;
        var seed = 0;
        float size = 0, sizeVariance = 0, spacing = 0;
        var levels = new List<FalloutSpeedTreeLevel>();
        var leaves = new List<FalloutSpeedTreeLeaf>();
        var obstacles = new List<FalloutSpeedTreeObstacle>();
        var curves = new Dictionary<uint, FalloutSpeedTreeCurve>();
        var numbers = new float[17];
        var tint = new float[3];
        float tintVariance = 0;
        var texture = "";
        float pivotX = 0, pivotY = 0, width = 0, height = 0;
        var ended = false;
        while (at < data.Length && !ended)
        {
            var field = Word(data);
            switch (field)
            {
                case 1001 or 1002 or 1003 or 1004 or 1005 or 1007 or 1009 or 1010 or 1011 or 1012 or 1015 or 8000 or 8001 or 9000 or 9001 or 9005 or 9006
                    or 10000 or 10003 or 10004 or 10001 or 11000 or 11001 or 12000 or 12001:
                    if (field is 10003 or 10004) Word(data);
                    break;
                case 1006 or 1014 or 1013:
                    Word(data);
                    break;
                case 1016:
                    curves.Clear();
                    Array.Clear(numbers);
                    break;
                case 1017:
                    FalloutSpeedTreeCurve Need(uint name) => curves.GetValueOrDefault(name) ?? throw new InvalidDataException($"Tree branch level lacks curve {name}.");
                    if (levels.Count >= 16) throw new InvalidDataException("Tree has too many branch levels.");
                    levels.Add(new(Need(6000), Need(6001), Need(6004), Need(6005), Need(6006), Need(6007),
                        Math.Clamp((int)numbers[8], 3, 32), Math.Clamp((int)numbers[9], 1, 64), Math.Clamp(numbers[10], 0, 1), Math.Clamp(numbers[11], 0, 1),
                        numbers[12], numbers[13], numbers[14], numbers[16] != 0));
                    break;
                case 1008:
                    leaves.Add(new(texture, [.. tint], tintVariance, pivotX, pivotY, width, height, []));
                    break;
                case 2000:
                    bark = Text(data);
                    break;
                case 2002:
                    Flag(data);
                    break;
                case 2005:
                    seed = Whole(data);
                    break;
                case 2006:
                    size = Real(data);
                    break;
                case 2007:
                    sizeVariance = Real(data);
                    break;
                case 2001 or 2003:
                    Real(data);
                    break;
                case >= 6000 and <= 6007 or 6017:
                    curves[field] = Curve(data);
                    break;
                case 6008 or 6009:
                    numbers[field - 6000] = Whole(data);
                    break;
                case >= 6010 and <= 6014:
                    numbers[field - 6000] = Real(data);
                    break;
                case 6015 or 6016:
                    numbers[field - 6000] = Flag(data) ? 1 : 0;
                    break;
                case 3007:
                    spacing = Real(data);
                    break;
                case 3000 or 3001 or 3002 or 3004 or 3005 or 3008 or 3010:
                    Word(data);
                    break;
                case 3003 or 3006 or 3009:
                    Flag(data);
                    break;
                case 4000:
                    Flag(data);
                    break;
                case 4001:
                    for (var index = 0; index < 3; index++) tint[index] = Real(data);
                    break;
                case 4002:
                    tintVariance = Real(data);
                    break;
                case 4003:
                    texture = Text(data);
                    break;
                case 4004:
                    pivotX = Real(data);
                    pivotY = Real(data);
                    Real(data);
                    break;
                case 4005:
                    Real(data);
                    Real(data);
                    Real(data);
                    break;
                case 4006:
                    width = Real(data);
                    height = Real(data);
                    Real(data);
                    break;
                case 4007:
                    Real(data);
                    break;
                case >= 5000 and <= 5004:
                    for (var index = 0; index < 3; index++) Real(data);
                    break;
                case 5005:
                    Real(data);
                    break;
                case 5006:
                    Flag(data);
                    break;
                case 8003 or 8005 or 8009:
                    for (var index = 0; index < 13; index++) Real(data);
                    break;
                case 8002 or 8004 or 8006 or 8007 or 8008:
                    Word(data);
                    break;
                case >= 9002 and <= 9014:
                    Word(data);
                    break;
                case 11002:
                    Word(data);
                    break;
                case 10002:
                    var pictures = Whole(data);
                    if (pictures != leaves.Count) throw new InvalidDataException("Tree leaf pictures and leaf declarations differ.");
                    for (var leaf = 0; leaf < pictures; leaf++)
                    {
                        var corners = new float[8];
                        for (var index = 0; index < 8; index++) corners[index] = Real(data);
                        leaves[leaf] = leaves[leaf] with { Corners = corners };
                    }
                    break;
                case 12002:
                    obstacles.Add(new(Real(data), Real(data), Real(data), Real(data), 0));
                    break;
                case 12003:
                    obstacles.Add(new(Real(data), Real(data), Real(data), Real(data), Real(data)));
                    break;
                // From here on: ground shadow, fronds, layered bark and the editor's own places. None of it shapes the tree.
                case >= 13000 and < 27000:
                    ended = true;
                    break;
                default: throw new NotSupportedException($"Tree file field {field} at {at - 4} is unknown.");
            }
        }
        if (bark is null || size <= 0 || levels.Count < 2) throw new InvalidDataException("Tree file has no size, bark or branches.");
        if (leaves.Any(leaf => leaf.Corners.Length != 8)) throw new InvalidDataException("Tree leaf has no picture.");
        return new(bark, seed, size, sizeVariance, levels, leaves, spacing, obstacles);
    }
}
