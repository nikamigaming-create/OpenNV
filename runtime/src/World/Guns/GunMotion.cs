using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Guns;

/// <summary>One moment of a loading movement: the free hand, the other one, the loose pieces and which of them show, all in the gun's own space.</summary>
internal sealed record GunMoment(float Time, Transform3D Hand, Transform3D Right, Transform3D[] Pieces, bool[] Shown);

/// <summary>
/// A gun's own movement as its files have it, seen from the gun: X towards the muzzle, Y up, in metres. Read once from the model, the
/// skeleton that holds it and the movement, without drawing anything.
/// </summary>
internal sealed class GunMotion
{
    private const int Steps = 240;
    private readonly record struct Joint(int Parent, Transform3D Rest);
    internal string[] Names { get; }
    /// <summary>The middle of each piece, in its own space.</summary>
    internal Vector3[] Middles { get; }
    /// <summary>How far each piece reaches from corner to corner.</summary>
    internal float[] Sizes { get; }
    /// <summary>The piece each one rides on, or -1 for the gun itself.</summary>
    internal int[] Riding { get; }
    internal Transform3D[] Rest { get; }
    internal GunMoment[] Moments { get; }
    internal float Stop => Moments[^1].Time;
    /// <summary>Where every piece is at a time.</summary>
    internal Transform3D[] At(float time)
    {
        var next = Array.FindIndex(Moments, moment => moment.Time >= time);
        if (next <= 0) return Moments[next < 0 ? ^1 : 0].Pieces;
        var (a, b) = (Moments[next - 1], Moments[next]);
        var share = (time - a.Time) / (b.Time - a.Time);
        return [.. a.Pieces.Select((piece, index) => piece.InterpolateWith(b.Pieces[index], share))];
    }
    private readonly Func<float, Dictionary<string, Transform3D>> _fingers;
    /// <summary>How the free hand's fingers lie at a time, by bone, each in its parent's space.</summary>
    internal Dictionary<string, Transform3D> Fingers(float time) => _fingers(time);

    private GunMotion(string[] names, Vector3[] middles, float[] sizes, int[] riding, Transform3D[] rest, GunMoment[] moments, Func<float, Dictionary<string, Transform3D>> fingers)
    {
        Names = names;
        Middles = middles;
        Sizes = sizes;
        Riding = riding;
        Rest = rest;
        Moments = moments;
        _fingers = fingers;
    }

    /// <summary>For contracts: a movement written down by hand.</summary>
    internal static GunMotion Of(string[] names, GunMoment[] moments) => new(names, new Vector3[names.Length], [.. names.Select(_ => .1f)], [.. names.Select(_ => -1)], moments[0].Pieces, moments, _ => []);

    /// <summary>These games' guns lie on their side in their files: what is up on the gun is their own Y.</summary>
    private static readonly Transform3D Usual = new(new Basis(Vector3.Right, Vector3.Forward, Vector3.Up).Transposed(), Vector3.Zero);
    /// <summary>From the space of the model to the gun's own. A few models, such as those that go on the shoulder, lie some other way.</summary>
    internal Transform3D Upright { get; private init; } = Usual;
    /// <summary>Where its shots leave it and which way they go, in its own space, when the model says so.</summary>
    internal (Vector3 At, Vector3 Way)? Muzzle { get; private init; }
    private static Vector3 Place(FalloutNifVector3 at, float units) => GamebryoCoordinate.ConvertVector(new(at.X, at.Y, at.Z)) * units;
    private static Transform3D Local(FalloutNifTransform at, float units) => new(GamebryoCoordinate.ConvertBasis(at.RotationRowMajor, at.Scale, "gun piece"), Place(at.Translation, units));

    /// <param name="hold">The pose the movement starts from, for whatever the movement itself leaves alone.</param>
    internal static GunMotion Read(FalloutNifFile skeleton, FalloutNifFile gun, FalloutNifFile hold, FalloutNifFile movement, float units)
    {
        // The skeleton and the gun in its hand make one tree.
        var joints = new List<Joint>();
        var bones = new Dictionary<string, int>(StringComparer.Ordinal);
        var named = new Dictionary<string, int>(StringComparer.Ordinal);
        var middles = new Dictionary<int, (Vector3 Low, Vector3 High)>();
        var solid = new HashSet<int>();
        void Add(FalloutNifFile file, int block, int parent, Dictionary<string, int> names)
        {
            var geometry = file.Blocks[block].TypeName is "NiTriStrips" or "NiTriShape" or "BSSegmentedTriShape" ? file.ReadGeometry(block) : null;
            var node = geometry is null ? file.ReadObject(block) as FalloutNifNode : null;
            if (geometry is null && node is null) return;
            var index = joints.Count;
            joints.Add(new(parent, Local(geometry?.Transform ?? node!.Transform, units)));
            var name = geometry?.Name ?? node!.Name;
            // Some models have an empty joint and the real one under the same name.
            if (!names.TryAdd(name, index) && names == named && !solid.Contains(names[name])) names[name] = index;
            if (names == named && geometry is { Data: >= 0 } && file.ReadObject(geometry.Data) is FalloutNifMeshData { Vertices.Length: > 0 } mesh)
            {
                var points = mesh.Vertices.Select(at => Place(at, units)).ToArray();
                middles[index] = (points.Aggregate((a, b) => a.Min(b)), points.Aggregate((a, b) => a.Max(b)));
            }
            foreach (var child in node?.Children ?? []) if (child >= 0) Add(file, child, index, names);
            if (geometry is not null || joints.Skip(index + 1).Select((_, k) => index + 1 + k).Any(solid.Contains)) solid.Add(index);
        }
        foreach (var root in skeleton.Roots.Take(1)) Add(skeleton, root, -1, bones);
        // What a model is called at its root, and how it lies there, is nobody's business but its maker's.
        var hand = bones["Bip01 L Hand"];
        var right = bones["Bip01 R Hand"];
        var weapon = bones["Weapon"];
        var body = joints.Count;
        Add(gun, gun.Roots[0], weapon, named);
        named.Remove(named.First(row => row.Value == body).Key);
        joints[body] = new(weapon, Transform3D.Identity);

        var clips = new[] { hold, movement }.Select(file => (File: file, Sequence: FalloutKfSequenceSource.Primary(file))).ToArray();
        var tracks = new Dictionary<int, (FalloutNifAnimationSampler Sampler, bool Moves)>();
        var seen = new Dictionary<int, FalloutNifBoolAnimation>();
        foreach (var (file, sequence) in clips)
            foreach (var link in sequence.ControlledBlocks.Where(link => link.Interpolator >= 0))
            {
                if (!named.TryGetValue(link.NodeName, out var joint) && !bones.TryGetValue(link.NodeName, out joint)) continue;
                if (link.ControllerType == "NiTransformController" && link.PropertyType.Length == 0) tracks[joint] = (new(file, link.Interpolator), file == movement);
                else if (link.ControllerType == "NiVisController" && file == movement) seen[joint] = new(file, link.Interpolator);
            }
        var still = clips[0].Sequence.StartTime;
        var action = clips[1].Sequence;
        Transform3D At(int joint, float time)
        {
            var rest = joints[joint].Rest;
            if (!tracks.TryGetValue(joint, out var track)) return rest;
            var sample = track.Sampler.Sample(track.Moves ? time : still);
            var scale = sample.Scale ?? rest.Basis.Scale.X;
            var turn = sample.Rotation is { } r ? new Quaternion(r.X, r.Z, -r.Y, r.W).Normalized() : rest.Basis.GetRotationQuaternion();
            return new(new Basis(turn).Scaled(Vector3.One * scale), sample.Translation is { } t ? Place(t, units) : rest.Origin);
        }
        Transform3D Within(int joint, int top, float time)
        {
            var place = Transform3D.Identity;
            for (; joint != top && joint >= 0; joint = joints[joint].Parent) place = At(joint, time) * place;
            return place;
        }
        bool Shows(int joint, float time)
        {
            for (; joint > body; joint = joints[joint].Parent) if (seen.TryGetValue(joint, out var eye) && !eye.Sample(time)) return false;
            return true;
        }

        // What its shots leave by says which way it points, and the way it is held which side of it is up.
        var upright = Usual;
        (Vector3 At, Vector3 Way)? muzzle = null;
        if (named.Where(row => OpenNV.Runtime.World.Actors.NativeActorWeaponAttachment.MarksMuzzle(row.Key)).OrderBy(row => row.Key.Length).ThenBy(row => row.Value).FirstOrDefault() is { Key: not null } shots)
        {
            var place = Transform3D.Identity;
            for (var joint = shots.Value; joint != body; joint = joints[joint].Parent) place = joints[joint].Rest * place;
            var ahead = (place.Basis * Vector3.Forward).Normalized();
            if (place.Origin.Length() > .1f && ahead.Dot(place.Origin.Normalized()) < -.7f) ahead = -ahead;
            if ((Usual.Basis * ahead).AngleTo(Vector3.Right) > Mathf.Pi / 4)
            {
                var above = ((Within(weapon, -1, still) * At(body, still)).Basis.Orthonormalized().Inverse() * Vector3.Up).Slide(ahead);
                foreach (var axis in new[] { Vector3.Right, Vector3.Left, Vector3.Up, Vector3.Down, Vector3.Forward, Vector3.Back }) if (axis.Dot(ahead) is > -.01f and < .01f && axis.AngleTo(above) < Mathf.Pi / 4)
                {
                    above = axis;
                    break;
                }
                above = above.Normalized();
                upright = new(new Basis(ahead, above, ahead.Cross(above)).Transposed(), Vector3.Zero);
            }
            muzzle = (upright * place.Origin, (upright.Basis * ahead).Normalized());
        }
        // A piece is whatever the movement moves on the gun. What only rides on another piece goes with it.
        var pieces = named.Where(row => row.Value > body && tracks.TryGetValue(row.Value, out var track) && track.Moves).OrderBy(row => row.Value).ToArray();
        var boxes = pieces.Select(row =>
        {
            Vector3? low = null, high = null;
            foreach (var (index, box) in middles)
            {
                var up = index;
                while (up > body && up != row.Value) up = joints[up].Parent;
                if (up != row.Value) continue;
                var inside = Transform3D.Identity;
                for (up = index; up != row.Value; up = joints[up].Parent) inside = joints[up].Rest * inside;
                foreach (var corner in Enumerable.Range(0, 8))
                {
                    var at = inside * new Vector3((corner & 1) == 0 ? box.Low.X : box.High.X, (corner & 2) == 0 ? box.Low.Y : box.High.Y, (corner & 4) == 0 ? box.Low.Z : box.High.Z);
                    low = low?.Min(at) ?? at;
                    high = high?.Max(at) ?? at;
                }
            }
            return low is { } a ? ((a + high!.Value) / 2, a.DistanceTo(high.Value)) : ((Vector3 Middle, float Size)?)null;
        }).ToArray();
        // A joint without anything to see is no piece.
        pieces = [.. pieces.Where((_, index) => boxes[index] is not null)];
        var shapes = boxes.OfType<(Vector3 Middle, float Size)>().ToArray();
        var riding = pieces.Select(row =>
        {
            var up = joints[row.Value].Parent;
            while (up > body && !pieces.Any(other => other.Value == up)) up = joints[up].Parent;
            return Array.FindIndex(pieces, other => other.Value == up);
        }).ToArray();
        var rests = pieces.Select(row =>
        {
            var place = Transform3D.Identity;
            for (var joint = row.Value; joint != body; joint = joints[joint].Parent) place = joints[joint].Rest * place;
            return upright * place;
        }).ToArray();
        var moments = Enumerable.Range(0, Steps + 1).Select(step =>
        {
            var time = action.StartTime + (action.StopTime - action.StartTime) * step / Steps;
            var gunInBody = Within(weapon, -1, time) * At(body, time) * upright.AffineInverse();
            return new GunMoment(time, gunInBody.AffineInverse() * Within(hand, -1, time), gunInBody.AffineInverse() * Within(right, -1, time), [.. pieces.Select(row => upright * Within(row.Value, body, time))], [.. pieces.Select(row => Shows(row.Value, time))]);
        }).ToArray();
        var finger = bones.Where(row => row.Key.StartsWith("Bip01 L Finger", StringComparison.Ordinal) || row.Key.StartsWith("Bip01 L Thumb", StringComparison.Ordinal)).ToArray();
        return new([.. pieces.Select(row => row.Key)], [.. shapes.Select(row => row.Middle)], [.. shapes.Select(row => row.Size)], riding, rests, moments, time => finger.ToDictionary(row => row.Key, row => At(row.Value, time))) { Upright = upright, Muzzle = muzzle };
    }
}
