using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Gets people from one place to another: along their way, through doors and up ladders.</summary>
internal sealed class TacticsLegs(TacticsPlay play)
{
    // A ladder is climbed half as fast as one walks.
    private const float Climbing = .5f;
    // Who follows somebody lets them get this far ahead, and then comes this near.
    private const float FollowMetres = 4, NearUnits = 6;

    /// <summary>Sends somebody to a place. Tells and stays when there is no way there.</summary>
    /// <param name="nearEnough">How far from it the way may end, in units.</param>
    internal bool Send(TacticsSoldier soldier, TacticsSpot target, float nearEnough, bool runs, TacticsTask? after = null)
    {
        if (!soldier.CanWalk)
        {
            soldier.Task = null;
            if (soldier.Sheet.Player == TacticsPlay.Human) play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.Crippled));
            return false;
        }
        // Nobody runs on their knees.
        runs &= play.Board.TryStand(soldier.Foothold.X, soldier.Foothold.Z, soldier.Foothold.Y, soldier.BearingFor(TacticsStance.Stand).Height, out _);
        if (runs) soldier.GetUpToRun();
        var way = play.Ways.Find(soldier.Foothold, target, nearEnough, Needs(soldier));
        if (way is null)
        {
            soldier.Task = null;
            if (soldier.Sheet.Player == TacticsPlay.Human) play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.NoWay));
            return false;
        }
        soldier.Task = way.Count == 0 ? after : new TacticsWalk(new(way), target, runs, after);
        return true;
    }

    /// <summary>Looks for the way of somebody who will soon be sent to a place.</summary>
    internal void Prepare(TacticsSoldier soldier, TacticsSpot target, float nearEnough) => play.Ways.Prepare(soldier.Foothold, target, nearEnough, Needs(soldier));

    private TacticsWalkerNeeds Needs(TacticsSoldier soldier) => new(soldier.Bearing.Height, gate => !gate.IsLocked || HasKey(soldier, gate), Others(soldier));

    internal static bool HasKey(TacticsSoldier soldier, TacticsGate gate) =>
        gate.Tag.Length > 0 && soldier.Carried.Any(item => item.Kind.Entity == "Keys" && item.Kind.Tag == gate.Tag);

    /// <summary>One squeezes past one's own people, but not past others who stand there.</summary>
    private TacticsCrowd Others(TacticsSoldier walker) => new(play.Soldiers.Where(other => IsInWay(walker, other)));

    private static bool IsInWay(TacticsSoldier walker, TacticsSoldier other) => other.IsHere && !other.IsMoving && other.Sheet.Player != walker.Sheet.Player;

    internal void Walk(TacticsSoldier soldier, TacticsWalk walk, float seconds)
    {
        soldier.IsMoving = true;
        var left = soldier.MetresPerSecond(walk.Runs) * seconds / TacticsPoint.Metres;
        while (left > 0 && walk.Way.TryPeek(out var next))
        {
            if (!IsFree(soldier, walk, next)) return;
            var way = next.Spot - soldier.Spot;
            var climbs = Math.Abs(way.Y) > TacticsBoard.Drop;
            var reach = climbs ? left * Climbing : left;
            if (soldier.Spot == soldier.Foothold.Spot && !play.Turns.CanGo(soldier, way.Length, walk.Runs))
            {
                soldier.IsMoving = false;
                return;
            }
            soldier.Face(next.Spot);
            if (way.Length > reach)
            {
                soldier.Spot += way * (reach / way.Length);
                play.Turns.Go(soldier, reach, walk.Runs);
                return;
            }
            left -= climbs ? way.Length / Climbing : way.Length;
            play.Turns.Go(soldier, way.Length, walk.Runs);
            (soldier.Spot, soldier.Foothold) = (next.Spot, next);
            walk.Way.Dequeue();
        }
        if (walk.Way.Count > 0) return;
        soldier.IsMoving = false;
        soldier.Task = walk.After;
    }

    /// <summary>Opens a door that is in the way. Looks for another way when somebody has stepped into this one.</summary>
    private bool IsFree(TacticsSoldier soldier, TacticsWalk walk, TacticsFoothold next)
    {
        var body = TacticsBoard.Body(next, soldier.Bearing.Height);
        if (play.Board.ShutGateAt(body) is { } gate)
        {
            if (gate.IsLocked && !HasKey(soldier, gate))
            {
                soldier.IsMoving = false;
                soldier.Task = null;
                play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.Locked));
                return false;
            }
            (gate.IsLocked, gate.IsOpen) = (false, true);
            play.Tell(new TacticsGateMoved(gate.Slot, true));
        }
        if (!play.Soldiers.Any(other => IsInWay(soldier, other) && other.Body.Touches(body))) return true;
        soldier.IsMoving = false;
        Send(soldier, walk.Target, NearUnits, walk.Runs, walk.After);
        return false;
    }

    /// <summary>Moves somebody the way the player leads them. Along a wall they slide.</summary>
    internal void Steer(TacticsSoldier soldier, TacticsSteer steer, float seconds)
    {
        soldier.Ahead = steer.Ahead;
        var metres = soldier.MetresPerSecond(steer.Runs && soldier.Stance == TacticsStance.Stand);
        var step = steer.Way * (metres * seconds / TacticsPoint.Metres);
        soldier.IsMoving = step.Flat > 0 && soldier.CanWalk && play.Turns.CanGo(soldier, step.Flat, steer.Runs) && (TryStep(soldier, step) || TryStep(soldier, step with { Z = 0 }) || TryStep(soldier, step with { X = 0 }));
    }

    private bool TryStep(TacticsSoldier soldier, TacticsSpot step)
    {
        if (step.Flat == 0) return false;
        var to = soldier.Spot + step;
        var (x, z) = ((int)MathF.Round(to.X), (int)MathF.Round(to.Z));
        var foothold = soldier.Foothold;
        if (x != foothold.X || z != foothold.Z)
        {
            if (!play.Board.TryStand(x, z, foothold.Y, soldier.Bearing.Height, out foothold)) return false;
            var body = TacticsBoard.Body(foothold, soldier.Bearing.Height);
            if (play.Board.ShutGateAt(body) is not null || play.Soldiers.Any(other => IsInWay(soldier, other) && other.Body.Touches(body))) return false;
        }
        play.Turns.Go(soldier, step.Flat, soldier.Task is TacticsSteer { Runs: true });
        (soldier.Foothold, soldier.Spot) = (foothold, new(to.X, foothold.Y, to.Z));
        return true;
    }

    /// <summary>Takes somebody up or down the ladder beside them. Says no when there is none.</summary>
    internal bool Climb(TacticsSoldier soldier)
    {
        const int Beside = 3;
        var climb = play.Ways.Climbs.Where(climb => climb.From.Spot is var foot && Math.Abs(foot.Y - soldier.Foothold.Y) <= TacticsBoard.Step && (foot - soldier.Spot).Flat <= Beside).MinBy(climb => (climb.From.Spot - soldier.Spot).Flat);
        return climb is not null && Send(soldier, climb.To.Spot, nearEnough: 1, runs: false);
    }

    internal void Follow(TacticsSoldier soldier, TacticsFollow follow)
    {
        if (play.Soldier(follow.Leader) is not { IsHere: true } leader)
        {
            soldier.Task = null;
            return;
        }
        if (soldier.Spot.MetresTo(leader.Spot) <= FollowMetres || !play.Turns.CanGo(soldier, NearUnits, runs: true)) return;
        var runs = leader.Task is TacticsWalk { Runs: true };
        if (!runs) soldier.Stance = leader.Stance;
        if (!Send(soldier, leader.Spot, NearUnits, runs, follow)) soldier.Task = follow;
        else if (soldier.Task is TacticsWalk walk) Shorten(walk);
    }

    /// <summary>Lets a follower stop a little before the one they follow.</summary>
    private static void Shorten(TacticsWalk walk)
    {
        var steps = walk.Way.ToList();
        var target = walk.Target;
        var kept = steps.TakeWhile(step => (step.Spot - target).Length > NearUnits).ToList();
        walk.Way.Clear();
        kept.ForEach(walk.Way.Enqueue);
    }
}
