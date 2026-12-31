using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>What all bodies share: they take the time the painted ones took, and those without a face only turn to whoever speaks with them.</summary>
internal abstract partial class TacticsBody(TacticsMotions motions) : Node3D, ITacticsBody
{
    private const float Still = .05f;

    private Vector3 _facing = Vector3.Forward;
    private double _changing;

    protected TacticsCourse Course { get; } = new(motions);

    /// <summary>The kind of weapon in its hand, as the sprites call it.</summary>
    protected string Family { get; private set; } = "";

    public Node3D Node => this;
    public virtual string? Missing => null;
    public TacticsStance Stance => Course.Stance;
    public bool IsBusy => _changing > 0 || Course.Deed is not null || Course.Death is not null && Course.Share < 1;
    public virtual Vector3 Muzzle => GlobalPosition + Vector3.Up + Facing * .6f;
    public event Action<TacticsMoment>? Moment;

    public virtual string SpeaksWith => "nothing";
    public virtual Vector3 FacePosition => GlobalPosition + Vector3.Up * 1.5f;
    public virtual ClassicLamp[] Lamps => ClassicLamp.Ordinary;
    public virtual Vector3 Facing => (GlobalBasis * _facing).Slide(Vector3.Up).Normalized();

    public void Publish(Vector3 facing, float metresPerSecond, double delta)
    {
        if (facing.LengthSquared() > 0) _facing = facing.Normalized();
        _changing = Math.Max(0, _changing - delta);
        Course.Advance(delta, what => Moment?.Invoke(what));
        Show(_facing, metresPerSecond > Still ? metresPerSecond : 0, delta);
    }

    public virtual void Wait(double delta) => Course.Advance(delta, what => Moment?.Invoke(what));

    public double Take(TacticsStance stance, bool atOnce = false)
    {
        var before = Course.Stance;
        var seconds = Course.Take(stance, atOnce);
        if (Course.Stance != before) Change(before, seconds);
        return _changing = seconds;
    }

    public double Do(TacticsDeed deed)
    {
        var seconds = Course.Do(deed, Family);
        if (seconds > 0) Begin();
        return seconds;
    }

    public double Die(TacticsDeath how, bool atOnce = false)
    {
        var seconds = Course.Die(how, atOnce);
        Begin();
        return seconds;
    }

    public virtual void Reset()
    {
        _changing = 0;
        Course.Reset();
        Begin();
    }

    public void Hold(TacticsGear? gear)
    {
        Family = gear?.Kind.Weapon?.Family ?? "";
        Take(gear);
    }

    public virtual void Wear(TacticsGear? armour)
    {
    }

    public virtual void AttendTo(Vector3 target, double delta)
    {
        var way = (GlobalBasis.Inverse() * (target - GlobalPosition)).Slide(Vector3.Up);
        Publish(way, 0, delta);
    }

    public virtual void TurnAway()
    {
    }

    public virtual void Feel(ClassicMood mood)
    {
    }

    public virtual void Say(double? seconds, double length)
    {
    }

    public virtual void Shape(ClassicMouth mouth)
    {
    }

    protected abstract void Show(Vector3 facing, float metresPerSecond, double delta);

    /// <summary>Another posture has been taken, which is to take so many seconds.</summary>
    protected virtual void Change(TacticsStance before, double seconds)
    {
    }

    /// <summary>Something new begins: a deed, a death, or life again.</summary>
    protected virtual void Begin()
    {
    }

    protected virtual void Take(TacticsGear? gear)
    {
    }
}
