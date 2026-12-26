using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>
/// Something that happens when a trigger goes off. Where a value is missing, the editor's first choice was left standing.
/// </summary>
internal abstract record TacticsAction
{
    /// <summary>The next action waits until this one is over.</summary>
    internal bool Blocks { get; init; }

    /// <summary>The values that are written for it and that nobody reads yet.</summary>
    internal IReadOnlyList<string> NotUnderstood { get; init; } = [];

    internal static TacticsAction Read(TacticsStep step)
    {
        var form = new TacticsForm(step.Fields);
        var blocks = form.Switch("blocking") ?? false;
        var action = ReadStory(step.Name, form) ?? ReadPeople(step.Name, form) ?? ReadWorld(step.Name, form) ?? new Unknown(step.Name);
        return action with { Blocks = blocks, NotUnderstood = form.NotUnderstood() };
    }

    private static TacticsAction? ReadStory(string name, TacticsForm form) => name switch
    {
        "Add Objective" => new AddObjective(form.Text("Add Objective"), form.Switch("with popup box")),
        "Complete Objective" => new CompleteObjective(form.Text("Complete Objective")),
        "Add text to Debrief text list" => new AddToDebriefing(form.Text("Keyname"), form.Whole("Position")),
        "Display Debrief window and text" => new ShowDebriefing(),
        "Display World Text" => new ShowText(form.Text("Text Label")),
        "Set Death Text" => new SetDeathText(form.Text("Set Death Text to")),
        "End Mission" => new EndMission(form.Text("Exit to")),
        "Goto Mission" => new GoToMission(form.Text("mission key")),
        "Mission Complete" => new CompleteMission(form.Text("Complete Mission")),
        "Open Mission" => new OpenMission(form.Text("Open Mission")),
        "Set Mission State" => new SetMissionState(form.Text("Set Mission"), form.Text("State")),
        "Set Random Encounter Enable" => new EnableForce(form.Text("Set Random Encounter"), form.Switch("Enabled to")),
        "Add items to QuarterMaster list" => new AddSupplies(form.Text("Tagname")),
        "Modify RecruitPool list" => new AddOffers(form.Text("Tagname")),
        "Play Bink Movie" => new PlayFilm(ReadFiles(form.Text("Bink File")), form.Text("Archive Title Key")),
        "Set Variable" => new SetVariable(form.Switch("Campaign") ?? false, form.Text("Variable"), form.Text("Value")),
        "Set Timer" => new SetTimer(form.Text("to Timer"), form.TimeChange(""), form.Switch("Decending")),
        "Stop Timer" => new StopTimer(form.Text("Timer"), form.Switch("Stop")),
        "Show Timer" => new ShowTimer(form.Text("Timer"), form.Switch("Show")),
        "Wait" => new Wait(form.Whole("Duration (secs)"), form.Number("Expire")),
        "MP - Team Meeting Condition Wins" => new BestTeamWins(form.Quantity("Team has point limit of"), AtTheEnd: false),
        "MP - Team with The Most Wins" => new BestTeamWins(form.Quantity("Team with the Most"), AtTheEnd: true),
        "MP - Team Victory" => new TeamWins(form.Text("Winning Team")),
        _ => null,
    };

    private static TacticsAction? ReadPeople(string name, TacticsForm form) => name switch
    {
        "Add Experience" => new AddExperience(form.Text("Set Unit"), null, form.Whole("XP amount")),
        "Add Experience To Player" => new AddExperience(null, form.Side("Player"), form.Whole("XP amount")),
        "Add Reputation" => new AddReputation(form.Whole("Reputation Amount")),
        "Brain Extraction" => new TakeBrain(),
        "Change Player" => new ChangePlayer(form.Text("Change Unit"), form.Side("to Player")),
        "Change Team" => new ChangeTeam(form.Side("Player"), form.Text("Team")),
        "Force Speech" => new Say(form.Text("Unit"), form.Text("will use speech node")),
        "Set Click Speech" => new SetSpeech(form.Text("Set Click Speech for Unit"), form.Text("to"), InPassing: false),
        "Set Random Speech" => new SetSpeech(form.Text("Set Random Speech for Unit"), form.Text("to"), InPassing: true),
        "Give Item from NPC to Human" => new GiveItem(form.Text("Unit"), form.Text("Item")),
        "Kill Entity" => new Kill(form.Text("Set Unit"), form.Text("Death Type")),
        "Player Move State - Deactivate" => new Deactivate(form.Side("Player")),
        "Player Move State - Stationary" => new StandStill(form.Side("Player"), form.Text("At")),
        "Player Move State - WayPoint" => new FollowWaypoints(form.Side("Player"), form.Text("First Point")),
        "Player Priority - Aggression" => new SetPriority(form.Side("Player"), TacticsPriority.Aggression, form.Whole("Level (0-10)")),
        "Player Priority - Mobility" => new SetPriority(form.Side("Player"), TacticsPriority.Mobility, form.Whole("Level (0-10)")),
        "Player Priority - Move State" => new SetPriority(form.Side("Player"), TacticsPriority.Movement, form.Whole("level (0-10)")),
        "Player Priority - Kill Player" => new SetVictim(form.Side("Player"), form.Side("Kill Player") ?? form.Side("to Kill Player"), null, form.Whole("With Urgency (0-10)")),
        "Player Priority - Kill Unit" => new SetVictim(form.Side("Player"), null, form.Text("to Kill Unit") ?? form.Text("Kill Unit"), form.Whole("With Urgency (0-10)")),
        "Set Team Alignment Matrix" => new SetFeeling(form.Text("Change"), form.Text("Alignment towards"), form.Whole("to (-10enemy..0neutral..10friend)")),
        _ => null,
    };

    private static TacticsAction? ReadWorld(string name, TacticsForm form) => name switch
    {
        "Center View" => new CenterView(form.Side("Player"), form.Text("on Unit")),
        "Jam/Unjam Minimap" => new JamMap(form.Switch("Jam State")),
        "Lock/Unlock Door" => new LockDoor(form.Text("Door"), form.Switch("LockState")),
        "Play Wav" => new PlaySound(form.Text("Filename"), form.Text("Set Unit")),
        "Set object script state" => new SetThing(form.Text("Set Unit"), form.Switch("Object State")),
        "Toggle Exit Grids" => new OpenExits(form.Switch("Exit Grids On")),
        "Zone of death" => new KillInZone(form.Text("Location"), form.Text("Death Type"), form.Switch("Outside location")),
        _ => null,
    };

    private static string[] ReadFiles(string? files) => files?.Replace('\\', '/').Split(';') ?? [];

    internal sealed record AddObjective(string? Text, bool? WithWindow) : TacticsAction;
    internal sealed record CompleteObjective(string? Text) : TacticsAction;
    internal sealed record AddToDebriefing(string? Text, int? Position) : TacticsAction;
    internal sealed record ShowDebriefing : TacticsAction;
    internal sealed record ShowText(string? Text) : TacticsAction;
    internal sealed record SetDeathText(string? Text) : TacticsAction;

    /// <param name="To">World Map, Win Screen, Fail Screen or Death Screen.</param>
    internal sealed record EndMission(string? To) : TacticsAction;

    internal sealed record GoToMission(string? Mission) : TacticsAction;
    internal sealed record CompleteMission(string? Mission) : TacticsAction;

    /// <summary>Shows a mission on the world map.</summary>
    internal sealed record OpenMission(string? Mission) : TacticsAction;

    internal sealed record SetMissionState(string? Mission, string? State) : TacticsAction;
    internal sealed record EnableForce(string? Force, bool? Enabled) : TacticsAction;

    /// <summary>The quartermaster gets everything of this tag, and in <see cref="AddOffers"/> the recruiter everybody.</summary>
    internal sealed record AddSupplies(string? Tag) : TacticsAction;
    internal sealed record AddOffers(string? Tag) : TacticsAction;

    /// <summary>One film after another.</summary>
    internal sealed record PlayFilm(IReadOnlyList<string> Files, string? Title) : TacticsAction;
    internal sealed record SetVariable(bool InCampaign, string? Variable, string? Value) : TacticsAction;

    /// <param name="Down">It runs towards zero.</param>
    internal sealed record SetTimer(string? Timer, TacticsTimeChange? Change, bool? Down) : TacticsAction;

    internal sealed record StopTimer(string? Timer, bool? Stop) : TacticsAction;
    internal sealed record ShowTimer(string? Timer, bool? Show) : TacticsAction;

    /// <param name="Left">What is left of the wait in a running game.</param>
    internal sealed record Wait(int? Seconds, float? Left) : TacticsAction;

    /// <param name="AtTheEnd">The team with the most of it wins, and not the first to reach the number.</param>
    internal sealed record BestTeamWins(TacticsQuantity? Of, bool AtTheEnd) : TacticsAction;

    internal sealed record TeamWins(string? Team) : TacticsAction;

    /// <summary>For everybody with the tag or for a whole side.</summary>
    internal sealed record AddExperience(string? Tag, TacticsSideOf? Player, int? Points) : TacticsAction;

    internal sealed record AddReputation(int? Points) : TacticsAction;
    internal sealed record TakeBrain : TacticsAction;
    internal sealed record ChangePlayer(string? Tag, TacticsSideOf? To) : TacticsAction;
    internal sealed record ChangeTeam(TacticsSideOf? Player, string? Team) : TacticsAction;
    internal sealed record Say(string? Tag, string? Speech) : TacticsAction;

    /// <param name="Speech">Nothing makes them silent.</param>
    internal sealed record SetSpeech(string? Tag, string? Speech, bool InPassing) : TacticsAction;

    internal sealed record GiveItem(string? From, string? ItemTag) : TacticsAction;
    internal sealed record Kill(string? Tag, string? Death) : TacticsAction;

    /// <summary>They are taken out of the mission.</summary>
    internal sealed record Deactivate(TacticsSideOf? Player) : TacticsAction;

    internal sealed record StandStill(TacticsSideOf? Player, string? Zone) : TacticsAction;
    internal sealed record FollowWaypoints(TacticsSideOf? Player, string? First) : TacticsAction;
    internal sealed record SetPriority(TacticsSideOf? Player, TacticsPriority Priority, int? Level) : TacticsAction;
    internal sealed record SetVictim(TacticsSideOf? Player, TacticsSideOf? Victim, string? VictimTag, int? Urgency) : TacticsAction;

    /// <summary>What one team thinks of another. The other goes on thinking what it did.</summary>
    internal sealed record SetFeeling(string? Team, string? Towards, int? Feeling) : TacticsAction;

    internal sealed record CenterView(TacticsSideOf? Player, string? Tag) : TacticsAction;
    internal sealed record JamMap(bool? Jammed) : TacticsAction;
    internal sealed record LockDoor(string? Tag, bool? Locked) : TacticsAction;
    internal sealed record PlaySound(string? File, string? AtTag) : TacticsAction;
    internal sealed record SetThing(string? Tag, bool? On) : TacticsAction;
    internal sealed record OpenExits(bool? Open) : TacticsAction;
    internal sealed record KillInZone(string? Zone, string? Death, bool? Outside) : TacticsAction;
    internal sealed record Unknown(string Name) : TacticsAction;
}

/// <summary>What a side can be more or less eager to do.</summary>
internal enum TacticsPriority
{
    Aggression,
    Mobility,
    Movement,
}
