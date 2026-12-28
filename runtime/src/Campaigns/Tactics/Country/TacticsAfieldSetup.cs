using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Screens;

namespace OpenNV.Runtime.Campaigns.Tactics.Country;

/// <summary>The open land between the missions, where nobody has anything to do but to walk on.</summary>
internal sealed record TacticsAfieldSetup(TacticsCountryside Land, TacticsContent Content, TacticsMissionContent Mission, TacticsVoices Voices, TacticsChart Chart, IReadOnlyList<TacticsTraveller> Squad)
    : TacticsSetup(Land.Stretch.Name, Content, Mission, Voices, Chart, Squad)
{
    /// <summary>This can be done away from the main thread.</summary>
    internal static TacticsAfieldSetup Read(TacticsContent content, TacticsCountryside land)
    {
        var nowhere = TacticsMissionContent.Read(TacticsAfield.Nowhere, land.Stretch.Name);
        return new(land, content, nowhere, content.Voices(nowhere), TacticsChart.Of(land), []);
    }

    /// <summary>Whoever does not come from anywhere begins at a road, as when a test puts somebody here.</summary>
    internal override TacticsPlay Begin(ulong chance, Action<string> missing) =>
        TacticsAfield.Begin(Land.Board(), Squad, Arrivals.Count > 0 ? Arrivals : [new(Land.Start, new(0, 0, 1), TacticsStance.Stand)], chance);
}
