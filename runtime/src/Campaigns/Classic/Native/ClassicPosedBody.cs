using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// How a dead person lies or hangs. <c>Bones</c> turns each bone about its own joint, in degrees round the axes of a person standing
/// upright and looking along -Z, and everything beyond it follows. <c>Origin</c> is the joint that ends up at the middle of the prop.
/// <c>Move</c> shifts the whole body, in metres, and <c>Gone</c> names limbs that are no longer there.
/// </summary>
internal sealed record ClassicBodyPose(Dictionary<string, float[]> Bones, string? Origin = null, string[]? Gone = null, float[]? Move = null)
{
    /// <summary>Where every bone stands in the pose, from where the bones stand now.</summary>
    internal static Transform3D[] Set(Skeleton3D node, Transform3D place, Func<string, Vector3> turn, Vector3 move)
    {
        var count = node.GetBoneCount();
        var before = new Transform3D[count];
        var after = new Transform3D[count];
        var turned = new Transform3D[count];
        for (var bone = 0; bone < count; bone++)
        {
            var parent = node.GetBoneParent(bone);
            before[bone] = (parent < 0 ? place : before[parent]) * node.GetBonePose(bone);
            var own = Transform3D.Identity;
            var way = turn(node.GetBoneName(bone));
            if (way != Vector3.Zero)
            {
                var basis = Basis.FromEuler(way * Mathf.Pi / 180);
                var joint = before[bone].Origin;
                own = new Transform3D(basis, joint - basis * joint);
            }
            turned[bone] = (parent < 0 ? new Transform3D(Basis.Identity, move) : turned[parent]) * own;
            after[bone] = turned[bone] * before[bone];
        }
        return after;
    }
    /// <summary>Puts every bone where the turns bring it, and tells how each was posed before.</summary>
    internal static Transform3D[] Hold(Skeleton3D node, Func<string, Vector3> turn, Vector3 move)
    {
        var after = Set(node, Transform3D.Identity, turn, move);
        var before = new Transform3D[after.Length];
        for (var bone = 0; bone < after.Length; bone++)
        {
            var parent = node.GetBoneParent(bone);
            before[bone] = node.GetBonePose(bone);
            node.SetBonePose(bone, parent < 0 ? after[bone] : after[parent].AffineInverse() * after[bone]);
        }
        return before;
    }
    internal Vector3 Turn(string bone) => Bones.TryGetValue(bone, out var way) ? new(way[0], way[1], way[2]) : Vector3.Zero;
    internal Vector3 Shift => Move is { } way ? new(way[0], way[1], way[2]) : Vector3.Zero;
}
/// <summary>A pose at a share of an action's time. No pose is the ordinary stance.</summary>
internal sealed record ClassicBodyStep(float At, string? Pose = null);
/// <summary>What the body does for one or more of the original's animation numbers. <c>Becomes</c> is what is left where nobody can lie.</summary>
internal sealed record ClassicBodyAction(int[] Animations, ClassicBodyStep[] Steps, string? Becomes = null);

/// <summary>A dressed person from the owned game, set in a pose and frozen into plain meshes. Scenery only: no actor, inventory or AI comes along.</summary>
internal sealed partial class ClassicOwnedHumanoids
{
    internal Node3D Posed(ClassicPosedPerson person, IReadOnlyDictionary<string, ClassicBodyPose> props)
    {
        if (!props.TryGetValue(person.Pose, out var pose) && _recipe.Poses?.TryGetValue(person.Pose, out pose) != true || pose is null) throw new InvalidDataException($"Unknown pose: {person}");
        var (ours, owned) = _dressing.Wardrobe([person.Outfit]);
        var face = new FalloutFormKey("FalloutNV.esm", Convert.ToUInt32(person.Face, 16));
        var body = new ClassicPlayerBody { Name = "Body" };
        try
        {
            body.Configure(_source, _records, FalloutNpcAppearanceResolver.Resolve(_records, face, equippedArmor: owned), ours: ours);
            return Freeze(body, pose);
        }
        finally { body.Free(); }
    }

    private static Node3D Freeze(ClassicPlayerBody body, ClassicBodyPose pose)
    {
        var node = body.Actor.Skeleton.Node;
        var place = Under(node, body, null, []);
        var gone = new bool[node.GetBoneCount()];
        foreach (var bone in pose.Bones.Keys.Concat(pose.Gone ?? [])) if (node.FindBone(bone) < 0) throw new InvalidDataException("The body has no such joint: " + bone);
        for (var bone = 0; bone < gone.Length; bone++) gone[bone] = node.GetBoneParent(bone) is >= 0 and var parent && gone[parent] || pose.Gone?.Contains(node.GetBoneName(bone).ToString()) == true;
        var after = ClassicBodyPose.Set(node, place, pose.Turn, pose.Shift);
        var shift = pose.Origin is { } origin ? -after[node.FindBone(origin)].Origin : Vector3.Zero;
        var result = new Node3D { Name = "Body" };
        foreach (var mesh in body.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            if (!mesh.Visible || mesh.Mesh is null) continue;
            Func<int, Transform3D> bones = bone => after[bone];
            Func<int, bool> lost = bone => gone[bone];
            Transform3D[]? palette = null;
            int[]? sockets = null;
            if (mesh.Skin is { } skin)
            {
                var own = mesh.GetNode<Skeleton3D>(mesh.Skeleton);
                if (own != node)
                {
                    var at = Under(own, body, node, after);
                    bones = bone => at * Global(own, bone);
                    lost = _ => false;
                }
                sockets = Enumerable.Range(0, skin.GetBindCount()).Select(bind => Math.Max(Math.Max(skin.GetBindBone(bind), own.FindBone(skin.GetBindName(bind))), own.GetBoneCount() == 1 ? 0 : -1)).ToArray();
                if (sockets.Contains(-1)) throw new InvalidDataException($"{mesh.Name} hangs on a joint that {own.Name} does not have.");
                palette = sockets.Select((bone, bind) => bones(bone) * skin.GetBindPose(bind)).ToArray();
            }
            else if (Hangs(mesh, node) is { } socket && gone[socket]) continue;
            var flat = palette is null ? Under(mesh, body, node, after) : Transform3D.Identity;
            var frozen = NativeHold.Keep(new ArrayMesh());
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                using var arrays = mesh.Mesh.SurfaceGetArrays(surface);
                var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                if (points.Length == 0) continue;
                var normals = arrays[(int)Mesh.ArrayType.Normal].AsVector3Array();
                var tangents = arrays[(int)Mesh.ArrayType.Tangent].AsFloat32Array();
                var dropped = new bool[points.Length];
                var joints = arrays[(int)Mesh.ArrayType.Bones].AsInt32Array();
                var weights = arrays[(int)Mesh.ArrayType.Weights].AsFloat32Array();
                var each = palette is null ? 0 : joints.Length / points.Length;
                for (var index = 0; index < points.Length; index++)
                {
                    Vector3 point = Vector3.Zero, normal = Vector3.Zero, along = Vector3.Zero;
                    var ends = tangents.Length > 0 ? new Vector3(tangents[index * 4], tangents[index * 4 + 1], tangents[index * 4 + 2]) : Vector3.Zero;
                    var missing = 0f;
                    var up = normals.Length > 0 ? normals[index] : Vector3.Up;
                    if (palette is null)
                    {
                        point = flat * points[index];
                        normal = flat.Basis * up;
                        along = flat.Basis * ends;
                    }
                    for (var slot = 0; slot < each; slot++)
                    {
                        var weight = weights[index * each + slot];
                        if (weight == 0) continue;
                        var bind = joints[index * each + slot];
                        point += palette![bind] * points[index] * weight;
                        normal += palette[bind].Basis * up * weight;
                        along += palette[bind].Basis * ends * weight;
                        if (lost(sockets![bind])) missing += weight;
                    }
                    dropped[index] = missing > .5f;
                    points[index] = point + shift;
                    if (normals.Length > 0) normals[index] = normal.Normalized();
                    if (tangents.Length > 0)
                    {
                        along = along.Normalized();
                        (tangents[index * 4], tangents[index * 4 + 1], tangents[index * 4 + 2]) = (along.X, along.Y, along.Z);
                    }
                }
                arrays[(int)Mesh.ArrayType.Vertex] = points;
                if (normals.Length > 0) arrays[(int)Mesh.ArrayType.Normal] = normals;
                if (tangents.Length > 0) arrays[(int)Mesh.ArrayType.Tangent] = tangents;
                arrays[(int)Mesh.ArrayType.Bones] = default;
                arrays[(int)Mesh.ArrayType.Weights] = default;
                if (dropped.Contains(true))
                {
                    var corners = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
                    var kept = new List<int>(corners.Length);
                    for (var corner = 0; corner + 2 < corners.Length; corner += 3) if (!(dropped[corners[corner]] && dropped[corners[corner + 1]] && dropped[corners[corner + 2]])) kept.AddRange([corners[corner], corners[corner + 1], corners[corner + 2]]);
                    if (kept.Count == 0) continue;
                    arrays[(int)Mesh.ArrayType.Index] = kept.ToArray();
                }
                frozen.AddTriangles(arrays);
                frozen.SurfaceSetMaterial(frozen.GetSurfaceCount() - 1, mesh.GetActiveMaterial(surface));
            }
            if (frozen.GetSurfaceCount() > 0) result.AddChild(new MeshInstance3D { Mesh = frozen });
        }
        return result;
    }

    private static Transform3D Global(Skeleton3D node, int bone)
    {
        var pose = Transform3D.Identity;
        for (; bone >= 0; bone = node.GetBoneParent(bone)) pose = node.GetBonePose(bone) * pose;
        return pose;
    }
    private static int Joint(Skeleton3D skeleton, BoneAttachment3D socket) => Math.Max(skeleton.FindBone(socket.BoneName), socket.BoneIdx) is var bone and >= 0
        ? bone : throw new InvalidDataException("A body part hangs on an unknown joint: " + socket.Name);
    private static int? Hangs(Node node, Skeleton3D skeleton)
    {
        for (var at = node; at is not null && at != skeleton; at = at.GetParent()) if (at is BoneAttachment3D socket) return Joint(skeleton, socket);
        return null;
    }
    // Where a part stands in the body. Sockets on the main skeleton use the new pose.
    private static Transform3D Under(Node3D node, Node3D body, Skeleton3D? skeleton, Transform3D[] poses)
    {
        var place = Transform3D.Identity;
        for (Node at = node; at != body; at = at.GetParent())
        {
            if (skeleton is not null && at is BoneAttachment3D socket) return poses[Joint(skeleton, socket)] * place;
            if (at is Node3D here) place = here.Transform * place;
        }
        return place;
    }
}
