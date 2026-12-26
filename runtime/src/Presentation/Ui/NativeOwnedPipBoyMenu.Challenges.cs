using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed partial class NativeOwnedPipBoyMenu
{
    internal Func<IReadOnlyList<FalloutChallengeRow>>? ChallengeRows { get; init; }
    private bool _challenges;
    private FalloutChallengeKind _challengeKind;
    private FalloutFormKey? _challenge;

    // The newer game keeps the challenges on the page of the notes, behind a button.
    private void BuildMisc()
    {
        if (_records.IsStandaloneFallout3)
        {
            BuildNotes();
            return;
        }
        Bind("MM_ButtonY", "visible", 1);
        var label = Setting(_challenges ? "sMiscTabText" : "sChallengeToggle");
        Text("MM_ButtonY", label);
        Target(Tile("MM_ButtonY"), label, () =>
        {
            _challenges = !_challenges;
            _offset = 0;
            _textOffset = 0;
            Refresh();
        });
        if (_challenges) BuildChallenges();
        else
        {
            Hide("MM_ChallengeList", "MM_Headline_ChallengeType");
            BuildNotes();
        }
    }

    private void BuildChallenges()
    {
        Hide("MM_LocalMap_ClipWindow", "MM_RadioStationList", "MM_WaveformRect", "MM_TextScrollbar", "MM_NotesList");
        var rows = (ChallengeRows ?? throw new NotSupportedException("The challenge page has no owner."))().Where(row => row.Kind == _challengeKind).ToArray();
        Bind("MM_ChallengeList", "visible", 1);
        Bind("MM_Headline_ChallengeType", "visible", 1);
        Text("MM_Headline_ChallengeType", Setting(_challengeKind switch
        { FalloutChallengeKind.Damage => "sChallengeDamage", FalloutChallengeKind.Kill => "sChallengeKill", _ => "sChallengeOther" }));
        Bind("MM_ButtonX", "visible", 1);
        Text("MM_ButtonX", Setting("sNextChallenge"));
        Target(Tile("MM_ButtonX"), Setting("sNextChallenge"), () =>
        {
            _challengeKind = (FalloutChallengeKind)(((int)_challengeKind + 1) % 3);
            _offset = 0;
            _textOffset = 0;
            Refresh();
        });
        var chosen = rows.FirstOrDefault(row => row.Form == _challenge) ?? rows.FirstOrDefault();
        _challenge = chosen?.Form;
        var tiles = ListRows(Tile("MM_ChallengeList"), "MM_ListMarkerTemplate",
            [.. rows.Select(row => (row.Name, (Action)(() =>
            {
                _challenge = row.Form;
                _textOffset = 0;
                Refresh();
            }), row == chosen))]);
        for (var index = 0; index < tiles.Count; index++) _tiles.Bind(tiles[index], "_TextAlpha", rows[index + _offset] is { Done: true, Again: false } ? 128 : 255);
        Bind("MM_DataRect", "visible", 1);
        Bind("MM_DataRect", "_ItemType", 1);
        Text("MM_DataText", chosen is null ? "" : $"{chosen.Description}\n\n{chosen.Along}{(chosen.Done ? $"\n{Setting("sChallengeComplete")}" : "")}");
    }
}
