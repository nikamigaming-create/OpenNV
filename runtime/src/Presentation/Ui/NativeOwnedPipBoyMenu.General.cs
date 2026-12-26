using System.Globalization;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed partial class NativeOwnedPipBoyMenu
{
    internal Func<IReadOnlyList<(string Name, int? Count)>>? DeedCounts { get; init; }
    internal Func<FalloutKarmaTitle>? KarmaTitle { get; init; }
    internal Func<IReadOnlyList<FalloutStanding>>? Standings { get; init; }
    private bool _standings;
    private FalloutFormKey? _people;

    /// <summary>All that the player has done, and what the world makes of it.</summary>
    private void BuildGeneral()
    {
        Hide("stats_skills_container", "stats_perks_container", "stats_icon_separator", "stats_description_rect");
        if (!_records.IsStandaloneFallout3)
        {
            Bind("stats_genrep_container", "user0", _standings ? 1 : 0);
            var label = Setting(_standings ? "sStatsGeneral" : "sReputationButton");
            Text("stats_genrep_button", label);
            Target(Tile("stats_genrep_button"), label, () =>
            {
                _standings = !_standings;
                _offset = 0;
                Refresh();
            });
            if (_standings)
            {
                BuildStandings();
                return;
            }
        }
        var counts = (DeedCounts ?? throw new NotSupportedException("The general page has no owner of what is counted."))();
        var rows = ListRows(Tile("stats_general_container"), "stats_list_template", [.. counts.Select(row => (row.Name, (Action)(() => { }), false))]);
        for (var index = 0; index < rows.Count; index++)
        {
            var count = counts[index + _offset].Count;
            _tiles.Bind(rows[index], "user1", count ?? 0);
            _tiles.BindText(rows[index], "user1", count?.ToString(CultureInfo.InvariantCulture) ?? "--");
        }
        var karma = (KarmaTitle ?? throw new NotSupportedException("The general page has no owner of the player's karma."))();
        Text("stats_karma_alignment", karma.Alignment);
        Text("stats_karma_title", karma.Title);
        _tiles.SetFilename(Tile("stats_karma_image"), karma.Picture);
    }

    private void BuildStandings()
    {
        var standings = (Standings ?? throw new NotSupportedException("The reputation page has no owner."))();
        var chosen = standings.FirstOrDefault(standing => standing.People == _people) ?? standings.FirstOrDefault();
        _people = chosen?.People;
        ListRows(Tile("stats_reputation_container"), "stats_list_template",
            [.. standings.Select(standing => (standing.Name, (Action)(() =>
            {
                _people = standing.People;
                Refresh();
            }), standing == chosen))]);
        if (chosen is null)
        {
            Hide("stats_reptitle_rect");
            return;
        }
        if (chosen.Picture is { } picture) _tiles.SetFilename(Tile("stats_reputation_image"), picture); else Hide("stats_reputation_image");
        Text("stats_reputation_title", chosen.Title);
        Text("stats_reputation_rep_title", chosen.Description);
    }
}
