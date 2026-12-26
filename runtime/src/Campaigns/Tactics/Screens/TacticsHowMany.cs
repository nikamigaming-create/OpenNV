using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Asks how many of a heap are to be moved.</summary>
internal sealed partial class TacticsHowMany : TacticsPane
{
    private const int Wheels = 5, Most = 99999;
    private static readonly Vector2 FirstKey = new(179, 98), KeyStep = new(39, 30.7f);

    private readonly TacticsGear _gear;
    private readonly Action<int> _answered;
    private readonly TacticsWheels _wheels;
    private int _count;

    /// <param name="answered">Hears the number. It is nothing when the player thinks better of it.</param>
    internal TacticsHowMany(TacticsPieces pieces, TacticsGear gear, Action<int> answered) : base(pieces, "back/Multi-take", 239, 173, () => answered(0))
    {
        (_gear, _answered) = (gear, answered);
        var large = pieces.Art.Type(TacticsFace.Large);
        Put(new TacticsLine(large, new(76, 10, 170, 28), TacticsInks.Plate, HorizontalAlignment.Center) { Text = pieces.Text("misc_moveItems") });
        _wheels = Put(new TacticsWheels(pieces.Art, "spin_large", new(223, 46), Wheels, 15));
        for (var digit = 0; digit <= 9; digit++)
        {
            var number = digit;
            // As on every such pad, the greatest are at the top.
            var place = digit == 0 ? new Vector2(0, 3) : new((digit - 1) % 3, 2 - (digit - 1) / 3);
            Key("roundsm", digit.ToString(), FirstKey + (place * KeyStep).Floor(), () => Set(_count * 10 + number));
        }
        Key("roundlg", pieces.Text("calc_clear"), FirstKey + (new Vector2(1, 3) * KeyStep).Floor(), () => Set(0));
        Key("roundlg", pieces.Text("genericGui_all"), new(24, 131), () => Set(gear.Count));
        Put(pieces.Knob("small", 24, 190, pieces.Text("genericGui_done"), () => answered(_count)));
        Put(pieces.Knob("small", 24, 215, pieces.Text("genericGui_cancel"), Done));
        Set(gear.Count);
    }

    private void Key(string picture, string word, Vector2 at, Action pressed)
    {
        var button = Put(Pieces.Button(picture, at.X, at.Y, "Number", pressed, new TacticsLabel(Pieces.Art.Type(TacticsFace.Large), word, new(picture == "roundsm" ? 19 : 38, 2), TacticsInks.Plate, Centred: true)));
        button.ActionMode = BaseButton.ActionModeEnum.Press;
    }

    private void Set(int count)
    {
        _count = Math.Min(count, Math.Min(_gear.Count, Most));
        _wheels.Show(_count);
    }

    public override void _UnhandledKeyInput(InputEvent happening)
    {
        if (happening is not InputEventKey { Pressed: true } key) return;
        var digit = key.Unicode - '0';
        if (digit is >= 0 and <= 9) Set(_count * 10 + (int)digit);
        else if (key.Keycode == Godot.Key.Backspace) Set(_count / 10);
        else if (key.Keycode is Godot.Key.Enter or Godot.Key.KpEnter) _answered(_count);
        else return;
        GetViewport().SetInputAsHandled();
    }

    public override void _Draw()
    {
        Pieces.Art.Item(_gear.Kind.Sprite, large: true)?.DrawInMiddle(this, new(90, 78));
        Pieces.Art.Type(TacticsFace.Monitor).Write(this, new(138, 106), $"x {_gear.Count}", TacticsInks.Screen);
    }
}
