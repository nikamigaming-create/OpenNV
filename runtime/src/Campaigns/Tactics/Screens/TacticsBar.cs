using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The squad along the lower edge: who they are, how they are, how they stand and what they hold.</summary>
internal sealed partial class TacticsBar : Control
{
    private const int Tall = 132, LinesKept = 6;
    private const double SecondsToRead = 9;

    private sealed record Card(TacticsSoldier Soldier, Button Frame, ProgressBar Health, ProgressBar Action);

    private readonly TacticsArt _art;
    private readonly HBoxContainer _cards = new();
    private readonly Label _weapon = TacticsArt.Line(size: 17, colour: TacticsArt.Bright), _state = TacticsArt.Line(size: 14), _objectives = TacticsArt.Line(size: 15), _log = TacticsArt.Line(size: 15), _clock = TacticsArt.Line(size: 20, colour: TacticsArt.Bright);
    private readonly Label _pointed = TacticsArt.Line(size: 16, colour: TacticsArt.Bright);
    private readonly Dictionary<TacticsStance, BaseButton> _stances = [];
    private readonly Dictionary<TacticsSentry, BaseButton> _sentries = [];
    private readonly Queue<(string Text, double Until)> _lines = [];
    private readonly List<Card> _shown = [];
    private readonly Action<string> _do;
    private readonly PanelContainer _turn = TacticsArt.Plate(8);
    private readonly Label _whoseTurn = TacticsArt.Line(size: 17, colour: TacticsArt.Bright);
    private readonly HBoxContainer _turnKeys = new();
    private double _seconds;

    /// <param name="perform">Does what a button asks for, by the name the game has for it.</param>
    internal TacticsBar(TacticsArt art, Action<string> perform)
    {
        (_art, _do) = (art, perform);
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Ignore;
        var plate = TacticsArt.Plate(8);
        plate.SetAnchorsAndOffsetsPreset(LayoutPreset.BottomWide);
        (plate.OffsetTop, plate.GrowVertical) = (-Tall, GrowDirection.Begin);
        AddChild(plate);
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 14);
        plate.AddChild(row);
        _cards.SizeFlagsHorizontal = SizeFlags.ExpandFill;
        row.AddChild(_cards);
        row.AddChild(Hands());
        row.AddChild(Bearing());
        AddChild(Turns());
        Put(_objectives, new(16, 12));
        Put(_clock, new(16, 170));
        _log.SetAnchorsAndOffsetsPreset(LayoutPreset.BottomLeft);
        (_log.OffsetLeft, _log.OffsetBottom, _log.GrowVertical) = (16, -Tall - 10, GrowDirection.Begin);
        AddChild(Outlined(_log));
        AddChild(Outlined(_pointed));
    }

    private void Put(Label line, Vector2 place)
    {
        line.Position = place;
        AddChild(Outlined(line));
    }

    /// <summary>What stands on the world itself needs a rim to be read.</summary>
    private static Label Outlined(Label line)
    {
        line.AddThemeColorOverride("font_outline_color", Colors.Black);
        line.AddThemeConstantOverride("outline_size", 5);
        return line;
    }

    /// <summary>What there is to do in a fight by turns, in the middle of the upper edge.</summary>
    private PanelContainer Turns()
    {
        _turn.SetAnchorsAndOffsetsPreset(LayoutPreset.CenterTop);
        (_turn.GrowHorizontal, _turn.OffsetTop, _turn.Visible) = (GrowDirection.Both, 8, false);
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 12);
        row.AddChild(_whoseTurn);
        row.AddChild(_turnKeys);
        foreach (var (text, function) in new[] { ("Overwatch", "overwatch"), ("End turn", "squadEndTurn"), ("End fight", "toggleTurnBased") })
            _turnKeys.AddChild(TacticsArt.Key(text, () => _do(function), 15));
        _turn.AddChild(row);
        return _turn;
    }

    private VBoxContainer Hands()
    {
        var hands = new VBoxContainer { CustomMinimumSize = new(250, 0) };
        hands.AddChild(_weapon);
        hands.AddChild(_state);
        var keys = new HBoxContainer();
        foreach (var (text, function) in new[] { ("Reload", "reload"), ("Mode", "cycleWeaponModes"), ("Swap", "swapHands"), ("Aim", "toggleTargettedShot"), ("Things", "inventory") })
            keys.AddChild(TacticsArt.Key(text, () => _do(function), 13));
        hands.AddChild(keys);
        return hands;
    }

    private GridContainer Bearing()
    {
        var keys = new GridContainer { Columns = 4 };
        foreach (var (stance, function) in new[] { (TacticsStance.Stand, "stand"), (TacticsStance.Crouch, "crouch"), (TacticsStance.Prone, "prone") })
            keys.AddChild(_stances[stance] = _art.Switch(function, stance.ToString(), () => _do(function)));
        keys.AddChild(TacticsArt.Key("Sneak", () => _do("sneak"), 13));
        foreach (var (sentry, function, picture) in new[] { (TacticsSentry.Off, "sentryOff", "sentry1"), (TacticsSentry.Defensive, "sentryScout", "sentry2"), (TacticsSentry.Aggressive, "sentryOn", "sentry3") })
            keys.AddChild(_sentries[sentry] = _art.Switch(picture, $"Watch: {sentry}", () => _do(function)));
        keys.AddChild(TacticsArt.Key("View", () => _do("view"), 13));
        return keys;
    }

    internal void Say(string text)
    {
        _lines.Enqueue((text, _seconds + SecondsToRead));
        while (_lines.Count > LinesKept) _lines.Dequeue();
        Write(_log, string.Join('\n', _lines.Select(line => line.Text)));
    }

    /// <summary>Writes something beside the mouse, or nothing.</summary>
    internal void Point(string text, Vector2 at)
    {
        Write(_pointed, text);
        _pointed.Position = at + new Vector2(20, 12);
    }

    internal void Advance(TacticsPlay play, Func<string, string> nameOf, Func<string, string> textOf, double delta)
    {
        _seconds += delta;
        if (_lines.TryPeek(out var oldest) && oldest.Until < _seconds)
        {
            _lines.Dequeue();
            Write(_log, string.Join('\n', _lines.Select(line => line.Text)));
        }
        var members = play.Command.Members;
        if (!members.SequenceEqual(_shown.Select(card => card.Soldier))) Deal(members, nameOf);
        foreach (var card in _shown)
        {
            (card.Health.Value, card.Action.Value) = (card.Soldier.HitPoints, card.Soldier.ActionPoints);
            card.Frame.SetPressedNoSignal(play.Command.IsChosen(card.Soldier));
            card.Frame.Modulate = card.Soldier.IsDead ? new(.45f, .3f, .3f) : Colors.White;
        }
        Write(_objectives, string.Join('\n', play.Story.Objectives.Select(objective => $"{(objective.Done ? "[x]" : "[  ]")} {textOf(objective.Text)}")));
        Write(_clock, string.Join('\n', play.Story.Timers.Values.Where(timer => timer.Shown).Select(timer => TimeSpan.FromSeconds(timer.Seconds).ToString(@"m\:ss"))));
        (_turn.Visible, _turnKeys.Visible) = (play.Turns.IsOn, play.Turns.IsPlayers);
        if (play.Turns.IsOn) Write(_whoseTurn, play.Turns.IsPlayers ? $"Round {play.Turns.Round}: your turn" : $"Round {play.Turns.Round}: the others");
        if (play.Command.Chosen is [var first, ..]) Tell(first, nameOf, play.Turns.IsWatching(first));
    }

    private void Tell(TacticsSoldier soldier, Func<string, string> nameOf, bool isWatching)
    {
        var (weapon, mode) = (soldier.Weapon, soldier.Mode);
        var rounds = weapon?.Kind.Weapon is { Calibre.Length: > 0 } gun ? $"   {weapon.Left}/{gun.Magazine}" : "";
        Write(_weapon, weapon is null ? "Nothing to fight with" : nameOf(weapon.Kind.Name) + rounds);
        Write(_state, $"{mode?.Name}{(mode is null ? "" : $", {mode.ActionPoints} AP")}{(soldier.Sneaking ? "   sneaking" : "")}{(isWatching ? "   on watch" : "")}\n{soldier.HitPoints}/{soldier.Sheet.MostHitPoints} HP   {soldier.ActionPoints:0}/{soldier.Sheet.MostActionPoints} AP   AC {soldier.ArmorClass}");
        foreach (var (stance, button) in _stances) button.SetPressedNoSignal(soldier.Stance == stance);
        foreach (var (sentry, button) in _sentries) button.SetPressedNoSignal(soldier.Sentry == sentry);
    }

    private void Deal(IReadOnlyList<TacticsSoldier> members, Func<string, string> nameOf)
    {
        foreach (var card in _shown) card.Frame.QueueFree();
        _shown.Clear();
        for (var number = 0; number < members.Count; number++) _shown.Add(Make(members[number], number + 1, nameOf));
    }

    private Card Make(TacticsSoldier soldier, int number, Func<string, string> nameOf)
    {
        var frame = TacticsArt.Key("", () => _do($"select{number}"));
        (frame.ToggleMode, frame.CustomMinimumSize, frame.TooltipText) = (true, new(92, Tall - 18), nameOf(soldier.Sheet.Name));
        var rows = new VBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
        rows.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect, LayoutPresetMode.Minsize, 5);
        rows.AddThemeConstantOverride("separation", 2);
        frame.AddChild(rows);
        rows.AddChild(new TextureRect
        {
            Texture = _art.Picture($"char/{soldier.Sheet.Name}") ?? _art.Picture("char/no_char"),
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
            StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered,
            CustomMinimumSize = new(75, 72),
            MouseFilter = MouseFilterEnum.Ignore,
        });
        var name = TacticsArt.Line($"{number} {nameOf(soldier.Sheet.Name)}", 11);
        (name.ClipText, name.CustomMinimumSize) = (true, new(78, 0));
        rows.AddChild(name);
        var (health, action) = (Gauge(soldier.Sheet.MostHitPoints, TacticsArt.Bad), Gauge(soldier.Sheet.MostActionPoints, TacticsArt.Good));
        rows.AddChild(health);
        rows.AddChild(action);
        _cards.AddChild(frame);
        return new(soldier, frame, health, action);
    }

    private static ProgressBar Gauge(int most, Color colour)
    {
        var gauge = new ProgressBar { MaxValue = most, Step = .1, ShowPercentage = false, CustomMinimumSize = new(78, 5), MouseFilter = MouseFilterEnum.Ignore };
        gauge.AddThemeStyleboxOverride("fill", new StyleBoxFlat { BgColor = colour });
        gauge.AddThemeStyleboxOverride("background", new StyleBoxFlat { BgColor = new(.05f, .05f, .05f) });
        return gauge;
    }

    /// <summary>A label is laid out again whenever it is written, so only what is new is.</summary>
    private static void Write(Label line, string text)
    {
        if (line.Text != text) line.Text = text;
    }
}
