using OpenNV.Runtime.Formats.Tactics;
using V = System.Numerics.Vector3;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// Intersection of several orthographic silhouettes. A vertex belongs to a cell of the signed
/// field and is shared by every adjacent face. No face is made from a backdrop or the tile box.
/// </summary>
internal sealed class TacticsContour
{
    private readonly TacticsSilhouette[] _views;
    private readonly float _step;
    private readonly V _low;
    private readonly int _row;
    private readonly int _plane;
    private readonly int _layers;
    private readonly float[] _field;
    private readonly int[] _corners;
    private readonly List<V> _points = [];
    private readonly List<int> _order = [];

    internal TacticsContour(TacticsSilhouette[] views, float density)
    {
        _views = views;
        // Each ground diagonal is seen head on. The height range is the intersection of the
        // vertical ranges after undoing the shortening of the other ground diagonal.
        var a = Interval(V.UnitX);
        var b = Interval(V.UnitY);
        var bottom = float.NegativeInfinity;
        var top = float.PositiveInfinity;
        foreach (var view in views)
        {
            var axis = view.Turn % 2 == 0 ? b : a;
            var sign = view.Turn is 0 or 3 ? -.5f : .5f;
            var lower = Math.Min(sign * axis.Low, sign * axis.High);
            var upper = Math.Max(sign * axis.Low, sign * axis.High);
            bottom = Math.Max(bottom, (view.Top + lower - view.Height) / TacticsSilhouette.Vertical);
            top = Math.Min(top, (view.Top + upper) / TacticsSilhouette.Vertical);
        }
        var low = new V(a.Low, b.Low, bottom);
        var high = new V(a.High, b.High, top);
        var size = V.Max(V.Zero, high - low);
        // Aim for roughly one to two source pixels between sample points, with bounded memory
        // for machinery spanning entire buildings. The outer layer must remain outside.
        var widest = Math.Max(size.X, Math.Max(size.Y, size.Z));
        _step = Math.Max(density * Math.Clamp(widest / 66, .78f, 2.8f), Math.Max(widest / 240, MathF.Cbrt(size.X * size.Y * size.Z / 980000)));
        _low = low - new V(_step * 2 + 2);
        _row = Count(size.X);
        _plane = _row * Count(size.Y);
        _layers = Count(size.Z);
        _field = new float[_plane * _layers];
        _corners = new int[_field.Length];

        int Count(float span) => 6 + (int)MathF.Ceiling((span + 4) / _step);

        (float Low, float High) Interval(V axis)
        {
            var low = float.NegativeInfinity;
            var high = float.PositiveInfinity;
            foreach (var view in views)
            {
                var unit = V.Dot(view.Right, axis);
                if (unit == 0) continue;
                var from = -unit * view.Left;
                var to = from + unit * view.Width;
                low = Math.Max(low, Math.Min(from, to));
                high = Math.Min(high, Math.Max(from, to));
            }
            return (low, high);
        }
    }

    internal (V[] Points, int[] Order) Build(float allowance, int mode)
    {
        var rows = _plane / _row;
        var limits = TacticsLimits.From(_views);
        for (var z = 0; z < _layers; z++)
            for (var y = 0; y < rows; y++)
                for (var x = 0; x < _row; x++)
                {
                    var at = _low + new V(x, y, z) * _step;
                    var value = mode switch
                    {
                        0 => limits.Depth(at),
                        1 => Math.Min(limits.Depth(at) + Math.Max(_step * 3, limits.Top * .18f), at.Z + 1.35f),
                        _ => at.Z + Math.Max(2, limits.Top * .12f),
                    };
                    foreach (var view in _views)
                    {
                        value = Math.Min(value, view.Depth(at));
                        if (value <= -3) break;
                    }
                    _field[z * _plane + y * _row + x] = value + allowance;
                }
        Separate();
        for (var z = 0; z < _layers - 1; z++)
            for (var y = 0; y < rows - 1; y++)
                for (var x = 0; x < _row - 1; x++)
                {
                    var i = z * _plane + y * _row + x;
                    if (!Crosses(i)) continue;
                    _corners[i] = _points.Count;
                    _points.Add(_low + (new V(x, y, z) + Corner(i)) * _step);
                    Join(i, 1, _row, _plane);
                    Join(i, _row, _plane, 1);
                    Join(i, _plane, 1, _row);
                }
        return ([.. _points], [.. _order]);
    }

    private bool Crosses(int i)
    {
        var f = _field;
        var inside = f[i] > 0;
        return (f[i + 1] > 0) != inside || (f[i + _row] > 0) != inside || (f[i + _row + 1] > 0) != inside ||
            (f[i + _plane] > 0) != inside || (f[i + _plane + 1] > 0) != inside ||
            (f[i + _plane + _row] > 0) != inside || (f[i + _plane + _row + 1] > 0) != inside;
    }

    // Two diagonally touching components on a sample face would make four triangles share
    // an edge. Remove only the less certain of the touching samples. Repeat to stability.
    private void Separate()
    {
        bool changed;
        do
        {
            changed = false;
            for (var i = _plane + _row + 1; i < _field.Length - _plane - _row - 1; i++)
            {
                if (_field[i] <= 0) continue;
                Check(i, 1, _row);
                Check(i, 1, -_row);
                Check(i, 1, _plane);
                Check(i, 1, -_plane);
                Check(i, _row, _plane);
                Check(i, _row, -_plane);
            }
        } while (changed);

        void Check(int i, int u, int v)
        {
            if (_field[i] <= 0 || _field[i + u] > 0 || _field[i + v] > 0 || _field[i + u + v] <= 0) return;
            var other = i + u + v;
            var weaker = _field[i] < _field[other] ? i : other;
            _field[weaker] = -.15f;
            changed = true;
        }
    }

    private V Corner(int i)
    {
        var sum = V.Zero;
        var count = 0;
        for (var half = 0; half <= 1; half++)
            for (var side = 0; side <= 1; side++)
            {
                var plane = i + _plane * half;
                Along(plane + _row * side, 1, new(0, side, half), V.UnitX);
                Along(plane + side, _row, new(side, 0, half), V.UnitY);
                Along(i + _row * half + side, _plane, new(side, half, 0), V.UnitZ);
            }
        // Keep a narrow margin to avoid inverted or zero-area triangles near the grid corners.
        return V.Clamp(sum / count, new V(.08f), new V(.92f));

        void Along(int start, int delta, V offset, V axis)
        {
            var (lo, hi) = (_field[start], _field[start + delta]);
            if (lo > 0 == hi > 0) return;
            sum += offset + axis * (lo / (lo - hi));
            count++;
        }
    }

    private void Join(int i, int edge, int u, int v)
    {
        var positive = _field[i] > 0;
        if (positive == _field[i + edge] > 0) return;
        if (!positive) (u, v) = (v, u);
        var (a, b, c, d) = (_corners[i], _corners[i - u], _corners[i - u - v], _corners[i - v]);
        // The four corners straddle this crossing in four different quadrants. A short diagonal
        // can run outside a concave outline. First require both triangles to face out of the field.
        var axis = (edge == 1 ? V.UnitX : edge == _row ? V.UnitY : V.UnitZ) * (positive ? 1 : -1);
        var ac = MathF.Min(Area(a, b, c), Area(c, d, a));
        var bd = MathF.Min(Area(b, c, d), Area(d, a, b));
        if (MathF.Max(ac, bd) <= 0) throw new InvalidDataException("A contour cell folded back on itself.");
        if (ac <= 0 || (bd > 0 && V.DistanceSquared(_points[b], _points[d]) < V.DistanceSquared(_points[a], _points[c])))
            (a, b, c, d) = (b, c, d, a);

        float Area(int x, int y, int z) => V.Dot(axis, V.Cross(_points[y] - _points[x], _points[z] - _points[x]));
        _order.Add(a);
        _order.Add(b);
        _order.Add(c);
        _order.Add(a);
        _order.Add(c);
        _order.Add(d);
    }
}
