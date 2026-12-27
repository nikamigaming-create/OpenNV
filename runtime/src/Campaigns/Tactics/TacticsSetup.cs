using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Campaigns.Tactics.Screens;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A mission as it was read, from which it can be begun as often as somebody wants.</summary>
/// <param name="Chart">The small map in the bar.</param>
/// <param name="Squad">Those who come along.</param>
internal sealed record TacticsSetup(string Name, TacticsContent Content, TacticsMissionContent Mission, TacticsVoices Voices, TacticsWorld.Prepared World, TacticsChart Chart, IReadOnlyList<TacticsTraveller> Squad)
{
    internal const string FirstMission = "campaigns/missions/core/mission01.mis";

    /// <summary>Whom somebody takes along who begins the campaign. The game lets one make a character of their own for that, which nobody can here yet.</summary>
    internal static IReadOnlyList<string> CompanionsOf(string mission) => mission == FirstMission ? ["entities/characters/demo/bos_03_smg.ent"] : [];

    /// <summary>All of this can be done away from the main thread.</summary>
    /// <param name="scenery">What the tiles are in three dimensions, or null to show them as they were painted.</param>
    /// <param name="standsInLand">Whether real land lies around it.</param>
    internal static TacticsSetup Read(TacticsContent content, string name, IReadOnlyList<TacticsTraveller> squad, TacticsSceneryTable? scenery, bool standsInLand = false)
    {
        var mission = content.Mission(name);
        return new(name, content, mission, content.Voices(mission), TacticsWorld.Prepare(content.Install, mission.File, scenery, standsInLand), new(mission.File.Map), squad);
    }

    /// <param name="missing">Hears what could not be set up, in words.</param>
    internal TacticsPlay Begin(ulong chance, Action<string> missing)
    {
        // The doors of an earlier try stand as they were left.
        var board = new TacticsBoard(Mission.File.Map, TacticsGate.All(Content.Install, Mission.File.Entities));
        var muster = new TacticsMuster(Mission, board, Content.Item(TacticsMuster.PlainPunch), World.UnderSky);
        var play = muster.Begin(chance, Squad);
        foreach (var what in muster.Missing) missing(what);
        return play;
    }

    /// <summary>What something or somebody is called, in the language of the installed game.</summary>
    internal string NameOf(string key) => Content.Texts.NameOf(key)?.Name ?? key;

    /// <summary>A text of the mission. What it lacks is shown by its key, so that it can be found.</summary>
    internal string TextOf(string key) => Voices.Texts[key] ?? key;

    /// <summary>The sound file with a line of the mission, if anybody recorded it.</summary>
    internal string? VoiceOf(string key) =>
        Voices.Speeches.SelectMany(speech => speech.Lines).Concat(Voices.Reports).Append(Voices.Briefing).FirstOrDefault(line => key.Equals(line?.Key, StringComparison.OrdinalIgnoreCase))?.Voice;
}
