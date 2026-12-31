using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>Something that stands in a mission and is neither alive nor carried.</summary>
internal sealed record TacticsFixture(TacticsPlaced Placed, TacticsDyes Dyes, TacticsPart Part)
{
    internal static TacticsFixture Read(TacticsEntity entity, TacticsEntityReader others)
    {
        var form = new TacticsForm(entity.Values);
        var placed = TacticsPlaced.Read(entity, form);
        var fixture = new TacticsFixture(placed, TacticsDyes.Read(form), TacticsPart.Read(entity.Kind, form, others));
        return fixture with { Placed = placed with { NotUnderstood = form.NotUnderstood() } };
    }
}

/// <summary>What a thing does where it stands.</summary>
internal abstract record TacticsPart
{
    internal static TacticsPart Read(string kind, TacticsForm form, TacticsEntityReader others) => kind switch
    {
        "Container" => TacticsContainer.Read(form, others),
        "Door" or "RotatingDoor" => TacticsLeaf.Read(form, turns: kind == "RotatingDoor"),
        "Switch" => new TacticsSwitch(form.Switch("On") ?? false, form.Text("Sound Type"), form.Text("Key TagName"), form.Switch("Is Reuseable"), form.Switch("Brain Extractor") ?? false, Difficulty: null),
        "ScienceSwitch" => new TacticsSwitch(form.Switch("On") ?? false, form.Text("Sound Type"), KeyTag: null, Reusable: null, TakesBrains: false, form.Whole("Science Difficulty")),
        "Light" => TacticsLamp.Read(form),
        "SpawnPoint" => new TacticsStart(form.Text("Type"), form.Whole("desiredTeam")),
        "WayPoint" => TacticsWaypoint.Read(form),
        "Breakable" or "StateBreakable" => TacticsBreakable.Read(form),
        "Vehicle" => TacticsVehicle.Read(form, others),
        "Radiation" => ReadRadiation(form),
        "Deathtrap" => new TacticsDeathtrap(form.Text("Damage Type"), form.Whole("Damage"), form.Number("Repeat Interval"), form.Switch("Animated") ?? false),
        "EffectSpawn" => new TacticsEffect(form.Text("Sprite to use"), form.Text("Light to attach"), form.Text("Wav to play"), form.Whole("Random delay")),
        "PowerNode" => ReadPowerNode(form),
        "Alarm" => new TacticsAlarm(),
        "StateScenary" => new TacticsScenery(form.Switch("On:")),
        "Scenary" => new TacticsScenery(On: null),
        "Overlay" => new TacticsOverlay(form.Switch("isCurrent") ?? false),
        _ => new TacticsUnknownPart(),
    };

    private static TacticsRadiation ReadRadiation(TacticsForm form) => new(form.Number("Radius"));

    private static TacticsPowerNode ReadPowerNode(TacticsForm form)
    {
        form.Pass("currentAction");
        return new(form.Number("Max Hit Points"), form.Whole("Armour Class"));
    }
}

/// <summary>A kind of thing that nobody has understood yet.</summary>
internal sealed record TacticsUnknownPart : TacticsPart;

/// <param name="On">Whether it works. Only some scenery can.</param>
internal sealed record TacticsScenery(bool? On) : TacticsPart;

/// <summary>Sets off everybody around when somebody reaches it.</summary>
internal sealed record TacticsAlarm : TacticsPart;

/// <summary>A picture that the game lays over another.</summary>
internal sealed record TacticsOverlay(bool Current) : TacticsPart;

/// <param name="Radius">In metres.</param>
internal sealed record TacticsRadiation(float? Radius) : TacticsPart;

internal sealed record TacticsPowerNode(float? HitPoints, int? ArmourClass) : TacticsPart;

internal sealed record TacticsDeathtrap(string? Damage, int? Points, float? Pause, bool Moves) : TacticsPart;

internal sealed record TacticsEffect(string? Sprite, string? Light, string? Sound, int? MostDelay) : TacticsPart;

/// <param name="UnlockChance">Added to the chance of picking the lock, in percent.</param>
internal sealed record TacticsLock(bool Locked, bool? CanBeLocked, int? UnlockChance)
{
    internal static TacticsLock Read(TacticsForm form) => new(form.Switch("Is Locked") ?? false, form.Switch("Is Lockable"), form.Whole("Chance to Unlock"));
}

/// <param name="MostWeight">How much goes into it.</param>
internal sealed record TacticsContainer(TacticsLock Lock, bool Open, bool AlwaysOpen, string? Sounds, int? MostWeight, IReadOnlyList<TacticsCarried> Things) : TacticsPart
{
    internal static TacticsContainer Read(TacticsForm form, TacticsEntityReader others)
    {
        // Whether it stands open is also written as the name of a movement.
        form.Pass("Action");
        return new(TacticsLock.Read(form), form.Switch("Is Open") ?? false, form.Switch("Is Always Open") ?? false, form.Text("Type of sounds"), form.Whole("Maximum Weight"), others.Inventory(form, "Inventory"));
    }
}

/// <summary>The leaf of a door.</summary>
/// <param name="Turns">It turns on hinges, and does not slide.</param>
/// <param name="ClosesAgain">By itself after <paramref name="TimeOpen"/>.</param>
/// <param name="OpensByItself">For whoever comes as near as <paramref name="Sensor"/> metres.</param>
internal sealed record TacticsLeaf(TacticsLock Lock, bool Turns, bool Open, bool? OpensOutwards, bool ClosesAgain, int? TimeOpen, bool OpensByItself, float? Sensor, bool IsTrapdoor, bool IsLaser, bool Broken, bool? Reusable, string? Sounds) : TacticsPart
{
    internal static TacticsLeaf Read(TacticsForm form, bool turns) => new(TacticsLock.Read(form), turns, form.Switch("Is Open") ?? false, form.Switch("Open Outwards"), form.Switch("Auto Close") ?? false,
        form.Whole("Time Open"), form.Switch("Sensor Open") ?? false, form.Number("Sensor Range"), form.Switch("Trap Door") ?? false, form.Switch("Laser Door") ?? false, form.Switch("Broken") ?? false,
        form.Switch("Is Reuseable"), form.Text("Type of sounds"));
}

/// <param name="KeyTag">The tag of the thing without which it does not move.</param>
/// <param name="Difficulty">What makes it hard for the skill of science.</param>
internal sealed record TacticsSwitch(bool On, string? Sounds, string? KeyTag, bool? Reusable, bool TakesBrains, int? Difficulty) : TacticsPart;

/// <param name="Radius">In metres.</param>
/// <param name="Second">The colour it changes to and from.</param>
/// <param name="Period">The milliseconds for each letter of the pattern.</param>
/// <param name="Pattern">Its brightness over time, from a for dark to z for bright.</param>
/// <param name="Arc">In degrees, where it does not shine all around.</param>
internal sealed record TacticsLamp(float? Radius, TacticsTriple? First, TacticsTriple? Second, int? Period, string? Pattern, bool Repeats, float? Low, float? High, bool UsesArc, int? Arc, bool OnlyAtNight, bool? CanBeSwitched,
    bool HasFog, float? Fog) : TacticsPart
{
    internal static TacticsLamp Read(TacticsForm form) => new(form.Number("Radius (meters)"), Colour(form, "Color1"), Colour(form, "Color2"), form.Whole("Rate of change (ms)"), form.Text("Intensity string (a-z)"),
        form.Switch("Repeating light intenstity") ?? false, form.Number("Low Bound"), form.Number("High Bound"), form.Switch("Use Arc") ?? false, form.Whole("Arc (degrees)"), form.Switch("Night Only") ?? false,
        form.Switch("On/Off switch"), form.Switch("Use Fog") ?? false, form.Number("Fog Alpha"));

    private static TacticsTriple? Colour(TacticsForm form, string name) => form.Reader(name, TacticsFieldKind.Colour)?.Triple();
}

/// <summary>Where somebody enters the mission.</summary>
/// <param name="Type">For whom it is, and whether it is for a first or a later visit.</param>
internal sealed record TacticsStart(string? Type, int? Team) : TacticsPart;

/// <param name="Next">The numbers of the waypoints to go on to. One of them is chosen.</param>
/// <param name="Pause">In seconds.</param>
/// <param name="Action">The movement they play there.</param>
/// <param name="Looks">They turn the way the waypoint looks.</param>
internal sealed record TacticsWaypoint(int Number, string? Next, float? Pause, string? Action, bool RepeatsAction, bool Looks) : TacticsPart
{
    internal static TacticsWaypoint Read(TacticsForm form) => new(form.Whole("Waypoint Index") ?? 0, form.Text("Next Waypoint List"), form.Number("Pause Time"), form.Text("Action"),
        form.Switch("Repeat Action") ?? false, form.Switch("Use Direction") ?? false);
}

/// <summary>Something that breaks, and may take those around it with it.</summary>
/// <param name="Leaves">Once broken it is no longer in the way.</param>
internal sealed record TacticsBreakable(TacticsAttributes Abilities, TacticsPoints? Now, float? Radius, int? LeastDamage, int? MostDamage, string? Damage, string? SpecialDamage, string? Variant, bool Leaves, bool Metal, bool? On, string? Sounds) : TacticsPart
{
    internal static TacticsBreakable Read(TacticsForm form) => new(form.Attributes("Attributes"), form.Within("Current Attributes", TacticsPoints.Read), form.Number("Damage Radius"), form.Whole("Min Damage"), form.Whole("Max Damage"),
        form.Text("Damage Base Type"), form.Text("Damage Special Type"), form.Text("Ammo Variant"), form.Switch("Ethereal On Death") ?? false, form.Switch("Is Metal") ?? false, form.Switch("On:"), form.Text("Sound Type"));
}

/// <summary>Speeds and sizes are in the game's own numbers.</summary>
/// <param name="Requirements">What the driver has to be able to do.</param>
/// <param name="Needed">What has to be found before it goes.</param>
internal sealed record TacticsVehicle(string? Type, int? Passengers, float? Acceleration, float? Speed, float? RunSpeed, int? TurningRate, (float? Width, float? Length, float? Height) Size, string? Button, bool HasGunner,
    TacticsAttributes Requirements, TacticsAttributes Abilities, TacticsPoints? Now, TacticsItem? Weapon, IReadOnlyList<TacticsCarried> Things, TacticsLink? Needed) : TacticsPart
{
    internal static TacticsVehicle Read(TacticsForm form, TacticsEntityReader others)
    {
        // Who sits in it and what they hold is known only once the game runs.
        form.Pass("driver", "gunner", "seat0", "seat1", "seat2", "seat3", "seat4", "seat5", "seat6", "Controls", "inDriverHands", "inGunnerHands", "currentAction", TacticsFields.Packed);
        return new(form.Text("Vehicle Type"), form.Whole("Num Passangers"), form.Number("Acceleration"), form.Number("Max Speed"), form.Number("Max Run Speed"), form.Whole("Turning Rate"),
            (form.Number("Width"), form.Number("Length"), form.Number("Height")), form.Text("Button Sprite"), form.Switch("Gunner Enabled") ?? false, form.Attributes("Vehicle Requirements"),
            form.Attributes("Vehicle Attributes"), form.Within("Current Attributes", TacticsPoints.Read), others.Item(form, "Main Weapon"), others.Inventory(form, "car_inventory"), form.Link("Required Repair Object"));
    }
}
