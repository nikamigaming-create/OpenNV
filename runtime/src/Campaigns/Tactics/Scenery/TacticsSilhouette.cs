using OpenNV.Runtime.Formats.Tactics;
using V = System.Numerics.Vector3;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// One orthographic observation of a tile. Coordinates in the reconstruction are pixels along
/// the two ground diagonals and vertically, at the same scale on all axes. The origin is the
/// centre of the base of the tile. The turns send (a,b) to (b,-a), (-a,-b), (-b,a).
/// </summary>
internal sealed class TacticsSilhouette
{
    internal const float Scale = 8.48528137f;
    internal const float Vertical = TacticsCamera.Up / Scale;
    private const int Margin = 3;
    private readonly int _stride;
    private readonly float[] _field;

    internal int Turn { get; }
    internal TacticsTile Tile { get; }
    internal int Width => Tile.Picture.Width;
    internal int Height => Tile.Picture.Height;
    internal int Opaque { get; }
    internal V Right { get; }
    internal V Down { get; }
    internal V Eye { get; }
    internal float Left { get; private set; }
    internal float Top { get; private set; }
    internal float U0 { get; }
    internal float U1 { get; }
    internal float D0 { get; }
    internal float D1 { get; }
    private float HalfPlus { get; }
    private float HalfMinus { get; }

    internal TacticsSilhouette(int turn, TacticsTile tile)
    {
        Turn = turn;
        Tile = tile;
        Right = turn switch { 0 => V.UnitX, 1 => V.UnitY, 2 => -V.UnitX, 3 => -V.UnitY, _ => throw new ArgumentOutOfRangeException(nameof(turn)) };
        Down = .5f * V.Cross(Right, V.UnitZ) - Vertical * V.UnitZ;
        Eye = V.Cross(Down, Right);
        var (x, _, z) = tile.Shape.Size;
        Left = tile.Shape.Left + TacticsCamera.Across * (x - z) * .5f;
        Top = tile.Shape.Top - TacticsCamera.Along * (x + z) * .5f;
        _stride = Width + 2 * Margin;
        _field = new float[_stride * (Height + 2 * Margin)];
        var rgba = tile.Picture.Rgba;
        U0 = D0 = float.PositiveInfinity;
        U1 = D1 = float.NegativeInfinity;
        var (plus0, plus1, minus0, minus1) = (U0, U1, U0, U1);
        for (var j = 0; j < Height; j++)
            for (var i = 0; i < Width; i++)
            {
                var alpha = rgba[(i + Width * j) * 4 + 3];
                if (alpha < 128) continue;
                _field[(j + Margin) * _stride + i + Margin] = 1;
                Opaque++;
                var (u, d) = (i + .5f - Left, j + .5f - Top);
                U0 = Math.Min(U0, u);
                U1 = Math.Max(U1, u);
                D0 = Math.Min(D0, d);
                D1 = Math.Max(D1, d);
                plus0 = Math.Min(plus0, d + u * .5f);
                plus1 = Math.Max(plus1, d + u * .5f);
                minus0 = Math.Min(minus0, d - u * .5f);
                minus1 = Math.Max(minus1, d - u * .5f);
            }
        HalfPlus = (plus0 + plus1) * .5f;
        HalfMinus = (minus0 + minus1) * .5f;
        Distance();
    }

    // Opposite views have the same horizontal extent. Adjacent views share the projected
    // coordinate d + u/2 = d' - u'/2. Fit both constraints together, retaining world scale
    // and the average height. A single bad trim must not move a whole object.
    internal static void Register(IReadOnlyList<TacticsSilhouette> pictures)
    {
        var turns = new TacticsSilhouette?[4];
        foreach (var p in pictures) turns[p.Turn] = p;
        Span<float> shift = stackalloc float[8];
        shift.Clear();
        for (var step = 0; step < 20; step++)
            for (var i = 0; i < 4; i++)
            {
                if (turns[i] is not { } p) continue;
                var next = (i + 1) % 4;
                if (turns[next] is { } q)
                {
                    var drift = p.HalfPlus - q.HalfMinus + shift[i + 4] - shift[next + 4] + (shift[i] + shift[next]) * .5f;
                    var move = Math.Clamp(drift, -3f, 3f) * .32f;
                    shift[i + 4] -= move;
                    shift[next + 4] += move;
                    shift[i] -= .5f * move;
                    shift[next] -= .5f * move;
                }
                if (i > 1 || turns[i + 2] is not { } other) continue;
                var mismatch = (p.U0 + p.U1 + other.U0 + other.U1) * .5f + shift[i] + shift[i + 2];
                shift[i] -= .4f * mismatch;
                shift[i + 2] -= .4f * mismatch;
            }
        foreach (var p in pictures)
        {
            var trim = Math.Clamp((p.Height + p.Width) * .036f, 1, 9);
            p.Left -= Math.Clamp(shift[p.Turn], -trim, trim);
            p.Top -= Math.Clamp(shift[p.Turn + 4], -trim, trim);
        }
    }

    internal (float U, float D) Project(V at) => (V.Dot(at, Right) + Left, V.Dot(at, Down) + Top);

    internal float Depth(V at)
    {
        var (u, d) = Project(at);
        return Read(u, d);
    }

    private float Read(float u, float d)
    {
        u += Margin - .5f;
        d += Margin - .5f;
        var i = (int)u;
        var j = (int)d;
        if (u < 0 || d < 0 || i >= _stride - 1 || j >= Height + 2 * Margin - 1) return -Margin;
        var n = j * _stride + i;
        var a = _field[n] + (u - i) * (_field[n + 1] - _field[n]);
        n += _stride;
        var b = _field[n] + (u - i) * (_field[n + 1] - _field[n]);
        return a + (d - j) * (b - a);
    }

    // Two chamfer passes in each direction on both sides of the half-pixel contour.
    private void Distance()
    {
        var field = _field;
        var inside = new float[field.Length];
        for (var n = 0; n < field.Length; n++)
        {
            inside[n] = field[n] > 0 ? 1e5f : 0;
            field[n] = field[n] > 0 ? 0 : 1e5f;
        }
        Sweep(inside);
        Sweep(field);
        for (var n = 0; n < field.Length; n++) field[n] = inside[n] > 0 ? inside[n] - .5f : .5f - Math.Min(Margin, field[n]);

        void Sweep(float[] f)
        {
            for (var n = _stride + 1; n < f.Length - _stride - 1; n++) Relax(n, -1);
            for (var n = f.Length - _stride - 2; n > _stride; n--) Relax(n, 1);

            void Relax(int n, int step)
            {
                var m = n + step * _stride;
                f[n] = Math.Min(f[n], Math.Min(1 + Math.Min(f[n + step], f[m]), 1.41421356f + Math.Min(f[m + 1], f[m - 1])));
            }
        }
    }
}
