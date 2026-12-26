using System.Numerics;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Missions;

/// <summary>Writes people and things, those of a mission as well as those with files of their own.</summary>
/// <param name="mission">The file of the mission they are in, if they are in one.</param>
internal sealed class ThingWriter(TacticsContent content, SharedPart part, string? mission)
{
    private const string EntityFolder = "entities/";

    private readonly HashSet<string> _written = new(StringComparer.Ordinal);
    private readonly List<(string From, string To)> _references = [];

    /// <summary>The identity of what a file describes, or nothing if the game has no such file.</summary>
    internal static string? EntityId(TacticsContent content, string file) => content.Install.Has(file) ? NameEntity(file) : null;

    internal static string NameEntity(string file)
    {
        var path = file.Replace('\\', '/');
        if (path.StartsWith(EntityFolder, StringComparison.OrdinalIgnoreCase)) path = path[EntityFolder.Length..];
        // Characters and entities of one name are different files, and only the ending of the first is kept.
        return SharedIdentity.Entity(TacticsSource.Game, path.EndsWith(".ent", StringComparison.OrdinalIgnoreCase) ? path[..^".ent".Length] : path);
    }

    /// <summary>A place in the axes of the export.</summary>
    internal static float[] Position(TacticsTriple place) => [place.X, place.Y, -place.Z];

    internal static float[] Numbers(TacticsTriple three) => [three.X, three.Y, three.Z];

    internal MissionPerson Person(TacticsActor actor)
    {
        var hands = actor.Hands;
        // What is attached to somebody is their mind, which is written with them.
        var placed = actor.Mind is null ? actor.Placed : actor.Placed with { Attached = null };
        return new(Thing(placed, actor.Dyes), actor.Race, actor.Gender, actor.Level, actor.State, actor.Role, actor.Rank, actor.Reward, Attributes(actor.Abilities), Attributes(actor.Modifiers), actor.Now,
            Held(hands.First), Held(hands.Second), Held(hands.Armour), NullIfEmpty(hands.Instead), NullIfEmpty(actor.Fists.OfType<TacticsItem>().Select(Item).ToArray()), Carried(actor.Things),
            actor.SaysInPassing, actor.SaysWhenAsked, Mind(actor));
    }

    private MissionItem? Held(TacticsItem? item) => item is null ? null : Item(item);

    internal MissionItem Item(TacticsItem item)
    {
        var written = new MissionItem(Thing(item.Placed), item.Count, item.Weight, item.Value, item.CanBeLooted, item.LeavesWithMission, Attributes(item.Requirements), Attributes(item.Effect));
        return item.Use switch
        {
            TacticsPlainUse => written,
            TacticsWeapon weapon => written with { Weapon = Weapon(item, weapon) },
            TacticsAmmo ammo => written with { Ammo = ammo },
            TacticsArmour armour => written with { Armour = armour },
            TacticsConsumable consumable => written with { Consumable = Consumable(consumable) },
            TacticsSkillAid aid => written with { SkillAid = aid },
            TacticsBook book => written with { Book = book },
            TacticsTrap trap => written with { Trap = trap },
            TacticsHolodisk holodisk => written with { Holodisk = holodisk },
            TacticsFlag flag => written with { Flag = new(flag.Team, Reference(item.Placed, flag.Shown)) },
            var other => throw new NotSupportedException($"The export has no word for {other.GetType().Name}."),
        };
    }

    internal MissionFixture Fixture(TacticsFixture fixture)
    {
        var written = new MissionFixture(Thing(fixture.Placed, fixture.Dyes));
        return fixture.Part switch
        {
            // The first is known by its kind, and the second is named among what is not understood.
            TacticsAlarm or TacticsUnknownPart => written,
            TacticsContainer container => written with { Container = new(container.Lock, container.Open, container.AlwaysOpen, container.Sounds, container.MostWeight, Carried(container.Things)) },
            TacticsLeaf leaf => written with { Door = leaf },
            TacticsSwitch lever => written with { Switch = lever },
            TacticsLamp lamp => written with { Lamp = Lamp(lamp) },
            TacticsStart start => written with { Start = start },
            TacticsWaypoint waypoint => written with { Waypoint = waypoint },
            TacticsBreakable breakable => written with { Breakable = Breakable(breakable) },
            TacticsVehicle vehicle => written with { Vehicle = Vehicle(fixture.Placed, vehicle) },
            TacticsRadiation radiation => written with { Radiation = radiation },
            TacticsDeathtrap deathtrap => written with { Deathtrap = deathtrap },
            TacticsEffect effect => written with { Effect = effect },
            TacticsPowerNode node => written with { PowerNode = node },
            TacticsScenery scenery => written with { Scenery = scenery },
            TacticsOverlay overlay => written with { Overlay = overlay },
            var other => throw new NotSupportedException($"The export has no word for {other.GetType().Name}."),
        };
    }

    internal SideOrders Orders(TacticsOrders orders) => new(Thing(orders.Placed), orders.Movement, orders.Target, orders.MovePriority, orders.Aggression, orders.Mobility, orders.Communication,
        orders.MoveTogether, orders.Zone, orders.Retreat, orders.NeverLeavesZone, Reference(orders.Placed, orders.Start), Reference(orders.Placed, orders.Follows));

    /// <summary>Names every link to something that is no longer there, or that belongs to nobody. Called once everything is written.</summary>
    internal void NameLooseEnds()
    {
        foreach (var (from, to) in _references.Where(reference => !_written.Contains(reference.To))) part.Unsupported(from, $"It is linked to {to}, which the mission does not have.");
    }

    private MissionThing Thing(TacticsPlaced placed, TacticsDyes? dyes = null)
    {
        // Something that is carried in a file of its own has no number, and all of a mission have different ones.
        var id = mission is not null && placed.Slot > 0 ? SharedIdentity.InMission(TacticsSource.Game, mission, placed.Slot) : null;
        if (id is not null) _written.Add(id);
        var sequence = placed.Sequence == 0 ? (int?)null : placed.Sequence;
        return new(id, placed.Kind, placed.Name, placed.Name is null ? null : content.Texts.NameOf(placed.Name)?.Name, placed.InnerName, placed.Tag, placed.File is null ? null : EntityId(content, placed.File), placed.Type,
            placed.Sprite, sequence, placed.Player, placed.Stand is { } stand ? Position(stand.Place) : null, placed.Stand is { } looking ? Turn(looking.Ahead) : null,
            Reference(placed, placed.Attached), Reference(placed, placed.Trap), Reference(placed, placed.Vehicle), Colours(dyes));
    }

    private string? Reference(TacticsPlaced from, TacticsLink? link)
    {
        if (link is null || mission is null) return null;
        var to = SharedIdentity.InMission(TacticsSource.Game, mission, link.Value.Slot);
        _references.Add((SharedIdentity.InMission(TacticsSource.Game, mission, from.Slot), to));
        return to;
    }

    /// <summary>The turn that makes something look along a direction. Without one it looks along -Z.</summary>
    private static float[] Turn(TacticsTriple ahead)
    {
        var way = Vector3.Normalize(new(ahead.X, ahead.Y, -ahead.Z));
        if (!float.IsFinite(way.X)) return [0, 0, 0, 1];
        var turn = Quaternion.CreateFromYawPitchRoll(MathF.Atan2(-way.X, -way.Z), MathF.Asin(Math.Clamp(way.Y, -1, 1)), 0);
        return [turn.X, turn.Y, turn.Z, turn.W];
    }

    private static SpriteColours? Colours(TacticsDyes? dyes) => dyes is null or { Base: null, Skin: null, Hair: null, Team: null } ? null : new(Colour(dyes.Base), Colour(dyes.Skin), Colour(dyes.Hair), Colour(dyes.Team));

    private static float[]? Colour(TacticsDyed? dyed) => dyed is null ? null : [.. Numbers(dyed.Colour), dyed.First, dyed.Second];

    private static Abilities? Attributes(TacticsAttributes attributes)
    {
        if (attributes.Values.Count == 0) return null;
        var tagged = TacticsAttributes.Skills.Where(attributes.IsTagged).ToArray();
        var values = attributes.Values.Where(value => !(value.Key.StartsWith("tg", StringComparison.Ordinal) && TacticsAttributes.Skills.Contains(value.Key[2..])));
        return new(values.ToDictionary(value => value.Key, value => value.Value, StringComparer.Ordinal), NullIfEmpty(tagged));
    }

    private PersonMind? Mind(TacticsActor actor)
    {
        if (actor.Mind is not { } mind) return null;
        // Their orders are written with those of all others.
        var orders = mind.Orders is { Placed.Slot: > 0 and var slot } && mission is not null ? SharedIdentity.InMission(TacticsSource.Game, mission, slot) : null;
        return new(mind.Nature, mind.Tactic, mind.Sneaks, mind.TakesCover, mind.Taunts, mind.Asleep, mind.WantedItem, mind.TargetRating, orders);
    }

    private CarriedItem[]? Carried(IReadOnlyList<TacticsCarried> things) => NullIfEmpty(things.Select(thing => new CarriedItem(Item(thing.Item), thing.Count)).ToArray());

    private WeaponUse Weapon(TacticsItem item, TacticsWeapon weapon) => new(weapon.Modes, weapon.Type, weapon.LeastDamage, weapon.MostDamage, weapon.Damage, weapon.SpecialDamage, weapon.Radius, weapon.Ammo, weapon.Variant,
        weapon.Magazine, weapon.Sound, weapon.Projectile, weapon.Perk, weapon.CanBeRemoved, weapon.BreaksUser, Attributes(weapon.Modifiers), Held(weapon.Loaded), Reference(item.Placed, weapon.Target));

    private static ConsumableUse Consumable(TacticsConsumable consumable) => new([.. consumable.Doses.Select(Step)], consumable.Category, consumable.Least, consumable.Most, consumable.Heals,
        consumable.Addiction is { } addiction ? Step(addiction) : null, consumable.ChanceOfAddiction, consumable.OverdosePoints);

    private static MedicineStep Step(TacticsDose dose) => new(dose.Step, dose.Enabled, dose.Duration, dose.DurationUnit, Attributes(dose.Changes), dose.Points.Count > 0 ? dose.Points : null);

    private static LampPart Lamp(TacticsLamp lamp) => new(lamp.Radius, lamp.First is { } first ? Numbers(first) : null, lamp.Second is { } second ? Numbers(second) : null, lamp.Period, lamp.Pattern, lamp.Repeats,
        lamp.Low, lamp.High, lamp is { UsesArc: true, Arc: { } arc } ? float.DegreesToRadians(arc) : null, lamp.OnlyAtNight, lamp.CanBeSwitched, lamp.HasFog, lamp.Fog);

    private static BreakablePart Breakable(TacticsBreakable breakable) => new(breakable.Leaves, breakable.Metal, Attributes(breakable.Abilities), breakable.Now, breakable.Radius, breakable.LeastDamage, breakable.MostDamage,
        breakable.Damage, breakable.SpecialDamage, breakable.Variant, breakable.On, breakable.Sounds);

    private VehiclePart Vehicle(TacticsPlaced placed, TacticsVehicle vehicle) => new(vehicle.HasGunner, vehicle.Type, vehicle.Passengers, vehicle.Acceleration, vehicle.Speed, vehicle.RunSpeed, vehicle.TurningRate,
        vehicle.Size.Width, vehicle.Size.Length, vehicle.Size.Height, vehicle.Button, Attributes(vehicle.Requirements), Attributes(vehicle.Abilities), vehicle.Now, Held(vehicle.Weapon), Carried(vehicle.Things),
        Reference(placed, vehicle.Needed));

    private static T[]? NullIfEmpty<T>(IReadOnlyList<T> list) => list.Count > 0 ? [.. list] : null;
}
