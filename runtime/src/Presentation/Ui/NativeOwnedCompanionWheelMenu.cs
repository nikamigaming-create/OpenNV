using System.Globalization;
using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>The wheel that opens when the player turns to a companion. One order is chosen, and the wheel is gone.</summary>
internal sealed partial class NativeOwnedCompanionWheelMenu : NativeOwnedServiceMenu
{
    internal const uint Id = 1075;
    private const string File = "menus/companion_wheel_menu.xml";
    private const float Pushed = .5f, Faint = 70;
    private readonly Dictionary<FalloutCompanionOrder, XElement> _tiles;
    private readonly FalloutWheelSlice[] _slices;
    private readonly FalloutCompanionStanding _standing;
    private readonly Func<FalloutCompanionOrder, bool> _possible;
    private readonly Func<FalloutCompanionOrder, string> _remark;
    private readonly Action<FalloutCompanionOrder> _give;
    private FalloutCompanionOrder? _chosen;
    private Vector2 _stick;
    internal FalloutCompanionOrder? Chosen => _chosen;

    /// <param name="possible">Whether the companion can do this at all now.</param>
    /// <param name="remark">What else is to be known of an order before it is given.</param>
    internal NativeOwnedCompanionWheelMenu(FalloutPluginStack records, FalloutCompanionStanding standing, Func<FalloutCompanionOrder, bool> possible,
        Func<FalloutCompanionOrder, string> remark, Action<FalloutCompanionOrder> give, Action close) : base(records, File, Id, close)
    {
        _standing = standing;
        _possible = possible;
        _remark = remark;
        _give = give;
        // The file still names the buttons of the menu that it was made from.
        Source.Elements().Where(element => element.Name.LocalName is "_PCButton_W" or "_PCButton_E").Remove();
        _tiles = Source.Descendants("radial").ToDictionary(tile => (FalloutCompanionOrder)(int)Tiles.Number(tile, "id"));
        if (_tiles.Count != 8 || _tiles.Keys.Any(order => !Enum.IsDefined(order))) throw new NotSupportedException("The companion wheel does not have its eight slices.");
        _slices = [.. _tiles.Select(pair => new FalloutWheelSlice(pair.Key, Tiles.Number(pair.Value, "user2"), Tiles.Number(pair.Value, "user3"),
            Tiles.Number(pair.Value, "user4"), Tiles.Number(pair.Value, "user5")))];
        // An order without an opposite has no second face, and the file no picture for one.
        foreach (var tile in _tiles.Values.Where(tile => tile.Element("user12") is null))
            foreach (var face in new[] { "CWM_Alt_Icon_Off", "CWM_Alt_Icon_On" }) Tiles.Bind(Within(tile, face), "visible", 0);
        // What the companion says is shown where all talk is shown, once the wheel is gone.
        Tiles.Bind(Named("CWM_Subtitle"), "visible", 0);
        AddButton("CWM_Button_Exit", Close);
    }

    protected override void Publish()
    {
        foreach (var (order, tile) in _tiles)
        {
            var possible = _possible(order);
            Tiles.Bind(tile, "_enabled", possible ? 1 : 0);
            Tiles.Bind(tile, "user10", order == _chosen ? 1 : 0);
            var turned = FalloutCompanionWheel.Turned(order, _standing);
            Tiles.Bind(tile, "user11", turned ? 1 : 0);
            if (!possible) Tiles.Bind(Within(tile, turned ? "CWM_Alt_Icon_Off" : "CWM_Icon_Off"), "alpha", Faint);
        }
        Tiles.Text[Named("CWM_ButtonPreviewText")] = _chosen is { } offered ? Text(FalloutCompanionWheel.Words(offered, _standing)) : "";
        Tiles.Text[Named("CWM_ButtonContextText")] = _chosen is { } told ? _remark(told) : "";
    }

    private void Choose(FalloutCompanionOrder? order)
    {
        if (order is { } wanted && !_possible(wanted)) order = null;
        if (order == _chosen) return;
        _chosen = order;
        Refresh();
    }

    private void Give()
    {
        if (_chosen is not { } order || !_possible(order)) return;
        // Talk and a companion's things open windows of their own, which wait for this one to be gone.
        Close();
        _give(order);
    }

    private FalloutWheelSlice[] Open => [.. _slices.Where(slice => _possible(slice.Order))];

    // The wheel is drawn a little above the middle of the screen, to leave room below it.
    private FalloutCompanionOrder? Under(Vector2 point)
    {
        var wheel = Named("CWM_MainRect");
        var from = point - Tiles.Position(wheel) - new Vector2(Tiles.Number(wheel, "width"), Tiles.Number(wheel, "height")) / 2;
        return FalloutWheelSlice.At(_slices, from.X, from.Y)?.Order;
    }

    public override void _GuiInput(InputEvent input) => Try(() =>
    {
        if (input is InputEventMouseMotion motion)
        {
            Choose(Under(motion.Position));
            AcceptEvent();
        }
        else if (input is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } press)
        {
            AcceptEvent();
            Choose(Under(press.Position));
            Give();
        }
    });

    protected override bool OnInput(InputEvent input)
    {
        if (input is InputEventJoypadMotion { Axis: JoyAxis.LeftX or JoyAxis.LeftY } push)
        {
            if (push.Axis == JoyAxis.LeftX) _stick.X = push.AxisValue; else _stick.Y = push.AxisValue;
            if (_stick.Length() >= Pushed && Open is { Length: > 0 } open) Choose(FalloutWheelSlice.Towards(open, _stick.X, _stick.Y).Order);
            return true;
        }
        var step = input switch
        {
            InputEventKey { Pressed: true, Keycode: Key.Right or Key.Down } or InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelDown } or
                InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadRight or JoyButton.DpadDown } => 1,
            InputEventKey { Pressed: true, Keycode: Key.Left or Key.Up } or InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelUp } or
                InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadLeft or JoyButton.DpadUp } => -1,
            _ => 0,
        };
        if (step != 0)
        {
            if (Open is { Length: > 0 } open) Choose(FalloutWheelSlice.Beside(open, _chosen, step).Order);
            return true;
        }
        if (input is InputEventKey { Pressed: true, Echo: false, Keycode: Key.Enter or Key.KpEnter or Key.E } or
            InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.A })
        {
            Give();
            return true;
        }
        return input is InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.B } && Leave();
    }

    /// <summary>Gives an order as if it had been chosen on the wheel, for tools.</summary>
    internal bool Order(FalloutCompanionOrder order)
    {
        Choose(order);
        if (_chosen != order) return false;
        Try(Give);
        return true;
    }

    internal string Offered => string.Join(", ", _slices.Select(slice => ((int)slice.Order).ToString(CultureInfo.InvariantCulture) + "=" +
        Text(FalloutCompanionWheel.Words(slice.Order, _standing)) + (_possible(slice.Order) ? "" : " (no)")));
}
