using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.World.Actors;

public partial class NativeLocomotionAudit
{
    // A capsule touches the corner of a low curb before its root reaches the
    // top. Its downward contact is steep, but the mover still has the flat
    // floor within snap reach. The geometry is an anonymous synthetic box.
    private async Task CheckRoundedLandingContact()
    {
        var scene = new Node3D();
        AddChild(scene);
        LandingBox(scene, new(0, -.5f, 0), new(10, 1, 10));
        var curb = LandingBox(scene, new(-1, .15f, 0), new(2, .3f, 4));
        var body = CorridorBody(scene, CornerPose(.314f));
        var desired = CornerPose(.26f);
        var goal = new Vector3(-.7f, .3f, 0);
        try
        {
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
            var pose = body.GlobalTransform;
            var geometry = scene.GetChildren().OfType<StaticBody3D>().Select(node => (node, node.GlobalTransform)).ToArray();
            var source = new FalloutFormKey("Fixture.esm", 1);
            var probe = new NativeNavigationProbe(null, _ => source);
            _ = NativeCapsuleNavigation.Find(body, pose.Origin, desired, .4f, .32f, _ => true,
                maximumNodes: 1, probe: probe, corridor: [desired]);
            if (probe.FirstReconciledLanding is not { } support || probe.ReconciledLandings == 0 ||
                !support.Capsule.Collided || support.Capsule.Contacts.Count == 0 ||
                support.Capsule.Contacts.Any(contact => contact.Reference != source || contact.Travel != support.Capsule.Travel) ||
                support.Floor.Reference != source ||
                support.Capsule.Contacts.Any(contact => contact.Normal.Dot(Vector3.Up) >= MathF.Cos(body.FloorMaxAngle)) ||
                support.Capsule.Contacts.All(contact => contact.Collider != curb.GetInstanceId()) ||
                support.Floor.Normal.Dot(Vector3.Up) < MathF.Cos(body.FloorMaxAngle) ||
                Math.Abs(support.Floor.Point.Y) > .001f || support.Floor.From.Y - support.Floor.Point.Y > body.FloorSnapLength + body.SafeMargin ||
                body.GlobalTransform != pose)
                throw new InvalidOperationException("The rounded-corner query did not retain its steep capsule contact and actual bounded flat root support.");
            var unavailable = new NativeNavigationProbe(null);
            var residentRefused = false;
            try
            {
                _ = NativeCapsuleNavigation.Find(body, pose.Origin, desired, .4f, .32f, point => point.X >= .3f,
                    maximumNodes: 1, probe: unavailable, corridor: [desired]);
            }
            catch (InvalidOperationException) { residentRefused = true; }
            if (!residentRefused || unavailable.GuideRejection?.Reason != "destination-not-resident" ||
                unavailable.GuideDownwardSweep is not null ||
                unavailable.FirstReconciledLanding is { } admitted && (admitted.Capsule.From + admitted.Capsule.Travel).X < .3f ||
                body.GlobalTransform != pose)
                throw new InvalidOperationException($"A root-supported corner overrode destination residency; refused={residentRefused}. {unavailable.DescribeFailure()}");
            var forward = NativeCapsuleNavigation.Find(body, pose.Origin, goal, .4f, .32f, _ => true,
                corridor: [desired, goal]);
            if (body.GlobalTransform != pose) throw new InvalidOperationException("Rounded-corner planning published its hypothetical pose.");
            await WalkCorridorBody(body, forward, .025f);
            await SettleCorridorBody(body);
            if (!body.IsOnFloor() || body.GlobalPosition.DistanceTo(goal) > .04f)
                throw new InvalidOperationException("The ordinary mover did not execute its root-supported corner ascent.");
            var reversePose = body.GlobalTransform;
            var reverse = NativeCapsuleNavigation.Find(body, reversePose.Origin, pose.Origin, .4f, .32f, _ => true,
                corridor: [desired, pose.Origin]);
            if (body.GlobalTransform != reversePose) throw new InvalidOperationException("Rounded-corner reverse planning moved the controller.");
            await WalkCorridorBody(body, reverse, .025f);
            await SettleCorridorBody(body);
            if (!body.IsOnFloor() || new Vector2(body.GlobalPosition.X - pose.Origin.X, body.GlobalPosition.Z - pose.Origin.Z).Length() > .04f ||
                Math.Abs(body.GlobalPosition.Y - pose.Origin.Y) > .12f ||
                !NativeCharacterStep.TrySupport(body, body.GlobalPosition, .4f, out _) ||
                geometry.Any(value => value.node.GlobalTransform != value.GlobalTransform))
                throw new InvalidOperationException($"The ordinary mover did not return over the unchanged, root-supported corner. " +
                    $"start={pose.Origin} actual={body.GlobalPosition} velocity={body.Velocity} onFloor={body.IsOnFloor()} " +
                    $"supported={NativeCharacterStep.TrySupport(body, body.GlobalPosition, .4f, out _)} " +
                    $"geometryUnchanged={geometry.All(value => value.node.GlobalTransform == value.GlobalTransform)}");
            GD.Print("OPENNV_NATIVE_ROUNDED_LANDING_PASS steepCapsuleContact=true boundedRootFloor=true controllerBothDirections=true unavailableRefused=true noQueryMovement=true geometryUnchanged=true fixture=synthetic parity=unverified");
        }
        finally { scene.Free(); }
    }

    private async Task CheckUnsupportedLandingContact()
    {
        var scene = new Node3D();
        AddChild(scene);
        // Start support ends before the target. Keep the same contacted curb
        // corner, but leave a real gap beneath the destination root.
        LandingBox(scene, new(2.65f, -.5f, 0), new(4.7f, 1, 10));
        LandingBox(scene, new(-1, .15f, 0), new(2, .3f, 4));
        var body = CorridorBody(scene, CornerPose(.314f));
        var desired = CornerPose(.26f);
        try
        {
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
            var pose = body.GlobalTransform;
            if (!NativeCharacterStep.TrySupport(body, pose.Origin, .4f, out _))
                throw new InvalidOperationException("The gap fixture has no actual floor beneath its starting root.");
            var probe = new NativeNavigationProbe(null);
            var refused = false;
            try
            {
                _ = NativeCapsuleNavigation.Find(body, pose.Origin, desired, .4f, .32f, _ => true,
                    maximumNodes: 1, probe: probe, corridor: [desired]);
            }
            catch (InvalidOperationException) { refused = true; }
            // The way may be followed a little short of the edge, but never onto it: whatever refused the last of it is the steep curb with nothing under the root.
            if (!refused || (probe.GuideRejection ?? probe.LastRejection) is not { Reason: "landing-slope", Contact: { From: { } reached, Travel: { } fell } contact } ||
                contact.Normal.Dot(Vector3.Up) >= MathF.Cos(body.FloorMaxAngle) ||
                NativeCharacterStep.TrySupport(body, reached + fell, .4f, out _) || body.GlobalTransform != pose)
                throw new InvalidOperationException($"A rounded edge over a root-floor gap bypassed the mover's real support gate or lost its native contact; refused={refused}. {probe.DescribeFailure()}");
            GD.Print("OPENNV_NATIVE_LANDING_GAP_PASS steepCapsuleContact=true initialRootSupported=true missingDestinationRootRefused=true exactContactRetained=true noQueryMovement=true fixture=synthetic parity=unverified");
        }
        finally { scene.Free(); }
    }

    private async Task CheckWalkableContactGapSupport()
    {
        var scene = new Node3D();
        AddChild(scene);
        var first = LandingBox(scene, new(0, -.5f, -1.125f), new(4, 1, 1.75f));
        var second = LandingBox(scene, new(0, -.5f, 1.125f), new(4, 1, 1.75f));
        var envelope = NativeActorMovementEnvelope.Horizontal(new(0, 0, 0), new(20, 100, 20), 1, .01f)!;
        var body = new CharacterBody3D { Position = new(0, 0, -.5f), FloorSnapLength = .32f, FloorMaxAngle = FloorAngle };
        var shape = new CollisionShape3D();
        envelope.Capsules.Single().Publish(shape, 1);
        body.AddChild(shape);
        scene.AddChild(body);
        try
        {
            await SettleCorridorBody(body);
            var pose = body.GlobalTransform;
            var goal = new Vector3(0, pose.Origin.Y, 0);
            var geometry = new[] { first.GlobalTransform, second.GlobalTransform };
            var probe = new NativeNavigationProbe(null);
            using (var edge = new NativeCapsuleNavigation.EdgeQuery(body, .4f, .32f, _ => true, probe))
            {
                if (!edge.TrySingleEdge(pose.Origin, goal, pose.Basis, out var landing) ||
                    probe.LastDownwardSweep is not { Collided: true, Contacts.Count: > 0 } contacts ||
                    !contacts.Contacts.Any(contact => contact.Normal.Dot(Vector3.Up) >= MathF.Cos(body.FloorMaxAngle)) ||
                    NativeCharacterStep.TrySupport(body, landing, .4f, out _) || body.GlobalTransform != pose)
                    throw new InvalidOperationException("Complete horizontal capsule support was replaced by a center ray or moved the query body. " + probe.DescribeFailure());
                var unsupported = new Vector3(0, pose.Origin.Y, 5);
                if (edge.TrySingleEdge(unsupported, unsupported + Vector3.Back * .1f, pose.Basis, out _))
                    throw new InvalidOperationException("Removing the redundant root ray admitted a capsule with no downward contact.");
            }
            using (var edge = new NativeCapsuleNavigation.EdgeQuery(body, .4f, .32f, point => point.Z < -.1f))
                if (edge.TrySingleEdge(pose.Origin, goal, pose.Basis, out _) || edge.RejectionReason != "destination-not-resident")
                    throw new InvalidOperationException("Capsule contact bypassed actual destination residency.");
            await WalkCorridorBody(body, new[] { goal }, .025f);
            await SettleCorridorBody(body);
            if (!body.IsOnFloor() || new Vector2(body.GlobalPosition.X - goal.X, body.GlobalPosition.Z - goal.Z).Length() > .04f ||
                NativeCharacterStep.TrySupport(body, body.GlobalPosition, .4f, out _) ||
                first.GlobalTransform != geometry[0] || second.GlobalTransform != geometry[1])
                throw new InvalidOperationException("The ordinary controller did not retain its complete capsule support across the root-center gap.");
            await WalkCorridorBody(body, new[] { pose.Origin }, .025f);
            await SettleCorridorBody(body);
            if (!body.IsOnFloor() || new Vector2(body.GlobalPosition.X - pose.Origin.X, body.GlobalPosition.Z - pose.Origin.Z).Length() > .04f)
                throw new InvalidOperationException("The ordinary capsule controller did not return over the unchanged support geometry.");
            GD.Print("OPENNV_NATIVE_CAPSULE_GAP_SUPPORT_PASS walkableManifold=true centerRayMissing=true controllerBothDirections=true noContactRefused=true unavailableRefused=true noQueryMovement=true geometryUnchanged=true fixture=synthetic parity=unverified");
        }
        finally { scene.Free(); }
    }

    /// <summary>Somebody caught between two curbs, with their feet on both sides of a slot, steps out though nothing lies under their middle.</summary>
    private async Task CheckWayOutOfAWedge()
    {
        var scene = new Node3D();
        AddChild(scene);
        foreach (var side in new[] { -1, 1 })
        {
            LandingBox(scene, new(0, -.5f, side * 2.1f), new(40, 1, 4));
            LandingBox(scene, new(0, .15f, side * 2.3195f), new(40, .3f, 4));
        }
        var body = CorridorBody(scene, new(0, .1f, 0));
        try
        {
            await SettleCorridorBody(body);
            var pose = body.GlobalTransform;
            if (!body.IsOnFloor() || NativeCharacterStep.TrySupport(body, pose.Origin, .4f, out _))
                throw new InvalidOperationException("The wedge fixture does not stand across its slot.");
            var target = new Vector3(0, .3f, -2);
            using (var edge = new NativeCapsuleNavigation.EdgeQuery(body, .4f, .3f, _ => true))
                if (!edge.TrySingleEdge(pose.Origin, pose.Origin + Vector3.Forward * .3f, pose.Basis, out _))
                    throw new InvalidOperationException($"The first step out of the wedge at {pose.Origin} was refused: {edge.RejectionReason} {edge.RejectedContact}.");
            var path = NativeCapsuleNavigation.Find(body, pose.Origin, target, .4f, .3f, _ => true);
            if (body.GlobalTransform != pose) throw new InvalidOperationException("Looking for a way out of the wedge moved the body.");
            await WalkCorridorBody(body, path, .05f);
            await SettleCorridorBody(body);
            if (!body.IsOnFloor() || body.GlobalPosition.DistanceTo(target) > .15f)
                throw new InvalidOperationException($"The way out of the wedge could not be walked: {body.GlobalPosition}.");
            GD.Print("OPENNV_NATIVE_WEDGE_PASS feetHold=true nothingUnderTheMiddle=true stepsOut=true walked=true fixture=synthetic");
        }
        finally { scene.Free(); }
    }

    private static Vector3 CornerPose(float x)
    {
        const float radius = .32f;
        var marginRadius = radius + .004f;
        return new(x, .3f + MathF.Sqrt(marginRadius * marginRadius - x * x) - radius, 0);
    }

    private static StaticBody3D LandingBox(Node3D scene, Vector3 position, Vector3 size)
    {
        var box = new StaticBody3D { Position = position };
        box.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size } });
        scene.AddChild(box);
        return box;
    }
}
