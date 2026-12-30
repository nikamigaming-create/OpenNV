using Godot;

namespace OpenNV.Runtime.Presentation;

/// <summary>
/// A camera that leaves the player standing and flies anywhere while the game goes on. F8 takes off and lands. It is the same
/// in every title; the land around it is loaded as if the player were there.
/// </summary>
internal sealed partial class FreeFlight : Node
{
    private const float Pace = 14;
    private static FreeFlight? _flying;
    // A landing shows nothing until the ground is whole again, so nobody sees the distant view of it from close up.
    private const float CurtainLiftSeconds = .35f, LongestSettling = 8;
    private Func<bool> _ready = () => false;
    private Func<bool>? _whole;
    private ColorRect? _curtain;
    private float _settled;
    private Camera3D? _camera, _left;
    private readonly List<CanvasLayer> _hidden = [];
    private CanvasLayer? _notes;
    private Vector3 _motion, _speed, _was, _latestVelocity;
    private Vector2 _look, _turning;
    private float _pace = Pace, _yaw, _pitch;
    private double _noted;
    private Input.MouseModeEnum _mouse;

    internal static bool Active => _flying is not null;
    /// <summary>Where the flying eye is, or null while nobody flies.</summary>
    internal static Transform3D? Eye => _flying?._camera is { } camera ? camera.GlobalTransform : null;
    /// <summary>How fast the eye is really moving, however it is being moved.</summary>
    internal static Vector3 Speed => _flying?._speed ?? Vector3.Zero;
    internal static Vector3 LatestVelocity => _flying?._latestVelocity ?? Vector3.Zero;
    /// <summary>The eye is back with the player, and the ground there is still being loaded again.</summary>
    internal static bool Settling { get; private set; }

    /// <param name="ready">Whether the camera may take off.</param>
    /// <param name="whole">Whether everything around the player stands, where the land is loaded around the eye.</param>
    internal static FreeFlight Attach(Node host, Func<bool> ready, Func<bool>? whole = null)
    {
        var flight = new FreeFlight { Name = "FreeFlight", ProcessMode = ProcessModeEnum.Always, ProcessPriority = 100, _ready = ready, _whole = whole };
        host.AddChild(flight);
        return flight;
    }

    internal bool TakeOff()
    {
        if (Active || !_ready() || GetViewport() is not { UseXR: false } view || view.GetCamera3D() is not { } from) return false;
        _left = from;
        _camera = new Camera3D { Name = "FreeFlightCamera", Fov = 70, Near = from.Near, Far = Math.Max(from.Far, 9000), CullMask = from.CullMask, Environment = from.Environment, Attributes = from.Attributes };
        AddChild(_camera);
        _camera.GlobalTransform = from.GlobalTransform.Orthonormalized();
        _camera.MakeCurrent();
        var turn = _camera.GlobalBasis.GetEuler();
        (_pitch, _yaw) = (turn.X, turn.Y);
        _motion = Vector3.Zero;
        _look = _turning = Vector2.Zero;
        _pace = Pace;
        _flying = this;
        _was = _camera.GlobalPosition;
        _speed = _latestVelocity = Vector3.Zero;
        foreach (var layer in GetTree().Root.FindChildren("*", "CanvasLayer", true, false).OfType<CanvasLayer>().Where(layer => layer.Visible))
        {
            layer.Visible = false;
            _hidden.Add(layer);
        }
        _notes = new CanvasLayer { Layer = 90 };
        var text = new Label { Text = "WASD flies, Space and Ctrl rise and sink, Shift hurries, the wheel sets the pace. F8 lands.", Position = new(24, 20) };
        _notes.AddChild(text);
        AddChild(_notes);
        _noted = 6;
        _mouse = Input.MouseMode;
        Input.MouseMode = Input.MouseModeEnum.Captured;
        return true;
    }

    internal void Land()
    {
        if (_flying != this) return;
        _flying = null;
        if (_whole is { } whole && !whole()) DrawCurtain();
        foreach (var layer in _hidden) if (IsInstanceValid(layer)) layer.Visible = true;
        _hidden.Clear();
        _notes?.QueueFree();
        _notes = null;
        if (_left is not null && IsInstanceValid(_left)) _left.MakeCurrent();
        _left = null;
        _camera?.QueueFree();
        _camera = null;
        Input.MouseMode = _mouse;
    }

    private void DrawCurtain()
    {
        Settling = true;
        _settled = 0;
        if (_curtain is not null)
        {
            _curtain.Modulate = Colors.White;
            return;
        }
        var front = new CanvasLayer { Name = "LandingCurtain", Layer = 80 };
        _curtain = new ColorRect { Color = Colors.Black, MouseFilter = Control.MouseFilterEnum.Ignore };
        _curtain.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        front.AddChild(_curtain);
        AddChild(front);
    }

    private void LiftCurtain(float seconds)
    {
        if (Settling)
        {
            _settled += seconds;
            if (_whole!() || _settled >= LongestSettling) Settling = false;
            return;
        }
        if (_curtain is null) return;
        _curtain.Modulate = new(1, 1, 1, Mathf.MoveToward(_curtain.Modulate.A, 0, seconds / CurtainLiftSeconds));
        if (_curtain.Modulate.A > 0) return;
        _curtain.GetParent().QueueFree();
        _curtain = null;
    }

    /// <summary>Puts the eye somewhere exactly, for a flight along a set path.</summary>
    internal void Place(Vector3 at, Vector3 toward)
    {
        if (_camera is null) return;
        _camera.LookAtFromPosition(at, toward, Vector3.Up);
        var turn = _camera.GlobalBasis.GetEuler();
        (_pitch, _yaw) = (turn.X, turn.Y);
        _notes?.Hide();
    }

    public override void _Input(InputEvent input)
    {
        if (input is InputEventKey { Pressed: true, Echo: false, PhysicalKeycode: Key.F8 })
        {
            if (_flying == this) Land(); else if (!TakeOff()) return;
            GetViewport().SetInputAsHandled();
            return;
        }
        if (_flying != this) return;
        if (input is InputEventKey { Pressed: true, PhysicalKeycode: Key.Escape }) Land();
        if (input is InputEventMouseMotion motion) _look += motion.Relative;
        if (input is InputEventMouseButton { Pressed: true } wheel) _pace = Math.Clamp(_pace * (wheel.ButtonIndex == MouseButton.WheelUp ? 1.25f : wheel.ButtonIndex == MouseButton.WheelDown ? .8f : 1), 1, 400);
        // Nothing of this reaches the player who was left standing.
        if (input is InputEventKey or InputEventMouse) GetViewport().SetInputAsHandled();
    }

    public override void _Process(double delta)
    {
        LiftCurtain((float)delta);
        if (_flying != this || _camera is null) return;
        if (_left is null || !IsInstanceValid(_left))
        {
            Land();
            return;
        }
        if (!_camera.Current) _camera.MakeCurrent();
        if (_noted > 0 && (_noted -= delta) <= 0) _notes?.Hide();
        var ease = 1 - MathF.Exp(-(float)delta * 9);
        _turning = _turning.Lerp(_look, ease);
        _look -= _turning;
        if (_look.LengthSquared() < .01f) _look = Vector2.Zero;
        _yaw -= _turning.X * .0022f;
        _pitch = Math.Clamp(_pitch - _turning.Y * .0022f, -1.55f, 1.55f);
        _camera.GlobalBasis = Basis.FromEuler(new(_pitch, _yaw, 0));
        float Axis(Key more, Key less) => (Input.IsPhysicalKeyPressed(more) ? 1 : 0) - (Input.IsPhysicalKeyPressed(less) ? 1 : 0);
        var wish = _camera.GlobalBasis * new Vector3(Axis(Key.D, Key.A), 0, Axis(Key.S, Key.W)) + Vector3.Up * Axis(Key.Space, Key.Ctrl);
        _motion = _motion.Lerp(wish.LimitLength(1) * _pace * (Input.IsPhysicalKeyPressed(Key.Shift) ? 4 : 1), 1 - MathF.Exp(-(float)delta * 4));
        _camera.GlobalPosition += _motion * (float)delta;
        if (delta > 0)
        {
            _latestVelocity = (_camera.GlobalPosition - _was) / (float)delta;
            _speed = _speed.Lerp(_latestVelocity, 1 - MathF.Exp(-(float)delta * 3));
        }
        _was = _camera.GlobalPosition;
    }

    public override void _ExitTree()
    {
        if (_flying == this) _flying = null;
        Settling = false;
    }
}
