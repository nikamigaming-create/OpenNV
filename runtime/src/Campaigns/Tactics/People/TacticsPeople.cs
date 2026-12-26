using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.People;

/// <summary>Everybody in a mission.</summary>
internal sealed partial class TacticsPeople : Node3D
{
    // Nobody can see from farther away whether somebody breathes.
    private const float SeenBreathing = 45;
    private const double SecondsBetweenLooks = .25;

    private readonly Dictionary<int, TacticsPerson> _people = [];
    private readonly HashSet<int> _seen = [];
    private TacticsPlay _play = null!;
    private double _nextLook;

    /// <summary>Whether the squad's view is all there is to see, as it is from above.</summary>
    internal bool OnlySeen { get; set; }

    /// <summary>Whose eyes the player looks through. They do not see their own body.</summary>
    internal int? Within { get; set; }

    internal void Add(TacticsSoldier soldier, TacticsBody body)
    {
        _people[soldier.Slot] = new(body, soldier);
        AddChild(body);
    }

    /// <summary>Shows another play of the same mission, which has the same people.</summary>
    internal void Take(TacticsPlay play)
    {
        _play = play;
        _seen.Clear();
        _nextLook = 0;
        foreach (var soldier in play.Soldiers) _people[soldier.Slot] = new(_people[soldier.Slot].Body, soldier);
    }

    internal bool IsShown(TacticsSoldier soldier) => !soldier.IsAway && (!OnlySeen || soldier.IsDead || soldier.Sheet.Player == TacticsPlay.Human || _seen.Contains(soldier.Slot));

    /// <summary>The place of somebody as they are shown, on the ground.</summary>
    internal Vector3 PlaceOf(TacticsSoldier soldier) => _people[soldier.Slot].Body.Position;

    internal void Advance(double delta, Camera3D camera)
    {
        if (OnlySeen) Look();
        foreach (var person in _people.Values)
        {
            person.Body.Visible = person.Soldier.Slot != Within && IsShown(person.Soldier);
            var place = person.Body.Position;
            var near = person.Body.Visible && camera.GlobalPosition.DistanceSquaredTo(place) < SeenBreathing * SeenBreathing && camera.IsPositionInFrustum(place + Vector3.Up);
            person.Show(delta, _play.Between, near);
        }
    }

    internal void Hear(TacticsHappening happening)
    {
        switch (happening)
        {
            case TacticsAttacked attack:
                _people[attack.Attacker].Begin(TacticsAct.Attack, attack.Mode);
                if (attack.Harm > 0) _people[attack.Target].Begin(TacticsAct.Hit);
                break;
            case TacticsBlasted { Harm: > 0 } blast: _people[blast.Target].Begin(TacticsAct.Hit); break;
            case TacticsDied died: _people[died.Soldier].Begin(TacticsAct.Fall); break;
            case TacticsReloaded reloaded: _people[reloaded.Soldier].Begin(TacticsAct.Reload); break;
            case TacticsSearched searched: _people[searched.Soldier].Begin(TacticsAct.Reach); break;
            case TacticsSkillUsed used: _people[used.Soldier].Begin(TacticsAct.Reach); break;
        }
    }

    private void Look()
    {
        if (_play.Seconds < _nextLook) return;
        _nextLook = _play.Seconds + SecondsBetweenLooks;
        _seen.Clear();
        var squad = _play.Squad.Where(soldier => soldier.IsHere).ToArray();
        foreach (var other in _play.Soldiers)
            if (other.IsHere && other.Sheet.Player != TacticsPlay.Human && squad.Any(soldier => _play.Sight.Sees(soldier, other))) _seen.Add(other.Slot);
    }
}
