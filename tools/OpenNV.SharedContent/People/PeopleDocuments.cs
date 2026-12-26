using System.ComponentModel;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent.People;

/// <summary>Everybody described by hand, in our own words.</summary>
[SharedDocument("people.described")]
internal sealed record DescribedPeople(DescribedPerson[] People);

internal sealed record DescribedPerson(
    string Id,
    string Script,
    [property: Description("Who they are and what sets them apart.")] string Who,
    bool Female,
    [property: Description("child, young, adult or old.")] string Age,
    [property: Description("Share of an ordinary body's size.")] float Height,
    float Shoulders,
    float Waist,
    [property: Description("The only map they are this person on. Without it the script alone says who they are.")] string? Map = null,
    [property: Description("How old the face looks.")] int? Years = null,
    [property: Description("How the face differs from the one it starts from: 0 is ordinary, 5 strong, 10 nearly a caricature.")] Dictionary<string, float>? Features = null,
    [property: Description("Names of the later game's garments, or of outfits listed under Outfits in the looks.")] string[]? Wears = null,
    [property: Description("The colour in which the skin of some ghouls shines, as rrggbb.")] string? Glows = null,
    [property: Description("A picture that is painted on the face.")] string? Paint = null,
    [property: Description("A body pose they never quite leave.")] string? Stance = null,
    [property: Description("A model of their whole body, clothes included, that takes the place of all else.")] string? Sculpted = null,
    [property: Description("A model of their head, with hair and headgear, that takes the place of the face described here.")] string? Head = null,
    [property: Description("How they sound, for whoever makes them a voice.")] DescribedVoice? Voice = null);

internal sealed record DescribedVoice(
    [property: Description("The voice of ours that comes nearest.")] string Like,
    string Depth, string Age, string Pace, string Accent, string Manner);

/// <summary>What the described people look like when the owned New Vegas dresses them.</summary>
[SharedDocument("people.looks")]
internal sealed record PeopleLooks(PersonLook[] Looks);

internal sealed record PersonLook(
    string Person,
    [property: Description("How a human looks. Whoever has neither Look nor Body looks the way they are placed.")] HumanLook? Look = null,
    [property: Description("The body of a creature with a name of its own.")] CreatureLook? Body = null,
    [property: Description("Whoever has no voice described speaks with the one given where they are placed.")] ActorVoice? Voice = null);

/// <summary>A record of the owned New Vegas data.</summary>
internal sealed record StageForm(
    string Plugin,
    [property: Description("Six hexadecimal digits, without the place of the plugin in a load order.")] string Form,
    string? EditorId = null);

internal sealed record HumanLook(
    bool Female,
    StageForm Race,
    [property: Description("The owned person whose head this starts from.")] StageForm Donor,
    [property: Description("As rrggbb.")] string HairColor,
    [property: Description("Clothes of the owned game, in the order they are put on.")] Garment[] Clothes,
    [property: Description("Every model the body is made of.")] BodyPart[] Parts,
    [property: Description("The numbers of the finished head. Without them it is the donor's own.")] FaceNumbers? Face = null,
    [property: Description("No hair is a bald head.")] StageForm? Hair = null,
    float? HairLength = null,
    StageForm? Eyes = null,
    [property: Description("Clothes of our own making.")] OwnOutfit[]? Outfits = null,
    [property: Description("Other colours for some of the textures.")] ClassicPropPalette[]? Palette = null);

/// <summary>The three lists a head is stored in, as they stand in the record of a person. They are added to those of the race.</summary>
internal sealed record FaceNumbers(float[] Even, float[] Uneven, float[] Skin);

internal sealed record Garment(StageForm Form, string[] Models);

internal sealed record BodyPart(string Role, string Model, StageForm Source, string? Texture = null);

internal sealed record OwnOutfit(
    string Model,
    [property: Description("The nodes of the model that are worn.")] string[] Pieces,
    [property: Description("What of the owned person under it is not shown.")] ClassicHiddenUnder Hides,
    [property: Description("A tone for our pieces, as rrggbb.")] string? Dye = null);

internal sealed record CreatureLook(
    [property: Description("A model of the owned game, or one of ours.")] string Model,
    string[]? Parts = null,
    OwnOutfit? Outfit = null,
    [property: Description("Shapes of the model that are left away.")] string[]? Without = null,
    [property: Description("A tone for the skin, as rrggbb.")] string? Hide = null);

/// <summary>The voice of ours that speaks for whoever has no recording.</summary>
internal sealed record ActorVoice(string Voice, float Pitch, int Seed);

/// <summary>Everybody and every animal the original put on one map.</summary>
[SharedDocument("people.placed")]
internal sealed record PlacedPeople(string Map, PlacedActor[] Actors);

internal sealed record PlacedActor(
    string Id,
    int Floor,
    int Serial,
    [property: Description("The number the map's own scripts use for this one.")] int ObjectId,
    int Tile,
    [property: Description("0 to 5, clockwise from the upper right of the original's view.")] int Rotation,
    [property: Description("Metres from the map's origin. The height comes from the ground.")] float[] Position,
    float[] Turn,
    [property: Description("Their stats and skills, in creatures/critters.json.")] string Critter,
    [property: Description("The original's picture, without the letters for the pose.")] string Art,
    ClassicKind Kind,
    bool Female,
    bool Old,
    [property: Description("Names a member of the crowd within the game, wherever the voice and the face have to stay the same.")] string Key,
    ActorVoice Voice,
    [property: Description("Those whom the map hides until a script shows them.")] bool Hidden,
    CarriedItem[] Carries,
    [property: Description("Set for whoever is described by hand.")] string? Person = null,
    [property: Description("The animal or machine whose body this is.")] string? Creature = null,
    [property: Description("How a member of the crowd looks. For the described it stands in the looks.")] HumanLook? Look = null,
    HumanStance? Stance = null,
    string? Talk = null,
    [property: Description("The name the original shows.")] string? Name = null);

internal sealed record CarriedItem(string Item, int Count, bool Worn, bool InHand);

/// <summary>What the picture and the size of one human add to their look.</summary>
internal sealed record HumanStance(
    [property: Description("Share of an ordinary body's size.")] float Height,
    float Shoulders,
    float Waist,
    [property: Description("The original's number for the pose. From 20 on it is a fall or what is left of a body.")] int Pose,
    [property: Description("What is in the hands.")] string? Holds = null,
    [property: Description("The clip of the owned game they rest in instead of standing.")] string? Idle = null,
    [property: Description("The seat, desk or surroundings that belong to them, laid out about their feet and turned with them.")] PropPiece[]? Station = null,
    [property: Description("Measures of single parts of the body.")] ClassicBuild? Build = null);

/// <summary>Poses and actions of people that we made ourselves.</summary>
[SharedDocument("people.moves")]
internal sealed record PeopleMoves(BodyPose[] Poses, BodyAction[] Actions);

/// <summary>
/// A pose. Each bone turns about its own joint, round the axes of a person standing upright and looking along -Z, and everything
/// beyond it follows. Bones that are not named stay as they are.
/// </summary>
internal sealed record BodyPose(
    string Name,
    TurnedBone[] Bones,
    [property: Description("The whole body is shifted by this, in metres.")] float[]? Move = null,
    [property: Description("The joint that comes to lie in the middle of the thing the pose was made for.")] string? Origin = null,
    [property: Description("Limbs that are no longer there.")] string[]? Gone = null);

internal sealed record TurnedBone(string Bone, float[] Turn);

/// <summary>What a body does for some of the original's animation numbers: it goes from pose to pose.</summary>
internal sealed record BodyAction(
    int[] Animations,
    BodyMoment[] Moments,
    [property: Description("The model that is left lying where the body was: ours, or one of the later game by its path.")] string? Becomes = null);

/// <summary>The pose at a share of the action's time, 0 to 1. Without a pose the body stands as it always does.</summary>
internal sealed record BodyMoment(float At, string? Pose = null);
