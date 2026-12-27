using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The face of whoever speaks, as large as the first two games showed it while the world was seen from above. A second camera
/// looks at the same body where it stands. Scripted close-ups have their own set behind the speaker.
/// </summary>
internal sealed partial class ClassicTalkingHead : SubViewport
{
    private const uint PortraitLayer = 1u << 13;
    private const float Fov = 17.5f, Distance = 1.12f, OrdinaryFace = 1.56f;
    internal static float FocalLength(ClassicFraming frame) =>
        ClassicPortraitPlate.Height * .5f / (frame.Scale * Mathf.Tan(Mathf.DegToRad(Fov / 2)));
    /// <summary>How far to the side of somebody's own direction the camera may stand to be on the listener's side.</summary>
    private const float Aside = .5f;
    /// <summary>What is left of the day in the picture, so that the lamps shape the face and the far side sinks into the dark.</summary>
    private const float Daylight = .185f, Shade = .07f;
    private readonly Camera3D _camera = new() { Fov = Fov, Near = .05f, Far = 200 };
    private readonly List<(VisualInstance3D Part, uint Layers)> _lit = [];
    private IClassicSpeaker _speaker = null!;
    private ClassicPortraitTake? _take;
    private (MeshInstance3D Part, bool WasVisible)[] _removed = [];
    internal ClassicFraming Framing => _take?.Camera ?? _speaker.Framing;
    private Vector3 _from;
    private Vector3 _listener;
    private float _size;

    internal ClassicDialogueStage? Stage { get; private set; }
    internal Texture2D? Backdrop { get; private set; }
    internal Camera3D Lens => _camera;
    private ClassicPortraitPerformance? _performance;

    internal void Track(ClassicPortraitPerformance performance) => _performance = performance;

    internal void AdvancePerformance(double delta)
    {
        if (_performance is not null && _speaker is IClassicPortraitActor actor)
        {
            _performance.Feel(actor.PortraitMood);
            actor.PortraitStep = _performance.Advance(delta, actor.MouthPicture);
        }
    }

    /// <summary>Only the conversation viewport has this backdrop. The live actor stays in the world.</summary>
    internal void UseSet(string path, ClassicArtCache art)
    {
        _originalRoom = path;
        _art = art;
        var source = path;
        if (_take is { Scene: { } scene } take)
        {
            if (scene.Length == 0 || !scene.All(char.IsAsciiLetterOrDigit))
                throw new InvalidDataException("Invalid portrait scenery name.");
            var head = $"art/heads/{take.Head.ToLowerInvariant()}nf1.frm";
            var plate = art.Frame(head).Frame;
            if (plate.Width != ClassicPortraitPlate.Width || plate.Height != ClassicPortraitPlate.Height ||
                plate.PaletteIndexes.Contains((byte)0) || ClassicPortraitPerformance.Origin(plate) != (0, 0))
                throw new InvalidDataException("A full-frame performance is required to supersede the scripted room.");
            path = $"art/backgrnd/{scene.ToLowerInvariant()}.frm";
            source = take.Embedded ? head : path;
        }
        var set = art.Frame(source).Texture;
        Stage = ClassicDialogueStage.Create(path, set);
        if (_take is { Scene: not null } && Stage is null)
            throw new InvalidDataException($"No scenery for {path}.");
        if (Stage is not null) AddChild(Stage);
        Backdrop = Stage is null ? set : Stage.GetTexture();
        TransparentBg = true;
        // The photographed background has its own depth of field. Godot's far blur
        // cannot sample through a transparent viewport.
        _camera.Attributes = null;
        _camera.CullMask = PortraitLayer;
    }

    /// <summary>What the person in the picture looks at.</summary>
    internal Vector3 Eye => _camera.GlobalPosition + (_listener - _from) * Distance * _size;

    /// <summary>Nobody can be shown who has no body in sight.</summary>
    internal static ClassicTalkingHead? Of(IClassicSpeaker? speaker, Vector3 listener, Camera3D world,
        string? performance = null, string? room = null)
    {
        if (speaker is not Node3D body || !body.IsVisibleInTree()) return null;
        var take = speaker.Framing.Select(performance, room);
        var frame = take?.Camera ?? speaker.Framing;
        var garments = Garments(body, take);
        var ahead = speaker.Facing;
        var towards = (listener - speaker.FacePosition).Slide(Vector3.Up);
        var turn = towards.LengthSquared() < .01f ? 0 : Mathf.Clamp(ahead.SignedAngleTo(towards, Vector3.Up), -Aside, Aside);
        var head = new ClassicTalkingHead
        {
            Name = "TalkingHead",
            RenderTargetUpdateMode = UpdateMode.Always,
            Msaa3D = Msaa.Msaa4X,
            // Twice as fine as the window shows it, so that brows and single hairs hold together.
            Scaling3DScale = 2,
            ProcessMode = ProcessModeEnum.Always,
            _speaker = speaker,
            _take = take,
            _removed = garments,
            _listener = ahead.Rotated(Vector3.Up, turn),
            _from = ahead.Rotated(Vector3.Up, turn + Mathf.DegToRad(frame.Yaw)),
            // Giants are looked at from further off. Whoever sits is not smaller for it.
            _size = Math.Max(1, (speaker.FacePosition.Y - body.GlobalPosition.Y) / OrdinaryFace),
        };
        frame.Pose?.Validate();
        if (frame.BrowDepth is not (> 0 and < 1) || !float.IsFinite(frame.Scale) || frame.Scale <= 0 || !float.IsFinite(frame.Right) || !float.IsFinite(frame.Up) || !float.IsFinite(frame.Yaw) ||
            !float.IsFinite(frame.Elevation) || Math.Abs(frame.Elevation) >= 90 ||
            frame.FaceHeight is { } height && (!float.IsFinite(height) || height <= 0))
            throw new InvalidDataException("Invalid conversation framing.");
        var elevation = Mathf.DegToRad(frame.Elevation);
        head._from = head._from * Mathf.Cos(elevation) + Vector3.Up * Mathf.Sin(elevation);
        head._camera.Fov = Mathf.RadToDeg(2 * Mathf.Atan(frame.Scale * Mathf.Tan(Mathf.DegToRad(Fov / 2))));
        head._camera.HOffset = frame.Right * head._size;
        head._camera.VOffset = frame.Up * head._size;
        head._camera.CullMask = world.CullMask | PortraitLayer;
        head.Light(body);
        return head;
    }

    private static (MeshInstance3D, bool)[] Garments(Node3D body, ClassicPortraitTake? take)
    {
        if (take?.Doff is not { Length: > 0 } names) return [];
        var parts = body.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>().ToLookup(m => m.Name.ToString());
        return [.. names.Select(name =>
        {
            var worn = parts[name].SingleOrDefault() ?? throw new InvalidDataException($"Missing garment {name} for {take.Head}.");
            return (worn, worn.Visible);
        })];
    }

    /// <summary>The middle of somebody's face.</summary>
    internal static Vector3 Face(IClassicSpeaker speaker) =>
        // The point others look at lies where a person's head joins the neck.
        speaker.FacePosition + Vector3.Up * (speaker is ClassicPlayerBody ? .1f : 0);

    // The lamps shine on this person alone.
    private void Light(Node3D body)
    {
        foreach (var part in body.FindChildren("*", nameof(VisualInstance3D), true, false).OfType<VisualInstance3D>().Where(part => part is not Light3D))
        {
            _lit.Add((part, part.Layers));
            part.Layers |= PortraitLayer;
        }
        AddChild(_camera);
        _camera.Attributes = NativeHold.Keep(new CameraAttributesPractical { DofBlurFarEnabled = true, DofBlurFarDistance = Distance * _size + .5f, DofBlurFarTransition = 1.5f, DofBlurAmount = .12f });
        Illuminate(_take?.Lamps ?? _speaker.Lamps);
    }

    internal void Illuminate(IEnumerable<ClassicLamp> lamps)
    {
        var setup = lamps.ToArray();
        foreach (var lamp in setup) lamp.Validate();
        foreach (var old in _camera.GetChildren().OfType<SpotLight3D>()) old.Free();
        foreach (var lamp in setup) _camera.AddChild(Shine(lamp));
    }

    // The air of the place itself, seen with the eye half closed.
    private void Dim()
    {
        if (_camera.GetWorld3D().Environment is not { } air) return;
        var dim = NativeHold.Keep((Godot.Environment)air.Duplicate());
        if (Backdrop is not null)
        {
            dim.BackgroundMode = Godot.Environment.BGMode.Color;
            dim.BackgroundColor = Colors.Transparent;
            dim.VolumetricFogEnabled = false;
            dim.FogEnabled = false;
        }
        dim.TonemapExposure *= Daylight;
        dim.AmbientLightEnergy *= Shade;
        _camera.Environment = dim;
    }

    private SpotLight3D Shine(ClassicLamp lamp) => new()
    {
        Transform = new Transform3D(Basis.Identity, new Vector3(lamp.At[0], lamp.At[1], lamp.At[2] - Distance) * _size).LookingAt(
            (Vector3.Forward * Distance + (lamp.Target is { } p ? new Vector3(p[0], p[1], p[2]) : Vector3.Zero)) * _size, Vector3.Up),
        LightColor = new(lamp.Color),
        // The lamps move back in proportion to the sitter. Preserve the illuminance at the face.
        LightEnergy = lamp.Energy * _size * _size,
        LightSpecular = lamp.Specular,
        LightCullMask = PortraitLayer,
        // Seen by the portrait's camera alone.
        Layers = PortraitLayer,
        SpotRange = 3 * _size,
        LightSize = lamp.Radius * _size,
        SpotAngle = lamp.Cone,
        ShadowEnabled = true,
        ShadowNormalBias = .97f,
        ShadowBias = .04f,
        ShadowBlur = 1.52f,
    };

    public override void _Ready()
    {
        if (_speaker is IClassicPortraitActor actor) actor.BeginPortrait(_from, _size, Framing);
        foreach (var (part, _) in _removed) part.Visible = false;
        Dim();
        Follow(1);
    }

    public override void _Process(double delta)
    {
        if (!IsInstanceValid(_speaker as Node)) RenderTargetUpdateMode = UpdateMode.Disabled;
        else Follow(1 - Mathf.Exp(-4 * (float)delta));
    }

    // The camera is held by somebody: it goes after a head that moves, and does not nod with it.
    private void Follow(float share)
    {
        var face = Face(_speaker);
        if (_speaker is IClassicPortraitActor actor) face -= actor.PortraitTravel;
        var from = face + (_from * Distance + Vector3.Down * .02f) * _size;
        if (share < 1) from = _camera.GlobalPosition.Lerp(from, share);
        _camera.LookAtFromPosition(from, from - _from * Distance * _size);
    }

    public override void _ExitTree()
    {
        if (_speaker is IClassicPortraitActor actor && IsInstanceValid(_speaker as Node))
        {
            RestoreHead();
            actor.EndPortrait();
        }
        foreach (var (part, visible) in _removed) if (IsInstanceValid(part)) part.Visible = visible;
        foreach (var (part, layers) in _lit) if (IsInstanceValid(part)) part.Layers = layers;
    }
}
