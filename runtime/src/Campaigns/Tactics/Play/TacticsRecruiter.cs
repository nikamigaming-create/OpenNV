using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Makes somebody who can be played with out of what the game's files say of them.</summary>
/// <param name="fist">What everybody strikes with who has no better way of their own.</param>
internal sealed class TacticsRecruiter(TacticsItem fist)
{
    internal TacticsSoldier Soldier(TacticsActor actor, int slot, int player, TacticsGearReader gear, string file = "")
    {
        var placed = actor.Placed;
        var nature = actor.Mind?.Nature ?? "";
        var sheet = new TacticsSheet(placed.Name ?? "", placed.Tag ?? "", player, actor.Race ?? "Human", placed.Sprite ?? "", actor.Gender == TacticsGender.Female, actor.Reward ?? 0, nature, actor.Role.AlwaysFriend, actor.Abilities)
        {
            // Everybody is told to hold their place who is not told anything else.
            Holds = nature == "Turret" || actor.Mind?.Tactic is null or "Hold",
            TakesCover = actor.Mind?.TakesCover ?? false,
            File = placed.File ?? file,
            Duty = actor.Role.Recruiter ? TacticsDuty.Recruiter : actor.Role.Quartermaster ? TacticsDuty.Quartermaster : TacticsDuty.None,
            Trades = actor.Role.Trades,
            Standing = actor.Rank ?? "Civilian",
            StandHeight = actor.State.StandHeight,
            PaysInScrip = actor.Role.PaysInScrip || actor.Role.Quartermaster,
        };
        var soldier = new TacticsSoldier(slot, sheet)
        {
            Stance = StanceOf(actor.State.StartHeight ?? actor.State.Posture),
            Sentry = player == TacticsPlay.Human ? TacticsSentry.Defensive : TacticsSentry.Aggressive,
            Sleeps = actor.Mind?.Asleep ?? false,
            Armour = gear.Gear(actor.Hands.Armour),
            Fist = gear.Gear(actor.Fists.FirstOrDefault(blow => blow is not null) ?? fist),
            SaysInPassing = actor.SaysInPassing,
            SaysWhenAsked = actor.SaysWhenAsked,
        };
        soldier.Hands[0] = gear.Gear(actor.Hands.First);
        soldier.Hands[1] = gear.Gear(actor.Hands.Second);
        soldier.Pack.AddRange(gear.Pack(actor.Things));
        if (actor.Now?.Health is { } health) soldier.HitPoints = Math.Min(health, sheet.MostHitPoints);
        if (actor.State.Dead) soldier.Fall();
        return soldier;
    }

    /// <summary>Somebody who joins the squad, as they come from a file of their own.</summary>
    internal TacticsTraveller Traveller(TacticsActor actor, string file) => TacticsTraveller.Of(Soldier(actor, 0, TacticsPlay.Human, new(), file));

    private static TacticsStance StanceOf(string? posture) => posture switch
    {
        "Crouch" => TacticsStance.Crouch,
        "Prone" => TacticsStance.Prone,
        _ => TacticsStance.Stand,
    };
}
