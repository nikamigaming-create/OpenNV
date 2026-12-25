using System.ComponentModel;
using OpenNV.Runtime.SharedContent;
using OpenNV.Runtime.World.Guns;

namespace OpenNV.SharedContent.Items;

/// <summary>
/// Our own models of what is held, and how the guns among them are loaded and worked by hand. Places on a gun are metres in the
/// model's own space, whose X runs to the muzzle, Y up and Z to the right.
/// </summary>
[SharedDocument("items.weapons")]
internal sealed record WeaponModels(WeaponModel[] Weapons);

internal sealed record WeaponModel(
    string Model,
    ModelNode[] Nodes,
    [property: Description("Absent for what is never loaded.")] GunWorkings? Workings = null,
    [property: Description("The original's picture that gives the model its colours.")] string? Portrait = null);

internal sealed record ModelNode(string Name, bool HasMesh, string? Parent = null);

internal sealed record GunWorkings(
    LoadedPiece Feed,
    [property: Description("What the hands do one after the other, from an empty gun to one that fires. What goes in singly is taken and put in again until the gun is full.")] GunStep[] Loading,
    WorkedPiece? Work = null,
    TurnedPiece? Trigger = null,
    [property: Description("Barrels that turn while it fires.")] Hinge? Spin = null,
    [property: Description("The node of the round that is seen on top of a magazine while any are left in it.")] string? Round = null,
    [property: Description("Where empty cases are thrown out.")] float[]? Port = null,
    [property: Description("Where the grip lies in the palm.")] float[]? Seat = null);

internal sealed record LoadedPiece(
    string Node,
    [property: Description("magazine: goes in whole. rounds: go in Each at a time.")] string Kind,
    [property: Description("How it comes out, from home.")] float[] Way,
    [property: Description("Where the hand has it when it is home.")] float[] Grab,
    int Each,
    [property: Description("The gun has to be opened first.")] bool Open,
    [property: Description("The hand can draw it out without pressing a catch.")] bool Pull);

/// <summary>A slide, bolt, pump, hinge or cylinder. It slides along Way, unless Turns says that it turns.</summary>
internal sealed record WorkedPiece(
    string Node,
    [property: Description("The path of the hand. A part that does not turn goes the same way.")] float[] Way,
    float[] Grab,
    [property: Description("Goes home by itself.")] bool Springs,
    [property: Description("Is caught open over an empty magazine.")] bool Stays,
    [property: Description("Brings up the next round.")] bool Chambers,
    [property: Description("Set for a part that opens on a hinge.")] Turning? Turns = null,
    [property: Description("Set for a bolt handle: it turns up first, for the share of the hand's path that LiftShare says, and then the bolt comes back.")] Turning? Lifts = null,
    float? LiftShare = null,
    [property: Description("What the guide calls it, where that is not the name of the node.")] string? Name = null);

internal sealed record TurnedPiece(string Node, Turning Turns);

/// <summary>A turn by Angle about Axis through Pivot.</summary>
internal sealed record Turning(float[] Pivot, float[] Axis, float Angle);

internal sealed record Hinge(string Node, float[] Pivot, float[] Axis);

/// <summary>Everything that can be carried, by the original's own numbers, and what we show for it.</summary>
[SharedDocument("items.catalog")]
internal sealed record ItemCatalog(CatalogItem[] Items);

internal sealed record CatalogItem(
    string Id,
    int Pid,
    string Name,
    string Description,
    ItemKind Kind,
    [property: Description("Pounds.")] int Weight,
    [property: Description("How much room it takes in a container.")] int Size,
    int Cost,
    [property: Description("The original's picture of it in the bag.")] string? Icon = null,
    [property: Description("The original's picture of it on the ground.")] string? GroundArt = null,
    string? Talk = null,
    WeaponRules? Weapon = null,
    AmmunitionRules? Ammunition = null,
    ArmourRules? Armour = null,
    DrugRules? Drug = null,
    ChargeRules? Charge = null,
    [property: Description("How much a container holds. Its shape stands in the module world.")] int? Holds = null,
    int? KeyCode = null,
    [property: Description("How it lies in the hand. The first is the one for its own hold.")] HeldBinding[]? Held = null,
    [property: Description("How it lies on the ground.")] LyingModel? Lying = null);

internal enum ItemKind { Armour, Container, Drug, Weapon, Ammunition, Misc, Key }

internal enum DamageKind { Normal, Laser, Fire, Plasma, Electrical, Emp, Explosion }

internal enum AttackKind { None, Punch, Kick, Swing, Thrust, Throw, Single, Burst, Flame }

internal enum AttackSkill { SmallGuns, BigGuns, EnergyWeapons, Unarmed, MeleeWeapons, Throwing }

internal sealed record WeaponRules(
    [property: Description("The original's number for the hold: 0 empty hand, 1 knife, 2 club, 3 hammer, 4 spear, 5 pistol, 6 submachine gun, 7 rifle, 8 big gun, 9 minigun, 10 launcher.")] int Hold,
    bool TwoHanded,
    int MinimumDamage,
    int MaximumDamage,
    DamageKind DamageKind,
    int MinimumStrength,
    WeaponAttack[] Attacks,
    int Capacity,
    [property: Description("Ammunition of the same calibre fits.")] int Calibre,
    int CriticalFailure,
    [property: Description("The item it is loaded with when new.")] string? Ammunition = null,
    int? Perk = null,
    [property: Description("What flies, by the original's number.")] int? Projectile = null,
    [property: Description("Names of sounds in items/sounds.json.")] string[]? Sounds = null);

internal sealed record WeaponAttack(AttackKind Kind, AttackSkill Skill, int Range, int ActionPoints, [property: Description("Rounds of one burst.")] int? Rounds = null);

internal sealed record AmmunitionRules(int Calibre, int PackSize, int ArmourClass, int Resistance, int Multiplier, int Divisor);

/// <summary>Resistance in percent and Threshold in points, each for the kinds of damage in the order of DamageKind.</summary>
internal sealed record ArmourRules(int ArmourClass, int[] Resistance, int[] Threshold, int? Perk = null);

/// <summary>Three stats by the original's numbers, what is added to them at once and later, and what it does to those who get used to it. Delays are the original's minutes.</summary>
internal sealed record DrugRules(int[] Stats, int[] AtOnce, int FirstDelay, int[] First, int SecondDelay, int[] Second, int AddictionChance, int AddictionPerk, int AddictionDelay);

internal sealed record ChargeRules(int Charges, int PowerKind, string? PoweredBy = null);

/// <summary>A thing in the hand, as metres and a turn in the space of the named bone of the owned skeleton.</summary>
internal sealed record HeldBinding(
    int Hold,
    string Socket,
    HeldModel Main,
    [property: Description("The owned clip whose pose the body takes. Without it the body stands as the empty-handed do.")] string? Pose = null,
    [property: Description("The owned clip that closes the hand.")] string? Grip = null,
    [property: Description("How far the fingers are closed, 1 being a fist. Set where there is no clip for it.")] float? Curl = null,
    [property: Description("What the left hand has.")] HeldModel? Other = null,
    [property: Description("Worn over the hand, which is not shown.")] bool Covers = false);

internal sealed record HeldModel(
    string Model,
    [property: Description("Without a place it is a model of the owned game, whose own nodes say where it goes.")] float[]? Position = null,
    float[]? Turn = null,
    float? Scale = null);

internal sealed record LyingModel(
    PropPiece[] Pieces,
    [property: Description("The pieces are laid out about the spot itself. Without this the whole stands on the ground around its own middle.")] bool LaidOut,
    [property: Description("The whole is turned by this first.")] float[]? Turn = null,
    [property: Description("Stretched along its own axes.")] float[]? Scale = null,
    float[]? Position = null,
    [property: Description("Scaled until its outline is as large as that of the picture.")] bool FitsPicture = false,
    [property: Description("A tone for its surfaces: shares of red, green and blue.")] float[]? Dye = null);

internal sealed record PropPiece(string Model, float[] Position, float[] Turn, float Scale);

/// <summary>What the original plays for its weapons.</summary>
[SharedDocument("items.sounds")]
internal sealed record ItemSounds(ItemSound[] Sounds);

internal sealed record ItemSound(
    string Name,
    WeaponSoundKind Kind,
    [property: Description("1 for the first way of attacking, 2 for the second.")] int Attack,
    int Rate,
    int Channels,
    [property: Description("The samples of all channels in turn.")] SharedArray Samples,
    [property: Description("What was struck: f flesh, m metal, s stone, w wood.")] string? Struck = null);

internal enum WeaponSoundKind { Ready, Attack, OutOfAmmunition, Flight, Hit }
