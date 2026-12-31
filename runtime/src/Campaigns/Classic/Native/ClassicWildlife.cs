using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>How one kind of animal lives: its paces in metres a second, how much room it needs, and what it hunts.</summary>
internal sealed record ClassicBeast(string Art, float Walk, float Run, float Girth, bool Timid = false, string[]? Hunts = null);
/// <summary>A pack of the first game's country, which keeps no list of its own that could be read.</summary>
internal sealed record ClassicPackRecipe(string[] Zones, int Critter, int Least, int Most, int Chance);
internal sealed record ClassicWildlifeRecipe(string Schema, ClassicBeast[] Beasts, ClassicPackRecipe[] FirstGame)
{
    internal const string Path = "config/classic-wildlife-v1.json";

    internal static ClassicWildlifeRecipe Read(ReadOnlySpan<byte> bytes)
    {
        var recipe = JsonSerializer.Deserialize<ClassicWildlifeRecipe>(bytes);
        return recipe is { Schema: "opennv-classic-wildlife/v1" } ? recipe : throw new InvalidDataException("The wildlife is absent or unsupported.");
    }
}

/// <summary>What the game's own record says about one creature.</summary>
internal sealed record ClassicBeastRecord(int Critter, ClassicBeast Kind, int Health, int Strength, int Dodge, int Script = -1);

internal enum ClassicDeed
{
    Stand,
    /// <summary>With its nose at the ground.</summary>
    Browse,
    /// <summary>Something its kind does now and then: yawning, scratching, looking about.</summary>
    Habit,
    Walk, Run, Bite, Hurt, Fall, Lie, Feed
}

internal sealed class ClassicAnimal(ClassicBeastRecord record, ClassicPack pack, Vector2 at)
{
    internal ClassicBeastRecord Record => record;
    internal ClassicPack Pack => pack;
    internal Vector2 At = at, Heading = Vector2.Down, Slot;
    internal int Health = record.Health;
    internal ClassicDeed Deed;
    /// <summary>For how long it has done what it does, and how far it has come doing it.</summary>
    internal float Since, Gone, Speed;
    internal float Pause;
    /// <summary>Which of the habits of its kind it shows, counted from nought; its body knows how many there are.</summary>
    internal int Habit;
    /// <summary>Whether it went down on its left side.</summary>
    internal bool OnItsLeft;
    internal ClassicAnimal? Victim;
    internal ClassicAnimal? KilledBy;
    internal (Vector2 From, float Left) Fear;
    internal bool Alive => Health > 0;

    internal void Begin(ClassicDeed deed)
    {
        if (Deed == deed) return;
        (Deed, Since) = (deed, 0);
    }
}

internal sealed class ClassicPack(Vector2 home, string? party)
{
    internal Vector2 Home { get; } = home;
    /// <summary>What the second game's tables call them.</summary>
    internal string? Party => party;
    internal readonly List<ClassicAnimal> Members = [];
    internal Vector2 Pasture;
    internal ClassicPack? Quarry;
    internal ClassicAnimal? Meal;
    internal float Rest, Hunger, Breath;
    internal float? DiedOut;
    internal IEnumerable<ClassicAnimal> Living => Members.Where(animal => animal.Alive);
    internal ClassicBeast Kind => Members[0].Record.Kind;
}

/// <summary>Which packs live on a square of the world map, by the game's own tables.</summary>
internal sealed class ClassicWildPacks(ClassicMapCatalog catalog, ClassicWildlifeRecipe recipe)
{
    private const int Animal = 1 << 24;
    private readonly Dictionary<int, ClassicBeastRecord?> _records = [];
    private readonly Dictionary<string, ClassicBeast> _kinds = recipe.Beasts.ToDictionary(kind => kind.Art, StringComparer.OrdinalIgnoreCase);
    private readonly IReadOnlyList<string> _pictures = Fallout1NativeLists.Read(catalog.Read("art/critters/critters.lst", out _));

    /// <summary>One of the packs that may live somewhere, by its share of the chances of all of them there.</summary>
    internal sealed record Choice(int Chance, int Least, int Most, string? Party, (ClassicBeastRecord Record, int Share)[] Kinds);

    /// <summary>The packs that may live at a spot of the map.</summary>
    internal Choice[] Choices(int x, int y) => catalog.Campaign == "fallout-1" ? First(x, y) : Second(x, y);

    /// <summary>The animals of a pack that lives there, or nobody.</summary>
    internal (string? Party, ClassicBeastRecord[] Animals) Draw(int x, int y, Random dice)
    {
        var choices = Choices(x, y);
        var drawn = dice.Next(Math.Max(1, choices.Sum(choice => choice.Chance)));
        foreach (var choice in choices)
        {
            if ((drawn -= choice.Chance) >= 0) continue;
            var count = dice.Next(choice.Least, choice.Most + 1);
            var shares = choice.Kinds.Sum(kind => kind.Share);
            return (choice.Party, [.. Enumerable.Range(0, count).Select(_ =>
            {
                var part = dice.Next(shares);
                return choice.Kinds.First(kind => (part -= kind.Share) < 0).Record;
            })]);
        }
        return (null, []);
    }

    private Choice[] First(int x, int y)
    {
        var zone = catalog.Overland.Zone(x, y);
        return [.. recipe.FirstGame.Where(pack => pack.Zones.Contains(zone)).Select(pack =>
            new Choice(pack.Chance, pack.Least, pack.Most, null, [(Known(Animal | pack.Critter) ?? throw new InvalidDataException($"Creature {pack.Critter} is no known animal."), 1)]))];
    }

    // People are met on the road. Only groups made up of animals alone live out here.
    private Choice[] Second(int x, int y) => [.. catalog.Overland.Table(x, y).Events.Where(row => !row.Special).SelectMany(row => row.Groups.Select(group => (row.Chance, Group: group)))
        .Select(row =>
        {
            var members = catalog.Overland.Party(row.Group.Party).Members.Where(member => !member.Dead).ToArray();
            var kinds = members.Select(member => (Record: (Known(member.Pid) is { } known ? known with { Script = member.Script } : null)!, Share: Math.Max(1, member.Ratio ?? 1))).ToArray();
            return kinds.Length == 0 || kinds.Any(kind => kind.Record is null) ? null : new Choice(Math.Max(1, row.Chance), row.Group.Least, row.Group.Most, row.Group.Party, kinds);
        }).OfType<Choice>()];

    private ClassicBeastRecord? Known(int critter)
    {
        if (_records.TryGetValue(critter, out var known)) return known;
        if (critter >> 24 != 1) return _records[critter] = null;
        var bytes = catalog.Read(Fallout1NativeObjectGraphReader.ResolvePrototype(catalog, critter).LogicalPath!, out _);
        var definition = ClassicCritterDefinition.Read(bytes);
        var picture = _pictures[(int)(definition.Fid & 0xfff)].Split(',')[0];
        return _records[critter] = _kinds.TryGetValue(picture, out var kind) ? new(critter, kind, definition.Stats[7], definition.Stats[11], definition.Stats[9]) : null;
    }
}

/// <summary>
/// The animals of the open country. They graze, wander, hunt, flee, fight and die by themselves; nothing here is staged.
/// All places are metres on the ground of the land.
/// </summary>
internal sealed class ClassicWildlife(Func<Vector2, Random, (string? Party, ClassicBeastRecord[] Animals)> packs, Func<Vector2, Vector2, float, bool> open, int seed)
{
    /// <summary>Animals farther away than this wait until somebody comes nearer.</summary>
    internal const float Reach = 420;
    internal const float Square = ClassicOverland.Square * ClassicCountryMap.Metres;
    private const float Sight = 115, Startle = 42, Notice = 16;
    /// <summary>The share of all squares where a pack lives, if any may.</summary>
    internal const float Settled = .55f;
    // How far a pack strays from its home, and how far it goes for new grass.
    private const float Wide = 130, Stroll = 38;
    /// <summary>After so many seconds others have moved in where a pack died out, if nobody was there to see it.</summary>
    private const float Vacant = 600;
    /// <summary>How long it takes to go down and lie still.</summary>
    internal const float SecondsToFall = 1;
    private const int MostHabits = 60;
    // How fast something that falls while it runs comes to rest, in metres a second each second.
    private const float Skids = 9;
    // Radians a second.
    private const float TurnsInAFight = 7;
    private readonly Random _dice = new(seed);
    private readonly Dictionary<(int, int), ClassicPack?> _land = [];
    private readonly List<ClassicPack> _awake = [];
    private float _clock;

    internal IEnumerable<ClassicAnimal> Awake => _awake.SelectMany(pack => pack.Members);
    internal int Kills { get; private set; }

    internal void Advance(float seconds, Vector2 eye)
    {
        _clock += seconds;
        Resettle(eye);
        Wake(eye);
        foreach (var pack in _awake) Lead(pack, seconds);
        foreach (var animal in Awake) Live(animal, seconds);
    }

    /// <summary>Somebody goes by. The timid keep away from them. Returns a pack that would rather have them for dinner.</summary>
    internal ClassicPack? Pass(Vector2 at, bool driving)
    {
        foreach (var animal in Awake.Where(animal => animal is { Alive: true, Record.Kind.Timid: true } && animal.At.DistanceTo(at) < (driving ? 45 : 16))) animal.Fear = (at, 3);
        return driving ? null : _awake.FirstOrDefault(pack => pack is { Quarry: null, Kind.Hunts.Length: > 0 } && pack.Living.Any(animal => animal.At.DistanceTo(at) < Notice));
    }

    /// <summary>They have gone after somebody, and are here no longer.</summary>
    internal void Leave(ClassicPack pack)
    {
        pack.Members.Clear();
        _awake.Remove(pack);
    }

    private float Between(float least, float most) => least + _dice.NextSingle() * (most - least);
    private Vector2 Somewhere(float reach) => Vector2.FromAngle(Between(0, MathF.Tau)) * reach * MathF.Sqrt(_dice.NextSingle());

    private void Resettle(Vector2 eye)
    {
        foreach (var (square, pack) in _land.Where(row => row.Value is { DiedOut: { } since } && _clock - since > Vacant && row.Value.Home.DistanceTo(eye) > Reach + Wide).ToArray())
            _land.Remove(square);
    }

    private void Wake(Vector2 eye)
    {
        _awake.Clear();
        var (column, row) = (Mathf.FloorToInt(eye.X / Square), Mathf.FloorToInt(eye.Y / Square));
        var reach = Mathf.CeilToInt(Reach / Square);
        for (var y = row - reach; y <= row + reach; y++)
            for (var x = column - reach; x <= column + reach; x++)
            {
                if (!_land.TryGetValue((x, y), out var pack)) _land.Add((x, y), pack = Settle(new((x + .5f) * Square, (y + .5f) * Square), new Random(SeedOf(x, y))));
                if (pack is { Members.Count: > 0 } && pack.Pasture.DistanceTo(eye) < Reach) _awake.Add(pack);
            }
    }

    private int SeedOf(int x, int y) => seed + x * 7919 + y * 104729;

    // The same packs live in the same squares every time, whichever way somebody comes.
    private ClassicPack? Settle(Vector2 middle, Random dice)
    {
        if (dice.NextSingle() > Settled) return null;
        var home = Enumerable.Range(0, 12).Select(_ => middle + new Vector2(dice.NextSingle() - .5f, dice.NextSingle() - .5f) * Square * .8f).Cast<Vector2?>().FirstOrDefault(at => open(at!.Value, at.Value, 3));
        if (home is not { } here) return null;
        var (party, animals) = packs(here, dice);
        if (animals.Length == 0) return null;
        var pack = new ClassicPack(here, party) { Pasture = here, Rest = Between(5, 60), Hunger = Between(5, 120) };
        foreach (var record in animals)
        {
            var animal = new ClassicAnimal(record, pack, here) { Heading = Vector2.FromAngle(Between(0, MathF.Tau)), Pause = Between(0, 9) };
            // Where there is no room for all of them, fewer live.
            if (Room(animal, 3 + 2.2f * MathF.Sqrt(animals.Length) * (1 + record.Kind.Girth)) is not { } slot) continue;
            (animal.Slot, animal.At) = (slot, here + slot);
            pack.Members.Add(animal);
        }
        return pack.Members.Count > 0 ? pack : null;
    }

    /// <summary>A place on the pack's pasture where the animal can stand and no other of its pack does, seen from the middle.</summary>
    private Vector2? Room(ClassicAnimal animal, float reach)
    {
        var (pack, girth) = (animal.Pack, animal.Record.Kind.Girth);
        for (var tries = 0; tries < 16; tries++, reach += girth * .5f)
        {
            var slot = Somewhere(reach);
            var at = pack.Pasture + slot;
            if (open(at, at, girth) && !pack.Members.Any(other => other != animal && Crowd(animal, other, at, pack.Pasture + other.Slot))) return slot;
        }
        return null;
    }

    private static bool Crowd(ClassicAnimal one, ClassicAnimal other, Vector2 at, Vector2 there) => at.DistanceTo(there) < 1.5f * (one.Record.Kind.Girth + other.Record.Kind.Girth);

    // What the pack is about: a pasture for a while, then another, and from time to time a hunt.
    private void Lead(ClassicPack pack, float seconds)
    {
        if (!pack.Living.Any()) return;
        var middle = pack.Living.Aggregate(Vector2.Zero, (sum, animal) => sum + animal.At) / pack.Living.Count();
        if (pack.Quarry is { } quarry)
        {
            // A quarry that has left the part of the land that lives is given up.
            if (pack.Breath > 0 && _awake.Contains(quarry) && quarry.Living.Any(animal => animal.At.DistanceTo(middle) < Sight * 1.5f)) return;
            (pack.Quarry, pack.Hunger, pack.Rest) = (null, Between(60, 180), 0);
            foreach (var animal in pack.Members) animal.Victim = null;
        }
        if ((pack.Hunger -= seconds) <= 0 && pack.Kind.Hunts is { Length: > 0 } hunts)
        {
            pack.Hunger = Between(8, 20);
            pack.Quarry = _awake.Where(other => other != pack && other.Members.Count > 0 && hunts.Contains(other.Kind.Art))
                .Where(other => other.Living.Any(animal => animal.At.DistanceTo(middle) < Sight)).MinBy(other => other.Pasture.DistanceTo(middle));
            pack.Breath = Between(14, 30);
            if (pack.Quarry is not null)
            {
                pack.Meal = null;
                return;
            }
        }
        if ((pack.Rest -= seconds) > 0) return;
        pack.Meal = null;
        pack.Rest = Between(70, 220);
        var next = pack.Pasture + Somewhere(Stroll);
        if (next.DistanceTo(pack.Home) < Wide && open(next, next, 2)) pack.Pasture = next;
    }

    private void Live(ClassicAnimal animal, float seconds)
    {
        animal.Since += seconds;
        if (Busy(animal, seconds)) return;
        var kind = animal.Record.Kind;
        if ((animal.Fear.Left -= seconds) > 0)
        {
            Go(animal, animal.At + (animal.At - animal.Fear.From).Normalized() * 20, kind.Run, seconds);
            return;
        }
        if (Prey(animal) is { } prey)
        {
            Hunt(animal, prey, seconds);
            return;
        }
        if (animal.Pack.Meal is { Alive: false } meal && _awake.Contains(meal.Pack))
        {
            if (AtMeal(animal, meal, seconds)) return;
        }
        var spot = animal.Pack.Pasture + animal.Slot;
        var crowded = animal.Pack.Members.Any(other => other != animal && Crowd(animal, other, animal.At, other.At));
        if (animal.At.DistanceTo(spot) > (animal.Deed == ClassicDeed.Walk || crowded ? .6f : 5) && Go(animal, spot, kind.Walk, seconds)) return;
        if (crowded || !open(spot, spot, kind.Girth)) animal.Slot = Room(animal, 8) ?? animal.Slot;
        animal.Speed = 0;
        if ((animal.Pause -= seconds) > 0) return;
        animal.Pause = Between(4, 14);
        // Now and then it takes a few steps, or it goes on with what lies before its nose.
        if (_dice.Next(8) == 0) animal.Slot = Room(animal, 6 + 2 * animal.Pack.Members.Count) ?? animal.Slot;
        Idle(animal);
    }

    private void Idle(ClassicAnimal animal)
    {
        animal.Habit = _dice.Next(MostHabits);
        var next = _dice.Next(10) switch
        {
            < 5 => ClassicDeed.Browse,
            < 8 => ClassicDeed.Habit,
            _ => ClassicDeed.Stand
        };
        // The same habit twice in a row starts again.
        if (next == ClassicDeed.Habit) animal.Begin(ClassicDeed.Stand);
        animal.Begin(next);
    }

    // The pack gathers around the body, including any distance it slid after the blow.
    // Only an animal in reach and facing it can feed. There is no further strike or damage.
    private bool AtMeal(ClassicAnimal animal, ClassicAnimal meal, float seconds)
    {
        var reach = animal.Record.Kind.Girth + meal.Record.Kind.Girth + .45f;
        var place = meal.At + animal.Slot;
        if (animal.At.DistanceTo(meal.At) > reach)
        {
            if (animal.At.DistanceTo(place) > .25f) return Go(animal, place, animal.Record.Kind.Walk, seconds);
            animal.Speed = 0;
            animal.Begin(ClassicDeed.Stand);
            Faces(animal, meal.At, seconds);
            return true;
        }
        animal.Speed = 0;
        if (!Faces(animal, meal.At, seconds) || animal.Deed == ClassicDeed.Feed && animal.Since > 1.7f)
            animal.Begin(ClassicDeed.Stand);
        else if (animal.Deed != ClassicDeed.Stand || animal.Since > 1.5f)
            animal.Begin(ClassicDeed.Feed);
        return true;
    }

    // A bite, a blow and a fall have to run their course.
    private bool Busy(ClassicAnimal animal, float seconds)
    {
        switch (animal.Deed)
        {
            case ClassicDeed.Lie: return true;
            case ClassicDeed.Fall:
                Skid(animal, seconds);
                if (animal.Since > SecondsToFall) animal.Begin(ClassicDeed.Lie);
                return true;
            case ClassicDeed.Hurt:
                if (animal.Since < .5f) return true;
                animal.Begin(ClassicDeed.Stand);
                return false;
            case ClassicDeed.Bite:
                if (animal.Victim is { } before) Faces(animal, before.At, seconds);
                if (animal.Since >= .45f && animal.Victim is { } victim)
                {
                    animal.Victim = null;
                    Strike(animal, victim);
                }
                if (animal.Since < 1.1f) return true;
                animal.Begin(ClassicDeed.Stand);
                return false;
            default: return false;
        }
    }

    // Whoever is brought down on the run slides on for a moment.
    private void Skid(ClassicAnimal animal, float seconds)
    {
        animal.Speed = Mathf.MoveToward(animal.Speed, 0, Skids * seconds);
        var to = animal.At + FreeStep(animal, animal.Heading * animal.Speed * seconds);
        if (open(animal.At, to, animal.Record.Kind.Girth * .6f)) animal.At = to;
    }

    private static ClassicAnimal? Prey(ClassicAnimal animal) => animal.Pack.Quarry?.Living.MinBy(other => other.At.DistanceSquaredTo(animal.At));

    private void Hunt(ClassicAnimal animal, ClassicAnimal prey, float seconds)
    {
        var far = animal.At.DistanceTo(prey.At);
        var kind = animal.Record.Kind;
        var reach = kind.Girth + prey.Record.Kind.Girth + .35f;
        if (far < reach)
        {
            animal.Speed = Mathf.MoveToward(animal.Speed, 0, 3 * Skids * seconds);
            if (!Faces(animal, prey.At, seconds)) return;
            animal.Speed = 0;
            animal.Victim = prey;
            animal.Begin(ClassicDeed.Bite);
            return;
        }
        // It creeps up until it is noticed or near enough, and then it runs.
        var runs = far < Startle * .8f || prey.Fear.Left > 0 || prey.Pack.Quarry == animal.Pack;
        if (runs) animal.Pack.Breath -= seconds / animal.Pack.Living.Count();
        if (far < Startle && runs) Alarm(prey.Pack, animal);
        Go(animal, prey.At, runs ? kind.Run : kind.Walk, seconds);
    }

    /// <summary>Turns towards somebody close by, and says whether it looks at them now.</summary>
    private static bool Faces(ClassicAnimal animal, Vector2 at, float seconds)
    {
        var off = animal.Heading.AngleTo(at - animal.At);
        var most = TurnsInAFight * seconds;
        animal.Heading = animal.Heading.Rotated(Math.Clamp(off, -most, most));
        return Math.Abs(off) < .5f;
    }

    // The timid run for it. The others turn on whoever is after them.
    private void Alarm(ClassicPack pack, ClassicAnimal hunter)
    {
        if (!pack.Kind.Timid)
        {
            if (pack.Quarry is null) (pack.Quarry, pack.Breath) = (hunter.Pack, 40);
            return;
        }
        foreach (var animal in pack.Living.Where(animal => animal.At.DistanceTo(hunter.At) < Startle)) animal.Fear = (hunter.At, Between(2, 5));
    }

    private void Strike(ClassicAnimal animal, ClassicAnimal victim)
    {
        if (!victim.Alive || animal.At.DistanceTo(victim.At) > animal.Record.Kind.Girth + victim.Record.Kind.Girth + 1) return;
        Alarm(victim.Pack, animal);
        if (_dice.Next(100) >= Math.Clamp(85 - victim.Record.Dodge, 25, 95)) return;
        victim.Health -= _dice.Next(1, animal.Record.Strength + 3);
        if (victim.Alive)
        {
            // Badly hurt it has had enough.
            if (victim.Health < victim.Record.Health * .35f) victim.Fear = (animal.At, Between(5, 9));
            else if (victim.Deed != ClassicDeed.Bite && _dice.Next(3) == 0)
            {
                victim.Speed = 0;
                victim.Begin(ClassicDeed.Hurt);
            }
            return;
        }
        victim.KilledBy = animal;
        victim.OnItsLeft = victim.Heading.Cross(victim.At - animal.At) < 0;
        victim.Begin(ClassicDeed.Fall);
        Kills++;
        // One is enough. The others lose heart, and whoever brought it down eats.
        victim.Pack.Quarry = null;
        foreach (var other in victim.Pack.Living) (other.Victim, other.Fear) = (null, (animal.At, Between(4, 9)));
        if (!victim.Pack.Living.Any()) victim.Pack.DiedOut = _clock;
        var pack = animal.Pack;
        pack.Meal = victim;
        (pack.Quarry, pack.Pasture, pack.Rest, pack.Hunger) = (null, victim.At, Between(45, 110), Between(150, 400));
        // They stand round it, as close as there is room.
        var turn = (animal.At - victim.At).Angle();
        var company = pack.Living.OrderBy(hunter => Mathf.PosMod((hunter.At - victim.At).Angle() - turn, MathF.Tau)).ToArray();
        foreach (var hunter in company)
        {
            var girth = hunter.Record.Kind.Girth;
            var ring = Math.Max(girth + victim.Record.Kind.Girth + .2f, 2.5f * girth * company.Length / MathF.Tau);
            (hunter.Victim, hunter.Slot) = (null, Vector2.FromAngle(turn) * ring);
            turn += MathF.Tau / company.Length;
        }
    }

    /// <summary>One step towards a place, round what is in the way. False when there is no way on.</summary>
    private bool Go(ClassicAnimal animal, Vector2 to, float pace, float seconds)
    {
        var wanted = to - animal.At;
        if (wanted.LengthSquared() < .01f) return false;
        wanted = wanted.Normalized();
        foreach (var other in animal.Pack.Members)
            if (other != animal && other.At.DistanceSquaredTo(animal.At) is > 0 and var near && near < 4 * animal.Record.Kind.Girth * animal.Record.Kind.Girth)
                wanted += (animal.At - other.At) / MathF.Sqrt(near) * .8f;
        var ahead = 1 + animal.Record.Kind.Girth;
        foreach (var turn in Ways)
        {
            var way = wanted.Normalized().Rotated(turn);
            if (!open(animal.At, animal.At + way * ahead, animal.Record.Kind.Girth)) continue;
            var most = (pace > animal.Record.Kind.Walk * 1.2f ? 4.5f : 2.2f) * seconds;
            animal.Heading = animal.Heading.Rotated(Math.Clamp(animal.Heading.AngleTo(way), -most, most));
            animal.Speed = Mathf.MoveToward(animal.Speed, pace * Math.Max(.35f, animal.Heading.Dot(way)), 7 * seconds);
            var step = FreeStep(animal, animal.Heading * animal.Speed * seconds);
            if (step.LengthSquared() > 1e-9f && open(animal.At, animal.At + step, animal.Record.Kind.Girth * .6f))
            {
                animal.At += step;
                animal.Gone += step.Length();
            }
            animal.Begin(animal.Speed > (animal.Record.Kind.Walk + animal.Record.Kind.Run) / 2 ? ClassicDeed.Run : ClassicDeed.Walk);
            return true;
        }
        animal.Speed = 0;
        animal.Begin(ClassicDeed.Stand);
        return false;
    }

    // Project motion along the tangent of each neighbour's body until the entire step stays
    // on this side of contact. Include other packs and fallen animals. Never separate by teleport.
    private Vector2 FreeStep(ClassicAnimal animal, Vector2 step)
    {
        var length = step.Length();
        if (length == 0) return step;
        for (var pass = 0; pass < 3; pass++)
        {
            var changed = false;
            foreach (var pack in _awake)
                foreach (var other in pack.Members)
                {
                    if (other == animal) continue;
                    var toward = other.At - animal.At;
                    var size = animal.Record.Kind.Girth + other.Record.Kind.Girth;
                    if (toward.LengthSquared() >= (size + length) * (size + length)) continue;
                    var distance = toward.Length();
                    if (distance <= 1e-6f) continue;
                    var normal = toward / distance;
                    var excess = step.Dot(normal) - Math.Max(0, distance - size - .0005f);
                    if (excess < 1e-6f) continue;
                    if (pass == 2) return Vector2.Zero;
                    step -= normal * excess;
                    changed = true;
                }
            if (!changed) break;
        }
        return step;
    }
    private static readonly float[] Ways = [0, .5f, -.5f, 1, -1, 1.7f, -1.7f, 2.6f];
}
