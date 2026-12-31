using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>One of the two hands of whoever is chosen: what is in it, how it is used, what that costs and what is left of it.</summary>
internal sealed partial class TacticsHold : BaseButton, ITacticsExplained
{
    private const int GaugeTall = 38;
    private static readonly Color Idle = new(.44f, .44f, .44f), GaugeBright = Color.Color8(117, 205, 78), GaugeDark = Color.Color8(20, 108, 0);

    private readonly record struct Shown(TacticsGear? Gear, int Count, int Left, string Mode, int Points, bool IsActive, bool IsCarried);

    private readonly TacticsPieces _pieces;
    private readonly string _side;
    // Everything in the right hand stands a little farther to the left.
    private readonly float _shift;
    private readonly TacticsButton _aim;
    private readonly TacticsHaul _haul;
    private Shown _shown;
    // Null while nobody is chosen.
    private TacticsShelf? _shelf;

    internal event Action? Turned;

    /// <param name="side">The letter its pictures begin with: l or r.</param>
    internal TacticsHold(TacticsPieces pieces, TacticsHaul haul, string side, float left, Action pressed, Action aim)
    {
        (_pieces, _haul, _side, _shift) = (pieces, haul, side, side == "r" ? -3 : 0);
        (Position, Size, FocusMode) = (new(left, 50), new(142, 71), FocusModeEnum.None);
        Pressed += () =>
        {
            pieces.Clicks.Click("ItemSwitch");
            pressed();
        };
        _aim = new(pieces.Art.Picture($"btn/{side}hand_upt0"), pieces.Art.Picture($"btn/{side}hand_upt1"), new(21, 19)) { Position = new(117 + _shift, 47), ToggleMode = true };
        _aim.Help = pieces.Help("hand_target");
        _aim.Pressed += aim;
        AddChild(_aim);
    }

    public string Help
    {
        get
        {
            if (!_shown.IsActive) return _pieces.Help("hand_swap");
            if (_shown.Gear?.Kind.Weapon is not { } arms) return "";
            var cycle = arms.Modes.Count > 1 ? _pieces.Help("hand_cyclem") : "";
            if (arms.Calibre.Length == 0) return cycle;
            var rounds = _shown.Left == 0 ? _pieces.Help("hand_outammo") + "\n" : "";
            return $"{rounds}{_pieces.Help("hand_reload")}{(cycle.Length > 0 ? "\n" : "")}{cycle}";
        }
    }

    /// <param name="aims">Whether attacks go to one part of the body, which costs a point more.</param>
    internal void Advance(TacticsPlay play, TacticsSoldier? soldier, int hand, bool aims)
    {
        _shelf = soldier is null ? null : new TacticsHandShelf(play, soldier, hand);
        var isActive = soldier?.ActiveHand == hand;
        // Whoever has nothing in the hand they use strikes with it.
        var gear = soldier?.Hands[hand] ?? (isActive ? soldier!.Fist : null);
        var mode = gear?.Kind.Weapon is { Modes: { Count: > 0 } modes } ? modes[Math.Min(gear.Mode, modes.Count - 1)] : null;
        var canAim = mode is { Aimed: true };
        (_aim.Visible, _aim.Disabled) = (canAim, !isActive);
        _aim.SetPressedNoSignal(aims);
        var points = mode is not null && soldier is not null
            ? TacticsFightRules.PointsOf(soldier, mode, aims && canAim ? TacticsBodyPart.Head : TacticsBodyPart.Torso)
            : gear?.Kind.Kit is null ? 0 : TacticsHandwork.Points;
        var name = mode?.Name ?? (gear?.Kind.Kit is null ? "" : "useOn");
        var shown = new Shown(gear, gear?.Count ?? 0, gear?.Left ?? 0, name, points, isActive, gear is not null && gear == TacticsLoad.In(GetViewport())?.Gear);
        if (shown == _shown) return;
        _shown = shown;
        QueueRedraw();
    }

    public override Variant _GetDragData(Vector2 atPosition) => _shelf?.Things is [var held] ? new TacticsLoad(_shelf, held) : default(Variant);

    public override bool _CanDropData(Vector2 atPosition, Variant data) => _shelf is not null && data.AsGodotObject() is TacticsLoad;

    public override void _DropData(Vector2 atPosition, Variant data) => _haul.Move((TacticsLoad)data.AsGodotObject(), _shelf!);

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is not InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Right }) return;
        Turned?.Invoke();
        AcceptEvent();
    }

    public override void _Draw()
    {
        SelfModulate = _shown.IsActive ? Colors.White : Idle;
        DrawTexture(_pieces.Art.Picture($"btn/{_side}hand_{(_shown.IsActive ? "up" : "dn")}"), Vector2.Zero);
        if (_shown.Gear is not { } gear) return;
        var type = _pieces.Art.Type(TacticsFace.Medium);
        if (gear.Count > 1) type.Write(this, new(6 + _shift, 5), $"x{gear.Count}", TacticsInks.Plate);
        var mode = _shown.Mode.Length > 0 ? _pieces.Text("weapon", "mode_" + _shown.Mode).ToUpperInvariant() : "";
        type.Write(this, new(126 + _shift - type.Font.WidthOf(mode), 5), mode, TacticsInks.Plate);
        if (_shown.Points > 0) type.Write(this, new(7 + _shift, 51), $"{_shown.Points}{_pieces.Text("weapon", "mode_AP")}", TacticsInks.Plate);
        // The thing lies upon the words, with its lower edge always at the same height.
        const float Ground = 61;
        if (!_shown.IsCarried) _pieces.Art.Item(gear.Kind.Sprite, large: true)?.Draw(this, new(_shift, Ground));
        if (Share(gear) is { } share) DrawGauge(share);
    }

    /// <summary>How much is left in a gun or a kit, from nothing to one. Null for what cannot be used up like that.</summary>
    private static float? Share(TacticsGear gear) => gear.Kind switch
    {
        { Weapon.Magazine: > 0 and var most } => (float)gear.Left / most,
        { Uses: > 0 and var most } => (float)gear.Left / most,
        _ => null,
    };

    private void DrawGauge(float share)
    {
        var at = new Vector2(134 + _shift / 3, 8);
        var tall = Mathf.RoundToInt(GaugeTall * Math.Clamp(share, 0, 1));
        for (var row = GaugeTall - tall; row < GaugeTall; row++) DrawRect(new(at.X, at.Y + row, 2, 1), row % 2 == 0 ? GaugeBright : GaugeDark);
    }
}
