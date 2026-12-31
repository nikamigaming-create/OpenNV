using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>Where a wildlife camera stands at one moment, what it looks at, and how much of it fills the picture.</summary>
/// <param name="High">How many metres are in the picture from its foot to its top, at the distance of what it looks at.</param>
/// <param name="Deep">How many metres before and behind that are sharp.</param>
internal readonly record struct WildlifeView(Vector3 Eye, Vector3 Look, float High, float Deep);

/// <summary>A long lens: it brings something far away close and lets everything before and behind it go soft.</summary>
internal sealed class WildlifeLens
{
    // Degrees. A longer lens than the narrowest of these would show the haze more than the animal.
    private const float Narrowest = 4.5f, Widest = 62, SoftBelow = 34;
    private const float Softness = .085f;

    internal CameraAttributesPractical Glass { get; } = new() { DofBlurFarEnabled = true, DofBlurNearEnabled = true };

    internal static void Prepare()
    {
        RenderingServer.CameraAttributesSetDofBlurQuality(RenderingServer.DofBlurQuality.High, useJitter: false);
        RenderingServer.CameraAttributesSetDofBlurBokehShape(RenderingServer.DofBokehShape.Circle);
    }

    internal void Point(Camera3D camera, WildlifeView view, float metresToWorld = 1)
    {
        camera.LookAtFromPosition(view.Eye, view.Look);
        var far = view.Eye.DistanceTo(view.Look);
        camera.Fov = Math.Clamp(Mathf.RadToDeg(2 * MathF.Atan(view.High / (2 * far))), Narrowest, Widest);
        camera.Attributes = Glass;
        Glass.DofBlurAmount = Softness * Mathf.SmoothStep(SoftBelow, SoftBelow * .5f, camera.Fov);
        Glass.DofBlurFarDistance = far + view.Deep;
        Glass.DofBlurFarTransition = Math.Max(3 * metresToWorld, far * .9f);
        Glass.DofBlurNearDistance = Math.Max(.4f * metresToWorld, far - view.Deep - .5f * metresToWorld);
        Glass.DofBlurNearTransition = Math.Max(.3f * metresToWorld, far * .45f);
    }

    /// <summary>The same row without its tremor: every value becomes the mean of those round it, the nearer the more.</summary>
    /// <param name="width">How many places on either side still count for much.</param>
    internal static Vector3[] Calm(Vector3[] row, float width)
    {
        var reach = Mathf.CeilToInt(width * 3);
        var share = Enumerable.Range(-reach, 2 * reach + 1).Select(off => MathF.Exp(-off * off / (2 * width * width))).ToArray();
        var whole = share.Sum();
        var calm = new Vector3[row.Length];
        for (var at = 0; at < row.Length; at++)
        {
            var sum = Vector3.Zero;
            for (var off = -reach; off <= reach; off++) sum += row[Math.Clamp(at + off, 0, row.Length - 1)] * share[off + reach];
            calm[at] = sum / whole;
        }
        return calm;
    }

    internal static float[] Calm(float[] row, float width) => [.. Calm([.. row.Select(value => new Vector3(value, 0, 0))], width).Select(value => value.X)];
}
