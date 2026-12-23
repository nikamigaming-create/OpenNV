using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Looks for things that switch instead of blending. The eye moves on one frame and holds still on the next, so whatever differs
/// between those two pictures changed in the world and not in the view. A blend alters a few dots of a patch each frame; a thing
/// that pops alters most of it at once.
/// </summary>
internal sealed class PopWatch(Node owner, string folder, string name)
{
    private const int Patch = 16;
    private byte[]? _before; private Vector2I _size;
    internal int Pairs { get; private set; }
    internal int Pops { get; private set; }
    internal int Worst { get; private set; }
    private readonly Dictionary<int, int> _restless = [];

    internal async Task Look(bool held)
    {
        await owner.ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        using var picture = owner.GetViewport().GetTexture().GetImage(); picture.Convert(Image.Format.Rgb8); var now = picture.GetData(); _size = picture.GetSize();
        if (held && _before is { } before && before.Length == now.Length)
        {
            Pairs++; var patches = new List<Vector2I>();
            for (var y = 0; y + Patch <= _size.Y; y += Patch)
                for (var x = 0; x + Patch <= _size.X; x += Patch)
                {
                    var changed = 0;
                    for (var dy = 0; dy < Patch; dy++)
                        for (var at = ((y + dy) * _size.X + x) * 3; at < ((y + dy) * _size.X + x + Patch) * 3; at += 3)
                            if (Math.Abs(now[at] - before[at]) + Math.Abs(now[at + 1] - before[at + 1]) + Math.Abs(now[at + 2] - before[at + 2]) > 54) changed++;
                    if (changed < Patch * Patch * .4) continue;
                    // What flickers in one spot again and again is a flame or a sign, not a thing arriving.
                    var spot = y / Patch * 1000 + x / Patch; _restless[spot] = _restless.GetValueOrDefault(spot) + 1; if (_restless[spot] <= 3) patches.Add(new(x, y));
                }
            if (patches.Count >= 3)
            {
                Pops++;
                if (patches.Count > Worst)
                {
                    Worst = patches.Count; using var old = Image.CreateFromData(_size.X, _size.Y, false, Image.Format.Rgb8, before);
                    using var pair = Image.CreateEmpty(_size.X * 2, _size.Y, false, Image.Format.Rgb8); pair.BlitRect(old, new(Vector2I.Zero, _size), Vector2I.Zero);
                    foreach (var at in patches) for (var edge = 0; edge < Patch; edge++) { picture.SetPixel(at.X + edge, at.Y, Colors.Red); picture.SetPixel(at.X, at.Y + edge, Colors.Red); }
                    pair.BlitRect(picture, new(Vector2I.Zero, _size), new(_size.X, 0)); pair.SaveJpg(Path.Combine(folder, $"pop-{name}.jpg"), .85f);
                }
            }
        }
        _before = now;
    }

    /// <summary>Follows a way at a given speed, holding still on every second frame.</summary>
    internal async Task Follow(Func<float, (Vector3 At, Vector3 Toward)> way, float length, float speed, Action<Vector3, Vector3> place, Action idle)
    {
        var gone = 0f; var paused = 0;
        while (gone < length)
        {
            await owner.ToSignal(owner.GetTree(), SceneTree.SignalName.ProcessFrame); if (owner.GetTree().Paused) { idle(); _before = null; if (++paused > 3000) throw new TimeoutException("The game stayed stopped."); continue; }
            gone += speed * Math.Clamp((float)owner.GetProcessDeltaTime(), .004f, .05f) * 2; var (at, toward) = way(gone); place(at, toward); await Look(false);
            await owner.ToSignal(owner.GetTree(), SceneTree.SignalName.ProcessFrame); place(at, toward); await Look(true);
        }
        GD.Print($"OPENNV_POP_WATCH {name} speed={speed:f0} metres={length:f0} pairs={Pairs} pops={Pops} worstPatches={Worst}");
    }
}
