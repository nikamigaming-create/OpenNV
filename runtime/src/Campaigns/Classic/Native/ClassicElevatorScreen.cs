using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Owned faceplate, buttons and thirteen positions on the mechanical gauge.</summary>
internal sealed partial class ClassicElevatorScreen : Control
{
    private ClassicElevator _lift = null!;
    private Action<int?> _finish = null!;
    private Texture2D _plate = null!, _gauge = null!;
    private readonly List<TextureButton> _buttons = [];
    private int _needle, _destination = -1;
    private double _seconds;
    private bool _previousPause;
    private bool _running;
    // The needle crosses the whole dial between the first floor and the last.
    private int Step => 12 / (_lift.Stops.Length - 1);

    internal void Configure(ClassicArtCache art, ClassicElevator lift, Action<int?> finish)
    {
        _lift = lift;
        _finish = finish;
        Name = "ClassicElevator";
        ProcessMode = ProcessModeEnum.Always;
        _plate = art.Frame(lift.Panel).Texture;
        _gauge = art.Frame("art/intrface/gaj000.frm").Texture;
        var normal = art.Frame("art/intrface/ebut_out.frm").Texture;
        var pressed = art.Frame("art/intrface/ebut_in.frm").Texture;
        if (_plate.GetSize() != new Vector2(230, 284) || normal.GetSize() != new Vector2(48, 50) ||
            pressed.GetSize() != normal.GetSize() || _gauge.GetSize() != new Vector2(92, 715) ||
            lift.Stops.Length is < 2 or > 4 || lift.Current < 0 || lift.Current >= lift.Stops.Length)
            throw new InvalidDataException("Unrecognized source elevator controls.");
        Size = _plate.GetSize();
        TextureFilter = TextureFilterEnum.Nearest;
        MouseFilter = MouseFilterEnum.Stop;
        _needle = lift.Current * Step;
        for (var i = 0; i < lift.Stops.Length; i++)
        {
            var index = i;
            var button = new TextureButton
            {
                Name = $"Floor{index + 1}",
                Position = new(13, 40 + index * 60),
                Size = normal.GetSize(),
                TextureNormal = normal,
                TexturePressed = pressed,
                FocusMode = FocusModeEnum.None
            };
            button.Pressed += () => Choose(index);
            _buttons.Add(button);
            AddChild(button);
        }
        GetViewport().SizeChanged += Resize;
        Resize();
        _previousPause = GetTree().Paused;
        _running = true;
        GetTree().Paused = true;
    }

    private void Resize()
    {
        var size = ClassicCanvas.Bounds(this).Size;
        var scale = Math.Min(size.X / 640, size.Y / 480);
        Scale = new(scale, scale);
        Position = ((size - Size * scale) * .5f).Round();
    }

    public override void _Draw()
    {
        if (!_running) return;
        DrawTexture(_plate, Vector2.Zero);
        DrawTextureRectRegion(_gauge, new Rect2(121, 41, 92, 55), new Rect2(0, _needle * 55, 92, 55));
    }

    private void Choose(int index)
    {
        if (!_running || _destination >= 0 || index >= _lift.Stops.Length) return;
        _destination = index;
        foreach (var button in _buttons) button.Disabled = true;
    }

    public override void _Process(double delta)
    {
        if (!_running || _destination < 0) return;
        _seconds += delta;
        while (_seconds >= .055)
        {
            _seconds -= .055;
            if (_needle == _destination * Step)
            {
                Finish(_destination);
                return;
            }
            _needle += Math.Sign(_destination * Step - _needle);
            QueueRedraw();
        }
    }

    public override void _Input(InputEvent input)
    {
        if (!_running || input is not InputEventKey { Pressed: true, Echo: false } key) return;
        GetViewport().SetInputAsHandled();
        if (_destination >= 0) return;
        switch (key.Keycode)
        {
            case Key.Escape:
                Finish(null);
                break;
            case Key.Key1 or Key.Kp1:
                Choose(0);
                break;
            case Key.Key2 or Key.Kp2:
                Choose(1);
                break;
            case Key.Key3 or Key.Kp3:
                Choose(2);
                break;
            case Key.Key4 or Key.Kp4:
                Choose(3);
                break;
        }
    }

    private void Finish(int? index)
    {
        if (!_running) return;
        _running = false;
        GetTree().Paused = _previousPause;
        QueueFree();
        _finish(index);
    }

    public override void _ExitTree()
    {
        GetViewport().SizeChanged -= Resize;
        if (_running) GetTree().Paused = _previousPause;
    }
}
