using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativePlayerActor
{
    private NativeXrArm? _xrLeftArm, _xrRightArm;
    private NativeXrLeg? _xrLeftLeg, _xrRightLeg;
    private NativeXrSpine? _xrSpine;
    private Basis? _xrBodyHeading;
    private Vector3? _xrGroundOrigin;
    internal string? XrBodyPoseError => _xrSpine is { HeadErrorMeters: > .01f }
        ? "Tracked head exceeds the grounded spine's anatomical reach."
        : _xrLeftLeg is { FootErrorMeters: > .01f } || _xrRightLeg is { FootErrorMeters: > .01f }
            ? "Tracked pelvis exceeds a source foot target's anatomical reach." : null;
    internal void SetTrackedBodyFrame(Basis heading, Vector3 groundOrigin)
    {
        _xrBodyHeading = heading;
        _xrGroundOrigin = groundOrigin;
    }
    internal NativeXrArm XrLeftArm => _xrLeftArm ?? throw new InvalidOperationException("Left tracked arm is unbound.");
    internal NativeXrArm XrRightArm => _xrRightArm ?? throw new InvalidOperationException("Right tracked arm is unbound.");
    internal bool XrRightContactReached => _xrRightArm is { WristErrorMeters: <= .001f };
    internal string? XrContactPoseError => _xrLeftArm is { WristErrorMeters: > .001f } || _xrRightArm is { WristErrorMeters: > .001f }
        ? "Physical wrist exceeds anatomical reach; body/contact motion response is unbound." : null;
    internal Transform3D? XrSupportGrip { get; private set; }
    private Vector3 _xrEyeInActor;
    private int[] _xrTorsoBones = [];
    private int[]? _xrTorsoSourceBones;
    private (int Bone, Transform3D Pose)? _xrWeaponHold;
    private Transform3D? _xrHeadFromEye;
    internal Transform3D? TrackedHeadEyeFrame => _xrHeadFromEye is { } offset
        ? Skeleton.Node.GlobalTransform * Skeleton.Node.GetBoneGlobalPose(Skeleton.BoneIndex("Bip01 Head")) * offset : null;
    internal void SetXrInteraction(bool pointing)
    {
        if (_weaponAttachment is not null) _weaponAttachment.Visible = !_first && !_drawn || _drawn && !pointing;
    }
    internal object XrHandState => new
    {
        owner = GetInstanceId(),
        skeleton = Skeleton.Node.GetInstanceId(),
        left = _xrLeftArm?.State,
        right = _xrRightArm?.State,
        sourceEyeInActor = new[] { _xrEyeInActor.X, _xrEyeInActor.Y, _xrEyeInActor.Z },
        headErrorMeters = _xrSpine?.HeadErrorMeters,
        error = XrBodyPoseError,
        legs = _xrLeftLeg is null ? null : new
        {
            leftFootErrorMeters = _xrLeftLeg.FootErrorMeters,
            rightFootErrorMeters = _xrRightLeg!.FootErrorMeters,
            policy = "source-animated-foot-targets;tracked-pelvis;room-scale-stepping-and-slope-adaptation-unbound"
        },
        devices = Actor.Appearance.Models.Count(part => (part.BipedSlots & 64) != 0)
    };

    /// <summary>What tracked hands hold that is not a record of these games.</summary>
    internal Node3D? TrackedItem { get; private set; }

    /// <summary>
    /// Closes the right hand round a model of ours the way the named first-person clips hold such a weapon, or as a fist.
    /// The model points along its own X with Y up.
    /// </summary>
    internal void EnableTrackedArms(Node3D item, string? hold, string? grip, string socket, Node3D? other = null, bool covers = false,
        Vector3 seat = default, Vector3? trigger = null)
    {
        if (TrackedItem is not null || Weapon is not null) throw new InvalidOperationException("The tracked hand is already full.");
        var bone = Skeleton.BoneIndex(socket);
        // The original shoulders a rifle with the wrist bent further than a wrist goes when the gun is simply pointed. A gun that is fitted to the
        // palm by its own measure is held as an assault rifle is, straight ahead of the hand.
        if (trigger is not null && (hold is "2hraim" or "2hlaim"))
        {
            hold = "2haaim";
            grip = null;
            if (item.GetChildCount() > 0 && item.GetChild(0) is Node3D tipped) tipped.Basis = new Basis(Vector3.Right, -Mathf.Pi / 2).Scaled(tipped.Basis.Scale);
        }
        var pose = Clip(hold ?? "h2haim");
        pose.ApplySourceTime(pose.Sequence.StartTime);
        if (grip is not null && ClipExists(grip))
        {
            var fingers = Clip(grip);
            fingers.ApplySourceTime(fingers.Sequence.StartTime);
        }
        void Attach(string name, int at, Node3D model)
        {
            var hand = new BoneAttachment3D { Name = name, BoneIdx = at };
            Skeleton.Node.AddChild(hand);
            hand.AddChild(model);
        }
        Attach("TrackedItemSocket", bone, item);
        TrackedItem = item;
        if (other is not null) Attach("TrackedOtherSocket", Skeleton.BoneIndex("Bip01 L Hand"), other);
        if (covers) foreach (var part in FindChildren("*", "", true, false).OfType<Node3D>().Where(node => node.HasMeta("opennv_source_part")))
            if (part.GetMeta("opennv_source_part").AsString() is var role && (role == "hand-right" || role == "hand-left" && other is not null)) part.Visible = false;
        if (hold is null)
        {
            EnableTrackedArms();
            return;
        }
        var lies = Skeleton.Node.GetBoneGlobalPose(bone).Basis * item.Basis;
        if (item.GetChildCount() > 0 && item.GetChild(0) is Node3D inner) lies *= inner.Basis;
        lies = lies.Orthonormalized();
        var ahead = -lies.X;
        var up = lies.Y;
        EnableTrackedArms(null, new Basis(up.Cross(ahead), up, ahead), socket == "Weapon" ? bone : null);
        // The authored hold fits another gun. This one is moved into the palm by its own measure, and the fingers close on it.
        var within = item.GetChildCount() > 0 && item.GetChild(0) is Node3D first ? first.Transform : Transform3D.Identity;
        item.Position += (item.Basis * within.Basis).Orthonormalized() * seat;
        _xrRightArm!.Grasp = _xrRightArm.Close(new(MeshesIn(item).Select(row => (row.Mesh, HeldInHand() * row.Place))), true, trigger: trigger is { } pull ? HeldInHand() * within * pull : null,
            ahead: (HeldInHand() * within).Basis.X.Normalized());
    }

    private Transform3D HeldInHand() => Skeleton.Node.GetBoneGlobalPose(Skeleton.BoneIndex("Bip01 R Hand")).AffineInverse() *
        Skeleton.Node.GetBoneGlobalPose(TrackedItem!.GetParent<BoneAttachment3D>().BoneIdx) * TrackedItem.Transform;

    /// <summary>How far the held gun has to move, along its own axes, for the palm to lie against it, the fingers to reach round it and the
    /// forefinger to find the trigger. Slow: it is worked out once for each gun and kept with the gun's handling.</summary>
    internal Vector3 BestSeat(Vector3 trigger)
    {
        var inside = TrackedItem!.GetChildCount() > 0 && TrackedItem.GetChild(0) is Node3D first ? first.Transform : Transform3D.Identity;
        var now = HeldInHand();
        var axes = (now * inside).Basis.Orthonormalized();
        var meshes = MeshesIn(TrackedItem).ToArray();
        var best = float.MinValue;
        var result = Vector3.Zero;
        for (var x = -.036f; x <= .009f; x += .006f)
            for (var y = -.01f; y <= .06f; y += .005f)
            {
                // The trigger has to come to the height of the finger that pulls it.
                if (MathF.Abs((new Transform3D(axes, axes * new Vector3(x, y, 0)) * Vector3.Zero + now * inside * trigger).Y - .044f) > .0061f) continue;
                for (var z = -.008f; z <= .009f; z += .004f)
                {
                    var solid = new NativeXrSolid(meshes.Select(row => (row.Mesh, new Transform3D(Basis.Identity, axes * new Vector3(x, y, z)) * now * row.Place)));
                    var score = _xrRightArm!.Fits(solid);
                    if (score > best) (best, result) = (score, new(x, y, z));
                }
            }
        return result;
    }

    /// <summary>Every mesh of a model with its place in it.</summary>
    internal static IEnumerable<(Mesh Mesh, Transform3D Place)> MeshesIn(Node3D model)
    {
        foreach (var mesh in model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Concat(model is MeshInstance3D own ? [own] : []))
        {
            var place = Transform3D.Identity;
            for (Node? node = mesh; node != model; node = node!.GetParent()) if (node is Node3D step) place = step.Transform * place;
            // A shape no surface was given is not there for a hand either.
            if (mesh.Mesh is { } shape && mesh.GetActiveMaterial(0)?.HasMeta("opennv_nif_no_render_shader") != true) yield return (shape, place);
        }
    }

    internal NativeXrArm? LeftTrackedArm => _xrLeftArm;
    internal bool XrArmsReady => _xrLeftArm is not null && _xrRightArm is not null;

    internal void EnableTrackedArms(RuntimeNativePlayerActor? firstPersonSource = null) => EnableTrackedArms(firstPersonSource, null, null);

    private void EnableTrackedArms(RuntimeNativePlayerActor? firstPersonSource, Basis? itemAim, int? itemBone)
    {
        if (_xrLeftArm is not null) throw new InvalidOperationException("Tracked arms already have an owner.");
        var node = Skeleton.Node;
        var torso = new SortedSet<int>();
        foreach (var name in new[] { "Bip01 L UpperArm", "Bip01 R UpperArm" })
            for (var bone = node.GetBoneParent(Skeleton.BoneIndex(name)); bone >= 0; bone = node.GetBoneParent(bone)) torso.Add(bone);
        _xrTorsoBones = torso.ToArray();
        if (_first)
            _xrEyeInActor = node.Transform * node.GetBoneGlobalRest(Skeleton.BoneIndex("Camera1st")).Origin;
        else
        {
            if (firstPersonSource is not { _first: true }) throw new InvalidOperationException("World body needs the source eye-to-head frame.");
            var headFromEye = NativeXrEyeFrame.InHead(Actor);
            _xrHeadFromEye = headFromEye;
            _xrEyeInActor = node.Transform * (node.GetBoneGlobalRest(Skeleton.BoneIndex("Bip01 Head")) * headFromEye).Origin;
        }
        var previous = Enumerable.Range(0, node.GetBoneCount()).Select(node.GetBonePose).ToArray();
        var closed = Clip("h2haim");
        closed.ApplySourceTime(closed.Sequence.StartTime);
        var fingers = Enumerable.Range(0, node.GetBoneCount()).Select(node.GetBonePose).ToArray();
        for (var index = 0; index < previous.Length; index++) node.SetBonePose(index, previous[index]);
        _xrLeftArm = new(Skeleton, true, fingers);
        var hasMuzzle = _weaponNodes.Any(node => NativeActorWeaponAttachment.MarksMuzzle(node.GetMeta("opennv_nif_source_name", "").AsString()));
        _xrRightArm = new(Skeleton, false, fingers, hasMuzzle ? HeldAim() : itemAim);
        if (itemBone is { } held) _xrWeaponHold = (held, node.GetBonePose(held));
        if (Weapon is not null)
        {
            var bone = Skeleton.BoneIndex("Weapon");
            if (node.GetBoneParent(bone) != Skeleton.BoneIndex("Bip01 R Hand"))
                throw new NotSupportedException("Tracked weapon has no source right-hand attachment.");
            _xrWeaponHold = (bone, node.GetBonePose(bone));
        }
        if (Weapon?.AnimationGroup.StartsWith("2h", StringComparison.Ordinal) == true)
            XrSupportGrip = _xrRightArm.SourceGrip(true).AffineInverse() * _xrLeftArm.SourceGrip();
        if (_xrWeaponHold is { } weapon && node.GetBoneParent(weapon.Bone) == Skeleton.BoneIndex("Bip01 R Hand")) EaseHold(weapon.Bone, weapon.Pose);
        UseWorldColorEncoding();
    }

    // Which way the held weapon points and which side of it is up. Some makers left the mark its shots leave by lying on its side.
    private Basis HeldAim()
    {
        var marked = ProjectileTransformInSkeleton().Basis.Orthonormalized();
        var above = Skeleton.Node.GlobalBasis.Orthonormalized().Inverse() * GlobalBasis.Orthonormalized() * Vector3.Up;
        var ahead = -marked.Z;
        // One maker turned the mark round: it lies at the far end of the gun and looks back at the hand.
        var away = ProjectileTransformInSkeleton().Origin - Skeleton.Node.GetBoneGlobalPose(Skeleton.BoneIndex("Bip01 R Hand")).Origin;
        if (away.Length() > .1f && ahead.Dot(away.Normalized()) < -.7f)
        {
            ahead = -ahead;
            marked = marked.Rotated(marked.Y, Mathf.Pi);
        }
        if (marked.Y.AngleTo(above) < Mathf.Pi / 4 || ahead.Cross(above).LengthSquared() < .1f) return marked;
        return Basis.LookingAt(ahead, above);
    }

    // The gun points where the hand does, and lies in it so that a wrist can do it. The support hand's place on the gun stays as it was.
    private void EaseHold(int bone, Transform3D pose)
    {
        // Levelled at the eye's height, held before the chest, and from the hip.
        // What lies on the shoulder is held close by it, with the forearm upright.
        var turn = Weapon?.AnimationGroup == "2hl" ? _xrRightArm!.Ease(new(.2f, -.04f, -.3f), new(.2f, -.12f, -.28f), new(.22f, -.2f, -.26f)) :
            _xrRightArm!.Ease(new(.06f, .1f, -.42f), new(.08f, -.02f, -.4f), new(.14f, -.24f, -.32f));
        if (_xrRightArm.EasedDegrees < .5f) return;
        pose = turn * pose;
        _xrWeaponHold = (bone, pose);
        Skeleton.Node.SetBonePose(bone, pose);
        if (_weaponAttachment is null || _xrRightArm.EasedDegrees < 4) return;
        // The authored fingers fitted the authored hold. These close round the gun as it lies now.
        _xrRightArm.Grasp = _xrRightArm.Close(new(MeshesIn(_weaponAttachment).Select(row => (row.Mesh, pose * row.Place))), true, ahead: _xrRightArm.HeldAhead);
    }

    internal void PoseTrackedArms(double delta, Transform3D head, Transform3D left, Transform3D right,
        bool leftTracked, bool rightTracked, float leftGrip, float rightGrip, float leftTrigger, float rightTrigger,
        bool leftThumb, bool rightThumb, bool weaponHeld, Basis? rightAim = null,
        Transform3D? leftContact = null, Transform3D? rightContact = null, bool supporting = false, bool bodyPrepared = false)
    {
        if (_xrLeftArm is null || _xrRightArm is null) throw new InvalidOperationException("Tracked arms have no source binding.");
        if (!bodyPrepared) PrepareTrackedBody(head);
        // A flat reload may move the weapon relative to its animated hand.
        // Tracking owns that hand in VR: retain its authored holding transform
        // and finger grip, while the source clip still animates internal model
        // parts and supplies gameplay timing/sound events.
        if (weaponHeld && _xrWeaponHold is { } hold) Skeleton.Node.SetBonePose(hold.Bone, hold.Pose);
        // Two hands never share a place. The free one gives way, as far as it takes for them to lie side by side.
        if (leftContact is null && !supporting && rightTracked) left.Origin = Apart(left.Origin, rightContact is { } contact ? _xrRightArm.GripFromHand(contact, weaponHeld && rightAim is not null) : right);
        _xrLeftArm.Publish(left, leftTracked, delta, leftGrip, leftTrigger, leftThumb, supporting, contactHand: leftContact);
        _xrRightArm.Publish(right, rightTracked, delta, rightGrip, rightTrigger, rightThumb, weaponHeld, rightAim, rightContact);
        if (weaponHeld && rightAim is not null && _xrWeaponHold is { } gun && Skeleton.Node.GetBoneParent(gun.Bone) == Skeleton.BoneIndex("Bip01 R Hand"))
            Skeleton.Node.SetBonePose(gun.Bone, _xrRightArm.Slip * gun.Pose);
        if (_xrSpine is null && _xrHeadFromEye is { } headFromEye)
        {
            var index = Skeleton.BoneIndex("Bip01 Head");
            var target = Skeleton.Node.GlobalTransform.AffineInverse() * head * headFromEye.AffineInverse();
            var parent = Skeleton.Node.GetBoneParent(index);
            Skeleton.Node.SetBonePose(index, Skeleton.Node.GetBoneGlobalPose(parent).AffineInverse() * target);
        }
    }

    private static Vector3 Apart(Vector3 left, Transform3D right)
    {
        const float Hands = .085f;
        var along = right.Basis.Orthonormalized().Y;
        var near = Geometry3D.GetClosestPointToSegment(left, right.Origin + along * .07f, right.Origin - along * .06f);
        var away = left - near;
        var distance = away.Length();
        return distance >= Hands ? left : near + (distance < .001f ? -right.Basis.Orthonormalized().X : away / distance) * Hands;
    }

    internal void PrepareTrackedBody(Transform3D head)
    {
        Transform3D? leftFoot = null, rightFoot = null;
        Vector3? anchoredOrigin = null;
        if (_xrLeftLeg is not null && _xrGroundOrigin is { } groundOrigin && _xrBodyHeading is { } heading)
        {
            anchoredOrigin = groundOrigin - heading * new Vector3(_xrEyeInActor.X, 0, _xrEyeInActor.Z);
            var ground = new Transform3D(heading, anchoredOrigin.Value);
            leftFoot = ground * _xrLeftLeg.FootInActor;
            rightFoot = ground * _xrRightLeg!.FootInActor;
        }
        foreach (var bone in _xrTorsoBones) Skeleton.Node.SetBonePose(bone, Skeleton.Node.GetBoneRest(bone));
        var forward = -head.Basis.Z;
        forward.Y = 0;
        if (forward.LengthSquared() < .0001f) forward = -GlobalBasis.Z;
        var body = _xrBodyHeading ?? Basis.LookingAt(forward.Normalized(), Vector3.Up);
        GlobalTransform = new(body, head.Origin - body * _xrEyeInActor);
        if (leftFoot is { } groundedLeft && rightFoot is { } groundedRight)
        {
            // Horizontal head motion bends the spine above a grounded pelvis.
            var anchor = anchoredOrigin!.Value;
            var worldHead = head * _xrHeadFromEye!.Value.AffineInverse();
            var sourceHead = Skeleton.Node.Transform * Skeleton.Node.GetBoneGlobalRest(Skeleton.BoneIndex("Bip01 Head")).Origin;
            GlobalPosition = new(anchor.X, worldHead.Origin.Y - sourceHead.Y, anchor.Z);
            GlobalPosition += Vector3.Up * _xrSpine!.PelvisHeightCorrection(worldHead);
            var drop = Math.Max(_xrLeftLeg!.RequiredPelvisDrop(groundedLeft), _xrRightLeg!.RequiredPelvisDrop(groundedRight));
            GlobalPosition -= Vector3.Up * drop;
            _xrLeftLeg.Publish(groundedLeft);
            _xrRightLeg.Publish(groundedRight);
            _xrSpine!.Publish(worldHead);
        }
    }

    internal void AdoptTrackedTorso(RuntimeNativePlayerActor body)
    {
        if (!_first || !body._trackedBodyView) throw new InvalidOperationException("Attachments require the prepared full-body torso.");
        GlobalTransform = body.GlobalTransform;
        var mapping = Skeleton.Node.GlobalTransform.AffineInverse() * body.Skeleton.Node.GlobalTransform;
        _xrTorsoSourceBones ??= _xrTorsoBones.Select(bone => body.Skeleton.TryBoneIndex(Skeleton.Node.GetBoneName(bone), out var source) ? source : -1).ToArray();
        // First-person camera/looking helpers have no world-body counterpart.
        // Retain their rest locals; shared anatomical anchors get world poses.
        foreach (var bone in _xrTorsoBones) Skeleton.Node.SetBonePose(bone, Skeleton.Node.GetBoneRest(bone));
        for (var index = 0; index < _xrTorsoBones.Length; index++)
        {
            var bone = _xrTorsoBones[index];
            var source = _xrTorsoSourceBones[index];
            if (source < 0) continue;
            var pose = mapping * body.Skeleton.Node.GetBoneGlobalPose(source);
            var parent = Skeleton.Node.GetBoneParent(bone);
            Skeleton.Node.SetBonePose(bone, parent < 0 ? pose : Skeleton.Node.GetBoneGlobalPose(parent).AffineInverse() * pose);
        }
    }

    internal (string Path, Node3D Root)? WristDevice()
    {
        var matches = Actor.Appearance.Models.Select((source, index) => (source, root: Actor.Parts[index].Root))
            .Where(value => (value.source.BipedSlots & 64) != 0 && value.source.ModelPath is not null).ToArray();
        return matches.Length switch
        {
            0 => null,
            1 => (matches[0].source.ModelPath!, matches[0].root),
            _ => throw new InvalidOperationException("Equipped Pip-Boy slot has multiple presentation owners."),
        };
    }

    private void UseWorldColorEncoding()
    {
        foreach (var mesh in FindChildren("*", "", true, false).OfType<MeshInstance3D>())
            for (var index = 0; index < mesh.Mesh.GetSurfaceCount(); index++)
                if (mesh.GetActiveMaterial(index) is ShaderMaterial shader)
                {
                    if (shader.ResourceName is NativeNifLightingMaterial.ResourceIdentity or NativeFaceGenMaterial.ResourceIdentity)
                        NativeNifPointLighting.Bind(shader, [], 1, storeEncoded: false);
                    if (shader.ResourceName == NativeNifEffectMaterial.ResourceIdentity) shader.SetShaderParameter("source_store_encoded", false);
                }
    }
}
