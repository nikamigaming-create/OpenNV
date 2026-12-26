using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Where the camera is at a moment and what it looks at.</summary>
internal readonly record struct ClassicTrackPoint(float At, Vector3 Eye, Vector3 Aim);

/// <summary>One long move of the camera through many points. It passes each of them at its time and never halts or jerks on the way.</summary>
internal sealed class ClassicFilmTrack(params ClassicTrackPoint[] points)
{
    internal void Lead(Camera3D camera, float seconds)
    {
        var at = Mathf.Clamp(seconds, points[0].At, points[^1].At);
        var number = Math.Min(Array.FindLastIndex(points, point => point.At <= at), points.Length - 2);
        var (from, to) = (points[number], points[number + 1]);
        var way = (at - from.At) / (to.At - from.At);
        camera.Position = Bend(from.Eye, to.Eye, Speed(number, point => point.Eye), Speed(number + 1, point => point.Eye), to.At - from.At, way);
        camera.LookAt(Bend(from.Aim, to.Aim, Speed(number, point => point.Aim), Speed(number + 1, point => point.Aim), to.At - from.At, way));
    }

    // How fast it goes through a point: as fast as the way from the point before to the one after asks for. It begins and ends at rest.
    private Vector3 Speed(int number, Func<ClassicTrackPoint, Vector3> what) => number == 0 || number == points.Length - 1
        ? Vector3.Zero
        : (what(points[number + 1]) - what(points[number - 1])) / (points[number + 1].At - points[number - 1].At);

    private static Vector3 Bend(Vector3 from, Vector3 to, Vector3 leaves, Vector3 arrives, float lasts, float way)
    {
        var (square, cube) = (way * way, way * way * way);
        return from * (2 * cube - 3 * square + 1) + leaves * (lasts * (cube - 2 * square + way)) + to * (3 * square - 2 * cube) + arrives * (lasts * (cube - square));
    }
}
