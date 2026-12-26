using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Who is whose enemy. Teams begin with the feelings the mission gives them, and triggers and attacks change them.</summary>
internal sealed class TacticsFeelings
{
    private readonly int[] _teams;
    private readonly int[,] _feelings = new int[TacticsTeam.Most, TacticsTeam.Most];
    private readonly Dictionary<string, int> _byName = new(StringComparer.OrdinalIgnoreCase);
    // Whom one player has attacked although their team is no enemy.
    private readonly HashSet<(int Player, int Other)> _grudges = [];

    internal TacticsFeelings(TacticsMission mission)
    {
        _teams = mission.Players.Select(player => player.Team).ToArray();
        foreach (var team in mission.Teams) _byName[team.Name] = team.Number;
        for (var team = 0; team < TacticsTeam.Most; team++)
            for (var other = 0; other < TacticsTeam.Most; other++) _feelings[team, other] = mission.Alliances[team, other];
    }

    internal int TeamOf(int player) => player < _teams.Length ? _teams[player] : 0;

    internal bool IsTeam(int player, string name) => _byName.TryGetValue(name, out var team) && TeamOf(player) == team;

    internal int Of(int player, int other) => _feelings[TeamOf(player), TeamOf(other)];

    internal bool Hates(int player, int other) => _grudges.Contains((player, other)) || Of(player, other) < 0;

    internal void Remember(int player, int attacker) => _grudges.Add((player, attacker));

    internal TacticsSavedFeelings Save() => new(_teams, [.. _feelings.Cast<int>()], [.. _grudges.Select(grudge => new[] { grudge.Player, grudge.Other })]);

    internal void Restore(TacticsSavedFeelings saved)
    {
        saved.Teams.ToArray().CopyTo(_teams, 0);
        for (var number = 0; number < saved.Between.Count; number++) _feelings[number / TacticsTeam.Most, number % TacticsTeam.Most] = saved.Between[number];
        _grudges.Clear();
        _grudges.UnionWith(saved.Grudges.Select(grudge => (grudge[0], grudge[1])));
    }

    /// <summary>Says no when the mission has no such team.</summary>
    internal bool Set(string team, string towards, int feeling)
    {
        if (!_byName.TryGetValue(team, out var one) || !_byName.TryGetValue(towards, out var other)) return false;
        _feelings[one, other] = feeling;
        return true;
    }

    internal bool Move(int player, string team)
    {
        if (player >= _teams.Length || !_byName.TryGetValue(team, out var number)) return false;
        _teams[player] = number;
        return true;
    }
}
