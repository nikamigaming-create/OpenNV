namespace OpenNV.Runtime.Campaigns.Tactics.Play;

internal enum TacticsNewsKind { Go, Complete, Open, State, Force, Supplies, Offers }

/// <summary>What a mission changes in the world outside.</summary>
/// <param name="Name">The name of the mission or the force, or the tag of what the quartermaster and the recruiter get.</param>
internal sealed record TacticsNews(TacticsNewsKind Kind, string Name, string Value = "");
