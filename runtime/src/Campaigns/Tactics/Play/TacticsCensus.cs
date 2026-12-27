using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Counts whatever triggers ask for: who lives, who died, who carries what, and where.</summary>
internal sealed class TacticsCensus(TacticsPlay play)
{
    // The editor's first choice, which no file writes down: there is none of it.
    private static readonly TacticsAmount None = new(TacticsComparison.LessThan, 1, 1);

    /// <summary>A unit tag may identify people, vehicles, breakables or a mixture of them.</summary>
    internal bool Holds(TacticsCondition.UnitHas unit)
    {
        var tag = unit.Tag ?? "";
        var people = play.Tagged(tag);
        var fixtures = play.Durable(tag);
        if (tag.Length == 0 || (!people.Any() && !fixtures.Any()))
        {
            play.Story.Unsupported.Add($"counting the unit {tag}, which has no people, vehicles or breakables");
            return false;
        }

        var count = unit.Count;
        var area = count.Zone is { } name ? play.Zone(name) : null;
        if (count.Zone is not null && area is null)
        {
            play.Story.Unsupported.Add($"the zone {count.Zone}, which does not exist");
            return false;
        }

        if (!fixtures.Any()) return Holds(people, count);
        var kind = count.Of?.Kind ?? "Alive";
        if (kind is not ("Alive" or "Deaths"))
        {
            play.Story.Unsupported.Add($"counting {kind} on fixtures tagged {tag}");
            return false;
        }

        // Those who come later live already. The spot of somebody taken away is where they were last.
        bool Within(TacticsSpot spot) => area is null || area.Contains(spot) == (count.Inside ?? true);
        var dead = kind == "Deaths";
        var number = people.Count(person => Within(person.Spot) && person.IsDead == dead);
        foreach (var fixture in fixtures)
        {
            if (!Within(fixture.Spot)) continue;
            if (fixture.HitPoints is not { } health)
            {
                play.Story.Unsupported.Add($"counting {tag} without hit points at slot {fixture.Slot}");
                return false;
            }
            if ((health <= 0) == dead) number++;
        }
        return Fits(number, count.Amount);
    }

    internal bool Holds(IEnumerable<TacticsSoldier> people, TacticsCondition.Counted count)
    {
        var asked = count.Of ?? new TacticsQuantity("Alive", "");
        var counted = count.Zone is { } zone ? people.Where(soldier => IsThere(soldier, zone, count.Inside ?? true)) : people;
        if (Count([.. counted], asked) is { } number) return Fits(number, count.Amount);
        play.Story.Unsupported.Add($"counting {asked.Kind} {asked.Which}");
        return false;
    }

    internal static bool Fits(double number, TacticsAmount? amount)
    {
        var limit = amount ?? None;
        return limit.Comparison switch
        {
            TacticsComparison.LessThan => number < limit.Least,
            TacticsComparison.MoreThan => number > limit.Least,
            _ => (int)number == limit.Least,
        };
    }

    private bool IsThere(TacticsSoldier soldier, string zone, bool inside)
    {
        // Whoever was taken out of the mission counts where they were last. The second mission is only done if its Elder has left through a zone.
        if (play.Zone(zone) is { } area) return area.Contains(soldier.Spot) == inside;
        play.Story.Unsupported.Add($"the zone {zone}, which does not exist");
        return false;
    }

    private static int? Count(TacticsSoldier[] people, TacticsQuantity asked) => asked.Kind switch
    {
        // Those who come later live already.
        "Alive" => people.Count(soldier => !soldier.IsDead),
        "Deaths" => people.Count(soldier => soldier.IsDead),
        "Kills" => people.Sum(soldier => soldier.Kills),
        "Sneaking" => people.Count(soldier => soldier.IsHere && soldier.Sneaking),
        "ItemsTagged" => people.Sum(soldier => Tagged(soldier.Carried, asked.Which)),
        "ItemsTaggedEquipped" => people.Sum(soldier => Tagged(soldier.Hands.OfType<TacticsGear>(), asked.Which)),
        // Health is asked for in percent. Nobody is as healthy as nobody.
        "Attribute" when asked.Which == "hitPoints" => people.Length == 0 ? 0 : people.Min(soldier => 100 * soldier.HitPoints / soldier.Sheet.MostHitPoints),
        _ => null,
    };

    private static int Tagged(IEnumerable<TacticsGear> gear, string tag) =>
        gear.Where(item => item.Kind.Tag.Equals(tag, StringComparison.OrdinalIgnoreCase)).Sum(item => item.Count);
}
