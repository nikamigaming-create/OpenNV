using Godot;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Actors;

/// <summary>Holds the tracked arms to what a person's can do, wherever the controllers go.</summary>
internal static class NativeXrJointCheck
{
    // Read from the finished skeleton, not from what the solver says of itself.
    private static (float Wrist, Vector3 Shoulder, Vector3 Elbow, Vector3 Hand, float Twist) Seen(RuntimeNativePlayerActor actor, NativeXrArm arm)
    {
        var node = actor.Skeleton.Node;
        var name = arm.Left ? "Bip01 L " : "Bip01 R ";
        Transform3D At(string bone) => node.GlobalTransform * node.GetBoneGlobalPose(actor.Skeleton.BoneIndex(name + bone));
        var shoulder = At("UpperArm").Origin;
        var elbow = At("Forearm").Origin;
        var hand = At("Hand");
        var grip = arm.GripFromHand(hand).Basis.Orthonormalized();
        var helper = At("ForeTwist").Basis.Orthonormalized();
        var fore = At("Forearm").Basis.Orthonormalized();
        var rest = (node.GetBoneGlobalRest(actor.Skeleton.BoneIndex(name + "Forearm")).Basis.Orthonormalized().Inverse() * node.GetBoneGlobalRest(actor.Skeleton.BoneIndex(name + "ForeTwist")).Basis.Orthonormalized());
        return (Mathf.RadToDeg((hand.Origin - elbow).AngleTo(-grip.Y)), shoulder, elbow, hand.Origin, Mathf.RadToDeg((fore * rest).GetRotationQuaternion().AngleTo(helper.GetRotationQuaternion())));
    }

    // A hand by where its fingers run and its palm faces.
    private static Basis Grip(bool left, Vector3 fingers, Vector3 palm)
    {
        fingers = fingers.Normalized();
        palm = palm.Slide(fingers).Normalized();
        var x = palm * (left ? 1 : -1);
        return new(x, -fingers, x.Cross(-fingers));
    }

    internal static void Run(RuntimeNativePlayerActor actor)
    {
        var head = new Transform3D(Basis.Identity, new(0, 1.68f, 0));
        var arms = new[] { actor.XrLeftArm, actor.XrRightArm };
        var worst = (Wrist: 0f, Refused: 0f, Off: 0f, Speed: 0f, Up: 0f, Bone: 0f);
        void Pose(Transform3D left, Transform3D right, double delta) => actor.PoseTrackedArms(delta, head, left, right, true, true, 0, 0, 0, 0, false, false, false);
        Transform3D Mirror(Vector3 at, Vector3 fingers, Vector3 palm, bool left)
        {
            Vector3 M(Vector3 v) => left ? v : new(-v.X, v.Y, v.Z);
            return new(Grip(left, M(fingers), M(palm)), M(at));
        }
        void Require(bool good, string why)
        {
            if (!good) throw new InvalidOperationException("Arm: " + why);
        }
        // Written for the left arm; the right one mirrors it. What people do every day has to be given as asked.
        foreach (var (what, at, fingers, palm, most) in new (string, Vector3, Vector3, Vector3, float)[]
        {
            ("holding a cup", new(-.2f, 1.15f, -.38f), Vector3.Forward, Vector3.Right, 2), ("palm down on a table", new(-.2f, 1.1f, -.38f), Vector3.Forward, Vector3.Down, 6),
            ("palm up for change", new(-.2f, 1.1f, -.38f), Vector3.Forward, Vector3.Up, 12), ("reaching ahead", new(-.15f, 1.4f, -.6f), Vector3.Forward, Vector3.Right, 2),
            ("hand by the side", new(-.3f, .85f, 0), Vector3.Down, Vector3.Right, 8), ("hand to the chest", new(-.02f, 1.25f, -.25f), Vector3.Right + Vector3.Forward * .3f, Vector3.Back, 14),
            ("hand raised", new(-.35f, 1.6f, -.3f), Vector3.Up, Vector3.Forward, 14),
        })
        {
            foreach (var arm in arms) arm.ResetTracking();
            Pose(Mirror(at, fingers, palm, true), Mirror(at, fingers, palm, false), 0);
            foreach (var arm in arms)
            {
                var seen = Seen(actor, arm);
                GD.Print(FormattableString.Invariant($"OPENNV_XR_JOINT {(arm.Left ? "left" : "right")} {what}: twist={arm.Joints.Twist:0} flex={arm.Joints.Flex:0} lean={arm.Joints.Lean:0} refused={arm.Joints.Refused:0} elbowOut={(arm.Left ? seen.Shoulder.X - seen.Elbow.X : seen.Elbow.X - seen.Shoulder.X):0.00} elbowDown={seen.Shoulder.Y - seen.Elbow.Y:0.00}"));
                Require(arm.Joints.Refused <= most, $"{what} was refused by {arm.Joints.Refused:0} degrees.");
            }
        }
        // Anywhere, turned any way at all, many of them impossible.
        var chance = new Random(4711);
        var length = new float[2][];
        Vector3 Any()
        {
            var v = new Vector3(chance.NextSingle() * 2 - 1, chance.NextSingle() * 2 - 1, chance.NextSingle() * 2 - 1);
            return v.LengthSquared() < .01f ? Vector3.Up : v.Normalized();
        }
        for (var trial = 0; trial < 4000; trial++)
        {
            Transform3D Place(bool left)
            {
                var fingers = Any();
                return new(Grip(left, fingers, Any() + fingers.Cross(Vector3.Up) * .01f), new((left ? -.2f : .2f) + (chance.NextSingle() - .5f) * .9f, .75f + chance.NextSingle() * 1.2f, .15f - chance.NextSingle() * .75f));
            }
            var left = Place(true);
            var right = Place(false);
            foreach (var arm in arms) arm.ResetTracking();
            Pose(left, right, 0);
            for (var side = 0; side < 2; side++)
            {
                var arm = arms[side];
                var seen = Seen(actor, arm);
                var bones = new[] { seen.Shoulder.DistanceTo(seen.Elbow), seen.Elbow.DistanceTo(seen.Hand) };
                length[side] ??= bones;
                Require(seen.Shoulder.IsFinite() && seen.Elbow.IsFinite() && seen.Hand.IsFinite(), "it came apart.");
                worst.Bone = Math.Max(worst.Bone, Math.Max(MathF.Abs(bones[0] - length[side][0]), MathF.Abs(bones[1] - length[side][1])));
                worst.Wrist = Math.Max(worst.Wrist, seen.Wrist);
                worst.Refused = Math.Max(worst.Refused, arm.Joints.Refused);
                worst.Up = Math.Max(worst.Up, seen.Elbow.Y - seen.Shoulder.Y);
                Require(MathF.Abs(arm.Joints.Twist) <= NativeXrArm.MostTwist + .1f && seen.Wrist <= NativeXrArm.MostFlex + 1, $"a joint went past its end: twist {arm.Joints.Twist:0}, wrist {seen.Wrist:0}.");
            }
        }
        Require(worst.Bone < .002f, $"a bone changed its length by {worst.Bone * 1000:0.0} mm.");
        // Moving smoothly, nothing may jump: the elbow has to keep a person's pace too.
        foreach (var arm in arms) arm.ResetTracking();
        Vector3[]? was = null;
        var when = "";
        const double Frame = 1.0 / 90;
        for (var frame = 0; frame < 2700; frame++)
        {
            var t = frame / 90f;
            Transform3D Swing(bool left)
            {
                var at = new Vector3(-.26f + .18f * MathF.Sin(t * 1.3f), 1.2f + .3f * MathF.Sin(t * .9f + 1), -.35f + .2f * MathF.Sin(t * 1.1f + 2));
                var fingers = new Vector3(.6f * MathF.Sin(t * .7f), .7f * MathF.Sin(t * .83f + .5f), -1);
                return Mirror(at, fingers, new Vector3(MathF.Cos(1.5f * MathF.Sin(t * .6f)), -MathF.Sin(1.5f * MathF.Sin(t * .6f)), 0), left);
            }
            Pose(Swing(true), Swing(false), Frame);
            var elbows = arms.Select(arm => Seen(actor, arm).Elbow).ToArray();
            if (was is not null && frame > 45) for (var side = 0; side < 2; side++) if (elbows[side].DistanceTo(was[side]) / (float)Frame is var speed && speed > worst.Speed)
            {
                worst.Speed = speed;
                when = $"{t:0.00}s {(side == 0 ? "left" : "right")} from {was[side]} to {elbows[side]} hand {Swing(side == 0).Origin}";
            }
            was = elbows;
        }
        // A controller rolled right round and round: the hand stops at its end and comes back, and never flips over.
        foreach (var arm in arms) arm.ResetTracking();
        Basis[]? held = null;
        var turned = 0f;
        for (var frame = 0; frame < 720; frame++)
        {
            var roll = frame * MathF.Tau / 180;
            Transform3D Rolled(bool left) => Mirror(new(-.22f, 1.2f, -.4f), Vector3.Forward, new(MathF.Cos(roll), MathF.Sin(roll), 0), left);
            Pose(Rolled(true), Rolled(false), Frame);
            var hands = arms.Select(arm => (actor.Skeleton.Node.GetBoneGlobalPose(actor.Skeleton.BoneIndex(arm.Left ? "Bip01 L Hand" : "Bip01 R Hand")).Basis.Orthonormalized())).ToArray();
            if (held is not null) for (var side = 0; side < 2; side++) turned = Math.Max(turned, Mathf.RadToDeg(hands[side].GetRotationQuaternion().AngleTo(held[side].GetRotationQuaternion())) / (float)Frame);
            held = hands;
        }
        Require(turned < 1500, $"a hand flipped over at {turned:0} degrees a second.");
        Require(worst.Speed < 4.5f, $"an elbow jumped at {worst.Speed:0.0} metres a second at {when}.");
        foreach (var arm in arms) arm.ResetTracking();
        GD.Print(FormattableString.Invariant($"OPENNV_XR_JOINT_PASS placed=8000 wristMost={worst.Wrist:0} refusedMost={worst.Refused:0} elbowAboveShoulder={worst.Up:0.00} boneError={worst.Bone * 1000:0.00}mm elbowSpeed={worst.Speed:0.0} handTurn={turned:0}"));
    }
}
