using Godot;
using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Plays films over a running scene the way the game does, watches that the scene stands still, holds each film against
/// the clock on the wall, ends the last one with a key, and can keep one picture of each.
/// Arguments: install, campaign, private output directory or "-", film names.
/// </summary>
public sealed partial class ClassicFilmAudit : Node
{
    private const double PictureAt = 6;
    private const double SkipAt = 8;
    // A film may take this much longer than its pictures: the start, and what the sound card holds back.
    private const double Patience = 2;

    public override async void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length < 4) throw new ArgumentException("Provide install, campaign, private output directory or -, and film names.");
            using IFalloutClassicOwnedSource source = args[1] == "fallout-2" ? Fo2NativeOwnedSource.LoadInstall(args[0]) : Fallout1OwnedContentSource.LoadInstall(args[0]);
            using var catalog = new ClassicMapCatalog(source, args[1]);
            foreach (var film in args[3..]) await Watch(catalog, film, args[2], skip: film == args[^1]);
            GD.Print($"OPENNV_CLASSIC_FILM_AUDIT_PASS campaign={args[1]} films={args.Length - 3}");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_CLASSIC_FILM_AUDIT_FAIL {error}");
            GetTree().Quit(1);
        }
    }

    private async Task Watch(ClassicMapCatalog catalog, string film, string output, bool skip)
    {
        var length = Length(catalog, film);
        var over = false;
        var clock = System.Diagnostics.Stopwatch.StartNew();
        var (pictured, slowest, last) = (false, 0.0, 0.0);
        ClassicFilmScreen.Show(this, catalog, [film], staged: false, () => over = true);
        while (!over)
        {
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            var now = clock.Elapsed.TotalSeconds;
            (slowest, last) = (Math.Max(slowest, now - last), now);
            if (over) break;
            if (now > length + Patience) throw new InvalidOperationException($"{film} does not come to its end.");
            if (!GetTree().Paused) throw new InvalidOperationException("The game goes on behind the film.");
            if (!pictured && now >= PictureAt) { pictured = true; await Keep(film, output); }
            if (skip && now >= SkipAt) GetViewport().PushInput(new InputEventKey { Keycode = Key.Escape, PhysicalKeycode = Key.Escape, Pressed = true }, true);
        }
        if (GetTree().Paused) throw new InvalidOperationException("The game stands still after the film.");
        var took = clock.Elapsed.TotalSeconds;
        if (skip && took > SkipAt + Patience) throw new InvalidOperationException($"The key does not end {film}.");
        if (!skip && took < length) throw new InvalidOperationException($"{film} took {took:0.0} of {length:0.0} seconds.");
        GD.Print($"OPENNV_CLASSIC_FILM_AUDIT film={film} length={length:0.0} took={took:0.0} skipped={skip} slowestFrame={slowest * 1000:0}ms");
    }

    private static double Length(ClassicMapCatalog catalog, string film)
    {
        using var movie = new Formats.Interplay.InterplayMovie(ClassicFilm.Load(catalog, catalog.Campaign, film).File);
        while (movie.NextPicture()) { }
        return (movie.PictureCount * movie.PictureTime).TotalSeconds;
    }

    private async Task Keep(string film, string output)
    {
        if (output == "-" || DisplayServer.GetName() == "headless") return;
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        Directory.CreateDirectory(output);
        using var image = GetViewport().GetTexture().GetImage();
        if (image.SaveJpg(Path.Combine(output, film + ".jpg"), .85f) != Error.Ok) throw new IOException("The picture of the film could not be kept.");
    }
}
