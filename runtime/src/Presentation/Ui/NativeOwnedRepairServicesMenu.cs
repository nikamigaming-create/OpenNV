using System.Globalization;
using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>Something worn that a trader could mend: what it is like now, what they can make of it and what they ask for that.</summary>
internal sealed record NativeRepairOffer(FalloutFormKey Form, int Variant, string Name, float Condition, float Mended, int Cost, bool Equipped,
    string StatisticTitle, string Statistic, string MendedStatistic, string? Icon, int Count = 1);

/// <summary>The counter of somebody who mends weapons and armour for money.</summary>
internal sealed partial class NativeOwnedRepairServicesMenu : NativeOwnedServiceMenu
{
    internal const uint Id = 1058;
    private readonly XElement _list, _bar, _template;
    private readonly Func<IReadOnlyList<NativeRepairOffer>> _offers;
    private readonly Func<int> _money;
    private readonly Action<NativeRepairOffer> _mend;
    private readonly int _skill;
    private readonly List<(XElement Tile, NativeOwnedTileTarget Button, float Top, float Height)> _rows = [];
    private IReadOnlyList<NativeRepairOffer> _shown = [];
    private int _selected;
    private float _offset, _height;
    internal int Count => _shown.Count;

    internal NativeOwnedRepairServicesMenu(FalloutPluginStack records, int skill, Func<IReadOnlyList<NativeRepairOffer>> offers, Func<int> money,
        Action<NativeRepairOffer> mend, Action close) : base(records, "menus/repair_services_menu.xml", Id, close)
    {
        _skill = skill;
        _offers = offers;
        _money = money;
        _mend = mend;
        _list = Named("RSM_RepairList");
        _bar = Within(_list, "lb_scrollbar");
        _template = new(Named("RSM_RepairListTemplateRect"));
        Source.Elements("template").Remove();
        Tiles.Bind(_list, "_scroll_delta", 1);
        Tiles.Bind(_bar, "_SetInCode", 1);
        Tiles.Bind(_list, "_num_filtered", 0);
        Tiles.Bind(_list, "_enabled", 1);
        var marker = Within(_bar, "scrollbar_vert_marker");
        Tiles.Bind(marker, "dragy", 0);
        Tiles.Bind(marker, "dragoffsety", 0);
        Tiles.Bind(marker, "dragstarty", -1);
        AddButton("RSM_RepairAllButton", MendAll);
        AddButton("RSM_DoneButton", Close);
        Read();
    }

    private void Read()
    {
        // What the player can pay for comes first.
        _shown = [.. _offers().OrderBy(offer => Affordable(offer) ? 0 : 1)];
        Tiles.Forget(_rows.Select(row => row.Tile));
        foreach (var row in _rows)
        {
            row.Tile.Remove();
            RemoveChild(row.Button);
            row.Button.QueueFree();
        }
        _rows.Clear();
        _height = 0;
        _selected = Math.Clamp(_selected, 0, Math.Max(0, _shown.Count - 1));
        for (var index = 0; index < _shown.Count; index++)
        {
            var offer = _shown[index];
            var at = index;
            var tile = new XElement(_template);
            tile.SetAttributeValue("name", "RepairRow_" + index);
            _list.Add(tile);
            Tiles.BindText(tile, "string", offer.Name);
            Tiles.Bind(tile, "listindex", index);
            Tiles.Bind(tile, "_y", _height);
            Tiles.Bind(tile, "y", _height);
            Tiles.Bind(Within(tile, "RSM_Template_Meter"), "width", 60 * offer.Condition);
            Tiles.Bind(Within(tile, "RSM_Template_ItemMarker"), "visible", offer.Equipped ? 1 : 0);
            Tiles.Bind(Within(tile, "ListItemText"), "alpha", offer.Mended > offer.Condition && offer.Cost <= _money() ? 255 : 127);
            var height = Tiles.Number(Within(tile, "ListItemText"), "height") + 25;
            Tiles.Bind(tile, "height", height);
            var button = new NativeOwnedTileTarget { Name = "Repair_" + index, FocusMode = FocusModeEnum.None };
            button.MouseEntered += () =>
            {
                if (_selected != at)
                {
                    _selected = at;
                    Refresh();
                }
            };
            button.Pressed += () => Try(() => Mend(at));
            AddChild(button);
            _rows.Add((tile, button, _height, height));
            _height += height;
        }
    }

    private bool Affordable(NativeRepairOffer offer) => offer.Mended > offer.Condition && offer.Cost <= _money();
    internal void Mend(int index)
    {
        if (index >= _shown.Count || !Affordable(_shown[index])) return;
        _mend(_shown[index]);
        Read();
        Refresh();
    }
    private int PriceOfAll => _shown.Where(row => row.Mended > row.Condition).Sum(row => row.Cost * row.Count);
    // Everything or nothing: the whole sum has to be there.
    private bool AffordsAll => PriceOfAll is > 0 and var all && all <= _money();

    private void MendAll()
    {
        if (!AffordsAll) return;
        // Where a thing stands among others of its kind changes as they are mended, so each is looked up afresh.
        for (var left = _shown.Where(row => row.Mended > row.Condition).Sum(row => row.Count); left > 0 && _shown.FirstOrDefault(Affordable) is { } next; left--)
        {
            _mend(next);
            Read();
        }
        Refresh();
    }

    protected override void Publish()
    {
        string Whole(double value) => value.ToString("F0", CultureInfo.InvariantCulture);
        Tiles.Text[Named("RSM_VendorSkillLabel")] = Text("sRepairSkill") + " " + _skill.ToString(CultureInfo.InvariantCulture);
        Tiles.Text[Named("RSM_CapsLabel")] = Caps();
        var visible = Tiles.Number(_list, "height");
        _offset = Math.Clamp(_offset, 0, Math.Max(0, _height - visible));
        if (_selected < _rows.Count)
        {
            var row = _rows[_selected];
            if (row.Top < _offset) _offset = row.Top; else if (row.Top + row.Height > _offset + visible) _offset = row.Top + row.Height - visible;
            Tiles.Bind(_list, "_highlight_y", row.Top - _offset);
            Tiles.Bind(_list, "_selected_height", row.Height);
        }
        else Tiles.Bind(_list, "_highlight_y", -1);
        Tiles.Bind(_list, "_scrollbar_vis", _height > visible ? 1 : 0);
        Tiles.Bind(_bar, "visible", _height > visible ? 1 : 0);
        Tiles.Bind(_bar, "_number_of_items", _height);
        Tiles.Bind(_bar, "_number_of_visible_items", visible);
        Tiles.Bind(_bar, "_current_value", _offset);
        var bounds = new Rect2(Tiles.Position(_list), new(Tiles.Number(_list, "width"), visible));
        foreach (var row in _rows)
        {
            var rect = new Rect2(Tiles.Position(row.Tile), new(Tiles.Number(row.Tile, "width"), row.Height)).Intersection(bounds);
            row.Button.Visible = rect.HasArea();
            row.Button.Position = rect.Position;
            row.Button.Size = rect.Size;
        }
        var offer = _selected < _shown.Count ? _shown[_selected] : null;
        var icon = Named("RSM_ItemIcon");
        Tiles.Bind(Named("RSM_StatsDisplayRect"), "visible", offer is null ? 0 : 1);
        Tiles.Bind(icon, "visible", offer?.Icon is null ? 0 : 1);
        if (offer?.Icon is { } picture) Tiles.SetFilename(icon, picture);
        Tiles.Bind(Named("RSM_RepairAllButton"), "target", AffordsAll ? 1 : 0);
        Tiles.BindText(Named("RSM_RepairAllButton"), "string", Text("sRepairAllItems").Replace("%d", PriceOfAll.ToString(CultureInfo.InvariantCulture), StringComparison.Ordinal));
        if (offer is null) return;
        var better = offer.Mended > offer.Condition;
        Tiles.Bind(Named("RSM_BrokenItemHealth"), "user0", offer.Condition);
        Tiles.Bind(Named("RSM_FixedItemHealth"), "user0", offer.Mended);
        Tiles.Bind(Named("RSM_FixedItemHealth"), "visible", better ? 1 : 0);
        foreach (var (tile, value) in new[] { (Named("RSM_BrokenItemStat"), offer.Statistic), (Named("RSM_FixedItemStat"), offer.MendedStatistic) })
        {
            Tiles.BindText(tile, "_Title", offer.StatisticTitle);
            Tiles.BindText(tile, "_Value", value);
        }
        Tiles.Text[Named("RSM_HealthImprovementText")] = "+" + Whole((offer.Mended - offer.Condition) * 100) + "%";
        Tiles.Text[Named("RSM_StatImprovementText")] = double.TryParse(offer.Statistic, NumberStyles.Float, CultureInfo.InvariantCulture, out var was) &&
            double.TryParse(offer.MendedStatistic, NumberStyles.Float, CultureInfo.InvariantCulture, out var next) && next > was ? "+" + Whole(next - was) : "";
        Tiles.Text[Named("RSM_ErrorText")] = better ? "" : Text("sCantRepairPastMax").Replace("%.0f", Whole(offer.Mended * 100), StringComparison.Ordinal).Replace("%s", "%", StringComparison.Ordinal);
        Tiles.Text[Named("RSM_RepairCostText")] = Text("sRepairCost").Replace("%d", offer.Cost.ToString(CultureInfo.InvariantCulture), StringComparison.Ordinal);
    }

    private string Caps() => FalloutDialogueTopic.Text(FalloutDialogueTopic.Find(Records, "MISC", "Caps001").ReadSubrecords().Single(field => field.Signature == "FULL").Data.Span) +
        " (" + _money().ToString(CultureInfo.InvariantCulture) + ")";

    protected override bool OnInput(InputEvent input)
    {
        var way = input switch
        {
            InputEventKey { Pressed: true, Keycode: Key.Up } or InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelUp } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadUp } => -1,
            InputEventKey { Pressed: true, Keycode: Key.Down } or InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelDown } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadDown } => 1,
            _ => 0,
        };
        if (way != 0)
        {
            _selected = Math.Clamp(_selected + way, 0, Math.Max(0, _shown.Count - 1));
            Refresh();
            return true;
        }
        if (input is InputEventKey { Pressed: true, Echo: false, Keycode: Key.Enter or Key.KpEnter } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.A })
        {
            Mend(_selected);
            return true;
        }
        if (input is InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.X })
        {
            MendAll();
            return true;
        }
        return input is InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.B } && Leave();
    }
}
