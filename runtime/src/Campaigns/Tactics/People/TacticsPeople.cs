using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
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

    internal void Add(TacticsSoldier soldier, ITacticsBody body, string? worn)
    {
        AddChild(body.Node);
        _people[soldier.Slot] = new(body, soldier, worn);
    }

    /// <summary>Somebody comes over from where they were, in the body they have.</summary>
    /// <param name="now">What they are here.</param>
    internal void Welcome(TacticsSoldier before, TacticsPeople from, TacticsSoldier now)
    {
        if (!from._people.Remove(before.Slot, out var person)) throw new InvalidOperationException($"{before.Sheet.Name} has no body to come over in.");
        from.RemoveChild(person.Body.Node);
        Add(now, person.Body, person.Worn);
    }

    /// <summary>All the bodies, for whoever clears them away.</summary>
    internal IEnumerable<Node3D> Bodies => _people.Values.Select(person => person.Body.Node);

    /// <summary>Lets everybody move for the first time, in steps. That takes long, so it is done before anybody sees them.</summary>
    internal IEnumerable<Action> Rouse() => _people.Values.Select(person => (Action)(() => person.Show(0, 0, isSeen: true)));

    /// <summary>Shows another play of the same mission, which has the same people.</summary>
    internal void Take(TacticsPlay play)
    {
        _play = play;
        _seen.Clear();
        _nextLook = 0;
        foreach (var soldier in play.Soldiers) _people[soldier.Slot] = new(_people[soldier.Slot].Body, soldier, _people[soldier.Slot].Worn);
    }

    internal ITacticsBody? Speaker(int slot) =>
        _people.TryGetValue(slot, out var person) && !person.Soldier.IsDead && !person.Soldier.IsAway ? person.Body : null;

    internal bool IsShown(TacticsSoldier soldier) => !soldier.IsAway && (!OnlySeen || soldier.IsDead || soldier.Sheet.Player == TacticsPlay.Human || _seen.Contains(soldier.Slot));

    /// <summary>The place of somebody as they are shown, on the ground.</summary>
    /// <summary>Says where the ground really lies under a place of the mission, for that counts only in steps.</summary>
    internal Func<Vector3, Vector3> Ground { get; set; } = place => place;

    internal Vector3 PlaceOf(TacticsSoldier soldier) => _people[soldier.Slot].Body.Node.Position;

    /// <param name="cut">The height above which everything is left out.</param>
    internal void Advance(double delta, Camera3D camera, float? cut)
    {
        if (OnlySeen) Look();
        foreach (var person in _people.Values)
        {
            var node = person.Body.Node;
            var place = node.Position;
            node.Visible = person.Soldier.Slot != Within && IsShown(person.Soldier) && place.Y < (cut ?? float.PositiveInfinity);
            var near = node.Visible && camera.GlobalPosition.DistanceSquaredTo(ToGlobal(place)) < SeenBreathing * SeenBreathing && camera.IsPositionInFrustum(ToGlobal(place) + Vector3.Up);
            person.Show(delta, _play.Between, near);
            node.Position = Ground(node.Position);
        }
    }

    internal void Hear(TacticsHappening happening)
    {
        switch (happening)
        {
            case TacticsAttacked attack:
                _people[attack.Attacker].Attack(attack.Mode, attack.Weapon.Family);
                if (attack.Harm > 0) _people[attack.Target].Suffer(attack.Weapon.Harm, attack.Critical);
                break;
            case TacticsBlasted { Harm: > 0 } blast: _people[blast.Target].Suffer(TacticsHarm.Explode, critical: true); break;
            case TacticsDied died: _people[died.Soldier].Die(); break;
            case TacticsReloaded reloaded: _people[reloaded.Soldier].Do(TacticsDeed.Reload); break;
            case TacticsSearched searched: _people[searched.Soldier].Do(TacticsDeed.PickUp); break;
            case TacticsSkillUsed used: _people[used.Soldier].Do(TacticsDeed.Use); break;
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
