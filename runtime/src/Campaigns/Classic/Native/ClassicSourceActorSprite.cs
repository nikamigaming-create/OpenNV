using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Live original critter art retains its source identity, facing, pose and authored idle clock.</summary>
internal sealed partial class ClassicSourceActorSprite : Sprite3D
{
    private ClassicArtCache _art = null!;
    private ClassicWorldPreview _world = null!;
    private Fallout1NativeMapObject _placed = null!;
    private string _path = "";
    private int _frame, _frames;
    private ushort _fps;
    private double _clock;
    private bool _idle;
    private ClassicPlayerBody? _body;
    private ClassicCreatureBody? _creature;
    private ClassicCombatEncounter? _combat;
    private ClassicActorMotion? _motion;
    private Node3D? _analog;
    private Vector3 _sourcePosition, _analogPosition;
    private bool _wasWalking;
    private uint _sourceLayers;
    private bool _bound;
    private uint _restLayers;
    private string _lastPath = "";
    internal void BindCombat(ClassicCombatEncounter combat, ClassicActorMotion motion)
    {
        if (!_bound)
        {
            _sourceLayers = Layers;
            _bound = true;
        }
        _combat = combat;
        _motion = motion;
        _restLayers = _sourceLayers;
        _wasWalking = false;
        Position = _sourcePosition;
        if (_analog is not null) _analog.Position = _analogPosition;
        // Reusing a preview must not consume the fresh source actor's idle
        // before its gameplay owner binds. Pending actions supply their own
        // retained pose; the standing fallback starts at its source frame.
        _frame = _placed.Frame < 0 ? _frames - 1 : _placed.Frame;
        _clock = 0;
        _lastFrame = -1;
        _lastRotation = -1;
        _lastPath = "";
    }
    internal void BindAnalog(Node3D model)
    {
        _analog = model;
        _analogPosition = model.Position;
        _body = model as ClassicPlayerBody;
        _creature = model as ClassicCreatureBody;
        _creature?.SetProcess(false);
        _drawn = model as ClassicDrawnActor;
        _drawn?.Show(_path, _frame, _idle, Fo1HexMath.Center(ClassicHexGrid.Neighbor(_placed.Tile, _placed.Rotation)) - Fo1HexMath.Center(_placed.Tile));
    }

    // Shaped from the original pictures, for bodies and poses that no model has.
    private ClassicDrawnActor? _drawn;
    private int _lastRotation = -1, _lastFrame = -1;

    internal void Configure(ClassicArtCache art, ClassicWorldPreview world, Fallout1NativeMapObject placed, string path, int frame)
    {
        _art = art;
        _world = world;
        _placed = placed;
        _path = path;
        _sourcePosition = Position;
        var decoded = art.Frame(path, placed.Rotation, frame).Frame;
        _frames = decoded.FramesPerDirection;
        _fps = decoded.StoredFps;
        _frame = frame < 0 ? _frames - 1 : frame;
        // Death, attack and scripted poses keep their stored frame. Only a
        // standing source FID owns a repeating idle until AI is connected.
        _idle = ((placed.Fid >> 16) & 0xff) == 0 && _frames > 1 && _fps > 0;
    }

    private Vector3 _faced;
    private bool? _shades;
    // In a town that is only looked at from outside nobody's day is decided yet; its people walk a few steps about the place they
    // belong to, and are back on it before anybody comes near enough to meet them.
    private ClassicActorWalk? _stroll;
    private double _rest = -1;
    private uint _steps;
    private bool? _strolls;
    private void Stroll(double delta, float eye)
    {
        if (_strolls == false || !_idle) return;
        var path = _path.EndsWith("aa.frm", StringComparison.OrdinalIgnoreCase) ? _path[..^5] + "b.frm" : null;
        if (_strolls is null)
        {
            _strolls = path is not null && ClassicCountryMap.Hash(_placed.Serial, _placed.Tile, 7) < .55f;
            if (_strolls == true) try
                {
                    _ = _art.Frame(path!, 0, 0);
                }
                catch (Exception error) when (error is InvalidDataException or FileNotFoundException or NotSupportedException)
                {
                    _strolls = false;
                }
            if (_strolls == false) return;
            _rest = 1 + 9 * ClassicCountryMap.Hash(_placed.Serial, 3, 8);
        }
        var near = eye < 40 && !Presentation.FreeFlight.Active;
        var at = _stroll?.Tile ?? _placed.Tile;
        if (_stroll is { Remaining.Length: > 0 } walk)
        {
            var next = walk.Remaining[0];
            var rotation = Enumerable.Range(0, 6).First(way => Fo1HexMath.TileInDirection(walk.Tile, way) == next);
            var frames = Math.Max(1, (int)_art.Frame(path!, rotation, 0).Frame.FramesPerDirection);
            var fps = Math.Max(10, (int)_art.Frame(path!, rotation, 0).Frame.StoredFps);
            var time = walk.Frame + walk.FrameSeconds * fps + delta * fps;
            var fraction = walk.Fraction + delta * 1.35;
            var frame = (int)time % frames;
            walk = walk with { Frame = frame, FrameSeconds = (time - (int)time) / fps, Fraction = fraction, Rotation = rotation };
            if (fraction >= 1) walk = walk with { Tile = next, Remaining = walk.Remaining[1..], Fraction = 0 };
            if (walk.Remaining.Length == 0) _rest = near ? 0 : 3 + 14 * ClassicCountryMap.Hash(_placed.Serial, (int)++_steps, 9);
            _stroll = walk;
            return;
        }
        if ((_rest -= delta) > 0 && !(near && at != _placed.Tile)) return;
        var open = _world.Navigation.Walkable;
        int[] way2 = [];
        if (near)
        {
            if (at == _placed.Tile) return;
            way2 = ClassicHexGrid.Path(at, _placed.Tile, tile => tile == _placed.Tile || open.Contains(tile));
        }
        else
        {
            var goal = _placed.Tile;
            for (var step = 0; step < 4; step++)
            {
                var next = Fo1HexMath.TileInDirection(goal, (int)(ClassicCountryMap.Hash(_placed.Serial, (int)_steps * 5 + step, 10) * 5.99f));
                if (next >= 0 && open.Contains(next)) goal = next;
            }
            _steps++;
            _rest = 4;
            if (goal != at) way2 = ClassicHexGrid.Path(at, goal, tile => tile == _placed.Tile || open.Contains(tile));
        }
        if (way2.Length is 0 or > 12)
        {
            if (near) _stroll = null;
            return;
        }
        _stroll = new(_world.MapName, "", _placed.Serial, _placed.Pid, _placed.Fid, at, _placed.Elevation, _stroll?.Rotation ?? _placed.Rotation, way2[^1], path!, "", way2, 0, 0, 0, null, true);
    }
    internal int Home => _placed.Tile;
    internal int Looks => _stroll?.Rotation ?? _placed.Rotation;
    /// <summary>Beyond this a person is less than three dots tall.</summary>
    private const float Sight = 420;
    private double _owed;
    private bool _unseen;

    public override void _Process(double delta)
    {
        if (_art is null || _world.Camera is null) return;
        var eye = GetViewport().GetCamera3D() ?? _world.Camera;
        var away = eye.GlobalPosition.DistanceTo(GlobalPosition);
        var distant = false;
        if (away > 60 && _combat?.PresentedPose(_placed.Serial) is null)
        {
            // Across the land a step of a few frames cannot be told from a smooth one. The time in between is not lost.
            _owed += delta;
            distant = true;
            if ((Engine.GetProcessFrames() + (ulong)_placed.Serial) % (ulong)Math.Clamp((int)(away / (_wasWalking ? 25 : 9)), 2, 30) != 0) return;
            _body?.Wait(_owed - delta);
            delta = _owed;
            if (_motion is null)
            {
                if (away > Sight != _unseen)
                {
                    _unseen = away > Sight;
                    Visible = !_unseen;
                    if (_analog is not null) _analog.Visible = !_unseen;
                }
                if (_unseen)
                {
                    if (_drawn is not null) _drawn.Visible = false;
                    _owed = 0;
                    return;
                }
            }
        }
        _owed = 0;
        if (_motion is not null)
        {
            Visible = _motion.Visible(_placed);
            if (!Visible)
            {
                if (_analog is not null) _analog.Visible = false;
                if (_drawn is not null) _drawn.Visible = false;
                return;
            }
        }
        var action = _combat?.PresentedPose(_placed.Serial);
        if (_motion is null) Stroll(delta, away); else _stroll = null;
        var walk = _motion?.Pose(_placed.Serial) ?? _stroll;
        var walking = walk is { Remaining.Length: > 0, Failure: null } && action is null;
        if (!walking && _wasWalking)
        {
            _frame = 0;
            _clock = 0;
        }
        _wasWalking = walking;
        var currentTile = _motion?.CurrentTile(_placed) ?? _stroll?.Tile ?? _placed.Tile;
        var center = Fo1HexMath.Center(currentTile);
        if (walking) center = center.Lerp(Fo1HexMath.Center(walk!.Remaining[0]), (float)walk.Fraction);
        var displacement = center - Fo1HexMath.Center(_placed.Tile);
        Position = _sourcePosition + displacement;
        if (_analog is not null) _analog.Position = _analogPosition + displacement;
        var path = action?.Path ?? (walking ? walk!.Path : _path);
        var frame = action?.Frame ?? (walking ? walk!.Frame : _frame);
        if (_body is not null) _body.Visible = _body.Act(action?.Animation, action?.Phase ?? 0);
        if (_idle && action is null && !walking)
        {
            _clock += delta;
            while (_clock >= 1.0 / _fps)
            {
                _clock -= 1.0 / _fps;
                _frame = (_frame + 1) % _frames;
            }
            frame = _frame;
        }
        var direction = ClassicHexGrid.Neighbor(currentTile, action?.Rotation ?? (walking ? walk!.Rotation : _combat?.ActorRotation(_placed.Serial) ?? walk?.Rotation ?? _placed.Rotation));
        var facing = direction < 0 ? Vector3.Forward : Fo1HexMath.Center(direction) - Fo1HexMath.Center(currentTile);
        var phase = walking ? (walk!.Frame + walk.FrameSeconds * _art.Frame(path, walk.Rotation, walk.Frame).Frame.StoredFps) /
            _art.Frame(path, walk.Rotation, walk.Frame).Frame.FramesPerDirection :
            _idle ? (_frame + _clock * _fps) / _frames : (_frames <= 1 ? 0 : (double)_frame / (_frames - 1));
        // A pose costs far more to work out than to draw. Whoever is far off, or behind the eye, takes theirs every few frames.
        var far = away * (eye.IsPositionBehind(GlobalPosition) ? 4 : 1);
        var due = distant || action is not null || facing != _faced || (Engine.GetProcessFrames() + (ulong)_placed.Serial) % (ulong)Math.Clamp((int)(far / (walking ? 25 : 9)), 1, 30) == 0;
        if (due)
        {
            _body?.Publish(walking, phase, facing);
            _creature?.Face(facing);
            _faced = facing;
        }
        else _body?.Wait(delta);
        if (_creature is not null && due)
            _creature.Visible = _creature.PublishPhase(action?.Animation ?? (walking ? 1 : null), action?.Phase ?? phase);
        if (_combat is not null)
        {
            Layers = _restLayers;
        }
        // No guessed role for absent clips: the original pose itself is shown, in the round.
        if (_analog is ClassicDrawnActor || _creature?.Visible == false || _body?.Visible == false)
        {
            if (_drawn is null)
            {
                _drawn = _world.DrawnActor();
                _drawn.Position = _analogPosition;
                _drawn.Layers = ClassicWorldPreview.ModelLayer;
                _world.AddChild(_drawn);
            }
            _drawn.Visible = true;
            _drawn.Position = _analogPosition + displacement;
            _drawn.Show(path, frame, _idle && action is null && !walking, facing);
        }
        else if (_drawn is not null) _drawn.Visible = false;
        if (_body is not null && due)
        {
            // From across the street a shadow of somebody is a few dots, and costs as much to draw as they do.
            var shades = far < (_shades == true ? 45 : 38);
            if (shades != _shades)
            {
                _shades = shades;
                foreach (var part in _body.FindChildren("*", "", true, false).OfType<GeometryInstance3D>()) if (part.CastShadow != GeometryInstance3D.ShadowCastingSetting.ShadowsOnly) part.CastShadow = shades ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off;
            }
        }
        var camera = _world.Camera;
        // The old picture keeps up only as well as it has to while the body is what is looked at.
        if (!due && (eye.CullMask & Layers) == 0) return;
        var projected = camera.UnprojectPosition(GlobalPosition + facing) - camera.UnprojectPosition(GlobalPosition);
        Vector2[] directions = [new(16, -12), new(32, 0), new(16, 12), new(-16, 12), new(-32, 0), new(-16, -12)];
        var rotation = Enumerable.Range(0, 6).MaxBy(index => directions[index].Normalized().Dot(projected.Normalized()));
        if (_lastRotation == rotation && _lastFrame == frame && _lastPath == path) return;
        (ImageTexture Texture, Fallout1NativeFrmFrame Frame) image;
        try { image = _art.Frame(path, rotation, frame); }
        catch (Exception error) when (error is InvalidDataException or FileNotFoundException or NotSupportedException)
        {
            var failure = $"serial={_placed.Serial} art={path} direction={rotation} frame={frame}: {error.Message}";
            SetMeta("presentation_unbound", failure);
            _world.ReportPresentationFailure(failure);
            SetProcess(false);
            return;
        }
        Texture = image.Texture;
        var idle = _idle && action is null && !walking;
        Offset = new(image.Frame.DirectionX + (idle ? 0 : image.Frame.FrameX),
            image.Frame.Height / 2f - image.Frame.DirectionY - (idle ? 0 : image.Frame.FrameY));
        _lastRotation = rotation;
        _lastFrame = frame;
        _lastPath = path;
    }
}
