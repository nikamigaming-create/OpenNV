using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Hides the world while another mission is read, and says how far it is.</summary>
internal sealed partial class TacticsCurtain : CanvasLayer
{
    private readonly Label _line = TacticsArt.Line("", 22, TacticsArt.Bright);

    internal TacticsCurtain()
    {
        Layer = 20;
        var cloth = new ColorRect { Color = new(.04f, .045f, .04f) };
        cloth.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        AddChild(cloth);
        _line.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        (_line.HorizontalAlignment, _line.VerticalAlignment) = (HorizontalAlignment.Center, VerticalAlignment.Center);
        AddChild(_line);
    }

    internal void Tell(string line)
    {
        _line.Text = line;
        Show();
    }
}
