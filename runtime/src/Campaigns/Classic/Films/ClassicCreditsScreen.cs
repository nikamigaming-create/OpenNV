using System.Text;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Rolls the names of the people who made the game over a black screen while its song plays. The game stands still.</summary>
internal sealed partial class ClassicCreditsScreen : Control
{
    private const int LayerAboveEverything = 13;
    private const float PointsPerSecond = 60, Margin = 40;
    private const float Silence = -80;
    private static readonly Color PartTint = new("f0b64a"), RoleTint = new("b9a77a"), NameTint = new("f4ecd8");

    private sealed record Row(ClassicOwnedFont Font, Color Tint, string Text, float Top, float Height);

    private readonly short[] _bar = new short[4410];
    private Row[] _rows = [];
    private ClassicAcmDecoder _song = null!;
    private ClassicFilmSound _sound = null!;
    private Action _done = null!;
    private bool _paused, _barWaits;
    private double _elapsed;

    /// <param name="songHeard">How much of the song the film before it has already played.</param>
    internal static void Show(Node owner, ClassicMapCatalog catalog, TimeSpan songHeard, Action done)
    {
        var layer = new CanvasLayer { Name = "ClassicCreditsLayer", Layer = LayerAboveEverything, ProcessMode = ProcessModeEnum.Always };
        owner.AddChild(layer);
        var mix = catalog.SoundSettings with { Effects = short.MaxValue };
        var song = new ClassicAcmDecoder(catalog.Read($"sound/music/{ClassicFilms.ClosingSong(catalog.Campaign)}.acm", out _));
        var screen = new ClassicCreditsScreen
        {
            Name = "ClassicCredits",
            MouseFilter = MouseFilterEnum.Stop,
            TextureFilter = TextureFilterEnum.Linear,
            _rows = LayOut(catalog),
            _song = song,
            _sound = ClassicFilmSound.Create(new(song.Header.Channels, song.Header.SampleRate), mix.Enabled ? mix.Decibels : Silence),
            _done = done,
        };
        screen.PassOver(songHeard);
        screen.SetAnchorsPreset(LayoutPreset.FullRect);
        screen.AddChild(screen._sound);
        layer.AddChild(screen);
        screen.TreeExiting += layer.QueueFree;
    }

    private static Row[] LayOut(ClassicMapCatalog catalog)
    {
        const int white = 32767;
        var palette = catalog.Read("color.pal", out _);
        var large = new ClassicOwnedFont(catalog.Read("font4.aaf", out _), palette, white);
        var plain = new ClassicOwnedFont(catalog.Read("font3.aaf", out _), palette, white);
        var rows = new List<Row>();
        var top = 0f;
        foreach (var credit in ClassicCredit.Read(Encoding.Latin1.GetString(catalog.Read("text/english/credits.txt", out _))))
        {
            var (font, tint) = credit.Kind switch
            {
                ClassicCreditKind.Part => (large, PartTint),
                ClassicCreditKind.Role => (plain, RoleTint),
                _ => (plain, NameTint),
            };
            var height = (float)font.LineHeight * Math.Max(1, font.Wrap(credit.Text, (int)Width).Count);
            if (credit.Text.Length != 0) rows.Add(new(font, tint, credit.Text, top, height));
            top += height;
        }
        return [.. rows];
    }

    private static float Width => ClassicSubtitle.Screen.X - 2 * Margin;

    private void PassOver(TimeSpan heard)
    {
        var left = (long)(heard.TotalSeconds * _song.Header.SampleRate) * _song.Header.Channels;
        while (left > 0 && _song.Read(_bar.AsSpan(0, (int)Math.Min(left, _bar.Length))) is > 0 and var read) left -= read;
    }

    public override void _Ready()
    {
        _paused = GetTree().Paused;
        GetTree().Paused = true;
        _sound.Start();
        GD.Print($"OPENNV_CLASSIC_CREDITS_BEGIN rows={_rows.Length} seconds={Length:0}");
    }

    // The last line leaves at the top.
    private double Length => (_rows[^1].Top + _rows[^1].Height + ClassicSubtitle.Screen.Y) / PointsPerSecond;

    public override void _Process(double delta)
    {
        _elapsed += delta;
        PlayOn();
        if (_elapsed >= Length) Finish(); else QueueRedraw();
    }

    private void PlayOn()
    {
        while (true)
        {
            if (!_barWaits)
            {
                var read = _song.Read(_bar);
                if (read == 0) return;
                _bar.AsSpan(read).Clear();
                _barWaits = true;
            }
            if (!_sound.TryPlay(_bar)) return;
            _barWaits = false;
        }
    }

    public override void _Draw()
    {
        var canvas = ClassicCanvas.Bounds(this).Size;
        DrawRect(new Rect2(Vector2.Zero, canvas), Colors.Black);
        var screen = ClassicSubtitle.Screen;
        var scale = Math.Min(canvas.X / screen.X, canvas.Y / screen.Y);
        DrawSetTransform((canvas - screen * scale) / 2, 0, new(scale, scale));
        var risen = (float)(_elapsed * PointsPerSecond) - screen.Y;
        foreach (var row in _rows.SkipWhile(row => row.Top + row.Height < risen).TakeWhile(row => row.Top < risen + screen.Y))
            row.Font.Draw(this, row.Text, new Rect2(Margin, row.Top - risen, Width, row.Height), HorizontalAlignment.Center, tint: row.Tint);
        DrawSetTransform(Vector2.Zero);
    }

    public override void _Input(InputEvent input)
    {
        if (!ClassicSkip.Wanted(input)) return;
        GetViewport().SetInputAsHandled();
        Finish();
    }

    private void Finish()
    {
        if (IsQueuedForDeletion()) return;
        GD.Print($"OPENNV_CLASSIC_CREDITS_END seconds={_elapsed:0}");
        GetTree().Paused = _paused;
        QueueFree();
        _done();
    }
}
