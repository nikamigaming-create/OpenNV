using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// Shows a film over the game, which stands still meanwhile. The original's sound sets the pace; what is seen is either
/// the original's pictures or the scene it was redone as. Any key or the left mouse button ends it.
/// </summary>
internal sealed partial class ClassicFilmScreen : Control
{
    private const int LayerAboveEverything = 13;
    private const float Silence = -80;

    private readonly Queue<ClassicFilmPicture> _waiting = new();
    private string _name = "";
    private ClassicMapCatalog _catalog = null!;
    private Action _done = null!;
    private Task<ClassicFilm> _loading = null!;
    private ClassicFilm? _film;
    private ClassicFilmReel? _reel;
    private ClassicFilmPicture? _unheard;
    private ClassicFilmSound? _sound;
    private ClassicOwnedFont? _font;
    private ClassicStagedFilm? _staged;
    private SubViewport? _stage;
    private Queue<TimeSpan> _rehearsal = [];
    private ImageTexture? _picture;
    private TimeSpan _ends;
    private int _number;
    private string? _failure;
    private bool _paused;

    /// <summary>Shows films one after the other, then goes on. Without a set they are all the originals.</summary>
    internal static void Show(Node owner, ClassicMapCatalog catalog, IReadOnlyList<string> films, ClassicFilmSet? set, Action done)
    {
        if (films.Count == 0)
        {
            done();
            return;
        }
        Open(owner, catalog, films[0], set, () => Show(owner, catalog, [.. films.Skip(1)], set, done));
    }

    private static void Open(Node owner, ClassicMapCatalog catalog, string name, ClassicFilmSet? set, Action done)
    {
        var layer = new CanvasLayer { Name = "ClassicFilmLayer", Layer = LayerAboveEverything, ProcessMode = ProcessModeEnum.Always };
        owner.AddChild(layer);
        var screen = new ClassicFilmScreen
        {
            Name = "ClassicFilm",
            MouseFilter = MouseFilterEnum.Stop,
            TextureFilter = TextureFilterEnum.Linear,
            _name = name,
            _catalog = catalog,
            _done = done,
            _loading = Task.Run(() => ClassicFilm.Load(catalog, catalog.Campaign, name)),
            _staged = set is null ? null : ClassicStagedFilms.Open(catalog.Campaign, name, set),
        };
        screen.SetAnchorsPreset(LayoutPreset.FullRect);
        layer.AddChild(screen);
        screen.TreeExiting += layer.QueueFree;
    }

    /// <summary>The number of the picture on the screen, 0 before the first.</summary>
    internal int Picture => _number;

    /// <summary>Why the film cannot be shown, if it cannot.</summary>
    internal string? Failure => _failure;

    public override void _Ready()
    {
        _paused = GetTree().Paused;
        GetTree().Paused = true;
        if (_staged is null) return;
        _stage = new SubViewport { OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always };
        _stage.AddChild(_staged);
        AddChild(_stage);
        _rehearsal = new(_staged.Rehearsal);
    }

    public override void _Process(double delta)
    {
        if (_failure is not null) return;
        try { Play(); }
        catch (Exception error) { Fail(error); }
        QueueRedraw();
    }

    private void Play()
    {
        if (_reel is null)
        {
            if (!_loading.IsCompleted) return;
            _film = _loading.GetAwaiter().GetResult();
            _font = new(_catalog.Read("font1.aaf", out _), _film.SubtitlePalette, colorTableIndex: 32767);
            _reel = new(_film);
        }
        if (_rehearsal.TryDequeue(out var moment))
        {
            _staged!.Show(moment);
            return;
        }
        if (_sound is null && !Start(_reel)) return;
        TakeSound(_reel);
        var at = _sound!.Heard();
        ShowPicture(at);
        if (_reel.Ended && _waiting.Count == 0 && at >= _ends) Finish(skipped: false);
    }

    // The first few pictures and their sound are ready before anything is seen or heard.
    private bool Start(ClassicFilmReel reel)
    {
        while (_waiting.Count < ClassicFilmReel.PicturesAhead && Read(reel) is { } picture) _waiting.Enqueue(picture);
        if (_waiting.Count < ClassicFilmReel.PicturesAhead && !reel.Ended) return false;
        var mix = _catalog.SoundSettings with { Effects = short.MaxValue };
        _sound = ClassicFilmSound.Create(reel.SoundFormat, mix.Enabled ? mix.Decibels : Silence);
        AddChild(_sound);
        _sound.Start();
        foreach (var picture in _waiting)
            if (!_sound.TryPlay(picture.Sound)) throw new InvalidOperationException("The film's sound has no room for its beginning.");
        GD.Print($"OPENNV_CLASSIC_FILM_BEGIN campaign={_catalog.Campaign} film={_name} staged={_staged is not null} subtitles={_film!.Subtitles.Count} fades={_film.Fades.Count}");
        return true;
    }

    private ClassicFilmPicture? Read(ClassicFilmReel reel)
    {
        var picture = reel.Next();
        if (picture is not null && _staged is not null && reel.SoundFormat is { } format) _staged.Hear(picture.Sound, format);
        return picture;
    }

    // Sound goes to the mixer as early as it has room, and its picture waits for its turn.
    private void TakeSound(ClassicFilmReel reel)
    {
        while ((_unheard ??= Read(reel)) is { } picture && _sound!.TryPlay(picture.Sound))
        {
            _waiting.Enqueue(picture);
            _unheard = null;
        }
    }

    private void ShowPicture(TimeSpan at)
    {
        _staged?.Show(at);
        ClassicFilmPicture? due = null;
        while (_waiting.TryPeek(out var next) && next.Begins <= at)
        {
            due?.Dispose();
            due = _waiting.Dequeue();
        }
        if (due is null) return;
        using (due)
        {
            (_number, _ends) = (due.Number, due.Ends);
            if (_staged is null) Upload(due);
        }
    }

    private void Upload(ClassicFilmPicture picture)
    {
        using var image = Image.CreateFromData(picture.Width, picture.Height, false, Image.Format.Rgba8, picture.Rgba);
        if (_picture is null) _picture = NativeHold.Keep(ImageTexture.CreateFromImage(image));
        else if (_picture.GetWidth() == picture.Width && _picture.GetHeight() == picture.Height) _picture.Update(image);
        else _picture.SetImage(image);
    }

    public override void _Draw()
    {
        var canvas = ClassicCanvas.Bounds(this).Size;
        DrawRect(new Rect2(Vector2.Zero, canvas), Colors.Black);
        if (_failure is not null)
        {
            DrawFailure(canvas);
            return;
        }
        if (_film is null || _number == 0) return;
        if (_stage is not null) DrawStage(_stage, canvas);
        else if (_picture is not null) DrawPicture(_picture, canvas);
        var shade = _film.Fades.At(_number);
        DrawRect(new Rect2(Vector2.Zero, canvas), new Color(shade.Red, shade.Green, shade.Blue, shade.Amount));
        ClassicSubtitle.Draw(this, _font!, canvas, _film.Subtitles.At(_number), Colors.White);
    }

    private void DrawStage(SubViewport stage, Vector2 canvas)
    {
        stage.Size = (Vector2I)canvas;
        DrawTextureRect(stage.GetTexture(), new Rect2(Vector2.Zero, canvas), tile: false);
    }

    private void DrawPicture(Texture2D picture, Vector2 canvas)
    {
        var size = picture.GetSize();
        size *= Math.Min(canvas.X / size.X, canvas.Y / size.Y);
        DrawTextureRect(picture, new Rect2((canvas - size) / 2, size), tile: false);
    }

    private void DrawFailure(Vector2 canvas) =>
        DrawMultilineString(ThemeDB.FallbackFont, new(40, canvas.Y / 2), $"The film {_name} cannot be shown. {_failure}\nPress any key to go on.",
            HorizontalAlignment.Center, canvas.X - 80, fontSize: 20);

    public override void _Input(InputEvent input)
    {
        if (!ClassicSkip.Wanted(input)) return;
        GetViewport().SetInputAsHandled();
        Finish(skipped: true);
    }

    private void Fail(Exception error)
    {
        _failure = error.Message;
        GD.PushError($"OPENNV_CLASSIC_FILM_FAILED campaign={_catalog.Campaign} film={_name} {error}");
    }

    private void Finish(bool skipped)
    {
        if (IsQueuedForDeletion()) return;
        GD.Print($"OPENNV_CLASSIC_FILM_END film={_name} picture={_number} skipped={skipped}");
        GetTree().Paused = _paused;
        _staged?.Strike();
        QueueFree();
        _done();
    }

    public override void _ExitTree()
    {
        _reel?.Dispose();
        _unheard?.Dispose();
        foreach (var picture in _waiting) picture.Dispose();
        _waiting.Clear();
    }
}
