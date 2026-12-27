using Godot;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Clips the painted parts of existing triangles in the projector's frame.
/// Its X axis is the right side of the picture, Z is down and Y is toward the viewer.</summary>
internal sealed class WorldPaintClip
{
    private readonly Vector3 _half;
    private readonly float _threshold;

    internal WorldPaintClip(Vector3 size, float normalFade)
    {
        if (!size.IsFinite() || size.X <= 0 || size.Y <= 0 || size.Z <= 0 ||
            !float.IsFinite(normalFade) || normalFade is < 0 or > 1)
            throw new InvalidDataException("Invalid wall paint projection volume.");
        _half = size * .5f;
        _threshold = normalFade;
    }

    internal readonly record struct Corner(Vector3 At, Vector3 Normal);
    internal readonly List<Vector3> Positions = [];
    internal readonly List<Vector3> Normals = [];
    internal readonly List<Vector2> Coordinates = [];
    internal readonly List<float> Opacity = [];

    internal void Add(Corner a, Corner b, Corner c)
    {
        // A Godot front face winds clockwise. Do not paint its back or
        // let a nearby floor acquire a stripe from a perpendicular wall.
        var front = (c.At - a.At).Cross(b.At - a.At);
        if (front.Y <= 0 || front.Y <= _threshold * front.Length()) return;
        var high = a.At.Max(b.At).Max(c.At);
        var low = a.At.Min(b.At).Min(c.At);
        if (low.X > _half.X || low.Y > _half.Y || low.Z > _half.Z ||
            high.X < -_half.X || high.Y < -_half.Y || high.Z < -_half.Z) return;

        // Each plane can add at most one corner to this convex polygon.
        Span<Corner> from = stackalloc Corner[9];
        Span<Corner> to = stackalloc Corner[9];
        from[0] = a;
        from[1] = b;
        from[2] = c;
        var count = 3;
        for (var plane = 0; plane < 6; ++plane)
        {
            var axis = plane / 2;
            var sign = 1 - 2 * (plane & 1);
            var last = from[count - 1];
            var left = _half[axis] - sign * last.At[axis];
            var length = 0;
            for (var i = 0; i < count; ++i)
            {
                var current = from[i];
                var right = _half[axis] - sign * current.At[axis];
                if (left < 0 && right > 0 || left > 0 && right < 0)
                {
                    var f = left / (left - right);
                    var position = last.At.Lerp(current.At, f);
                    position[axis] = sign * _half[axis];
                    to[length++] = new(position, last.Normal.Lerp(current.Normal, f));
                }
                if (right >= 0) to[length++] = current;
                last = current;
                left = right;
            }
            if (length < 3) return;
            count = length;
            var swap = from;
            from = to;
            to = swap;
        }

        front = front.Normalized();
        for (var i = 2; i < count; ++i)
        {
            var across = from[i].At - from[0].At;
            var along = from[i - 1].At - from[0].At;
            if (across.Cross(along).Dot(front) <= 1e-10f) continue;
            Keep(from[0], front);
            Keep(from[i - 1], front);
            Keep(from[i], front);
        }
    }

    private void Keep(Corner vertex, Vector3 front)
    {
        // Separate paint from its backing by less than one millimetre.
        // The offset in projector space is continuous over adjoining triangles.
        Positions.Add(vertex.At + Vector3.Up * .0008f);
        var normal = vertex.Normal.Normalized();
        if (normal.Dot(front) <= 0) normal = front;
        Normals.Add(normal);
        Coordinates.Add(new(Math.Clamp(.5f + vertex.At.X / (_half.X * 2), 0, 1),
            Math.Clamp(.5f + vertex.At.Z / (_half.Z * 2), 0, 1)));
        Opacity.Add(Math.Clamp((normal.Y - _threshold) / Math.Max(1e-5f, 1 - _threshold), 0, 1));
    }
}
