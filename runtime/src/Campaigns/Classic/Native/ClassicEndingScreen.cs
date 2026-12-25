using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Shows the closing slides with their recorded narration and subtitles.</summary>
internal sealed partial class ClassicEndingScreen : Control
{
    private ClassicPlayerSession _player = null!;
    private ClassicArtCache _art = null!;
    private ClassicOwnedFont _font = null!;
    private ClassicEnding[] _slides = [];
    private Action _done = null!;
    private int _at = -1;
    private Texture2D? _picture;
    private string[] _lines = [];
    private double _elapsed, _length;
    private AudioStreamPlayer? _voice;
    private bool _paused;

    internal static ClassicEndingScreen Open(Node owner, ClassicArtCache art, ClassicPlayerSession player, Action done)
    {
        var layer = new CanvasLayer { Name = "ClassicEndingLayer", Layer = 12, ProcessMode = ProcessModeEnum.Always };
        owner.AddChild(layer);
        var screen = new ClassicEndingScreen
        {
            Name = "ClassicEnding",
            ProcessMode = ProcessModeEnum.Always,
            TextureFilter = TextureFilterEnum.Linear,
            MouseFilter = MouseFilterEnum.Stop,
            _player = player,
            _art = art,
            _done = done,
            _font = new(art.Read("font1.aaf"), art.Read("color.pal"), 32767),
            _slides = ClassicEndings.Choose(player),
        };
        layer.AddChild(screen);
        screen.TreeExiting += layer.QueueFree;
        screen._paused = screen.GetTree().Paused; screen.GetTree().Paused = true;
        screen.Turn();
        return screen;
    }

    private void Turn()
    {
        _voice?.QueueFree(); _voice = null; _elapsed = 0;
        if (++_at >= _slides.Length)
        {
            if (IsQueuedForDeletion()) return;
            GetTree().Paused = _paused; QueueFree(); _done();
            return;
        }
        var slide = _slides[_at];
        _picture = _art.Picture($"art/intrface/{slide.Picture}.frm");
        _lines = ClassicEndings.Subtitles(_player.Catalog, slide.Narration);
        _length = Math.Max(5, _lines.Sum(line => line.Length) * .07);
        try
        {
            var settings = _player.Catalog.SpeechSettings;
            if (settings.Enabled && settings.Master != 0 && settings.Effects != 0)
            {
                var sound = _player.Catalog.Speech.Decode(slide.Narration);
                _voice = new AudioStreamPlayer { Stream = NativeHold.Keep(new AudioStreamWav { Format = AudioStreamWav.FormatEnum.Format16Bits, MixRate = sound.SampleRate, Data = sound.Pcm }), VolumeDb = settings.Decibels };
                AddChild(_voice); _voice.Play();
                _length = sound.Pcm.Length / 2.0 / sound.SampleRate + 1.5;
            }
        }
        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException) { GD.PushWarning($"OPENNV_CLASSIC_ENDING_VOICE {slide.Narration}: {error.Message}"); }
        GD.Print($"OPENNV_CLASSIC_ENDING slide={_at + 1}/{_slides.Length} picture={slide.Picture} narration={slide.Narration} seconds={_length:0.0}");
        QueueRedraw();
    }

    public override void _Process(double delta)
    {
        _elapsed += delta;
        if (_elapsed >= _length) Turn(); else QueueRedraw();
    }

    public override void _Draw()
    {
        if (_picture is null || _at >= _slides.Length) return;
        var canvas = ClassicCanvas.Bounds(this);
        DrawRect(new Rect2(Vector2.Zero, canvas.Size), Colors.Black);
        var scale = Math.Min(canvas.Size.X / 640, canvas.Size.Y / 480);
        var stage = new Rect2((canvas.Size - new Vector2(640, 480) * scale) / 2, new Vector2(640, 480) * scale);
        var size = _picture.GetSize();
        // A picture wider than the stage drifts across it.
        var drift = Math.Max(0, size.X - 640) * (float)Math.Clamp(_elapsed / _length, 0, 1);
        var source = new Rect2(_slides[_at].Pan < 0 ? Math.Max(0, size.X - 640) - drift : drift, 0, Math.Min(640, size.X), Math.Min(480, size.Y));
        var target = new Rect2(stage.Position + (new Vector2(640, 480) - source.Size) / 2 * scale, source.Size * scale);
        DrawTextureRectRegion(_picture, target, source);
        var total = _lines.Sum(line => line.Length);
        if (total == 0) return;
        var spoken = _elapsed / Math.Max(.1, _length - 1.5) * total;
        var line = _lines.TakeWhile(text => (spoken -= text.Length) > 0).Count();
        if (line >= _lines.Length) return;
        DrawSetTransform(stage.Position, 0, new(scale, scale));
        DrawRect(new Rect2(40, 424, 560, 46), new Color(0, 0, 0, .55f));
        _font.Draw(this, _lines[line], new Rect2(50, 426, 540, 42), HorizontalAlignment.Center, VerticalAlignment.Center, 4, tint: new("fbeabc"));
    }

    public override void _Input(InputEvent input)
    {
        if (input is not (InputEventKey { Pressed: true, Echo: false } or InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left })) return;
        GetViewport().SetInputAsHandled(); Turn();
    }
}
