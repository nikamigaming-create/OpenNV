using System.Text.Json;
using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>Measured camera travel through an already running survey. Coordinates are in metres
/// in the local scene frame. Only the observer moves. No features of the scene are replaced.</summary>
internal static class RegionalCamera
{
    private sealed record End(float[] Eye, float[] Aim);
    private sealed record Move(End From, End To, int Frames, float Vertical);
    private sealed record ShotList(float[] Origin, Move[] Moves);

    private static Vector3 Point(float[] values)
    {
        if (values.Length != 3 || !values.All(float.IsFinite)) throw new InvalidDataException("Invalid survey point.");
        return new(values[0], values[1], values[2]);
    }

    internal static async Task Run(string folder, Camera3D view, Vector3 at, Action<Vector3>? advance = null)
    {
        var file = Path.Combine(folder, "flight.json");
        var track = JsonSerializer.Deserialize<ShotList>(File.ReadAllBytes(file)) ?? throw new InvalidDataException("Empty camera track.");
        var origin = at + Point(track.Origin);
        view.MakeCurrent();
        view.GetViewport().Msaa3D = Viewport.Msaa.Msaa2X;
        var frames = 0;
        foreach (var move in track.Moves)
        {
            if (move.Frames <= 0 || !float.IsFinite(move.Vertical) || move.Vertical is <= 0 or >= 175)
                throw new InvalidDataException("Invalid camera timing or lens.");
            var a = Point(move.From.Eye);
            var b = Point(move.To.Eye);
            var start = (Point(move.From.Aim) - a).Normalized();
            var end = (Point(move.To.Aim) - b).Normalized();
            if (start == Vector3.Zero || end == Vector3.Zero || start.Dot(end) <= -.999f)
                throw new InvalidDataException("Ambiguous camera direction.");
            view.Fov = move.Vertical;
            GD.Print($"OPENNV_CAMERA_START frame={Engine.GetFramesDrawn()} eye={origin + a} end={origin + b}");
            for (var frame = -5; frame < move.Frames; frame++)
            {
                var f = Math.Max(0, frame) / (float)Math.Max(1, move.Frames - 1);
                f = .66f * f + .34f * f * f * (3 - 2 * f);
                var eye = origin + a.Lerp(b, f);
                view.LookAtFromPosition(eye, eye + start.Slerp(end, f) * 50);
                advance?.Invoke(eye);
                await view.ToSignal(view.GetTree(), SceneTree.SignalName.ProcessFrame);
                frames++;
            }
        }
        await view.ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GD.Print($"OPENNV_CAMERA_END moves={track.Moves.Length} frames={frames} draw={Engine.GetFramesDrawn()}");
    }
}
