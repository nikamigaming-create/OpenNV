using System.ComponentModel;
using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.SharedContent.Missions;

/// <summary>What everybody and everything has. A value that is missing is the game's usual one, which stands in no file of it.</summary>
/// <param name="Id">Its place in its mission. What a file of its own carries along has none.</param>
/// <param name="Kind">What the game calls this kind of thing.</param>
/// <param name="Name">The key of its name in the texts.</param>
/// <param name="Shown">Its name as the game shows it.</param>
/// <param name="Tag">What the steps of the triggers call it. Several may have the same one.</param>
/// <param name="Entity">The kind it was made from.</param>
/// <param name="Sprite">Its picture in the owned game.</param>
/// <param name="Player">The number of the side it belongs to.</param>
internal sealed record MissionThing(string? Id, string Kind, string? Name = null, string? Shown = null, string? InnerName = null, string? Tag = null, string? Entity = null, string? Type = null,
    string? Sprite = null, int? Sequence = null, int? Player = null,
    [property: Description("Metres from the mission's origin. Missing for what somebody carries.")] float[]? Position = null,
    float[]? Turn = null, string? Attached = null, string? Trap = null, string? Vehicle = null, SpriteColours? Colours = null);

/// <summary>What the parts of a sprite are dyed with: red, green and blue from 0 to 1, and two more numbers for its painting.</summary>
internal sealed record SpriteColours(float[]? Base = null, float[]? Skin = null, float[]? Hair = null, float[]? Team = null);

/// <summary>Abilities, skills, traits and perks by their names. Whatever is not named is 0.</summary>
/// <param name="Tagged">The skills somebody has chosen to learn faster.</param>
internal sealed record Abilities(IReadOnlyDictionary<string, int> Values, string[]? Tagged = null);

/// <summary>Somebody or some animal or robot.</summary>
/// <param name="Reward">The experience for defeating them.</param>
/// <param name="Abilities">What they can do of their own, and <paramref name="Modifiers"/> what is added to that for now.</param>
/// <param name="Now">Their points at the beginning, where they differ from the full ones.</param>
/// <param name="Fists">What they fight with when a hand is empty.</param>
/// <param name="SaysInPassing">The speech of the mission floating over their head at times, and <paramref name="SaysWhenAsked"/> the one they give when spoken to.</param>
internal sealed record MissionPerson(MissionThing Is, string? Race, TacticsGender Gender, int Level, TacticsState State, TacticsRole Role, string? Rank = null, int? Reward = null,
    Abilities? Abilities = null, Abilities? Modifiers = null, TacticsPoints? Now = null, MissionItem? FirstHand = null, MissionItem? SecondHand = null, MissionItem? Armour = null, string[]? Instead = null,
    MissionItem[]? Fists = null, CarriedItem[]? Things = null, string? SaysInPassing = null, string? SaysWhenAsked = null, PersonMind? Mind = null);

/// <summary>How somebody behaves whom nobody plays.</summary>
/// <param name="Orders">Their own orders. Where there are none, those of their side count.</param>
internal sealed record PersonMind(string? Nature = null, string? Tactic = null, bool? Sneaks = null, bool? TakesCover = null, string? Taunts = null, bool Asleep = false, string? WantedItem = null,
    float? TargetRating = null, string? Orders = null);

/// <summary>What a side, or one of its people, is to do. Priorities go from 0 to 10.</summary>
/// <param name="Target">The tag of whom to follow.</param>
/// <param name="Zone">Where they stay, and <paramref name="Retreat"/> where they flee to.</param>
/// <param name="Start">The first waypoint.</param>
internal sealed record SideOrders(MissionThing Is, string? Movement = null, string? Target = null, int? MovePriority = null, int? Aggression = null, int? Mobility = null, int? Communication = null,
    bool MoveTogether = false, string? Zone = null, string? Retreat = null, bool NeverLeavesZone = false, string? Start = null, string? Follows = null);

internal sealed record CarriedItem(MissionItem Item, int Count);

/// <summary>Something that can be carried. It has one of the uses at the end, or none if it is good for nothing but itself.</summary>
/// <param name="Count">How many of them lie on one heap.</param>
/// <param name="Requirements">What somebody has to be able to do to use it well.</param>
/// <param name="Effect">What it changes in whoever has it.</param>
internal sealed record MissionItem(MissionThing Is, int Count, float? Weight = null, int? Value = null, bool? CanBeLooted = null, bool LeavesWithMission = false, Abilities? Requirements = null, Abilities? Effect = null,
    WeaponUse? Weapon = null, TacticsAmmo? Ammo = null, TacticsArmour? Armour = null, ConsumableUse? Consumable = null, TacticsSkillAid? SkillAid = null, TacticsBook? Book = null, TacticsTrap? Trap = null,
    TacticsHolodisk? Holodisk = null, FlagUse? Flag = null);

/// <param name="Radius">How far around the hit there is damage, in metres.</param>
/// <param name="Ammo">The kind of ammunition that fits, and <paramref name="Variant"/> the one it is usually loaded with.</param>
/// <param name="Modes">The ways to use it by their numbers. Ranges are in metres.</param>
internal sealed record WeaponUse(IReadOnlyDictionary<int, TacticsWeaponMode> Modes, string? Type = null, int? LeastDamage = null, int? MostDamage = null, string? Damage = null, string? SpecialDamage = null,
    float? Radius = null, string? Ammo = null, string? Variant = null, int? Magazine = null, string? Sound = null, string? Projectile = null, string? Perk = null, bool? CanBeRemoved = null, bool BreaksUser = false,
    Abilities? Modifiers = null, MissionItem? Loaded = null, string? Target = null);

/// <param name="Heals">Which points it heals between <paramref name="Least"/> and <paramref name="Most"/>. Usually hit points.</param>
/// <param name="ChanceOfAddiction">In percent.</param>
internal sealed record ConsumableUse(MedicineStep[] Steps, string? Category = null, int? Least = null, int? Most = null, string? Heals = null, MedicineStep? Addiction = null, int? ChanceOfAddiction = null, int? OverdosePoints = null);

/// <summary>One step of the working of a medicine.</summary>
/// <param name="Changes">What it changes in the abilities, and <paramref name="Points"/> what it changes in the points of health, poison and radiation.</param>
internal sealed record MedicineStep(string Step, bool? Enabled = null, int? Duration = null, string? DurationUnit = null, Abilities? Changes = null, IReadOnlyDictionary<string, int>? Points = null);

/// <summary>What the teams of a multiplayer game steal from each other.</summary>
internal sealed record FlagUse(int? Team = null, string? Shown = null);

/// <summary>Something that stands in a mission and is neither alive nor carried. It is one of the things at the end, or plain scenery.</summary>
internal sealed record MissionFixture(MissionThing Is, ContainerPart? Container = null, TacticsLeaf? Door = null, TacticsSwitch? Switch = null, LampPart? Lamp = null, TacticsStart? Start = null,
    TacticsWaypoint? Waypoint = null, BreakablePart? Breakable = null, VehiclePart? Vehicle = null, TacticsRadiation? Radiation = null, TacticsDeathtrap? Deathtrap = null, TacticsEffect? Effect = null,
    TacticsPowerNode? PowerNode = null, TacticsScenery? Scenery = null, TacticsOverlay? Overlay = null);

internal sealed record ContainerPart(TacticsLock Lock, bool Open, bool AlwaysOpen, string? Sounds = null, int? MostWeight = null, CarriedItem[]? Things = null);

/// <param name="Radius">In metres.</param>
/// <param name="Second">The colour it changes to and from.</param>
/// <param name="Period">The milliseconds for each letter of the pattern.</param>
/// <param name="Pattern">Its brightness over time, from a for dark to z for bright.</param>
/// <param name="Arc">In radians, where it does not shine all around.</param>
internal sealed record LampPart(float? Radius = null, float[]? First = null, float[]? Second = null, int? Period = null, string? Pattern = null, bool Repeats = false, float? Low = null, float? High = null,
    float? Arc = null, bool OnlyAtNight = false, bool? CanBeSwitched = null, bool HasFog = false, float? Fog = null);

/// <param name="Leaves">Once broken it is no longer in the way.</param>
internal sealed record BreakablePart(bool Leaves, bool Metal, Abilities? Abilities = null, TacticsPoints? Now = null, float? Radius = null, int? LeastDamage = null, int? MostDamage = null, string? Damage = null,
    string? SpecialDamage = null, string? Variant = null, bool? On = null, string? Sounds = null);

/// <summary>Speeds and sizes are in the game's own numbers.</summary>
/// <param name="Requirements">What the driver has to be able to do.</param>
/// <param name="Needed">What has to be found before it goes.</param>
internal sealed record VehiclePart(bool HasGunner, string? Type = null, int? Passengers = null, float? Acceleration = null, float? Speed = null, float? RunSpeed = null, int? TurningRate = null,
    float? Width = null, float? Length = null, float? Height = null, string? Button = null, Abilities? Requirements = null, Abilities? Abilities = null, TacticsPoints? Now = null, MissionItem? Weapon = null,
    CarriedItem[]? Things = null, string? Needed = null);
