using Godot;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Lets the lamps around the eye throw shadows, as many as the graphics card has time for. One that does draws its surroundings six times over,
/// but only when something near it has moved. Where rays find what stands still, only what moves is drawn.
/// </summary>
internal static class LampShadows
{
    private const int Fewest = 2, Most = 16;
    private const float Reach = 25, Bulb = .15f, LargestFitting = 3, Around = 1;
    private const double Look = .15, FadeSeconds = .4;
    private static readonly HashSet<OmniLight3D> Lamps = [], LookedAt = [], AmongThings = [], Fading = [];
    private static HashSet<OmniLight3D> _chosen = [];
    private static double _sinceLook;
    private static int _room = 6;

    static LampShadows() => NativeRayScene.GivenUp += () =>
    {
        foreach (var lamp in Lamps.Where(GodotObject.IsInstanceValid)) SeeWithoutRays(lamp);
    };

    internal static void Join(OmniLight3D lamp)
    {
        lamp.ShadowEnabled = false;
        if (NativeRayScene.Supported) lamp.ShadowCasterMask &= ~NativeRayScene.Layers;
        if (!Lamps.Add(lamp)) return;
        lamp.TreeExiting += () =>
        {
            LookedAt.Remove(lamp);
            AmongThings.Remove(lamp);
            Fading.Remove(lamp);
            _chosen.Remove(lamp);
        };
    }

    /// <summary>The lamps that burn within reach, nearest first.</summary>
    internal static IEnumerable<OmniLight3D> Burning(Vector3 eye, float reach, IReadOnlySet<OmniLight3D>? favoured = null) => Lamps
        .Where(lamp => GodotObject.IsInstanceValid(lamp) && lamp.IsInsideTree() && lamp.IsVisibleInTree() && lamp.LightEnergy > .01f)
        // One that is favoured stays until another is clearly nearer.
        .Select(lamp => (Lamp: lamp, Away: lamp.GlobalPosition.DistanceTo(eye) - (favoured?.Contains(lamp) == true ? 1.5f : 0)))
        .Where(row => row.Away < reach).OrderBy(row => row.Away).Select(row => row.Lamp);

    /// <summary>Called once for each frame with whatever view is looked through.</summary>
    internal static void Advance(Viewport view, double seconds)
    {
        if (RenderingRoom.Advance(view, seconds)) _room = Math.Clamp(_room + (RenderingRoom.Busy > .75 ? -1 : RenderingRoom.Busy < .5 ? 1 : 0), Fewest, Most);
        Fade(seconds);
        _sinceLook += seconds;
        if (_sinceLook < Look || view.GetCamera3D() is not { } camera) return;
        _sinceLook = 0;
        Lamps.RemoveWhere(lamp => !GodotObject.IsInstanceValid(lamp));
        Choose(camera.GlobalPosition);
    }

    private static void Choose(Vector3 eye)
    {
        var chosen = Burning(eye, Reach, _chosen).Take(_room).ToHashSet();
        foreach (var lamp in chosen.Where(lamp => !lamp.ShadowEnabled))
        {
            LookAround(lamp);
            lamp.ShadowOpacity = 0;
            lamp.ShadowEnabled = true;
        }
        Fading.UnionWith(chosen.Except(_chosen));
        Fading.UnionWith(_chosen.Except(chosen));
        _chosen = chosen;
    }

    /// <summary>Shadows come and go softly, or a room would change at once when one lamp takes the place of another.</summary>
    private static void Fade(double seconds)
    {
        if (Fading.Count == 0) return;
        var step = (float)(seconds / FadeSeconds);
        Fading.RemoveWhere(lamp =>
        {
            var goal = _chosen.Contains(lamp) ? 1f : 0f;
            lamp.ShadowOpacity = Mathf.MoveToward(lamp.ShadowOpacity, goal, step);
            if (lamp.ShadowOpacity != goal) return false;
            lamp.ShadowEnabled = goal != 0;
            return true;
        });
    }

    /// <summary>
    /// Whether walls stop the light of a lamp. Rooms were lit by people who knew that light goes through walls in these games, and who put
    /// lamps outside to fill a room with a little light. Such a lamp stands by itself; one that seems to burn has things around it.
    /// </summary>
    internal static bool KeptInByWalls(OmniLight3D lamp) => AmongThings.Contains(lamp);

    private static void SeeWithoutRays(OmniLight3D lamp)
    {
        lamp.ShadowCasterMask |= NativeRayScene.Layers;
        if (LookedAt.Contains(lamp) && !KeptInByWalls(lamp)) lamp.ShadowCasterMask &= ~NativeRayScene.ShellLayer;
    }

    /// <summary>
    /// Finds what a lamp stands among. A bulb sits inside its own fitting, which would keep all of its light, so the fitting stands in the way
    /// of no lamp.
    /// </summary>
    internal static void LookAround(OmniLight3D lamp)
    {
        if (!LookedAt.Add(lamp)) return;
        var bulb = new Aabb(lamp.GlobalPosition, Vector3.Zero).Grow(Bulb);
        foreach (var found in RenderingServer.InstancesCullAabb(bulb.Grow(Around - Bulb), lamp.GetWorld3D().Scenario))
        {
            if (GodotObject.InstanceFromId((ulong)found) is not MeshInstance3D { Mesh: { } mesh } fitting) continue;
            var room = fitting.GlobalTransform * mesh.GetAabb();
            if (room.GetLongestAxisSize() > LargestFitting) continue;
            AmongThings.Add(lamp);
            if (!room.Intersects(bulb)) continue;
            fitting.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            NativeRayScene.MarkFitting(fitting);
        }
        if (!NativeRayScene.Supported) SeeWithoutRays(lamp);
    }
}
