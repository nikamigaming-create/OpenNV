using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicPlayerHud
{
    private sealed record Caption(ClassicIntMessageEffect Source, Color Tint, double Until);
    private readonly List<Caption> _captions = [];
    private ClassicOwnedFont? _floatingFont;
    private int _sequentialColor;
    private double _captionClock;
    internal int FloatingCount => _captions.Count;
    /// <summary>The words over somebody's head, if there are any.</summary>
    internal string? Over(int handle) => _captions.FirstOrDefault(row => row.Source.ObjectHandle == handle)?.Source.Text;

    // A presentation mapping for the classic float_msg color indices. The
    // retained effect identifies the source object, palette code and message.
    private static Color MessageTint(int code) => new(code switch
    {
        -2 => "ff615c",
        0 or 9 => "ffffff",
        1 => "131111",
        2 => "fc3026",
        3 => "00ff28",
        4 => "4e70ff",
        5 => "cc68fa",
        6 => "ede4cb",
        7 => "ffa3a0",
        8 => "ffea5c",
        10 => "999999",
        11 => "505050",
        12 => "d4d4d4",
        _ => throw new InvalidDataException("Unknown source text color.")
    });

    internal void FloatingMessage(ClassicIntMessageEffect effect)
    {
        _floatingFont ??= new(_art.Read("font1.aaf"), _art.Read("color.pal"), 32767);
        var color = effect.Color ?? throw new InvalidDataException("Floating message has no color.");
        if (color == -1)
        {
            _sequentialColor = _sequentialColor % 12 + 1;
            color = _sequentialColor;
        }
        _captions.RemoveAll(caption => caption.Source.ObjectHandle == effect.ObjectHandle);
        var lines = _floatingFont.Wrap(effect.Text!, 228).Count;
        _captions.Add(new(effect, MessageTint(color), _captionClock + 3 + lines * .75));
        QueueRedraw();
    }

    public override void _Process(double delta)
    {
        if (_captions.Count == 0) return;
        _captionClock += delta;
        _captions.RemoveAll(caption => caption.Until <= _captionClock);
        QueueRedraw();
    }

    private void DrawCaptions()
    {
        if (_captions.Count == 0 || _floatingFont is null) return;
        var toLocal = GetGlobalTransformWithCanvas().AffineInverse();
        var viewport = ClassicCanvas.Bounds(this);
        var left = toLocal * viewport.Position;
        var right = toLocal * viewport.End;
        var fallback = -10f;
        foreach (var caption in _captions)
        {
            var text = caption.Source.Text!;
            var handle = caption.Source.ObjectHandle!.Value;
            var tile = _player.Tile;
            var height = 2.13f;
            if (handle != int.MaxValue)
            {
                var source = _player.Level.Objects.TopLevelObjects.SingleOrDefault(row => row.Serial == handle - 1);
                if (source is null || source.Elevation != _player.Elevation || (source.Flags & 1) != 0) continue;
                tile = _player.ActorMotion.Tile(_player.MapPath, source);
                if (source.Prototype.ObjectType != 1) height = 1.94f;
            }
            var at = _world.Relief.Foot(Fo1HexMath.Center(tile)) + Vector3.Up * height;
            var projected = _world.Camera.UnprojectPosition(at);
            // A tracked view reads this on its shared in-world HUD panel.
            var onPanel = _world.GetViewport().UseXR || _world.Camera.IsPositionBehind(at) ||
                !viewport.HasPoint(projected) || handle == int.MaxValue && _world.Camera.FirstPerson;
            var baseline = onPanel ? new Vector2(Size.X * .5f, fallback) : toLocal * projected;
            var lines = _floatingFont.Wrap(text, 228);
            var size = new Vector2(228, Math.Max(1, lines.Count) * _floatingFont.LineHeight);
            var corner = new Vector2(
                Math.Clamp(baseline.X - size.X * .5f, left.X + 2, Math.Max(left.X + 2, right.X - size.X - 2)),
                Math.Clamp(baseline.Y - size.Y, left.Y + 3, Math.Max(left.Y + 3, -size.Y - 4))).Round();
            if (onPanel) fallback = corner.Y - 6;
            var rect = new Rect2(corner, size);
            var shadow = caption.Tint.Luminance < .04f ? Colors.White : Colors.Black;
            foreach (var direction in new[] { Vector2.Right, Vector2.Left, Vector2.Down, Vector2.Up })
                _floatingFont.Draw(this, text, new Rect2(corner + direction, size), HorizontalAlignment.Center, tint: shadow);
            _floatingFont.Draw(this, text, rect, HorizontalAlignment.Center, tint: caption.Tint);
        }
    }
}
