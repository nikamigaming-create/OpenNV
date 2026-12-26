using Godot;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Lays stand-ins over the full things they replace: the same view twice, once with either of them in the last part of the full world. What
/// differs is what somebody sees change when a thing passes from the one to the other.
/// </summary>
internal sealed class SwapWatch(Node owner, string folder)
{
    // The stand-ins then begin at three quarters of the way out, a little nearer than they ever do in the game.
    private const float Narrowed = .75f;
    // A difference that an attentive eye makes out, summed over red, green and blue.
    private const int Seen = 36;
    private int _looks;

    /// <param name="hold">Keeps the eye where it is.</param>
    internal async Task Look(Action hold)
    {
        // Wind, clouds and people change the picture as well, so the same is measured once without any swap.
        var before = await Picture(hold, 1);
        var still = await Picture(hold, 1);
        var swapped = await Picture(hold, Narrowed);
        NativeExteriorDetailBlend.ThingsShare = 1;
        var (moved, _) = Difference(before, still);
        var (changed, by) = Difference(still, swapped);
        GD.Print($"OPENNV_SWAP look={++_looks} changed={changed:p2} ofWhichByItself={moved:p2} by={by:f0} of 765");
        Save(still, swapped);
    }

    private async Task<Image> Picture(Action hold, float share)
    {
        NativeExteriorDetailBlend.ThingsShare = share;
        // What stands beyond the circle is chosen anew and put up over a few pictures.
        for (var frame = 0; frame < 20; frame++)
        {
            hold();
            await owner.ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        }
        var picture = owner.GetViewport().GetTexture().GetImage();
        picture.Convert(Image.Format.Rgb8);
        return picture;
    }

    private static (float Share, float By) Difference(Image one, Image other)
    {
        byte[] first = one.GetData(), second = other.GetData();
        int count = 0;
        long sum = 0;
        for (var at = 0; at < first.Length; at += 3)
        {
            var by = Math.Abs(first[at] - second[at]) + Math.Abs(first[at + 1] - second[at + 1]) + Math.Abs(first[at + 2] - second[at + 2]);
            if (by > Seen)
            {
                count++;
                sum += by;
            }
        }
        return (count * 3f / first.Length, count == 0 ? 0 : (float)sum / count);
    }

    private void Save(Image full, Image standIn)
    {
        var size = full.GetSize();
        using var pair = Image.CreateEmpty(size.X, size.Y * 2, false, Image.Format.Rgb8);
        pair.BlitRect(full, new(Vector2I.Zero, size), Vector2I.Zero);
        pair.BlitRect(standIn, new(Vector2I.Zero, size), new(0, size.Y));
        pair.SaveJpg(Path.Combine(folder, $"swap-{_looks:00}.jpg"), .92f);
    }
}
