using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// Lets one shot of a film melt into the next. It keeps the last picture of the shot that ends and lays it over the new one,
/// fainter and fainter. The picture never leaves the graphics card, so nothing halts at the cut.
/// </summary>
internal sealed partial class ClassicFilmDissolve : CanvasLayer
{
    private readonly SubViewport _memory = new() { Disable3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always };
    private readonly TextureRect _before = new() { MouseFilter = Control.MouseFilterEnum.Ignore, ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize };

    public override void _Ready()
    {
        var seen = new TextureRect { Texture = GetViewport().GetTexture(), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize };
        seen.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _memory.AddChild(seen);
        AddChild(_memory);
        _before.Texture = _memory.GetTexture();
        _before.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_before);
    }

    /// <param name="left">How much of the shot before is still there, from 1 to 0. While it is 0 the running shot is remembered.</param>
    internal void Show(float left)
    {
        var melting = left > 0;
        _before.Visible = melting;
        _before.Modulate = new(1, 1, 1, Mathf.SmoothStep(0, 1, left));
        _memory.RenderTargetUpdateMode = melting ? SubViewport.UpdateMode.Disabled : SubViewport.UpdateMode.Always;
        var size = (Vector2I)GetViewport().GetVisibleRect().Size;
        if (!melting && _memory.Size != size) _memory.Size = size;
    }
}
