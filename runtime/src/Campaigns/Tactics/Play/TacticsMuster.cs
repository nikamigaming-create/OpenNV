using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Calls up everybody and everything a mission holds, as they stand when it begins.</summary>
internal sealed class TacticsMuster
{
    private readonly IReadOnlyList<TacticsEntity> _entities;
    private readonly TacticsItemReader _items;
    private readonly TacticsBoard _board;
    // Which mind belongs to whom.
    private readonly Dictionary<int, TacticsEntity> _minds = [];
    private readonly List<string> _missing = [];

    internal TacticsMuster(TacticsBoard board, IReadOnlyList<TacticsEntity> entities)
    {
        (_board, _entities, _items) = (board, entities, new(entities));
        foreach (var mind in entities.Where(entity => entity.Kind == "BaseAI"))
            if (mind.Values.LinkedSlot("Attached") is { } owner) _minds[owner] = mind;
    }

    /// <summary>What could not be set up, in words.</summary>
    internal IReadOnlyList<string> Missing => _missing;

    internal TacticsPlay Begin(TacticsHates hates, ulong chance) => new(_board, Soldiers(), Stores(), hates, new(chance)) { Switches = Switches() };

    private List<TacticsSoldier> Soldiers()
    {
        var soldiers = new List<TacticsSoldier>();
        foreach (var actor in _entities.Where(entity => entity.Kind == "Actor" && !entity.Values.Switch("deactivated")))
        {
            var soldier = Soldier(actor);
            if (Place(soldier, actor)) soldiers.Add(soldier);
            else _missing.Add($"{soldier.Sheet.Name} {actor.Slot} stands nowhere");
        }
        return soldiers;
    }

    private TacticsSoldier Soldier(TacticsEntity actor)
    {
        var values = actor.Values;
        var mind = _minds.GetValueOrDefault(actor.Slot);
        var numbers = TacticsAttributes.Read(values, "Attributes");
        var player = values.Whole("Player Index");
        var sheet = new TacticsSheet(values.Word("Display Name"), values.Word("Tag Name"), player, values.Word("Race Type", "Human"), values.Word("Sprite"),
            values.Word("Gender").Contains("Female", StringComparison.OrdinalIgnoreCase), values.Whole("XP Reward"), mind?.Values.Word("Nature") ?? "", values.Switch("Always Friend"), numbers)
        {
            Holds = mind?.Values.Word("Nature") == "Turret",
        };
        var soldier = new TacticsSoldier(actor.Slot, sheet)
        {
            Stance = StanceOf(values.Word("Start Posture")),
            Sentry = player == TacticsPlay.Human ? TacticsSentry.Defensive : TacticsSentry.Aggressive,
            Sleeps = mind?.Values.Switch("Sleeping") ?? false,
            Armour = _items.Item(values.LinkedSlot("Armour")),
            Fist = _items.Item(values.LinkedSlot("unarmedSlot1")),
        };
        soldier.Hands[0] = _items.Item(values.LinkedSlot("Hand1"));
        soldier.Hands[1] = _items.Item(values.LinkedSlot("Hand2"));
        soldier.Pack.AddRange(_items.Pack(values.LinkedSlot("Inventory")));
        if (values.Switch("Make Dead")) soldier.HitPoints = 0;
        return soldier;
    }

    private static TacticsStance StanceOf(string posture) => posture switch
    {
        "Crouch" or "Crouching" => TacticsStance.Crouch,
        "Prone" => TacticsStance.Prone,
        _ => TacticsStance.Stand,
    };

    private bool Place(TacticsSoldier soldier, TacticsEntity actor)
    {
        var place = TacticsSpot.OfMetres(actor.Place);
        var stands = _board.TryLand(place, soldier.Bearing.Height, out var foothold);
        // Some people sit in or lean on things. They stay there until they are told to go.
        if (!stands) foothold = new((int)MathF.Round(place.X), (int)MathF.Round(place.Y), (int)MathF.Round(place.Z));
        (soldier.Foothold, soldier.Spot) = (foothold, foothold.Spot);
        soldier.Face(soldier.Spot + new TacticsSpot(actor.Ahead.X, 0, actor.Ahead.Z));
        return foothold.Y > short.MinValue;
    }

    private List<TacticsStore> Stores()
    {
        var stores = new List<TacticsStore>();
        foreach (var entity in _entities)
        {
            if (!entity.Has("frame")) continue;
            var values = entity.Values;
            var spot = TacticsSpot.OfMetres(entity.Place);
            if (entity.Kind == "Container")
                stores.Add(new(entity.Slot, values.Word("Tag Name"), spot, lies: false)
                {
                    IsLocked = values.Switch("Is Locked"),
                    Ease = values.Whole("Chance to Unlock"),
                    Items = _items.Pack(values.LinkedSlot("Inventory")),
                });
            else if (TacticsItemReader.IsItem(entity) && entity.Values.LinkedSlot("Attached") is null)
                stores.Add(new(entity.Slot, values.Word("Tag Name"), spot, lies: true) { Items = [_items.Item(entity)] });
        }
        return stores;
    }

    private Dictionary<int, TacticsSpot> Switches() =>
        _entities.Where(entity => entity.Kind is "Switch" or "ScienceSwitch" && entity.Has("frame")).ToDictionary(entity => entity.Slot, entity => TacticsSpot.OfMetres(entity.Place));
}
