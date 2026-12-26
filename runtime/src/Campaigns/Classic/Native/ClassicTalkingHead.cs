using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The face of whoever speaks, as large as the first two games showed it while the world was seen from above. A second camera
/// looks at the same body where it stands, so that the lips, the eyes and the place behind are those of the game itself.
/// </summary>
internal sealed partial class ClassicTalkingHead : SubViewport
{
    private const uint PortraitLayer = 1u << 13;
    private const float Fov = 17.5f, Distance = 1.12f, OrdinaryFace = 1.56f;
    /// <summary>How far to the side of somebody's own direction the camera may stand to be on the listener's side.</summary>
    private const float Aside = .5f;
    /// <summary>What is left of the day in the picture, so that the lamps shape the face and the far side sinks into the dark.</summary>
    private const float Daylight = .24f, Shade = .12f;
    private readonly Camera3D _camera = new() { Fov = Fov, Near = .05f, Far = 200 };
    private readonly List<(VisualInstance3D Part, uint Layers)> _lit = [];
    private IClassicSpeaker _speaker = null!;
    private Vector3 _from;
    private Vector3 _listener;
    private float _size;

    /// <summary>What the person in the picture looks at.</summary>
    internal Vector3 Eye => _camera.GlobalPosition + (_listener - _from) * Distance * _size;

    /// <summary>Nobody can be shown who has no body in sight.</summary>
    internal static ClassicTalkingHead? Of(IClassicSpeaker? speaker, Vector3 listener, Camera3D world)
    {
        if (speaker is not Node3D body || !body.IsVisibleInTree()) return null;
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
            _listener = ahead.Rotated(Vector3.Up, turn),
            _from = ahead.Rotated(Vector3.Up, turn + Mathf.DegToRad(speaker.Framing.Yaw)),
            // Giants are looked at from further off. Whoever sits is not smaller for it.
            _size = Math.Max(1, (speaker.FacePosition.Y - body.GlobalPosition.Y) / OrdinaryFace),
        };
        var frame = speaker.Framing;
        if (!float.IsFinite(frame.Scale) || frame.Scale <= 0 || !float.IsFinite(frame.Right) || !float.IsFinite(frame.Up) || !float.IsFinite(frame.Yaw) ||
            frame.FaceHeight is { } height && (!float.IsFinite(height) || height <= 0))
            throw new InvalidDataException("Invalid conversation framing.");
        head._camera.Fov = Mathf.RadToDeg(2 * Mathf.Atan(frame.Scale * Mathf.Tan(Mathf.DegToRad(Fov / 2))));
        head._camera.HOffset = frame.Right * head._size;
        head._camera.VOffset = frame.Up * head._size;
        head._camera.CullMask = world.CullMask | PortraitLayer;
        head.Light(body);
        return head;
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
        foreach (var lamp in _speaker.Lamps) _camera.AddChild(Shine(lamp));
    }

    // The air of the place itself, seen with the eye half closed.
    private void Dim()
    {
        if (_camera.GetWorld3D().Environment is not { } air) return;
        var dim = NativeHold.Keep((Godot.Environment)air.Duplicate());
        dim.TonemapExposure *= Daylight;
        dim.AmbientLightEnergy *= Shade;
        _camera.Environment = dim;
    }

    private SpotLight3D Shine(ClassicLamp lamp) => new()
    {
        Transform = new Transform3D(Basis.Identity, new Vector3(lamp.At[0], lamp.At[1], lamp.At[2] - Distance) * _size).LookingAt(Vector3.Forward * Distance * _size, Vector3.Up),
        LightColor = new(lamp.Color),
        LightEnergy = lamp.Energy,
        LightSpecular = .38f,
        LightCullMask = PortraitLayer,
        // Seen by the portrait's camera alone.
        Layers = PortraitLayer,
        SpotRange = 3 * _size,
        SpotAngle = 35,
        ShadowEnabled = true,
    };

    public override void _Ready()
    {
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
        var from = face + (_from * Distance + Vector3.Down * .02f) * _size;
        if (share < 1) from = _camera.GlobalPosition.Lerp(from, share);
        _camera.LookAtFromPosition(from, from - _from * Distance * _size);
    }

    public override void _ExitTree()
    {
        foreach (var (part, layers) in _lit) if (IsInstanceValid(part)) part.Layers = layers;
    }
}
