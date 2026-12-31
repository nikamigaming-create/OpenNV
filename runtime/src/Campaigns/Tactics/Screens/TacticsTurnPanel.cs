using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The panel over the right end of the bar while a fight goes on by turns.</summary>
internal sealed partial class TacticsTurnPanel : Control
{
    private readonly TacticsPieces _pieces;
    private readonly TextureRect _ours, _theirs;
    private readonly TacticsLine _title;

    internal TacticsTurnPanel(TacticsPieces pieces, Action<string> perform)
    {
        (_pieces, Position, Size, MouseFilter) = (pieces, new(793, -52), new(119, 52), MouseFilterEnum.Ignore);
        (_ours, _theirs) = (pieces.Picture("back/end_turn", 0, 0), pieces.Picture("back/other_turn", 0, 0));
        var (end, turn, fight) = (pieces.Text("misc_end"), pieces.Text("misc_turn"), pieces.Text("misc_scombat"));
        _ours.AddChild(Key(39, end, turn, "end_turn", () => perform("squadEndTurn")));
        _ours.AddChild(Key(77, end, fight, "end_combat", () => perform("toggleTurnBased")));
        _title = new(pieces.Art.Type(TacticsFace.Lite), new(5, 4, 110, 11), TacticsInks.Name, HorizontalAlignment.Center);
        foreach (var part in new Control[] { _ours, _theirs, _title }) AddChild(part);
    }

    private TacticsButton Key(float left, string above, string below, string help, Action pressed)
    {
        var type = _pieces.Art.Type(TacticsFace.Lite);
        var key = _pieces.Button("endtrn", left, 21, "InGame", pressed, new TacticsLabel(type, above, new(17, 1), TacticsInks.Name, Centred: true), new TacticsLabel(type, below, new(17, 11), TacticsInks.Name, Centred: true));
        key.Help = _pieces.Help(help);
        return key;
    }

    internal void Advance(TacticsTurns turns)
    {
        Visible = turns.IsOn;
        if (!Visible) return;
        (_ours.Visible, _theirs.Visible) = (turns.IsPlayers, !turns.IsPlayers);
        _title.Text = turns.IsPlayers ? _pieces.Text("misc_yourturn") : _pieces.Text("misc_computer");
    }
}
