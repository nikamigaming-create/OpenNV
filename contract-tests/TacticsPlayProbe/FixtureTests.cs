using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Checks trigger counts independently of lights, switches, and whether the unit has a human controller.</summary>
internal static class FixtureTests
{
    private static TacticsCondition.UnitHas Exactly(string tag, int amount, string kind = "Alive", string? zone = null, bool? inside = null) =>
        new(tag, new(new(TacticsComparison.Exactly, amount, amount), new(kind, ""), zone, inside));

    internal static void Run(TacticsMission room)
    {
        var near = new TacticsSpot(10, 1, 10);
        var far = new TacticsSpot(40, 1, 40);
        TacticsPlay Begin() => new(new()
        {
            Board = new(room.Map, []),
            Feelings = new(room),
            Soldiers = [new(1, new("observer", "squad", TacticsPlay.Human, "Human", "", false, 0, "", false, TacticsAttributes.None))
                { Foothold = new(10, 1, 10), Spot = near, HitPoints = 7 }],
            Areas = [new("bay", new(5, 0, 5), new(15, 3, 15))],
            Things = [new(2, "Units", near, null) { IsOn = true }, new(3, "units", far, null)],
            Durability = [new(2, "Units", near, 10), new(3, "units", far, 20), new(4, "vehicle", far, 5),
                new(5, "squad", far, 15), new(6, "wreck", far, 0), new(7, "unclear", far, null)],
            Rules = [new("vehicle lost", .1f, false, [Exactly("vehicle", 1, "Deaths")], [new TacticsAction.Kill("Units", null)])],
        }, new(5));

        var game = Begin();
        var check = new TacticsConditions(game);
        var deeds = new TacticsDeeds(game, check);
        bool Holds(TacticsCondition.UnitHas test) => check.Holds(test, 0);
        var noUnits = new TacticsCondition.UnitHas("units", new(null, null, null, null));
        Check.That(!Holds(noUnits) && Holds(Exactly("Units", 2)) && Holds(Exactly("Units", 0, "Deaths")), "both machines are intact, including the one without power");
        Check.That(Holds(Exactly("units", 1, zone: "bay")) && Holds(Exactly("units", 1, zone: "bay", inside: false)), "each side of the boundary has one machine");
        Check.That(Holds(Exactly("vehicle", 0, zone: "bay")) && !Holds(Exactly("vehicle", 0, zone: "nowhere")), "an empty zone is distinct from an unknown one");
        Check.That(Holds(Exactly("squad", 2)) && Holds(Exactly("squad", 1, zone: "bay")), "people and machines in the same unit are counted once each");
        Check.That(Holds(Exactly("wreck", 1, "Deaths")) && !Holds(Exactly("wreck", 1)), "a wreck starts destroyed");
        Check.That(!Holds(Exactly("missing", 0)) && !Holds(Exactly("unclear", 0)) && !Holds(Exactly("units", 0, "Kills")), "unknown units, health and quantities cannot satisfy a zero test");
        Check.That(game.Story.Unsupported.Count == 4, "unsupported fixture questions are reported");
        deeds.Do(new TacticsAction.SetThing("units", false));
        game.Advance(.25);
        Check.That(Holds(Exactly("units", 2)) && !game.IsOn("units"), "switching off power does not kill anything");
        var intact = game.Save("room", []);
        deeds.Do(new TacticsAction.Kill("VEHICLE", null));
        game.Advance(.25);
        Check.That(Holds(noUnits) && Holds(Exactly("Units", 2, "Deaths")) && Holds(Exactly("vehicle", 1, "Deaths")), "losing the vehicle runs the trigger and destroys both machines");
        Check.That(game.TakeHappenings().OfType<TacticsTriggered>().Count(t => t.Name == "vehicle lost") == 1, "the downstream rule fired once");
        deeds.Do(new TacticsAction.SetThing("units", true));
        Check.That(Holds(noUnits) && game.IsOn("units"), "restoring a script state does not restore health");
        var save = game.Save("room", []);
        var again = Begin();
        again.Restore(TacticsSave.Read(save.Write()));
        var after = new TacticsConditions(again);
        Check.That(after.Holds(noUnits, 0) && after.Holds(Exactly("vehicle", 1, "Deaths"), 0) && again.IsOn("units"), "a save keeps destruction separate from power");
        var old = System.Text.Json.Nodes.JsonNode.Parse(intact.Write())!.AsObject();
        Check.That(old.Remove(nameof(TacticsSave.DestroyedFixtures)), "a current save records the destruction list");
        again.Restore(TacticsSave.Read(System.Text.Json.JsonSerializer.SerializeToUtf8Bytes(old)));
        Check.That(after.Holds(Exactly("units", 2), 0) && after.Holds(Exactly("wreck", 1, "Deaths"), 0), "earlier saves recover the original state");
        foreach (int[] slots in new[] { new[] { 1 }, new[] { 2, 2 } })
        {
            try
            {
                again.Restore(save with { DestroyedFixtures = slots });
                throw new InvalidOperationException("A save with a non-fixture or duplicate destruction was accepted.");
            }
            catch (InvalidDataException) { }
        }
    }

    /// <summary>Reads every unit condition referring to a fixture. Runs the affected maps without squad orders first.</summary>
    internal static void Owned(TacticsContent content)
    {
        int maps = 0, checks = 0, unknown = 0, actions = 0;
        foreach (var file in content.Install.Files(".mis"))
        {
            var mission = content.Mission(file);
            var fixtures = mission.Fixtures.ToLookup(f => f.Placed.Tag ?? "", StringComparer.OrdinalIgnoreCase);
            var actors = mission.Actors.ToLookup(a => a.Placed.Tag ?? "", StringComparer.OrdinalIgnoreCase);
            var questions = (from rule in mission.Rules
                             from unit in rule.Conditions.OfType<TacticsCondition.UnitHas>()
                             where unit.Tag is { Length: > 0 } tag && fixtures.Contains(tag) && !actors.Contains(tag)
                             select (rule.Name, Unit: unit)).ToArray();
            if (questions.Length == 0) continue;
            maps++;
            var journey = new TacticsJourney(content.Campaign, new(content));
            journey.Begin(["entities/characters/demo/bos_03_smg.ent"]);
            TacticsPlay Begin()
            {
                var board = new TacticsBoard(mission.File.Map, TacticsGate.All(content.Install, mission.File.Entities));
                var muster = new TacticsMuster(mission, board, content.Item(TacticsMuster.PlainPunch), new TacticsGround(mission.File.Map).UnderSky);
                return muster.Begin(1, journey.Squad);
            }
            var play = Begin();
            var conditions = new TacticsConditions(play);
            foreach (var (rule, unit) in questions)
            {
                var tag = unit.Tag!;
                var members = fixtures[tag].ToArray();
                var label = $"{file} {rule} [{tag}]";
                if (members.All(f => f.Part is TacticsWaypoint))
                {
                    Check.That(!conditions.Holds(unit, 0) && play.Story.Unsupported.Any(value => value.Contains(tag, StringComparison.OrdinalIgnoreCase)), $"{label} cannot count waypoints as casualties");
                    unknown++;
                    continue;
                }

                var count = unit.Count;
                var area = count.Zone is { } name ? TacticsArea.Of(mission.File.Zones.Single(z => z.Name.Equals(name, StringComparison.OrdinalIgnoreCase))) : null;
                var alive = 0;
                foreach (var member in members)
                {
                    var hp = member.Part switch { TacticsBreakable b => b.Now?.Health, TacticsVehicle v => v.Now?.Health, _ => null };
                    var place = member.Placed.Stand?.Place ?? throw new InvalidDataException(label);
                    var spot = TacticsSpot.OfMetres((place.X, place.Y, place.Z));
                    var tracked = play.Durable(tag).Single(f => f.Slot == member.Placed.Slot);
                    Check.That(hp > 0 && tracked.HitPoints == hp && tracked.Spot == spot, $"{label} begins at its written health and position");
                    if (area is null || area.Contains(spot) == (count.Inside ?? true)) alive++;
                }
                var number = count.Of?.Kind switch { "Deaths" => 0, "Alive" or null => alive, _ => throw new InvalidDataException(label) };
                var expected = count.Amount switch
                {
                    null => number == 0,
                    { Comparison: TacticsComparison.Exactly } exact => number == exact.Least,
                    { Comparison: TacticsComparison.LessThan } less => number < less.Least,
                    { } more => number > more.Least,
                };
                Check.That(conditions.Holds(unit, 0) == expected, $"{label} counts the written fixtures");
                checks++;
            }

            play.Command.Choose(play.Command.Members);
            play.Turns.Choose(journey.FightMode);
            journey.Arrive(play, file);
            var tactician = new Tactician(play);
            var hasSquad = play.Squad.Any();
            for (var tick = 0; tick < 65 && play.Story.End is null; tick++)
            {
                tactician.Wait(.25);
                journey.Listen(play, file);
            }
            var watched = questions.Select(q => q.Name).ToHashSet();
            foreach (var fired in tactician.Seen.OfType<TacticsTriggered>())
                Check.That(!watched.Contains(fired.Name), $"{file} does not start with {fired.Name}");
            if (hasSquad) Check.That(play.Seconds >= 15 && play.Story.End is null, $"{file} stays playable through its opening");
            if (Path.GetFileName(file) is "mission02.mis" or "mission10.mis" or "mission22.mis")
                Check.That(play.Story.Experience == 0, $"{file} awards no points for intact machinery");
            Console.WriteLine($"  {file} at {play.Seconds:0.00}s, {questions.Length} fixture conditions, experience {play.Story.Experience}, end {play.Story.End ?? "none"}");

            // Exercise written Kill actions independently of the idle observations. Do not bypass their conditions in a running mission.
            var kills = mission.Rules.SelectMany(r => r.Actions).OfType<TacticsAction.Kill>()
                .Where(k => k.Tag is { } tag && play.Durable(tag).Any()).DistinctBy(k => k.Tag).ToArray();
            if (kills.Length == 0) continue;
            var isolated = Begin();
            var after = new TacticsConditions(isolated);
            var deeds = new TacticsDeeds(isolated, after);
            foreach (var kill in kills)
            {
                var tag = kill.Tag!;
                var total = isolated.Durable(tag).Count();
                Check.That(total > 0 && after.Holds(Exactly(tag, total), 0), $"{file} {tag} begins intact");
                deeds.Do(kill);
                Check.That(after.Holds(Exactly(tag, 0), 0) && after.Holds(Exactly(tag, total, "Deaths"), 0), $"{file} {tag} records destruction");
                actions++;
            }
            var restored = Begin();
            restored.Restore(TacticsSave.Read(isolated.Save(file, journey.Squad).Write()));
            foreach (var kill in kills)
                Check.That(new TacticsConditions(restored).Holds(Exactly(kill.Tag!, 0), 0), $"{file} {kill.Tag} stays destroyed after reloading");
        }
        Check.That(maps == 10 && checks == 38 && unknown == 1 && actions == 4, $"fixture coverage across {maps} maps, {checks} known, {unknown} waypoint, {actions} kill targets");
        Console.WriteLine($"  {maps} affected maps, {checks} fixture conditions, {unknown} waypoint condition unsupported, {actions} scripted targets saved and restored");
    }
}
