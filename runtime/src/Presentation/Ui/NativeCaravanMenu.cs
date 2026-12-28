using System.Globalization;
using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>What the Caravan table needs of the world around it: who sits there, how the two have fared so far, and the sounds.</summary>
internal sealed record NativeCaravanSeat(string Opponent, string Player, Func<(int Won, int Lost)> Score, Action<string> Sound);

/// <summary>
/// A game of Caravan at the game's own table: first the bids, then the building of a deck, the game itself and what came of it. The panels come from
/// the menu's layout files and the cards from their own pictures; the rules belong to the session.
/// </summary>
internal sealed partial class NativeCaravanMenu : NativeOwnedServiceMenu
{
    internal const uint SourceMenuId = 1083;
    private enum Stage { Bet, Deck, Play, Results }
    private enum Choice { Card, Place, Track }
    private static readonly (Stage Stage, string Panel)[] Panels = [(Stage.Bet, "CBM_MainRect"), (Stage.Deck, "CDM_MainRect"), (Stage.Play, "CDG_MainRect"), (Stage.Results, "CRM_MainRect")];
    private const float OpponentSeconds = .8f;
    private readonly FalloutCaravanSession _session;
    private readonly NativeCaravanSeat _seat;
    private readonly Queue<(Action Do, float Seconds)> _next = [];
    private readonly List<FalloutCaravanMatch.Card> _deck;
    private readonly FalloutCaravanMatch.Card[] _collection;
    private readonly int[] _at = new int[2];
    private float _wait = -1;
    private Stage _stage;
    private Choice _choice;
    private int _row = 1, _card, _track;
    private bool _forfeiting;
    private Spot? _spot;

    internal NativeCaravanMenu(FalloutPluginStack records, string path, FalloutCaravanSession session, NativeCaravanSeat seat, Action close)
        : base(records, path, SourceMenuId, close)
    {
        _session = session;
        _seat = seat;
        _deck = [.. session.FirstDeck()];
        Table = Build();
        _collection = [.. session.Collection.OrderBy(card => Pictures(card.Identity.Form).Back, StringComparer.OrdinalIgnoreCase).ThenBy(card => card.Suit).ThenBy(card => card.Kind).ThenBy(card => card.Number)];
        if (Others.Length == 0) _row = 0;
        AddRandomButton();
        AddNames();
        AddButton("CBM_AutoMatchButton", () => Bid(session.Betting.Match));
        AddButton("CBM_RaiseButton", () => Bid(session.Betting.Raise));
        AddButton("CBM_AcceptButton", () => Act(AcceptBid));
        var exit = AddButton("CBM_ExitButton", Close);
        exit.SetMeta("opennv_source_choice_kind", "caravan-back");
        exit.SetMeta("opennv_source_choice_id", "exit");
        exit.SetMeta("opennv_source_choice_menu", "caravan");
        exit.SetMeta("opennv_source_choice_goodbye", true);
        AddButton("CDM_AddButton", () => Act(AddCard));
        AddButton("CDM_RemoveButton", () => Act(RemoveCard));
        AddButton("CDM_PlayButton", () => Act(StartGame));
        AddButton("CDM_RandomButton", () => Act(RandomDeck));
        AddButton("CDM_CaravanDeckButton", () => Act(() => Turn(0)));
        AddButton("CDM_AllCardsButton", () => Act(() => Turn(1)));
        AddButton("CGM_SelectCardButton", () => Act(Confirm));
        AddButton("CGM_DiscardCardButton", () => Act(Discard));
        AddButton("CGM_DiscardTrackButton", () => Act(ChooseTrack));
        AddButton("CGM_ForfeitGameButton", () => Act(StepBack));
        ShowStage();
    }

    private bool Busy => _wait > 0 || _next.Count != 0;
    private void Then(Action action, float seconds = 0) => _next.Enqueue((action, seconds));
    private void Act(Action action)
    {
        if (!Busy)
        {
            action();
            Refresh();
        }
    }
    private bool PlayersTurn => _stage == Stage.Play && !Busy && !_session.Finished && _session.Match is { CurrentPlayer: 0 };
    private IReadOnlyList<FalloutCaravanMatch.Card> Hand => _session.Match?.Hand(0) ?? [];
    private FalloutCaravanMatch.Card? Chosen => _card < Hand.Count ? Hand[_card] : null;
    // What may still be put into the deck: every card that is not in it already.
    private FalloutCaravanMatch.Card[] Others => [.. _collection.Where(card => !_deck.Contains(card))];

    /// <summary>The layout has no button for a deck by chance, so one like the others is put above "play".</summary>
    private void AddRandomButton()
    {
        var play = Named("CDM_PlayButton");
        var tile = new XElement(play);
        tile.SetAttributeValue("name", "CDM_RandomButton");
        play.AddAfterSelf(tile);
        Tiles.Forget([tile]);
        Tiles.BindText(tile, "string", Text("sRandom"));
        Tiles.BindText(tile, "_PCButtonText", Text("sPCMenuHintR"));
        Tiles.Bind(tile, "_xbox_button", 0);
        Tiles.Bind(tile, "_y", -50);
        // Three of these files' widths name their neighbours in a way that cannot be read; a button is as wide as its words.
        foreach (var name in (string[])["CDM_AddButton", "CDM_RemoveButton", "CDM_PlayButton", "CDM_RandomButton"]) Fit(Named(name));
        Tiles.Bind(Named("CDM_NavigateButton"), "_x", 0);
        Tiles.Bind(Named("CDM_Scrollbar"), "visible", 0);
        Tiles.Text[Named("CGM_NetTotalTitle")] = Text("sNetTotalText");
    }
    private void Fit(XElement tile) => Tiles.Bind(tile, "width", Tiles.Number(Within(tile, "button_text"), "width") + Tiles.Number(tile, "_horbuf"));

    /// <summary>Whose cards the two numbers beside the decks count, and a line under a caravan that is sold.</summary>
    private void AddNames()
    {
        foreach (var (rect, name) in (ReadOnlySpan<(string, string)>)[("CGM_NPCCardNum", _seat.Opponent), ("CGM_PlayerCardNum", _seat.Player)])
        {
            var text = new XElement(Named(rect).Elements("text").Single());
            text.SetAttributeValue("name", rect + "Name");
            text.SetElementValue("y", "-32");
            Named(rect).Add(text);
            Tiles.Forget([text]);
            Tiles.Text[text] = name;
        }
        for (var lane = 0; lane < 6; lane++)
        {
            var line = new XElement("image", new XAttribute("name", "OpenNVSold" + lane), new XElement("filename", @"Interface\Shared\Line\solid.dds"), new XElement("texatlas", @"Interface\InterfaceShared.tai"),
                new XElement("x", "-46"), new XElement("y", "34"), new XElement("width", "46"), new XElement("height", "4"));
            Named(TotalTile(lane)).Add(line);
            Tiles.Forget([line]);
        }
    }
    private static string TotalTile(int lane) => lane < 3 ? $"CGM_PlayerTrack{lane + 1}" : $"CGM_NPCTrack{lane - 2}";

    private void ShowStage()
    {
        foreach (var (stage, panel) in Panels) Tiles.Bind(Named(panel), "visible", stage == _stage ? 1 : 0);
        ShowPieces();
    }

    // The bids.
    private void Bid(Action bid)
    {
        if (Busy) return;
        var before = _session.Betting.Own;
        bid();
        if (_session.Betting.Own == before) return;
        _seat.Sound("GAMECaravanFundsDrop");
        ShowMoney();
        Table.RefreshLighting();
        Refresh();
    }
    private void AcceptBid()
    {
        if (!_session.Betting.CanAccept) return;
        _seat.Sound("GAMECaravanConfirmAddToTrack");
        _stage = Stage.Deck;
        ShowStage();
        Travel("Bet_to_Deck");
    }

    // The deck.
    private void AddCard()
    {
        var others = Others;
        if (others.Length == 0) return;
        var card = others[_at[1]];
        if (!FalloutCaravanDeckRules.MayAdd(_deck, card))
        {
            _seat.Sound("GAMECaravanInvalidStackLocation");
            return;
        }
        _seat.Sound("GAMECaravanAddRemove");
        Then(() => TurnOver(1), .5f);
        Then(() =>
        {
            _deck.Add(card);
            _at[0] = _deck.Count - 1;
            ShowRows();
        });
    }
    private void RemoveCard()
    {
        if (_deck.Count == 0) return;
        var card = _deck[_at[0]];
        _seat.Sound("GAMECaravanAddRemove");
        Then(() => TurnOver(0), .5f);
        Then(() =>
        {
            _deck.Remove(card);
            _at[1] = Math.Max(0, Array.IndexOf(Others, card));
            ShowRows();
        });
    }
    private void RandomDeck()
    {
        var deck = _session.RandomDeck();
        if (deck.Count == 0)
        {
            _seat.Sound("GAMECaravanInvalidStackLocation");
            return;
        }
        _seat.Sound("GAMECaravanChangeDeck");
        _deck.Clear();
        _deck.AddRange(deck);
        _at[0] = _at[1] = 0;
        ShowRows();
    }
    private void Turn(int row)
    {
        if (_row == row) return;
        _row = row;
        _seat.Sound("GAMECaravanChangeDeck");
    }
    private void Browse(int way)
    {
        // Whoever keeps the key down does not wait for the cards.
        while (_next.TryDequeue(out var step)) step.Do();
        var count = _row == 0 ? _deck.Count : Others.Length;
        var to = Math.Clamp(_at[_row] + way, 0, Math.Max(0, count - 1));
        if (to == _at[_row]) return;
        var row = _row;
        _seat.Sound("GAMECaravanNavigate");
        if (Math.Abs(way) == 1)
        {
            _wait = 0;
            Then(() => Step(row, way), .33f);
        }
        Then(() =>
        {
            _at[row] = to;
            ShowRows();
        });
        Refresh();
    }
    private void StartGame()
    {
        if (!FalloutCaravanDeckRules.Allowed(_deck))
        {
            _seat.Sound("GAMECaravanInvalidStackLocation");
            return;
        }
        _session.Start([.. _deck.Select(card => card.Identity)], _session.Betting.Own);
        _stage = Stage.Play;
        _seat.Sound("GAMECaravanStartMatch");
        Tiles.Bind(Named("CDM_MainRect"), "visible", 0);
        Then(Sweep, 1.1f);
        Then(() =>
        {
            ShowStage();
            Travel("Deck_to_Play");
        });
        Then(Deal, 2.4f);
        Then(() =>
        {
            ShowHand(0);
            ShowHand(1);
        });
    }

    // The game.
    private sealed record Spot(FalloutCaravanSession.Move Move, Vector3 At);
    private IReadOnlyList<Spot> Spots => Chosen is not { } card ? [] : [.. _session.LegalMoves()
        .Where(move => move.Card == card.Identity && move.Kind is FalloutCaravanSession.ActionKind.Number or FalloutCaravanSession.ActionKind.Modifier)
        .Select(move => (Move: move, At: PlaceOf(move))).Where(spot => spot.At is not null).Select(spot => new Spot(spot.Move, spot.At!.Value.Origin))];

    private void Confirm()
    {
        if (!PlayersTurn) return;
        _forfeiting = false;
        switch (_choice)
        {
            case Choice.Card:
                var spots = Spots;
                if (spots.Count == 0)
                {
                    _seat.Sound("GAMECaravanInvalidStackLocation");
                    return;
                }
                _choice = Choice.Place;
                _spot = spots[0];
                _seat.Sound("GAMECaravanEnterRange");
                break;
            case Choice.Place when _spot is { } spot:
                _seat.Sound("GAMECaravanConfirmAddToTrack");
                Do(spot.Move);
                break;
            case Choice.Track:
                _seat.Sound("GAMECaravanConfirmAddToTrack");
                Do(new(FalloutCaravanSession.ActionKind.Disband, Caravan: _track));
                break;
        }
    }
    private void Discard()
    {
        if (!PlayersTurn || _choice != Choice.Card || Chosen is not { } card || !_session.Match!.MayDiscard) return;
        Do(new(FalloutCaravanSession.ActionKind.Discard, card.Identity));
    }
    private int[] Tracks => _session.Match is { CurrentPhase: FalloutCaravanMatch.Phase.Playing } match ? [.. Enumerable.Range(0, 3).Where(lane => match.Lane(0, lane).Entries.Count != 0)] : [];
    private void ChooseTrack()
    {
        if (!PlayersTurn) return;
        if (_choice == Choice.Track)
        {
            Confirm();
            return;
        }
        if (_choice != Choice.Card || Tracks is not [var first, ..]) return;
        _choice = Choice.Track;
        _track = first;
        _forfeiting = false;
        _seat.Sound("GAMECaravanToggleTrack");
    }
    private void StepBack()
    {
        if (_choice != Choice.Card)
        {
            _choice = Choice.Card;
            _spot = null;
            _seat.Sound("GAMECaravanExitRange");
            return;
        }
        if (_session.Finished) return;
        // Giving up costs the stake, so it is asked for twice.
        if (!_forfeiting)
        {
            _forfeiting = true;
            return;
        }
        _session.Forfeit();
        Then(ShowResult);
    }
    private void Do(FalloutCaravanSession.Move move)
    {
        _choice = Choice.Card;
        _spot = null;
        _session.Play(move);
        Follow();
    }
    private void OpponentPlays()
    {
        _session.PlayOpponent();
        Follow();
    }
    private void ShowResult()
    {
        _stage = Stage.Results;
        _seat.Sound(_session.PlayerWon ? "GAMECaravanWin" : "GAMECaravanLose");
        ShowStage();
        GD.Print($"OPENNV_CARAVAN_RESULT won={_session.PlayerWon} wager={_session.Wager} last={_session.LastAction}");
    }

    public override void _Process(double delta) => Try(() =>
    {
        var seconds = (float)delta;
        var was = _wait > 0;
        _wait -= seconds;
        var did = false;
        while (_wait <= 0 && _next.TryDequeue(out var step))
        {
            _wait = step.Seconds;
            step.Do();
            did = true;
        }
        if (_wait <= 0) _wait = -1;
        MovePieces(seconds);
        Look();
        if (_stage == Stage.Play && !Busy && !_session.Finished && _session.Match is { CurrentPlayer: 1 })
        {
            Then(() => { }, OpponentSeconds);
            Then(OpponentPlays);
        }
        if (did || was && _wait <= 0)
        {
            Table.RefreshLighting();
            Refresh();
        }
    });

    protected override void Publish()
    {
        FitTable();
        void Value(string tile, string words) => Tiles.BindText(Named(tile), "_Value", words);
        void Button(string tile, bool may, string? words = null)
        {
            Tiles.Bind(Named(tile), "target", may ? 1 : 0);
            if (words is not null) Tiles.BindText(Named(tile), "string", words);
        }
        static string Number(long number) => number.ToString(CultureInfo.InvariantCulture);
        var bids = _session.Betting;
        var purse = _session.Purse;
        var free = !Busy;
        switch (_stage)
        {
            case Stage.Bet:
                Tiles.BindText(Named("CBM_NPCBetDisplay"), "string", _seat.Opponent);
                Value("CBM_NPCBetDisplay", Number(bids.Offered));
                Value("CBM_PlayerBetDisplay", Number(bids.Own));
                Value("CBM_TotalFundsDisplay", Number(_session.PlayerCurrency));
                Button("CBM_AutoMatchButton", free && bids.CanMatch);
                Button("CBM_RaiseButton", free && bids.CanRaise);
                Button("CBM_AcceptButton", free && bids.CanAccept);
                break;
            case Stage.Deck:
                var others = Others;
                string Where(string setting, int row, int count) => $"{(_row == row ? "> " : "")}{Text(setting)}  {(count == 0 ? 0 : _at[row] + 1)}/{count}";
                Value("CDM_CardsInDeckDisplay", Number(_deck.Count));
                Value("CDM_TotalCardsDisplay", Number(_collection.Length));
                Button("CDM_CaravanDeckButton", free, Where("sCaravanDeckText", 0, _deck.Count));
                Button("CDM_AllCardsButton", free, Where("sAllCardsText", 1, others.Length));
                Button("CDM_AddButton", free && others.Length != 0 && FalloutCaravanDeckRules.MayAdd(_deck, others[Math.Min(_at[1], others.Length - 1)]));
                Button("CDM_RemoveButton", free && _deck.Count != 0);
                Button("CDM_PlayButton", free && FalloutCaravanDeckRules.Allowed(_deck));
                Button("CDM_RandomButton", free);
                break;
            case Stage.Play when _session.Match is { } match:
                var turn = PlayersTurn;
                var choosing = _choice != Choice.Card;
                Value("CGM_AnteDisplay", Number(2L * _session.Wager));
                Value("CGM_NetTotalDisplay", Number((long)purse.Winnings - purse.Losses));
                Value("CGM_WinLossDisplay", Score());
                Value("CGM_NPCCardNum", Number(match.Remaining(1)));
                Value("CGM_PlayerCardNum", Number(match.Remaining(0)));
                foreach (var (rect, player) in (ReadOnlySpan<(string, int)>)[("CGM_NPCCardNumName", 1), ("CGM_PlayerCardNumName", 0)]) Tiles.Bind(Named(rect), "alpha", match.CurrentPlayer == player ? 255 : 90);
                Button("CGM_SelectCardButton", turn && (choosing || Spots.Count != 0), Text(_choice switch { Choice.Place => "sPlaceCardText", Choice.Track => "sDiscardSelectedText", _ => "sSelectCardText" }));
                Button("CGM_DiscardCardButton", turn && !choosing && match.MayDiscard);
                Button("CGM_DiscardTrackButton", turn && _choice != Choice.Place && Tracks.Length != 0);
                Button("CGM_ForfeitGameButton", free, choosing ? Text("sCancel") : Text("sForfeitGameText") + (_forfeiting ? "?" : ""));
                PublishTotals();
                break;
            case Stage.Results:
                Value("CRM_NPCBetDisplay", Number(purse.Winnings));
                Value("CRM_Losses", Number(purse.Losses));
                Value("CRM_WinLoss", Score());
                Value("CRM_LargestWinning", Number(purse.LargestPot));
                Tiles.BindText(Named("CRM_Info"), "string", Result());
                break;
        }
        PublishPieces();
    }
    private string Score()
    {
        var (won, lost) = _seat.Score();
        return $"{won}/{lost}";
    }
    private string Result()
    {
        var words = Text(_session.PlayerWon ? "sCaravanYouWinText" : "sCaravanYouLoseText");
        var sum = _session.Wager.ToString(CultureInfo.InvariantCulture);
        var place = words.IndexOf('%', StringComparison.Ordinal);
        return $"{(place < 0 ? $"{words} {sum}" : words[..place] + sum + words[Math.Min(words.Length, place + 2)..])}\n{Text("sCaravanPressAnyKeyText")}";
    }

    /// <summary>The totals stand before the names that are painted on the table, red when a caravan carries too much and underlined when it is sold.</summary>
    private void PublishTotals()
    {
        foreach (var rect in (string[])["CGM_NPCTrackRect", "CGM_PlayerTrackRect"]) Tiles.Bind(Named(rect), "visible", 1);
        for (var lane = 0; lane < 6; lane++)
        {
            // What the player sees on the table is counted, so a number changes when the card has come to its place.
            var total = FalloutCaravanSession.Total(_shown[lane]);
            var other = FalloutCaravanSession.Total(_shown[(lane + 3) % 6]);
            var tile = Named(TotalTile(lane));
            var at = OnPanel(lane) - Tiles.Position(tile.Parent!);
            var text = tile.Elements("text").Single();
            Tiles.BindText(tile, "_Value", total == 0 ? "" : total.ToString(CultureInfo.InvariantCulture));
            Tiles.Bind(tile, "x", at.X);
            Tiles.Bind(tile, "y", at.Y - 20);
            var heavy = total > FalloutCaravanRules.MostSold;
            Tiles.Bind(text, "brightness", heavy ? -1 : 255);
            if (heavy)
            {
                Tiles.Bind(text, "red", 255);
                Tiles.Bind(text, "green", 40);
                Tiles.Bind(text, "blue", 30);
            }
            Tiles.Bind(Named("OpenNVSold" + lane), "visible", FalloutCaravanRules.ResolveSale(total, other) == FalloutCaravanRules.Sale.First ? 1 : 0);
        }
    }

    protected override bool Leave()
    {
        if (_stage == Stage.Play)
        {
            if (!Busy)
            {
                StepBack();
                Refresh();
            }
            return true;
        }
        Close();
        return true;
    }

    protected override bool OnInput(InputEvent input)
    {
        if (_stage == Stage.Results)
        {
            if (!Busy && input is InputEventKey { Pressed: true, Echo: false } or InputEventJoypadButton { Pressed: true } or InputEventMouseButton { Pressed: true })
            {
                Close();
                return true;
            }
            return false;
        }
        var button = input switch
        {
            InputEventKey { Pressed: true, Echo: false } key => key.Keycode switch { Key.W or Key.Enter or Key.KpEnter => 0, Key.A => 1, Key.F => 2, Key.R => 3, Key.Q => 4, Key.E => 5, _ => -1 },
            InputEventJoypadButton { Pressed: true } pad => pad.ButtonIndex switch { JoyButton.A => 0, JoyButton.X => 1, JoyButton.Y => 2, JoyButton.B => 3, JoyButton.LeftShoulder => 6, JoyButton.RightShoulder => 7, _ => -1 },
            InputEventJoypadMotion { Axis: JoyAxis.TriggerLeft or JoyAxis.TriggerRight } trigger => Pulled(trigger) is var way && way == 0 ? -1 : way < 0 ? 4 : 5,
            _ => -1,
        };
        if (button >= 0 && NameOf(button, input is InputEventJoypadButton) is { } name) return Press(name);
        if (_stage == Stage.Deck && button == 3)
        {
            Close();
            return true;
        }
        if (_stage == Stage.Deck && button is 4 or 5 or 7)
        {
            if (button == 7) Act(() => Turn(1 - _row)); else Browse(button == 4 ? -6 : 6);
            return true;
        }
        var step = input switch
        {
            InputEventKey { Pressed: true, Keycode: Key.Left } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadLeft } => new Vector2(-1, 0),
            InputEventKey { Pressed: true, Keycode: Key.Right } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadRight } => new Vector2(1, 0),
            InputEventKey { Pressed: true, Keycode: Key.Up } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadUp } => new Vector2(0, -1),
            InputEventKey { Pressed: true, Keycode: Key.Down } or InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.DpadDown } => new Vector2(0, 1),
            InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelUp } => new Vector2(-1, 0),
            InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelDown } => new Vector2(1, 0),
            _ => Vector2.Zero,
        };
        if (step != Vector2.Zero)
        {
            Go(step);
            return true;
        }
        return input is InputEventMouse mouse && Point(mouse);
    }

    // The keys and the pad's buttons as the layout names them for each panel. A pad's fourth button leaves the building of the deck, where the key builds one by chance.
    private string? NameOf(int button, bool pad) => (_stage, button) switch
    {
        (Stage.Bet, 0) => "CBM_AutoMatchButton",
        (Stage.Bet, 1) => "CBM_RaiseButton",
        (Stage.Bet, 2) => "CBM_AcceptButton",
        (Stage.Bet, 3) => "CBM_ExitButton",
        (Stage.Deck, 0) => "CDM_AddButton",
        (Stage.Deck, 1) => "CDM_RemoveButton",
        (Stage.Deck, 2) => "CDM_PlayButton",
        (Stage.Deck, 6) => "CDM_RandomButton",
        (Stage.Deck, 3) when !pad => "CDM_RandomButton",
        (Stage.Play, 0) => "CGM_SelectCardButton",
        (Stage.Play, 3) => "CGM_ForfeitGameButton",
        (Stage.Play, 4) => "CGM_DiscardCardButton",
        (Stage.Play, 5) => "CGM_DiscardTrackButton",
        _ => null,
    };
    private readonly HashSet<JoyAxis> _pulled = [];
    private int Pulled(InputEventJoypadMotion motion)
    {
        if (motion.AxisValue <= .5f)
        {
            _pulled.Remove(motion.Axis);
            return 0;
        }
        return _pulled.Add(motion.Axis) ? motion.Axis == JoyAxis.TriggerLeft ? -1 : 1 : 0;
    }

    private void Go(Vector2 step)
    {
        if (_stage == Stage.Deck)
        {
            if (step.X != 0) Browse((int)step.X); else Act(() => Turn(step.Y < 0 ? 0 : 1));
            return;
        }
        if (!PlayersTurn) return;
        _forfeiting = false;
        switch (_choice)
        {
            case Choice.Card when step.X != 0 && Hand.Count != 0:
                _card = Mathf.PosMod(_card + (int)step.X, Hand.Count);
                _seat.Sound("GAMECaravanSwitchCard");
                break;
            case Choice.Track when step.X != 0:
                var tracks = Tracks;
                _track = tracks[Mathf.PosMod(Array.IndexOf(tracks, _track) + (int)step.X, tracks.Length)];
                _seat.Sound("GAMECaravanToggleTrack");
                break;
            case Choice.Place when _spot is { } spot:
                // The nearest place that lies more that way than aside.
                var next = Spots.Where(other => other.Move != spot.Move).Select(other => (Spot: other, Away: new Vector2(other.At.X - spot.At.X, other.At.Z - spot.At.Z)))
                    .Where(other => other.Away.Dot(step) > .1f && MathF.Abs(other.Away.Cross(step)) <= other.Away.Dot(step) * 1.5f).OrderBy(other => other.Away.Length() + MathF.Abs(other.Away.Cross(step))).FirstOrDefault();
                if (next.Spot is null) return;
                _spot = next.Spot;
                _seat.Sound("GAMECaravanToggleTrack");
                break;
        }
        Refresh();
    }

    /// <summary>The mouse chooses what it points at and does with a click what the first button would.</summary>
    private bool Point(InputEventMouse mouse)
    {
        var click = mouse is InputEventMouseButton { Pressed: true } pressed ? pressed.ButtonIndex : MouseButton.None;
        if (click == MouseButton.None && mouse is not InputEventMouseMotion || Busy || OverButton(mouse.Position)) return false;
        if (click == MouseButton.Right && _stage == Stage.Play && _choice != Choice.Card)
        {
            Act(StepBack);
            return true;
        }
        if (_stage == Stage.Deck)
        {
            if (click != MouseButton.Left || SlotUnder(mouse.Position) is not { } slot) return false;
            Act(() => Turn(slot.Row));
            if (slot.Away != 0) Browse(slot.Away); else Act(slot.Row == 0 ? RemoveCard : AddCard);
            return true;
        }
        if (!PlayersTurn) return false;
        var found = false;
        switch (_choice)
        {
            case Choice.Card when HandUnder(mouse.Position) is { } card:
                found = true;
                if (_card != card)
                {
                    _card = card;
                    _seat.Sound("GAMECaravanSwitchCard");
                    Refresh();
                }
                break;
            case Choice.Place when Nearest(mouse.Position, Spots, spot => spot.At) is { } spot:
                found = true;
                if (_spot?.Move != spot.Move)
                {
                    _spot = spot;
                    _seat.Sound("GAMECaravanToggleTrack");
                    Refresh();
                }
                break;
            case Choice.Track when TrackUnder(mouse.Position) is { } track:
                found = true;
                if (_track != track)
                {
                    _track = track;
                    _seat.Sound("GAMECaravanToggleTrack");
                    Refresh();
                }
                break;
        }
        if (!found || click != MouseButton.Left) return false;
        Act(Confirm);
        return true;
    }

    internal object State => new
    {
        opponent = _session.Request.Opponent.ToString(),
        deck = _session.Request.Deck.Form.ToString(),
        difficulty = _session.Request.AiType,
        stage = _stage.ToString(),
        offered = _session.Betting.Offered,
        bet = _session.Betting.Own,
        most = _session.Betting.Maximum,
        cards = _deck.Count,
        wager = _session.Wager,
        finished = _session.Finished,
        playerWon = _session.Finished ? (bool?)_session.PlayerWon : null,
        player = _session.Match?.CurrentPlayer,
        phase = _session.Match?.CurrentPhase.ToString(),
        action = _session.LastAction,
        busy = Busy,
    };
}
