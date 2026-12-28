using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeLocomotionAudit : Node3D
{
    private float FloorAngle => Mathf.DegToRad(RuntimeConfiguration.Load().Player.MaximumWalkableSlopeDegrees);
    public override async void _Ready()
    {
        try
        {
            GD.Print($"OPENNV_NATIVE_NAVIGATION_OWNER_BUILD ownerBuild={typeof(NativeCapsuleNavigation).Module.ModuleVersionId} " +
                "fixture=selected-by-arguments gameplay=separate parity=unverified");
            var arguments = OS.GetCmdlineUserArgs();
            if (arguments is ["--owned-hex", var root, var campaign])
            {
                await CheckOwnedHex(root, campaign);
                GetTree().Quit();
                return;
            }
            if (arguments is ["--airborne-contact"])
            {
                await CheckAirborneContact();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--descent"])
            {
                await CheckDescent();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--extended-detour"])
            {
                await CheckExtendedDetour();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--partial-floor"])
            {
                await CheckNavigation();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--step-query-resources"])
            {
                await CheckReusableStepQueries();
                GetTree().Quit();
                return;
            }
            if (arguments.FirstOrDefault() == "--owned-wander")
            {
                NativeOwnedWanderAudit.Run(arguments.Skip(1).ToArray());
                GetTree().Quit();
                return;
            }
            if (arguments is ["--navigation-contracts"])
            {
                NativeNavigationContracts.Run();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--navigation-scheduling"])
            {
                await CheckNavigationScheduling();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--route-motion"])
            {
                await CheckRouteAccumulation();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--player-arrival-regions"])
            {
                NativeNavigationContracts.Run();
                await CheckPlayerHalfSpacingRefinement();
                await CheckNativeSourceArrivalRegion();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--terminal-arrival-regions"])
            {
                NativeNavigationContracts.Run();
                await CheckNativeTerminalArrivalRegion();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--prefix-arrival-regions"])
            {
                NativeNavigationContracts.Run();
                await CheckNativePrefixArrivalRegion();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--route-smoothing"])
            {
                await CheckRouteSmoothing();
                GetTree().Quit();
                return;
            }
            if (arguments.FirstOrDefault() == "--owned-contact")
            {
                await NativeOwnedContactAudit.Run(this, arguments.Skip(1).ToArray());
                GetTree().Quit();
                return;
            }
            if (arguments.FirstOrDefault() is "--owned-step-query" or "--owned-step" or "--owned-route" or "--owned-floor-query" or "--owned-actor-route")
            {
                await NativeOwnedNavigationAudit.Run(this, arguments);
                GetTree().Quit();
                return;
            }
            if (arguments.FirstOrDefault() == "--route-door-contact")
            {
                await CheckRouteDoorContact();
                await CheckSupportedDescentRefinement();
                await CheckNarrowPassageRefinement();
                await CheckOpenDoorFrameCorridor();
                await CheckSupportedStepHeadroom();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--source-corridor"])
            {
                NativeNavigationContracts.Run();
                await CheckOpenDoorFrameCorridor();
                await CheckSupportedStepHeadroom();
                GetTree().Quit();
                return;
            }
            if (arguments is ["--landing-contact"])
            {
                NativeNavigationContracts.Run();
                await CheckRoundedLandingContact();
                await CheckUnsupportedLandingContact();
                await CheckWalkableContactGapSupport();
                await CheckWayOutOfAWedge();
                GetTree().Quit();
                return;
            }
            NativeNavigationContracts.Run();
            await CheckReusableStepQueries();
            await CheckNavigationScheduling();
            await CheckRouteAccumulation();
            await CheckRouteSmoothing();
            await CheckNavigation();
            await CheckNavigation(lowCeiling: true);
            await CheckRouteDoorContact();
            await CheckSupportedDescentRefinement();
            await CheckNarrowPassageRefinement();
            await CheckPlayerHalfSpacingRefinement();
            await CheckNativeSourceArrivalRegion();
            await CheckNativeTerminalArrivalRegion();
            await CheckNativePrefixArrivalRegion();
            await CheckOpenDoorFrameCorridor();
            await CheckSupportedStepHeadroom();
            await CheckRoundedLandingContact();
            await CheckUnsupportedLandingContact();
            await CheckWalkableContactGapSupport();
            await CheckWayOutOfAWedge();
            await CheckDescent();
            await Check(.2f, false, true, standardHumanoid: true);
            await Check(.7f, false, false, standardHumanoid: true);
            await Check(.3f, false, true);
            await Check(2, false, false);
            await Check(.3f, true, false);
            await Check(.3f, false, true, .38f, 2.3f, .015f);
            await Check(.3f, true, false, .38f, 2.3f, .015f);
            await CheckSlope(46, true);
            await CheckSlope(46, true, .2f);
            await CheckSlope(60, false);
            GD.Print("OPENNV_NATIVE_LOCOMOTION_PASS curb=true tallWall=true lowCeiling=true airborne=true slopeAscentDescent=true steepSlopeRefused=true sourceStepHeightAndCameraParity=unverified");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
    }

    private async Task CheckNavigation(bool lowCeiling = false)
    {
        Vector3[] prior = [new(0, 0, 2), new(0, -1, 4)];
        if (!OpenNV.Runtime.RuntimeCoordinator.NativeBotOnPartialPath(new(0, -.5f, 3), Vector3.Zero, prior) ||
            OpenNV.Runtime.RuntimeCoordinator.NativeBotOnPartialPath(new(0, 2, 3), Vector3.Zero, prior) ||
            OpenNV.Runtime.RuntimeCoordinator.NativeBotOnPartialPath(new(.7f, 0, 1), Vector3.Zero, prior) ||
            OpenNV.Runtime.RuntimeCoordinator.NativeBotOnPartialPath(new(0, 0, .1f), Vector3.Zero, prior) ||
            !OpenNV.Runtime.RuntimeCoordinator.NativeBotOnPartialPath(new(0, 0, .1f), Vector3.Zero, prior, allowStart: true) ||
            OpenNV.Runtime.RuntimeCoordinator.NativeBotOnPartialPath(new(0, 2, .1f), Vector3.Zero, prior, allowStart: true))
            throw new InvalidOperationException("Partial-route continuation lost its observed path, floor or movement boundary.");
        if (OpenNV.Runtime.RuntimeCoordinator.NativeBotPartialFloorEligible(Vector3.Zero, new(5, 0, 0), new(2, -4, 0)) ||
            !OpenNV.Runtime.RuntimeCoordinator.NativeBotPartialFloorEligible(Vector3.Zero, new(5, -4, 0), new(2, -2, 0)) ||
            OpenNV.Runtime.RuntimeCoordinator.NativeBotPartialFloorEligible(Vector3.Zero, new(5, -4, 0), new(2, 1, 0)) ||
            !OpenNV.Runtime.RuntimeCoordinator.NativeBotPartialFloorEligible(Vector3.Zero, new(5, 0, 0), new(1, -.5f, 0)) ||
            OpenNV.Runtime.RuntimeCoordinator.NativeBotPartialFloorEligible(Vector3.Zero, new(5, 0, 0), new(2, -1, 0)))
            throw new InvalidOperationException("Partial-route floor selection lost wrong-floor refusal or genuine descending progress.");
        var scene = new Node3D();
        AddChild(scene);
        void Box(Vector3 position, Vector3 size)
        {
            var box = new StaticBody3D { Position = position };
            box.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size } });
            scene.AddChild(box);
        }
        Box(new(0, -.5f, -2), new(16, 1, 16));
        if (lowCeiling) Box(new(0, 2.5f, -2), new(16, 1, 16));
        else Box(new(0, 1, -2), new(4, 2, 2));
        var body = new CharacterBody3D { FloorSnapLength = .32f, FloorMaxAngle = FloorAngle, Position = new(0, .1f, 1) };
        body.AddChild(new CollisionShape3D { Position = new(0, .9f, 0), Shape = new CapsuleShape3D { Height = 1.8f, Radius = .32f } });
        scene.AddChild(body);
        try
        {
            for (var frame = 0; frame < 15; frame++)
            {
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                body.Velocity = Vector3.Down;
                body.MoveAndSlide();
            }
            var initial = body.GlobalTransform;
            using var placement = new NativeCapsulePlacementQuery(body);
            if (!placement.CanStand(body.GlobalPosition) || !lowCeiling && placement.CanStand(new(0, 0, -2)))
                throw new InvalidOperationException("Source waypoint clearance lost the floor or accepted the wall's occupied capsule.");
            if (!lowCeiling)
            {
                scene.ProcessMode = ProcessModeEnum.Disabled;
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                using (var removed = new NativeCapsulePlacementQuery(body))
                    if (removed.CanStand(body.GlobalPosition)) throw new InvalidOperationException("Disabled destination retained default collision unexpectedly.");
                var bodies = scene.FindChildren("*", "", true, false).OfType<CollisionObject3D>().ToArray();
                foreach (var collider in bodies) collider.DisableMode = CollisionObject3D.DisableModeEnum.KeepActive;
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                using (var staged = new NativeCapsulePlacementQuery(body))
                    if (!staged.CanStand(body.GlobalPosition) || staged.CanStand(new(0, 0, -2)))
                        throw new InvalidOperationException("Staged destination lost its floor or wall while gameplay was disabled.");
                scene.ProcessMode = ProcessModeEnum.Inherit;
                foreach (var collider in bodies) collider.DisableMode = CollisionObject3D.DisableModeEnum.Remove;
                GD.Print("OPENNV_STAGED_COLLISION_PASS gameplayDisabled=true floor=true wallRefused=true");
                var target = new Vector3(0, 0, -2);
                var region = NativeCapsuleNavigation.FindRefined(body, body.GlobalPosition, target, .4f, .32f, .16f,
                    _ => true, targetRadius: 1.6f).Path;
                using var regionPlacement = new NativeCapsulePlacementQuery(body);
                if (body.GlobalTransform != initial || region[^1].DistanceTo(target) > 1.6f ||
                    !regionPlacement.CanStand(region[^1]) || regionPlacement.CanStand(target))
                    throw new InvalidOperationException("Approach radius moved the query body or entered the target's collision.");
                foreach (var unreachable in new[] { (target, 1f), (target - Vector3.Up * 4, 1.6f) })
                {
                    var rangeRefused = false;
                    try
                    {
                        _ = NativeCapsuleNavigation.FindRefined(body, body.GlobalPosition, unreachable.Item1, .4f, .32f, .16f,
                            _ => true, 200, targetRadius: unreachable.Item2);
                    }
                    catch (InvalidOperationException) { rangeRefused = true; }
                    if (!rangeRefused) throw new InvalidOperationException("Approach radius admitted an occupied or different-floor destination.");
                }
                GD.Print("OPENNV_NATIVE_APPROACH_REGION_PASS targetCollision=true supportedEndpoint=true queryBodyUnmoved=true insufficientRangeRefused=true differentFloorRefused=true");
                foreach (var direct in new[]
                {
                    (Goal: new Vector3(3, 0, 1), Resident: true, Accepted: true),
                    (Goal: new Vector3(0, 0, -5), Resident: true, Accepted: false),
                    (Goal: new Vector3(3, 0, 1), Resident: false, Accepted: false)
                })
                {
                    IReadOnlyList<Vector3>? approach = null;
                    try
                    {
                        foreach (var result in NativeCapsuleNavigation.Search(body, body.GlobalPosition, direct.Goal, .4f, .64f,
                            _ => direct.Resident, targetRadius: .6f, corridor: [direct.Goal], directOnly: true))
                            if (result is not null)
                            {
                                approach = result;
                                break;
                            }
                    }
                    catch (InvalidOperationException) { }
                    if ((approach is not null) != direct.Accepted || body.GlobalTransform != initial ||
                        approach is not null && approach[^1].DistanceTo(direct.Goal) > .6f)
                        throw new InvalidOperationException("Direct approach bypassed native collision/residency or failed its supported target radius.");
                }
                var partial = false;
                IReadOnlyList<Vector3>? frontier = null;
                foreach (var result in NativeCapsuleNavigation.Search(body, body.GlobalPosition, target, .4f, .32f,
                    _ => true, 200, partialResult: () => partial = true))
                    if (result is not null)
                    {
                        frontier = result;
                        break;
                    }
                if (!partial || frontier is null || frontier.Count == 0 || !regionPlacement.CanStand(frontier[^1]) ||
                    frontier[^1].DistanceTo(target) >= body.GlobalPosition.DistanceTo(target) - 1 ||
                    regionPlacement.CanStand(target) || body.GlobalTransform != initial)
                    throw new InvalidOperationException("Partial native search invented target arrival or lost supported progress.");
                var acceptedForbiddenFloor = false;
                try
                {
                    foreach (var _ in NativeCapsuleNavigation.Search(body, body.GlobalPosition, target, .4f, .32f,
                        _ => true, 200, partialResult: () => acceptedForbiddenFloor = true, partialCandidate: _ => false)) { }
                }
                catch (InvalidOperationException) { }
                if (acceptedForbiddenFloor) throw new InvalidOperationException("Partial search admitted a refused floor.");
                GD.Print("OPENNV_NATIVE_PARTIAL_ROUTE_PASS supportedProgress=true occupiedTargetNotReached=true queryBodyUnmoved=true");
            }
            var path = NativeCapsuleNavigation.Find(body, body.GlobalPosition, new(0, 0, -5), .4f, .64f, _ => true);
            if (body.GlobalTransform != initial || !lowCeiling && !path.Any(point => Math.Abs(point.X) > 2.3f))
                throw new InvalidOperationException("Navigation moved the query body or cut through the capsule obstruction.");
            foreach (var waypoint in path)
            {
                var arrived = false;
                var segment = waypoint - body.GlobalPosition;
                segment.Y = 0;
                // A checked straight corridor can now be one long segment.
                // Bound execution by its physical distance and speed instead
                // of assuming every waypoint is a nearby lattice neighbour.
                var maximumFrames = checked((int)Math.Ceiling(segment.Length() / (3 * GetPhysicsProcessDeltaTime())) + 60);
                for (var frame = 0; frame < maximumFrames; frame++)
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                    var delta = waypoint - body.GlobalPosition;
                    delta.Y = 0;
                    if (delta.Length() < .12f)
                    {
                        arrived = true;
                        break;
                    }
                    body.Velocity = delta.Normalized() * 3 + Vector3.Down;
                    body.MoveAndSlide();
                }
                if (!arrived) throw new InvalidOperationException("Actual capsule movement could not execute the refined route.");
            }
            var refused = false;
            try { _ = NativeCapsuleNavigation.Find(body, body.GlobalPosition, new(0, -4, -5), .4f, .64f, _ => true, 200); }
            catch (InvalidOperationException) { refused = true; }
            if (!refused) throw new InvalidOperationException("Navigation joined a different floor at the same X/Z.");
            refused = false;
            try { _ = NativeCapsuleNavigation.Find(body, body.GlobalPosition, new(3, 0, -5), .4f, .64f, _ => false, 100); }
            catch (InvalidOperationException) { refused = true; }
            if (!refused) throw new InvalidOperationException("Navigation accepted unloaded collision.");
            GD.Print($"OPENNV_NATIVE_CAPSULE_ROUTE_PASS waypoints={path.Count} lowCeiling={lowCeiling} ordinaryPhysicsArrival=true bodyNotWarped=true stackedFloorRefused=true unloadedRefused=true");
        }
        finally
        {
            scene.QueueFree();
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
        }
    }

    private async Task Check(float height, bool ceiling, bool shouldClimb,
        float radius = .32f, float bodyHeight = 1.8f, float stride = .06f, bool standardHumanoid = false)
    {
        var scene = new Node3D();
        AddChild(scene);
        void Box(Vector3 position, Vector3 size)
        {
            var box = new StaticBody3D { Position = position };
            box.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size } });
            scene.AddChild(box);
        }
        Box(new(0, -.5f, -3), new(10, 1, 20));
        Box(new(0, height / 2, -5), new(4, height, 8));
        if (ceiling) Box(new(0, bodyHeight + .7f, -3), new(10, 1, 20));
        var body = new CharacterBody3D { FloorSnapLength = radius, FloorMaxAngle = FloorAngle, Position = new(0, .1f, 0) };
        if (standardHumanoid)
        {
            var envelope = new CollisionShape3D();
            new NativeHumanoidMovementEnvelope(.0142875f).Publish(envelope, 1);
            body.AddChild(envelope);
        }
        else
            body.AddChild(new CollisionShape3D { Position = new(0, bodyHeight / 2, 0), Shape = new CapsuleShape3D { Height = bodyHeight, Radius = radius } });
        scene.AddChild(body);
        using var stepQueries = new NativeCharacterStep.QueryResources(body);
        try
        {
            if (NativeCharacterStep.TryStep(body, new(0, 0, -.06f), .4f, out _, stepQueries)) throw new InvalidOperationException("Airborne controller climbed a step.");
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
            body.Position = new(0, 1, -.7f);
            if (NativeCharacterStep.TryStep(body, new(0, 0, -.06f), .4f, out _, stepQueries))
                throw new InvalidOperationException("Unsupported descending capsule climbed a step.");
            body.Position = new(0, .1f, 0);
            var steps = 0;
            for (var frame = 0; frame < (int)Math.Ceiling(5.4f / stride); frame++)
            {
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                body.Velocity = new(0, -.2f, -stride * 60);
                if (NativeCharacterStep.TryStep(body, new(0, 0, -stride), .4f, out _, stepQueries))
                {
                    ++steps;
                    body.Velocity = Vector3.Down * .01f;
                }
                body.MoveAndSlide();
            }
            GD.Print($"OPENNV_NATIVE_LOCOMOTION_CASE height={height} ceiling={ceiling} radius={radius} bodyHeight={bodyHeight} stride={stride} standardHumanoid={standardHumanoid} steps={steps} position={body.Position}");
            if (shouldClimb ? steps == 0 || body.Position.Z > -3 || body.Position.Y < height - .02f : steps != 0 || body.Position.Z < -.9f)
                throw new InvalidOperationException("Capsule step/obstruction traversal differs from the synthetic collision scene.");
        }
        finally
        {
            scene.QueueFree();
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
        }
    }

    private async Task CheckSlope(float degrees, bool shouldClimb, float lip = 0)
    {
        var scene = new Node3D();
        AddChild(scene);
        var height = lip + 3 * MathF.Tan(Mathf.DegToRad(degrees));
        void Box(Vector3 position, Vector3 size)
        {
            var box = new StaticBody3D { Position = position };
            box.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size } });
            scene.AddChild(box);
        }
        Box(new(0, -.5f, -3), new(10, 1, 16));
        Box(new(0, height - .25f, -6), new(4, .5f, 4));
        var ramp = new StaticBody3D();
        var a = new Vector3(-2, lip, -1);
        var b = new Vector3(2, lip, -1);
        var c = new Vector3(-2, height, -4);
        var d = new Vector3(2, height, -4);
        ramp.AddChild(new CollisionShape3D
        {
            Shape = new ConcavePolygonShape3D { Data = [a, b, c, c, b, d], BackfaceCollision = true }
        });
        scene.AddChild(ramp);
        var body = new CharacterBody3D { FloorSnapLength = .32f, FloorMaxAngle = FloorAngle, Position = new(0, .05f, 0) };
        body.AddChild(new CollisionShape3D { Position = new(0, .9f, 0), Shape = new CapsuleShape3D { Height = 1.8f, Radius = .32f } });
        scene.AddChild(body);
        try
        {
            for (var frame = 0; frame < 300 && body.Position.Z > -4.7f; frame++)
            {
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                body.Velocity = new(0, -.2f, -3);
                if (NativeCharacterStep.TryStep(body, new(0, 0, -.05f), .4f)) body.Velocity = Vector3.Down * .01f;
                body.MoveAndSlide();
            }
            var top = body.Position;
            if (shouldClimb ? top.Z > -4.7f || Math.Abs(top.Y - height) > .05f : top.Z < -1.5f || top.Y > .5f)
                throw new InvalidOperationException($"Slope classification failed: angle={degrees} position={top}.");
            if (shouldClimb)
            {
                for (var frame = 0; frame < 300 && body.Position.Z < .5f; frame++)
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                    body.Velocity = new(0, -.2f, 3);
                    body.MoveAndSlide();
                }
                // The raised landing ends in a small drop. Let gravity settle
                // the capsule before checking the destination's floor support.
                var gravity = RuntimeConfiguration.Load().Simulation.GravityMetersPerSecondSquared;
                for (var frame = 0; frame < 30 && !body.IsOnFloor(); frame++)
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                    body.Velocity = new(0, body.Velocity.Y - gravity / 60, 0);
                    body.MoveAndSlide();
                }
                if (body.Position.Z < .5f || Math.Abs(body.Position.Y) > .05f || !body.IsOnFloor())
                    throw new InvalidOperationException($"Walkable slope descent lost support: {body.Position}.");
            }
            GD.Print($"OPENNV_NATIVE_SLOPE_PASS degrees={degrees} lip={lip} climbed={shouldClimb} top={top} end={body.Position}");
        }
        finally
        {
            scene.QueueFree();
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
        }
    }
}
