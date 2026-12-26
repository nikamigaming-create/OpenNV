namespace OpenNV.Runtime.Campaigns.Tactics.Play;

internal enum TacticsMovement { Stay, Waypoints, RandomWaypoints, Follow, Flee }

/// <summary>What all people of one computer player have been told to do while they do not fight.</summary>
internal sealed class TacticsCommand
{
    // The game says that people run rather than walk above this.
    private const int Hurry = 8;

    internal TacticsMovement Movement { get; set; }
    /// <summary>The tag of the waypoints, or of whom to follow.</summary>
    internal string Target { get; set; } = "";
    internal string Retreat { get; set; } = "";
    /// <summary>These three go from nothing to ten.</summary>
    internal int MovePriority { get; set; }
    internal int Aggression { get; set; }
    internal int Communication { get; set; }
    /// <summary>Whom they are after, whatever they think of them otherwise.</summary>
    internal TacticsVictim? Victim { get; set; }

    internal bool Runs => MovePriority > Hurry;

    internal TacticsSavedCommand Save(int player) => new(player, Movement, Target, Retreat, MovePriority, Aggression, Communication, Victim);

    internal static TacticsCommand Of(TacticsSavedCommand saved) => new()
    {
        Movement = saved.Movement,
        Target = saved.Target,
        Retreat = saved.Retreat,
        MovePriority = saved.MovePriority,
        Aggression = saved.Aggression,
        Communication = saved.Communication,
        Victim = saved.Victim,
    };
}

/// <summary>Everybody of a player, or everybody with a tag.</summary>
internal sealed record TacticsVictim(int? Player, string Tag)
{
    internal bool Is(TacticsSoldier soldier) => Player is { } player ? soldier.Sheet.Player == player : soldier.Sheet.Tag.Equals(Tag, StringComparison.OrdinalIgnoreCase);
}
