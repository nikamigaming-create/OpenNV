using OpenNV.Runtime.SceneGraph;
using System.Security.Cryptography;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

// One death presentation for the existing actor. Source bodies keep their bone
// attachment frames; physics publication replaces the living animation owner.
internal sealed partial class RuntimeNativeActorRagdoll : Node3D
{
    private sealed record Body(int Source, int Bone, int Parent, Transform3D Attachment, Vector3 Center, RigidBody3D Node);
    private readonly List<Body> _bodies = [];
    private sealed record Joint(int Source, Body First, Body Second, Rid Handle);
    private readonly List<Joint> _joints = [];
    private readonly HashSet<byte> _severed = [];
    private readonly List<FalloutRagdollCutPose> _cuts = [];
    private IReadOnlyList<FalloutBodyPart> _parts = [];
    private MeshInstance3D[] _partMeshes = [];
    private MeshInstance3D[] _skinMeshes = [];
    private RuntimeNativeNifSkeleton _skeleton = null!;
    private RuntimeNativeRagdollStateOwner _state = null!;
    private string _sourceHash = "";
    private readonly Dictionary<int, Body> _bySource = [];
    private bool _active;
    private FalloutActorRagdollState? _retiredCapture;
    private Vector3 _lastSeparationVelocity;
    internal bool Active => _active;
    internal bool CaptureReady => _active && (_state.CaptureRagdoll == Capture ||
        _retiredCapture is not null && ReferenceEquals(_state.Ragdoll, _retiredCapture));
    internal bool Settled => _active && _bodies.All(body => body.Node.Sleeping);
    internal IReadOnlyList<(string Name, FalloutNifTransformComponents Covered)> PoseCoverage =>
        Enumerable.Range(0, _skeleton.Node.GetBoneCount()).Select(index =>
            (_skeleton.Node.GetBoneName(index).ToString(), _bodies.Any(body => body.Bone == index) ?
                FalloutNifTransformComponents.All : FalloutNifTransformComponents.None)).ToArray();
    internal Transform3D TorsoTransform
    {
        get
        {
            var torso = _skeleton.BoneIndex(_parts.Single(part => part.Type == 0).Node);
            var body = _bodies.FirstOrDefault(value => value.Bone == torso) ?? _bodies.FirstOrDefault();
            if (body is null) return _skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(torso);
            return body.Node.GlobalTransform * body.Attachment.AffineInverse();
        }
    }

    internal (bool FacingUp, bool LeftUp) RecoveryOrientation
    {
        get
        {
            PublishCurrentPose();
            var spine = _skeleton.TryBoneIndex("Bip01 Spine", out var bone);
            var leftUp = !spine || (_skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(bone)).Basis.Y.Dot(Vector3.Up) > 0;
            var facingBone = spine || _skeleton.TryBoneIndex("Bip01 Spine01", out bone);
            var facingUp = !facingBone || (-(_skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(bone)).Basis.Z).Dot(Vector3.Up) > 0;
            // These source condition queries explicitly succeed without their
            // named spine node; FacingUp alone has the alternate spine lookup.
            return (facingUp, leftUp);
        }
    }

    internal float Mass => _bodies.Sum(body => body.Node.Mass);

    internal void ApplyBlast(Vector3 center, float impulse)
    {
        if (!_active || !float.IsFinite(impulse) || impulse < 0) throw new InvalidOperationException("Blast requires an active source ragdoll.");
        var totalMass = _bodies.Sum(body => body.Node.Mass);
        foreach (var body in _bodies)
        {
            var offset = body.Node.GlobalPosition - center;
            body.Node.Sleeping = false;
            body.Node.ApplyCentralImpulse((offset.IsZeroApprox() ? Vector3.Up : offset.Normalized()) * impulse * (body.Node.Mass / totalMass));
        }
    }

    internal void EndLivingSimulation()
    {
        if (_state.Dead) throw new InvalidOperationException("A dead actor cannot recover from knockdown.");
        _active = false;
        _state.CaptureRagdoll = null;
        _state.Ragdoll = null;
        foreach (var body in _bodies)
        {
            body.Node.Freeze = true;
            body.Node.CollisionLayer = 0;
            body.Node.CollisionMask = 0;
        }
    }
    internal IEnumerable<Vector3> AimPoints => _bodies.Select(body => body.Node.GlobalTransform * body.Center);
    internal object Observation => new
    {
        active = _active,
        bodies = _bodies.Count,
        joints = _joints.Count,
        severed = _severed.Order().Select(part => (int)part).ToArray(),
        bodyCenters = _bodies.Select(body => new
        {
            sourceBody = body.Source,
            bone = _skeleton.Node.GetBoneName(body.Bone).ToString(),
            position = new[] { body.Node.GlobalPosition.X, body.Node.GlobalPosition.Y, body.Node.GlobalPosition.Z }
        }).ToArray(),
        source = _sourceHash,
        separationVelocity = new[] { _lastSeparationVelocity.X, _lastSeparationVelocity.Y, _lastSeparationVelocity.Z },
        boundary = "Godot-6dof-angular-envelope;Havok-cone-friction-inertia-and-malleable-solver-parity-unverified"
    };

    internal static RuntimeNativeActorRagdoll Prepare(Node3D actor, RuntimeNativeNifSkeleton skeleton,
        FalloutReferenceInstance state, RuntimeLiveContentSource content, string path, uint layer, uint mask,
        IReadOnlyList<FalloutBodyPart> parts, FalloutAuthoredRagdoll? authored = null)
        => Prepare(actor, skeleton, new RuntimeNativeRagdollStateOwner.Placed(state), content, path, layer, mask, parts, authored);

    internal static RuntimeNativeActorRagdoll Prepare(Node3D actor, RuntimeNativeNifSkeleton skeleton,
        RuntimeNativeRagdollStateOwner state, RuntimeLiveContentSource content, string path, uint layer, uint mask,
        IReadOnlyList<FalloutBodyPart> parts, FalloutAuthoredRagdoll? authored = null)
    {
        if (!content.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException("Ragdoll skeleton is absent: " + path);
        var result = new RuntimeNativeActorRagdoll
        {
            Name = "SourceDeathRagdoll",
            _skeleton = skeleton,
            _state = state,
            _parts = parts,
            _sourceHash = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant()
        };
        try
        {
            var source = skeleton.Source;
            foreach (var block in source.Blocks.Where(block => block.TypeName is "NiNode" or "NiBone" or "BSFadeNode"))
            {
                var node = source.ReadNode(block.Index);
                if (node.CollisionObject < 0) continue;
                var collision = (FalloutNifCollisionObject)source.ReadObject(node.CollisionObject);
                var body = (FalloutNifRigidBody)source.ReadObject(collision.Body);
                if (body.Mass <= 0) throw new NotSupportedException("Death ragdoll contains a massless body.");
                var built = NativeNifCollisionBuilder.Build(source, collision, skeleton.UnitsToMetres, layer);
                try
                {
                    var rigid = new RigidBody3D
                    {
                        Name = "SourceBody_" + body.Block.Index,
                        Mass = body.Mass,
                        Freeze = true,
                        TopLevel = true,
                        CollisionLayer = 0,
                        CollisionMask = mask,
                        LinearDampMode = RigidBody3D.DampMode.Replace,
                        LinearDamp = body.LinearDamping,
                        AngularDampMode = RigidBody3D.DampMode.Replace,
                        AngularDamp = body.AngularDamping,
                        PhysicsMaterialOverride = NativeHold.Keep(new PhysicsMaterial() { Friction = body.Friction, Bounce = body.Restitution }),
                        ContinuousCd = true
                    };
                    result.AddChild(rigid);
                    foreach (var shape in built.Body.GetChildren().OfType<CollisionShape3D>().ToArray())
                    {
                        built.Body.RemoveChild(shape);
                        rigid.AddChild(shape);
                    }
                    rigid.SetMeta("opennv_nif_collision_bone", node.Name);
                    rigid.SetMeta("opennv_nif_collision_body", body.Block.Index);
                    rigid.SetMeta("opennv_collision_havok_layer", built.Body.GetMeta("opennv_collision_havok_layer"));
                    rigid.SetMeta("opennv_reference_form_key", state.Reference.ToString());
                    var center = GamebryoCoordinate.ConvertVector(new(body.Center.X, body.Center.Y, body.Center.Z)) * (7 * skeleton.UnitsToMetres);
                    var bone = skeleton.BoneIndex(node.Name);
                    var entry = new Body(body.Block.Index, bone, skeleton.Node.GetBoneParent(bone), built.Body.Transform, center, rigid);
                    result._bodies.Add(entry);
                    result._bySource.Add(entry.Source, entry);
                }
                finally { built.Body.Free(); }
            }
            // A talking machine is made in one piece: with nothing loose on it, it is dead where it stands.
            // Decode and validate every reached constraint before health changes.
            var joints = result._bodies.SelectMany(body => ((FalloutNifRigidBody)source.ReadObject(body.Source)).Constraints)
                .Where(index => index >= 0 && source.IsJoint(index)).Distinct().Select(source.ReadRagdollConstraint).ToArray();
            if (joints.Any(joint => !result._bySource.ContainsKey(joint.Header.EntityA) || !result._bySource.ContainsKey(joint.Header.EntityB)))
                throw new InvalidDataException("Ragdoll joint leaves the actor's body graph.");
            result._bodies.Sort((left, right) => left.Bone.CompareTo(right.Bone));
            result.ValidateSavedSource();
            // XRGB is the nonphysical accumulation frame. Restore that same
            // source frame before publishing saved world-body poses; XRGD
            // local body transforms belong only to initial authored assembly.
            if (authored is not null) ApplyAuthoredPose(skeleton, authored, state.Ragdoll is null);
            actor.AddChild(result);
            if (!result.IsInsideTree()) throw new InvalidOperationException("Death rig did not enter the actor's live scene.");
            foreach (var body in result._bodies)
                body.Node.GlobalTransform = skeleton.Node.GlobalTransform * skeleton.Node.GetBoneGlobalPose(body.Bone) * body.Attachment;
            foreach (var joint in joints) result.BuildJoint(joint);
            result._skinMeshes = actor.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()
                .Where(mesh => mesh.Skin is not null).ToArray();
            result._partMeshes = result._skinMeshes.Where(mesh => mesh.HasMeta("opennv_nif_body_part")).ToArray();
            result.SetMeta("opennv_body_layer", layer);
            return result;
        }
        catch
        {
            result.Free();
            throw;
        }
    }

    internal static void ApplyAuthoredPose(RuntimeNativeNifSkeleton skeleton, FalloutAuthoredRagdoll authored,
        bool applyBodyPose = true)
    {
        // Validate the complete source binding before publishing any component.
        IReadOnlyList<(string Bone, FalloutAuthoredRagdollBone Pose)> bound;
        try { bound = FalloutNifAuthoredRagdoll.Bind(skeleton.Source, authored); }
        catch (InvalidDataException error)
        {
            // Laid out for another skeleton: the body falls as it stands instead.
            GD.PushWarning($"OPENNV_LAID_OUT_BODY_DIVERGENCE {error.Message}");
            return;
        }
        var poses = bound.Select(value =>
        {
            var bone = skeleton.BoneIndex(value.Bone);
            var pose = value.Pose;
            var rotation = GamebryoCoordinate.ConvertReferenceEuler(
                new(pose.RotationRadians[0], pose.RotationRadians[1], pose.RotationRadians[2]), 1).GetRotationQuaternion();
            var position = GamebryoCoordinate.ConvertVector(new(pose.Position[0], pose.Position[1], pose.Position[2])) * skeleton.UnitsToMetres;
            if (!position.IsFinite()) throw new InvalidDataException("Authored ragdoll position exceeds native units.");
            return (Bone: bone, Position: position, Rotation: rotation);
        }).ToArray();
        (int Bone, Quaternion Rotation)? accumulation = null;
        if (authored.BipedRotation is { } angles)
        {
            if (angles.Length != 3 || angles.Any(value => !float.IsFinite(value)))
                throw new InvalidDataException("Authored XRGB requires three finite source angles.");
            // The original source writer/apply boundary treats exact zero as
            // absent. Preserve signed zero and the existing local components.
            if (angles.Any(value => value != 0))
            {
                var source = FalloutNifAuthoredRagdoll.BindAccumulationRoot(skeleton.Source);
                accumulation = (skeleton.BoneIndex(source.Name), GamebryoCoordinate.ConvertReferenceEuler(
                    new(angles[0], angles[1], angles[2]), 1).GetRotationQuaternion());
            }
        }
        if (accumulation is { } root) skeleton.Node.SetBonePoseRotation(root.Bone, root.Rotation);
        if (!applyBodyPose) return;
        foreach (var pose in poses)
        {
            skeleton.Node.SetBonePosePosition(pose.Bone, pose.Position);
            skeleton.Node.SetBonePoseRotation(pose.Bone, pose.Rotation);
        }
    }

    private void BuildJoint(FalloutNifRagdollConstraint source)
    {
        var first = _bySource[source.Header.EntityA];
        var second = _bySource[source.Header.EntityB];
        var joint = PhysicsServer3D.JointCreate();
        _joints.Add(new(source.Header.Block.Index, first, second, joint));
        var scale = _skeleton.Node.GlobalBasis.Scale;
        if (MathF.Abs(scale.X - scale.Y) > .001f || MathF.Abs(scale.X - scale.Z) > .001f)
            throw new NotSupportedException("Nonuniform ragdoll scale is unsupported.");
        Transform3D Frame(FalloutNifVector3 twist, FalloutNifVector3 plane, FalloutNifVector3 motor, FalloutNifVector3 pivot)
        {
            static Vector3 Convert(FalloutNifVector3 value) => GamebryoCoordinate.ConvertVector(new(value.X, value.Y, value.Z));
            var basis = new Basis(Convert(twist), Convert(plane), Convert(motor));
            if (MathF.Abs(MathF.Abs(basis.Determinant()) - 1) > .01f)
                throw new InvalidDataException("Source ragdoll joint axes are not orthonormal.");
            // Havok exports may carry a left-handed motor direction. Its two
            // declared rotation axes define the proper basis used by Godot.
            basis = new(basis.X.Normalized(), basis.Y.Normalized(), basis.X.Cross(basis.Y).Normalized());
            return new(basis, Convert(pivot) * (7 * _skeleton.UnitsToMetres * scale.X));
        }
        PhysicsServer3D.JointMakeGeneric6Dof(joint, first.Node.GetRid(),
            Frame(source.TwistA, source.PlaneA, source.MotorA, source.PivotA), second.Node.GetRid(),
            Frame(source.TwistB, source.PlaneB, source.MotorB, source.PivotB));
        PhysicsServer3D.JointDisableCollisionsBetweenBodies(joint, true);
        var reach = 7 * _skeleton.UnitsToMetres * scale.X;
        for (var axis = 0; axis < 3; axis++)
        {
            var index = (Vector3.Axis)axis;
            PhysicsServer3D.Generic6DofJointSetFlag(joint, index, PhysicsServer3D.G6DofJointAxisFlag.EnableLinearLimit, true);
            PhysicsServer3D.Generic6DofJointSetParam(joint, index, PhysicsServer3D.G6DofJointAxisParam.LinearLowerLimit, axis == 0 ? source.Slide.From * reach : 0);
            PhysicsServer3D.Generic6DofJointSetParam(joint, index, PhysicsServer3D.G6DofJointAxisParam.LinearUpperLimit, axis == 0 ? source.Slide.To * reach : 0);
            PhysicsServer3D.Generic6DofJointSetFlag(joint, index, PhysicsServer3D.G6DofJointAxisFlag.EnableAngularLimit, true);
            var lower = axis == 0 ? source.TwistMinimum : axis == 1 ? source.PlaneMinimum : -source.Cone;
            var upper = axis == 0 ? source.TwistMaximum : axis == 1 ? source.PlaneMaximum : source.Cone;
            PhysicsServer3D.Generic6DofJointSetParam(joint, index, PhysicsServer3D.G6DofJointAxisParam.AngularLowerLimit, lower);
            PhysicsServer3D.Generic6DofJointSetParam(joint, index, PhysicsServer3D.G6DofJointAxisParam.AngularUpperLimit, upper);
        }
        // A powered joint (a big turret's gun) holds where it stands for as long as its motor is strong enough.
        if (source.Motor is not FalloutNifPositionConstraintMotor { Enabled: true } motor) return;
        PhysicsServer3D.Generic6DofJointSetFlag(joint, Vector3.Axis.X, PhysicsServer3D.G6DofJointAxisFlag.EnableAngularMotor, true);
        PhysicsServer3D.Generic6DofJointSetParam(joint, Vector3.Axis.X, PhysicsServer3D.G6DofJointAxisParam.AngularMotorTargetVelocity, 0);
        PhysicsServer3D.Generic6DofJointSetParam(joint, Vector3.Axis.X, PhysicsServer3D.G6DofJointAxisParam.AngularDriveTorqueLimit, Mathf.Min(motor.MaximumForce, 1e6f) * reach * reach);
    }

    internal void Activate()
    {
        if (_active) return;
        if (!_state.Dead && !_state.KnockedDown) throw new InvalidOperationException("A living actor needs a knockdown owner to activate a ragdoll.");
        var saved = _state.Ragdoll;
        ValidateSavedSource();
        foreach (var body in _bodies)
        {
            var snapshot = saved?.Bodies.Single(value => value.SourceBody == body.Source);
            body.Node.GlobalTransform = snapshot is null
                ? _skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(body.Bone) * body.Attachment : ReadTransform(snapshot.Transform);
            GamebryoReferenceEnableRuntime.SetCollisionFilter(body.Node, GetMeta("opennv_body_layer").AsUInt32(), body.Node.CollisionMask);
            body.Node.Freeze = false;
            if (snapshot is not null)
            {
                body.Node.LinearVelocity = Vector(snapshot.LinearVelocity);
                body.Node.AngularVelocity = Vector(snapshot.AngularVelocity);
                body.Node.Sleeping = snapshot.Sleeping;
            }
        }
        foreach (var cut in saved?.Cuts ?? []) Sever(cut.Part, cut);
        foreach (var part in _state.SeveredParts.Where(part => !_severed.Contains(part)).ToArray())
            try { Sever(part); }
            catch (NotSupportedException error)
            {
                GD.PushWarning($"OPENNV_ACTOR_LIMB_DIVERGENCE reference={_state.Reference} part={part}: {error.Message}");
            }
        foreach (var burst in _state.BurstParts) Burst(burst);
        _active = true;
        _state.CaptureRagdoll = Capture;
        Publish();
    }

    private void ValidateSavedSource()
    {
        var saved = _state.Ragdoll;
        if (saved is not null)
        {
            saved.Validate();
            if (saved.SkeletonSha256 != _sourceHash || !saved.Bodies.Select(body => body.SourceBody).Order().SequenceEqual(_bySource.Keys.Order()))
                throw new InvalidDataException("Saved ragdoll differs from its winning source skeleton.");
        }
        // Somebody placed already in pieces is cut as they lie.
        if (saved is not null && !(saved.Cuts ?? []).Select(cut => cut.Part).Order().SequenceEqual(_state.SeveredParts.Order()))
            throw new InvalidDataException("Saved limb separation lacks its cut-time skin pose.");
    }

    internal void RequireSeverable(byte type)
    {
        var part = _parts.Single(value => value.Type == type);
        if ((part.Flags & 1) == 0) throw new NotSupportedException("Source limb is not severable.");
        var root = _skeleton.BoneIndex(part.Node);
        if (!_bodies.Any(body => DescendsFrom(body.Bone, root)))
            throw new NotSupportedException("Source limb has no physical body.");
        if (!_severed.Contains(type) && !_joints.Any(joint => DescendsFrom(joint.First.Bone, root) != DescendsFrom(joint.Second.Bone, root)))
            throw new NotSupportedException("Source limb has no remaining joint to its parent.");
        if (!_partMeshes.Any(mesh => mesh.GetMeta("opennv_nif_body_part").AsInt32() == type))
            throw new NotSupportedException("Source limb has no dismember skin partition.");
    }

    internal void Sever(byte type, FalloutRagdollCutPose? saved = null)
    {
        if (_severed.Contains(type)) return;
        RequireSeverable(type);
        var root = _skeleton.BoneIndex(_parts.Single(part => part.Type == type).Node);
        var cut = saved ?? new FalloutRagdollCutPose(type, Enumerable.Range(0, _skeleton.Node.GetBoneCount())
            .Select(bone => WriteTransform(_skeleton.Node.GetBoneGlobalPose(bone))).ToArray());
        RuntimeNativeDismemberSkin.Separate(_skinMeshes, _skeleton.Node, type, root, cut.Bones.Select(ReadTransform).ToArray());
        foreach (var joint in _joints.Where(joint => DescendsFrom(joint.First.Bone, root) != DescendsFrom(joint.Second.Bone, root)).ToArray())
        {
            PhysicsServer3D.JointDisableCollisionsBetweenBodies(joint.Handle, false);
            PhysicsServer3D.FreeRid(joint.Handle);
            _joints.Remove(joint);
        }
        _severed.Add(type);
        _cuts.Add(cut);
        foreach (var mesh in _partMeshes)
            mesh.Visible = mesh.GetMeta("opennv_nif_authored_visible", true).AsBool() &&
                FalloutNifHardwareSkin.VisibleAfterSevering(checked((ushort)mesh.GetMeta("opennv_nif_body_part").AsInt32()), _severed);
        foreach (var body in _bodies) body.Node.Sleeping = false;
    }

    private readonly List<int> _burst = [];

    /// <summary>What has burst is no longer there: neither to be seen nor to be bumped into.</summary>
    internal void Burst(byte type)
    {
        _shownAtRest = false;
        var root = _skeleton.BoneIndex(_parts.Single(part => part.Type == type).Node);
        // Of a burst trunk the severed limbs remain. A body without separate parts goes altogether.
        var trunk = type == 0 && _severed.Count != 0;
        var kept = trunk ? _severed.Select(limb => _skeleton.BoneIndex(_parts.Single(part => part.Type == limb).Node)).ToArray() : [];
        if (trunk) foreach (var mesh in _partMeshes)
        {
            if (mesh.GetMeta("opennv_nif_body_part").AsInt32() is 0 or (>= 200 and < 1000) or >= 1000) mesh.SetMeta("opennv_nif_authored_visible", mesh.Visible = false);
        }
        else _burst.Add(type == 0 ? 0 : root);
        foreach (var body in _bodies.Where(body => (type == 0 || DescendsFrom(body.Bone, root)) && !kept.Any(limb => DescendsFrom(body.Bone, limb))))
            GamebryoReferenceEnableRuntime.SetCollisionFilter(body.Node, 0, body.Node.CollisionMask);
    }

    private bool DescendsFrom(int bone, int parent)
    {
        for (var current = bone; current >= 0; current = _skeleton.Node.GetBoneParent(current))
            if (current == parent) return true;
        return false;
    }

    internal void AddSeparationVelocity(byte type, float gameUnitsPerSecond)
    {
        if (!_active || !_severed.Contains(type)) throw new InvalidOperationException("Limb velocity requires an active severed body.");
        if (!float.IsFinite(gameUnitsPerSecond) || gameUnitsPerSecond < 0) throw new InvalidDataException("Severed limb velocity is invalid.");
        var root = _skeleton.BoneIndex(_parts.Single(part => part.Type == type).Node);
        var origin = (_skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(root)).Origin;
        var outward = origin - GetParent<Node3D>().GlobalPosition;
        _lastSeparationVelocity = outward.Normalized() * (gameUnitsPerSecond * _skeleton.UnitsToMetres);
        foreach (var body in _bodies)
            if (DescendsFrom(body.Bone, root))
            {
                body.Node.LinearVelocity += _lastSeparationVelocity;
                body.Node.Sleeping = false;
            }
    }

    // A nail or a spike takes what it shot off along with it and holds it to the first wall.
    private readonly List<(byte Part, RigidBody3D Held, Vector3 Way, float Left)> _nailed = [];
    private const float NailedSpeed = 30;

    internal void Nail(byte type, Vector3 way, float reach)
    {
        if (!_active || !_severed.Contains(type) || _nailed.Any(row => row.Part == type) || way.IsZeroApprox()) return;
        var root = _skeleton.BoneIndex(_parts.Single(part => part.Type == type).Node);
        var limb = _bodies.Where(body => DescendsFrom(body.Bone, root)).ToArray();
        if (limb.Length == 0) return;
        foreach (var body in limb)
        {
            body.Node.LinearVelocity = way.Normalized() * NailedSpeed;
            body.Node.Sleeping = false;
        }
        _nailed.Add((type, limb[0].Node, way.Normalized(), reach));
        SetPhysicsProcess(true);
    }

    public override void _PhysicsProcess(double delta)
    {
        for (var index = _nailed.Count - 1; index >= 0; index--)
        {
            var (part, held, way, left) = _nailed[index];
            var step = NailedSpeed * (float)delta;
            var from = held.GlobalPosition;
            var query = NativeRays.Between(from, from + way * (step + .1f), held.CollisionMask);
            query.Exclude = [.. _bodies.Select(body => body.Node.GetRid())];
            var wall = held.GetWorld3D().DirectSpaceState.IntersectRay(NativeHold.Keep(query));
            left -= step;
            if (wall.Count != 0 && wall["collider"].AsGodotObject() is StaticBody3D)
            {
                held.GlobalPosition = wall["position"].AsVector3() - way * .05f;
                held.LinearVelocity = held.AngularVelocity = Vector3.Zero;
                held.Freeze = true;
                _nailed.RemoveAt(index);
                continue;
            }
            if (left <= 0)
            {
                _nailed.RemoveAt(index);
                continue;
            }
            held.LinearVelocity = way * NailedSpeed;
            _nailed[index] = (part, held, way, left);
        }
        if (_nailed.Count == 0) SetPhysicsProcess(false);
    }

    // A body that has come to rest and has been shown so needs no more looking after until something stirs it.
    private bool _shownAtRest;

    public override void _Process(double delta)
    {
        if (!_active) return;
        var atRest = _bodies.All(body => body.Node.Sleeping || body.Node.Freeze);
        if (!atRest || !_shownAtRest) Publish();
        _shownAtRest = atRest;
    }

    internal void PublishCurrentPose()
    {
        if (_active) Publish();
    }

    private void Publish()
    {
        var inverse = _skeleton.Node.GlobalTransform.AffineInverse();
        foreach (var bone in _burst) _skeleton.Node.SetBonePoseScale(bone, Vector3.One);
        foreach (var body in _bodies)
        {
            var target = inverse * body.Node.GlobalTransform * body.Attachment.AffineInverse();
            _skeleton.Node.SetBonePose(body.Bone, body.Parent < 0 ? target : _skeleton.Node.GetBoneGlobalPose(body.Parent).AffineInverse() * target);
        }
        // Everything that hangs on the bone goes with it, faces and hats included.
        foreach (var bone in _burst) _skeleton.Node.SetBonePoseScale(bone, Vector3.One * .0001f);
    }

    internal FalloutActorRagdollState Capture() => new(_sourceHash, _bodies.Select(body => new FalloutRagdollBodyState(body.Source,
        WriteTransform(body.Node.Transform), WriteVector(body.Node.LinearVelocity), WriteVector(body.Node.AngularVelocity), body.Node.Sleeping)).ToArray(), _cuts.ToArray());

    public override void _ExitTree()
    {
        if (_active && _state.CaptureRagdoll == Capture)
        {
            _retiredCapture = Capture();
            _retiredCapture.Validate();
            _state.Ragdoll = _retiredCapture;
            _state.CaptureRagdoll = null;
        }
        foreach (var joint in _joints) PhysicsServer3D.FreeRid(joint.Handle);
        _joints.Clear();
    }

    private static float[] WriteVector(Vector3 value) => [value.X, value.Y, value.Z];
    private static Vector3 Vector(float[] value) => new(value[0], value[1], value[2]);
    private static float[] WriteTransform(Transform3D value) => [value.Basis.X.X, value.Basis.X.Y, value.Basis.X.Z,
        value.Basis.Y.X, value.Basis.Y.Y, value.Basis.Y.Z, value.Basis.Z.X, value.Basis.Z.Y, value.Basis.Z.Z,
        value.Origin.X, value.Origin.Y, value.Origin.Z];
    private static Transform3D ReadTransform(float[] value)
    {
        var result = new Transform3D(new(value[0], value[1], value[2]), new(value[3], value[4], value[5]),
            new(value[6], value[7], value[8]), new(value[9], value[10], value[11]));
        if (MathF.Abs(result.Basis.Determinant()) < .0001f) throw new InvalidDataException("Saved ragdoll transform is singular.");
        return result;
    }
}
