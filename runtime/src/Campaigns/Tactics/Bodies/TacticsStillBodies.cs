using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>A resting body can either topple as one piece or have its own idle and collapse clips.</summary>
internal sealed partial class TacticsStillBody : TacticsBody
{
    private const float Over = 1.45f;

    private readonly string? _missing;
    private readonly AnimationPlayer? _player;
    private readonly double _cycle;
    private double _elapsed;

    internal TacticsStillBody(TacticsMotions motions, Node3D model, string? missing = null, bool animate = false) : base(motions)
    {
        _missing = missing;
        if (animate)
        {
            _player = model.FindChildren("*", nameof(AnimationPlayer), true, false).OfType<AnimationPlayer>().FirstOrDefault(player =>
                player.HasAnimation("idle") && player.HasAnimation("death")) ?? throw new InvalidDataException($"{model.Name} has no standing and falling clips.");
            _player.CallbackModeProcess = AnimationMixer.AnimationCallbackModeProcess.Manual;
            _cycle = motions.Find("StandBreathe", "default")?.Seconds ?? 0;
            if (_cycle <= 0) throw new InvalidDataException($"{model.Name} has no resting sequence.");
        }
        AddChild(model);
    }

    public override string? Missing => _missing;

    public override void Wait(double delta)
    {
        base.Wait(delta);
        _elapsed += delta;
    }

    protected override void Begin() => _elapsed = 0;

    protected override void Show(Vector3 facing, float metresPerSecond, double delta)
    {
        if (_player is not null)
        {
            _elapsed += delta;
            var name = Course.Death is null ? "idle" : "death";
            var at = Course.Death is null ? _elapsed / _cycle % 1 : Course.Share;
            if (_player.CurrentAnimation != name) _player.Play(name);
            _player.Seek(at * _player.GetAnimation(name).Length, update: true);
            GetChild<Node3D>(0).Basis = Basis.LookingAt(facing, Vector3.Up);
            return;
        }
        var share = Course.Death is null ? 0 : (float)Course.Share;
        GetChild<Node3D>(0).Basis = Basis.LookingAt(facing, Vector3.Up) * new Basis(Vector3.Right, share * share * Over);
    }
}

/// <summary>Follows the placement and facing of a moving actor while seeking its measured height and excursions.</summary>
internal sealed partial class TacticsFloatingBody : TacticsBody
{
    private readonly TacticsFloatingMotion _flight;
    private readonly TacticsMotions _motions;
    private readonly Node3D _pivot = new();
    private readonly Vector3 _size;
    private double _elapsed;

    internal TacticsFloatingBody(TacticsMotions motions, Node3D model, TacticsFloatingMotion flight) : base(motions)
    {
        (_flight, _motions) = (flight, motions);
        var bounds = ClassicSceneryPlacement.Bounds(model);
        if (bounds.Size.X <= 0) throw new InvalidDataException($"{model.Name} is empty.");
        model.Position -= bounds.GetCenter();
        _pivot.AddChild(model);
        AddChild(_pivot);
        _size = Vector3.One * (flight.Diameter / bounds.Size.X);
    }

    public override Vector3 FacePosition => _pivot.GlobalPosition;

    public override void Wait(double delta)
    {
        base.Wait(delta);
        _elapsed += delta;
    }

    protected override void Begin() => _elapsed = 0;

    protected override void Show(Vector3 facing, float metresPerSecond, double delta)
    {
        _elapsed += delta;
        var idle = _motions.Find(TacticsMotionNames.Idle(Stance, Family))!;
        var moving = metresPerSecond > 0 ? _motions.Find(TacticsMotionNames.Going(Stance, Family, metresPerSecond > 3)) : null;
        var acting = Course.Motion is not null;
        var name = Course.Motion ?? moving?.Name ?? idle.Name;
        var step = (acting ? Course.Share * Course.Length : _elapsed) * TacticsMotions.PicturesPerSecond;
        var at = _flight.At(name, step, !acting);
        var forward = Basis.LookingAt(facing, Vector3.Up);
        _pivot.Position = forward * new Vector3(at.Right, at.Up, -at.Forward);
        // Look into the next part of the path. Horizontal movement still belongs to the mission.
        var next = _flight.At(name, step + .5, !acting);
        var pitch = Math.Clamp((next.Up - at.Up) * 1.8f, -.6f, .6f);
        var yaw = Math.Clamp((at.Right - next.Right) * 2f, -.47f, .47f);
        _pivot.Basis = forward * Basis.FromEuler(new Vector3(pitch, yaw, 0)) * Basis.FromScale(_size);
    }
}

/// <summary>Plays an authored skeleton on mission time. The deed and shot timing still come from the mission sprite.</summary>
internal sealed partial class TacticsMachineBody : TacticsBody
{
    private const string Idle = "idle", Walk = "walk", Run = "run", Turn = "turn", Attack = "attack", Hit = "hit", Death = "death";
    private const string Speak = "speak";
    private const double Soon = .15;

    private readonly Node3D _model;
    private readonly AnimationPlayer _player;
    private readonly Node3D? _muzzle;
    private readonly TacticsRig _rig;
    private readonly bool _speaks;
    private readonly ClassicCreatureFace? _jaw;
    private readonly List<(MeshInstance3D Mesh, int Index, int Channel)> _mouth = [];
    private double? _speech;
    private Vector3 _heading;
    private double _idled, _gone, _turn, _transition, _duration;

    internal TacticsMachineBody(TacticsMotions motions, Node3D model, int number, TacticsRigLook look) : base(motions)
    {
        (_model, _rig) = (model, look.Rig);
        Scale = Vector3.One * look.Scale;
        _muzzle = model.FindChild("muzzle", true, false) as Node3D;
        if (look.Muzzle && _muzzle is null) throw new InvalidDataException($"{look.Model} has no muzzle.");
        _player = model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault() ?? throw new InvalidDataException($"{model.Name} has no movements.");
        foreach (var name in look.Movements)
            if (!_player.HasAnimation(name) || _player.GetAnimation(name) is not { Length: > 0 } movement || movement.GetTrackCount() == 0)
                throw new InvalidDataException($"{look.Model} has no movement called {name}.");
        _speaks = _player.HasAnimation(Speak) && _player.GetAnimation(Speak) is { Length: > 0 } talk && talk.GetTrackCount() > 0;
        if (look.SpeechFace)
        {
            var channels = default(ClassicMouth).Shapes;
            foreach (var part in model.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>())
            {
                if (part.Mesh is not ArrayMesh surface) continue;
                for (var index = 0; index < surface.GetBlendShapeCount(); index++)
                {
                    var name = surface.GetBlendShapeName(index).ToString();
                    var channel = Array.FindIndex(channels, row => row.Shape == name);
                    if (channel >= 0) _mouth.Add((part, index, channel));
                }
            }
            if (_mouth.Select(row => row.Channel).Distinct().Count() != channels.Length)
                throw new InvalidDataException($"{look.Model} lost its speaking shapes.");
        }
        else if (look.Rig == TacticsRig.Animal) _jaw = JawOf(model);
        _player.PlaybackDefaultBlendTime = Soon;
        // Time goes by only as the mission lets it.
        _player.CallbackModeProcess = AnimationMixer.AnimationCallbackModeProcess.Manual;
        AddChild(model);
        // Machines of one kind do not hum in step.
        _idled = number * .41;
    }

    private ClassicCreatureFace? JawOf(Node3D model)
    {
        const string Head = "head", Jaw = "jaw";
        var bones = model.FindChildren("*", nameof(Skeleton3D), true, false).OfType<Skeleton3D>()
            .SingleOrDefault(skeleton => skeleton.FindBone(Jaw) >= 0);
        if (bones is null) return null;
        var joint = bones.FindBone(Jaw);
        if (bones.FindBone(Head) < 0 || bones.GetBoneParent(joint) != bones.FindBone(Head))
            throw new InvalidDataException($"{model.Name} has no head carrying its jaw.");
        static System.Numerics.Quaternion Rotation(Quaternion value) => new(value.X, value.Y, value.Z, value.W);
        IEnumerable<System.Numerics.Quaternion> Keys(string name)
        {
            var clip = _player.GetAnimation(name);
            for (var track = 0; track < clip.GetTrackCount(); track++)
            {
                if (clip.TrackGetType(track) != Animation.TrackType.Rotation3D) continue;
                using var path = clip.TrackGetPath(track);
                if (path.GetSubNameCount() != 1 || path.GetSubName(0).ToString() != Jaw) continue;
                for (var key = 0; key < clip.TrackGetKeyCount(track); key++)
                    yield return Rotation(clip.TrackGetKeyValue(track, key).AsQuaternion());
            }
        }
        var rest = bones.GetBoneRest(joint).Basis.Orthonormalized().GetRotationQuaternion();
        var swing = TacticsSpeechClock.JawTravel(Rotation(rest), Keys(Idle), Keys(Attack));
        return new(bones, Vector3.Back, new([Head], [new(Jaw, [swing.X, swing.Y, swing.Z])]), axis => axis, model);
    }

    public override Vector3 Muzzle => _muzzle?.GlobalPosition ?? base.Muzzle;
    public override Vector3 FacePosition => _jaw?.Position ?? base.FacePosition;
    public override string SpeaksWith => _mouth.Count > 0 ? "face" : _jaw is not null ? "jaw" : _speaks ? "body" : base.SpeaksWith;

    public override void Shape(ClassicMouth mouth)
    {
        if (_jaw is not null)
        {
            _jaw.Restore();
            _jaw.Mouth = mouth;
            return;
        }
        if (_mouth.Count == 0) return;
        var values = mouth.Shapes;
        foreach (var (mesh, index, channel) in _mouth)
            mesh.SetBlendShapeValue(index, values[channel].Weight);
    }

    public override void Say(double? seconds, double length)
    {
        if (!_speaks) return;
        _speech = seconds is { } time && length > 0 ? Math.Clamp(time / length, 0, 1) : null;
        if (_speech is null && _player.CurrentAnimation == Speak)
        {
            _player.Stop();
            Play(Idle, _idled / _player.GetAnimation(Idle).Length % 1, 0);
        }
    }

    protected override void Change(TacticsStance before, double seconds)
    {
        if (_rig != TacticsRig.Retractable || (before == TacticsStance.Stand) == (Stance == TacticsStance.Stand)) return;
        _duration = _transition = seconds;
    }

    protected override void Begin()
    {
        _turn = _transition = 0;
        if (Course.Death is not null || Course.Deed is not null) return;
        _heading = Vector3.Zero;
        _gone = 0;
        _player.Stop();
    }

    public override void Wait(double delta)
    {
        base.Wait(delta);
        _idled += delta;
        _turn = Math.Max(0, _turn - delta);
        _transition = Math.Max(0, _transition - delta);
    }

    protected override void Show(Vector3 facing, float metresPerSecond, double delta)
    {
        _idled += delta;
        var turned = _heading != Vector3.Zero && facing.Dot(_heading) < .98f;
        _heading = facing;
        if (turned && _turn <= 0 && _rig != TacticsRig.Animal) _turn = _player.GetAnimation(Turn).Length;
        _turn = Math.Max(0, _turn - delta);
        _transition = Math.Max(0, _transition - delta);
        // Our creatures look the other way than those of the owned game.
        _model.Basis = Basis.LookingAt(-facing, Vector3.Up);
        if (Course.Death is not null) Play(Death, Course.Share, delta);
        else if (_transition > 0) Play(Stance == TacticsStance.Stand ? "rise" : "sink", 1 - _transition / _duration, delta);
        else if (_rig == TacticsRig.Retractable && Stance != TacticsStance.Stand) Play("sunk", 0, delta);
        else if (Course.Deed is TacticsDeed.Recoil or TacticsDeed.DodgeOne or TacticsDeed.DodgeTwo or TacticsDeed.FallBack or TacticsDeed.FallForward)
            Play(Hit, Course.Share, delta);
        else if (Course.Deed is TacticsDeed.Single or TacticsDeed.Burst or TacticsDeed.Swing or TacticsDeed.Thrust or TacticsDeed.ThrowSpear or TacticsDeed.Throw or TacticsDeed.Punch or TacticsDeed.Kick)
            Play(Attack, Course.Share, delta);
        else if (metresPerSecond > 0 && _rig is TacticsRig.Mobile or TacticsRig.Animal)
        {
            var walk = TacticsBearing.Of(TacticsStance.Stand).MetresPerSecond;
            var runs = _rig == TacticsRig.Animal && metresPerSecond > (walk + TacticsBearing.RunMetresPerSecond) * .5f;
            var name = runs ? Run : Walk;
            var speed = runs ? TacticsBearing.RunMetresPerSecond : walk;
            _gone += metresPerSecond * delta / (_player.GetAnimation(name).Length * speed);
            Play(name, _gone % 1, delta);
        }
        else if (_speech is { } saying) Play(Speak, saying, delta);
        else if (_turn > 0) Play(Turn, 1 - _turn / _player.GetAnimation(Turn).Length, delta);
        else Play(Idle, _idled / _player.GetAnimation(Idle).Length % 1, delta);
    }

    private void Play(string name, double share, double delta)
    {
        // Restore the previous unmodified pose before the animation mixer
        // evaluates its next sample. A bite or a hit always owns the jaw.
        _jaw?.Restore();
        if (_player.CurrentAnimation != name) _player.Play(name);
        _player.Advance(delta);
        _player.Seek(share * _player.GetAnimation(name).Length, update: true);
        if (name == Idle && _jaw is { Mouth.Jaw: > 0 }) _jaw.Apply();
    }
}

/// <summary>Somebody of whom there is no model yet: the picture the game painted, under a sign that says what is missing.</summary>
internal sealed partial class TacticsPaintedBody : TacticsBody
{
    private const float SignSeenFrom = 14;

    private readonly TacticsPainter _painter;
    private readonly Func<string?, string> _dressed;
    private readonly string? _what;
    private readonly MeshInstance3D _card = new();
    private TacticsPaintedLook _look;
    private TacticsPaintedCard? _shown;
    private double _time;

    /// <param name="dressed">The sprite they are painted as in some armour.</param>
    internal TacticsPaintedBody(TacticsMotions motions, TacticsPainter painter, TacticsPaintedLook look, string? what, float height, Func<string?, string> dressed) : base(motions)
    {
        (_painter, _look, _what, _dressed) = (painter, look, what, dressed);
        AddChild(_card);
        if (what is not null) AddChild(Sign(what, height));
    }

    public override string? Missing => _what;

    public override void Wear(TacticsGear? armour) => _look = _look with { Sprite = _dressed(armour?.Kind.Sprite) };

    /// <summary>Says over something that it still waits for its model.</summary>
    internal static Label3D Sign(string what, float height) => new()
    {
        Text = $"no model yet: {what}",
        Position = Vector3.Up * (height + .15f),
        Billboard = BaseMaterial3D.BillboardModeEnum.Enabled,
        FontSize = 24,
        PixelSize = .004f,
        Modulate = new Color(1, .8f, .3f),
        VisibilityRangeEnd = SignSeenFrom,
    };

    protected override void Show(Vector3 facing, float metresPerSecond, double delta)
    {
        const double PicturesPerSecond = 10;
        _time += delta;
        if (_painter.Card(_look, Names(metresPerSecond)) is { } card && card != _shown)
        {
            _shown = card;
            (_card.Mesh, _card.ExtraCullMargin) = (card.Mesh, card.Height);
        }
        if (_shown is null) return;
        var acts = Course.Deed is not null || Course.Death is not null;
        var step = acts ? Course.Share * _shown.Steps : _time * PicturesPerSecond % _shown.Steps;
        TacticsFigures.Pose(_card, facing, (float)Math.Min(step, _shown.Steps - 1));
    }

    private string[] Names(float metresPerSecond)
    {
        const float SlowestRun = 3;
        if (Course.Motion is { } motion) return [motion];
        return metresPerSecond > 0 ? TacticsMotionNames.Going(Stance, Family, metresPerSecond > SlowestRun) : TacticsMotionNames.Idle(Stance, Family);
    }
}
