using System.Text.Json;
using System.Text.Json.Serialization;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>
/// Everything that has changed in a mission since it began. What never changes is read again from the player's own game, so a save holds
/// nothing of it but numbers and names.
/// </summary>
internal sealed record TacticsSave
{
    internal static readonly JsonSerializerOptions Options = new() { UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow, Converters = { new TacticsNumbersWriter() } };

    /// <summary>The file of the mission inside the game.</summary>
    public required string Mission { get; init; }
    /// <summary>Those who came along, as they were when the mission began.</summary>
    public required IReadOnlyList<TacticsTraveller> Squad { get; init; }
    public required ulong Chance { get; init; }
    public required double Seconds { get; init; }
    /// <summary>What has gone by of the next step.</summary>
    public required double Owed { get; init; }
    public required IReadOnlyList<TacticsSavedSoldier> Soldiers { get; init; }
    public required IReadOnlyList<TacticsSavedStore> Stores { get; init; }
    public required IReadOnlyList<TacticsSavedGate> Gates { get; init; }
    /// <summary>The numbers of the switches, lamps and machines that are on.</summary>
    public required IReadOnlyList<int> ThingsOn { get; init; }
    /// <summary>Fixtures destroyed since the mission began. Earlier saves have no damage record.</summary>
    public IReadOnlyList<int> DestroyedFixtures { get; init; } = [];
    /// <summary>What came into the mission after it had begun.</summary>
    public required IReadOnlyDictionary<int, TacticsGearKind> Brought { get; init; }
    public required IReadOnlyList<TacticsSavedCommand> Commands { get; init; }
    public required TacticsSavedFeelings Feelings { get; init; }
    public required TacticsSavedStory Story { get; init; }
    public required IReadOnlyList<TacticsSavedTrigger> Triggers { get; init; }
    /// <summary>The enemies the squad has already been warned of.</summary>
    public required IReadOnlyList<int> Spotted { get; init; }
    public required TacticsSavedChoice Choice { get; init; }
    public required TacticsSavedTurns Turns { get; init; }

    internal byte[] Write() => JsonSerializer.SerializeToUtf8Bytes(this, Options);

    internal static TacticsSave Read(ReadOnlySpan<byte> file) => JsonSerializer.Deserialize<TacticsSave>(file, Options) ?? throw new InvalidDataException("The save is empty.");
}

/// <param name="Slot">The number of the thing. The mission says what it is.</param>
/// <param name="Rounds">What it is loaded with.</param>
internal sealed record TacticsSavedGear(int Slot, int Count, int Left, int Mode, TacticsAmmunition? Rounds);

internal sealed record TacticsSavedSoldier
{
    public required int Slot { get; init; }
    /// <summary>What they can do by now, for those who learn. The mission says it of all others.</summary>
    public required TacticsAttributes? Numbers { get; init; }
    public required TacticsFoothold Foothold { get; init; }
    public required TacticsSpot Spot { get; init; }
    public required TacticsSpot Ahead { get; init; }
    public required TacticsSpot Home { get; init; }
    public required TacticsStance Stance { get; init; }
    public required TacticsSentry Sentry { get; init; }
    public required int LeastChance { get; init; }
    public required bool Sneaking { get; init; }
    public required bool Sleeps { get; init; }
    public required bool IsAway { get; init; }
    public required bool IsMoving { get; init; }
    public required int HitPoints { get; init; }
    public required TacticsInjury Injuries { get; init; }
    public required double? RecoversAt { get; init; }
    public required float ActionPoints { get; init; }
    public required TacticsTask? Task { get; init; }
    public required IReadOnlyList<TacticsSavedGear> Pack { get; init; }
    public required IReadOnlyList<TacticsSavedGear?> Hands { get; init; }
    public required int ActiveHand { get; init; }
    public required TacticsSavedGear? Armour { get; init; }
    public required int Kills { get; init; }
    public required int? Killer { get; init; }
    public required int? LastAttacker { get; init; }
    public required double NextLook { get; init; }
    public required string? SaysInPassing { get; init; }
    public required string? SaysWhenAsked { get; init; }
    public required int? Post { get; init; }
    public required double? PauseEnds { get; init; }
    public required bool WayEnds { get; init; }
}

internal sealed record TacticsSavedStore(int Slot, string Tag, TacticsSpot Spot, bool Lies, bool IsLocked, bool IsOpen, int? Difficulty, IReadOnlyList<TacticsSavedGear> Items);

internal sealed record TacticsSavedGate(int Slot, bool IsOpen, bool IsLocked);

internal sealed record TacticsSavedCommand(int Player, TacticsMovement Movement, string Target, string Retreat, int MovePriority, int Aggression, int Communication, TacticsVictim? Victim);

/// <param name="Teams">The team of each player.</param>
/// <param name="Between">What each team thinks of each other, one row after another.</param>
/// <param name="Grudges">Pairs of players of whom the first cannot stand the second.</param>
internal sealed record TacticsSavedFeelings(IReadOnlyList<int> Teams, IReadOnlyList<int> Between, IReadOnlyList<int[]> Grudges);

internal sealed record TacticsSavedTimer(double Seconds, bool Down, bool Runs, bool Shown);

internal sealed record TacticsSavedObjective(string Text, bool Done);

internal sealed record TacticsSavedStory
{
    public required IReadOnlyDictionary<string, double> Moments { get; init; }
    public required IReadOnlyDictionary<string, string> Variables { get; init; }
    public required IReadOnlyDictionary<string, string> CampaignVariables { get; init; }
    public required IReadOnlyDictionary<string, TacticsSavedTimer> Timers { get; init; }
    public required IReadOnlyList<TacticsSavedObjective> Objectives { get; init; }
    public required IReadOnlyDictionary<int, string> Debriefing { get; init; }
    public required IReadOnlyList<TacticsWindow> Windows { get; init; }
    // Older saves do not have it.
    public IReadOnlyList<TacticsWindow> Said { get; init; } = [];
    public required int LastWindow { get; init; }
    public required IReadOnlyList<TacticsNews> ForCampaign { get; init; }
    public required IReadOnlyList<string> Unsupported { get; init; }
    public required string? DeathText { get; init; }
    public required int Experience { get; init; }
    public required int Unshared { get; init; }
    public required int Reputation { get; init; }
    public required bool ExitsOpen { get; init; }
    public required string? End { get; init; }
}

/// <param name="At">The action it is at, if it is at any.</param>
internal sealed record TacticsSavedTrigger(double NextLook, double LastLook, bool Over, int? At, TacticsPauseOf? Pause);

/// <param name="Order">Who acts together, one after another.</param>
/// <param name="At">Whose turn of those it is.</param>
/// <param name="LastDeeds">When each of them last got on with something, in the seconds of the mission.</param>
internal sealed record TacticsSavedTurns(TacticsFightMode Mode, int Round, int At, bool IsSerious, IReadOnlyList<int[]> Order, IReadOnlyList<int> Fighters, IReadOnlyList<int> Watchers, IReadOnlyDictionary<int, double> LastDeeds);

/// <summary>Whom the player has chosen, and the groups they made.</summary>
internal sealed record TacticsSavedChoice(IReadOnlyList<int> Chosen, IReadOnlyList<int[]?> Groups);
