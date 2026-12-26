using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A mission as it was read, from which it can be begun as often as somebody wants.</summary>
/// <param name="Squad">The files of those who come along.</param>
internal sealed record TacticsSetup(string Name, TacticsContent Content, TacticsMissionContent Mission, TacticsVoices Voices, TacticsWorld.Prepared World, IReadOnlyList<string> Squad)
{
    /// <summary>All of this can be done away from the main thread.</summary>
    internal static TacticsSetup Read(TacticsContent content, string name, IReadOnlyList<string> squad)
    {
        var mission = content.Mission(name);
        return new(name, content, mission, content.Voices(mission), TacticsWorld.Prepare(content.Install, mission.File), squad);
    }

    /// <param name="missing">Hears what could not be set up, in words.</param>
    internal TacticsPlay Begin(ulong chance, Action<string> missing)
    {
        // The doors of an earlier try stand as they were left.
        var board = new TacticsBoard(Mission.File.Map, TacticsGate.All(Content.Install, Mission.File.Entities));
        var muster = new TacticsMuster(Mission, board, Content.Item(TacticsMuster.PlainPunch));
        var play = muster.Begin(chance, [.. Squad.Select(Content.Actor)]);
        foreach (var what in muster.Missing) missing(what);
        return play;
    }

    /// <summary>What something or somebody is called, in the language of the installed game.</summary>
    internal string NameOf(string key) => Content.Texts.NameOf(key)?.Name ?? key;

    /// <summary>A text of the mission. What it lacks is shown by its key, so that it can be found.</summary>
    internal string TextOf(string key) => Voices.Texts[key] ?? key;
}
