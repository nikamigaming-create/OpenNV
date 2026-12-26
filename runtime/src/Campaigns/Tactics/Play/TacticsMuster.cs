using System.Globalization;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Calls up everybody and everything a mission holds, as they stand when it begins.</summary>
/// <param name="fist">The plain punch of whoever has learned no better one.</param>
internal sealed class TacticsMuster(TacticsMissionContent mission, TacticsBoard board, Content.TacticsItem fist)
{
    internal const string PlainPunch = "entities/weapons/punches/punchversion0.ent";

    // How far apart those who come along stand at first, in units.
    private const float Apart = 4;

    // What people do of their own accord when the mission does not say. These are our own numbers.
    private const int UsualAggression = 5, UsualCommunication = 5, UsualPriority = 5;

    private readonly TacticsGearReader _gear = new();
    private readonly List<string> _missing = [];

    /// <summary>What could not be set up, in words.</summary>
    internal IReadOnlyList<string> Missing => _missing;

    /// <param name="squad">Those who come along. The mission itself may have some more of the squad.</param>
    internal TacticsPlay Begin(ulong chance, params IReadOnlyList<TacticsActor> squad) => new(new()
    {
        Board = board,
        Soldiers = [.. Soldiers(), .. Arrivals(squad)],
        Stores = Stores(),
        Things = Things(),
        Routes = Routes(),
        Commands = Commands(),
        Areas = mission.File.Zones.Select(TacticsArea.Of).ToArray(),
        Feelings = new(mission.File),
        Speeches = mission.File.Speeches,
        Rules = mission.Rules,
    }, new(chance));

    private List<TacticsSoldier> Soldiers()
    {
        var away = mission.Orders.Where(orders => orders.Movement == "Deactivate").Select(orders => orders.Placed.Player ?? 0).ToHashSet();
        var soldiers = new List<TacticsSoldier>();
        foreach (var actor in mission.Actors)
        {
            if (actor.Placed.Stand is not { } stand) continue;
            var soldier = Soldier(actor, actor.Placed.Slot, actor.Placed.Player ?? 0);
            soldier.IsAway = actor.State.Absent || away.Contains(soldier.Sheet.Player);
            Place(soldier, stand);
            soldiers.Add(soldier);
        }
        return soldiers;
    }

    /// <summary>Lets those who come along stand around the place where the mission begins for the player.</summary>
    private List<TacticsSoldier> Arrivals(IReadOnlyList<TacticsActor> squad)
    {
        var soldiers = new List<TacticsSoldier>();
        if (squad.Count == 0) return soldiers;
        var start = mission.Fixtures.FirstOrDefault(fixture => fixture.Part is TacticsStart && fixture.Placed is { Player: TacticsPlay.Human, Stand: not null });
        if (start?.Placed.Stand is not { } stand)
        {
            _missing.Add("the mission has no place where the squad could begin");
            return soldiers;
        }
        var slot = mission.File.Entities.Max(entity => entity.Slot);
        foreach (var actor in squad)
        {
            var soldier = Soldier(actor, ++slot, TacticsPlay.Human);
            var number = soldiers.Count;
            var beside = new TacticsTriple(number % 3 * Apart * TacticsPoint.Metres, 0, number / 3 * Apart * TacticsPoint.Metres);
            var place = new TacticsTriple(stand.Place.X + beside.X, stand.Place.Y, stand.Place.Z + beside.Z);
            Place(soldier, stand with { Place = place });
            soldiers.Add(soldier);
        }
        return soldiers;
    }

    private TacticsSoldier Soldier(TacticsActor actor, int slot, int player)
    {
        var placed = actor.Placed;
        var nature = actor.Mind?.Nature ?? "";
        var sheet = new TacticsSheet(placed.Name ?? "", placed.Tag ?? "", player, actor.Race ?? "Human", placed.Sprite ?? "", actor.Gender == TacticsGender.Female, actor.Reward ?? 0, nature, actor.Role.AlwaysFriend, actor.Abilities)
        {
            // Everybody is told to hold their place who is not told anything else.
            Holds = nature == "Turret" || actor.Mind?.Tactic is null or "Hold",
        };
        var soldier = new TacticsSoldier(slot, sheet)
        {
            Stance = StanceOf(actor.State.StartHeight ?? actor.State.Posture),
            Sentry = player == TacticsPlay.Human ? TacticsSentry.Defensive : TacticsSentry.Aggressive,
            Sleeps = actor.Mind?.Asleep ?? false,
            Armour = _gear.Gear(actor.Hands.Armour),
            Fist = _gear.Gear(actor.Fists.FirstOrDefault(blow => blow is not null) ?? fist),
            SaysInPassing = actor.SaysInPassing,
            SaysWhenAsked = actor.SaysWhenAsked,
        };
        soldier.Hands[0] = _gear.Gear(actor.Hands.First);
        soldier.Hands[1] = _gear.Gear(actor.Hands.Second);
        soldier.Pack.AddRange(_gear.Pack(actor.Things));
        if (actor.Now?.Health is { } health) soldier.HitPoints = Math.Min(health, sheet.MostHitPoints);
        if (actor.State.Dead) soldier.HitPoints = 0;
        return soldier;
    }

    private static TacticsStance StanceOf(string? posture) => posture switch
    {
        "Crouch" => TacticsStance.Crouch,
        "Prone" => TacticsStance.Prone,
        _ => TacticsStance.Stand,
    };

    private void Place(TacticsSoldier soldier, TacticsStand stand)
    {
        var place = Spot(stand.Place);
        if (!board.TryLand(place, soldier.Bearing.Height, out var foothold))
        {
            // Some people sit in or lean on things. They stay there until they are told to go.
            foothold = new((int)MathF.Round(place.X), (int)MathF.Round(place.Y), (int)MathF.Round(place.Z));
            if (!soldier.IsDead && !soldier.IsAway) _missing.Add($"{soldier.Sheet.Name} {soldier.Slot} has no room to stand at {foothold}");
        }
        (soldier.Foothold, soldier.Spot, soldier.Home) = (foothold, foothold.Spot, foothold.Spot);
        soldier.Before = soldier.Spot;
        soldier.Face(soldier.Spot + new TacticsSpot(stand.Ahead.X, 0, stand.Ahead.Z));
    }

    private static TacticsSpot Spot(TacticsTriple metres) => TacticsSpot.OfMetres((metres.X, metres.Y, metres.Z));

    private List<TacticsStore> Stores()
    {
        var stores = new List<TacticsStore>();
        foreach (var fixture in mission.Fixtures)
            if (fixture.Part is TacticsContainer chest && fixture.Placed.Stand is { } stand)
                stores.Add(new(fixture.Placed.Slot, fixture.Placed.Tag ?? "", Spot(stand.Place), lies: false)
                {
                    IsLocked = chest.Lock.Locked,
                    Difficulty = chest.Lock.UnlockChance,
                    Items = _gear.Pack(chest.Things),
                });
        foreach (var item in mission.Items)
            if (item.Placed.Stand is { } stand) stores.Add(new(item.Placed.Slot, item.Placed.Tag ?? "", Spot(stand.Place), lies: true) { Items = [_gear.Gear(item)!] });
        return stores;
    }

    private List<TacticsThing> Things()
    {
        var things = new List<TacticsThing>();
        foreach (var fixture in mission.Fixtures)
        {
            bool? isOn = fixture.Part switch
            {
                TacticsSwitch thrown => thrown.On,
                TacticsScenery scenery => scenery.On ?? true,
                TacticsBreakable breakable => breakable.On ?? true,
                TacticsAlarm => false,
                Content.TacticsLamp or TacticsPowerNode or TacticsDeathtrap or TacticsEffect => true,
                _ => null,
            };
            var lever = fixture.Part switch
            {
                TacticsSwitch thrown => new TacticsLever(thrown.KeyTag ?? "", thrown.Difficulty),
                TacticsAlarm => new TacticsLever("", null),
                _ => null,
            };
            if (isOn is { } on && fixture.Placed.Stand is { } stand) things.Add(new(fixture.Placed.Slot, fixture.Placed.Tag ?? "", Spot(stand.Place), lever) { IsOn = on });
        }
        return things;
    }

    private Dictionary<string, SortedDictionary<int, TacticsPost>> Routes()
    {
        var routes = new Dictionary<string, SortedDictionary<int, TacticsPost>>(StringComparer.OrdinalIgnoreCase);
        foreach (var fixture in mission.Fixtures)
        {
            if (fixture.Part is not TacticsWaypoint point || fixture.Placed.Stand is not { } stand) continue;
            var tag = fixture.Placed.Tag ?? "";
            if (!routes.TryGetValue(tag, out var route)) routes[tag] = route = [];
            route[point.Number] = new(Spot(stand.Place), Numbers(point.Next), point.Pause ?? 0, point.Looks ? new(stand.Ahead.X, 0, stand.Ahead.Z) : null);
        }
        return routes;
    }

    /// <summary>Less than nothing means that the way ends.</summary>
    private static int[] Numbers(string? written) =>
        (written ?? "").Split([',', ' ', ';'], StringSplitOptions.RemoveEmptyEntries).Select(number => int.Parse(number, CultureInfo.InvariantCulture)).Where(number => number >= 0).ToArray();

    private Dictionary<int, TacticsCommand> Commands()
    {
        var commands = new Dictionary<int, TacticsCommand>();
        foreach (var orders in mission.Orders)
        {
            var player = orders.Placed.Player ?? 0;
            commands[player] = new()
            {
                Movement = MovementOf(orders.Movement, player),
                Target = orders.Target ?? "",
                Retreat = orders.Retreat ?? "",
                MovePriority = orders.MovePriority ?? UsualPriority,
                Aggression = orders.Aggression ?? UsualAggression,
                Communication = orders.Communication ?? UsualCommunication,
            };
        }
        return commands;
    }

    private TacticsMovement MovementOf(string? name, int player)
    {
        switch (name)
        {
            case "Waypoints": return TacticsMovement.Waypoints;
            case "Follow": return TacticsMovement.Follow;
            case "Flee": return TacticsMovement.Flee;
            case null or "Stationary" or "Deactivate": return TacticsMovement.Stay;
            default:
                _missing.Add($"player {player} is to move by {name}, which nobody can do yet");
                return TacticsMovement.Stay;
        }
    }
}
