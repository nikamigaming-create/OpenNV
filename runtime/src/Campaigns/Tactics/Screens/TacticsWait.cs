using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The paintings the game shows while the player has to wait.</summary>
internal sealed partial class TacticsWait : CanvasLayer
{
    private const int InFrontOfWindows = 20, Paintings = 7;

    private readonly TacticsArt _art;
    private readonly TextureRect _painting = new();

    internal TacticsWait(TacticsArt art)
    {
        (_art, Layer, Visible) = (art, InFrontOfWindows, false);
        var stage = new TacticsStage(isPage: true);
        stage.Frame.AddChild(_painting);
        AddChild(stage);
    }

    /// <summary>Hides everything behind one of the paintings.</summary>
    internal void Begin()
    {
        if (Visible) return;
        _painting.Texture = _art.Picture($"wait/wait{Random.Shared.Next(Paintings) + 1}");
        Show();
    }
}
