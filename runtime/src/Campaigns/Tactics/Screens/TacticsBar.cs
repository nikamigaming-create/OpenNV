using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Views;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The bar along the lower edge: the squad, what the chosen hold and how they stand, the small map, and the ways into all windows.</summary>
internal sealed partial class TacticsBar : Control
{
    // The picture is as wide as the larger window of the game. The smaller one shows its middle.
    internal const float Left = -112, Top = 472;

    private readonly TacticsPieces _pieces;
    private readonly Func<string, string> _nameOf;
    private readonly Action<string> _do;
    private readonly TacticsDisplay _display;
    private readonly TacticsPortrait _face;
    private readonly TacticsLine _health, _armour;
    private readonly TacticsLights _lights;
    private readonly TacticsHold[] _hands;
    private readonly Dictionary<TacticsStance, TacticsButton> _stances;
    private readonly Dictionary<TacticsSentry, TacticsButton> _sentries;
    private readonly TacticsButton _overwatch;
    private readonly TacticsAccuracy _accuracy;
    private readonly TacticsTurnPanel _turn;
    private readonly TextureRect _sneaks;
    private readonly List<TacticsTab> _tabs = [];
    // Whose hands and points are to be seen: the first of the chosen.
    private TacticsSoldier? _shown;

    /// <summary>The player wants to see somebody.</summary>
    internal event Action<TacticsSoldier>? Sought;

    /// <summary>Something was dropped on somebody's tab.</summary>
    internal event Action<TacticsLoad, TacticsSoldier>? Given;

    internal TacticsDisplay Display => _display;

    /// <param name="perform">Does what a button asks for, by the name the game has for it.</param>
    internal TacticsBar(TacticsPieces pieces, TacticsHaul haul, TacticsChart chart, Func<string, string> nameOf, Action<string> perform)
    {
        (_pieces, _nameOf, _do) = (pieces, nameOf, perform);
        (Position, MouseFilter) = (new(Left, Top), MouseFilterEnum.Ignore);
        AddChild(pieces.Picture("back/game_bar_long", 0, 0));
        AddChild(_display = new(pieces, chart));
        AddChild(Face(pieces, out _face, out _health, out _armour));
        AddChild(_lights = new(pieces.Art) { Position = new(480, 34), Help = pieces.Help("actionPoints") });
        _hands = [Hand(haul, "l", 0, 458), Hand(haul, "r", 1, 612)];
        _stances = new()
        {
            [TacticsStance.Stand] = Stance("stand", 48),
            [TacticsStance.Crouch] = Stance("crouch", 72),
            [TacticsStance.Prone] = Stance("prone", 97),
        };
        _accuracy = new(pieces, chance => perform(TacticsControls.Require + chance)) { Position = new(756, -76), Visible = false };
        _sentries = new()
        {
            [TacticsSentry.Off] = Sentry("sentry1", "sentryOff", 48),
            [TacticsSentry.Defensive] = Sentry("sentry2", "sentryScout", 72),
            [TacticsSentry.Aggressive] = Sentry("sentry3", "sentryOn", 97),
        };
        AddChild(_overwatch = pieces.Switch("Overwatch", 763, 48, "InGame", () => perform("overwatch")));
        _overwatch.Help = pieces.Help("overwatch");
        AddMenus();
        AddChild(_sneaks = Sneaks(pieces));
        AddChild(_turn = new(pieces, perform));
        AddChild(_accuracy);
    }

    private static Control Face(TacticsPieces pieces, out TacticsPortrait face, out TacticsLine health, out TacticsLine armour)
    {
        var hole = new Control { Position = new(384, 46), Size = new(63, 77), ClipContents = true, MouseFilter = MouseFilterEnum.Ignore };
        var type = pieces.Art.Type(TacticsFace.Lite);
        face = new(pieces.Art, new(0, -4), new(63, 84));
        health = new(type, new(1, 56, 60, 11), TacticsInks.Plate) { Help = pieces.Help("hitPoints"), MouseFilter = MouseFilterEnum.Pass };
        armour = new(type, new(1, 66, 60, 11), TacticsInks.Plate) { Help = pieces.Help("armorClass"), MouseFilter = MouseFilterEnum.Pass };
        foreach (var part in new Control[] { face, health, armour }) hole.AddChild(part);
        return hole;
    }

    private TacticsHold Hand(TacticsHaul haul, string side, int number, float left)
    {
        var hand = new TacticsHold(_pieces, haul, side, left, () => _do(IsInUse(number) ? "reload" : "swapHands"), () => _do("toggleTargettedShot"));
        hand.Turned += () => _do(IsInUse(number) ? "cycleWeaponModes" : "swapHands");
        AddChild(hand);
        return hand;
    }

    private bool IsInUse(int hand) => _shown?.ActiveHand == hand;

    private TacticsButton Stance(string name, float top)
    {
        var button = _pieces.Switch(name, 801, top, "InGame", () => _do(name));
        button.Help = _pieces.Help(name);
        AddChild(button);
        return button;
    }

    private TacticsButton Sentry(string picture, string function, float top)
    {
        var button = _pieces.Switch(picture, 763, top, "InGame", () => _do(function));
        button.Help = $"{_pieces.Help(picture)}\n{_pieces.Help("right_accuracy")}";
        button.Turned += () => _accuracy.Visible = !_accuracy.Visible;
        AddChild(button);
        return button;
    }

    private void AddMenus()
    {
        var type = _pieces.Art.Type(TacticsFace.Monitor);
        var top = 7;
        foreach (var (word, function, help) in new[] { ("SKL", "skilldex", "skilldex"), ("INV", "inventory", "inventory"), ("CHR", "character", "character"), ("PIP", "pipboy", "pipboy"), ("MNU", "menu", "menu") })
        {
            var button = _pieces.Button("gbar_std", 856, top, "InGame", () => _do(function), new TacticsLabel(type, _pieces.Text(word), new(25, 6), Colors.White, Centred: true));
            button.Help = _pieces.Help(help);
            AddChild(button);
            top += 23;
        }
    }

    /// <summary>The striped plate over the left end of the bar that says that somebody sneaks.</summary>
    private static TextureRect Sneaks(TacticsPieces pieces)
    {
        var plate = pieces.Picture("back/WarningBox", 113, -23);
        plate.AddChild(new TacticsLine(pieces.Art.Type(TacticsFace.Monitor), new(8, 6, 116, 10), TacticsInks.Warning, HorizontalAlignment.Center) { Text = pieces.Text("skill", "name_sneak") });
        return plate;
    }

    /// <param name="aims">Whether attacks go to one part of the body.</param>
    internal void Advance(TacticsPlay play, TacticsOutlook outlook, bool aims)
    {
        var members = play.Command.Members;
        if (!members.SequenceEqual(_tabs.Select(tab => tab.Soldier))) Deal(members);
        foreach (var tab in _tabs) tab.Advance(play.Command.IsChosen(tab.Soldier));
        _display.Advance(play, outlook);
        _turn.Advance(play.Turns);
        _shown = play.Command.Chosen is [var first, ..] ? first : null;
        ShowSoldier(play, _shown, aims);
    }

    private void ShowSoldier(TacticsPlay play, TacticsSoldier? soldier, bool aims)
    {
        _face.Show(soldier?.Sheet.Name);
        (_health.Text, _armour.Text) = (soldier is null ? "" : $"{soldier.HitPoints}HP", soldier is null ? "" : $"{soldier.ArmorClass}AC");
        _lights.Show((int)(soldier?.ActionPoints ?? 0), soldier?.Sheet.MostActionPoints ?? 0);
        for (var hand = 0; hand < _hands.Length; hand++) _hands[hand].Advance(play, soldier, hand, aims);
        foreach (var (stance, button) in _stances) button.SetPressedNoSignal(soldier?.Stance == stance);
        foreach (var (sentry, button) in _sentries)
        {
            button.Visible = !play.Turns.IsOn;
            button.SetPressedNoSignal(soldier?.Sentry == sentry);
        }
        _overwatch.Visible = play.Turns.IsOn;
        _overwatch.SetPressedNoSignal(soldier is not null && play.Turns.IsWatching(soldier));
        if (play.Turns.IsOn) _accuracy.Visible = false;
        _sneaks.Visible = soldier is { Sneaking: true };
    }

    /// <summary>Gives every member of the squad a tab.</summary>
    private void Deal(IReadOnlyList<TacticsSoldier> members)
    {
        const float First = 348, Step = 81;
        foreach (var tab in _tabs) tab.QueueFree();
        _tabs.Clear();
        for (var place = 0; place < members.Count; place++)
        {
            var number = place + 1;
            var tab = new TacticsTab(_pieces, members[place], _nameOf(members[place].Sheet.Name), number) { Position = new(First + Step * place, 0) };
            tab.Pressed += () => Choose(number);
            tab.Sought += soldier => Sought?.Invoke(soldier);
            tab.Given += (load, soldier) => Given?.Invoke(load, soldier);
            _tabs.Add(tab);
            AddChild(tab);
        }
    }

    private void Choose(int number)
    {
        _pieces.Clicks.Click("Tab");
        _do((Input.IsKeyPressed(Key.Shift) ? "modSelect" : "select") + number);
    }
}
