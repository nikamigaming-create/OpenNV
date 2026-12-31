using System.ComponentModel;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent.Creatures;

/// <summary>Our own models of bodies: animals, machines, and people whom no owned body resembles.</summary>
[SharedDocument("creatures.models")]
internal sealed record CreatureModels(CreatureModel[] Models);

internal sealed record CreatureModel(
    string Model,
    ModelNode[] Nodes,
    [property: Description("Their names say what they are for: idle, armed, walk, attack, hit, death. A body without any is moved by the clips of the owned game.")] ModelClip[] Clips,
    [property: Description("The forms a modelled mouth can take.")] string[]? FaceShapes = null);

/// <summary>The body for each picture of a creature.</summary>
[SharedDocument("creatures.catalog")]
internal sealed record CreatureCatalog(Creature[] Creatures, [property: Description("Which packs live in the open country of the first game. The second keeps its own in talk/encounters.")] WildPack[]? Packs = null);

internal sealed record Creature(
    string Id,
    string Art,
    [property: Description("A model of the owned New Vegas, or one of ours.")] string Model,
    [property: Description("What the model is shown with: its clips, by the original's animation numbers. Where a number is not named, 41 to 47 are 16, and all others are standing about.")] CreatureClip[] Clips,
    CreatureSize Size,
    [property: Description("The owned skeleton the clips move. Without it the model has bones of its own.")] string? Skeleton = null,
    [property: Description("Further owned models on the same skeleton.")] string[]? Parts = null,
    [property: Description("How the body stands and strikes with something in its hands, by the original's hold.")] ArmedStance[]? Armed = null,
    [property: Description("Share of its own size at which it shows a weapon.")] float? WeaponScale = null,
    [property: Description("What it can speak with.")] CreatureMouth? Mouth = null,
    [property: Description("How it lives where nobody has put it.")] CreatureHabits? Habits = null);

internal sealed record CreatureClip(
    [property: Description("A clip of the model where there is no file.")] string Name,
    int[] Animations,
    float Seconds,
    string? File = null);

internal sealed record ArmedStance(int Hold, string Stand, string Strike);

/// <summary>
/// A body is made as large as the original's picture of it from the side. With the outline of the model as the original's view
/// shows it, in pixels, tall and broad are the picture's Height and Width divided by it. An owned model is scaled by the smaller of
/// 1.12 tall and the root of tall times broad, one of ours by 1.08 times that root.
/// </summary>
internal sealed record CreatureSize(
    [property: Description("Set where the scale does not come from the picture.")] float? Scale = null,
    [property: Description("Pixels of the picture without its shadow.")] int? Width = null,
    int? Height = null,
    [property: Description("How many pixels a metre x, y and z to the right in the original's view.")] float[]? Across = null,
    [property: Description("How many pixels a metre x, y and z down in it.")] float[]? Down = null);

internal sealed record CreatureMouth(
    [property: Description("Bones that turn towards whom it speaks with.")] string[] Heads,
    [property: Description("It cannot turn its body round.")] bool Rooted,
    [property: Description("Without a jaw the head nods.")] Jaw[]? Jaws = null);

/// <summary>A bone that opens a mouth by at most Angle, about an axis of its own.</summary>
internal sealed record Jaw(string Bone, float[] Axis, float Angle);

internal sealed record CreatureHabits(
    [property: Description("Metres a second.")] float Walk,
    float Run,
    [property: Description("Metres it needs around it.")] float Girth,
    [property: Description("Keeps away from people and hunters.")] bool Timid,
    string[]? Hunts = null);

internal sealed record WildPack(
    [property: Description("Zones of the world map.")] string[] Zones,
    string Critter, int Least, int Most,
    [property: Description("Weight among the packs of a zone.")] int Chance);

/// <summary>Every kind of person and animal the original keeps a record of.</summary>
[SharedDocument("creatures.critters")]
internal sealed record CritterKinds(CritterKind[] Kinds);

internal sealed record CritterKind(
    string Id,
    string Art,
    int Experience,
    [property: Description("The original's number for what is counted when it is killed.")] int KilledAs,
    [property: Description("0 two legs, 1 four legs, 2 machine.")] int Body,
    int AiPacket,
    int Team,
    [property: Description("The original's flags for critters.")] uint Flags,
    [property: Description("Whether they deal in what they carry. They ask value * 2 * (160 + their barter) / (160 + the player's), and a quarter more or 15 percent less by how they like the player.")] bool Trades,
    [property: Description("35 stats in the original's order: strength, perception, endurance, charisma, intelligence, agility, luck, hit points, action points, armour class and so on.")] int[] Stats,
    [property: Description("What is added to each of the 18 skills.")] int[] Skills,
    string? Name = null,
    string? Description = null,
    string? Talk = null,
    [property: Description("The kind of damage its bare blows do.")] int? DamageKind = null);
