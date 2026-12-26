using System.Diagnostics;
using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Looks for things that switch instead of blending. The eye moves on one frame and holds still for the next two, so whatever differs
/// between those three pictures changed in the world and not in the view. A blend alters a few dots of a patch each frame; a thing
/// that pops alters most of it at once, and then stays. Grass in the wind and flames go on changing.
/// </summary>
internal sealed class PopWatch(Node owner, string folder, string name, Func<string> state)
{
    private const int Patch = 16;
    private Vector2I _size;
    private string _before = "";
    internal int Looks { get; private set; }
    internal int Pops { get; private set; }
    internal int Worst { get; private set; }

    /// <summary>Takes the three pictures from where the eye now stands, and compares them.</summary>
    internal async Task Look(Action hold)
    {
        var moved = await Picture();
        hold();
        var held = await Picture();
        hold();
        var after = await Picture();
        var (before, now) = (_before, state());
        _before = now;
        Looks++;
        var patches = new List<Vector2I>();
        for (var y = 0; y + Patch <= _size.Y; y += Patch)
            for (var x = 0; x + Patch <= _size.X; x += Patch)
                if (Changed(moved, held, x, y) >= Patch * Patch * .4f && Changed(held, after, x, y) < Patch * Patch * .1f) patches.Add(new(x, y));
        if (patches.Count < 3) return;
        Pops++;
        GD.Print($"OPENNV_POP {name} look={Looks} patches={patches.Count} before=({before}) now=({now})");
        if (patches.Count <= Worst) return;
        Worst = patches.Count;
        Save(moved, held, patches);
    }

    private async Task<byte[]> Picture()
    {
        await owner.ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        using var picture = owner.GetViewport().GetTexture().GetImage();
        picture.Convert(Image.Format.Rgb8);
        _size = picture.GetSize();
        return picture.GetData();
    }

    private int Changed(byte[] one, byte[] other, int x, int y)
    {
        var changed = 0;
        for (var row = y; row < y + Patch; row++)
            for (var at = (row * _size.X + x) * 3; at < (row * _size.X + x + Patch) * 3; at += 3)
                if (Math.Abs(other[at] - one[at]) + Math.Abs(other[at + 1] - one[at + 1]) + Math.Abs(other[at + 2] - one[at + 2]) > 54) changed++;
        return changed;
    }

    private void Save(byte[] before, byte[] after, List<Vector2I> patches)
    {
        using var old = Image.CreateFromData(_size.X, _size.Y, false, Image.Format.Rgb8, before);
        using var now = Image.CreateFromData(_size.X, _size.Y, false, Image.Format.Rgb8, after);
        foreach (var at in patches) for (var edge = 0; edge < Patch; edge++)
        {
            now.SetPixel(at.X + edge, at.Y, Colors.Red);
            now.SetPixel(at.X, at.Y + edge, Colors.Red);
        }
        using var pair = Image.CreateEmpty(_size.X * 2, _size.Y, false, Image.Format.Rgb8);
        pair.BlitRect(old, new(Vector2I.Zero, _size), Vector2I.Zero);
        pair.BlitRect(now, new(Vector2I.Zero, _size), new(_size.X, 0));
        pair.SaveJpg(Path.Combine(folder, $"pop-{name}.jpg"), .85f);
    }

    /// <summary>Follows a way at a given speed, stopping for each look. The way goes by the clock on the wall: slow pictures must not give the loading more time than a traveller would.</summary>
    internal async Task Follow(Func<float, (Vector3 At, Vector3 Toward)> way, float length, float speed, Action<Vector3, Vector3> place, Action idle)
    {
        var ring = new RingWatch();
        var gone = 0f;
        var paused = 0;
        var clock = Stopwatch.GetTimestamp();
        while (gone < length)
        {
            await owner.ToSignal(owner.GetTree(), SceneTree.SignalName.ProcessFrame);
            if (owner.GetTree().Paused)
            {
                if (++paused > 3000) throw new TimeoutException("The game stayed stopped.");
                idle();
                clock = Stopwatch.GetTimestamp();
                continue;
            }
            gone += speed * (float)Stopwatch.GetElapsedTime(clock).TotalSeconds;
            clock = Stopwatch.GetTimestamp();
            var (at, toward) = way(gone);
            place(at, toward);
            ring.Look();
            await Look(() => place(at, toward));
        }
        GD.Print($"OPENNV_POP_WATCH {name} speed={speed:f0} metres={length:f0} looks={Looks} pops={Pops} worstPatches={Worst}");
        ring.Report(name);
    }
}
