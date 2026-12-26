using Godot;

namespace OpenNV.Runtime.Presentation.OpenXR;

/// <summary>The surface of whatever lies near a hand, in the space of that hand's bone, for asking whether a finger touches it.</summary>
internal sealed class NativeXrSolid
{
    private const float Cell = .003f, Far = .2f;
    private readonly HashSet<Vector3I> _cells = [];

    internal NativeXrSolid(IEnumerable<(Mesh Mesh, Transform3D InHand)> parts)
    {
        foreach (var (mesh, place) in parts)
        {
            var points = mesh.GetFaces();
            for (var index = 0; index + 2 < points.Length; index += 3)
            {
                Vector3 a = place * points[index], b = place * points[index + 1], c = place * points[index + 2];
                // Laid out along the longest edge, so that long slivers cost no more than their area.
                if (b.DistanceSquaredTo(c) > a.DistanceSquaredTo(b)) (a, b, c) = (b, c, a);
                if (c.DistanceSquaredTo(a) > a.DistanceSquaredTo(b)) (a, b, c) = (c, a, b);
                var edge = b - a;
                var length = edge.Length();
                if (length < .00001f || ((a + b + c) / 3).Length() - length > Far) continue;
                var along = Math.Max(1, (int)MathF.Ceiling(length / Cell));
                var foot = (c - a).Dot(edge) / (length * length);
                var high = (c - a - edge * foot).Length();
                var up = Math.Max(1, (int)MathF.Ceiling(high / Cell));
                for (var row = 0; row <= up; row++)
                {
                    var share = (float)row / up;
                    var from = a.Lerp(c, share);
                    var to = b.Lerp(c, share);
                    var steps = Math.Max(1, (int)MathF.Ceiling(along * (1 - share)));
                    for (var step = 0; step <= steps; step++)
                    {
                        var at = from.Lerp(to, (float)step / steps);
                        if (at.LengthSquared() < Far * Far) _cells.Add(At(at));
                    }
                }
            }
        }
    }

    /// <summary>The handle of a tracked controller, which the player's own hand is always closed around.</summary>
    internal static NativeXrSolid Handle(Transform3D handFromPalm, bool left)
    {
        var handle = new NativeXrSolid([]);
        var middle = new Vector3(left ? .031f : -.031f, -.034f, 0);
        for (var along = -.06f; along <= .06f; along += Cell)
            for (var turn = 0f; turn < MathF.Tau; turn += .16f) handle._cells.Add(At(handFromPalm * (middle + new Vector3(MathF.Cos(turn), MathF.Sin(turn), 0) * .0155f + Vector3.Back * along)));
        return handle;
    }

    internal bool Empty => _cells.Count == 0;
    private static Vector3I At(Vector3 point) => new((int)MathF.Floor(point.X / Cell), (int)MathF.Floor(point.Y / Cell), (int)MathF.Floor(point.Z / Cell));

    /// <summary>How far a point is from the surface, as far as <paramref name="most"/>.</summary>
    internal float Distance(Vector3 point, float most)
    {
        var middle = At(point);
        var reach = (int)MathF.Ceiling(most / Cell);
        var least = most;
        for (var x = -reach; x <= reach; x++)
            for (var y = -reach; y <= reach; y++)
                for (var z = -reach; z <= reach; z++)
                    if (middle + new Vector3I(x, y, z) is var cell && _cells.Contains(cell)) least = Math.Min(least, point.DistanceTo(((Vector3)cell + Vector3.One * .5f) * Cell));
        return least;
    }

    internal bool Touches(Vector3 point, float radius)
    {
        var middle = At(point);
        var reach = (int)MathF.Ceiling(radius / Cell);
        for (var x = -reach; x <= reach; x++)
            for (var y = -reach; y <= reach; y++)
                for (var z = -reach; z <= reach; z++)
                    if ((x * x + y * y + z * z) * Cell * Cell <= radius * radius && _cells.Contains(middle + new Vector3I(x, y, z))) return true;
        return false;
    }
}

internal sealed partial class NativeXrArm
{
    private const float FingerRadius = .0085f;
    /// <summary>Where the fingers lie on what the hand holds. While set, it takes the place of the controller's own finger pose.</summary>
    internal IReadOnlyDictionary<int, Transform3D>? Grasp { get; set; }
    private IReadOnlyDictionary<int, Transform3D>? _shownGrasp;
    private float _graspShare;

    /// <summary>
    /// Closes the fingers joint by joint until each touches what is held, as a real hand does. Round something thinner than a controller they bend further than the fist round one, past 1. <paramref name="held"/> leaves the forefinger as
    /// the authored hold has it, on the trigger. <paramref name="most"/> is how far a finger closes that finds nothing.
    /// </summary>
    internal Dictionary<int, Transform3D> Close(NativeXrSolid solid, bool held, float most = 1, Vector3? trigger = null, Vector3 ahead = default)
    {
        var result = new Dictionary<int, Transform3D>();
        var fingers = new List<(Vector3 From, Vector3 To)>();
        var chains = _fingers.GroupBy(row => _skeleton.GetBoneName(row.Bone).ToString() is var name && name.Contains("Thumb", StringComparison.Ordinal) ? "Thumb" : name[..(name.IndexOf("Finger", StringComparison.Ordinal) + 7)])
            // From the little finger to the forefinger, and the thumb last, over them.
            .OrderBy(row => row.Key == "Thumb" ? 'z' : '9' - row.Key[^1]);
        float[]? beside = null;
        foreach (var chain in chains)
        {
            var bones = chain.OrderBy(row => Depth(row.Bone)).ToArray();
            var thumb = chain.Key == "Thumb";
            if (held && chain.Key.EndsWith("Finger1", StringComparison.Ordinal))
            {
                var poses = bones.Select(row => row.Held).ToArray();
                var from = FromHand(_skeleton.GetBoneParent(bones[0].Bone));
                if (trigger is { } pull) poses[0] = OnTrigger(from, poses, pull + ahead * FingerRadius);
                for (var bone = 0; bone < bones.Length; bone++) result[bones[bone].Bone] = poses[bone];
                fingers.AddRange(Segments(from, poses));
                continue;
            }
            // The knuckles lie side by side across the palm, some behind bones of their own.
            var root = FromHand(_skeleton.GetBoneParent(bones[0].Bone));
            var shares = new float[bones.Length];
            var radius = thumb ? FingerRadius * 1.1f : FingerRadius;
            Transform3D Pose(int joint) => bones[joint].Open.InterpolateWith(bones[joint].Closed, shares[joint]);
            // How much room there is at points along the finger past this joint, in the hand's own space.
            float[] Room(int from)
            {
                var room = new List<float>();
                var place = root;
                var joints = new Vector3[bones.Length + 1];
                for (var joint = 0; joint < bones.Length; joint++)
                {
                    place *= Pose(joint);
                    joints[joint] = place.Origin;
                }
                joints[^1] = joints[^2] + (joints[^2] - joints[^3]) * .8f;
                for (var joint = from; joint < bones.Length; joint++)
                    for (var step = joint == 0 ? 2 : 1; step <= 4; step++)
                    {
                        var point = joints[joint].Lerp(joints[joint + 1], step / 4f);
                        var least = solid.Distance(point, radius);
                        if (thumb) foreach (var (a, b) in fingers) least = Math.Min(least, Geometry3D.GetClosestPointToSegment(point, a, b).DistanceTo(point) - FingerRadius);
                        room.Add(least);
                    }
                return [.. room];
            }
            if (bones.Length < 2)
            {
                foreach (var bone in bones) result[bone.Bone] = held ? bone.Held : bone.Open;
                continue;
            }
            var touched = false;
            // A finger that already lies along the side slides on round it. Only what presses it further in stops it.
            for (var joint = 0; joint < bones.Length; joint++)
            {
                var first = Room(joint);
                for (; shares[joint] < most; shares[joint] += .04f)
                {
                    var before = shares[joint];
                    shares[joint] = Math.Min(most, before + .04f);
                    var now = Room(joint);
                    shares[joint] = before;
                    if (now.Zip(first).Any(row => row.First < Math.Min(radius, row.Second) - .0012f))
                    {
                        touched = true;
                        break;
                    }
                }
            }
            // One that finds nothing does as the one beside it does, and a thumb with nothing under it stays at ease.
            if (touched) beside = shares;
            else if (thumb) for (var joint = 0; joint < bones.Length; joint++) shares[joint] = Math.Min(shares[joint], .3f);
            else if (beside is null) for (var joint = 0; joint < bones.Length; joint++) shares[joint] = Math.Min(shares[joint], 1);
            else for (var joint = 0; joint < bones.Length; joint++) shares[joint] = Math.Min(shares[joint], beside[Math.Min(joint, beside.Length - 1)]);
            for (var joint = 0; joint < bones.Length; joint++) result[bones[joint].Bone] = Pose(joint);
            if (!thumb) _reach += shares[0] * .3f + shares[1] + shares[2] * .2f;
            fingers.AddRange(Segments(root, Enumerable.Range(0, bones.Length).Select(Pose)));
        }
        return result;
    }

    // A hand at rest is never flat like the bind pose: the fingers hang a little bent, each more than the one before it, the thumb falls in.
    private float Ease(int bone)
    {
        if (!_ease.TryGetValue(bone, out var share))
        {
            var name = _skeleton.GetBoneName(bone).ToString();
            var at = name.IndexOf("Finger", StringComparison.Ordinal);
            var tip = name.Length > 0 && char.IsAsciiDigit(name[^1]) ? name[^1] - '0' : 0;
            var joint = at >= 0 && name.Length == at + 8 || at < 0 && name.EndsWith("Thumb1" + tip, StringComparison.Ordinal) ? tip : 0;
            share = at < 0 ? .22f + .06f * joint : (name[at + 6] switch { '1' => .2f, '2' => .28f, '3' => .35f, _ => .42f }) + .05f * joint;
            _ease.Add(bone, share);
        }
        return share;
    }
    private readonly Dictionary<int, float> _ease = [];

    private static List<(Vector3, Vector3)> Segments(Transform3D root, IEnumerable<Transform3D> poses)
    {
        var place = root;
        var joints = new List<Vector3>();
        foreach (var pose in poses)
        {
            place *= pose;
            joints.Add(place.Origin);
        }
        if (joints.Count > 1) joints.Add(joints[^1] + (joints[^1] - joints[^2]) * .8f);
        return [.. joints.Zip(joints.Skip(1))];
    }

    // Turns the whole finger at its knuckle until some place along it lies on the trigger.
    private static Transform3D OnTrigger(Transform3D from, Transform3D[] poses, Vector3 pull)
    {
        var joints = Segments(from, poses);
        var knuckle = joints[0].Item1;
        var far = pull.DistanceTo(knuckle);
        var nearest = joints.Skip(1).SelectMany(row => Enumerable.Range(0, 9).Select(step => row.Item1.Lerp(row.Item2, step / 8f))).MinBy(point => MathF.Abs(point.DistanceTo(knuckle) - far));
        var turn = new Quaternion((nearest - knuckle).Normalized(), (pull - knuckle).Normalized());
        var angle = turn.GetAngle();
        if (angle > .6f) turn = Quaternion.Identity.Slerp(turn, .6f / angle);
        var place = from * poses[0];
        return from.AffineInverse() * new Transform3D(new Basis(turn) * place.Basis, place.Origin);
    }

    internal void Trace(NativeXrSolid solid, IReadOnlyDictionary<int, Transform3D> pose)
    {
        foreach (var chain in _fingers.GroupBy(row => _skeleton.GetBoneName(row.Bone).ToString() is var name && name.Contains("Thumb", StringComparison.Ordinal) ? "Thumb" : name[..(name.IndexOf("Finger", StringComparison.Ordinal) + 7)]))
        {
            var bones = chain.OrderBy(row => Depth(row.Bone)).ToArray();
            var root = FromHand(_skeleton.GetBoneParent(bones[0].Bone));
            GD.Print("GRIP " + chain.Key + " " + string.Join(" ", Segments(root, bones.Select(row => pose[row.Bone])).Select(row =>
            {
                var at = _gripFromHand * row.Item2;
                var room = Enumerable.Range(0, 5).Min(step => solid.Distance(row.Item1.Lerp(row.Item2, step / 4f), .05f));
                return FormattableString.Invariant($"[{at.X * 100:0.0} {at.Y * 100:0.0} {at.Z * 100:0.0} room {room * 100:0.0}]");
            })) + $" knuckle {_gripFromHand * root * pose[bones[0].Bone].Origin * 100}");
        }
    }

    private float _reach;
    /// <summary>How well a thing fills the hand: the palm against it and the fingers round it.</summary>
    internal float Fits(NativeXrSolid solid)
    {
        _reach = 0;
        Close(solid, true);
        var palm = 1f;
        foreach (var along in new[] { .025f, .04f, .055f, .068f }) foreach (var across in new[] { -.025f, 0, .02f }) palm = Math.Min(palm, solid.Distance(new(along, across, 0), .04f));
        return _reach - MathF.Abs(palm - .0125f) * 120;
    }

    private Transform3D FromHand(int bone)
    {
        var hand = _skeleton.FindBone(Left ? "Bip01 L Hand" : "Bip01 R Hand");
        var place = Transform3D.Identity;
        for (; bone >= 0 && bone != hand; bone = _skeleton.GetBoneParent(bone)) place = _skeleton.GetBonePose(bone) * place;
        return place;
    }


    private int Depth(int bone)
    {
        var depth = 0;
        for (; bone >= 0; bone = _skeleton.GetBoneParent(bone)) depth++;
        return depth;
    }

    /// <summary>
    /// Brings the palm up against something along its own normal. The palm's frame is that of an OpenXR grip: the left palm faces +X, the fingers run along -Y.
    /// </summary>
    private static readonly Vector3[] PalmSpots = [.. new[] { .035f, .015f, 0, -.015f, -.035f, -.055f }.SelectMany(down => new[] { 0, .018f, -.018f, .034f, -.034f }.Select(over => new Vector3(0, down, over)))];
    internal Transform3D Against(Transform3D palm, Func<Transform3D, NativeXrSolid> solidInHand)
    {
        var solid = solidInHand(palm * _gripFromHand);
        var back = _gripFromHand;
        var normal = Left ? Vector3.Right : Vector3.Left;
        var gone = 0f;
        // The thing moves toward the still hand; that is the same and needs its surface only once.
        for (; gone < .12f; gone += .002f)
        {
            var there = false;
            // The whole palm, from the heel to the knuckles and out to both its edges: whatever sticks up under any of it stops it.
            foreach (var spot in PalmSpots)
                if (solid.Touches(back.AffineInverse() * (spot + normal * gone), .015f))
                {
                    there = true;
                    break;
                }
            if (there) break;
        }
        return palm.TranslatedLocal(normal * (gone >= .12f ? .06f : gone));
    }

    private Transform3D Fingered(int bone, Transform3D pose) =>
        _shownGrasp is { } grasp && _graspShare > 0 && grasp.TryGetValue(bone, out var held) ? pose.InterpolateWith(held, _graspShare) : pose;

    private void AdvanceGrasp(float delta)
    {
        if (Grasp is not null) _shownGrasp = Grasp;
        _graspShare = Mathf.MoveToward(_graspShare, Grasp is null ? 0 : 1, delta * 9);
    }
}
