namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Something somebody has been told to do and is busy with.</summary>
internal abstract record TacticsTask;

/// <summary>Goes along these footholds, and then does what comes after.</summary>
/// <param name="Way">What is left of the way.</param>
/// <param name="Target">Where the way was meant to lead, by which it is looked for again when somebody steps into it.</param>
internal sealed record TacticsWalk(Queue<TacticsFoothold> Way, TacticsSpot Target, bool Runs, TacticsTask? After = null) : TacticsTask
{
    /// <summary>Whether nobody ordered it. Then something better may come up on the way.</summary>
    internal bool IsOwnIdea { get; init; }
}

/// <summary>Attacks somebody, again and again when it is a sentry's own idea.</summary>
internal sealed record TacticsAttack(int Target, TacticsBodyPart Part, bool Repeats) : TacticsTask;

/// <summary>Opens or shuts a door, with a key when it is locked and they have one.</summary>
internal sealed record TacticsUseGate(int Gate) : TacticsTask;

/// <summary>Looks into a chest or a dead body, or takes up a thing.</summary>
internal sealed record TacticsSearch(int Slot) : TacticsTask;

/// <summary>Uses a skill on somebody or something.</summary>
internal sealed record TacticsUseSkill(TacticsSkill Skill, int Slot) : TacticsTask;

/// <summary>Speaks to somebody.</summary>
internal sealed record TacticsTalk(int Slot) : TacticsTask;

/// <summary>Stays near somebody.</summary>
internal sealed record TacticsFollow(int Leader) : TacticsTask;

/// <summary>Throws a switch.</summary>
internal sealed record TacticsThrowSwitch(int Slot) : TacticsTask;
