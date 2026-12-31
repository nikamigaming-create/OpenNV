using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The window in the place of the bar in which somebody speaks.</summary>
internal sealed partial class TacticsTalk : TacticsPane
{
    private static readonly Rect2 Face = new(144, 10, 79, 105);

    /// <param name="speaker">The key of their name. Null when nobody is seen: the game has a picture for that.</param>
    internal TacticsTalk(TacticsPieces pieces, string? speaker, string text, Action done) : base(pieces, "back/speech", TacticsBar.Left, TacticsBar.Top, done)
    {
        Put(new TacticsPortrait(pieces.Art, Face.Position, Face.Size)).Show(speaker ?? "");
        Put(new TacticsScroll(pieces, new(281, 22, 452, 94))).Write(text);
        Put(pieces.Knob("small", 780, 89, pieces.Text("genericGui_done"), done));
    }
}
