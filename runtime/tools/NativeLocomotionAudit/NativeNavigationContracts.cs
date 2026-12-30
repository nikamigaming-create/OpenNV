using System.Text.Json;
using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

internal static partial class NativeNavigationContracts
{
    private static void CheckElevatedPackageMarker()
    {
        var marker = new Vector3(0, 3, 0);
        var floor = new Vector3(.05f, 0, .05f);
        if (RuntimeNativeActorCombat.ProjectPackageDestination(marker, [floor]) != floor)
            throw new InvalidOperationException("Elevated package marker rejected its nearby source floor.");
        // Where the floor ends short of the spot, one stops at its edge. No floor at all is refused.
        if (RuntimeNativeActorCombat.ProjectPackageDestination(marker, [new(3, 0, 0)]) != new Vector3(3, 0, 0))
            throw new InvalidOperationException("Package projection did not stop at the edge of the floor.");
        var absent = false;
        try { RuntimeNativeActorCombat.ProjectPackageDestination(marker, []); }
        catch (NotSupportedException) { absent = true; }
        if (!absent) throw new InvalidOperationException("Package projection admitted an absent floor.");
        Console.WriteLine("OPENNV_PACKAGE_MARKER_FLOOR_PASS elevated=true edgeStops=true missingRefused=true");
    }

    private static void CheckReferenceApproachRegionFallback()
    {
        using var data = JsonDocument.Parse("""
            {"schema":"opennv-owned-cell-navigation/v1","navmeshes":[
             {"formId":"raised-floor","cellFormId":"cell","version":11,
              "verticesGameUnits":[[-10,-10,3],[10,-10,3],[-10,10,3],[10,10,3]],
              "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,1,-1],"flags":0},
                           {"vertexIndices":[1,3,2],"adjacentTriangles":[-1,-1,0],"flags":0}],"externalConnections":[]}]}
            """);
        var graph = CellNavigationGraph.Load(data.RootElement, new HashSet<string> { "cell" });
        var start = new Vector3(0, 0, 3);
        var endpoint = new Vector3(5, 0, 0);
        var reference = new Vector3(7, 0, 0);
        var route = RuntimeCoordinator.FindNativeBotSourceRegion(graph, start, endpoint, reference, 2, 4);
        if (!route.ReferenceRegion || route.Path[^1].DistanceTo(endpoint) <= 2 ||
            !graph.ArrivalRegion(start, reference, route.Path[^1], 4, .01f, .6f)(route.Path[^1]))
            throw new InvalidOperationException("Reference approach fallback lost its actual requested region or reused the failed point radius.");
        var refused = false;
        try { _ = RuntimeCoordinator.FindNativeBotSourceRegion(graph, start, endpoint, reference, 2, 2); }
        catch (InvalidOperationException) { refused = true; }
        if (!refused) throw new InvalidOperationException("Reference approach fallback fabricated an unconstrained source endpoint.");
    }

    // Two rooms share a wall between x 1 and 2 and meet only in a passage at the far end, y 20 and beyond.
    private static void CheckTheWayRoundAWall()
    {
        using var data = JsonDocument.Parse("""
            {"schema":"opennv-owned-cell-navigation/v1","navmeshes":[
             {"formId":"rooms","cellFormId":"cell","version":11,
              "verticesGameUnits":[[-3,0,0],[1,0,0],[-3,20,0],[1,20,0],[2,20,0],[2,0,0],[6,0,0],[6,20,0]],
              "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,1,-1],"flags":0},
                           {"vertexIndices":[1,3,2],"adjacentTriangles":[-1,2,0],"flags":0},
                           {"vertexIndices":[3,7,2],"adjacentTriangles":[3,-1,1],"flags":0},
                           {"vertexIndices":[3,4,7],"adjacentTriangles":[-1,4,2],"flags":0},
                           {"vertexIndices":[4,5,7],"adjacentTriangles":[-1,5,3],"flags":0},
                           {"vertexIndices":[5,6,7],"adjacentTriangles":[-1,-1,4],"flags":0}],"externalConnections":[]}]}
            """);
        var graph = CellNavigationGraph.Load(data.RootElement, new HashSet<string> { "cell" });
        var here = new Vector3(0, 1, 0);
        if (!RuntimeCoordinator.NativeBotMustGoRound(graph, here, new(4, 1, 0), 1.5f, 8))
            throw new InvalidOperationException("Somebody behind a wall was looked for on the spot instead of by the way round.");
        if (RuntimeCoordinator.NativeBotMustGoRound(graph, here, new(-2, 4, 0), 1.5f, 8))
            throw new InvalidOperationException("Somebody in the same room was approached by a way round.");
        if (RuntimeCoordinator.NativeBotMustGoRound(graph, here, new(-9, 1, 0), 1.5f, 8))
            throw new InvalidOperationException("Somebody off the source ground was given a way the source does not have.");
    }

    internal static void Run()
    {
        CheckReferenceApproachRegionFallback();
        CheckTheWayRoundAWall();
        CheckPursuitQueryRetarget();
        CheckActorSourceHeight();
        CheckVerticalTriangleIndex();
        CheckSourceCharacterEnvelopes();
        CheckWanderSelection();
        CheckElevatedPackageMarker();
        CheckProjectionBounds();
        CheckRefinementIntent();
        CheckTerminalArrivalIntent();
        CheckPackageRouteReceipts();
        CheckSourceArrivalRegion();
        CheckSharedArrivalReachability();
        var prefix = NativeCapsuleNavigation.CorridorPrefix(Vector3.Zero,
            [new(0, 0, 6), new(2, 0, 6), new(2, 4, 0)], 8);
        if (prefix.Target != new Vector3(2, 0, 6) || prefix.Resume != 2)
            throw new InvalidOperationException("Local refinement cut across a folded source corridor onto another floor.");
        Vector3[] closePortalPath = [new(.1f, 0, 0), new(20, 0, 0), new(25, 0, 0)];
        var interpolated = NativeCapsuleNavigation.CorridorPrefix(Vector3.Zero, closePortalPath, 8);
        if (interpolated.Resume != 1 || NativeCapsuleNavigation.CanUsePrefixRegion(interpolated.Target, interpolated.Resume, closePortalPath) ||
            !NativeCapsuleNavigation.CanUsePrefixRegion(closePortalPath[0], 1, closePortalPath) ||
            !NativeCapsuleNavigation.CanUsePrefixRegion(new(1, 0, 0), 0, closePortalPath) ||
            NativeCapsuleNavigation.CanUsePrefixRegion(closePortalPath[^1], closePortalPath.Length, closePortalPath))
            throw new InvalidOperationException("Source prefix accepted an interpolated later segment as its preceding authored portal.");
        var prefixCalls = 0;
        var actorSource = new NativeActorNavigationRoute(closePortalPath, PrefixArrival: (point, resume) =>
        {
            prefixCalls++;
            if (point != closePortalPath[0] || resume != 1) throw new InvalidOperationException("Actor requested a region for a non-portal point.");
            return _ => true;
        });
        var interpolatedIntent = NativeCapsuleNavigation.Intent(Vector3.Zero, closePortalPath);
        if (RuntimeNativeActorCombat.SourceArrival(interpolatedIntent, closePortalPath, actorSource) is not null || prefixCalls != 0)
            throw new InvalidOperationException("Actor requested a source region for an interpolated later segment.");
        var portalIntent = new NativeNavigationIntent(closePortalPath[0], 1, 0, false, [closePortalPath[0]]);
        if (RuntimeNativeActorCombat.SourceArrival(portalIntent, closePortalPath, actorSource) is null || prefixCalls != 1)
            throw new InvalidOperationException("Actor failed to request the valid authored portal region.");
        using var detourData = JsonDocument.Parse("""
            {"schema":"opennv-owned-cell-navigation/v1","navmeshes":[
              {"formId":"detour","cellFormId":"cell","version":11,
               "verticesGameUnits":[[0,0,0],[-10,10,0],[10,10,0],[10,-10,0],[-10,-10,0],
                                    [30,30,0],[40,30,0],[30,40,0]],
               "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[3,-1,1],"flags":0},
                            {"vertexIndices":[0,2,3],"adjacentTriangles":[0,-1,2],"flags":0},
                            {"vertexIndices":[0,3,4],"adjacentTriangles":[1,-1,3],"flags":0},
                            {"vertexIndices":[0,4,1],"adjacentTriangles":[2,-1,0],"flags":0},
                            {"vertexIndices":[5,6,7],"adjacentTriangles":[-1,-1,-1],"flags":0}],
               "externalConnections":[]}]}
            """);
        var detourGraph = CellNavigationGraph.Load(detourData.RootElement, new HashSet<string> { "cell" });
        var alternate = detourGraph.FindPath(new(0, 6, 0), new(0, -6, 0), point => point.X <= 0);
        if (alternate.Count != 3 || alternate.Any(point => point.X > 0) || alternate[0].X != -5)
            throw new InvalidOperationException("A* did not choose the alternate authored corridor after a blocked portal.");
        var preferred = detourGraph.FindPath(new(0, 6, 0), new(0, -6, 0),
            portalPenalty: point => point.X > 0 ? 100 : 0);
        if (preferred.Count != 3 || preferred[0].X != -5)
            throw new InvalidOperationException("Portal cost did not select the other authored route.");
        var expensiveButPossible = detourGraph.FindPath(new(0, 6, 0), new(0, -6, 0),
            point => point.X >= 0, portalPenalty: _ => 100);
        if (expensiveButPossible.Count != 3 || expensiveButPossible[0].X != 5)
            throw new InvalidOperationException("Portal cost excluded the only authored route.");
        try
        {
            _ = detourGraph.FindPath(new(0, 6, 0), new(0, -6, 0), portalPenalty: _ => float.NaN);
            throw new InvalidOperationException("Invalid portal cost was admitted.");
        }
        catch (InvalidDataException) { }
        var sealedRoute = false;
        try { _ = detourGraph.FindPath(new(0, 6, 0), new(0, -6, 0), _ => false); }
        catch (InvalidOperationException) { sealedRoute = true; }
        if (!sealedRoute) throw new InvalidOperationException("A* fabricated a route through rejected source portals.");
        var internalStart = new Vector3(0, 6, 0);
        var internalEnd = new Vector3(0, -6, 0);
        var isolated = new Vector3(31, 31, 0);
        Parallel.For(0, 64, _ =>
        {
            if (detourGraph.FindReachablePoint(internalStart, internalEnd) != internalEnd ||
                detourGraph.FindReachablePoint(internalEnd, internalStart) != internalStart ||
                detourGraph.FindReachablePoint(internalStart, isolated) != internalStart ||
                detourGraph.FindReachablePoint(isolated, internalStart) != isolated)
                throw new InvalidOperationException("Concurrent internal reachability changed reciprocal or disconnected source floors.");
        });
        for (var index = 0; index < 128; ++index)
            _ = detourGraph.FindReachablePoint(internalStart, internalEnd);
        var beforeInternal = GC.GetAllocatedBytesForCurrentThread();
        for (var index = 0; index < 1024; ++index)
            if (detourGraph.FindReachablePoint(internalStart, internalEnd) != internalEnd)
                throw new InvalidOperationException("Warmed internal reachability changed its authored floor.");
        var internalBytes = GC.GetAllocatedBytesForCurrentThread() - beforeInternal;
        if (internalBytes != 0)
            throw new InvalidOperationException($"Warmed internal reachability allocated {internalBytes} bytes.");
        Console.WriteLine("OPENNV_NAVIGATION_INTERNAL_REACHABILITY_PASS reciprocal=true disconnectedRefused=true concurrentQueries=64 warmedQueries=1024 allocatedBytes=0");
        using var data = JsonDocument.Parse("""
            {"schema":"opennv-owned-cell-navigation/v1","navmeshes":[
              {"formId":"a","cellFormId":"cell","version":11,
               "verticesGameUnits":[[0,0,0],[10,0,0],[0,10,0],[10,10,0]],
               "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,1,-1],"flags":0},
                            {"vertexIndices":[1,3,2],"adjacentTriangles":[0,-1,0],"flags":1}],
               "externalConnections":[{"navmeshFormId":"b","triangleIndex":0}]},
              {"formId":"b","cellFormId":"cell","version":11,
               "verticesGameUnits":[[10,0,0],[20,0,0],[10,10,0]],
               "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,-1,0],"flags":4}],
               "externalConnections":[{"navmeshFormId":"a","triangleIndex":1}]}
            ]}
            """);
        var graph = CellNavigationGraph.Load(data.RootElement, new HashSet<string> { "cell" });
        var route = graph.FindPath(new(1, 1, 0), new(15, 1, 0));
        if (route.Count != 3 || route[1].DistanceTo(new(10, 5, 0)) > .001f || route[^1].DistanceTo(new(15, 1, 0)) > .001f)
            throw new InvalidOperationException("An external-link table index aliasing an internal triangle changed the source corridor.");
        var nestedCalls = 0;
        var nested = graph.FindPath(new(1, 1, 0), new(15, 1, 0), permittedPortal: _ =>
        {
            nestedCalls++;
            if (!graph.FindPath(new(1, 1, 0), new(15, 1, 0)).SequenceEqual(route))
                throw new InvalidOperationException("Nested source search acquired another query's workspace.");
            return true;
        });
        if (nestedCalls == 0 || !nested.SequenceEqual(route))
            throw new InvalidOperationException("Nested portal observation changed the source route.");
        try
        {
            _ = graph.FindPath(new(1, 1, 0), new(15, 1, 0), permittedPortal: _ => throw new InvalidDataException("source callback fixture"));
            throw new InvalidOperationException("Source portal failure was lost.");
        }
        catch (InvalidDataException error) when (error.Message == "source callback fixture") { }
        if (!graph.FindPath(new(1, 1, 0), new(15, 1, 0)).SequenceEqual(route))
            throw new InvalidOperationException("Failed source search contaminated the next workspace.");
        Parallel.For(0, 64, _ =>
        {
            if (!graph.FindPath(new(1, 1, 0), new(15, 1, 0)).SequenceEqual(route))
                throw new InvalidOperationException("Concurrent source searches shared an active workspace.");
        });
        Console.WriteLine("OPENNV_NAVIGATION_WORKSPACE_PASS nested=true failureCleanup=true concurrentQueries=64");
        if (graph.FindPath(new(15, 1, 0), new(1, 1, 0)).Count != 3)
            throw new InvalidOperationException("A reciprocal source edge lost reverse traversal.");
        using var directed = JsonDocument.Parse("""
            {"schema":"opennv-owned-cell-navigation/v1","navmeshes":[
              {"formId":"a","cellFormId":"cell","version":11,
               "verticesGameUnits":[[0,0,0],[10,0,0],[0,10,0]],
               "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,0,-1],"flags":2}],
               "externalConnections":[{"navmeshFormId":"b","triangleIndex":0}]},
              {"formId":"b","cellFormId":"cell","version":11,
               "verticesGameUnits":[[10,0,0],[10,10,0],[0,10,0]],
               "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,-1,-1],"flags":0}],
               "externalConnections":[]}]}
            """);
        var directedGraph = CellNavigationGraph.Load(directed.RootElement, new HashSet<string> { "cell" });
        var directedPath = directedGraph.FindPath(new(1, 1, 0), new(9, 9, 0));
        if (directedPath.Count != 2 || directedPath[0] != new Vector3(5, 5, 0))
            throw new InvalidOperationException("A directed external link lost its authored source edge.");
        var adjacentStart = new Vector3(1, 1, 0);
        var adjacentEnd = new Vector3(9, 9, 0);
        for (var index = 0; index < 128; index++)
            if (directedGraph.FindReachablePoint(adjacentStart, adjacentEnd) != adjacentEnd)
                throw new InvalidOperationException("Direct source-neighbor query lost its authored external edge.");
        var beforeNeighbors = GC.GetAllocatedBytesForCurrentThread();
        for (var index = 0; index < 1024; index++)
            if (directedGraph.FindReachablePoint(adjacentStart, adjacentEnd) != adjacentEnd)
                throw new InvalidOperationException("Source-neighbor result changed while measuring traversal.");
        var neighborBytes = GC.GetAllocatedBytesForCurrentThread() - beforeNeighbors;
        if (neighborBytes != 0)
            throw new InvalidOperationException($"Warmed source-neighbor traversal allocated {neighborBytes} bytes.");
        Console.WriteLine("OPENNV_NAVIGATION_NEIGHBOR_PASS directedExternal=true warmedQueries=1024 allocatedBytes=0");
        var reverseRefused = false;
        try { _ = directedGraph.FindPath(new(9, 9, 0), new(1, 1, 0)); }
        catch (InvalidOperationException) { reverseRefused = true; }
        if (!reverseRefused) throw new InvalidOperationException("A directed external link fabricated reverse traversal.");
        var approach = directedGraph.FindPath(new(9, 9, 0), new(4, 4, 0), destinationRadiusGameUnits: 2);
        if (approach.Count != 1 || approach[0] != new Vector3(5, 5, 0))
            throw new InvalidOperationException("Reference approach did not stay on its reachable authored floor.");
        var distantFloorRefused = false;
        try { _ = directedGraph.FindPath(new(9, 9, 0), new(1, 1, 0), destinationRadiusGameUnits: 2); }
        catch (InvalidOperationException) { distantFloorRefused = true; }
        if (!distantFloorRefused) throw new InvalidOperationException("Reference approach exceeded its bounded source floor distance.");
        var wrongHeightRefused = false;
        try { _ = directedGraph.FindPath(new(9, 9, 0), new(9, 9, 3), destinationRadiusGameUnits: 2); }
        catch (InvalidOperationException) { wrongHeightRefused = true; }
        if (!wrongHeightRefused) throw new InvalidOperationException("Same-triangle travel accepted a destination on another floor outside its source radius.");
        var raisedApproach = directedGraph.FindPath(new(9, 9, 0), new(9, 9, 1), destinationRadiusGameUnits: 2);
        if (raisedApproach.Count != 1 || raisedApproach[0] != new Vector3(9, 9, 0))
            throw new InvalidOperationException("Bounded same-triangle travel lost the owned floor projection.");
        using var selfLinked = JsonDocument.Parse("""
            {"schema":"opennv-owned-cell-navigation/v1","navmeshes":[
              {"formId":"self","cellFormId":"cell","version":11,
               "verticesGameUnits":[[0,0,0],[10,0,0],[0,10,0],[10,0,0],[10,10,0],[0,10,0]],
               "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,0,-1],"flags":2},
                            {"vertexIndices":[3,4,5],"adjacentTriangles":[-1,-1,1],"flags":4}],
               "externalConnections":[{"navmeshFormId":"self","triangleIndex":1},{"navmeshFormId":"self","triangleIndex":0}]}
            ]}
            """);
        var selfGraph = CellNavigationGraph.Load(selfLinked.RootElement, new HashSet<string> { "cell" });
        var selfRoute = selfGraph.FindPath(new(1, 1, 0), new(9, 9, 0));
        if (selfRoute.Count != 2 || selfRoute[0].DistanceTo(new(5, 5, 0)) > .001f)
            throw new InvalidOperationException("A source external link within one NAVM was mistaken for shared vertex indices.");
        foreach (var point in new[] { new Vector3(100000, 100000, 2000), new(-100000, 30000, 0), new(5, 5, 4) })
        {
            var nearest = graph.FindNearestPoint(point);
            if (!nearest.IsFinite() || nearest.Z != 0 || nearest.X is < 0 or > 20 || nearest.Y is < 0 or > 10)
                throw new InvalidOperationException("A distant world-space floor projection became nonfinite or left the authored triangles.");
        }
        const float units = .0142875f;
        var width = 4096 * units;
        if (!FalloutExteriorStreamTarget.CoveredInFlight((-1, 0), -width * 1.1f, width * 1.1f, -2, 1, units) ||
            FalloutExteriorStreamTarget.CoveredInFlight((-1, 0), width, 0, 0, 0, units) ||
            FalloutExteriorStreamTarget.CoveredInFlight((0, 0), 0, -width * 1.1f, 0, 150, units) ||
            FalloutExteriorStreamTarget.CoveredInFlight((0, 0), width * 1.7f, width, 125, 0, units) ||
            !FalloutExteriorStreamTarget.CoveredInFlight((0, 0), width * 1.7f, width, -125, 0, units))
            throw new InvalidOperationException("Flight demand lost inner-ring coverage, negative coordinates or lead time.");
        if (!FalloutExteriorStreamTarget.Steady(5, -1, 10, -2) || FalloutExteriorStreamTarget.Steady(0, 0, 5, 0) ||
            FalloutExteriorStreamTarget.Steady(3, 0, -4, 0) || FalloutExteriorStreamTarget.Steady(4, 3, 3, -4) ||
            FalloutExteriorStreamTarget.FlightLead(-.5f * width, .5f * width, 0, -4 * width, units, true) != (-1, -2) ||
            FalloutExteriorStreamTarget.FlightLead(-.5f * width, .5f * width, 0, -4 * width, units, false) != (-1, -1) ||
            FalloutExteriorStreamTarget.FlightLead(-.5f * width, .5f * width, 4 * width, width, units, true) != (1, 1))
            throw new InvalidOperationException("Flight demand lost turn rejection or second-ring limits.");
        if (FalloutExteriorStreamTarget.Predict(width - 10, 10, 5, 0, units) != (1, 0) ||
            FalloutExteriorStreamTarget.Predict(-1, -1, 0, 0, units) != (-1, -1) ||
            FalloutExteriorStreamTarget.Predict(-1, -1, -1000, 1000, units) != (-2, 0))
            throw new InvalidOperationException("Exterior demand lost early loading, negative-grid ownership or bounded lookahead.");
        if (!FalloutExteriorStreamTarget.WorthFinishing((-18, 0), (-16, -2), 40, flying: false) ||
            FalloutExteriorStreamTarget.WorthFinishing((-18, 0), (-16, -2), null, flying: false) ||
            FalloutExteriorStreamTarget.WorthFinishing((-18, 0), (-15, -2), 40, flying: false) ||
            !FalloutExteriorStreamTarget.WorthFinishing((-18, 0), (-16, -2), 0, flying: true))
            throw new InvalidOperationException("Land just passed was dropped before it was ready, or kept from too far away.");
        if (FalloutExteriorStreamTarget.WorthFinishing((-18, 0), (-16, -2), 0, flying: false))
            throw new InvalidOperationException("Land made ready but never entered kept the land underfoot from coming in.");
        var pace = new LoadingPace();
        for (var picture = 0; picture < 100; picture++) pace.Picture(20);
        var steady = pace.Share;
        pace.Picture(100);
        pace.Picture(100);
        var stalled = pace.Share;
        for (var picture = 0; picture < 16; picture++) pace.Picture(20);
        if (steady != 1 || stalled != .25 || pace.Share != 1)
            throw new InvalidOperationException("Loading did not back off from late pictures and come back afterwards.");
        Console.WriteLine("OPENNV_WORLD_NAVIGATION_CONTRACT_PASS sourceEdgeFlags=true distantProjection=true boundedPrefetch=true passedLandMakesWay=true");
    }

    private static void CheckRefinementIntent()
    {
        var endpoint = new Vector3(1, 2, 3);
        if (!RuntimeCoordinator.NativeBotPrefixArrivalContains(endpoint, endpoint, .08f, _ => false) ||
            RuntimeCoordinator.NativeBotPrefixArrivalContains(endpoint + Vector3.Up, endpoint, .08f, _ => false) ||
            RuntimeCoordinator.NativeBotPrefixArrivalContains(endpoint + Vector3.Right, endpoint, .08f, _ => false) ||
            !RuntimeCoordinator.NativeBotPrefixArrivalContains(endpoint + Vector3.Right, endpoint, .08f, _ => true))
            throw new InvalidOperationException("Prefix region lost exact endpoint acceptance or admitted an unrelated floor.");
        var folded = NativeCapsuleNavigation.Intent(Vector3.Zero,
            [new(0, 0, 6), new(2, 0, 6), new(2, 0, 0)], new(2, 0, 0), 1.5f);
        if (folded.ReferenceApproach || folded.Target != new Vector3(2, 0, 6) || folded.Resume != 2 || folded.ArrivalRadius != 0)
            throw new InvalidOperationException("A nearby reference replaced an untraversed folded source corridor.");
        var elevated = NativeCapsuleNavigation.Intent(Vector3.Zero, [new(0, 3, 0)], new(1, 3, 0), 1.5f);
        if (elevated.ReferenceApproach || elevated.Target != new Vector3(0, 3, 0))
            throw new InvalidOperationException("An X/Z-near reference bypassed its authored floor transition.");
        var end = new Vector3(.1f, 0, 0);
        var approach = NativeCapsuleNavigation.Intent(Vector3.Zero, [end], new(2, 0, 0), 1.5f);
        if (!approach.ReferenceApproach || approach.Target != new Vector3(2, 0, 0) || approach.ArrivalRadius != 1.5f || approach.Corridor.Count != 0)
            throw new InvalidOperationException("An already reached source endpoint lost its separate native reference region.");
        var loop = NativeCapsuleNavigation.Intent(Vector3.Zero, [new(0, 0, 2), Vector3.Zero], new(1, 0, 0), 1, 8);
        if (loop.ReferenceApproach)
            throw new InvalidOperationException("Endpoint proximity erased an untraversed source path.");
        var source = new FalloutFormKey("Fixture.esm", 3);
        if (!new NativeRouteDoorStatus(source).RequiresInteraction ||
            !new NativeRouteDoorStatus(source, Open: true, Moving: true).RequiresInteraction ||
            !new NativeRouteDoorStatus(source, Open: true, Pending: true).RequiresInteraction ||
            new NativeRouteDoorStatus(source, Open: true).RequiresInteraction)
            throw new InvalidOperationException("Door-state admission treated a settled open frame as a closed leaf.");
        var contact = new NativeNavigationContact(31, 2, Vector3.One, Vector3.Left, Vector3.Zero, Vector3.Right);
        var probe = new NativeNavigationProbe(contact, _ => source);
        probe.Reject("step-headroom", Vector3.Zero, Vector3.Right, contact);
        probe.RejectGuide();
        probe.Reject("root-floor-missing", Vector3.Back, Vector3.Forward, null);
        if (probe.GuideRejection?.Contact?.Reference != source || probe.GuideRejection.Contact.Shape != 2 ||
            probe.LastRejection?.Reason != "root-floor-missing" || probe.LastRejection.Contact is not null ||
            !probe.DescribeFailure().Contains("step-headroom", StringComparison.Ordinal))
            throw new InvalidOperationException("A subsequent floor-only rejection erased the exact source-guided contact.");
        var downwardContact = contact with { From = Vector3.Up, Desired = Vector3.Down, Travel = Vector3.Down * .2f };
        probe.ObserveDownward(new(Vector3.Up, Vector3.Down, Vector3.Down * .2f, true, [downwardContact]));
        probe.Reject("landing-slope", Vector3.Zero, Vector3.Right, downwardContact);
        probe.RejectGuide();
        var rootFloor = contact with { Point = Vector3.Zero, Normal = Vector3.Up, From = Vector3.Up, Desired = Vector3.Down };
        probe.BeginEdge();
        probe.ObserveDownward(new(Vector3.Up, Vector3.Down, Vector3.Down * .2f, true, [downwardContact]));
        probe.ObserveReconciledLanding(rootFloor);
        probe.BeginEdge();
        probe.Reject("destination-not-resident", Vector3.Back, Vector3.Forward, null);
        if (probe.LastDownwardSweep is not null || probe.GuideDownwardSweep is not { Contacts.Count: 1 } sweep ||
            sweep.Contacts[0].Reference != source || sweep.Travel != Vector3.Down * .2f ||
            sweep.Contacts[0].Travel != sweep.Travel || probe.GuideRejection?.Contact?.Travel != sweep.Travel ||
            !probe.DescribeFailure().Contains("guideDownward=[from=", StringComparison.Ordinal))
            throw new InvalidOperationException("A later edge erased the exact source-guided downward contact or its travel.");
        if (probe.ReconciledLandings != 1 || probe.FirstReconciledLanding is not { } support ||
            support.Capsule.Travel != sweep.Travel || support.Floor.Reference != source ||
            support.Floor.Normal != Vector3.Up || support.Floor.From != Vector3.Up || support.Floor.Desired != Vector3.Down)
            throw new InvalidOperationException("A later edge erased the capsule and actual root-floor support receipt.");
        var limited = new NativeNavigationProbe(null);
        for (var index = 0; index < 19; index++) limited.Reject("fixture-" + index, Vector3.Zero, Vector3.One, null);
        limited.Reject("fixture-0", Vector3.Zero, Vector3.One, null);
        if (limited.OmittedRejectionObservations != 3 ||
            !limited.DescribeFailure().Contains("omittedRejectionObservations=3", StringComparison.Ordinal))
            throw new InvalidOperationException("Bounded native rejection history silently dropped distinct failure observations.");
        Console.WriteLine("OPENNV_NAVIGATION_INTENT_PASS foldedSource=true separateReferenceRegion=true stackedFloors=true openFrameAdmission=true exactNativeRejection=true");
    }

    private static void CheckTerminalArrivalIntent()
    {
        var goal = new Vector3(0, 0, 2);
        var terminal = NativeCapsuleNavigation.Intent(Vector3.Zero, [goal], goal, .25f);
        if (!terminal.ReferenceApproach || terminal.ArrivalRadius != .25f || terminal.Target != goal || terminal.Corridor.Count != 0)
            throw new InvalidOperationException("A long final source segment discarded its existing matching goal region.");
        var portal = new Vector3(.5f, 0, 1);
        var prefix = NativeCapsuleNavigation.Intent(Vector3.Zero, [portal, goal], goal, .25f);
        var tail = NativeCapsuleNavigation.Intent(portal, [goal], goal, .25f);
        if (prefix.ReferenceApproach || prefix.ArrivalRadius != 0 || prefix.Target != portal || prefix.Resume != 1 ||
            !tail.ReferenceApproach || tail.ArrivalRadius != .25f || tail.Target != goal)
            throw new InvalidOperationException("A terminal region skipped its required source portal or disappeared after arrival there.");
        var near = new Vector3(.1f, 0, 0);
        var folded = NativeCapsuleNavigation.Intent(Vector3.Zero, [new(.5f, 0, 0), new(.5f, 0, 2), near], near, .25f);
        var loop = NativeCapsuleNavigation.Intent(Vector3.Zero, [new(.15f, 0, 0), new(-.15f, 0, 0), goal], goal, .25f);
        if (folded.ReferenceApproach || folded.ArrivalRadius != 0 || folded.Target != new Vector3(.5f, 0, 2) ||
            loop.ReferenceApproach || loop.ArrivalRadius != 0 || loop.Corridor.Count != 3)
            throw new InvalidOperationException("Endpoint or last-portal proximity erased required directed source traversal.");
        var upper = new Vector3(0, 3, 0);
        var elevated = NativeCapsuleNavigation.Intent(Vector3.Zero, [upper], upper, .25f);
        var different = NativeCapsuleNavigation.Intent(Vector3.Zero, [goal], goal + Vector3.Right * .05f, .25f);
        var exact = NativeCapsuleNavigation.Intent(Vector3.Zero, [goal], goal, 0);
        if (elevated.ReferenceApproach || elevated.ArrivalRadius != 0 || different.ReferenceApproach || different.ArrivalRadius != 0 ||
            exact.ReferenceApproach || exact.ArrivalRadius != 0)
            throw new InvalidOperationException("Terminal arrival changed floor, selected another goal or added an undeclared radius.");
        var longGoal = new Vector3(0, 0, 10);
        var slice = NativeCapsuleNavigation.Intent(Vector3.Zero, [longGoal], longGoal, .25f);
        if (slice.ReferenceApproach || slice.ArrivalRadius != 0 || slice.Target != new Vector3(0, 0, 8) || slice.Resume != 0)
            throw new InvalidOperationException("A final region bypassed the existing bounded source slice.");
        Console.WriteLine("OPENNV_TERMINAL_ARRIVAL_INTENT_PASS matchingGoal=true originalRadius=true requiredPortals=true foldedRefused=true floorRetained=true boundedSlice=true");
    }

    private static void CheckSourceArrivalRegion()
    {
        var selected = new Vector3(1.1f, 0, 0);
        var projection = new NativeNavigationProjectionRegion(new(2, 0, 0), selected, 2);
        var final = NativeCapsuleNavigation.Intent(Vector3.Zero, [selected], new(3, 0, 0), 1.5f, projection: projection);
        if (final.Projection != projection || final.ReferenceApproach || final.ArrivalRadius != 0 || final.Target != selected)
            throw new InvalidOperationException("Final source arrival lost its independent requested/selected/radius lineage.");
        var folded = NativeCapsuleNavigation.Intent(Vector3.Zero,
            [new(0, 0, 6), new(2, 0, 6), selected], new(3, 0, 0), 1.5f, projection: projection);
        if (folded.Projection is not null || folded.ReferenceApproach || folded.Resume != 2)
            throw new InvalidOperationException("A final source region replaced an untraversed intermediate source prefix.");
        var portal = new Vector3(0, 0, 7);
        var longEnd = new Vector3(0, 0, 8.2f);
        var longProjection = new NativeNavigationProjectionRegion(new(0, 0, 9), longEnd, 2);
        var portalPrefix = NativeCapsuleNavigation.Intent(Vector3.Zero, [portal, longEnd], projection: longProjection);
        var portalTail = NativeCapsuleNavigation.Intent(portal, [longEnd], projection: longProjection);
        if (portalPrefix.Target != portal || portalPrefix.Resume != 1 || portalPrefix.Projection is not null ||
            portalTail.Target != longEnd || portalTail.Projection != longProjection || portalTail.Resume != 1)
            throw new InvalidOperationException("A bounded source slice cut inside its last segment or erased the next source region.");
        foreach (var longPath in new Vector3[][] { [new(0, 0, 10)], [Vector3.Zero, new(0, 0, 10)], [new(0, 0, .1f), new(0, 0, 10)] })
            if (NativeCapsuleNavigation.CorridorPrefix(Vector3.Zero, longPath, 8).Target.DistanceTo(new(0, 0, 8)) > .001f)
                throw new InvalidOperationException("Portal-bounded slicing stalled at an already reached portal or lost its first long edge.");
        var mismatched = false;
        try { _ = NativeCapsuleNavigation.Intent(Vector3.Zero, [Vector3.One], projection: projection); }
        catch (InvalidDataException) { mismatched = true; }
        if (!mismatched) throw new InvalidOperationException("Source arrival accepted another selected endpoint.");
        if (NativeCapsuleNavigation.RefinementSpacing(.32f, .32f, 1) != .16f ||
            NativeCapsuleNavigation.RefinementSpacing(.3f, .32f, .4f) >= .3f * .51f)
            throw new InvalidOperationException("Player refinement duplicated its coarse lattice instead of halving spacing.");
        using var source = JsonDocument.Parse("""
            {"schema":"opennv-owned-cell-navigation/v1","navmeshes":[
              {"formId":"floor","cellFormId":"cell","version":11,
               "verticesGameUnits":[[-3,-3,0],[3,-3,0],[-3,3,0],[3,3,0]],
               "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,1,-1],"flags":0},
                            {"vertexIndices":[1,3,2],"adjacentTriangles":[-1,-1,0],"flags":0}],"externalConnections":[]},
              {"formId":"upper","cellFormId":"cell","version":11,
               "verticesGameUnits":[[-3,-3,1],[3,-3,1],[-3,3,1],[3,3,1]],
               "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,1,-1],"flags":0},
                            {"vertexIndices":[1,3,2],"adjacentTriangles":[-1,-1,0],"flags":0}],"externalConnections":[]},
              {"formId":"island","cellFormId":"cell","version":11,
               "verticesGameUnits":[[4,0,0],[6,0,0],[4,3,0]],
               "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,-1,-1],"flags":0}],"externalConnections":[]}]}
            """);
        var graph = CellNavigationGraph.Load(source.RootElement, new HashSet<string> { "cell" });
        var corridor = graph.FindPath(new(-2, -2, 0), new(2, 2, 0), out var prefixFactory);
        var prefixRegion = prefixFactory(corridor[0], 1, .01f, .6f);
        if (!prefixRegion(new(2, -1, .01f)) || prefixRegion(new(-2, -1, 0)) ||
            prefixRegion(new(2, -1, 1)) || prefixRegion(new(3.1f, 1, 0)) || prefixRegion(new(4.2f, 1, 0)))
            throw new InvalidOperationException("Source prefix lost portal width, directed progress or its actual triangle/floor.");
        var badPrefix = false;
        try { _ = prefixFactory(corridor[0] + Vector3.Right, 1, .01f, .6f); }
        catch (InvalidDataException) { badPrefix = true; }
        if (!badPrefix) throw new InvalidOperationException("Source prefix admitted a mismatched portal identity.");
        _ = graph.FindPath(new(-2, -2, 0), new(-.1f, -.1f, 0), out var cutFactory);
        var cutRegion = cutFactory(new(-1, -1, 0), 0, .01f, .6f);
        if (!cutRegion(new(-.5f, -1.4f, .01f)) || cutRegion(new(-1.1f, -1.1f, 0)) || cutRegion(new(-.5f, -1.4f, 1)))
            throw new InvalidOperationException("First source slice lost its progress plane or admitted another floor.");
        Console.WriteLine("OPENNV_SOURCE_PREFIX_REGION_PASS portalWidth=true nextTriangle=true firstSliceProgress=true wrongFloorRefused=true sourceIdentity=true");
        var requested = new Vector3(2.5f, 2.5f, .2f);
        var sourceSelected = new Vector3(2.5f, 2.5f, 0);
        var region = graph.ArrivalRegion(new(-2, -2, 0), requested, sourceSelected, 2, .01f, .6f, out var sourceFloor);
        if (!region(new(2, 2, .01f)) || region(new(2, 2, 1)) || region(new(3.1f, 1.5f, .01f)) ||
            region(new(1, 1, 0)) || region(new(4.2f, 2, 0)))
            throw new InvalidOperationException("Source arrival changed requested radius, authored floor projection or directed reachable domain.");
        var unreachable = false;
        try { _ = graph.ArrivalRegion(new(-2, -2, 0), requested, new(2.5f, 2.5f, 1), 2, .01f, .6f); }
        catch (InvalidDataException) { unreachable = true; }
        if (!unreachable) throw new InvalidOperationException("Source arrival accepted an unreachable selected floor.");
        var accepted = new Vector3(2, .01f, -2);
        bool NativeRegion(Vector3 point) => sourceFloor(new(point.X, -point.Z, point.Y));
        var joined = NativeCapsuleNavigation.ApproachAfterProjection(accepted, accepted, new(3, 0, -3), 1, NativeRegion);
        if (joined is not { ReferenceApproach: true, ArrivalRadius: 1 } || joined.Corridor.Count != 0 ||
            NativeCapsuleNavigation.ApproachAfterProjection(accepted + Vector3.Right, accepted, new(3, 0, -3), 1, NativeRegion) is not null ||
            NativeCapsuleNavigation.ApproachAfterProjection(accepted + Vector3.Up, accepted, new(3, 0, -3), 1, NativeRegion) is not null ||
            NativeCapsuleNavigation.ApproachAfterProjection(accepted, accepted, new(3, 0, -3), 1, _ => false) is not null)
            throw new InvalidOperationException("Projected approach lost observed endpoint arrival or its source floor authority.");
        var boundaryAccepted = new Vector3(2.5f, 0, -.52f);
        var observedArrival = new Vector3(2.5f, 0, -.4f);
        if (!region(new(2.5f, .52f, 0)) || region(new(2.5f, .4f, 0)) ||
            NativeCapsuleNavigation.ApproachAfterProjection(observedArrival, boundaryAccepted, new(3, 0, -3), 1, NativeRegion) is null)
            throw new InvalidOperationException("Ordinary endpoint tolerance tightened the source sphere before native reference approach.");
        using var slopeSource = JsonDocument.Parse("""
            {"schema":"opennv-owned-cell-navigation/v1","navmeshes":[
              {"formId":"slope","cellFormId":"cell","version":11,
               "verticesGameUnits":[[-3,-3,-3],[3,-3,3],[-3,3,-3],[3,3,3]],
               "triangles":[{"vertexIndices":[0,1,2],"adjacentTriangles":[-1,1,-1],"flags":0},
                            {"vertexIndices":[1,3,2],"adjacentTriangles":[-1,-1,0],"flags":0}],"externalConnections":[]}]}
            """);
        var slope = CellNavigationGraph.Load(slopeSource.RootElement, new HashSet<string> { "cell" });
        var slopeRegion = slope.ArrivalRegion(new(-2, -2, -2), new(1, 1, 1.2f), new(1, 1, 1), 2, .01f, .6f);
        if (!slopeRegion(new(0, 0, .25f)) || slopeRegion(new(0, 0, 1.2f)) || slopeRegion(new(4, 0, 4)))
            throw new InvalidOperationException("Sloped source arrival lost the native support margin or admitted another floor/outside triangle.");
        Console.WriteLine("OPENNV_SOURCE_ARRIVAL_CONTRACT_PASS requestedSelectedIndependent=true intermediatePrefixRetained=true portalThenRegion=true firstLongEdgeRetained=true originalRadius=true reachableFloor=true upperFloorRefused=true outsideNavmRefused=true slopedSupportMargin=true halfSpacing=true");
    }

    private static void CheckProjectionBounds()
    {
        var meshes = Enumerable.Range(0, 128).Select(index =>
        {
            var x = index % 4 * 100f - 200;
            var y = index / 4 % 4 * 100f - 200;
            var z = index < 16 ? -10f : 10f;
            return new
            {
                formId = $"mesh-{index:D3}",
                cellFormId = "cell",
                version = 11,
                verticesGameUnits = new float[][] { [x, y, z], [x + 100, y, z], [x, y + 100, z] },
                triangles = new[] { new { vertexIndices = new[] { 0, 1, 2 }, adjacentTriangles = new[] { -1, -1, -1 }, flags = 0 } },
                externalConnections = Array.Empty<object>()
            };
        }).ToArray();
        CellNavigationGraph Graph(object[] values)
        {
            using var document = JsonDocument.Parse(JsonSerializer.Serialize(new { schema = "opennv-owned-cell-navigation/v1", navmeshes = values }));
            return CellNavigationGraph.Load(document.RootElement, new HashSet<string> { "cell" });
        }
        var graph = Graph(meshes.Cast<object>().Reverse().ToArray());
        var individual = meshes.Select(mesh => (mesh.formId, Graph: Graph([mesh]))).ToArray();
        var random = new Random(1701);
        for (var index = 0; index < 400; index++)
        {
            var extent = index < 200 ? 300f : 200000f;
            var point = new Vector3((random.NextSingle() * 2 - 1) * extent,
                (random.NextSingle() * 2 - 1) * extent, index % 3 == 0 ? 0 : (random.NextSingle() * 2 - 1) * 100);
            var expected = individual.Select(value => (value.formId, Point: value.Graph.FindNearestPoint(point)))
                .OrderBy(value => point.DistanceSquaredTo(value.Point)).ThenBy(value => value.formId, StringComparer.OrdinalIgnoreCase).First().Point;
            if (graph.FindNearestPoint(point) != expected)
                throw new InvalidOperationException("Bounded projection changed exhaustive triangle distance or deterministic floor ties.");
        }
        object Mesh(string formId, float x, float z, uint flags = 0, bool broadBounds = false) => new
        {
            formId,
            cellFormId = "cell",
            version = 11,
            verticesGameUnits = broadBounds
                ? new float[][] { [x - 2, -2, z], [x + 2, -2, z], [x, 2, z], [-100, -100, -100], [100, 100, 100] }
                : new float[][] { [x - 2, -2, z], [x + 2, -2, z], [x, 2, z] },
            triangles = new[] { new { vertexIndices = new[] { 0, 1, 2 }, adjacentTriangles = new[] { -1, -1, -1 }, flags } },
            externalConnections = Array.Empty<object>()
        };
        void Refuses(CellNavigationGraph selected, Vector3 point, string formId)
        {
            try { _ = selected.FindNearestPoint(point); }
            catch (InvalidDataException error) when (error.Message == $"Owned NAVM {formId} has no finite floor projection.") { return; }
            throw new InvalidOperationException("Projection changed the first visited nonfinite/disabled floor failure.");
        }

        // Identical broad-phase bounds and equal true distances must still use
        // case-insensitive FormID order, independent of input mesh order.
        var tied = Graph([Mesh("B-form", 0, -1, broadBounds: true), Mesh("a-form", 0, 1, broadBounds: true)]);
        if (tied.FindNearestPoint(Vector3.Zero) != new Vector3(0, 0, 1))
            throw new InvalidOperationException("Equal bounds/floor distances lost case-insensitive FormID ties.");
        var indexedTied = Graph(new[] { Mesh("B-form", 0, -1, broadBounds: true), Mesh("a-form", 0, 1, broadBounds: true) }
            .Concat(Enumerable.Range(0, 96).Select(index => Mesh($"padding-{index:D3}", 10000 + index * 10, 0))).ToArray());
        if (indexedTied.FindNearestPoint(Vector3.Zero) != new Vector3(0, 0, 1))
            throw new InvalidOperationException("Indexed equal bounds/floor distances lost case-insensitive FormID ties.");
        Refuses(indexedTied, new(float.MaxValue, 0, 0), "a-form");
        var pruned = Graph([Mesh("a-disabled", 100, 0, flags: 8), Mesh("z-floor", 0, 0)]);
        if (pruned.FindNearestPoint(Vector3.Zero) != Vector3.Zero)
            throw new InvalidOperationException("Projection visited a disabled mesh beyond the winning distance bound.");
        Refuses(Graph([Mesh("a-floor", 100, 0), Mesh("z-disabled", 0, 0, flags: 8)]), Vector3.Zero, "z-disabled");
        Refuses(Graph([Mesh("b-disabled", 0, -1, flags: 8), Mesh("a-floor", 0, 1)]), Vector3.Zero, "b-disabled");
        foreach (var point in new Vector3[] { new(float.NaN, 0, 0), new(float.PositiveInfinity, 0, 0),
                     new(float.NegativeInfinity, 0, 0), new(float.MaxValue, 0, 0) })
            Refuses(tied, point, "a-form");

        var pooled = Graph(Enumerable.Range(0, 96).Select(index => Mesh($"pool-{index:D3}", index * 10, 0)).Reverse().ToArray());
        Parallel.For(0, 768, index =>
        {
            var x = index % 96 * 10;
            if (pooled.FindNearestPoint(new(x, .125f, 2)) != new Vector3(x, .125f, 0))
                throw new InvalidOperationException("Concurrent projection corrupted another query's candidate storage.");
        });
        // Exercise pooled cleanup on failure, then reuse the pool for valid
        // queries and measure only warmed ordinary projection on this thread.
        var pooledFailure = Graph(Enumerable.Range(0, 96).Select(index =>
            Mesh($"pool-{index:D3}", index * 10, 0, flags: index == 0 ? 8u : 0u)).ToArray());
        Refuses(pooledFailure, Vector3.Zero, "pool-000");
        long Allocated(CellNavigationGraph measured)
        {
            Vector3 checksum = default;
            for (var index = 0; index < 512; index++) checksum += measured.FindNearestPoint(new(index % 20, .125f, 2));
            var before = GC.GetAllocatedBytesForCurrentThread();
            for (var index = 0; index < 2048; index++) checksum += measured.FindNearestPoint(new(index % 20, .125f, 2));
            var allocated = GC.GetAllocatedBytesForCurrentThread() - before;
            if (!checksum.IsFinite()) throw new InvalidOperationException("Warmed projection produced a nonfinite checksum.");
            return allocated;
        }
        var stackBytes = Allocated(Graph(meshes.Take(32).ToArray()));
        var indexedBytes = Allocated(graph);
        var pooledBytes = Allocated(pooled);
        if (stackBytes != 0 || indexedBytes != 0 || pooledBytes != 0)
            throw new InvalidOperationException($"Warmed projection still allocates: stack={stackBytes}, indexed={indexedBytes}, pooled={pooledBytes} bytes per 2048 queries.");
        Console.WriteLine($"OPENNV_NAVIGATION_PROJECTION_PASS exhaustiveAgreement=400 stackedFloors=true distantQueries=true formIdTies=true " +
            $"equalBounds=true strictPruning=true prunedDisabled=true visitedDisabledRefused=true nonfiniteRefused=true concurrentQueries=768 " +
            $"pooledFailureRefused=true warmedQueries=2048 stackAllocatedBytes={stackBytes} indexedAllocatedBytes={indexedBytes} pooledAllocatedBytes={pooledBytes}");
    }
}
