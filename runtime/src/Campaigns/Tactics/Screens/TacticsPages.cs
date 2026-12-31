using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Pages that fill the window, one on top of the other: the world map, the menus, and whatever these open.</summary>
internal sealed partial class TacticsPages : Node
{
    private readonly TacticsStage _stage = new(isPage: true) { Visible = false };
    private readonly Stack<TacticsPane> _open = [];

    internal TacticsPages() => AddChild(_stage);

    /// <summary>Shows a page in place of all that are open.</summary>
    internal void Show(TacticsPane page)
    {
        Close();
        Lay(page);
    }

    /// <summary>Lays a page over the open ones.</summary>
    internal void Lay(TacticsPane page)
    {
        if (_open.TryPeek(out var below)) below.ProcessMode = ProcessModeEnum.Disabled;
        _open.Push(page);
        _stage.Frame.AddChild(page);
        _stage.Show();
    }

    /// <summary>Takes the uppermost page away.</summary>
    internal void Back()
    {
        if (_open.TryPop(out var page))
        {
            page.Hide();
            page.ProcessMode = ProcessModeEnum.Disabled;
            page.QueueFree();
        }
        if (_open.TryPeek(out var below)) below.ProcessMode = ProcessModeEnum.Inherit;
        _stage.Visible = _open.Count > 0;
    }

    internal void Close()
    {
        while (_open.Count > 0) Back();
    }

    /// <summary>Ends the uppermost page as its last button does. Says no when there is none.</summary>
    internal bool Answer()
    {
        if (!_open.TryPeek(out var page)) return false;
        page.Done();
        return true;
    }

    public override void _UnhandledKeyInput(InputEvent happening)
    {
        if (happening is InputEventKey { Pressed: true, Echo: false, Keycode: Key.Escape } && Answer()) GetViewport().SetInputAsHandled();
    }
}
