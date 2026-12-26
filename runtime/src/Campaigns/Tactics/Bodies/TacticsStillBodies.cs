using Godot;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>Something that cannot move of itself, such as a target. It only falls over.</summary>
internal sealed partial class TacticsStillBody : TacticsBody
{
    private const float Over = 1.45f;

    private readonly string? _missing;

    internal TacticsStillBody(TacticsMotions motions, Node3D model, string? missing = null) : base(motions)
    {
        _missing = missing;
        AddChild(model);
    }

    public override string? Missing => _missing;

    protected override void Show(Vector3 facing, float metresPerSecond, double delta)
    {
        var share = Course.Death is null ? 0 : (float)Course.Share;
        GetChild<Node3D>(0).Basis = Basis.LookingAt(facing, Vector3.Up) * new Basis(Vector3.Right, share * share * Over);
    }
}

/// <summary>Plays an authored skeleton on mission time. The deed and shot timing still come from the mission sprite.</summary>
internal sealed partial class TacticsMachineBody : TacticsBody
{
    private const string Idle = "idle", Walk = "walk", Run = "run", Turn = "turn", Attack = "attack", Hit = "hit", Death = "death";
    private const double Soon = .15;

    private readonly Node3D _model;
    private readonly AnimationPlayer _player;
    private readonly Node3D? _muzzle;
    private readonly TacticsRig _rig;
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
        _player.PlaybackDefaultBlendTime = Soon;
        // Time goes by only as the mission lets it.
        _player.CallbackModeProcess = AnimationMixer.AnimationCallbackModeProcess.Manual;
        AddChild(model);
        // Machines of one kind do not hum in step.
        _idled = number * .41;
    }

    public override Vector3 Muzzle => _muzzle?.GlobalPosition ?? base.Muzzle;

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
        else if (_turn > 0) Play(Turn, 1 - _turn / _player.GetAnimation(Turn).Length, delta);
        else Play(Idle, _idled / _player.GetAnimation(Idle).Length % 1, delta);
    }

    private void Play(string name, double share, double delta)
    {
        if (_player.CurrentAnimation != name) _player.Play(name);
        _player.Advance(delta);
        _player.Seek(share * _player.GetAnimation(name).Length, update: true);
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
