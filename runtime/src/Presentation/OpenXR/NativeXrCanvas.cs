using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.OpenXR;

/// <summary>Original canvas menus rendered once on a stereo world surface.</summary>
internal sealed partial class NativeXrCanvas : Node3D
{
    private readonly Camera3D _head;
    private readonly SubViewport _view;
    private readonly MeshInstance3D _panel;
    private readonly ColorRect _cursor;
    private readonly HashSet<CanvasLayer> _layers = [];
    // CustomViewport redirects drawing, but Godot still owns input and
    // focus on the viewport that admitted the controls.
    internal bool PreserveCanvasParents { get; set; }
    private Viewport InputOwner => PreserveCanvasParents ? GetViewport() : _view;
    private bool _modal, _pressed;
    private int _scrollDirection;
    private double _scrollDelay;
    private long _scrollEvents;
    private Vector2 _pointer = new(-1, -1);
    internal bool PointerInside => _panel.Visible && _pointer.X >= 0 && _pointer.Y >= 0;
    // The nonmodal surface surrounds a mostly transparent viewport. Only an
    // actual HUD control consumes a click there. Modal menus own all input.
    internal bool BlocksWorldPointer => _modal || PointerInside && InputOwner.GuiGetHoveredControl() is not null;
    private float Width => 1.8f * _scale;
    private float Height => Width * 900 / 1400;
    private float _scale = 1;
    internal void SetScale(int percent)
    {
        var scale = percent / 100f;
        if (_scale == scale) return;
        _scale = scale;
        ((QuadMesh)_panel.Mesh).Size = new(Width, Height);
    }
    internal object State => new
    {
        modal = _modal,
        layers = _layers.Where(IsInstanceValid).Select(node => node.Name.ToString()).ToArray(),
        pointer = new[] { _pointer.X, _pointer.Y },
        pressed = _pressed,
        scrollEvents = _scrollEvents,
        rendering = _view.RenderTargetUpdateMode.ToString(),
        surface = new
        {
            position = V(_panel.GlobalPosition),
            right = V(_panel.GlobalBasis.X),
            up = V(_panel.GlobalBasis.Y),
            size = new[] { Width, Height },
            pixels = new[] { _view.Size.X, _view.Size.Y }
        }
    };
    private static float[] V(Vector3 value) => [value.X, value.Y, value.Z];
    internal NativeXrCanvas(Camera3D head)
    {
        Name = "NativeXrMenus";
        ProcessMode = ProcessModeEnum.Always;
        _head = head;
        _view = new SubViewport
        {
            Name = "OriginalCanvas",
            Size = new(1400, 900),
            Disable3D = true,
            TransparentBg = true,
            RenderTargetUpdateMode = SubViewport.UpdateMode.Disabled
        };
        AddChild(_view);
        _panel = new MeshInstance3D
        {
            Name = "ReadableMenuSurface",
            Visible = false,
            Mesh = NativeHold.Keep(new QuadMesh { Size = new(Width, Height) }),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            MaterialOverride = NativeHold.Keep(new StandardMaterial3D
            {
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                AlbedoTexture = _view.GetTexture(),
                AlbedoTextureForceSrgb = false,
                // A modal control must remain readable beside a wall or while
                // looking down at loot. It retains its stereo surface depth,
                // but world geometry cannot erase its text or buttons.
                NoDepthTest = true,
                RenderPriority = 10,
                CullMode = BaseMaterial3D.CullModeEnum.Back
            })
        };
        AddChild(_panel);
        var cursorLayer = new CanvasLayer { Layer = 1000 };
        _view.AddChild(cursorLayer);
        _cursor = new ColorRect { Size = new(7, 7), Color = new(1, .7f, .2f), MouseFilter = Control.MouseFilterEnum.Ignore, Visible = false };
        cursorLayer.AddChild(_cursor);
    }
    /// <summary>The surface menus are read from while a headset is worn.</summary>
    private static NativeXrCanvas? _worn;
    public override void _EnterTree() => _worn = this;
    public override void _ExitTree()
    {
        if (_worn == this) _worn = null;
    }

    /// <summary>
    /// Shows a menu that belongs to somebody: on the screen, or in a headset on the surface there from the start. Being moved there a moment
    /// later would look to the menu like being closed, and it would let go of the game it holds still.
    /// </summary>
    internal static void Show(Node owner, CanvasLayer layer)
    {
        if (_worn is not { PreserveCanvasParents: false } worn || !IsInstanceValid(worn))
        {
            owner.AddChild(layer);
            return;
        }
        worn.AddModal(layer);
        var release = Callable.From(() =>
        {
            if (IsInstanceValid(layer) && !layer.IsQueuedForDeletion()) layer.QueueFree();
        });
        owner.Connect(Node.SignalName.TreeExiting, release);
        layer.TreeExiting += () =>
        {
            if (IsInstanceValid(owner) && owner.IsConnected(Node.SignalName.TreeExiting, release)) owner.Disconnect(Node.SignalName.TreeExiting, release);
        };
    }

    internal void AddModal(CanvasLayer layer)
    {
        _layers.Add(layer);
        layer.TreeExiting += () => _layers.Remove(layer);
        _view.AddChild(layer);
    }

    internal void Admit(CanvasLayer layer, bool preserveParent = false)
    {
        if (!_layers.Add(layer)) return;
        if (preserveParent)
        {
            // Classic screens release modal state in _ExitTree. Redirect their
            // canvas without reparenting and prematurely closing that state.
            var previous = layer.CustomViewport ?? layer.GetViewport();
            layer.CustomViewport = _view;
            layer.TreeExiting += () =>
            {
                // The parent order callback belongs to the viewport that
                // originally admitted the layer, even after a live redirect.
                if (IsInstanceValid(previous) && layer.CustomViewport == _view)
                    layer.CustomViewport = previous;
                _layers.Remove(layer);
            };
            return;
        }
        var owner = layer.GetParent();
        layer.Reparent(_view, false);
        var release = Callable.From(() =>
        {
            if (IsInstanceValid(layer) && !layer.IsQueuedForDeletion()) layer.QueueFree();
        });
        owner.Connect(Node.SignalName.TreeExiting, release);
        layer.TreeExiting += () =>
        {
            _layers.Remove(layer);
            if (IsInstanceValid(owner) && owner.IsConnected(Node.SignalName.TreeExiting, release))
                owner.Disconnect(Node.SignalName.TreeExiting, release);
        };
    }
    internal void Present(bool modal, bool visible, bool headTracked)
    {
        // A title can open before the runtime has supplied its first head pose.
        // Anchor on acquisition and recovery, then stay fixed while reading.
        visible &= headTracked;
        if (visible && (!_panel.Visible || modal != _modal || !modal))
        {
            var basis = _head.GlobalBasis.Orthonormalized();
            _panel.GlobalTransform = new(basis, _head.GlobalPosition - basis.Z);
        }
        if (_pressed && (!visible || (_modal && !modal)))
        {
            using var release = new InputEventMouseButton
            {
                Position = visible ? _pointer : new(-1, -1),
                GlobalPosition = visible ? _pointer : new(-1, -1),
                ButtonIndex = MouseButton.Left,
                Pressed = false
            };
            InputOwner.PushInput(release, true);
            _pressed = false;
        }
        _modal = modal;
        _panel.Visible = visible;
        var update = visible ? SubViewport.UpdateMode.Always : SubViewport.UpdateMode.Disabled;
        if (_view.RenderTargetUpdateMode != update) _view.RenderTargetUpdateMode = update;
        if (!visible) _pointer = new(-1, -1);
        if (!visible || !modal) _cursor.Visible = false;
    }
    internal void Point(Node3D aim, bool tracked, bool pressed)
    {
        if (!_panel.Visible) return;
        Vector2 point = new(-1, -1);
        if (tracked)
        {
            var inverse = _panel.GlobalTransform.AffineInverse();
            var origin = inverse * aim.GlobalPosition;
            var direction = inverse.Basis * -aim.GlobalBasis.Z;
            var t = MathF.Abs(direction.Z) > .00001f ? -origin.Z / direction.Z : -1;
            var hit = origin + direction * t;
            if (t > 0 && MathF.Abs(hit.X) <= Width / 2 && MathF.Abs(hit.Y) <= Height / 2)
                point = new((hit.X / Width + .5f) * _view.Size.X, (.5f - hit.Y / Height) * _view.Size.Y);
        }
        using var motion = new InputEventMouseMotion
        {
            Position = point,
            GlobalPosition = point,
            Relative = point - _pointer,
            ButtonMask = _pressed ? MouseButtonMask.Left : 0
        };
        InputOwner.PushInput(motion, true);
        _pointer = point;
        _cursor.Visible = point.X >= 0;
        _cursor.Position = point - _cursor.Size / 2;
        if (_pressed == pressed) return;
        using var button = new InputEventMouseButton { Position = point, GlobalPosition = point, ButtonIndex = MouseButton.Left, Pressed = pressed };
        InputOwner.PushInput(button, true);
        _pressed = pressed;
    }

    internal void Scroll(float axis, double delta)
    {
        var direction = _modal && _pointer.X >= 0 && float.IsFinite(axis) && MathF.Abs(axis) >= .6f ? Math.Sign(axis) : 0;
        if (direction != _scrollDirection)
        {
            _scrollDirection = direction;
            _scrollDelay = 0;
        }
        if (direction == 0 || (_scrollDelay -= delta) > 0) return;
        // OpenNV controller adaptation; the original menu retains item order,
        // selected column, scrolling and transfer ownership.
        var wheel = direction > 0 ? MouseButton.WheelUp : MouseButton.WheelDown;
        using var press = new InputEventMouseButton { Position = _pointer, GlobalPosition = _pointer, ButtonIndex = wheel, Pressed = true };
        using var release = new InputEventMouseButton { Position = _pointer, GlobalPosition = _pointer, ButtonIndex = wheel, Pressed = false };
        InputOwner.PushInput(press, true);
        InputOwner.PushInput(release, true);
        _scrollDelay = .18;
        ++_scrollEvents;
    }

    internal void Cancel()
    {
        using var press = new InputEventKey { Keycode = Key.Escape, PhysicalKeycode = Key.Escape, Pressed = true };
        using var release = new InputEventKey { Keycode = Key.Escape, PhysicalKeycode = Key.Escape };
        InputOwner.PushInput(press, true);
        InputOwner.PushInput(release, true);
    }
}
