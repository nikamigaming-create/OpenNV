using System.Globalization;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Calls up everybody and everything a mission holds, as they stand when it begins.</summary>
/// <param name="fist">The plain punch of whoever has learned no better one.</param>
/// <param name="underSky">Whether it is open land and not a set of rooms.</param>
internal sealed class TacticsMuster(TacticsMissionContent mission, TacticsBoard board, Content.TacticsItem fist, bool underSky)
{
    internal const string PlainPunch = "entities/weapons/punches/punchversion0.ent";

    // How far apart those who come along stand at first, in units.
    private const float Apart = 4;

    // What people do of their own accord when the mission does not say. These are our own numbers.
    private const int UsualAggression = 5, UsualCommunication = 5, UsualPriority = 5;

    private readonly TacticsGearReader _gear = new();
    private readonly TacticsRecruiter _recruiter = new(fist);
    private readonly List<string> _missing = [];

    /// <summary>What could not be set up, in words.</summary>
    internal IReadOnlyList<string> Missing => _missing;

    /// <param name="squad">Those who come along. The mission itself may have some more of the squad.</param>
    internal TacticsPlay Begin(ulong chance, params IReadOnlyList<TacticsTraveller> squad) => new(new()
    {
        Board = board,
        Soldiers = [.. Soldiers(), .. Arrivals(squad)],
        Stores = Stores(),
        Things = Things(),
        Durability = [.. Durability()],
        Routes = Routes(),
        Commands = Commands(),
        Areas = mission.File.Zones.Select(TacticsArea.Of).ToArray(),
        Feelings = new(mission.File),
        Brightness = TacticsBrightness.Of(mission, underSky),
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
            var soldier = _recruiter.Soldier(actor, actor.Placed.Slot, actor.Placed.Player ?? 0, _gear);
            soldier.IsAway = actor.State.Absent || away.Contains(soldier.Sheet.Player);
            Place(soldier, stand);
            soldiers.Add(soldier);
        }
        return soldiers;
    }

    /// <summary>Lets those who come along stand around the place where the mission begins for the player.</summary>
    private List<TacticsSoldier> Arrivals(IReadOnlyList<TacticsTraveller> squad)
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
        foreach (var traveller in squad)
        {
            var soldier = traveller.Arrive(++slot, _gear);
            var number = soldiers.Count;
            var beside = new TacticsTriple(number % 3 * Apart * TacticsPoint.Metres, 0, number / 3 * Apart * TacticsPoint.Metres);
            var place = new TacticsTriple(stand.Place.X + beside.X, stand.Place.Y, stand.Place.Z + beside.Z);
            Place(soldier, stand with { Place = place });
            soldiers.Add(soldier);
        }
        return soldiers;
    }

    private void Place(TacticsSoldier soldier, TacticsStand stand)
    {
        var place = Spot(stand.Place);
        var fits = board.TryLand(place, soldier.Bearing.Height, out var foothold);
        // Sleeping can also mean an idle sentry. Only put them flat if the mission starts them
        // under a low ceiling with room for a resting body at the original position.
        if (!fits && soldier.IsHere && soldier.Sleeps && board.TryLand(place, TacticsBearing.Rest.Height, out var bed)
            && bed.Y == (int)MathF.Round(place.Y))
        {
            soldier.Stance = TacticsStance.Prone;
            foothold = bed;
            fits = true;
        }
        if (!fits)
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

    private IEnumerable<TacticsDurability> Durability()
    {
        foreach (var fixture in mission.Fixtures)
        {
            if (fixture.Placed.Stand is not { } stand) continue;
            int? health;
            int maximum;
            switch (fixture.Part)
            {
                case TacticsBreakable item: (health, maximum) = (item.Now?.Health, item.Abilities["maxHitPoints"]); break;
                case TacticsVehicle vehicle: (health, maximum) = (vehicle.Now?.Health, vehicle.Abilities["maxHitPoints"]); break;
                default: continue;
            }
            // Some missions write current hit points above the nominal maximum, others omit the maximum entirely.
            if (health is null && maximum > 0) health = maximum;
            yield return new(fixture.Placed.Slot, fixture.Placed.Tag ?? "", Spot(stand.Place), health);
        }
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

    /// <summary>Some missions write a whole index with a decimal point. Negative indices end the route.</summary>
    internal static int[] Numbers(string? written) =>
        (written ?? "").Split([',', ' ', ';'], StringSplitOptions.RemoveEmptyEntries)
            .Select(number => int.Parse(number, NumberStyles.Integer | NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture))
            .Where(number => number >= 0).ToArray();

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
            case "RandomWaypoints": return TacticsMovement.RandomWaypoints;
            case "Follow": return TacticsMovement.Follow;
            case "Flee": return TacticsMovement.Flee;
            case null or "Stationary" or "Deactivate": return TacticsMovement.Stay;
            default:
                if (mission.Actors.Any(actor => (actor.Placed.Player ?? 0) == player)) _missing.Add($"player {player} is to move by {name}, which nobody can do yet");
                return TacticsMovement.Stay;
        }
    }
}
