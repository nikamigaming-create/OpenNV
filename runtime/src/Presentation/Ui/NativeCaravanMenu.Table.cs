using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

// The table itself: its camera, the money, the two rows of cards that a deck is built from, both hands, and seven places for cards in each of the six
// caravans with room for three picture cards beside each. All of it comes from the game's own models and moves the way that they say.
internal sealed partial class NativeCaravanMenu
{
    private const string Models = "terminals/nv_caravan/";
    private const int Rows = 7, Slots = 4, HandSlots = 8, Focus = 12;
    private const float HalfHeightSlope = .23299514f, CardWide = 1.4f, CardLong = 2;
    // Where on the table the line of painted names begins for each caravan: the player's three nearer to them, and the other one's three beyond.
    private static readonly Vector3[] Names = [new(-2.6f, -7.75f, .8f), new(3.2f, -7.75f, .8f), new(9, -7.75f, .8f), new(-2.6f, -6.8f, .8f), new(3.2f, -6.8f, .8f), new(9, -6.8f, .8f)];
    private static readonly (string Model, int Worth, bool Bill)[] Money = [("currency-bill_3", 100, true), ("currency-bill_2", 20, true), ("currency-bill_1", 5, true), ("currency-coin_1", 1, false)];
    private NativeOwnedNifMenuSurface Table { get; }
    private Piece _tableTop = null!, _marker = null!, _coins = null!, _bills = null!;
    private readonly Piece[] _strips = new Piece[2], _money = new Piece[Money.Length];
    private readonly Piece[,] _lanes = new Piece[6, Rows], _hands = new Piece[2, 2];
    private Node3D _eye = null!;
    private readonly List<Node3D> _paid = [];
    private readonly Dictionary<FalloutFormKey, (string Face, string Back)> _pictures = [];
    private IReadOnlyList<FalloutCaravanBoard.Lane> _shown = [.. Enumerable.Repeat(new FalloutCaravanBoard.Lane([], FalloutCaravanRules.Direction.Unset, null), 6)];
    private readonly IReadOnlyList<FalloutCaravanMatch.Card>[] _held = [[], []];
    private readonly Vector3[] _rest = new Vector3[HandSlots];
    private readonly List<(Node3D Pose, Vector3 By)> _leaving = [];
    private float _left, _travel;

    /// <summary>One model of the table, with its parts by the names that its file gives them.</summary>
    private sealed class Piece(NativeOwnedNifMenuModelHandle model)
    {
        private readonly Node3D[] _parts = [.. model.Root.FindChildren("*", "", true, false).OfType<Node3D>()];
        private readonly RuntimeNifControllerPlayer _animation = model.Animation;
        private (Node3D Part, Transform3D At)[]? _places;
        internal Node3D Pose => model.Pose;
        internal IEnumerable<MeshInstance3D> Meshes => _parts.OfType<MeshInstance3D>().Where(mesh => mesh.Mesh is not null);
        private static string NameOf(Node3D part) => part.GetMeta("opennv_nif_source_name", "").AsString();
        internal Node3D Part(string name) => _parts.First(part => NameOf(part) == name);
        /// <summary>The picture on the front of a card, or on its back.</summary>
        internal MeshInstance3D? Side(Node3D card, bool back)
        {
            // Some files give the backs of one hand the names of the other's.
            return Meshes.FirstOrDefault(mesh => card.IsAncestorOf(mesh) && (back ? NameOf(mesh).Contains("_Back", StringComparison.Ordinal) && !NameOf(mesh).Contains("Shadow", StringComparison.Ordinal) :
                NameOf(mesh).StartsWith(NameOf(card) + ":", StringComparison.Ordinal)));
        }
        internal void Play(string sequence)
        {
            _animation.TextKeyHandler = _ => "structural-sequence-boundary";
            _animation.PlaySourceSequence(sequence);
        }
        internal void Hold(string sequence, bool end)
        {
            Play(sequence);
            var (start, stop) = _animation.SequenceRange(sequence);
            _animation.SampleClampedSourcePose(end ? stop : start);
        }
        /// <summary>
        /// The four cards of one place in a caravan, in the order that they are laid, and where each comes to lie. The files number the parts either way
        /// round, so the one that a motion moves is the one that it lays.
        /// </summary>
        internal (Node3D Part, Transform3D At)[] Places => _places ??= [.. Enumerable.Range(1, Slots).Select(card =>
        {
            var parts = Enumerable.Range(1, Slots).Select(number => Part($"Card_{number:00}")).ToArray();
            Hold($"Card{card}_In", false);
            var from = parts.Select(part => part.Position).ToArray();
            Hold($"Card{card}_In", true);
            var moved = parts[Enumerable.Range(0, Slots).MaxBy(index => parts[index].Position.DistanceSquaredTo(from[index]))];
            return (moved, moved.Transform);
        })];
    }

    private static Vector3 Point(float x, float y, float z) => GamebryoCoordinate.ConvertVector(new(x, y, z));

    private NativeOwnedNifMenuSurface Build()
    {
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("The Caravan table has no owned files.");
        var names = new List<string> { "nv_caravan-table", "nv_caravan-deck", "nv_caravan-available", "select_add", "currency-coin_grid", "currency-bill_grid", "player_deck", "player_deck-start", "opponent_deck", "opponent_deck-start" };
        names.AddRange(Money.Select(money => money.Model));
        names.AddRange(from lane in Enumerable.Range(0, 6) from row in Enumerable.Range(0, Rows) select LaneModel(lane, row));
        NativeOwnedNifMenuModel Read(string name)
        {
            var path = Models + name + ".nif";
            return new(path, content.TryRead("meshes/" + path, null, out var bytes, out _) ? FalloutNifFile.Read(bytes) : throw new FileNotFoundException("meshes/" + path), Transform3D.Identity) { Named = false };
        }
        var table = new NativeOwnedNifMenuSurface([.. names.Select(Read)], new(Transform3D.Identity, aspect => HalfHeightSlope * aspect, 1, 5000, 8, Vector3.One, ModelRelativeFallbackLight: true)) { ShowBehindParent = true };
        AddChild(table);
        MoveChild(table, 0);
        Piece Of(string name) => new(table.Model(Models + name + ".nif"));
        _tableTop = Of("nv_caravan-table");
        _strips[0] = Of("nv_caravan-deck");
        _strips[1] = Of("nv_caravan-available");
        _marker = Of("select_add");
        _coins = Of("currency-coin_grid");
        _bills = Of("currency-bill_grid");
        _hands[0, 0] = Of("player_deck");
        _hands[0, 1] = Of("player_deck-start");
        _hands[1, 0] = Of("opponent_deck");
        _hands[1, 1] = Of("opponent_deck-start");
        for (var money = 0; money < Money.Length; money++)
        {
            _money[money] = Of(Money[money].Model);
            _money[money].Hold("Top_Place", true);
        }
        for (var lane = 0; lane < 6; lane++) for (var row = 0; row < Rows; row++) _lanes[lane, row] = Of(LaneModel(lane, row));
        _eye = _tableTop.Part("object0");
        _tableTop.Hold("Bet_to_Deck", false);
        return table;
    }
    private static string LaneModel(int lane, int row) => $"{(lane < 3 ? "player" : "opponent")}_{lane % 3 + 1}_{row + 1:00}";

    private (string Face, string Back) Pictures(FalloutFormKey form)
    {
        if (_pictures.TryGetValue(form, out var known)) return known;
        static string Path(string file)
        {
            var path = file.Replace('\\', '/');
            return path.StartsWith("textures/", StringComparison.OrdinalIgnoreCase) ? path : "textures/" + path;
        }
        var card = FalloutCaravanCard.Read(Records, Records.GetEffective(form));
        return _pictures[form] = (Path(card.FaceTexture), Path(card.BackTexture));
    }
    private void Dress(Piece piece, Node3D card, FalloutFormKey form, bool hidden = false)
    {
        var (face, back) = Pictures(form);
        if (piece.Side(card, false) is { } front) Table.SetTexture(front, hidden ? back : face);
        if (piece.Side(card, true) is { } behind) Table.SetTexture(behind, back);
    }

    private void FitTable()
    {
        // The table is drawn as finely as the window is, whatever the size of the panel's own units.
        var pixels = GetViewportRect().Size;
        Table.Scale = Vector2.One / Scale;
        Table.Position = Vector2.Zero;
        Look();
        if (Table.Size != pixels) Table.SetExtent(pixels);
    }
    private void Look()
    {
        if (!_eye.IsInsideTree()) return;
        var basis = _eye.GlobalBasis;
        Table.Camera.GlobalTransform = new(new Basis(-basis.X.Cross(basis.Z).Normalized(), -basis.Z.Normalized(), -basis.X.Normalized()).Orthonormalized(), _eye.GlobalPosition);
    }
    private void Travel(string way)
    {
        _tableTop.Play(way);
        _travel = 2.1f;
        _wait = Math.Max(_wait, 2.1f);
    }

    private void MovePieces(float seconds)
    {
        // The lights hang on the camera, so they go with it.
        if (_travel > 0)
        {
            _travel -= seconds;
            Look();
            Table.RefreshLighting();
        }
        if (_leaving.Count == 0) return;
        _left = Math.Min(1, _left + seconds / .6f);
        foreach (var (pose, by) in _leaving) pose.Position = by * (_left * _left);
    }

    private Vector2 OnPanel(int lane) => Table.Camera.UnprojectPosition(GamebryoCoordinate.ConvertVector(Names[lane])) / Scale;

    private void ShowPieces()
    {
        _marker.Pose.Visible = _coins.Pose.Visible = _bills.Pose.Visible = false;
        foreach (var money in _money) money.Pose.Visible = false;
        for (var row = 0; row < 2; row++) _strips[row].Pose.Visible = _stage == Stage.Deck;
        for (var player = 0; player < 2; player++) for (var kind = 0; kind < 2; kind++) _hands[player, kind].Pose.Visible = false;
        ShowMoney();
        if (_stage == Stage.Deck) ShowRows();
        if (_stage is Stage.Bet or Stage.Deck) Arrange(_shown);
        if (_stage == Stage.Results)
        {
            ShowHand(0);
            ShowHand(1);
        }
    }

    /// <summary>Lays both stakes on the cloth, in bills and caps, at the places that the files mark for them.</summary>
    private void ShowMoney()
    {
        foreach (var old in _paid) old.QueueFree();
        _paid.Clear();
        if (_stage is not (Stage.Bet or Stage.Deck)) return;
        var amount = _session.Betting.Own + _session.Betting.Offered;
        var laid = new int[2];
        for (var kind = 0; kind < Money.Length; kind++)
        {
            var (_, worth, bill) = Money[kind];
            var grid = bill ? _bills : _coins;
            var most = bill ? 9 : 42;
            ref var used = ref laid[bill ? 0 : 1];
            for (var count = amount / worth; count > 0 && used < most; count--)
            {
                used++;
                Lay(_money[kind], grid.Part($"{(bill ? "Bill" : "Coin")}-Placement_{used:00}").Transform);
            }
            amount %= worth;
        }
        void Lay(Piece money, Transform3D at)
        {
            var copy = new Node3D { Name = "OpenNVStake", Transform = new(at.Basis.Orthonormalized(), at.Origin) };
            _paid.Add(copy);
            Table.ModelsRoot.AddChild(copy);
            foreach (var mesh in money.Meshes)
            {
                var place = mesh.Transform;
                for (var parent = mesh.GetParent(); parent is Node3D node && node != money.Pose; parent = parent.GetParent()) place = node.Transform * place;
                // What a file does not show in this pose it has shrunk or sunk below the table.
                var part = new MeshInstance3D { Mesh = mesh.Mesh, Transform = place, Visible = mesh.Visible };
                copy.AddChild(part);
                for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++) part.SetSurfaceOverrideMaterial(surface, mesh.GetActiveMaterial(surface));
            }
        }
    }

    // The two rows of the deck building: the one in the middle is the one that is chosen, and it stands out.
    private static string StripCard(int row, int slot) => $"{(row == 0 ? "Deck" : "Available")}_{slot:00}";
    private static int StripSlots(int row) => row == 0 ? 24 : 23;
    private void ShowRows()
    {
        for (var row = 0; row < 2; row++)
        {
            IReadOnlyList<FalloutCaravanMatch.Card> cards = row == 0 ? _deck : Others;
            _at[row] = Math.Clamp(_at[row], 0, Math.Max(0, cards.Count - 1));
            var strip = _strips[row];
            strip.Hold(StripMotion(row, 1), false);
            for (var slot = 1; slot <= StripSlots(row); slot++)
            {
                var part = strip.Part(StripCard(row, slot));
                var index = _at[row] + slot - Focus;
                part.Visible = index >= 0 && index < cards.Count;
                if (part.Visible) Dress(strip, part, cards[index].Identity.Form);
            }
        }
    }
    private static string StripMotion(int row, int way) => $"{(row == 0 ? "Deck" : "Available")}_Step-{(way > 0 ? "Forward" : "Reverse")}";
    private void Step(int row, int way)
    {
        // Going back begins one step further on, so the cards are first put where that motion starts.
        var strip = _strips[row];
        strip.Play(StripMotion(row, way));
        if (way > 0) return;
        IReadOnlyList<FalloutCaravanMatch.Card> cards = row == 0 ? _deck : Others;
        for (var slot = 1; slot <= StripSlots(row); slot++)
        {
            var part = strip.Part(StripCard(row, slot));
            var index = _at[row] - 1 + slot - Focus;
            part.Visible = index >= 0 && index < cards.Count;
            if (part.Visible) Dress(strip, part, cards[index].Identity.Form);
        }
    }
    private void TurnOver(int row) => _strips[row].Play($"{(row == 0 ? "Deck" : "Available")}_Modify");
    private void Sweep()
    {
        _strips[0].Play("Deck_Wipe");
        _strips[1].Play("Available_Wipe");
    }

    // The hands. Eight cards are held at first, in a wider fan; from five on, the next card of the deck comes up as one goes out.
    private Node3D HandCard(int player, int kind, int slot) => _hands[player, kind].Part($"{(player == 0 ? "Player" : "Opponent")}-Deck_{slot + 1:00}");
    private Node3D Pile(int player, int kind) => _hands[player, kind].Part($"{(player == 0 ? "Player" : "Opponent")}-Deck_Back");
    private void Deal()
    {
        for (var player = 0; player < 2; player++)
        {
            ShowHand(player);
            _hands[player, 1].Play("Deck-Cards_In");
        }
    }
    private void ShowHand(int player)
    {
        var match = _session.Match!;
        var hand = match.Hand(player);
        _held[player] = hand;
        var kind = hand.Count > 5 ? 1 : 0;
        var piece = _hands[player, kind];
        var more = match.Remaining(player) > 0;
        piece.Pose.Visible = true;
        _hands[player, 1 - kind].Pose.Visible = false;
        piece.Hold("Deck-Card1_Out", false);
        if (player == 0) _card = Math.Clamp(_card, 0, Math.Max(0, hand.Count - 1));
        for (var slot = 0; slot < HandSlots; slot++)
        {
            var part = HandCard(player, kind, slot);
            part.Visible = slot < hand.Count || kind == 0 && slot == 5 && more && hand.Count != 0;
            if (player == 0) _rest[slot] = part.Position;
            // Nobody may see the other one's cards, nor the one that is drawn next: only its back shows.
            if (part.Visible) Dress(piece, part, hand[Math.Min(slot, hand.Count - 1)].Identity.Form, player == 1 || slot >= hand.Count);
        }
        var pile = Pile(player, kind);
        pile.Visible = more;
        if (more && hand.Count != 0) Dress(piece, pile, hand[^1].Identity.Form, true);
    }
    private void PlayOut(int player, int index)
    {
        var before = _held[player];
        var now = _session.Match!.Hand(player);
        var kind = before.Count > 5 ? 1 : 0;
        var piece = _hands[player, kind];
        if (kind == 0 && now.Count == before.Count) Dress(piece, HandCard(player, 0, 5), now[^1].Identity.Form, player == 1);
        if (player == 0) for (var slot = 0; slot < HandSlots; slot++) HandCard(0, kind, slot).Position = _rest[slot];
        piece.Play($"Deck-Card{index + 1}_Out");
    }

    // The caravans.
    private IReadOnlyList<FalloutCaravanBoard.Lane> Lanes() => [.. from player in Enumerable.Range(0, 2) from lane in Enumerable.Range(0, 3) select _session.Match!.Lane(player, lane)];
    // A caravan longer than the table has room for shows its last cards.
    private static int Beyond(int count) => Math.Max(0, count - Rows);
    private void Arrange(IReadOnlyList<FalloutCaravanBoard.Lane> lanes)
    {
        _shown = lanes;
        _leaving.Clear();
        for (var lane = 0; lane < 6; lane++)
            for (var row = 0; row < Rows; row++)
            {
                var piece = _lanes[lane, row];
                var entries = lanes[lane].Entries;
                var index = Beyond(entries.Count) + row;
                piece.Pose.Position = Vector3.Zero;
                piece.Pose.Visible = index < entries.Count;
                if (index >= entries.Count) continue;
                FalloutCaravanBoard.CardIdentity[] cards = [entries[index].Identity, .. entries[index].Modifiers.Select(card => card.Identity)];
                if (cards.Length > Slots) cards = [.. cards.Take(Slots - 1), cards[^1]];
                var places = piece.Places;
                piece.Hold($"Card{cards.Length}_In", true);
                for (var slot = 0; slot < Slots; slot++)
                {
                    places[slot].Part.Visible = slot < cards.Length;
                    if (slot < cards.Length) Dress(piece, places[slot].Part, cards[slot].Form);
                }
            }
    }

    /// <summary>Where a card would come to lie if this were done with it.</summary>
    private Transform3D? PlaceOf(FalloutCaravanSession.Move move)
    {
        var lane = move.Player * 3 + move.Caravan;
        var entries = _shown[lane].Entries;
        if (move.Kind == FalloutCaravanSession.ActionKind.Number) return _lanes[lane, Math.Min(entries.Count, Rows - 1)].Places[0].At;
        var row = move.Target - Beyond(entries.Count);
        return row < 0 ? null : _lanes[lane, row].Places[Math.Min(Slots - 1, 1 + entries[move.Target].Modifiers.Count)].At;
    }

    /// <summary>Shows on the table what was just done: the card leaves the hand and comes to its place, and then goes what it takes away.</summary>
    private void Follow()
    {
        var (player, move, card) = _session.LastMove!.Value;
        var landed = _shown;
        var after = Lanes();
        if (card is not null && _held[player].ToList().FindIndex(held => held.Identity == card.Identity) is >= 0 and var index)
        {
            Then(() => PlayOut(player, index), move.Kind == FalloutCaravanSession.ActionKind.Discard ? 1 : .4f);
            if (move.Kind == FalloutCaravanSession.ActionKind.Discard) _seat.Sound("GAMECaravanRemoveCard");
        }
        if (card is not null && move.Kind is FalloutCaravanSession.ActionKind.Number or FalloutCaravanSession.ActionKind.Modifier)
        {
            var lane = move.Player * 3 + move.Caravan;
            landed = WithCard(_shown, lane, move, card!);
            var entries = landed[lane].Entries;
            var entry = move.Kind == FalloutCaravanSession.ActionKind.Number ? entries.Count - 1 : move.Target;
            var row = entry - Beyond(entries.Count);
            var slot = Math.Min(Slots, 1 + entries[entry].Modifiers.Count);
            Then(() =>
            {
                Arrange(landed);
                if (row >= 0) _lanes[lane, row].Play($"Card{slot}_In");
            }, .7f);
            Then(() => _seat.Sound("GAMECaravanAddToTrack"), .3f);
        }
        var stay = after.SelectMany(lane => lane.Entries).Select(entry => entry.Identity).ToHashSet();
        if (landed.Any(lane => lane.Entries.Any(entry => !stay.Contains(entry.Identity))))
            Then(() =>
            {
                _left = 0;
                _seat.Sound("GAMECaravanRemoveCard");
                for (var lane = 0; lane < 6; lane++)
                    for (var entry = Beyond(landed[lane].Entries.Count); entry < landed[lane].Entries.Count; entry++)
                        if (!stay.Contains(landed[lane].Entries[entry].Identity)) _leaving.Add((_lanes[lane, entry - Beyond(landed[lane].Entries.Count)].Pose, Point(0, lane < 3 ? -11.5f : 11.5f, 0)));
            }, .65f);
        Then(() =>
        {
            Arrange(after);
            ShowHand(0);
            ShowHand(1);
        }, .1f);
        if (_session.Finished)
        {
            Then(() => { }, 1.2f);
            Then(ShowResult);
        }
    }

    /// <summary>The caravans with one card more, before it has done what it does.</summary>
    private static IReadOnlyList<FalloutCaravanBoard.Lane> WithCard(IReadOnlyList<FalloutCaravanBoard.Lane> lanes, int lane, FalloutCaravanSession.Move move, FalloutCaravanMatch.Card card)
    {
        var entries = lanes[lane].Entries.ToList();
        if (move.Kind == FalloutCaravanSession.ActionKind.Number) entries.Add(new(card.Identity, new(card.Number, card.Suit!.Value), []));
        else entries[move.Target] = entries[move.Target] with { Modifiers = [.. entries[move.Target].Modifiers, new(card.Identity, card.Kind == FalloutCaravanMatch.Kind.King ? FalloutCaravanBoard.ModifierKind.King : FalloutCaravanBoard.ModifierKind.Queen, card.Suit)] };
        return [.. lanes.Select((old, index) => index == lane ? old with { Entries = entries } : old)];
    }

    /// <summary>Lifts the card or the caravan that is chosen, and shows the card where it would be laid.</summary>
    private void PublishPieces()
    {
        var turn = PlayersTurn;
        _marker.Pose.Visible = false;
        if (_stage != Stage.Play || Busy || _session.Match is null) return;
        var kind = _held[0].Count > 5 ? 1 : 0;
        for (var slot = 0; slot < _held[0].Count; slot++) HandCard(0, kind, slot).Position = _rest[slot] + (turn && slot == _card && _choice != Choice.Track ? Point(0, 1, .5f) : Vector3.Zero);
        for (var lane = 0; lane < 3; lane++) for (var row = 0; row < Rows; row++) _lanes[lane, row].Pose.Position = turn && _choice == Choice.Track && lane == _track ? Point(0, 0, 1.5f) : Vector3.Zero;
        if (!turn || _choice != Choice.Place || _spot is not { } spot || Chosen is not { } card || PlaceOf(spot.Move) is not { } at) return;
        _marker.Pose.Visible = true;
        _marker.Pose.Transform = new(at.Basis, at.Origin + Point(0, 0, .4f));
        Table.SetTexture(_marker.Meshes.First(), Pictures(card.Identity.Form).Face);
        Table.RefreshLighting();
    }

    // What the mouse points at.
    private bool OverButton(Vector2 mouse) => GetChildren().OfType<NativeOwnedTileTarget>().Any(button => button.Visible && button.GetGlobalRect().HasPoint(mouse));
    private Vector3? OnTable(Vector2 mouse, float height)
    {
        var from = Table.Camera.ProjectRayOrigin(mouse);
        var along = Table.Camera.ProjectRayNormal(mouse);
        return along.Y >= -.01f ? null : from + along * ((height - from.Y) / along.Y);
    }
    private T? Nearest<T>(Vector2 mouse, IEnumerable<T> all, Func<T, Vector3> where) where T : class
    {
        T? nearest = null;
        var least = float.MaxValue;
        foreach (var one in all)
        {
            var place = where(one);
            if (OnTable(mouse, place.Y) is not { } at || MathF.Abs(at.X - place.X) > CardWide || MathF.Abs(at.Z - place.Z) > CardLong) continue;
            var away = new Vector2(at.X - place.X, at.Z - place.Z).LengthSquared();
            if (away < least) (nearest, least) = (one, away);
        }
        return nearest;
    }
    private int? HandUnder(Vector2 mouse) => Nearest(mouse, Enumerable.Range(0, _held[0].Count).Select(slot => Tuple.Create(slot)), slot => _rest[slot.Item1])?.Item1;
    private int? TrackUnder(Vector2 mouse) => Nearest(mouse, Tracks.SelectMany(lane => Enumerable.Range(0, Math.Min(Rows, _shown[lane].Entries.Count)).Select(row => Tuple.Create(lane, row))), place => _lanes[place.Item1, place.Item2].Places[0].At.Origin)?.Item1;
    private (int Row, int Away)? SlotUnder(Vector2 mouse)
    {
        var slots = from row in Enumerable.Range(0, 2) from slot in Enumerable.Range(1, StripSlots(row)) where _strips[row].Part(StripCard(row, slot)).Visible select Tuple.Create(row, slot);
        return Nearest(mouse, slots, place => _strips[place.Item1].Part(StripCard(place.Item1, place.Item2)).GlobalPosition) is { } found ? (found.Item1, found.Item2 - Focus) : null;
    }
}
