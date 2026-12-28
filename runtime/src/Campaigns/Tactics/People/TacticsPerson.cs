using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.People;

/// <summary>Shows somebody as they are at this moment: where they stand between two steps of the mission, and what they are in the middle of.</summary>
internal sealed class TacticsPerson
{
    // How quickly somebody turns, as a share of what is left of the turn in a second.
    private const float Turning = 12;
    // Whoever rises faster than they go along is on a ladder.
    private const float Steep = 1;

    private readonly ITacticsBody _body;
    private readonly TacticsSoldier _soldier;
    private Vector3 _ahead;
    private TacticsGear? _held;
    private string? _worn;
    private TacticsHarm? _struckBy;

    /// <param name="worn">What the body wears already.</param>
    internal TacticsPerson(ITacticsBody body, TacticsSoldier soldier, string? worn)
    {
        (_body, _soldier, _ahead, _worn) = (body, soldier, soldier.Ahead.Way(), worn);
        body.Reset();
        body.Hold(_held = soldier.IsHere ? InHand : null);
        body.Take(soldier.Stance, atOnce: true);
        if (soldier.IsDead) body.Die(TacticsDeath.Plain, atOnce: true);
    }

    private TacticsGear? InHand => _soldier.Resting || _soldier.Weapon == _soldier.Fist ? null : _soldier.Weapon;

    internal ITacticsBody Body => _body;
    internal TacticsSoldier Soldier => _soldier;
    internal string? Worn => _worn;

    internal void Attack(TacticsArmsMode mode, string family) => _body.Do(DeedOf(mode, family));

    private static TacticsDeed DeedOf(TacticsArmsMode mode, string family)
    {
        if (mode.Movement == "Throw" && family == "Spear") return TacticsDeed.ThrowSpear;
        return Enum.TryParse<TacticsDeed>(mode.Movement, out var deed) ? deed : TacticsDeed.Single;
    }

    /// <summary>Something has hit them. Nobody flinches in the middle of a deed of their own.</summary>
    /// <param name="critical">Whether the blow is one that leaves traces.</param>
    internal void Suffer(TacticsHarm harm, bool critical)
    {
        _struckBy = critical || harm is TacticsHarm.Fire or TacticsHarm.Explode ? harm : null;
        if (!_body.IsBusy) _body.Do(TacticsDeed.Recoil);
    }

    internal void Die() => _body.Die(_struckBy switch
    {
        TacticsHarm.Normal => TacticsDeath.Bighole,
        TacticsHarm.Energy => TacticsDeath.Melt,
        TacticsHarm.Fire => TacticsDeath.Fire,
        TacticsHarm.Explode => TacticsDeath.Explode,
        TacticsHarm.Electrical => TacticsDeath.Electrify,
        _ => TacticsDeath.Plain,
    });

    internal void Do(TacticsDeed deed) => _body.Do(deed);

    /// <param name="between">How far time is between the last step of the mission and the next.</param>
    /// <param name="isSeen">Whether anybody could see them now.</param>
    internal void Show(double delta, float between, bool isSeen)
    {
        if (_soldier.IsHere) Dress();
        _body.Node.Position = _soldier.Before.Metres().Lerp(_soldier.Spot.Metres(), between);
        var turned = _ahead.Lerp(_soldier.Ahead.Way(), Math.Min(1, Turning * (float)delta));
        // Halfway between two opposite ways there is none.
        _ahead = turned.LengthSquared() < .01f ? _soldier.Ahead.Way() : turned.Normalized();
        var step = _soldier.IsHere ? _soldier.Spot - _soldier.Before : default;
        if (Math.Abs(step.Y) > Steep * step.Flat && !_body.IsBusy) _body.Do(step.Y > 0 ? TacticsDeed.ClimbUp : TacticsDeed.ClimbDown);
        if (isSeen) _body.Publish(_ahead, step.Flat * Formats.Tactics.TacticsPoint.Metres / TacticsPlay.Tick, delta);
        else _body.Wait(delta);
    }

    /// <summary>What they hold, how they stand and what they wear may have changed.</summary>
    private void Dress()
    {
        if (_body is TacticsHumanBody human) human.Resting = _soldier.Resting;
        if (_soldier.Stance != _body.Stance) _body.Take(_soldier.Stance);
        if (InHand != _held) _body.Hold(_held = InHand);
        if (_soldier.Armour?.Kind.Sprite == _worn) return;
        _worn = _soldier.Armour?.Kind.Sprite;
        _body.Wear(_soldier.Armour);
        _body.Hold(_held);
    }
}
