using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

internal enum TacticsGender
{
    Male,
    Female,
    Neither,
}

/// <summary>A person, an animal or a robot.</summary>
/// <param name="Race">Its race by the name in the table of races.</param>
/// <param name="Rank">The name of the rank in the Brotherhood.</param>
/// <param name="Reward">The experience for defeating it.</param>
/// <param name="Abilities">What it can do of its own, and <paramref name="Modifiers"/> what is added to that for now.</param>
/// <param name="Now">Its points of health and action at the beginning. Nothing where they are full.</param>
/// <param name="Fists">What it fights with when a hand is empty.</param>
/// <param name="Things">What else it carries.</param>
/// <param name="SaysInPassing">The speech floating over its head at times, and <paramref name="SaysWhenAsked"/> the one it gives when spoken to.</param>
/// <param name="Mind">How it behaves of its own accord.</param>
internal sealed record TacticsActor(TacticsPlaced Placed, string? Race, TacticsGender Gender, int Level, string? Rank, int? Reward, TacticsAttributes Abilities, TacticsAttributes Modifiers, TacticsPoints? Now,
    TacticsHands Hands, IReadOnlyList<TacticsItem?> Fists, IReadOnlyList<TacticsCarried> Things, string? SaysInPassing, string? SaysWhenAsked, TacticsState State, TacticsRole Role, TacticsDyes Dyes, TacticsMind? Mind)
{
    internal static TacticsActor Read(TacticsEntity entity, TacticsEntityReader others)
    {
        var form = new TacticsForm(entity.Values);
        var placed = TacticsPlaced.Read(entity, form);
        form.Pass("SneakLink", "selectedStance", "wantedStance", "Attached", "UnconciousTime", TacticsFields.Packed);
        var actor = new TacticsActor(placed, form.Text("Race Type"), ReadGender(form), form.Whole("Level") ?? 1, form.Text("Rank"), form.Whole("XP Reward"),
            form.Attributes("Attributes"), form.Attributes("Modifiers"), form.Within("Current Attributes", TacticsPoints.Read), TacticsHands.Read(form, others),
            [others.Item(form, "unarmedSlot1"), others.Item(form, "unarmedSlot2")], others.Inventory(form, "Inventory"), form.Text("Random Speech"), form.Text("Click Speech"),
            TacticsState.Read(form), TacticsRole.Read(form), TacticsDyes.Read(form), others.Mind(form, "Attached"));
        return actor with { Placed = placed with { NotUnderstood = form.NotUnderstood() } };
    }

    private static TacticsGender ReadGender(TacticsForm form) => form.Text("Gender") switch
    {
        null or "male" => TacticsGender.Male,
        "female" => TacticsGender.Female,
        "androgynous" => TacticsGender.Neither,
        var other => throw new InvalidDataException($"Nobody knows the gender {other}."),
    };
}

/// <summary>The points somebody has at the moment. Nothing where the usual ones are meant.</summary>
internal sealed record TacticsPoints(int? Health, float? Action, int? Skill, int? Experience, int? Poison, int? Radiation)
{
    internal static TacticsPoints Read(TacticsForm form) =>
        new(form.Whole("hitPoints"), form.Number("actionPoints"), form.Whole("skillPoints"), form.Whole("experience"), form.Whole("poisonPoints"), form.Whole("radPoints"));
}

/// <summary>What somebody holds and wears.</summary>
/// <param name="Instead">What the mission gives them in place of what their own file says, if it does so.</param>
internal sealed record TacticsHands(TacticsItem? First, TacticsItem? Second, TacticsItem? Armour, IReadOnlyList<string> Instead)
{
    private static readonly string[] Slots = ["Hand1", "Hand2", "Armour"];

    /// <summary>
    /// The slot with a line after its name holds what the file said, and counts for nothing once the mission has its own. A few people
    /// have something only there and no word that the mission took it from them. That is named as not understood.
    /// </summary>
    internal static TacticsHands Read(TacticsForm form, TacticsEntityReader others)
    {
        var instead = Slots.Where(slot => form.Switch(slot + "_override") == true).ToArray();
        foreach (var slot in Slots)
            if (instead.Contains(slot) || form.Holds(slot) || !form.Holds(slot + "_")) form.Pass(slot + "_");
        return new(others.Item(form, "Hand1"), others.Item(form, "Hand2"), others.Item(form, "Armour"), instead);
    }
}

/// <summary>So many of a thing in somebody's bag or in a container.</summary>
internal sealed record TacticsCarried(TacticsItem Item, int Count);

/// <summary>In which state somebody is when the mission begins.</summary>
/// <param name="Absent">Not there until a trigger brings them.</param>
/// <param name="Dead">Lies there as a corpse, and <paramref name="Death"/> says how it happened.</param>
/// <param name="Hurt">The parts of the body that are crippled.</param>
/// <param name="StartHeight">The posture they take at the beginning, and <paramref name="Posture"/> the one they have.</param>
internal sealed record TacticsState(bool Absent, bool Dead, string? Death, bool Unconscious, bool Broken, IReadOnlyList<string> Hurt, string? Posture, string? StartHeight, int? StandHeight, bool Burrowed, bool TurretArmed)
{
    private static readonly string[] Parts = ["Head", "Eyes", "Torso", "Groin", "Left Arm", "Right Arm", "Left Leg", "Right Leg"];

    internal static TacticsState Read(TacticsForm form) => new(form.Switch("deactivated") ?? false, form.Switch("Make Dead") ?? false, form.Text("Death Type"), form.Switch("Unconcious") ?? false,
        form.Switch("Broken") ?? false, [.. Parts.Where(part => form.Switch("Injured " + part) == true)], form.Text("Posture"), form.Text("Start Posture"), form.Whole("Stand Height"),
        form.Switch("Start Burrowed") ?? false, form.Switch("Turret Armed") ?? false);
}

/// <summary>What somebody is for the squad.</summary>
/// <param name="PaysInScrip">Trades in the Brotherhood's own money.</param>
/// <param name="AlwaysFriend">Never turns on the squad.</param>
/// <param name="ImmuneToFriends">Cannot be hurt by friends.</param>
/// <param name="TellsTriggers">What is done to them can set off triggers.</param>
internal sealed record TacticsRole(bool Recruiter, bool Quartermaster, bool General, bool Trades, bool PaysInScrip, bool Gambles, bool AlwaysFriend, bool ImmuneToFriends, bool LeavesWithMission, bool TellsTriggers,
    bool CanBeTipped, float? KnockDownChance)
{
    internal static TacticsRole Read(TacticsForm form) => new(form.Switch("Is RecruitMaster") ?? false, form.Switch("Is QuarterMaster") ?? false, form.Switch("Is General") ?? false, form.Switch("Can Barter") ?? false,
        form.Switch("Barter in BOSScrip") ?? false, form.Switch("Can Gamble") ?? false, form.Switch("Always Friend") ?? false, form.Switch("ImmuneFriendly") ?? false, form.Switch("Remove on Exit") ?? false,
        form.Switch("Enable Script Events") ?? false, form.Switch("Is Tippable Brahmin") ?? false, form.Number("Knock Down Chance"));
}

/// <summary>How somebody behaves whom nobody plays.</summary>
/// <param name="Nature">Its row in the table of natures.</param>
/// <param name="Tactic">What it does in a fight: advance, retreat, flank and so on.</param>
/// <param name="Sneaks">Nothing where the game's usual answer is meant. The same holds for cover.</param>
/// <param name="Orders">Its own orders. Where there are none, those of its side count.</param>
internal sealed record TacticsMind(string? Nature, string? Tactic, bool? Sneaks, bool? TakesCover, string? Taunts, bool Asleep, string? WantedItem, float? TargetRating, TacticsOrders? Orders)
{
    internal static (TacticsMind Mind, IReadOnlyList<string> NotUnderstood) Read(TacticsEntity entity, TacticsEntityReader others)
    {
        var form = new TacticsForm(entity.Values);
        TacticsPlaced.Read(entity, form);
        form.Pass("nextEngineThink", "Last Think", "blockobj", "Current Target", TacticsFields.Packed);
        var orders = form.Link("Controller") is { } link && others.Find(link) is { } controller ? TacticsOrders.Read(controller) : null;
        var mind = new TacticsMind(form.Text("Nature"), form.Text("Tactic"), form.Switch("Use Sneak"), form.Switch("Use Cover"), form.Text("Taunts"), form.Switch("Sleeping") ?? false, form.Text("Item Tag"),
            form.Number("Target Rating"), orders);
        return (mind, form.NotUnderstood());
    }
}

/// <summary>What a side, or one of its people, is to do. Priorities go from 0 to 10.</summary>
/// <param name="Movement">Stand still, follow, go from waypoint to waypoint and so on.</param>
/// <param name="Target">The tag of whom to follow.</param>
/// <param name="Zone">Where they stay, and <paramref name="Retreat"/> where they flee to.</param>
/// <param name="Start">The first waypoint.</param>
internal sealed record TacticsOrders(TacticsPlaced Placed, string? Movement, string? Target, int? MovePriority, int? Aggression, int? Mobility, int? Communication, bool MoveTogether, string? Zone, string? Retreat, bool NeverLeavesZone,
    TacticsLink? Start, TacticsLink? Follows)
{
    internal static TacticsOrders Read(TacticsEntity entity)
    {
        var form = new TacticsForm(entity.Values);
        var placed = TacticsPlaced.Read(entity, form);
        form.Pass(TacticsFields.Packed);
        var orders = new TacticsOrders(placed, form.Text("Controller Type"), form.Text("Move Target Tag"), form.Whole("Move Type Priority"), form.Whole("Aggression"), form.Whole("Mobility"), form.Whole("Communicate"),
            form.Switch("Group Move") ?? false, form.Text("Working Zone"), form.Text("Retreat Zone"), form.Switch("Never Leave Zone") ?? false, form.Link("Start Waypoint"), form.Link("Follow Target"));
        return orders with { Placed = placed with { NotUnderstood = form.NotUnderstood() } };
    }
}
