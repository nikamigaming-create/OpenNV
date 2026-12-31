using System.ComponentModel;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("All films of a game: which there are, when they are shown, and whether they are staged in 3D.")]
[SharedDocument("films.list")]
internal sealed record FilmList(FilmListRow[] Films);

internal sealed record FilmListRow(
    string Name,
    string[] StartedBy,
    FilmOriginal Original,
    [property: Description("The document of the staged film. Without it only the original can be shown.")] string? Scene = null);

/// <summary>Makes the parts of the module films: a list of all, and one recording of each film that is staged in 3D.</summary>
internal sealed class FilmParts : IPartMaker
{
    internal const string Module = "films", List = "list";
    private const int SamplesPerSecond = 30;
    // So long before a cut the old picture is still there.
    private const float BeforeCut = .0005f;

    private readonly Node _parent;
    private readonly string _name;
    private readonly IFalloutClassicOwnedSource _game;
    private readonly ClassicMapCatalog _common;
    private readonly ClassicOwnedWorldAssets _assets;
    private readonly StageFiles _stage;
    private ClassicCountry? _country;

    internal FilmParts(SharedRequest request, Node parent)
    {
        (_parent, _name) = (parent, request.Game);
        _game = NotedGameSource.Open(request.Game, request.Install);
        _common = new(_game, request.Game);
        _assets = new(request.Stage);
        _stage = new(request.Stage, _assets);
    }

    /// <summary>Is told of the film whenever it goes from one sample to the next, with the seconds of both.</summary>
    internal Action<ClassicStagedFilm, float, float>? Between { get; init; }

    internal static IReadOnlyList<string> Names(string game) => [List, .. ClassicStagedFilms.Names(game)];

    public void Make(string name, SharedPart part)
    {
        using var catalog = new ClassicMapCatalog(new NotedGameSource(_game, part), _name);
        if (name == List) part.Document(List, All(catalog), SharedOrigin.Local);
        else Record(name, catalog, part);
    }

    private FilmList All(ClassicMapCatalog catalog)
    {
        var staged = ClassicStagedFilms.Names(_name);
        return new([.. catalog.EffectiveLogicalPaths("art/cuts/", ".mve").Select(path => Path.GetFileNameWithoutExtension(path).ToLowerInvariant()).Order(StringComparer.Ordinal)
            .Select(film => new FilmListRow(film, FilmStarts.Of(_name, film), Original(catalog, film), staged.Contains(film) ? $"{Module}/{film}.json" : null))]);
    }

    private FilmOriginal Original(ClassicMapCatalog catalog, string film)
    {
        string? Present(string path)
        {
            try { catalog.Read(path, out _); return path; }
            catch (FileNotFoundException) { return null; }
        }
        var music = ClassicFilm.MusicOf(_name, film);
        return new($"art/cuts/{film}.mve", Present($"text/english/cuts/{film}.sve"), Present($"art/cuts/{film}.cfg"), music);
    }

    private void Record(string name, ClassicMapCatalog catalog, SharedPart part)
    {
        var scene = Open(name, catalog);
        try
        {
            using var sound = new FilmReelSound(ClassicFilm.Load(catalog, _name, name), scene);
            using var book = new SceneBook(part, _stage, name, FilmRecorder.Layers);
            var recorder = new FilmRecorder(_name, scene, part, book);
            var samples = new List<float>();
            foreach (var at in Moments([.. scene.CutTimes]))
            {
                if (!sound.Reach(TimeSpan.FromSeconds(at))) break;
                if (samples.Count > 0) Between?.Invoke(scene, samples[^1], at);
                scene.Show(TimeSpan.FromSeconds(at));
                recorder.Watch(samples.Count, sound.Shade);
                samples.Add(at);
            }
            part.Document(name, recorder.Write(SharedIdentity.Film(_name, name), FilmStarts.Of(_name, name), (float)sound.Ends!.Value.TotalSeconds, samples, Original(catalog, name)), SharedOrigin.Local);
        }
        finally { Close(scene); }
    }

    /// <summary>Puts a film up as the screen in the game does, in a world of its own.</summary>
    private ClassicStagedFilm Open(string name, ClassicMapCatalog catalog)
    {
        var set = new ClassicFilmSet(catalog, _assets, new ClassicArtCache(path => catalog.Read(path, out _)), () => _country ??= Land(), null);
        var scene = ClassicStagedFilms.Open(_name, name, set) ?? throw new InvalidOperationException($"{name} is not staged.");
        var stage = new SubViewport { OwnWorld3D = true };
        _parent.AddChild(stage);
        stage.AddChild(scene);
        return scene;
    }

    private static void Close(ClassicStagedFilm scene)
    {
        scene.Strike();
        scene.GetParent().Free();
    }

    private ClassicCountry Land()
    {
        var country = new ClassicCountry();
        _parent.AddChild(country);
        country.Configure(_common, new ClassicArtCache(path => _common.Read(path, out _)), _assets);
        return country;
    }

    /// <summary>Thirty moments in each second, and both sides of every cut.</summary>
    private static IEnumerable<float> Moments(float[] cuts)
    {
        var next = 0;
        for (var picture = 0; ; picture++)
        {
            var at = picture / (float)SamplesPerSecond;
            for (; next < cuts.Length && cuts[next] <= at; next++)
            {
                if (cuts[next] - BeforeCut > (picture - 1) / (float)SamplesPerSecond) yield return cuts[next] - BeforeCut;
                if (cuts[next] < at) yield return cuts[next];
            }
            yield return at;
        }
    }

    public void Dispose()
    {
        _assets.Dispose();
        _common.Dispose();
        _game.Dispose();
    }
}
