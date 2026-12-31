using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>What a table needs of the player: their chips, what the house makes of them, and how much may lie on the table.</summary>
internal sealed record NativeCasinoSeat(FalloutCasino Casino, int Least, int Most, FalloutFortune Fortune, Func<int> Chips, Action<int> ChangeChips,
    Func<int> Earned, Action<int> Earn, Func<bool> Banned, Action Played, Action<string> Sound);

/// <summary>
/// A game of chance, played at the table that the casino's own files name: its model, its lights, its camera and its motions, with the game's own panel
/// over it. What the table does next waits its turn, so that every card and every chip can be seen.
/// </summary>
internal abstract partial class NativeOwnedCasinoMenu : NativeOwnedServiceMenu
{
    protected const float ChipThickness = 1f / 6;
    private const float StatusSeconds = 3.5f;
    private static readonly int[] Denominations = [100, 25, 10, 5, 1];
    private readonly string _prefix;
    private readonly Queue<(Action Do, float Seconds)> _next = [];
    private float _wait, _statusLeft;
    protected NativeCasinoSeat Seat { get; }
    protected FalloutCasino Casino => Seat.Casino;
    protected NativeOwnedNifMenuSurface Table { get; }
    protected bool Busy => _wait > 0 || _next.Count != 0;
    protected int Stake { get; private set; }

    protected NativeOwnedCasinoMenu(FalloutPluginStack records, string path, uint id, string prefix, NativeCasinoSeat seat, IReadOnlyList<(string Path, bool Named)> models, Action close)
        : base(records, path, id, close)
    {
        _prefix = prefix;
        Seat = seat;
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("A casino table has no owned files.");
        FalloutNifFile Read(string model)
        {
            var file = "meshes/" + model.Replace('\\', '/');
            return content.TryRead(file, null, out var bytes, out _) ? FalloutNifFile.Read(bytes) : throw new FileNotFoundException(file);
        }
        Table = new([.. models.Select(model => new NativeOwnedNifMenuModel(model.Path, Read(model.Path), Transform3D.Identity) { Named = model.Named })],
            new(Transform3D.Identity, Slope, 1, 5000, 8, Vector3.One, ModelRelativeFallbackLight: true))
        { ShowBehindParent = true };
        AddChild(Table);
        MoveChild(Table, 0);
        Stake = Math.Max(1, seat.Least);
    }

    /// <summary>How wide the table's own camera sees for a window of this shape.</summary>
    protected abstract float Slope(float aspect);
    /// <summary>Moves the camera to where the table wants it now.</summary>
    protected abstract void Look();
    protected abstract void Play(float seconds);
    protected void Then(Action action, float seconds = 0) => _next.Enqueue((action, seconds));

    protected static Node3D Part(NativeOwnedNifMenuModelHandle model, string name) => model.Root.FindChildren("*", "", true, false).OfType<Node3D>()
        .First(node => node.GetMeta("opennv_nif_source_name", "").AsString() == name);

    protected static void Move(NativeOwnedNifMenuModelHandle model, string sequence)
    {
        var animation = model.Animation;
        animation.TextKeyHandler = _ => "structural-sequence-boundary";
        animation.PlaySourceSequence(sequence);
    }

    protected void Say(string setting, bool lasting = false) => Show(Text(setting), lasting);
    protected void Show(string words, bool lasting = false)
    {
        Tiles.Text[Named(_prefix + "_StatusText")] = words;
        Tiles.Bind(Named(_prefix + "_StatusText"), "visible", 1);
        _statusLeft = lasting ? float.MaxValue : StatusSeconds;
        Refresh();
    }
    protected void SayNothing()
    {
        _statusLeft = 0;
        Tiles.Bind(Named(_prefix + "_StatusText"), "visible", 0);
    }

    protected int Limit => Math.Min(Seat.Most, Seat.Chips());
    protected bool MayPlay => !Seat.Banned() && Seat.Chips() >= Math.Max(1, Seat.Least);
    protected void ChangeStake(int way)
    {
        if (Busy) return;
        // One chip at a time to begin with, and then by the sizes that chips come in.
        var step = Stake switch { >= 100 => 25, >= 25 => 5, _ => 1 };
        if (way < 0 && Stake is (100 or 25)) step = Stake == 100 ? 5 : 1;
        var next = Math.Clamp(Stake + way * step, Math.Max(1, Seat.Least), Math.Max(Math.Max(1, Seat.Least), Limit));
        if (next == Stake) return;
        Stake = next;
        StakeChanged(way);
        Refresh();
    }
    protected void MaximumStake()
    {
        if (Busy || Limit <= Stake) return;
        Stake = Limit;
        StakeChanged(1);
        Refresh();
    }
    protected virtual void StakeChanged(int way) { }

    /// <summary>Pays out what a round brought and tells the player how it went.</summary>
    protected void Settle(int staked, int returned)
    {
        if (returned > 0) Seat.ChangeChips(returned);
        Seat.Earn(returned - staked);
        Seat.Played();
        var result = returned > staked ? FalloutTableResult.Win : returned == staked ? FalloutTableResult.Even : FalloutTableResult.Lose;
        var felt = Seat.Fortune.Felt;
        Show(result switch
        {
            FalloutTableResult.Win => $"{Text(felt > 0 ? "sLuckyWinText" : "sYouWin")} {returned - staked}",
            FalloutTableResult.Lose => $"{Text(felt < 0 ? "sUnluckyLoseText" : "sYouLose")} {staked - returned}",
            _ => Text("sYouBreakEvenText"),
        });
        GD.Print($"OPENNV_CASINO_ROUND casino={Casino.Form} game={MenuId} staked={staked} returned={returned} chips={Seat.Chips()} earned={Seat.Earned()}");
        if (Seat.Banned()) Say("sGamblingBannedText", true);
        else if (!MayPlay) Say("sGamblingBrokeText", true);
        Stake = Math.Clamp(Stake, Math.Max(1, Seat.Least), Math.Max(Math.Max(1, Seat.Least), Limit));
    }

    protected void Button(string name, string words, bool may, bool shown = true)
    {
        var tile = Named(_prefix + "_" + name);
        Tiles.BindText(tile, "string", words);
        Tiles.Bind(tile, "target", may ? 1 : 0);
        Tiles.Bind(tile, "visible", shown ? 1 : 0);
        Tiles.Bind(tile, "alpha", may ? 255 : 90);
    }

    protected override void Publish()
    {
        // The table is drawn as finely as the window is, whatever the size of the panel's own units.
        var pixels = GetViewportRect().Size;
        Table.Scale = Vector2.One / Scale;
        Table.Position = Vector2.Zero;
        Look();
        if (Table.Size != pixels) Table.SetExtent(pixels);
        void Line(string rect, string words, string value)
        {
            var tile = Named(_prefix + "_" + rect);
            Tiles.BindText(tile, "_Value", words);
            Tiles.BindText(tile, "_X", value);
        }
        Line("CurrentBetDisplay", Text("sCurrentBetText"), Stake.ToString(System.Globalization.CultureInfo.InvariantCulture));
        Line("ChipsDisplay", Text("sChipCountText"), Seat.Chips().ToString(System.Globalization.CultureInfo.InvariantCulture));
        Line("CasinoNameDisplay", $"{Casino.Name} {Text("sCasinoEarningsText")}", Seat.Earned().ToString(System.Globalization.CultureInfo.InvariantCulture));
    }

    public override void _Process(double delta) => Try(() =>
    {
        var seconds = (float)delta;
        if (_statusLeft > 0 && _statusLeft < float.MaxValue && (_statusLeft -= seconds) <= 0)
        {
            SayNothing();
            QueueRedraw();
        }
        _wait -= seconds;
        var did = false;
        while (_wait <= 0 && _next.TryDequeue(out var step))
        {
            _wait = step.Seconds;
            step.Do();
            did = true;
        }
        Play(seconds);
        Look();
        if (did || _wait is <= 0 and > -1) Refresh();
        if (_wait <= 0) _wait = Math.Min(_wait, -2);
    });

    protected override bool Leave()
    {
        if (Busy || Playing) return true;
        Close();
        return true;
    }
    /// <summary>Whether chips are at stake, so that nobody may walk away.</summary>
    protected virtual bool Playing => false;

    /// <summary>A stack stands with its foot below the cloth and is raised by as many chips as it has.</summary>
    protected static float Raised(int chips) => Math.Min(chips, 12) * ChipThickness;
    protected static int[] Stacks(int amount)
    {
        var result = new int[Denominations.Length];
        for (var index = 0; index < result.Length; index++)
        {
            result[index] = amount / Denominations[index];
            amount %= Denominations[index];
        }
        return result;
    }

    protected override bool OnInput(InputEvent input) => input is InputEventJoypadButton { Pressed: true } button && Pad(button.ButtonIndex) ||
        input is InputEventJoypadMotion { Axis: JoyAxis.TriggerLeft or JoyAxis.TriggerRight } trigger && Trigger(trigger);
    protected abstract bool Pad(JoyButton button);
    private bool _held;
    private bool Trigger(InputEventJoypadMotion motion)
    {
        var pressed = motion.AxisValue > .5f;
        if (pressed && !_held) SideButton(motion.Axis == JoyAxis.TriggerRight ? 1 : -1);
        _held = pressed;
        return true;
    }
    protected virtual void SideButton(int way) => ChangeStake(way);
}

internal sealed partial class NativeOwnedBlackjackMenu : NativeOwnedCasinoMenu
{
    internal const uint Id = 1081;
    private const float CardSeconds = .45f;
    private readonly FalloutBlackjack _game;
    private readonly NativeOwnedNifMenuModelHandle _table, _dealer;
    private readonly NativeOwnedNifMenuModelHandle[] _hands;
    private readonly NativeOwnedNifMenuModelHandle[] _chips;
    private readonly Node3D _eye;
    private readonly int[] _shown = new int[3];
    private bool _revealed, _dealt;

    internal NativeOwnedBlackjackMenu(FalloutPluginStack records, NativeCasinoSeat seat, Action close) : base(records, "menus/black_jack_menu.xml", Id, "BJM", seat, Models(seat.Casino), close)
    {
        _game = new(seat.Casino, seat.Fortune);
        var models = Models(seat.Casino);
        _table = Table.Model(models[0].Path);
        _dealer = Table.Model(models[1].Path);
        _hands = [Table.Model(models[2].Path), Table.Model(models[3].Path)];
        _chips = [.. models.Skip(4).Select(model => Table.Model(model.Path))];
        _eye = Part(_table, "object1");
        foreach (var name in Table.GeometryNames.Where(name => name.Contains("_Back:", StringComparison.Ordinal)).ToArray()) Table.SetTexture(name, "textures/" + Casino.CardBack.Replace('\\', '/'));
        AddButton("BJM_Hit", () => Act(() => Player(_game.Hit)));
        AddButton("BJM_Double_Deal", () => Act(() =>
        {
            if (_game.Playing) Player(_game.Double, _game.Bet(_game.Active), _game.CanDouble); else Deal();
        }));
        AddButton("BJM_Split_IncreaseBet", () => Act(() =>
        {
            if (_game.Playing) Split(); else ChangeStake(1);
        }));
        AddButton("BJM_Switch_DecreaseBet", () => Act(() =>
        {
            if (!_game.Playing) ChangeStake(-1); else if (_game.CanSwitch) _game.Switch();
        }));
        AddButton("BJM_Surrender_MaxBet", () => Act(() =>
        {
            if (!_game.Playing) MaximumStake(); else if (_game.CanSurrender) Player(_game.Surrender);
        }));
        AddButton("BJM_Stay_Exit", () => Act(() =>
        {
            if (_game.Playing) Player(_game.Stay); else Close();
        }));
        ShowCards();
        StakeChanged(0);
    }

    private static (string Path, bool Named)[] Models(FalloutCasino casino) => [(casino.BlackjackTable, true), ("terminals/nv_blackjack/nv_blackjack-dealer.nif", true),
        ("terminals/nv_blackjack/nv_blackjack-hand1.nif", true), ("terminals/nv_blackjack/nv_blackjack-hand2.nif", true),
        // The casino lists its chips from the smallest up.
        .. casino.Chips.Take(5).Reverse().Select(path => (path, false))];

    protected override bool Playing => _game.Playing;
    protected override float Slope(float aspect) => .23299514f * aspect;
    protected override void Look() => Table.Camera.GlobalTransform = new(new Basis(-_eye.GlobalBasis.X.Cross(_eye.GlobalBasis.Z).Normalized(), -_eye.GlobalBasis.Z.Normalized(), -_eye.GlobalBasis.X.Normalized()).Orthonormalized(), _eye.GlobalPosition);
    protected override void Play(float seconds) { }
    private void Act(Action action)
    {
        if (!Busy)
        {
            action();
            Refresh();
        }
    }

    private int OnTable => _dealt ? _game.Staked : Stake;
    protected override void StakeChanged(int way)
    {
        if (way != 0) Seat.Sound(way > 0 ? "GAMEBlackJackIncreaseBet" : "GAMEBlackJackDecreaseBet");
        var stacks = Stacks(OnTable);
        for (var index = 0; index < stacks.Length; index++)
        {
            _chips[index].Pose.Visible = stacks[index] > 0;
            _chips[index].Pose.Position = Vector3.Up * Raised(stacks[index]);
        }
    }

    private static string HandName(int hand, int card) => $"Hand{hand + 1}_{card + 1:00}";
    // The dealer's first card is the one that lies face down until the player is done.
    private void Face(NativeOwnedNifMenuModelHandle model, string node, FalloutPlayingCard card)
    {
        var name = Part(model, node).GetChildren().OfType<Node3D>().Select(child => child.GetMeta("opennv_nif_source_name", "").AsString())
            .First(child => child.StartsWith(node + ":", StringComparison.Ordinal));
        Table.SetTexture(name, "textures/" + Casino.Card(card).Replace('\\', '/'));
    }
    private void ShowCards()
    {
        for (var card = 0; card < 7; card++)
        {
            Part(_dealer, $"Dealer_{card + 1:00}").Visible = card < _shown[2];
            for (var hand = 0; hand < 2; hand++) Part(_hands[hand], HandName(hand, card)).Visible = card < _shown[hand];
        }
        for (var hand = 0; hand < 2; hand++)
            foreach (var arrow in Table.GeometryNames.Where(name => name.StartsWith("Hand1_Arrow", StringComparison.Ordinal)).Order(StringComparer.Ordinal).Skip(hand).Take(1))
                Table.Geometry(arrow).Visible = _game.Hands == 2 && _game.Playing && _game.Active == hand;
    }
    private void Lay(int hand, int card)
    {
        _shown[hand] = card + 1;
        Face(_hands[hand], HandName(hand, card), _game.Hand(hand)[card]);
        Move(_hands[hand], HandName(hand, card));
        Seat.Sound("GAMEBlackJackCardDeal");
        ShowCards();
    }
    private void LayDealer(int card)
    {
        _shown[2] = card + 1;
        Face(_dealer, $"Dealer_{card + 1:00}", _game.Dealer[card]);
        Move(_dealer, $"Dealer_{card + 1:00}");
        Seat.Sound("GAMEBlackJackCardDeal");
        ShowCards();
    }

    private void Deal()
    {
        if (!MayPlay || Stake > Seat.Chips()) return;
        SayNothing();
        Clear();
        Seat.ChangeChips(-Stake);
        _game.Deal(Stake);
        _dealt = true;
        _revealed = false;
        if (_game.Shuffled) Then(() => Seat.Sound("GAMEBlackJackCardShuffle"), .9f);
        Then(() => Lay(0, 0), CardSeconds);
        Then(() => LayDealer(0), CardSeconds);
        Then(() => Lay(0, 1), CardSeconds);
        Then(() => LayDealer(1), CardSeconds + .2f);
        if (!_game.Playing) Finish();
    }

    // Last round's cards go to the side before the next is dealt.
    private void Clear()
    {
        if (!_dealt) return;
        var split = _shown[1] > 0;
        Then(() =>
        {
            Move(_dealer, "Dealer_Discard");
            Move(_hands[0], "Hand1_Discard");
            if (split) Move(_hands[1], "Hand2_Discard");
            Seat.Sound("GAMEBlackJackCardCollect");
        }, 1.3f);
        Then(() =>
        {
            Array.Clear(_shown);
            ShowCards();
        });
    }

    private void Player(Action play, int more = 0, bool may = true)
    {
        if (!_game.Playing || !may || more > Seat.Chips()) return;
        if (more > 0) Seat.ChangeChips(-more);
        play();
        StakeChanged(more > 0 ? 1 : 0);
        Catch();
        if (!_game.Playing) Finish(); else ShowCards();
    }
    private void Catch()
    {
        for (var hand = 0; hand < _game.Hands; hand++) for (var card = _shown[hand]; card < _game.Hand(hand).Count; card++)
        {
            var (to, at) = (hand, card);
            Then(() => Lay(to, at), CardSeconds);
        }
    }
    private void Split()
    {
        var more = _game.Bet(0);
        if (!_game.CanSplit || more > Seat.Chips()) return;
        Seat.ChangeChips(-more);
        _game.Split();
        StakeChanged(1);
        _shown[0] = 1;
        ShowCards();
        Catch();
        if (!_game.Playing) Finish();
    }

    private void Finish()
    {
        Then(() =>
        {
            _revealed = true;
            Face(_dealer, "Dealer_01", _game.Dealer[0]);
            Move(_dealer, "Dealer_Reveal");
            Seat.Sound("GAMEBlackJackCardFlip");
        }, .7f);
        // The turning over repeats itself in the file, so it is held once it is done.
        Then(() => { _dealer.Animation.SampleClampedSourcePose(_dealer.Animation.SequenceRange("Dealer_Reveal").StopTime); });
        for (var card = 2; card < _game.Dealer.Count; card++)
        {
            var at = card;
            Then(() => LayDealer(at), CardSeconds);
        }
        Then(() =>
        {
            Settle(_game.Staked, _game.Returned);
            Seat.Sound(_game.Result == FalloutTableResult.Win ? "GAMEBlackJackWin" : "GAMEBlackJackLose");
            ShowCards();
        }, .3f);
        Then(() => { StakeChanged(0); });
    }

    protected override void Publish()
    {
        base.Publish();
        var free = !Busy;
        var on = _game.Playing;
        var active = on ? _game.Bet(_game.Active) : 0;
        var chips = Seat.Chips();
        if (_dealt && on) Tiles.BindText(Named("BJM_CurrentBetDisplay"), "_X", _game.Staked.ToString(System.Globalization.CultureInfo.InvariantCulture));
        Button("Hit", Text("sHitText"), free && on, on);
        Button("Double_Deal", Text(on ? "sDoubleDownText" : "sDealText"), free && (on ? _game.CanDouble && active <= chips : MayPlay));
        Button("Split_IncreaseBet", Text(on ? "sSplitText" : "sIncreaseBetText"), free && (on ? _game.CanSplit && active <= chips : Stake < Limit));
        Button("Switch_DecreaseBet", Text(on ? "sSwitchHandsText" : "sDecreaseBetText"), free && (on ? _game.CanSwitch : Stake > Math.Max(1, Seat.Least)));
        Button("Surrender_MaxBet", Text(on ? "sSurrenderText" : "sBetMax"), free && (on ? _game.CanSurrender : Stake < Limit));
        Button("Stay_Exit", Text(on ? "sStayText" : "sExit"), free);
        if (on && free && _shown[0] > 0)
        {
            Tiles.Text[Named("BJM_StatusText")] = string.Join("   ", Enumerable.Range(0, _game.Hands).Select(hand => (_game.Hands == 2 && hand == _game.Active ? "> " : "") + FalloutBlackjack.Count(_game.Hand(hand)).Total));
            Tiles.Bind(Named("BJM_StatusText"), "visible", 1);
        }
    }

    protected override bool Pad(JoyButton button)
    {
        var name = button switch { JoyButton.A => "BJM_Hit", JoyButton.X => "BJM_Surrender_MaxBet", JoyButton.Y => "BJM_Double_Deal", JoyButton.B => "BJM_Stay_Exit", _ => null };
        return name is not null && Press(name);
    }
    protected override void SideButton(int way) => Press(way > 0 ? "BJM_Split_IncreaseBet" : "BJM_Switch_DecreaseBet");
    internal object State => new { chips = Seat.Chips(), stake = Stake, playing = _game.Playing, busy = Busy, revealed = _revealed };
}

internal sealed partial class NativeOwnedRouletteMenu : NativeOwnedCasinoMenu
{
    internal const uint Id = 1082;
    private readonly NativeOwnedNifMenuModelHandle _table, _points, _marker, _chip;
    private readonly Node3D _eye, _target, _ballArm, _ball, _wheel;
    private readonly MeshInstance3D[] _wheelParts;
    private readonly Dictionary<string, int> _bets = [];
    private readonly Dictionary<string, Node3D> _stacks = [];
    private readonly (string Name, Vector3 At)[] _spots;
    private string _spot = "D12";
    private int? _number;
    private float _turn, _turnFrom, _turnTo, _spun = -1;

    internal NativeOwnedRouletteMenu(FalloutPluginStack records, NativeCasinoSeat seat, Action close) : base(records, "menus/roulette_menu.xml", Id, "ROM", seat, Models(seat.Casino), close)
    {
        var models = Models(seat.Casino);
        _table = Table.Model(models[0].Path);
        _points = Table.Model(models[1].Path);
        _marker = Table.Model(models[2].Path);
        _chip = Table.Model(models[3].Path);
        _points.Pose.Visible = false;
        _chip.Pose.Visible = false;
        _eye = Part(_table, "Camera01");
        _target = Part(_table, "Camera01.Target");
        _ballArm = Part(_table, "Point01");
        _ball = Part(_table, "Ball");
        _wheel = Part(_table, "Roulette_Wheel");
        _wheelParts = [.. _wheel.GetChildren().OfType<MeshInstance3D>()];
        _spots = [.. FalloutRoulette.Spots.Keys.Select(name => (name, Part(_points, name).Position))];
        // The shipped page starts its status line from a "_x" that nothing ever sets, which counts as the left edge.
        Tiles.Bind(Named("ROM_MainRect"), "_x", 0);
        AddButton("ROM_PlaceBet", () => Act(Place));
        AddButton("ROM_RemoveBet", () => Act(Take));
        AddButton("ROM_FinishBet", () => Act(Spin));
        AddButton("ROM_DecreaseBet", () => ChangeStake(-1));
        AddButton("ROM_IncreaseBet", () => ChangeStake(1));
        AddButton("ROM_ExitButton", () => Act(Go));
        Mark();
    }

    private static (string Path, bool Named)[] Models(FalloutCasino casino) => [(casino.RouletteTable, true), ("terminals/nv_roulette/nv_roulette-points.nif", false),
        ("terminals/nv_roulette/nv_roulette-bet.nif", true), (casino.Chips[6], false)];

    protected override float Slope(float aspect) => .31066018f * aspect;
    protected override void Look() => Table.Camera.GlobalTransform = new Transform3D(Basis.Identity, _eye.GlobalPosition).LookingAt(_target.GlobalPosition, Vector3.Up);
    private void Act(Action action)
    {
        if (!Busy)
        {
            action();
            Refresh();
        }
    }
    private int Staked => _bets.Values.Sum();
    protected override bool Playing => _spun >= 0;
    protected override void StakeChanged(int way) => Seat.Sound(way > 0 ? "GAMERouletteIncreaseBet" : "GAMERouletteDecreaseBet");

    private void Mark()
    {
        _marker.Pose.Position = _spots.First(spot => spot.Name == _spot).At + Vector3.Up * .05f;
        Table.Geometry("Bet_Invalid:0").Visible = !MayPlace;
        Table.Geometry("Bet_Selector:0").Visible = MayPlace;
    }
    private bool MayPlace => !Seat.Banned() && Stake <= Seat.Chips() && Staked + Stake <= Seat.Most;
    private void Place()
    {
        if (!MayPlace)
        {
            Seat.Sound("GAMERouletteInvalidBet");
            return;
        }
        SayNothing();
        Seat.ChangeChips(-Stake);
        _bets[_spot] = _bets.GetValueOrDefault(_spot) + Stake;
        Seat.Sound("GAMERouletteValidBet");
        ShowChips();
        Move(_marker, "Bet");
        Mark();
    }
    private void Take()
    {
        if (!_bets.Remove(_spot, out var back))
        {
            Seat.Sound("GAMERouletteInvalidBet");
            return;
        }
        Seat.ChangeChips(back);
        Seat.Sound("GAMERouletteDecreaseBet");
        ShowChips();
        Mark();
    }
    // Whoever leaves takes along what they have not played.
    private void Go()
    {
        if (Staked is > 0 and var back)
        {
            Seat.ChangeChips(back);
            _bets.Clear();
        }
        Close();
    }
    protected override bool Leave()
    {
        if (!Busy) Go();
        return true;
    }

    private void ShowChips()
    {
        foreach (var (name, at) in _spots)
        {
            var chips = Stacks(_bets.GetValueOrDefault(name)).Sum();
            if (!_stacks.TryGetValue(name, out var stack))
            {
                if (chips == 0) continue;
                stack = (Node3D)_chip.Pose.Duplicate();
                Table.ModelsRoot.AddChild(stack);
                _stacks.Add(name, stack);
            }
            stack.Visible = chips > 0;
            stack.Position = at + Vector3.Up * Raised(chips);
        }
    }

    private void Spin()
    {
        if (_bets.Count == 0)
        {
            Seat.Sound("GAMERouletteInvalidBet");
            return;
        }
        SayNothing();
        var number = FalloutRoulette.Spin(Seat.Fortune, _bets);
        var spin = "Spin_" + (1 + Seat.Fortune.Whole(3));
        var range = _table.Animation.SequenceRange(spin);
        var seconds = range.StopTime - range.StartTime;
        // Where the ball comes to rest is fixed in each of the three spins, so the wheel is turned until the right pocket is there.
        Then(() =>
        {
            Move(_table, spin);
            _table.Animation.SampleClampedSourcePose(range.StopTime);
            var pocket = Pocket();
            Move(_table, spin);
            var away = pocket - (FalloutRoulette.Wheel.ToList().IndexOf(number) + .5f);
            _turnFrom = _turn;
            _turnTo = away * MathF.Tau / FalloutRoulette.Pockets;
            _spun = 0;
            Seat.Sound("GAMERouletteSpin");
        }, seconds);
        Then(() =>
        {
            _spun = -1;
            _number = number;
            var staked = Staked;
            var returned = FalloutRoulette.Returned(_bets, number);
            _bets.Clear();
            ShowChips();
            Settle(staked, returned);
            Mark();
            if (returned > staked) Seat.Sound("GAMERouletteWin");
            GD.Print($"OPENNV_ROULETTE number={FalloutRoulette.Name(number)} pocket={Pocket():f2}");
        }, .3f);
    }

    /// <summary>Which pocket of the wheel the ball is over, counted along the wheel, before the wheel is turned to suit the number.</summary>
    private float Pocket()
    {
        // The picture around the wheel begins a little before the wheel's own front, and runs the way its angle grows seen from above.
        var at = _wheel.GlobalTransform.AffineInverse() * _ball.GlobalPosition;
        var angle = MathF.Atan2(-at.Z, at.X);
        return Mathf.PosMod(angle / MathF.Tau + .0419f, 1) * FalloutRoulette.Pockets;
    }

    protected override void Play(float seconds)
    {
        if (_spun < 0) return;
        // The turn is made while the wheel is fastest, where it cannot be told from the spin itself.
        _spun += seconds;
        var done = Mathf.SmoothStep(0, 1, Math.Clamp((_spun - .4f) / 5, 0, 1));
        _turn = Mathf.LerpAngle(_turnFrom, _turnTo, done);
        foreach (var part in _wheelParts) part.Rotation = new(0, _turn, 0);
    }

    protected override void Publish()
    {
        base.Publish();
        var free = !Busy;
        var total = Named("ROM_TotalBetDisplay");
        Tiles.BindText(total, "_Value", Text("sTotalBetText"));
        Tiles.BindText(total, "_X", Staked.ToString(System.Globalization.CultureInfo.InvariantCulture));
        Button("PlaceBet", Text("sPlaceBetText"), free && MayPlace);
        Button("RemoveBet", Text("sRemoveBetText"), free && _bets.ContainsKey(_spot));
        Button("FinishBet", Text("sFinsihBetText"), free && _bets.Count != 0);
        Button("DecreaseBet", Text("sDecreaseBetText"), free && Stake > Math.Max(1, Seat.Least));
        Button("IncreaseBet", Text("sIncreaseBetText"), free && Stake < Limit);
        Button("ExitButton", Text("sExit"), free);
        _marker.Pose.Visible = free;
        Mark();
    }

    protected override bool OnInput(InputEvent input)
    {
        if (Busy) return false;
        var step = input switch
        {
            InputEventKey { Pressed: true, Keycode: Key.Left } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadLeft } => new Vector2(-1, 0),
            InputEventKey { Pressed: true, Keycode: Key.Right } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadRight } => new Vector2(1, 0),
            InputEventKey { Pressed: true, Keycode: Key.Up } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadUp } => new Vector2(0, -1),
            InputEventKey { Pressed: true, Keycode: Key.Down } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadDown } => new Vector2(0, 1),
            _ => Vector2.Zero,
        };
        if (step != Vector2.Zero)
        {
            var from = _spots.First(spot => spot.Name == _spot).At;
            // The nearest place that lies more that way than aside.
            var next = _spots.Where(spot => spot.Name != _spot).Select(spot => (spot.Name, Away: new Vector2(spot.At.X - from.X, spot.At.Z - from.Z)))
                .Where(spot => spot.Away.Dot(step) > .1f && MathF.Abs(spot.Away.Cross(step)) <= spot.Away.Dot(step) * 1.01f).OrderBy(spot => spot.Away.Length() + MathF.Abs(spot.Away.Cross(step))).FirstOrDefault();
            if (next.Name is not null)
            {
                _spot = next.Name;
                Refresh();
            }
            return true;
        }
        if (input is InputEventMouseMotion or InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left or MouseButton.Right } && Under(((InputEventMouse)input).Position) is { } under)
        {
            if (_spot != under)
            {
                _spot = under;
                Refresh();
            }
            if (input is InputEventMouseButton click)
            {
                Act(click.ButtonIndex == MouseButton.Left ? Place : Take);
                return true;
            }
            return false;
        }
        if (input is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelUp or MouseButton.WheelDown } wheel)
        {
            ChangeStake(wheel.ButtonIndex == MouseButton.WheelUp ? 1 : -1);
            return true;
        }
        return base.OnInput(input);
    }

    // The place on the cloth that the mouse points at, unless something of the panel is in the way.
    private string? Under(Vector2 mouse)
    {
        if (GetChildren().OfType<NativeOwnedTileTarget>().Any(button => button.Visible && button.GetGlobalRect().HasPoint(mouse))) return null;
        var from = Table.Camera.ProjectRayOrigin(mouse);
        var along = Table.Camera.ProjectRayNormal(mouse);
        if (along.Y >= -.01f) return null;
        var at = from - along * (from.Y / along.Y);
        var near = _spots.MinBy(spot => spot.At.DistanceSquaredTo(at));
        return near.At.DistanceTo(at) < 4 ? near.Name : null;
    }

    protected override bool Pad(JoyButton button)
    {
        var name = button switch { JoyButton.A => "ROM_PlaceBet", JoyButton.X => "ROM_FinishBet", JoyButton.Y => "ROM_RemoveBet", JoyButton.B => "ROM_ExitButton", _ => null };
        return name is not null && Press(name);
    }
    internal object State => new { chips = Seat.Chips(), stake = Stake, bets = _bets, number = _number, busy = Busy };
}

internal sealed partial class NativeOwnedSlotMachineMenu : NativeOwnedCasinoMenu
{
    internal const uint Id = 1080;
    private const float SpinSeconds = 4.4f;
    private readonly NativeOwnedNifMenuModelHandle _machine;
    private readonly NativeOwnedNifMenuModelHandle[] _reels;
    private readonly MeshInstance3D[][] _faces;
    private readonly float[] _from = new float[3], _to = new float[3], _at = new float[3];
    private readonly float _front;
    private float _spun = -1;
    private bool _board;

    internal NativeOwnedSlotMachineMenu(FalloutPluginStack records, NativeCasinoSeat seat, Action close) : base(records, "menus/slot_machine_menu.xml", Id, "SMM", seat, Models(seat.Casino), close)
    {
        var models = Models(seat.Casino);
        _machine = Table.Model(models[0].Path);
        _reels = [.. models.Skip(1).Select(model => Table.Model(model.Path))];
        _faces = [.. _reels.Select(reel => reel.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Where(mesh => mesh.GetMeta("opennv_nif_source_name", "").AsString().Contains(':')).ToArray())];
        foreach (var reel in _reels)
        {
            Move(reel, "Forward");
            reel.Animation.SampleClampedSourcePose(reel.Animation.SequenceRange("Forward").StopTime);
        }
        Move(_machine, "Payout_Out");
        _machine.Animation.SampleClampedSourcePose(_machine.Animation.SequenceRange("Payout_Out").StopTime);
        // Of all the places where a picture may come to rest, the one that faces the player when the reel's own motion ends.
        var axis = (Node3D)_faces[0][0].GetParent();
        _front = Enumerable.Range(0, 28).Select(face => FirstFace + face * FaceWidth).MaxBy(angle => (axis.Basis * new Vector3(MathF.Cos(angle), 0, -MathF.Sin(angle))).Z);
        for (var reel = 0; reel < 3; reel++)
        {
            _at[reel] = Angle(reel == 0 ? 2 : reel == 1 ? 1 : 0);
            Turn(reel);
        }
        AddButton("SMM_Spin", Spin);
        AddButton("SMM_IncreaseBet", () => ChangeStake(1));
        AddButton("SMM_DecreaseBet", () => ChangeStake(-1));
        AddButton("SMM_BetMax", MaximumStake);
        AddButton("SMM_PayoutList", Board);
        AddButton("SMM_ExitButton", () =>
        {
            if (!Busy) Close();
        });
    }

    // Around the reel's own axis a picture and a blank follow one another, twice over, the first picture in the middle of this face.
    private const float FaceWidth = MathF.Tau / 28, FirstFace = -33.571f * MathF.PI / 180;
    // The pictures on the reel are numbered by their files; the casino lists them in the order that the board pays them.
    private static readonly int[] OnReel = [0, 1, 2, 3, 5, 6, 4];

    private static (string Path, bool Named)[] Models(FalloutCasino casino) => [(casino.SlotMachine, true), ("terminals/nv_slotmachine/nv_slotmachine-reel01.nif", false),
        ("terminals/nv_slotmachine/nv_slotmachine-reel02.nif", false), ("terminals/nv_slotmachine/nv_slotmachine-reel03.nif", false)];

    protected override float Slope(float aspect) => .30f * aspect;
    // The machine's file has no camera of its own.
    protected override void Look() => Table.Camera.GlobalTransform = new Transform3D(Basis.Identity, new(-3, 31, 58)).LookingAt(new(-1, 22, 0), Vector3.Up);
    protected override bool Playing => _spun >= 0;

    private float Angle(int symbol) => _front - (FirstFace + (symbol == FalloutSlotMachine.Blank ? 1 : OnReel[symbol] * 2) * FaceWidth);
    private void Turn(int reel)
    {
        foreach (var face in _faces[reel]) face.Basis = new Basis(Vector3.Up, _at[reel]) * Basis.FromScale(face.Basis.Scale);
    }

    protected override void StakeChanged(int way) => Seat.Sound(way < 0 ? "GAMESlotsDecreaseBet" : Stake >= Limit ? "GAMESlotsIncreaseBet03" : Stake > Limit / 2 ? "GAMESlotsIncreaseBet02" : "GAMESlotsIncreaseBet01");
    private void Board()
    {
        if (Busy) return;
        _board = !_board;
        Move(_machine, _board ? "Payout_In" : "Payout_Out");
        Then(() => { }, .7f);
    }

    private void Spin()
    {
        if (Busy || !MayPlay || Stake > Seat.Chips()) return;
        if (_board) Board();
        SayNothing();
        var stake = Stake;
        Seat.ChangeChips(-stake);
        var reels = FalloutSlotMachine.Spin(Casino, Seat.Fortune);
        Then(() =>
        {
            Move(_machine, "Forward");
            Seat.Sound("GAMESlotsPullLever");
        }, .7f);
        Then(() =>
        {
            Move(_machine, "Backward");
            _spun = 0;
            for (var reel = 0; reel < 3; reel++)
            {
                _from[reel] = _at[reel];
                _to[reel] = Angle(reels[reel]);
                Move(_reels[reel], "Forward");
            }
        }, SpinSeconds);
        Then(() =>
        {
            _spun = -1;
            var pays = FalloutSlotMachine.Pays(reels);
            Settle(stake, stake * pays);
            Seat.Sound(pays >= 40 ? "GAMESlotsWinJackpot" : pays >= 10 ? "GAMESlotsWinMed" : pays > 0 ? "GAMESlotsWinSmall" : "GAMESlotsLose");
            GD.Print($"OPENNV_SLOTS reels={string.Join(',', reels)} pays={pays}");
        }, .3f);
    }

    protected override void Play(float seconds)
    {
        if (_spun < 0) return;
        _spun += seconds;
        var done = Mathf.SmoothStep(0, 1, Math.Clamp((_spun - .5f) / 1.5f, 0, 1));
        for (var reel = 0; reel < 3; reel++)
        {
            _at[reel] = Mathf.LerpAngle(_from[reel], _to[reel], done);
            Turn(reel);
        }
    }

    protected override void Publish()
    {
        base.Publish();
        var free = !Busy;
        Button("Spin", Text("sSpinText"), free && MayPlay && Stake <= Seat.Chips());
        Button("IncreaseBet", Text("sIncreaseBetText"), free && Stake < Limit);
        Button("DecreaseBet", Text("sDecreaseBetText"), free && Stake > Math.Max(1, Seat.Least));
        Button("BetMax", Text("sBetMax"), free && Stake < Limit);
        Button("PayoutList", Text("sPayoutListText"), free);
        Button("ExitButton", Text("sExit"), free);
    }

    protected override bool Pad(JoyButton button)
    {
        var name = button switch { JoyButton.A => "SMM_Spin", JoyButton.X => "SMM_BetMax", JoyButton.Y => "SMM_PayoutList", JoyButton.B => "SMM_ExitButton", _ => null };
        return name is not null && Press(name);
    }
    internal object State => new { chips = Seat.Chips(), stake = Stake, busy = Busy };
}
