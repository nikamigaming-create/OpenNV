using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed partial class NativeGodotLauncher
{
    private void ToggleMod(string id, bool enabled)
    {
        try
        {
            var ids = _profiles.EnabledMods("newvegas").ToList();
            if (enabled && !ids.Contains(id)) ids.Add(id);
            if (!enabled) ids.Remove(id);
            _profiles.SetEnabledMods("newvegas", ids);
            if (enabled) _selectedId = id;
            _toast.Text = string.Empty;
        }
        catch (Exception error) { ShowToast(error.Message); }
        Refresh();
        RefreshStackWindow();
    }

    private void RefreshStackLaunch(NativeGodotLauncherCampaign campaign)
    {
        var enabled = _profiles.EnabledMods(campaign.Id);
        var portable = _profiles.TryGet(campaign.Id, out var stored) ? stored.Mo2Profile : null;
        _mo2.Visible = campaign.Id is "newvegas" or "fallout3";
        _mo2.Disabled = _launching || stored is null || enabled.Count > 0;
        _mo2.Text = portable is null ? "Connect MO2" : "Disconnect MO2";
        _mo2.TooltipText = portable ?? (enabled.Count > 0 ? "Disable individual mods first."
            : "Choose a portable Mod Organizer profile. Uses its plugin order and a separate save folder.");
        if (FindChild("OpenModLoadOrder", true, false) is Button loadOrder)
        {
            loadOrder.Text = _profiles.AutomaticModOrder("newvegas") ? "Mod order · Automatic" : "Mod order · Custom";
            loadOrder.Visible = campaign.Id == "newvegas" && portable is null;
        }
        _launchGameTitle.Text = LibraryTitle(campaign) + (enabled.Count == 0 ? "" : $"  ·  {enabled.Count} mods enabled");
        var setupReady = TryGetValidatedProfile(campaign.Id, out var profile, out var message);
        if (setupReady && portable is not null)
        {
            try { _ = FalloutMo2Profile.Read(portable); }
            catch (Exception error)
            {
                setupReady = false;
                message = error.Message;
            }
        }
        if (setupReady && enabled.Count != 0)
        {
            try { _ = _profiles.ModStack(campaign.Id)!.Resolve(profile!.InstallRoot); }
            catch (Exception error)
            {
                setupReady = false;
                message = error.Message;
            }
        }
        var route = campaign.Presentations.GetValueOrDefault(_selectedPresentation);
        var launchable = setupReady && campaign.Launchable && route?.Launchable == true &&
            (!RuntimeLaunchValidator.UsesOpenXr(_selectedPresentation) || XrAvailable);
        _stackStatus.Text = !setupReady ? message
            : !campaign.Launchable || route?.Launchable != true ? route?.Status ?? campaign.Status
            : RuntimeLaunchValidator.UsesOpenXr(_selectedPresentation) && !XrAvailable ? "Start OpenNV VR with your headset runtime active to use this mode."
            : portable is not null ? $"MO2 · {Path.GetFileName(portable)} · Native plugins disabled" : string.Empty;
        _stackStatus.Visible = _stackStatus.Text.Length != 0;
        _launch.Disabled = !launchable || _launching;
        _launch.Text = _launching ? "Opening…" : !setupReady ? "Finish setup" : !launchable
            ? "Unavailable" : route?.PreviewOnly == true ? "Open preview" : "Play  →";
        _launch.TooltipText = launchable ? "Open " + LibraryTitle(campaign) + " and its original menu · F1" :
            (_stackStatus.Text.Length == 0 ? route?.Status ?? campaign.Status : _stackStatus.Text);
        RefreshLaunchActions(campaign, launchable, setupReady);
    }

    private void ShowModStack()
    {
        if (_stackWindow is not null)
        {
            _stackWindow.GrabFocus();
            return;
        }
        _stackWindow = new Window
        {
            Name = "ModLoadOrder",
            Title = "New Vegas · Mod load order",
            Size = new Vector2I(700, 540),
            MinSize = new Vector2I(600, 440),
            Transient = true,
            Exclusive = true,
            Theme = Theme,
            Borderless = true,
        };
        _stackWindow.CloseRequested += CloseStackWindow;
        _stackWindow.WindowInput += input =>
        {
            if (input is InputEventKey { Pressed: true, Keycode: Key.Escape })
            {
                _stackWindow?.SetInputAsHandled();
                CloseStackWindow();
            }
        };
        AddChild(_stackWindow);
        var background = new ColorRect { Color = Surface, MouseFilter = MouseFilterEnum.Ignore };
        background.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        _stackWindow.AddChild(background);
        var margin = Margin("StackMargin", 22);
        margin.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        _stackWindow.AddChild(margin);
        var stack = Stack("StackDetails", 12);
        margin.AddChild(stack);
        stack.AddChild(Label("Enabled mods", 24, Ink, heading: true));
        var description = Label("Open Nevada orders enabled mods automatically using their required masters and reviewed rules. Patches follow their masters. Manual changes are optional.", 14, Muted);
        description.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        stack.AddChild(description);
        _stackList = new ItemList { Name = "EnabledModOrder", SizeFlagsVertical = SizeFlags.ExpandFill };
        _stackList.AddThemeConstantOverride("v_separation", 10);
        stack.AddChild(_stackList);
        var custom = new CheckButton { Text = "Advanced: customize mod order", ButtonPressed = !_profiles.AutomaticModOrder("newvegas") };
        custom.Toggled += enabled =>
        {
            try { _profiles.SetAutomaticModOrder("newvegas", !enabled); }
            catch (Exception error)
            {
                ShowToast(error.Message);
                custom.SetPressedNoSignal(!_profiles.AutomaticModOrder("newvegas"));
            }
            RefreshStackWindow();
            Refresh();
        };
        stack.AddChild(custom);
        var actions = new HBoxContainer();
        _manualStackActions = actions;
        actions.AddThemeConstantOverride("separation", 8);
        foreach (var (title, move) in new[] { ("Move up", -1), ("Move down", 1), ("Disable", 0) })
        {
            var button = ActionButton(title, 38);
            button.SizeFlagsHorizontal = SizeFlags.ExpandFill;
            button.Pressed += () => ChangeStackOrder(move);
            actions.AddChild(button);
        }
        stack.AddChild(actions);
        var detail = Label("Shared dependency folders are read once at their last position. Each combination has separate saves. Selecting a mod in the library opens its folder settings.", 13, Muted);
        detail.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        stack.AddChild(detail);
        var done = ActionButton("Done", 38);
        done.Pressed += CloseStackWindow;
        stack.AddChild(done);
        RefreshStackWindow();
        _stackWindow.PopupCentered();
    }

    private void RefreshStackWindow()
    {
        if (_stackList is null) return;
        _stackList.Clear();
        var ids = _profiles.EnabledMods("newvegas");
        if (_profiles.AutomaticModOrder("newvegas"))
        {
            try
            {
                var selection = _profiles.ModStack("newvegas");
                ids = selection is null ? [] : FalloutModLoadOrder.OrderMods(selection.Mods).Select(mod => mod.Id).ToArray();
            }
            catch (Exception error) when (error is IOException or ArgumentException or InvalidDataException)
            {
                ids = ids.OrderBy(FalloutModLoadOrder.ModPriority).ThenBy(id => id, StringComparer.OrdinalIgnoreCase).ToArray();
            }
        }
        _displayedStackIds = ids;
        if (_manualStackActions is not null) _manualStackActions.Visible = !_profiles.AutomaticModOrder("newvegas");
        foreach (var id in ids)
        {
            var profile = _profiles.TryGet(id, out var registered) ? registered : null;
            var item = _stackList.AddItem(FalloutModCatalog.Get(id).Title + (profile is null ? "  ·  Choose folder" :
                $"  ·  {profile.DependencyRoots?.Count ?? 0} dependency / patch folders"));
            _stackList.SetItemTooltip(item, profile is null ? "Select this mod in the library to choose its folder." :
                string.Join("\n", new[] { profile.InstallRoot }.Concat(profile.DependencyRoots ?? [])));
        }
    }

    private void ChangeStackOrder(int move)
    {
        if (_stackList?.GetSelectedItems() is not { Length: 1 } selected) return;
        if (_profiles.AutomaticModOrder("newvegas")) return;
        var ids = _displayedStackIds.ToList();
        var index = selected[0];
        if (move == 0) ids.RemoveAt(index);
        else
        {
            var next = index + move;
            if (next < 0 || next >= ids.Count) return;
            (ids[index], ids[next]) = (ids[next], ids[index]);
            index = next;
        }
        try { _profiles.SetEnabledMods("newvegas", ids); }
        catch (Exception error) { ShowToast(error.Message); }
        Refresh();
        RefreshStackWindow();
        if (_stackList.ItemCount != 0) _stackList.Select(Math.Min(index, _stackList.ItemCount - 1));
    }

    private void CloseStackWindow()
    {
        _stackWindow?.QueueFree();
        _stackWindow = null;
        _stackList = null;
        _manualStackActions = null;
    }
}
