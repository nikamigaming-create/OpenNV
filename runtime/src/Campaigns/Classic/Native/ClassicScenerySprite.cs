using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Original repeating fire/sign frames; doors and scripted scenery retain their stored pose.</summary>
internal sealed partial class ClassicScenerySprite : Sprite3D
{
    private ClassicArtCache? _art;
    private string _path = "";
    private int _rotation, _frame, _count;
    private ushort _fps;
    private double _clock;
    private ClassicObjectAnimation? _owner;
    private int _serial;
    private int? _lidDestination;
    private int _lidRest;
    private ProcessModeEnum _previousMode;
    private bool _autonomous;
    private ShaderMaterial? _overlay;
    private ClassicSignBank? _lampBank;
    internal void BindLights(Node3D assembly, float pixelsPerMetre)
    {
        var art = _art ?? throw new InvalidOperationException("Scenery must be configured before its lights.");
        var signal = new ClassicSignFrames(art.Frame(_path, _rotation, 0).Frame, art.Frame(_path, _rotation, 1).Frame,
            art.Read("color.pal"));
        _lampBank = ClassicSignBank.Bind(assembly, signal, _serial, pixelsPerMetre);
        _lampBank.Show(_frame);
    }
    private ClassicInteriorAssembly? _assembly;

    private ClassicDrawnProp? _solid;
    internal void BindSolid(ClassicDrawnProp solid) => _solid = solid;
    internal void BindAssembly(ClassicInteriorAssembly assembly) => _assembly = assembly;
    private ClassicMovingProp? _moving;
    internal void BindMoving(Node3D model)
    {
        _moving = ClassicMovingProp.Find(model);
        _moving?.Pose(_frame, _art!.Frame(_path, _rotation, _frame).Frame.FramesPerDirection);
    }
    private (ImageTexture Texture, Vector2 Offset)[]? _overlayFrames;

    internal void BindAnimatedOverlay(Node3D model)
    {
        var bounds = ClassicSceneryPlacement.Bounds(model);
        var socket = bounds.GetCenter();
        socket.Y = bounds.End.Y;
        _overlayFrames = _art!.AnimatedOverlay(_path, _rotation);
        var local = model.Transform.AffineInverse() * socket;
        model.SetMeta("fire_socket", local);
        _overlay = ClassicFlame.Attach(model, local, Math.Min(1.45f, bounds.Size.X * .83f), _serial, _overlayFrames[_frame].Texture);
    }

    internal void Configure(ClassicArtCache art, string path, Fallout1NativeMapObject placed)
    {
        _art = art;
        _path = path;
        _rotation = placed.Rotation;
        _frame = placed.Frame;
        _serial = placed.Serial;
        // Scripted objects must wait for their source event owner, including
        // failures. A filename never grants permission to animate them.
        if (placed.ScriptId != uint.MaxValue) return;
        var name = Path.GetFileName(path.Replace('\\', '/')).ToLowerInvariant();
        if (name is not ("woodfire.frm" or "barrel.frm" or "gizsign.frm" or "barsign.frm")) return;
        var frame = art.Frame(path, placed.Rotation, placed.Frame).Frame;
        if (frame.StoredFps == 0 || frame.FramesPerDirection <= 1) return;
        _art = art;
        _path = path;
        _rotation = placed.Rotation;
        _frame = placed.Frame;
        _fps = frame.StoredFps;
        _count = frame.FramesPerDirection;
        _autonomous = true;
    }

    internal bool ShowContainer(bool open)
    {
        if (_owner is not null || _autonomous || _art is null || _assembly is null && _moving is null) return false;
        var source = _art.Frame(_path, _rotation, _frame).Frame;
        if (source.FramesPerDirection <= 1) return false;
        // The inventory screen owns this temporary, reversible pose. The
        // locked/scripted checks run before it opens. The scene pauses under
        // the modal, so only this unscripted lid takes the screen's clock.
        if (open && _lidDestination is null)
        {
            _lidRest = _frame;
            _previousMode = ProcessMode;
            ProcessMode = ProcessModeEnum.Always;
        }
        _clock = 0;
        _fps = source.StoredFps == 0 ? (ushort)10 : source.StoredFps;
        SetProcess(true);
        _lidDestination = open ? source.FramesPerDirection - 1 : _lidRest;
        if (!open && _frame == _lidRest)
        {
            _lidDestination = null;
            ProcessMode = _previousMode;
        }
        return true;
    }

    // Most scenery never moves, and at eye level its old picture is not looked at either. It rests until somebody looks at pictures again.
    private static readonly List<ClassicScenerySprite> Resting = [];
    private static uint _restedMask;
    internal static void Look(uint mask)
    {
        if (Resting.Count == 0 || mask == _restedMask) return;
        foreach (var sprite in Resting) if (IsInstanceValid(sprite)) sprite.SetProcess(true);
        Resting.Clear();
    }
    private bool Rests()
    {
        if (_owner is not null || _autonomous || _lidDestination is not null || (_eyeMask & (_own ??= Layers)) != 0 || _eyeMask == 0) return false;
        _restedMask = _eyeMask;
        Resting.Add(this);
        SetProcess(false);
        return true;
    }

    private Vector3? _foot;
    private Transform3D _seenFrom;
    private uint? _own;
    private bool? _standing;
    private static ulong _eyeAt = ulong.MaxValue;
    private static Transform3D _eye;
    private static uint _eyeMask;

    /// <summary>
    /// Original art reaches below its own hex on the screen, which a flat picture standing on the ground would bury.
    /// It moves straight towards the eye until all of it is above the ground, shrinking to look exactly as large as before.
    /// </summary>
    private void Surface()
    {
        // A town holds a thousand of these, so the eye is looked up once in a frame, and whoever it does not see rests.
        var now = Engine.GetProcessFrames();
        if (_eyeAt != now)
        {
            _eyeAt = now;
            var camera = GetViewport()?.GetCamera3D();
            (_eye, _eyeMask) = camera is null ? (default, 0) : (camera.GlobalTransform, camera.CullMask);
        }
        if (_seenFrom == _eye || (_eyeMask & (_own ??= Layers)) == 0 || !(_standing ??= HasMeta("presentation")) || Texture is null) return;
        var foot = _foot ??= Position;
        var eye = GetParentNode3D().Transform.AffineInverse() * _eye;
        _seenFrom = _eye;
        var ray = eye.Origin - foot;
        var distance = ray.Length();
        var below = Math.Max(0, Texture.GetHeight() / 2f - Offset.Y) * PixelSize * Math.Max(0, eye.Basis.Y.Y);
        var rise = distance < .01f ? 0 : ray.Y / distance;
        var step = below <= 0 || rise < .05f ? 0 : Math.Min(below / rise, distance * .25f);
        Position = foot + ray * (step / Math.Max(distance, .01f));
        Scale = Vector3.One * (1 - step / Math.Max(distance, .01f));
    }

    internal void BindOwner(ClassicObjectAnimation owner)
    {
        if (!owner.Contains(_serial)) return;
        _owner = owner;
        _autonomous = false;
        SetProcess(true);
        Publish(owner.Frame(_serial));
    }

    internal void ShowDoor(int frame)
    {
        if (_assembly is null || _autonomous || _owner is not null || _lidDestination is not null)
            throw new InvalidOperationException("A door must have a single pose owner.");
        Publish(frame);
    }

    private void Publish(int frame)
    {
        if (_art is null) return;
        _frame = frame;
        var image = _art.Frame(_path, _rotation, _frame);
        Texture = image.Texture;
        Offset = new(image.Frame.DirectionX + image.Frame.FrameX,
            image.Frame.Height / 2f - image.Frame.DirectionY - image.Frame.FrameY);
        _assembly?.Pose(_frame, image.Frame.FramesPerDirection);
        _solid?.Show(_frame);
        _lampBank?.Show(_frame);
        _moving?.Pose(_frame, image.Frame.FramesPerDirection);
        if (_overlay is not null)
        {
            _overlay.SetShaderParameter("source_frame", _overlayFrames![_frame].Texture);
        }
    }

    public override void _Process(double delta)
    {
        if (_art is null) return;
        Surface();
        if (Rests()) return;
        if (_owner is not null)
        {
            var frame = _owner.Frame(_serial);
            if (frame != _frame) Publish(frame);
            return;
        }
        if (_lidDestination is { } target)
        {
            if (target == _frame) return;
            _clock += delta;
            while (_clock >= 1.0 / _fps && _frame != target)
            {
                _clock -= 1.0 / _fps;
                Publish(_frame + Math.Sign(target - _frame));
            }
            if (_frame == _lidRest && target == _lidRest)
            {
                _lidDestination = null;
                ProcessMode = _previousMode;
            }
            return;
        }
        if (!_autonomous) return;
        _clock += delta;
        if (_clock < 1.0 / _fps) return;
        var steps = (int)(_clock * _fps);
        _clock -= steps / (double)_fps;
        Publish((_frame + steps) % _count);
    }
}
