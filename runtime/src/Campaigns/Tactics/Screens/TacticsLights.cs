using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>A row of small green lights, one for every action point. Those that are used up are dark.</summary>
internal sealed partial class TacticsLights(TacticsArt art) : Control, ITacticsExplained
{
    private const float Step = 9, Side = 8;

    private int _lit, _all;

    public string Help { get; init; } = "";

    internal void Show(int lit, int all)
    {
        if (lit == _lit && all == _all) return;
        (_lit, _all, Size) = (lit, all, new(all * Step, Side));
        QueueRedraw();
    }

    public override void _Draw()
    {
        for (var number = 0; number < _all; number++) DrawTexture(art.Picture(number < _lit ? "misc/ap_dot_front" : "misc/ap_dot_back"), new(number * Step, 0));
    }
}
