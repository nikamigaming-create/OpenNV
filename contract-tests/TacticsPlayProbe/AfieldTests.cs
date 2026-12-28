using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Walks over open land made here: level ground with water in the west and the small room standing in it.</summary>
internal static class AfieldTests
{
    private const int Level = 10, Shore = 0;
    // The floor of the room is one unit thick and ends as high as the ground round it.
    private static readonly TacticsPoint Shift = new(300, Level - 1, -400);
    private static readonly TacticsSpot Ahead = new(1, 0, 0);

    internal static void Run()
    {
        ComesInAsTheyWere();
        WalksIntoTheTown();
        StaysOutOfTheWater();
        GoesOnAfterASave();
        Console.WriteLine("OPENNV_TACTICS_AFIELD_PASS");
    }

    private static void ComesInAsTheyWere()
    {
        var goal = new TacticsSpot(80, Level, 0);
        var play = Begin(new(new(40, Level, 0), Ahead, TacticsStance.Crouch, goal, Runs: false), new(new(40, Level, 0), Ahead, TacticsStance.Stand));
        var (first, second) = (play.Command.Members[0], play.Command.Members[1]);
        Check.That(first.Spot == new TacticsSpot(40, Level, 0) && first.Ahead == Ahead && first.Stance == TacticsStance.Crouch, "whoever comes in stands as they stood before");
        Check.That(Math.Max(Math.Abs(first.Foothold.X - second.Foothold.X), Math.Abs(first.Foothold.Z - second.Foothold.Z)) >= 2, "two do not stand in each other");
        TacticsAfield.Bring(play, 2, [new(first.Spot, Ahead, TacticsStance.Stand, goal, Runs: true), new(second.Spot, Ahead, TacticsStance.Stand)]);
        Arrive(play);
        Check.That(first.Spot.MetresTo(goal) < 2 && second.Task is null, "whoever was going somewhere goes on");
    }

    private static void WalksIntoTheTown()
    {
        var play = Begin(new TacticsArrival(new(40, Level, 0), Ahead, TacticsStance.Stand));
        var first = play.Command.Members[0];
        var inside = new TacticsSpot(Shift.X + SmallRoom.Side / 2, Level, Shift.Z + 8);
        Check.That(play.Legs.Send(first, inside, 4, runs: true), "a way leads over the land into the town");
        Arrive(play);
        Check.That(first.Spot.MetresTo(inside) < 1.5f && first.Foothold.Y == Level, "somebody walks from the land into the town");
    }

    private static void StaysOutOfTheWater()
    {
        var play = Begin(new TacticsArrival(new(40, Level, 0), Ahead, TacticsStance.Stand));
        Check.That(!play.Legs.Send(play.Command.Members[0], new(Shore - 60, Level, 0), 4, runs: true), "nobody walks into the water");
    }

    private static void GoesOnAfterASave()
    {
        var arrival = new TacticsArrival(new(40, Level, 0), Ahead, TacticsStance.Stand);
        var play = Begin(arrival);
        play.Legs.Send(play.Command.Members[0], new(200, Level, 90), 2, runs: true);
        for (var step = 0; step < 40; step++) play.Advance(TacticsPlay.Tick);
        var saved = TacticsSave.Read(play.Save("country/here", [Traveller("one")]).Write());
        var other = Begin(arrival);
        other.Restore(saved);
        Check.That(other.Command.Members[0].Spot == play.Command.Members[0].Spot, "a saved walk begins where it was left");
        foreach (var each in new[] { play, other }) Arrive(each);
        Check.That(other.Command.Members[0].Spot == play.Command.Members[0].Spot, "and ends at the same place");
    }

    private static void Arrive(TacticsPlay play)
    {
        const double Longest = 120;
        while (play.Command.Members.Any(member => member.Task is not null))
        {
            play.Advance(TacticsPlay.Tick);
            Check.That(play.Seconds < Longest, "a walk over open land comes to an end");
        }
    }

    private static TacticsPlay Begin(params TacticsArrival[] arrivals)
    {
        var map = SmallRoom.Map();
        var town = new TacticsSolids(map, map.From, map.To, Shift, []);
        var land = new TacticsOpenLand((x, _) => x < Shore ? null : new TacticsSpan(0, Level, SeenThrough: false), [town]);
        return TacticsAfield.Begin(new(land), [.. arrivals.Select((_, number) => Traveller($"{number}"))], arrivals, 7);
    }

    private static TacticsTraveller Traveller(string name)
    {
        var sheet = new TacticsSheet(name, "", TacticsPlay.Human, "Human", "", false, 0, "", false, SmallRoom.Abilities(6, 6, 5, 5, 5, 8, 5));
        return new(sheet, sheet.MostHitPoints, 0, 0, [null, null], null, null, []);
    }
}
