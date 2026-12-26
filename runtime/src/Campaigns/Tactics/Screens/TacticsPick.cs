using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Lets the player pick one of several things that are explained beside the list, such as a perk.</summary>
internal sealed partial class TacticsPick : TacticsPane
{
    private readonly TacticsRows _list;
    private readonly TacticsParchment _parchment;
    private readonly IReadOnlyList<TacticsTopic> _topics;
    private TacticsTopic _chosen;

    /// <param name="cancelled">The player wants none of them.</param>
    internal TacticsPick(TacticsPieces pieces, string title, IReadOnlyList<TacticsTopic> topics, Action<TacticsTopic> picked, Action cancelled) : base(pieces, "back/Perks", 93, 122, cancelled)
    {
        (_topics, _chosen) = (topics, topics[0]);
        Put(new TacticsLine(pieces.Art.Type(TacticsFace.Large), new(33, 14, 250, 28), TacticsInks.Plate, HorizontalAlignment.Center) { Text = title });
        _list = Put(new TacticsRows(pieces, new(38, 46, 245, 132), 10, 0, Choose));
        _parchment = Put(new TacticsParchment(pieces, new(312, 17)));
        Put(pieces.Knob("small", 30, 188, pieces.Text("genericGui_done"), () => picked(_chosen)));
        Put(pieces.Knob("small", 160, 188, pieces.Text("genericGui_cancel"), cancelled));
        Choose(_chosen);
    }

    private void Choose(TacticsTopic topic)
    {
        _chosen = topic;
        _parchment.Explain(topic);
        _list.Show([.. _topics.Select(one => new TacticsRow(one, Pieces.Text(one.File, "name_" + one.Key), IsSpecial: one == topic))]);
    }
}
