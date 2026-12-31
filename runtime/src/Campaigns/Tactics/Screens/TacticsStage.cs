using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>
/// Where the interface stands. The game painted it for windows of 800 by 600 and 1024 by 768 dots. In a larger window all of it grows by one factor,
/// and stays in the middle of the lower edge. Pages that hide the world fill the window instead, and what they leave free is black.
/// </summary>
internal sealed partial class TacticsStage : Control
{
    private static readonly Vector2 Small = new(800, 600), Large = new(1024, 768);

    /// <summary>The 800 by 600 dots every place in the interface is measured in.</summary>
    internal Control Frame { get; } = new() { Size = Small, MouseFilter = MouseFilterEnum.Ignore };

    private readonly bool _isPage;

    internal TacticsStage(bool isPage = false)
    {
        (_isPage, MouseFilter) = (isPage, MouseFilterEnum.Ignore);
        if (isPage) AddChild(Night());
        AddChild(Frame);
    }

    private static ColorRect Night()
    {
        var night = new ColorRect { Color = Colors.Black };
        night.SetAnchorsPreset(LayoutPreset.FullRect);
        return night;
    }

    public override void _Ready()
    {
        GetViewport().SizeChanged += Fit;
        Fit();
    }

    public override void _ExitTree() => GetViewport().SizeChanged -= Fit;

    private void Fit()
    {
        var window = GetViewportRect().Size;
        var factor = _isPage ? Fits(window, Small) : FactorFor(window);
        Scale = new(factor, factor);
        Size = window / factor;
        Frame.Position = new(Mathf.Floor((Size.X - Small.X) / 2), Mathf.Floor(_isPage ? (Size.Y - Small.Y) / 2 : Size.Y - Small.Y));
        TextureFilter = factor == Mathf.Floor(factor) ? TextureFilterEnum.Nearest : TextureFilterEnum.Linear;
    }

    /// <summary>The wider bar is shown whole as soon as it fits. Only a window smaller than the smallest of the game makes the interface shrink.</summary>
    private static float FactorFor(Vector2 window) => Mathf.Max(Fits(window, Large), Mathf.Min(1, Fits(window, Small)));

    private static float Fits(Vector2 window, Vector2 design) => Mathf.Min(window.X / design.X, window.Y / design.Y);
}
