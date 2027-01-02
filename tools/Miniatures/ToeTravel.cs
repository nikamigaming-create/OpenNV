using Godot;

// Compare toe motion relative to the actor after route advancement. Subtract
// large world coordinates only once, when measuring the actor's displacement.
internal sealed class ToeTravel(Skeleton3D skeleton, string bone)
{
    private readonly int index = skeleton.FindBone(bone);
    private readonly List<float> ratios = [];
    private Vector3? previous;
    private Vector3 origin;

    internal void Sample(Node3D actor, bool moving)
    {
        if (index < 0 || !moving)
        {
            previous = null;
            return;
        }

        var pose = skeleton.GetBoneGlobalPose(index).Origin;
        var toe = actor.Basis * (skeleton.Transform * pose);
        var travel = (actor.Position - origin).Slide(Vector3.Up);
        // The toe pivot is near zero at contact. Exclude airborne toes and
        // rapid lift or touchdown, measured in the model's own units.
        bool low = MathF.Abs(pose.Y) <= 1;
        if (low && previous is { } last && travel.LengthSquared() > 1e-14f &&
            MathF.Abs(toe.Y - last.Y) <= skeleton.Scale.Y * .2f)
            ratios.Add((travel + toe - last).Slide(Vector3.Up).Length() / travel.Length());
        previous = low ? toe : null;
        origin = actor.Position;
    }

    internal static void Fixture(Node scene)
    {
        var actor = new Node3D();
        try
        {
            scene.AddChild(actor);
            var bones = new Skeleton3D();
            actor.AddChild(bones);
            int root = bones.AddBone("root"), toe = bones.AddBone("toe");
            bones.SetBoneParent(toe, root);
            bones.SetBonePose(root, new Transform3D(new Basis(Vector3.Up, Mathf.Pi / 2), Vector3.Up * 4));
            OblivionRig.ExtractRoot(bones, root);
            var contact = new ToeTravel(bones, "toe");
            contact.Sample(actor, true);
            bones.SetBonePosePosition(toe, Vector3.Back);
            actor.Position += Vector3.Forward;
            contact.Sample(actor, true);
            actor.Position += Vector3.Forward;
            contact.Sample(actor, true);
            contact.Sample(actor, false);
            contact.Sample(actor, true);
            if (contact.ratios.Count != 2 || !Mathf.IsZeroApprox(contact.ratios[0]) ||
                !Mathf.IsEqualApprox(contact.ratios[1], 1))
                throw new InvalidDataException($"Expected planted and sliding toes, then reset. Got [{string.Join(", ", contact.ratios)}], pose {bones.GetBoneGlobalPose(toe).Origin}.");
        }
        finally { actor.Free(); }
    }

    internal object Report
    {
        get
        {
            ratios.Sort();
            int n = ratios.Count;
            return new
            {
                present = index >= 0,
                samples = n,
                median = n == 0 ? (float?)null : .5f * (ratios[(n - 1) / 2] + ratios[n / 2]),
                maximum = n == 0 ? (float?)null : ratios[^1]
            };
        }
    }
}
