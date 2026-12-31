using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>What the whole interface lies on, from the first menu to the last mission. It also moves the painted mouse and explains whatever that rests on.</summary>
internal sealed partial class TacticsDesk : CanvasLayer
{
    // The curtain between two missions hangs in front of the windows, but not of the mouse.
    private const int WindowLayer = 10, MouseLayer = 30;

    private readonly TacticsStage _stage = new(), _front = new();
    private readonly TacticsPages _pages = new();
    private readonly TacticsHint _hint;
    private readonly TacticsCursor _cursor;

    internal TacticsPieces Pieces { get; }

    /// <summary>Where windows belong.</summary>
    internal Control Frame => _stage.Frame;

    /// <summary>What hides the world, or stands for it where there is none.</summary>
    internal TacticsPages Pages => _pages;

    /// <summary>What the mouse means where no window is.</summary>
    internal TacticsPointing Pointing { get; set; } = TacticsPointing.Plain;

    internal TacticsDesk(TacticsContent content)
    {
        Layer = WindowLayer;
        var clicks = new TacticsClicks(content);
        var art = new TacticsArt(content.Install);
        Pieces = new(art, clicks, content.Texts);
        (_hint, _cursor) = (new(art), new(content.Install, art));
        var front = new CanvasLayer { Layer = MouseLayer };
        front.AddChild(_front);
        foreach (var part in new Control[] { _hint, _cursor }) _front.AddChild(part);
        foreach (var part in new Node[] { clicks, _stage, _pages, front }) AddChild(part);
    }

    public override void _Ready() => Input.MouseMode = Input.MouseModeEnum.Hidden;

    public override void _ExitTree() => Input.MouseMode = Input.MouseModeEnum.Visible;

    public override void _Process(double delta)
    {
        // Whoever looks through somebody's eyes points at the middle of the window.
        var isWithin = Input.MouseMode == Input.MouseModeEnum.Captured;
        var mouse = (isWithin ? _front.Size / 2 : _front.GetLocalMousePosition()).Floor();
        var over = isWithin ? null : GetViewport().GuiGetHoveredControl();
        _hint.Advance(over, mouse, _front.Size, delta);
        if (TacticsLoad.In(GetViewport()) is { } load) _cursor.Show(TacticsPointing.Drags, mouse, load.Gear.Kind.Sprite);
        else _cursor.Show(over is null || Pointing.AlsoOnWindows ? Pointing : TacticsPointing.Plain, mouse, null);
    }
}
