using System.Globalization;
using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>
/// How long to sleep or wait. The hours are chosen on the slider and then pass at one a second, each of them reported to the world.
/// </summary>
internal sealed partial class NativeOwnedSleepWaitMenu : NativeOwnedServiceMenu
{
    internal const uint Id = 1012;
    private const int Most = 24;
    private const double SecondsAnHour = 1;
    private readonly XElement _slider;
    private readonly Func<string> _time;
    private readonly Func<bool> _hour;
    private readonly Action<bool> _done;
    private readonly bool _sleep;
    private double _passed;
    private int _hours = 1;
    internal bool Counting { get; private set; }
    internal int Hours => _hours;
    /// <summary>Says why so many hours cannot pass, if there is a reason.</summary>
    internal Func<int, string?>? Refusal { get; init; }
    private string? _refused;

    /// <param name="hour">Lets an hour pass and says whether another may follow.</param>
    /// <param name="done">Told whether the whole time went by.</param>
    internal NativeOwnedSleepWaitMenu(FalloutPluginStack records, bool sleep, Func<string> time, Func<bool> hour, Action<bool> done, Action close)
        : base(records, "menus/sleep_wait_menu.xml", Id, close)
    {
        _sleep = sleep;
        _time = time;
        _hour = hour;
        _done = done;
        _slider = Named("SWM_Scrollbar");
        Tiles.Bind(_slider, "_SetInCode", 1);
        Tiles.Bind(Named("SWM_MainRect"), "wheelmoved", 0);
        Tiles.Bind(_slider, "_marker_offset", 0);
        Tiles.Bind(_slider, "_number_of_items", Most);
        Tiles.Bind(_slider, "_number_of_visible_items", 1);
        var marker = Within(_slider, "scrollbar_horiz_marker");
        Tiles.Bind(marker, "dragx", 0);
        Tiles.Bind(marker, "dragoffsetx", 0);
        AddButton("SWM_WaitButton", Begin);
        AddButton("SWM_CancelButton", () => End(false));
        var bar = new Control { Name = "Hours", MouseFilter = MouseFilterEnum.Stop };
        bar.GuiInput += input =>
        {
            if (input is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true } press) Choose(1 + Mathf.RoundToInt(press.Position.X / bar.Size.X * (Most - 1)));
            else if (input is InputEventMouseMotion { ButtonMask: MouseButtonMask.Left } motion) Choose(1 + Mathf.RoundToInt(motion.Position.X / bar.Size.X * (Most - 1)));
        };
        AddArea(_slider, bar);
    }

    internal void Choose(int hours)
    {
        if (Counting) return;
        _hours = Math.Clamp(hours, 1, Most);
        _refused = null;
        Refresh();
    }
    internal void Begin()
    {
        if (Counting) return;
        _refused = Refusal?.Invoke(_hours);
        Counting = _refused is null;
        _passed = 0;
        Refresh();
    }
    /// <summary>Ends it early, when the player is woken or thinks better of it.</summary>
    internal void End(bool slept)
    {
        _done(slept);
        Close();
    }

    protected override void Publish()
    {
        var word = Text(_sleep ? "sSleep" : "sWait");
        var question = Text("sHowManyWait");
        Tiles.Text[Named("SWM_HowManyText")] = _refused ?? (question.Contains("%s", StringComparison.Ordinal) ? question.Replace("%s", word, StringComparison.Ordinal) : question + " " + word + "?");
        Tiles.Text[Named("SWM_HoursChosen")] = _hours.ToString(CultureInfo.InvariantCulture) + " " + Text(_hours == 1 ? "sHour" : "sHours");
        Tiles.Text[Named("SWM_CurrentTime")] = _time();
        Tiles.BindText(Named("SWM_WaitButton"), "string", word);
        Tiles.Bind(_slider, "_current_value", Math.Max(0, _hours - 1));
        Tiles.Bind(Named("SWM_WaitButton"), "target", Counting ? 0 : 1);
    }

    public override void _Process(double delta) => Try(() =>
    {
        if (!Counting || (_passed += delta) < SecondsAnHour) return;
        _passed -= SecondsAnHour;
        var more = _hour();
        _hours--;
        if (!more) End(false); else if (_hours == 0) End(true); else Refresh();
    });

    protected override bool OnInput(InputEvent input)
    {
        var way = input switch
        {
            InputEventKey { Pressed: true, Keycode: Key.Left } or InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelDown } => -1,
            InputEventKey { Pressed: true, Keycode: Key.Right } or InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelUp } => 1,
            InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadLeft } => -1,
            InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadRight } => 1,
            _ => 0,
        };
        if (way != 0)
        {
            Choose(_hours + way);
            return true;
        }
        if (input is InputEventKey { Pressed: true, Echo: false, Keycode: Key.Enter or Key.KpEnter } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.A })
        {
            Begin();
            return true;
        }
        if (input is InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.B }) return Leave();
        return false;
    }
    protected override bool Leave()
    {
        End(false);
        return true;
    }
}
