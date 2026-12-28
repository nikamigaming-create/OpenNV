using System.Numerics;
using System.Text.Json;
using OpenNV.Runtime.Gameplay.Bots;

internal static class BotNavigationContracts
{
    internal static void Run()
    {
        ShortApproaches();
        ShortLegAtARun();
        ListeningBeforeAShot();
        ArrivalRegions();
        ProjectedEndpoints();
        MovingTargetEndpoints();
        ClosingAndStationaryBounds();
        LongInteractionApproach();
        ProgressResetsObstructionHistory();
        QueuedPlanning();
        PlanningProgressBound();
        MovingTargetQueuedSegments();
        TargetLeavesDuringASearch();
        RouteDoors();
        ShootingFromAfar();
        RefinementProvenance();
        ObservedProjectionHandoff();
        LeavesRoomBesideARaisedDoor();
        WaypointFloorHandoff();
        CameraPullbackNavigation();
        Console.WriteLine("Reference bot navigation: short/inside endpoints, short legs at a run, listening before a shot, partial corridors, projection refinement, moving-target endpoints, searches outlived by their target, queued/stale planning, ordinary route doors, ray result, closing progress and stationary bounds PASS.");
    }

    private static void CameraPullbackNavigation()
    {
        foreach (var pullback in new[] { 0f, 5f })
        {
            var observation = Observation(6) with { Camera = new(0, 1, -pullback) };
            SteeringIntent input = default;
            var bot = new ReactiveReferenceBot(_ => observation, (_, end, _) =>
                new([new(1, 0, .2f)], end, end, false), (intent, _) => input = intent);
            bot.Start("reference", "approach", 1);
            bot.Tick(.016f);
            Require(!input.Forward && input.YawRadians > 0,
                "Camera pullback drove forwards past a lateral player-root waypoint instead of turning.");
            bot.Stop();
        }
    }

    private static void WaypointFloorHandoff()
    {
        var observation = Observation(6);
        var waypoint = new Vector3(0, -1, 1);
        var bot = new ReactiveReferenceBot(_ => observation, (_, end, _) =>
            new([waypoint], end, end, false), (_, _) => { });
        bot.Start("reference", "travel", 1);
        bot.Tick(.016f);
        observation = Move(observation, 1);
        bot.Tick(.016f);
        Require(Phase(bot) != "replanning-segment", "A waypoint on a lower floor was treated as observed arrival.");
        observation = observation with { Position = waypoint, Camera = waypoint + Vector3.UnitY };
        bot.Tick(.016f);
        Require(Phase(bot) == "replanning-segment", "Movement onto the supported waypoint did not complete the segment.");
        bot.Stop();
    }

    private static void PlanningProgressBound()
    {
        foreach (var (mode, bound, advancing) in new[]
        {
            ("interact", 180, false), ("interact", 180, true),
            ("travel", 900, false), ("travel", 900, true),
        })
        {
            var observation = Observation(100);
            SteeringIntent input = default;
            long steps = 0, search = 1;
            var cancellations = 0;
            var bot = new ReactiveReferenceBot(_ => observation,
                (_, _, _) => throw new InvalidOperationException("Asynchronous search fell back to a synchronous route."),
                (intent, _) => input = intent, (_, _, _, _, _) => null,
                () => cancellations++, planningProgress: () => new BotPlanningProgress(search, steps));
            bot.Start("reference", mode, 1.5f);
            for (var second = 0; second <= bound; second++)
            {
                if (advancing)
                {
                    steps++;
                    search = 1 + second / 30;
                }
                bot.Tick(1);
                Require(bot.CampaignSkill.Error is null && Phase(bot) == "planning" && input == default,
                    "Queued planning failed before its ordinary goal bound or retained movement input.");
            }
            var beforeBound = cancellations;
            bot.Tick(1);
            Require(bot.CampaignSkill.Error?.Contains("without observed closing progress", StringComparison.Ordinal) == true &&
                Phase(bot) == "blocked" && input == default && cancellations > beforeBound,
                "Planning work or restarted searches suspended the no-closing goal bound or retained a query/input lease.");
        }
    }

    private static void LongInteractionApproach()
    {
        var observation = Observation(500);
        var bot = new ReactiveReferenceBot(_ => observation, (start, end, _) =>
            new([end], end, end, true), (_, _) => { });
        bot.Start("reference", "interact", 1.5f);
        for (var second = 0; second < 240; second++)
        {
            observation = Move(observation, second * .1f);
            bot.Tick(1f);
            Require(bot.CampaignSkill.Error is null, "A long interaction approach failed while the player was closing on its source target.");
        }
        using var state = State(bot);
        Require(state.RootElement.GetProperty("elapsedSeconds").GetSingle() >= 180 &&
            state.RootElement.GetProperty("goalNoClosingSeconds").GetSingle() < 10,
            "The execution bound did not retain elapsed time and observed closing progress separately.");
        bot.Stop();
    }

    private static void ProgressResetsObstructionHistory()
    {
        var observation = Observation(20);
        var bot = new ReactiveReferenceBot(_ => observation, (start, end, _) =>
            new([start + Vector3.UnitZ], end, end, false), (_, _) => { });
        bot.Start("reference", "travel", 1);
        for (var index = 0; index < 5; index++)
        {
            bot.Tick(.016f);
            bot.Tick(1f);
            Require(Phase(bot) == "replanning-obstruction", "A stationary segment did not request an ordinary replan.");
            bot.Tick(.016f);
            observation = Move(observation, index + 1);
            bot.Tick(.016f);
            using var state = State(bot);
            Require(Phase(bot) == "replanning-segment" && state.RootElement.GetProperty("obstructionReplans").GetInt32() == 0,
                "Completed source-supported movement retained old, nonconsecutive obstruction failures.");
        }
        bot.Stop();
    }

    private static void ObservedProjectionHandoff()
    {
        var observation = Observation(6);
        var arrivals = 0;
        var bot = new ReactiveReferenceBot(_ => observation, (_, end, _) =>
            new([new(0, 0, 2), Vector3.Zero], end, Vector3.Zero, true,
                ObserveArrival: _ => arrivals++), (_, _) => { });
        bot.Start("reference", "approach", 1);
        bot.Tick(.016f);
        Require(arrivals == 0, "A folded route whose endpoint is near its start published arrival before traversing the prefix.");
        bot.Stop();
        Require(arrivals == 0, "Cancelling a planned route published projected arrival.");
        bot.Start("reference", "approach", 1);
        bot.Tick(.016f);
        observation = Move(observation, 2);
        bot.Tick(.016f);
        Require(arrivals == 0, "An intermediate waypoint published final projected arrival.");
        observation = Move(observation, 0);
        bot.Tick(.016f);
        Require(arrivals == 1 && Phase(bot) == "replanning-endpoint",
            "Observed full waypoint consumption did not publish the projection handoff before the final approach replan.");
    }

    private static void RefinementProvenance()
    {
        var observation = Observation(6);
        var nativeTarget = new Vector3(1, 2, 3);
        var bot = new ReactiveReferenceBot(_ => observation, (_, end, _) =>
            new([end], end, end, true, "owned-cell", Refinement: new("source-corridor", nativeTarget, 0, "source-hash")), (_, _) => { });
        bot.Start("source", "travel", 1);
        bot.Tick(.016f);
        using (var state = State(bot))
        {
            var refinement = state.RootElement.GetProperty("navigation").GetProperty("refinement");
            Require(refinement.GetProperty("scope").GetString() == "source-corridor" &&
                refinement.GetProperty("sourceSha256").GetString() == "source-hash" &&
                refinement.GetProperty("target").EnumerateArray().Select(value => value.GetSingle()).SequenceEqual(new[] { 1f, 2f, 3f }),
                "Live bot serialization discarded the native refinement scope, exact target or source hash.");
        }
        bot.Fail("Native query: step-headroom; shape=2; source portals were not excluded.");
        using (var state = State(bot))
            Require(state.RootElement.GetProperty("error").GetString()!.Contains("step-headroom", StringComparison.Ordinal) &&
                state.RootElement.GetProperty("navigation").GetProperty("refinement").GetProperty("scope").GetString() == "source-corridor" &&
                !state.RootElement.GetProperty("active").GetBoolean(),
                "Blocked planning lost its native failure/provenance or retained an input owner.");
    }

    private static void QueuedPlanning()
    {
        var observation = Observation(6);
        SteeringIntent input = default;
        var polls = 0;
        var cancellations = 0;
        Vector3? requestStart = null;
        var bot = new ReactiveReferenceBot(_ => observation,
            (_, _, _) => throw new InvalidOperationException("Pending planning fell back to a synchronous route."),
            (intent, _) => input = intent,
            (start, end, _, _, _) =>
            {
                requestStart ??= start;
                Require(requestStart == start, "A queued request changed its start pose between polls.");
                if (++polls < 90) return null;
                return new([end], end, end, true);
            }, () =>
            {
                requestStart = null;
                cancellations++;
            });
        bot.Start("actor", "follow", 1.5f);
        for (var frame = 0; frame < 89; frame++)
        {
            bot.Tick(1f / 60);
            Require(Phase(bot) == "planning" && input == default, "Queued planning retained input or became a movement stall.");
        }
        bot.Tick(1f / 60);
        Require(input.Forward && Phase(bot) == "approaching", "A completed queued route did not reach the movement executor.");
        bot.Stop();
        Require(input == default && requestStart is null, "Stop retained an active planner or movement lease.");

        polls = 0;
        bot.Start("actor", "follow", 1.5f);
        bot.Tick(1f / 60);
        var beforeMove = cancellations;
        observation = Move(observation, .5f);
        bot.Tick(1f / 60);
        Require(cancellations > beforeMove && requestStart == observation.Position && input == default,
            "A changed player pose retained a stale pending route.");
        var beforeScene = cancellations;
        observation = observation with { Scene = "another-cell" };
        bot.Tick(1f / 60);
        Require(cancellations > beforeScene && Phase(bot) == "planning", "Cell transfer retained an obsolete query.");
        observation = observation with { Paused = true };
        bot.Tick(1f / 60);
        Require(requestStart is null && input == default, "A modal pause retained a pending native query.");
        bot.Stop();
    }

    private static void MovingTargetQueuedSegments()
    {
        foreach (var mode in new[] { "follow", "shoot", "travel", "interact" })
        {
            var observation = Observation(12);
            SteeringIntent input = default;
            (Vector3 Start, Vector3 End, Vector3 Target)? pending = null;
            var requests = new List<Vector3>();
            var polls = 0;
            var activations = 0;
            var bot = new ReactiveReferenceBot(_ => observation,
                (_, _, _) => throw new InvalidOperationException("Async reference navigation used a synchronous fallback."),
                (intent, activate) =>
                {
                    input = intent;
                    if (activate) activations++;
                },
                (start, end, target, _, _) =>
                {
                    if (pending is null)
                    {
                        pending = (start, end, target);
                        polls = 0;
                        requests.Add(target);
                    }
                    Require(pending == (start, end, target), "Target drift replaced its pending native query.");
                    if (++polls < 16) return null;
                    return new([start + Vector3.UnitZ], end, end, false);
                }, () => pending = null);
            bot.Start("actor", mode, mode == "shoot" ? 6 : 1.5f);
            for (var frame = 0; frame < 16; frame++)
            {
                observation = observation with { Target = new(0, 0, 12 + frame * .5f), Aim = new(0, 1, 12 + frame * .5f) };
                bot.Tick(1f / 60);
            }
            Require(requests.Count == 1 && input.Forward && Phase(bot) == "approaching",
                "Target drift starved a queued reference query before movement.");
            for (var frame = 1; frame < 8; frame++)
            {
                observation = Move(observation, frame * .1f) with
                { Target = observation.Target + Vector3.UnitZ * .1f, Aim = observation.Aim + Vector3.UnitZ * .1f };
                bot.Tick(1f / 60);
                Require(requests.Count == 1 && input.Forward, "Target drift discarded a verified segment before arrival.");
            }
            observation = Move(observation, .85f);
            bot.Tick(1f / 60);
            Require(Phase(bot) == "replanning-segment" && input == default,
                "Navigation crossed a verified segment boundary without a fresh route.");
            var nextTarget = observation.Target;
            bot.Tick(1f / 60);
            Require(requests.Count == 2 && requests[1] == nextTarget && Phase(bot) == "planning",
                "Observed segment arrival did not refresh the live target.");
            observation = Move(observation, 1.35f);
            bot.Tick(1f / 60);
            Require(requests.Count == 3 && pending!.Value.Start == observation.Position && input == default,
                "Moving-reference policy retained a query after its player start changed.");
            observation = observation with { Scene = "another-cell" };
            bot.Tick(1f / 60);
            Require(requests.Count == 4 && Phase(bot) == "planning" && input == default,
                "Moving-reference policy retained a query across a scene change.");
            if (mode != "shoot")
            {
                observation = observation with { Target = observation.Position + Vector3.UnitZ, Aim = observation.Camera + Vector3.UnitZ };
                bot.Tick(1f / 60);
                Require(pending is null && !input.Forward && input.Combat is null && !input.Pause && activations == 0,
                    "A live nearby reference retained a queued route or caused an unobserved activation.");
                if (mode == "follow") Require(Phase(bot) == "following-at-distance", "Live follow range was not observed.");
                else if (mode == "travel") Require(Phase(bot) == "arrival-observed", "Travel did not use the live reference range.");
                else
                {
                    Require(Phase(bot) == "aiming", "Interaction arrived without its live activation ray.");
                    observation = observation with { AimedReference = "actor" };
                    bot.Tick(1f / 60);
                    Require(activations == 1 && Phase(bot) == "awaiting-interaction", "Live interaction ray did not own ordinary activation.");
                    observation = observation with { InteractionState = "conversation" };
                    bot.Tick(1f / 60);
                    Require(Phase(bot) == "interaction-observed", "Ordinary interaction response was not observed.");
                }
            }
            bot.Stop();
        }
        foreach (var mode in new[] { "travel", "interact" })
        {
            var observation = Observation(4);
            SteeringIntent input = default;
            var routes = 0;
            var arrivals = 0;
            var bot = new ReactiveReferenceBot(_ => observation, (_, end, _) =>
            {
                routes++;
                return new([end], end, end, true, ObserveArrival: _ => arrivals++);
            }, (intent, _) => input = intent);
            bot.Start("actor", mode, 1.5f);
            bot.Tick(.016f);
            observation = Move(observation, 2.4f) with { Target = new(0, 0, 6), Aim = new(0, 1, 6) };
            bot.Tick(.016f);
            Require(Phase(bot) == "replanning-moving-target" && !input.Forward && arrivals == 0,
                "A completed stale segment published final arrival at a moving reference.");
            bot.Tick(.016f);
            Require(routes == 2 && input.Forward, "The completed stale segment did not route toward the current reference.");
            bot.Stop();
        }
    }

    private static void ShootingFromAfar()
    {
        var observation = Observation(20) with { StandingFault = "no floor", ClearShot = true };
        SteeringIntent input = default;
        var routes = 0;
        var bot = new ReactiveReferenceBot(_ => observation, (_, end, _) =>
        {
            routes++;
            return new([end], end, end, true);
        }, (intent, _) => input = intent);
        bot.Start("board", "shoot", 6);
        bot.Tick(.016f);
        Require(routes == 0 && !input.Forward && Phase(bot) == "drawing-weapon",
            "A thing in the line of fire was walked up to before it was shot at.");
        observation = observation with { ClearShot = false };
        bot.Tick(.016f);
        Require(routes == 1 && input.Forward, "A thing out of the line of fire was shot at from where it cannot be hit.");
        bot.Stop();
        bot.Start("board", "interact", 1.5f);
        bot.Tick(.016f);
        using var state = State(bot);
        Require(state.RootElement.GetProperty("error").GetString() == "no floor",
            "A thing without floor beside it was walked up to by hand.");
    }

    private static void RouteDoors()
    {
        var destination = Observation(6);
        var door = Observation(1) with { Door = new(false, false, false) };
        SteeringIntent input = default;
        var activations = 0;
        var routes = 0;
        var identities = new List<string>();
        BotObservation Observe(string reference)
        {
            identities.Add(reference);
            return reference == "door" ? door : destination;
        }
        var bot = new ReactiveReferenceBot(Observe, (_, _, _) => throw new Exception("Unexpected synchronous route."),
            (intent, activate) =>
            {
                input = intent;
                if (activate) activations++;
            },
            (_, end, _, _, _) => ++routes == 1 ? new([Vector3.Zero], end, end, false, RequiredDoor: "door") : new([end], end, end, true));
        bot.Start("Jonas", "follow", 1.5f);
        bot.Tick(.016f);
        Require(Phase(bot) == "approaching-route-door" && input == default, "Blocked corridor lost its original goal or remotely activated the door.");
        bot.Tick(.016f);
        Require(activations == 0, "Door approach activated without the ordinary aimed ray.");
        door = door with { AimedReference = "unrelated" };
        bot.Tick(.016f);
        Require(activations == 0, "An unrelated aimed reference opened the route door.");
        door = door with { AimedReference = "door" };
        bot.Tick(.016f);
        Require(activations == 1 && Phase(bot) == "awaiting-route-door", "Ordinary aimed door input was not submitted exactly once.");
        door = door with { InteractionState = "unrelated-inventory-change" };
        bot.Tick(.016f);
        Require(Phase(bot) == "awaiting-route-door" && activations == 1 && input == default,
            "Unrelated gameplay response falsely completed door traversal.");
        door = door with { Door = new(true, true, false) };
        bot.Tick(.016f);
        Require(Phase(bot) == "awaiting-route-door" && input == default, "The open target flag permitted movement before collision motion settled.");
        door = door with { Door = new(true, false, false) };
        bot.Tick(.016f);
        Require(Phase(bot) == "replanning-after-door" && routes == 1 && input == default,
            "Settled door reused pre-opening collision clearance.");
        bot.Tick(.016f);
        Require(identities[^1] == "Jonas" && routes == 2 && input.Forward, "Door completion did not resume the original source reference through a fresh route.");
        bot.Stop();

        routes = activations = 0;
        door = Observation(1) with { Door = new(false, false, false, "locked source door") };
        bot.Start("Jonas", "follow", 1.5f);
        bot.Tick(.016f);
        bot.Tick(.016f);
        Require(Phase(bot) == "blocked" && activations == 0 && input == default, "Locked source door was activated or concealed as progress.");
        routes = activations = 0;
        door = Observation(1) with { AimedReference = "door", Door = new(false, false, false) };
        bot.Start("Jonas", "follow", 1.5f);
        bot.Tick(.016f);
        bot.Tick(.016f);
        bot.Tick(8.1f);
        Require(Phase(bot) == "blocked" && activations == 1 && input == default, "Missing source door response allowed repeated activation or unbounded waiting.");
        bot.Stop();

        var searches = 0;
        door = Observation(6) with { Door = new(false, false, false) };
        var opener = new ReactiveReferenceBot(Observe, (_, _, _) => throw new Exception("Unexpected synchronous route."),
            (intent, _) => input = intent,
            (_, end, _, _, _) => ++searches == 1 ? new([Vector3.Zero], end, end, false, RequiredDoor: "door", Searching: true) : new([end], end, end, true));
        opener.Start("door", "interact", 1.5f);
        opener.Tick(.016f);
        Require(Phase(opener) == "planning" && input == default, "A door was taken for an obstacle on the way to itself.");
        opener.Tick(.016f);
        Require(searches == 2 && input.Forward, "The search for the way up to a closed door did not go on.");
        opener.Stop();
    }

    private static void ArrivalRegions()
    {
        var observation = Observation(3);
        SteeringIntent input = default;
        var activations = 0;
        var calls = 0;
        var bot = new ReactiveReferenceBot(_ => observation,
            (_, _, _) => throw new InvalidOperationException("Reference approach fell back to an exact endpoint."),
            (intent, activate) =>
            {
                input = intent;
                if (activate) activations++;
            },
            (start, requested, target, projection, radius) =>
            {
                calls++;
                Require(start == observation.Position && requested == new Vector3(0, 0, 1) && target == observation.Target &&
                    projection == 2 && radius == 2, "Reference approach discarded its actual target or source region.");
                return new([new(.6f, 0, 1.3f)], requested, requested, true);
            });
        bot.Start("door", "interact", 2);
        bot.Tick(.016f);
        Require(input.Forward && calls == 1 && activations == 0, "Alternative approach did not retain ordinary movement.");
        observation = observation with { Position = new(.6f, 0, 1.3f), Camera = new(.6f, 1, 1.3f) };
        bot.Tick(.016f);
        Require(!input.Forward && input.AimAt == observation.Aim && activations == 0,
            "Supported region arrival activated without the ordinary reference ray.");
        observation = observation with { AimedReference = "door" };
        bot.Tick(.016f);
        observation = observation with { InteractionState = "door-open" };
        bot.Tick(.016f);
        Require(Phase(bot) == "interaction-observed" && activations == 1,
            "Supported region approach lost the actual activation outcome.");
    }

    // Somebody pauses just out of reach where there is no room to stand any
    // closer, then walks off while the player is still looking for a way.
    private static void TargetLeavesDuringASearch()
    {
        var observation = Observation(2.2f);
        var searches = new List<(Vector3 Target, float Radius)>();
        var searching = false;
        SteeringIntent input = default;
        var bot = new ReactiveReferenceBot(_ => observation,
            (_, _, _) => throw new InvalidOperationException("Async reference navigation used a synchronous fallback."),
            (intent, _) => input = intent,
            (start, end, target, radius, _) =>
            {
                if (!searching) searches.Add((target, radius));
                searching = true;
                return radius == 2 ? new([target.Z > 3 ? end : start], end, end, true) : null;
            }, () => searching = false);
        bot.Start("actor", "follow", 1.5f);
        for (var frame = 0; frame < 10; frame++) bot.Tick(1f / 60);
        Require(Phase(bot) == "planning" && searches[^1].Radius < 2,
            "The search for a closer place to stand did not begin.");
        observation = observation with { Target = new(0, 0, 12), Aim = new(0, 1, 12) };
        for (var frame = 0; frame < 3; frame++) bot.Tick(1f / 60);
        Require(searches[^1] == (observation.Target, 2) && input.Forward && Phase(bot) == "approaching",
            "The player kept looking for a way to where somebody used to be after they had walked off.");
        bot.Stop();
    }

    private static void MovingTargetEndpoints()
    {
        var observation = Observation(1.796f);
        SteeringIntent input = default;
        var radii = new List<float>();
        var bot = new ReactiveReferenceBot(_ => observation, (_, end, radius) =>
        {
            radii.Add(radius);
            return new([end], end, end, true);
        }, (intent, _) => input = intent);
        bot.Start("actor", "follow", 1.5f);
        bot.Tick(.016f);
        observation = Move(observation, .270f) with { Target = new(0, 0, 1.986f), Aim = new(0, 1, 1.986f) };
        bot.Tick(.016f);
        Require(Phase(bot) == "replanning-moving-target" && !input.Forward,
            "A moving actor's stale endpoint incorrectly tightened source projection.");
        bot.Tick(.016f);
        Require(input.Forward && radii.Count == 2 && radii.All(radius => radius == 2),
            "The updated target did not retain a normal source route query.");
        observation = Move(observation, .320f);
        bot.Tick(.016f);
        Require(Phase(bot) == "following-at-distance" && !input.Forward, "Updated follow standoff did not observe arrival.");

        for (var leg = 0; leg < 8; leg++)
        {
            var start = observation.Position.Z;
            observation = observation with { Target = new(0, 0, start + 2.1f), Aim = new(0, 1, start + 2.1f) };
            bot.Tick(.016f);
            Require(input.Forward, "Follow resumed an old completed route instead of the live target.");
            observation = Move(observation, start + .5f) with
            { Target = new(0, 0, start + 2.4f), Aim = new(0, 1, start + 2.4f) };
            bot.Tick(.016f);
            Require(Phase(bot) == "replanning-moving-target", "Sub-threshold target motion lost a completed segment.");
            bot.Tick(.016f);
            observation = Move(observation, start + .75f);
            bot.Tick(.016f);
            Require(Phase(bot) == "following-at-distance", "Successful repeated follow legs exhausted endpoint retries.");
        }

        observation = Observation(4);
        bot = new(_ => observation, (_, end, _) => new([end], end, end, true), (intent, _) => input = intent);
        bot.Start("actor", "follow", 1.5f);
        for (var frame = 0; frame < 400; frame++)
        {
            observation = observation with { Target = new(0, 0, 4 + frame * .03f), Aim = new(0, 1, 4 + frame * .03f) };
            bot.Tick(1f / 60);
        }
        Require(Phase(bot) == "blocked" && input == default,
            "Repeated moving-target replans reset the stationary capsule bound.");

        observation = Observation(5);
        var projectionRadii = new List<float>();
        var polls = 0;
        bot = new(_ => observation, (_, _, _) => throw new InvalidOperationException("Expected queued approach."),
            (intent, _) => input = intent,
            (start, end, _, radius, _) =>
            {
                projectionRadii.Add(radius);
                if (++polls == 1) return null;
                return polls == 2 ? new([start + Vector3.UnitZ * .05f], end, start + Vector3.UnitZ * .05f, true) :
                    new([end], end, end, true);
            });
        bot.Start("actor", "follow", 1.5f);
        bot.Tick(.016f);
        observation = observation with { Target = new(0, 0, 5.25f), Aim = new(0, 1, 5.25f) };
        bot.Tick(.016f);
        Require(Phase(bot) == "replanning-endpoint" && !input.Forward,
            "Moving target drift masked a projection onto the stationary player's current floor.");
        bot.Tick(.016f);
        Require(projectionRadii[^1] < projectionRadii[0] && input.Forward,
            "Follow did not narrow the missed projection and pursue the live target.");
    }

    private static void ShortApproaches()
    {
        var observation = Observation(1.8f);
        SteeringIntent input = default;
        var routes = 0;
        var bot = new ReactiveReferenceBot(_ => observation, (_, end, _) =>
        {
            routes++;
            return new([new(0, 0, .248f)], end, new(0, 0, .248f), true);
        }, (intent, _) => input = intent);
        bot.Start("book", "approach", 1.5f);
        bot.Tick(.016f);
        observation = Move(observation, .08f);
        bot.Tick(.016f);
        Require(Phase(bot) == "approaching" && input.Forward && routes == 1,
            "Eight centimetres of valid short approach consumed the endpoint or failed the old segment guard.");
        observation = Move(observation, .12f);
        bot.Tick(.016f);
        Require(Phase(bot) == "arrival-observed" && !input.Forward, "Short approach did not observe target range.");

        observation = Observation(6);
        routes = 0;
        bot = new(_ => observation, (_, end, _) =>
        {
            routes++;
            return new([routes == 1 ? new(0, 0, .08f) : end], end, end, routes != 1);
        }, (intent, _) => input = intent);
        bot.Start("door", "travel", 1);
        bot.Tick(.016f);
        Require(input.Forward, "Short partial corridor was consumed before movement.");
        observation = Move(observation, .061f);
        bot.Tick(.016f);
        Require(Phase(bot) == "replanning-segment" && !input.Forward,
            "A partial corridor with observed closing distance below ten centimetres was rejected.");
        bot.Tick(.016f);
        Require(routes == 2 && input.Forward, "Short partial arrival did not request the next supported corridor.");

        observation = Observation(1);
        routes = 0;
        bot = new(_ => observation, (_, end, _) =>
        {
            routes++;
            return new([end], end, end, true);
        }, (intent, _) => input = intent);
        bot.Start("door", "approach", 1);
        bot.Tick(.016f);
        Require(Phase(bot) == "arrival-observed" && routes == 0 && !input.Forward,
            "Already-inside target range incorrectly required motion or a route.");

        observation = Observation(1.8f);
        bot = new(_ => observation, (_, end, _) => new([end], end, end, true), (intent, _) => input = intent);
        bot.Start("book", "approach", 1.5f);
        for (var frame = 0; frame < 400; frame++)
        {
            observation = Move(observation, frame * .0003f);
            bot.Tick(1f / 60);
            Require(Phase(bot) != "blocked", "Consistent slow closing below four centimetres per stall window was rejected.");
        }
        Require(Phase(bot) == "arrival-observed", "Slow ordinary approach never observed target range.");
    }

    // A running step is longer than the arrival radius of a very short leg.
    // The player must notice that it walked past the end instead of turning
    // round to miss it again.
    private static void ShortLegAtARun()
    {
        const float frame = 1f / 60;
        const float runningStep = 4.5f * frame;
        var end = new Vector3(.02f, 0, .143f);
        var heading = 2f;
        var observation = Observation(3.4f) with { Forward = new(MathF.Sin(heading), 0, MathF.Cos(heading)) };
        SteeringIntent input = default;
        var bot = new ReactiveReferenceBot(_ => observation, (_, requested, _) => new([end], requested, end, true),
            (intent, _) => input = intent);
        bot.Start("door", "interact", 1.5f);
        for (var step = 0; step < 300 && Phase(bot) != "aiming-at-projected-endpoint"; step++)
        {
            bot.Tick(frame);
            heading += input.YawRadians;
            var forward = new Vector3(MathF.Sin(heading), 0, MathF.Cos(heading));
            var position = observation.Position + (input.Forward ? forward * runningStep : Vector3.Zero);
            observation = observation with { Position = position, Camera = position + Vector3.UnitY, Forward = forward };
        }
        Require(Phase(bot) == "aiming-at-projected-endpoint",
            "A running player paced back and forth over the end of a short leg without arriving.");
    }

    // Somebody talks for longer than a stalled walk is allowed to last. The
    // player stands and listens, then walks on to where it can shoot.
    private static void ListeningBeforeAShot()
    {
        var observation = Observation(8) with { SpeechActive = true };
        SteeringIntent input = default;
        var bot = new ReactiveReferenceBot(_ => observation, (_, end, _) => new([end], end, end, true), (intent, _) => input = intent);
        bot.Start("bottle", "shoot", 6);
        for (var frame = 0; frame < 600; frame++)
        {
            bot.Tick(1f / 60);
            Require(Phase(bot) == "waiting-for-speech" && input == default,
                "Standing still to listen was counted as a walk that got nowhere.");
        }
        observation = observation with { SpeechActive = false };
        bot.Tick(1f / 60);
        Require(Phase(bot) == "approaching" && input.Forward, "The player did not walk on once the speech was over.");
    }

    private static void ProjectedEndpoints()
    {
        var observation = Observation(3);
        SteeringIntent input = default;
        var radii = new List<float>();
        var bot = new ReactiveReferenceBot(_ => observation, (_, end, radius) =>
        {
            radii.Add(radius);
            var endpoint = radii.Count == 1 ? new Vector3(0, 0, .25f) : end;
            return new([endpoint], end, endpoint, true, "owned-navm");
        }, (intent, _) => input = intent);
        bot.Start("door", "approach", 1);
        bot.Tick(.016f);
        observation = Move(observation, .20f);
        bot.Tick(.016f);
        Require(Phase(bot) == "replanning-endpoint" && !input.Forward,
            "Projected floor arrival was falsely accepted as the requested target range.");
        using (var state = State(bot))
        {
            var navigation = state.RootElement.GetProperty("navigation");
            Require(navigation.GetProperty("sourceIdentity").GetString() == "owned-navm" &&
                navigation.GetProperty("projectionDistanceMeters").GetSingle() > 1.7f &&
                navigation.GetProperty("projectedEndpointDistanceMeters").GetSingle() < .051f,
                "Requested/projected endpoint provenance and distance evidence were discarded.");
        }
        bot.Tick(.016f);
        Require(radii.Count == 2 && radii[1] < radii[0] && input.Forward, "Projection outside range did not tighten its source query.");
        observation = Move(observation, 2);
        bot.Tick(.016f);
        Require(Phase(bot) == "arrival-observed", "Closer supported projection did not observe arrival.");

        observation = Observation(3);
        var activations = 0;
        bot = new(_ => observation, (_, end, _) => new([Vector3.Zero], end, Vector3.Zero, true),
            (intent, activate) =>
            {
                input = intent;
                if (activate) activations++;
            });
        bot.Start("book", "interact", 1);
        bot.Tick(.016f);
        Require(Phase(bot) == "aiming-at-projected-endpoint" && input.AimAt == observation.Aim && !input.Forward && activations == 0,
            "Already-inside projected floor did not aim at the actual source geometry.");
        observation = observation with { AimedReference = "book" };
        bot.Tick(.016f);
        bot.Tick(.016f);
        Require(Phase(bot) == "awaiting-interaction" && activations == 1 && input == default,
            "Observed ray activation was repeated or confused with an observed result.");
        observation = observation with { InteractionState = "book-menu", Paused = true };
        bot.Tick(.016f);
        Require(Phase(bot) == "interaction-observed", "The actual modal response was not observed after projected-floor activation.");

        observation = Observation(1) with { AimedReference = "book" };
        activations = 0;
        bot.Start("book", "interact", 1);
        bot.Tick(.016f);
        bot.Tick(3.1f);
        Require(Phase(bot) == "blocked" && activations == 1 && input == default,
            "Activation receipt without gameplay response was counted as success or retained input.");

        observation = Observation(1);
        bot = new(_ => observation, (_, end, _) => new([end], end, end, true), (intent, _) => input = intent);
        bot.Start("book", "interact", 1.5f);
        bot.Tick(.016f);
        bot.Tick(3.1f);
        Require(Phase(bot) == "replanning-endpoint" && !input.Forward,
            "Unreachable interaction inside the initial standoff never requested a closer approach.");
        bot.Tick(.016f);
        Require(Phase(bot) == "approaching" && input.Forward, "Tightened interaction standoff did not submit ordinary movement.");

        observation = Observation(0) with { Target = new(0, 5, 0), Aim = new(0, 5, 0) };
        var queries = 0;
        bot = new(_ => observation, (_, end, _) =>
        {
            queries++;
            throw new InvalidOperationException("No supported route to upper floor.");
        }, (intent, _) => input = intent);
        bot.Start("upstairs-door", "approach", 1);
        bot.Tick(.016f);
        Require(queries == 1 && Phase(bot) == "blocked" && input == default,
            "Matching horizontal coordinates on a different floor bypassed source navigation.");
    }

    // A door sill stands .58 m above broken ground, and the ground nearest the sill is a little lower than where the player stopped.
    private static void LeavesRoomBesideARaisedDoor()
    {
        const float floor = -.58f, lowest = -.6f;
        var observation = Observation(4);
        var radii = new List<float>();
        var bot = new ReactiveReferenceBot(_ => observation, (_, end, radius) =>
        {
            radii.Add(radius);
            return new([Vector3.Zero], end, new(0, floor, 0), true);
        }, (_, _) => { });
        bot.Start("door", "interact", 1);
        bot.Tick(.016f);
        bot.Tick(3.1f);
        bot.Tick(.016f);
        Require(radii.Count == 2 && radii[1] < radii[0] && radii[1] > new Vector2(.4f, lowest).Length(),
            "The height of a raised door used up the room to stand beside it.");
    }

    private static void ClosingAndStationaryBounds()
    {
        var observation = Observation(6);
        SteeringIntent input = default;
        var routes = 0;
        var bot = new ReactiveReferenceBot(_ => observation, (from, end, _) =>
        {
            routes++;
            return new([from], end, end, false);
        }, (intent, _) => input = intent);
        bot.Start("door", "travel", 1);
        for (var frame = 0; frame < 10; frame++) bot.Tick(.016f);
        Require(Phase(bot) == "blocked" && routes == 4 && input == default,
            "Repeated zero-length partial segments became an unbounded stationary replan loop.");
        using (var state = State(bot))
            Require(state.RootElement.GetProperty("reference").GetString() == "door" &&
                !state.RootElement.GetProperty("active").GetBoolean() && state.RootElement.GetProperty("navigation").ValueKind == JsonValueKind.Object,
                "Failure discarded the requested goal or last endpoint evidence.");

        bot = new(_ => observation, (_, end, _) => new([end], end, end, true), (intent, _) => input = intent);
        bot.Start("door", "travel", 1);
        for (var frame = 0; frame < 200; frame++)
        {
            observation = Move(observation, -frame * .05f);
            bot.Tick(1f / 60);
        }
        Require(Phase(bot) == "blocked" && input == default,
            "Motion away from the waypoint repeatedly reset the no-closing progress bound.");

        observation = Observation(6);
        routes = 0;
        bot = new(_ => observation, (_, end, _) =>
        {
            routes++;
            return new([Vector3.Zero], end, Vector3.Zero, true);
        }, (intent, _) => input = intent);
        bot.Start("book", "interact", 1);
        for (var frame = 0; frame < 900; frame++) bot.Tick(1f / 60);
        Require(Phase(bot) == "blocked" && routes == 4 && input == default,
            "An unreachable final projection allowed endless aim/closing retries.");
    }

    private static BotObservation Observation(float target) => new("cell", Vector3.Zero, Vector3.UnitY, Vector3.UnitZ,
        new(0, 0, target), new(0, 1, target), null, false, true, true, true, null, "unchanged");
    private static BotObservation Move(BotObservation state, float z) => state with { Position = new(0, 0, z), Camera = new(0, 1, z) };
    private static JsonDocument State(ReactiveReferenceBot bot) => JsonDocument.Parse(JsonSerializer.Serialize(bot.State, new JsonSerializerOptions(JsonSerializerDefaults.Web)));
    private static string Phase(ReactiveReferenceBot bot)
    {
        using var state = State(bot);
        return state.RootElement.GetProperty("phase").GetString()!;
    }
    private static void Require(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
    }
}
