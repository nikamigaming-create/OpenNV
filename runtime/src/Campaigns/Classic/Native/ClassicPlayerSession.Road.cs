using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Somebody met on the way: the map it happens on, who is there and, when the traveller saw them first, what they look like from afar.</summary>
internal sealed record ClassicRoadMeeting(string Map, ClassicRoadEvent? Event, string? Sight, string Zone)
{
    /// <summary>Animals of the open country that went for the player.</summary>
    internal ClassicBeastRecord[] Beasts { get; init; } = [];
}
/// <summary>How far a journey came before it was over or somebody was met.</summary>
internal sealed record ClassicRoadTrip((int X, int Y) End, ClassicRoadMeeting? Meeting, bool Over);
/// <summary>A body for somebody met on the road.</summary>
internal sealed record ClassicRoadBody(int Pid, int Tile, int Elevation, int Rotation, int Script, (int Pid, int Quantity, bool Worn)[] Items);

internal sealed partial class ClassicPlayerSession
{
    private const int Outdoorsman = 17, Pathfinder = 43, Explorer = 41, Ranger = 47, Scout = 45;
    // How far the second game's traveller goes, on foot, between two chances of a meeting.
    private const int Lookout = 24;
    private readonly Dictionary<string, int> _variables = new(StringComparer.Ordinal);
    private int Variable(string name)
    {
        if (!_variables.TryGetValue(name, out var index)) _variables[name] = index = ClassicCampaignInitialization.VariableIndex(_catalog.Read("data/vault13.gam", out _), "GAME_GLOBAL_VARS", name);
        return index;
    }
    private int Fact(string name) => Doors.Globals.GetValueOrDefault(Variable(name));
    private void Record(string name, int value) => Doors.SetGlobal(Variable(name), value);
    private bool First => Choice.Campaign == "fallout-1";
    private bool BeenAt((int X, int Y) at) => Progress.Walked.Contains($"{at.X / MapSquare},{at.Y / MapSquare}");

    // The first game's towns: heard of or passed through, with the ways in that have been found. Two of them are craters in the end.
    private IEnumerable<ClassicTravelStop> FirstStops()
    {
        bool cathedral = Fact("MASTER_BLOWN") != 0, vats = Fact("VATS_BLOWN") != 0;
        foreach (var stop in _catalog.Destinations)
        {
            var (id, town) = stop.AreaId switch
            {
                ClassicMapCatalog.CathedralCrater => (cathedral, ClassicMapCatalog.Cathedral),
                ClassicMapCatalog.BaseCrater => (vats, ClassicMapCatalog.Base),
                ClassicMapCatalog.Cathedral => (!cathedral, stop.AreaId),
                ClassicMapCatalog.Base => (!vats, stop.AreaId),
                _ => (true, stop.AreaId),
            };
            if (!id || _catalog.Destinations.FirstOrDefault(row => row.AreaId == town) is not { X: { } x, Y: { } y } place) continue;
            var visited = BeenAt((x, y));
            if (town != 0 && Doors.Globals.GetValueOrDefault(place.KnownBy) != 1 && !visited) continue;
            if (stop.AreaId == town && Doors.Globals.GetValueOrDefault(stop.OpenBy) == 0) continue;
            // The vault's inner doors are on the map after a day outside.
            if (town == 0 && stop.MapPath != _catalog.StartingMap && (Doors.CurrentGameTime ?? 0) < TicksPerDay) continue;
            yield return stop with { X = x, Y = y, Area = place.Area };
        }
    }

    // One step on foot over the ground it is taken on.
    private int StepTicks((int X, int Y) at)
    {
        var land = _catalog.Overland.Cost(at.X, at.Y);
        var known = Math.Clamp(Progress.Perks.GetValueOrDefault(Pathfinder), 0, 3);
        var pace = First ? 864000 / (int)(Math.Min(SkillOf(Outdoorsman), 100) / 100.0 * 60 + 60) : 18000;
        return pace * land * (4 - known) / 4;
    }

    private static (int X, int Y) Along((int X, int Y) from, (int X, int Y) to, int step, int steps) =>
        (from.X + (to.X - from.X) * step / Math.Max(1, steps), from.Y + (to.Y - from.Y) * step / Math.Max(1, steps));

    /// <summary>Goes towards a spot on the world map. The journey ends there, or where somebody is met or the campaign is over.</summary>
    internal ClassicRoadTrip SetOff(int x, int y, bool meetings = true)
    {
        Combat.RequireExploration();
        var land = _catalog.Overland;
        if (x < 0 || y < 0 || x >= land.Columns * ClassicOverland.Square || y >= land.Rows * ClassicOverland.Square) throw new InvalidDataException("That is off the world map.");
        var to = (X: x, Y: y);
        var from = WorldPosition ?? TownPosition ?? to;
        var end = to;
        ClassicRoadMeeting? meeting = null;
        var steps = Math.Max(Math.Abs(from.X - x), Math.Abs(from.Y - y));
        if (meetings && RandomContract is not null && CampaignRandom is not null)
        {
            var dice = new ClassicDice(this);
            var watch = First ? 0 : Progress.Driving ? Lookout * Engine().Pace : Lookout;
            double day = 0;
            for (var step = 1; step < steps && meeting is null; step++)
            {
                var at = Along(from, to, step, steps);
                if (First)
                {
                    day += StepTicks(at) / (double)TicksPerDay;
                    if (day < 1) continue;
                    day -= 1;
                }
                else if (step % watch != 0) continue;
                meeting = First ? MeetFirst(dice, at) : MeetSecond(dice, at);
                if (meeting is not null) end = at;
            }
            dice.Commit();
        }
        Cross(from, end);
        _worldPosition = end;
        Road(Journey(from, end));
        Changed?.Invoke();
        return new(end, Finished || PendingTravel is not null ? null : meeting, Finished || PendingTravel is not null);
    }

    private double _marched;
    private bool _afield;
    /// <summary>The player is out in the open country, not on any map.</summary>
    internal bool Afield => _afield;

    /// <summary>Steps off the map the player is on, into the country around it.</summary>
    internal void SetOut((int X, int Y) at)
    {
        Combat.RequireExploration();
        if (Moving || HitPoints <= 0) throw new InvalidOperationException("Nobody can set out now.");
        _road = _afield = true;
        _worldPosition = at;
    }

    /// <summary>How many steps of the world map pass between two looks at the clock and the car's cells.</summary>
    internal int Stride => Progress.Driving ? Engine().Pace : 1;

    /// <summary>One stride through the country, walked or driven in full. Time passes as on the world map; somebody may be met.</summary>
    internal ClassicRoadMeeting? March((int X, int Y) to)
    {
        if (!_afield || _worldPosition is not { } from) throw new InvalidOperationException("The player is not out in the country.");
        if (to == from || Finished || PendingTravel is not null) return null;
        ClassicRoadMeeting? meeting = null;
        var steps = Math.Max(Math.Abs(from.X - to.X), Math.Abs(from.Y - to.Y));
        var driving = Progress.Driving;
        var watch = Lookout * (driving ? Engine().Pace : 1);
        Cross(from, to);
        _worldPosition = to;
        var ticks = Journey(from, to);
        Road(ticks);
        if (Finished || PendingTravel is not null || RandomContract is null || CampaignRandom is null) return null;
        _marched += First ? ticks / (double)TicksPerDay : steps / (double)watch;
        if (_marched >= 1)
        {
            _marched -= 1;
            var dice = new ClassicDice(this);
            meeting = First ? MeetFirst(dice, to) : MeetSecond(dice, to);
            dice.Commit();
        }
        Changed?.Invoke();
        return meeting;
    }

    /// <summary>The ways into a town that lies at a spot of the map: those known, or the one found by walking up to it.</summary>
    internal ClassicTravelStop[] WaysInto(ClassicCountryPlace place)
    {
        var at = ((int)place.Address.X, (int)place.Address.Y);
        var known = KnownStops().Where(stop => (stop.X, stop.Y) == ((int?)at.Item1, (int?)at.Item2) && stop.AreaId >= 0).ToArray();
        return known.Length != 0 ? known : [.. place.Ways.Where(stop => !stop.Area.Contains("crater", StringComparison.OrdinalIgnoreCase)).Take(1)];
    }

    /// <summary>The way into a town the player took last, or else its first.</summary>
    internal ClassicTravelStop? WayInto(ClassicCountryPlace place) => WaysInto(place) is { Length: > 0 } ways ? ways.OrderByDescending(stop => _leftMaps.GetValueOrDefault(stop.MapPath, -1)).First() : null;

    /// <summary>Walks into a town from the country around it.</summary>
    internal void Reach(ClassicTravelStop stop)
    {
        if (!_afield) throw new InvalidOperationException("The player is not out in the country.");
        if (stop.AreaId >= 0 && !First) Progress = Progress with { Areas = Merge(Progress.Areas, [("0:" + stop.AreaId, 1)]) };
        if (stop is { X: { } x, Y: { } y })
        {
            Cross((x, y), (x, y));
            _worldPosition = (x, y);
        }
        _chosenStop = stop;
    }

    // Once a day three dice are thrown against the danger of the country. Nobody is met inside a town.
    private ClassicRoadMeeting? MeetFirst(ClassicDice dice, (int X, int Y) at)
    {
        int Three() => dice.Roll(1, 6, "road") + dice.Roll(1, 6, "road") + dice.Roll(1, 6, "road");
        var land = _catalog.Overland;
        if (Three() > land.Chance(at.X, at.Y, 0) || land.Towns.Any(town => town.Column == at.X / ClassicOverland.Square && town.Row == at.Y / ClassicOverland.Square)) return null;
        var rare = ClassicOverland.Rare.Where(row => !Progress.Met.ContainsKey(row.Map) && _catalog.MapCalled(row.Map) is not null).ToArray();
        if (rare.Length != 0 && Three() + Stats.Special[6] - 5 + 2 * Progress.Perks.GetValueOrDefault(Explorer) >= 18)
        {
            var drawn = dice.Roll(1, rare.Sum(row => row.Share), "road");
            var index = 0;
            while (drawn > rare[index].Share) drawn -= rare[index++].Share;
            return new(_catalog.MapCalled(rare[index].Map)!, new(rare[index].Map, 0, 1, true, null, [], null, [], 0), null, land.Zone(at.X, at.Y));
        }
        var places = FirstGrounds(at);
        return places.Length == 0 ? null : new(places[dice.Roll(0, places.Length - 1, "road")], null, null, land.Zone(at.X, at.Y));
    }

    private bool Holds(ClassicRoadCondition row, ClassicDice dice)
    {
        if (row.Fact == "rand") return dice.Roll(1, 100, "road") <= row.Argument;
        long value = row.Fact switch
        {
            "global" => Doors.Globals.GetValueOrDefault(row.Argument),
            "player" => ExperienceLevel,
            "time_of_day" => (Doors.CurrentGameTime ?? 0) % TicksPerDay / (TicksPerDay / 24),
            "days_played" => (Doors.CurrentGameTime ?? 0) / TicksPerDay,
            _ => throw new InvalidDataException("Unknown condition for a meeting."),
        };
        return row.Comparison switch { ">" => value > row.Value, "<" => value < row.Value, ">=" => value >= row.Value, "<=" => value <= row.Value, "==" => value == row.Value, _ => value != row.Value };
    }

    private ClassicRoadMeeting? MeetSecond(ClassicDice dice, (int X, int Y) at)
    {
        var land = _catalog.Overland;
        var hour = (Doors.CurrentGameTime ?? 0) % TicksPerDay / (TicksPerDay / 24);
        if (dice.Roll(0, 100, "road") >= land.Chance(at.X, at.Y, hour is >= 18 or < 6 ? 2 : hour >= 12 ? 1 : 0)) return null;
        var table = land.Table(at.X, at.Y);
        var likely = table.Events.Where(row => (row.Map is not null || !row.Special) && row.Map != "" && row.Chance > 0 && row.Uses - (row.Uses < 0 ? 0 : Progress.Met.GetValueOrDefault(row.Key)) != 0 &&
            row.Conditions.All(condition => Holds(condition, dice))).ToArray();
        if (likely.Length == 0) return null;
        var drawn = dice.Roll(0, likely.Sum(row => row.Chance), "road") + Stats.Special[6] - 5 + 2 * Progress.Perks.GetValueOrDefault(Explorer) + Progress.Perks.GetValueOrDefault(Ranger) + Progress.Perks.GetValueOrDefault(Scout);
        var index = 0;
        while (index < likely.Length - 1 && drawn >= likely[index].Chance) drawn -= likely[index++].Chance;
        var chosen = likely[index];
        var maps = chosen.Map is { } only ? only == MapPath ? [] : [only] : SecondGrounds(at, table);
        if (maps.Length == 0) return null;
        // Whoever knows the wild sees them first and can go round.
        var skill = Math.Min(95, SkillOf(Outdoorsman)) + land.Difficulty(at.X, at.Y);
        string? sight = null;
        if (dice.Roll(1, 100, "road") < skill)
        {
            if (skill < 100) AwardCombatExperience(100 - skill);
            sight = _catalog.Said("worldmap", chosen.Message) ?? "";
        }
        return new(maps[dice.Roll(0, maps.Length - 1, "road")], chosen, sight, land.Zone(at.X, at.Y));
    }

    // The first game's maps bring creatures of their own for every zone they know. This one belongs to nobody.
    private const string Nobodys = "-1";

    /// <summary>Animals of the open country go for the player where they stand.</summary>
    internal ClassicRoadMeeting? Attacked(ClassicBeastRecord[] beasts)
    {
        if (!_afield || Finished || PendingTravel is not null || _worldPosition is not { } at) return null;
        var maps = First ? FirstGrounds(at) : SecondGrounds(at, _catalog.Overland.Table(at.X, at.Y));
        if (maps.Length == 0) return null;
        var dice = new ClassicDice(this);
        var map = maps[dice.Roll(0, maps.Length - 1, "road")];
        dice.Commit();
        return new(map, null, null, First ? Nobodys : _catalog.Overland.Zone(at.X, at.Y)) { Beasts = beasts };
    }

    // The maps that look like the country there.
    private string[] FirstGrounds((int X, int Y) at) => [.. _catalog.Overland.Maps(_catalog.Overland.Ground(at.X, at.Y)).Where(path => path != MapPath)];
    private string[] SecondGrounds((int X, int Y) at, ClassicRoadTable table) =>
        [.. (table.Maps.Length != 0 ? table.Maps : _catalog.Overland.Maps(_catalog.Overland.Ground(at.X, at.Y))).Where(path => path != MapPath)];

    private ClassicRoadMeeting? _meeting;
    /// <summary>Goes to where somebody was met. That stretch of road is nobody's any more, whatever happened on it before.</summary>
    internal ClassicMapExit Meet(ClassicRoadMeeting meeting)
    {
        if (meeting.Map == MapPath) throw new InvalidOperationException("That place is already here.");
        Forget(meeting.Map);
        _meeting = meeting;
        if (First) Record("WORLD_TERRAIN", int.Parse(meeting.Zone, System.Globalization.CultureInfo.InvariantCulture));
        if (meeting.Event is { Uses: > 0 } rare) Progress = Progress with { Met = Merge(Progress.Met, [(rare.Key, Progress.Met.GetValueOrDefault(rare.Key) + 1)]) };
        var map = _catalog.Load(meeting.Map).Map;
        var starts = _catalog.RandomStarts(meeting.Map);
        if (starts.Length == 0) return new(meeting.Map, map.EnteringElevation, map.EnteringTile, map.EnteringRotation);
        var dice = new ClassicDice(this);
        var start = starts[dice.Roll(0, starts.Length - 1, "road")];
        dice.Commit();
        return new(meeting.Map, start.Elevation, start.Tile, map.EnteringRotation is >= 0 and < 6 ? map.EnteringRotation : 0);
    }

    // Nothing is kept of a place on the road once the party has moved on, except the people who went with it.
    private void Forget(string map)
    {
        if (map == MapPath) return;
        _leftMaps.Remove(map);
        Doors.Forget(map);
        CampaignEvents.Forget(map);
        Animations.Forget(map);
        Spatial.Forget(map);
        Inventory.Forget(map);
        var level = Residents.Load(map);
        var kept = Progress.PartyTrail.SelectMany(row => row).Concat(Progress.Party).ToHashSet(StringComparer.Ordinal);
        foreach (var resident in level.Residents.Where(row => !kept.Contains($"{map}:{row.Object.Serial}"))) Actors.Discard(level, resident.Object);
    }

    // The people met stand around the player and, if they are out for blood, go for whoever they are after.
    private void Encounter()
    {
        if (_meeting is not { } meeting) return;
        _meeting = null;
        if (meeting.Beasts.Length != 0)
        {
            Surround(meeting.Beasts);
            return;
        }
        if (meeting.Event is not { Groups.Length: > 0 } scene) return;
        var dice = new ClassicDice(this);
        var heading = dice.Roll(0, 5, "road");
        var taken = new HashSet<int> { Tile };
        var firsts = new List<int?>();
        var attacks = new List<(int Attacker, int Target)>();
        foreach (var group in scene.Groups)
        {
            var party = _catalog.Overland.Party(group.Party);
            var count = dice.Roll(group.Least, group.Most, "road") + (Progress.Party.Length > 2 ? 2 : 0);
            var bodies = new List<ClassicRoadBody>();
            var fallen = new List<bool>();
            var place = 0;
            foreach (var member in party.Members)
            {
                if (member.Pid >> 24 != 1 || !member.Conditions.All(row => Holds(row, dice))) continue;
                for (var number = member.Ratio is { } share ? Math.Max(1, share * count / 100) : 1; number > 0; number--)
                {
                    var spot = Stand(party, member.Distance ?? party.Distance, heading, place++, dice, taken);
                    if (spot < 0) continue;
                    var items = member.Items.Select(item => (item.Pid, Quantity: dice.Roll(item.Least, item.Most, "road"), item.Worn)).Where(item => item.Quantity > 0).ToArray();
                    bodies.Add(new(member.Pid, spot, Elevation, Toward(spot), member.Script, items));
                    fallen.Add(member.Dead);
                }
            }
            if (bodies.Count == 0)
            {
                firsts.Add(null);
                continue;
            }
            var serials = Residents.Meet(MapPath, [.. bodies]);
            RefreshResidents();
            if (party.Team is { } team) Actors.PrepareTraits([.. serials.Select(serial => new ClassicIntTraitAssignment(serial + 1, 1, 6, team))])();
            for (var index = 0; index < serials.Length; index++) if (fallen[index]) Combat.RecordHealth(MapPath, serials[index], null, 0, 20);
            firsts.Add(serials.Where((_, index) => !fallen[index]).Select(serial => (int?)serial).FirstOrDefault());
            heading = (heading + 3) % 6;
        }
        dice.Commit();
        if (scene.FightsAfter is { } after)
        {
            var target = after < firsts.Count ? firsts[after] + 1 : Dude;
            for (var index = 0; index < after; index++) if (firsts[index] is { } attacker && target is { } victim) attacks.Add((attacker + 1, victim));
        }
        Actors.EnterCreated();
        RefreshNavigation();
        foreach (var (attacker, victim) in attacks) Combat.RequestAttack(attacker, victim);
    }

    private void Surround(ClassicBeastRecord[] beasts)
    {
        var pack = new ClassicRoadParty([], "surrounding", 2, 7, null);
        var dice = new ClassicDice(this);
        var taken = new HashSet<int> { Tile };
        var bodies = new List<ClassicRoadBody>();
        foreach (var beast in beasts)
            if (Stand(pack, pack.Distance, 0, bodies.Count, dice, taken) is >= 0 and var spot)
                bodies.Add(new(beast.Critter, spot, Elevation, Toward(spot), beast.Script, []));
        dice.Commit();
        var serials = Residents.Meet(MapPath, [.. bodies]);
        RefreshResidents();
        Actors.EnterCreated();
        RefreshNavigation();
        foreach (var serial in serials) Combat.RequestAttack(serial + 1, Dude);
    }

    // The way to look from a hex to see the player.
    private int Toward(int spot) => Enumerable.Range(0, 6).MinBy(way => ClassicHexGrid.Neighbor(spot, way) is >= 0 and var next ? ClassicHexGrid.Distance(next, Tile) : int.MaxValue);

    // Around the player or drawn up in front of them, on the nearest free hex.
    private int Stand(ClassicRoadParty party, int? distance, int heading, int place, ClassicDice dice, HashSet<int> taken)
    {
        int Go(int tile, int direction, int steps)
        {
            for (; steps > 0; steps--)
            {
                var next = ClassicHexGrid.Neighbor(tile, (direction % 6 + 6) % 6);
                if (next < 0) break;
                tile = next;
            }
            return tile;
        }
        var reach = distance ?? Math.Max(1, Stats.Special[1] + dice.Roll(-2, 2, "road"));
        var gap = Math.Max(1, party.Spacing);
        int spot;
        if (party.Formation == "surrounding") spot = Go(Go(Tile, place, reach), dice.Roll(0, 5, "road"), dice.Roll(0, gap, "road"));
        else
        {
            var head = Go(Tile, heading, reach);
            var side = (place + 1) / 2 * gap;
            var left = place % 2 == 0;
            spot = party.Formation switch
            {
                "straight_line" => Go(head, heading + (left ? 2 : 4), side),
                "double_line" => Go(Go(head, heading, place % 2 * gap), heading + (place / 2 % 2 == 0 ? 2 : 4), (place / 2 + 1) / 2 * gap),
                "wedge" => Go(head, heading + (left ? 1 : 5), side),
                "cone" => Go(head, heading + (left ? 2 : 4), side + gap),
                "huddle" => place == 0 ? head : Go(head, place - 1, gap * ((place - 1) / 6 + 1)),
                _ => throw new InvalidDataException($"Nobody knows how to stand in a {party.Formation}."),
            };
        }
        var ring = new HashSet<int> { spot };
        for (var step = 0; step < 12; step++)
        {
            var free = ring.Order().FirstOrDefault(tile => Walkable.Contains(tile) && !taken.Contains(tile), -1);
            if (free >= 0)
            {
                taken.Add(free);
                return free;
            }
            ring = [.. ring.SelectMany(ClassicHexGrid.Neighbors)];
        }
        return -1;
    }

    internal bool VaultNeedsWater => Fact("FIND_WATER_CHIP") != 2;

    /// <summary>The first game counts the days its vault can still live on. Every midnight one is gone, wherever the player is.</summary>
    internal void Passed(long before, long after)
    {
        if (Finished) return;
        if (!First)
        {
            VillageCalls(before / TicksPerDay, after / TicksPerDay);
            return;
        }
        for (var day = before / TicksPerDay; day < after / TicksPerDay; day++)
        {
            if (!VaultNeedsWater || Fact("VAULT_WATER") is not (> 0 and var left)) return;
            Record("VAULT_WATER", --left);
            if (left is 100 or 50)
            {
                PendingFilms.Enqueue(left == 100 ? 11 : 12);
                Doors.Notify($"Vault 13 has water for {left} more days.");
            }
            if (left != 0) continue;
            PendingFilms.Enqueue(6);
            Doors.Notify("The water has run out. Vault 13 is lost.");
            Finished = true;
            return;
        }
    }

    // From out on the road the player sees what was left ticking go up.
    private void Tidings()
    {
        if (!First || Finished) return;
        void Gone(string countdown, string blown, string quest, int film, int renown, int? message)
        {
            if (Fact(countdown) is not (not 0 and var started) || unchecked(ClassicIntTimerOwner.ScriptTime(Doors.CurrentGameTime ?? 0) - started) <= 2400) return;
            PendingFilms.Enqueue(film);
            Record(quest, 2);
            Record("PLAYER_REPUATION", Math.Clamp(Fact("PLAYER_REPUATION") + renown, -100, 100));
            Record(countdown, 0);
            Record(blown, 1);
            AwardCombatExperience(10000);
            if (message is { } line && _catalog.Said("worldmap", line) is { } text) Doors.Notify(text);
        }
        Gone("VATS_COUNTDOWN", "VATS_BLOWN", "DESTROY_MASTER_4", 3, 5, 500);
        Gone("COUNTDOWN_TO_DESTRUCTION", "MASTER_BLOWN", "DESTROY_MASTER_5", 4, 10, null);
        if (Fact("VATS_BLOWN") == 0 || Fact("MASTER_BLOWN") == 0 || PendingTravel is not null || MapPath == _catalog.StartingMap) return;
        // Both are gone. The way leads home.
        var home = _catalog.Destinations.First(stop => stop.MapPath == _catalog.StartingMap);
        _worldPosition = (home.X!.Value, home.Y!.Value);
        Record("LOAD_MAP_INDEX", home.Entry);
        PendingTravel = home.Resolve(_catalog);
    }
}
