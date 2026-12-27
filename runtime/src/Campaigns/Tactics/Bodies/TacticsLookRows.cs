namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>Everybody painted with one of these sprites is a person in one of these outfits.</summary>
/// <param name="Womens">What women wear, where the same sprite stands for both. Null where they wear the same.</param>
/// <param name="Cast">Whose faces they have, such as ghouls or old people. Null for grown people of all kinds.</param>
/// <param name="Remaining">What the painted one has and ours does not yet.</param>
internal sealed record TacticsPeopleLook(string[] Sprites, string[] Outfits, string[]? Womens = null, string? Helmet = null, string? Cast = null, float Shoulders = 1, float Waist = 1, float Scale = 1, string? Remaining = null);

/// <summary>What putting on some armour makes of somebody.</summary>
/// <param name="Items">The armour as it lies about, by its sprites.</param>
/// <param name="Male">The sprite a man turns into, and <paramref name="Female"/> a woman. Null where that is the same.</param>
/// <param name="Outfits">What it is, where that differs from the sprite's usual look.</param>
internal sealed record TacticsArmourLook(string[] Items, string Male, string? Female = null, string[]? Outfits = null, string? Helmet = null, string? Remaining = null);

/// <summary>What people have on when they take their armour off.</summary>
internal sealed record TacticsUnarmoured(string Male, string Female);

/// <summary>Everything painted with one of these sprites is that creature of the owned game.</summary>
/// <param name="Folder">Where its skeleton, its models and its clips lie.</param>
/// <param name="Clips">What it moves by: Idle, Walk, Run, Attack and Hit. Those it lacks are left out.</param>
/// <param name="Metres">How tall it stands.</param>
/// <param name="Holds">How it holds and uses weapons, by the same words as people. Null when it has no hands.</param>
internal sealed record TacticsBeastLook(string[] Sprites, string Folder, string[] Models, Dictionary<string, string> Clips, float Metres, Dictionary<string, TacticsBeastHold>? Holds = null, string? Remaining = null);

/// <summary>The clips by which a creature with hands holds a weapon and uses it.</summary>
internal sealed record TacticsBeastHold(string Aim, string Attack, string? Reload = null);

/// <summary>The rig determines which clips must be present. A humanoid follows the common NIF skeleton instead.</summary>
internal enum TacticsRig { Humanoid, Mobile, Fixed, Retractable, Animal, Suit }

/// <summary>A skinned model of ours made for the game. A muzzle is an actual bone or attachment on a ranged machine.</summary>
internal sealed record TacticsRigLook(string[] Sprites, string Model, TacticsRig Rig, bool Muzzle = false, float Scale = 1, string? Remaining = null, bool SpeechFace = false)
{
    internal string[] Movements => Rig switch
    {
        TacticsRig.Humanoid or TacticsRig.Suit => [],
        TacticsRig.Mobile => ["idle", "walk", "turn", "attack", "hit", "death"],
        TacticsRig.Fixed => ["idle", "turn", "attack", "hit", "death"],
        TacticsRig.Retractable => ["idle", "turn", "attack", "hit", "death", "sink", "rise", "sunk"],
        TacticsRig.Animal => ["idle", "walk", "run", "attack", "hit", "death"],
        _ => throw new InvalidDataException($"Unsupported rig {Rig} on {Model}."),
    };
}

/// <summary>How a model of another size is brought to the size of the painted thing.</summary>
internal enum TacticsFit { None, Height, Box }

internal enum TacticsStandingMotion { Still, Animated, Floating }

/// <summary>A mission fixture. Some use the sequence of the original sprite to time an articulated model.</summary>
/// <param name="Turn">In degrees, for models that look another way than the painted thing.</param>
internal sealed record TacticsThingLook(string[] Sprites, string Model, TacticsFit Fit = TacticsFit.None, float Turn = 0, string? Remaining = null, bool BySequence = false, TacticsStandingMotion Motion = TacticsStandingMotion.Still);

/// <summary>What a weapon looks like, in the hand and on the ground.</summary>
/// <param name="Hold">How it is held. In the palm it lies as At and Size say.</param>
internal sealed record TacticsArmsLook(string[] Sprites, string Model, string Hold, float[]? At = null, float Size = 1, bool Covers = false, string? Remaining = null, bool Barrel = false);

/// <summary>What the arms of somebody lying on their belly do with a weapon: point it ahead with both hands or one, or only keep it.</summary>
internal enum TacticsLying { Aims, OneHand, OnElbows }

/// <summary>The owned clips by which something is held, and those by which it is used.</summary>
internal sealed record TacticsHoldLook(string Aim, TacticsLying Lying, Dictionary<TacticsDeed, TacticsMove> Moves, string? Grip = null);

/// <summary>A part of an owned clip.</summary>
/// <param name="From">In seconds, up to <paramref name="To"/>. Nothing for both means all of it. It runs backwards when it ends before it begins.</param>
/// <param name="Times">How often it is played in the time of the deed.</param>
/// <param name="InPlace">The body does not rise or go with it, for the game itself moves it.</param>
internal sealed record TacticsMove(string Clip, float From = 0, float To = 0, int Times = 1, bool InPlace = false);

/// <summary>How the joints of somebody are turned, and how far the whole body is moved.</summary>
internal sealed record TacticsPosture(Dictionary<string, float[]> Bones, float[]? Move = null);

/// <summary>Something neither we nor the owned games have a model of. It stays painted, and says so, until the file of ours is there.</summary>
/// <param name="Metres">How wide, high and long it is.</param>
/// <param name="Special">What has to be right about it.</param>
/// <param name="Model">The file our model of it will be. Null while nobody has begun one.</param>
/// <param name="Worn">The model has the bones people have, and moves as they do.</param>
internal sealed record TacticsMissingLook(string[] Sprites, string What, float[] Metres, string Special, string? Model = null, bool Worn = false);

/// <param name="Unarmoured">What people have on without armour.</param>
/// <param name="Moves">What everybody does the same way, whatever they hold.</param>
/// <param name="Acts">What is done by a movement of the old games, with its number there.</param>
/// <param name="Invisible">Marks that nobody but the makers of the missions saw.</param>
internal sealed record TacticsLookRows(string Schema, TacticsPeopleLook[] People, TacticsArmourLook[] Armours, TacticsUnarmoured Unarmoured, TacticsBeastLook[] Beasts, TacticsRigLook[] Rigs, TacticsThingLook[] Things, TacticsArmsLook[] Arms,
    Dictionary<string, TacticsHoldLook> Holds, Dictionary<TacticsDeed, TacticsMove> Moves, Dictionary<TacticsDeed, int> Acts, Dictionary<string, TacticsPosture> Poses, TacticsMissingLook[] Missing, string[] Invisible);
