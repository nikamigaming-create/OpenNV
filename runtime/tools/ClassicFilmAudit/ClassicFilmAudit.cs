using Godot;
using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Plays films over a running scene the way the game does, watches that the scene stands still, holds each film against
/// the clock on the wall, tells when its first sound leaves the mixer, ends the last one with a key, and can keep one
/// picture of each. "credits" in place of a film rolls the credits.
/// Arguments: install, campaign, private output directory or "-", film names. With "--stage=<New Vegas data>" among them
/// the films that have been staged in 3D are shown as that, with a picture every few seconds.
/// </summary>
public sealed partial class ClassicFilmAudit : Node
{
    private const double PictureAt = 6;
    private const double SkipAt = 8;
    // A film may take this much longer than its pictures: the start, and what the sound card holds back.
    private const double Patience = 2;
    private const string Credits = "credits", Stage = "--stage=", Stills = "--stills=";
    /// <summary>For so long a moment runs before its still is taken, so that light and dust have settled.</summary>
    private const int SettlingFrames = 60;
    private const double StagedPictureEvery = 1;
    private const double CreditsPictureAt = 14, CreditsSkipAt = 16;
    // Quieter than this counts as silence, for the file as for the mixer.
    private const float Audible = .003f;

    private static bool Recorded => OS.HasFeature("movie");

    private ClassicFilmSet? _set;
    private ClassicCountry? _country;

    private ClassicCountry Land(ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets)
    {
        AddChild(new RuntimeNifApplicationClock());
        var country = new ClassicCountry();
        AddChild(country);
        country.Configure(catalog, new ClassicArtCache(path => catalog.Read(path, out _)), assets);
        return country;
    }

    public override async void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs().Where(arg => !arg.StartsWith("--", StringComparison.Ordinal)).ToArray();
            var (look, stills) = (Option(Stage), Option(Stills));
            if (args.Length < 4) throw new ArgumentException("Provide install, campaign, private output directory or -, and film names.");
            using IFalloutClassicOwnedSource source = args[1] == "fallout-2" ? Fo2NativeOwnedSource.LoadInstall(args[0]) : Fallout1OwnedContentSource.LoadInstall(args[0]);
            using var catalog = new ClassicMapCatalog(source, args[1]);
            using var assets = look is null ? null : new ClassicOwnedWorldAssets(look);
            if (assets is not null) _set = new(catalog, assets, new ClassicArtCache(path => catalog.Read(path, out _)), () => _country ??= Land(catalog, assets), null);
            foreach (var film in args[3..])
                if (stills is not null) await Take(catalog, film, args[2], [.. stills.Split(',').Select(double.Parse)]);
                else if (film == Credits && _set is null) await Roll(catalog, args[2]);
                else await Watch(catalog, film, args[2], skip: _set is null && film == args[^1] && !Recorded);
            GD.Print($"OPENNV_CLASSIC_FILM_AUDIT_PASS campaign={args[1]} films={args.Length - 3}");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_CLASSIC_FILM_AUDIT_FAIL {error}");
            GetTree().Quit(1);
        }
    }

    private static string? Option(string name) =>
        OS.GetCmdlineUserArgs().FirstOrDefault(arg => arg.StartsWith(name, StringComparison.Ordinal))?[name.Length..];

    /// <summary>Goes straight to some seconds of a staged film and takes a still of each, without its sound.</summary>
    private async Task Take(ClassicMapCatalog catalog, string film, string output, double[] seconds)
    {
        var staged = _set is null ? null : ClassicStagedFilms.Open(catalog.Campaign, film, _set);
        if (staged is null) throw new ArgumentException($"{film} is not staged.");
        AddChild(staged);
        foreach (var second in seconds)
        {
            for (var frame = SettlingFrames; frame >= 0; frame--)
            {
                staged.Show(TimeSpan.FromSeconds(Math.Max(0, second - frame / 60.0)));
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
            await Keep($"{film}-{second:000.0}", output);
        }
        staged.Strike();
        staged.QueueFree();
    }

    private async Task Watch(ClassicMapCatalog catalog, string film, string output, bool skip)
    {
        var (length, firstSound) = Measure(catalog, film);
        var over = false;
        // The land is up before the clock starts, for the films that go out on it.
        if (film is "walkm" or "walkw" or "cathexp" or "timeout" or "elder") _ = _set?.Country();
        var clock = System.Diagnostics.Stopwatch.StartNew();
        var (pictures, slowest, last, recorded) = (0, 0.0, 0.0, 0.0);
        // A recording is made as slowly as it needs. There the frames tell the time.
        double Now() => Recorded ? recorded : clock.Elapsed.TotalSeconds;
        ClassicFilmScreen.Show(this, catalog, [film], _set, () => over = true);
        double? seen = null, heard = null;
        while (!over)
        {
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            recorded += GetProcessDeltaTime();
            var now = Now();
            // What happens before the first picture is only a dark screen.
            (slowest, last) = (seen is null ? 0 : Math.Max(slowest, now - last), now);
            if (over) break;
            var screen = Screen();
            if (screen?.Failure is { } why) throw new InvalidOperationException($"{film} cannot be shown: {why}");
            if (screen is { Picture: > 0 }) seen ??= now;
            var ready = seen ?? now;
            if (Loudness() > Audible) heard ??= now;
            if (now > ready + length + Patience) throw new InvalidOperationException($"{film} does not come to its end.");
            if (!GetTree().Paused) throw new InvalidOperationException("The game goes on behind the film.");
            if (now >= (_set is null ? PictureAt : ready + 1) + pictures * (_set is null ? length : StagedPictureEvery))
            {
                await Keep(_set is null ? film : $"{film}-{pictures:000}", output);
                pictures++;
            }
            if (skip && now >= SkipAt) GetViewport().PushInput(new InputEventKey { Keycode = Key.Escape, PhysicalKeycode = Key.Escape, Pressed = true }, true);
        }
        if (GetTree().Paused) throw new InvalidOperationException("The game stands still after the film.");
        var took = Now();
        if (skip && took > SkipAt + Patience) throw new InvalidOperationException($"The key does not end {film}.");
        if (!skip && took < length) throw new InvalidOperationException($"{film} took {took:0.0} of {length:0.0} seconds.");
        GD.Print($"OPENNV_CLASSIC_FILM_AUDIT film={film} length={length:0.0} opening={seen:0.0} took={took:0.0} skipped={skip} soundAfterPicture={heard - seen:0.00} inFile={firstSound:0.00} slowestFrame={slowest * 1000:0}ms");
    }

    private async Task Roll(ClassicMapCatalog catalog, string output)
    {
        var (over, pictured, skipped) = (false, false, false);
        double? heard = null;
        var clock = System.Diagnostics.Stopwatch.StartNew();
        ClassicCreditsScreen.Show(this, catalog, TimeSpan.Zero, () => over = true);
        while (!over)
        {
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            var now = clock.Elapsed.TotalSeconds;
            if (Loudness() > Audible) heard ??= now;
            if (!over && !pictured && now >= CreditsPictureAt)
            {
                pictured = true;
                await Keep(Credits, output);
            }
            if (!over && !skipped && now >= CreditsSkipAt)
            {
                skipped = true;
                GetViewport().PushInput(new InputEventKey { Keycode = Key.Escape, PhysicalKeycode = Key.Escape, Pressed = true }, true);
            }
            if (now > CreditsSkipAt + Patience) throw new InvalidOperationException("The key does not end the credits.");
        }
        if (GetTree().Paused) throw new InvalidOperationException("The game stands still after the credits.");
        GD.Print($"OPENNV_CLASSIC_CREDITS_AUDIT heardAt={heard:0.00} ended={clock.Elapsed.TotalSeconds:0.0}");
    }

    private ClassicFilmScreen? Screen() => FindChildren("*", "", true, false).OfType<ClassicFilmScreen>().FirstOrDefault();

    private static float Loudness() => Mathf.DbToLinear(Math.Max(AudioServer.GetBusPeakVolumeLeftDb(0, 0), AudioServer.GetBusPeakVolumeRightDb(0, 0)));

    /// <summary>How long the film is, and when the first sound comes in its file.</summary>
    private static (double Length, double? FirstSound) Measure(ClassicMapCatalog catalog, string film)
    {
        using var movie = new Formats.Interplay.InterplayMovie(ClassicFilm.Load(catalog, catalog.Campaign, film).File);
        double? first = null;
        while (movie.NextPicture())
        {
            var loud = Array.FindIndex(movie.Sound, sample => Math.Abs((int)sample) > Audible * short.MaxValue);
            if (first is null && loud >= 0) first = ((movie.PictureCount - 1) * movie.PictureTime).TotalSeconds;
        }
        return ((movie.PictureCount * movie.PictureTime).TotalSeconds, first);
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
