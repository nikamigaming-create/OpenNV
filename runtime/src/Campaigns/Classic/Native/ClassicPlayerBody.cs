using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Approved custom identity on one owned skinned body. Classic state remains the owner.</summary>
internal sealed partial class ClassicPlayerBody : Node3D
{
    private FalloutPluginStack _records = null!;
    private RuntimeLiveContentSource? _ownedSource;
    private RuntimeLiveContentSource _source = null!;
    private FalloutPluginStack _appearanceRecords = null!;
    private RuntimeNativeNpc _actor = null!;
    private RuntimeNativeNifAnimation _idle = null!, _walk = null!;
    private RuntimeNativeNifAnimation? _heldPose;
    private RuntimeNativeNifAnimation? _heldGrip;
    private double _idleSeconds;
    private Node3D? _station;

    /// <summary>The name of the seat or surroundings that belong to this person; empty for everybody who has none.</summary>
    internal string Station { get; set; } = "";
    internal void AttachStation(Node3D assembly)
    {
        _station = assembly;
        AddChild(assembly);
        assembly.Basis = _actor.Basis.Orthonormalized();
    }
    private ClassicHumanoidShape? _shape;
    internal void ConfigureShape(float shoulders, float waist, ClassicBuild? build = null)
    {
        _shape = new ClassicHumanoidShape(_actor.Skeleton, shoulders, waist, build);
        SetMeta("classic_body_proportions", new Vector2(shoulders, waist));
    }
    internal RuntimeNativeNpc Actor => _actor;
    internal ClassicSkin? Skin { get; private set; }
    internal ClassicWalkSounds CreateWalkSounds(ClassicSoundSettings mix) => new(this, _source, _walk, mix);

    internal RuntimeNativePlayerActor TrackedArms() =>
        new(_appearanceRecords, _source, _actor.Appearance, null, true,
            RuntimeConfiguration.Load().World.GameUnitsToMeters, new Color(.22f, .24f, .22f));

    internal void Configure(ClassicAppearanceDraft appearance, string appearanceRoot)
    {
        Name = "ClassicApprovedPlayerBody";
        var source = _ownedSource = RuntimeLiveContentSource.Open(appearanceRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
        if (appearance.AppearanceStackId != source.StackId) throw new InvalidDataException("Approved character uses a different appearance source.");
        _records = FalloutPluginStack.Load(source.PluginSources);
        var contract = FalloutNativeRaceSexResolver.Resolve(_records);
        FalloutNativeRaceSexResolver.Validate(contract, appearance.Character);
        // This donor has the unarmored jumpsuit silhouette. It supplies meshes,
        // never classic equipment or armor values.
        var outfit = FalloutDialogueTopic.Find(_records, "ARMO", "VaultSuit101");
        var state = FalloutNativeCharacterCreation.ActorState(_records, contract.Player, appearance.Character);
        var resolved = FalloutNpcAppearanceResolver.Resolve(_records, contract.Player, equippedArmor: [outfit.FormKey], appearanceState: state);
        Configure(source, _records, resolved);
        SetMeta("appearance_identity", System.Text.Json.JsonSerializer.Serialize(appearance));
        SetMeta("clothing_donor", outfit.FormKey.ToString());
        SetMeta("unbound", "retail-stride-and-turn-blending");
    }

    internal void Configure(RuntimeLiveContentSource source, FalloutPluginStack records, FalloutNpcAppearance resolved, ClassicPropPalette[]? palette = null, string? idle = null, ClassicOwnOutfit[]? ours = null, string? glows = null, string? paint = null,
        Func<RuntimeNativeNifSkeleton, Node3D>? sculpted = null, Func<RuntimeNativeNifSkeleton, Node3D>? head = null)
    {
        _source = source;
        _appearanceRecords = records;
        var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
        var wardrobe = new ClassicOwnClothes(ours ?? []);
        var faceMarks = paint is null ? null : GD.Load<Texture2D>($"res://assets/classic/people/{paint}.png") ?? throw new FileNotFoundException("Face paint is absent: " + paint);
        _actor = RuntimeNativeNpc.Create(resolved, source, units, (npc, part, nif, geometry) =>
        {
            wardrobe.Notice(part, nif, geometry);
            var made = ClassicPropMaterials.Surface(
                ClassicVaultSuit.Numbered(NativeNpcMaterial.Resolve(npc, part, nif, geometry, records, new Color(0.22f, 0.24f, 0.22f), source), nif, geometry, source), nif, geometry, palette);
            if (faceMarks is not null && part.Role == "head") made = ClassicSurfaceLighting.Painted(made, faceMarks);
            return glows is null ? made : ClassicSurfaceLighting.Glowing(made, Color.FromHtml(glows));
        });
        wardrobe.Dress(_actor);
        AddChild(_actor);
        _actor.SetProcess(false);
        if (sculpted is not null) _actor.ReplaceBody(sculpted(_actor.Skeleton));
        if (head is not null)
        {
            var fitted = head(_actor.Skeleton);
            _actor.ReplaceHead(fitted, [.. default(ClassicMouth).Shapes.Select(row => row.Shape)]);
            Skin = ClassicSkin.For(fitted);
        }
        _actor.ConfigureFaceAnimation(records);
        _headSetup = () => _actor.ConfigureHeadTracking(records, source, _ => null);
        ClassicDonorPresentation.BindEnvironment(_actor, new Vector3(0.22f, 0.24f, 0.22f));
        var skeleton = resolved.SkeletonPath.Replace('\\', '/');
        var directory = skeleton[..skeleton.LastIndexOf('/')];
        _idle = Loop(directory + "/" + (idle ?? "locomotion/mtidle.kf"), false);
        _walk = Loop(directory + $"/locomotion/{(resolved.Female ? "female" : "male")}/mtforward.kf", true);
        Publish(false, 0, Vector3.Forward);
    }

    private RuntimeNativeNifAnimation Loop(string path, bool moving)
    {
        if (!_source.TryRead(path, null, out var bytes, out var identity)) throw new FileNotFoundException(path);
        var nif = FalloutNifFile.Read(bytes);
        var sequence = nif.Roots.Select(nif.ReadControllerSequence).Single();
        if (sequence.CycleType != 0 || sequence.StopTime <= sequence.StartTime) throw new InvalidDataException("Classic donor requires a complete locomotion loop.");
        Action<FalloutNifAnimationSample>? root = moving ? sample =>
        {
            if (sample.Translation is not { } gone || sample.Scale is { } scale && scale != 1 ||
                sample.Rotation is { } rotation && (rotation.X != 0 || rotation.Y != 0 || rotation.Z != 0 || rotation.W != 1))
                throw new NotSupportedException("Classic donor root has unbound rotation or scale.");
            // The complete root channel is consumed here. Source classic
            // hex motion replaces its translation; no second walk is added.
            _gone = new(gone.X, gone.Y, gone.Z);
        }
        : null;
        var animation = new RuntimeNativeNifAnimation(nif, sequence, _actor.Skeleton, accumulationRoot: root);
        if (animation.UnboundChannels.Count != 0) throw new NotSupportedException("Classic donor has unbound animation channels: " +
            string.Join("; ", animation.UnboundChannels.Select(row => row.Reason)));
        _actor.Skeleton.Node.SetBonePose(_actor.Skeleton.BoneIndex(sequence.TargetName), Transform3D.Identity);
        SetMeta(moving ? "walk_source" : "idle_source", identity);
        return animation;
    }

    /// <summary>Time that passes for somebody whose pose is not wanted this frame.</summary>
    internal void Wait(double delta) => _idleSeconds += delta;
    internal void Publish(bool moving, double phase, Vector3 facing, double? talkDelta = null)
    {
        RestorePortrait();
        _actor.RestoreAuthoredHeadPose();
        Unblend();
        Unpose();
        _shape?.Restore();
        _gesturing?.Restore();
        var animation = Going(moving);
        var duration = animation.Sequence.StopTime - animation.Sequence.StartTime;
        if (moving) _idleSeconds = 0;
        else if (IsInsideTree()) _idleSeconds += talkDelta ?? GetProcessDeltaTime();
        var seconds = animation.Sequence.StartTime + (moving ? (float)(phase % 1) * duration : (float)(_idleSeconds % duration));
        if (SittingForPortrait && !moving && talkDelta.HasValue) seconds = animation.Sequence.StartTime;
        Layer(animation, seconds, moving);
        var lies = Gait == ClassicGait.Lie;
        if (lies) Straighten(moving, phase);
        Gesture(moving || lies || SittingForPortrait);
        _shape?.Apply();
        Pose();
        Blend(talkDelta ?? (IsInsideTree() ? GetProcessDeltaTime() : 0));
        if (facing.LengthSquared() > 0)
        {
            var desired = Basis.LookingAt(facing.Normalized(), Vector3.Up);
            if (_turning && !moving)
            {
                var current = _actor.Basis.Orthonormalized();
                var angle = current.GetRotationQuaternion().AngleTo(desired.GetRotationQuaternion());
                var step = 7f * (float)(talkDelta ?? GetProcessDeltaTime());
                if (angle > step && angle > .001f) desired = current.Slerp(desired, step / angle);
                else _turning = talkDelta.HasValue;
            }
            if (moving) _turning = false;
            _actor.Basis = desired.Scaled(_actor.Scale);
        }
        if (talkDelta.HasValue) _actor.AdvanceFaceAnimation(talkDelta.Value);
        else LetGo(GetProcessDeltaTime());
        if (_station is not null)
        {
            _station.Visible = !moving;
            _station.Basis = _actor.Basis.Orthonormalized();
        }
        SetMeta("classic_pose_moving", moving);
        SetMeta("classic_pose_phase", phase);
        SetMeta("classic_pose_facing", facing);
        SetMeta("classic_pose_clip", animation.Sequence.Name);
        SetMeta("classic_pose_seconds", seconds);
    }

    /// <summary>Straps something on where it goes with a bone. The turn and the way from the bone are those of the standing body, which looks along its own forward axis.</summary>
    internal void Wear(Node3D thing, string bone, Basis turn, Vector3 from)
    {
        var skeleton = _actor.Skeleton.Node;
        var number = _actor.Skeleton.BoneIndex(bone);
        var socket = new BoneAttachment3D { Name = "Worn" + thing.Name, BoneIdx = number };
        var standing = GlobalTransform.AffineInverse() * skeleton.GlobalTransform * skeleton.GetBoneGlobalPose(number);
        thing.Transform = standing.AffineInverse() * new Transform3D(turn, standing.Origin + from);
        skeleton.AddChild(socket);
        socket.AddChild(thing);
    }

    internal ClassicHeldItem? HeldItem { get; private set; }
    private Func<string, Node3D?>? _ownModels;
    /// <summary>The held thing once more, laid as it lies in this hand, for the hands seen in a headset.</summary>
    internal (ClassicHeldItem Item, Node3D Model, Node3D? Other)? HeldCopy()
    {
        if (HeldItem is not { } item || _ownModels?.Invoke(item.Model) is not { } model) return null;
        if (item.Pose is null) model.Transform = item.InPalm(left: false);
        var other = item.Other is { } second ? _ownModels(second) : null;
        if (other is not null) other.Transform = item.InPalm(left: true);
        return (item, model, other);
    }

    internal void BindHeldItem(RuntimeLiveContentSource source, ClassicHeldItem item, Func<string, Node3D?>? own = null)
    {
        HeldItem = item;
        _ownModels = own;
        byte[] Read(string path) => source.TryRead(path, null, out var bytes, out _) ? bytes : throw new FileNotFoundException(path);
        if (item.Pose is null)
        {
            BindInPalm(item, Read, own ?? throw new InvalidDataException("Fist items need our own models."));
            return;
        }
        _ = _actor.Skeleton.BoneIndex(item.Socket);
        var file = FalloutNifFile.Read(Read(item.Pose));
        var sequence = file.Roots.Select(file.ReadControllerSequence).Single();
        var made = own?.Invoke(item.Model);
        var nif = made is null ? FalloutNifFile.Read(Read(item.Model)) : null;
        var skeleton = _actor.Skeleton;
        var declared = nif?.Blocks.Where(block => block.TypeName is "NiNode" or "NiTriShape" or "NiTriStrips")
            .Select(block => nif.ReadObject(block.Index) is FalloutNifNode node ? node.Name : nif.ReadGeometry(block.Index).Name)
            .ToHashSet(StringComparer.Ordinal);
        var model = made ?? RuntimeNativeNifMeshBuilder.Build(nif!, skeleton.UnitsToMetres,
            externalTransformTargets: declared, contentSource: source).Root;
        var committed = false;
        List<BoneAttachment3D> attachments = [];
        try
        {
            if (nif is not null)
            {
                ClassicDonorPresentation.Prepare(model);
                ClassicDonorPresentation.BindEnvironment(model, new Vector3(.22f, .24f, .22f));
            }
            var objects = model.FindChildren("*", "", true, false).OfType<Node3D>().Prepend(model)
                .Where(node => node.HasMeta("opennv_nif_source_name")).ToArray();
            var targets = objects.Select(node => node.GetMeta("opennv_nif_source_name").AsString()).ToHashSet(StringComparer.Ordinal);
            if (nif is not null) foreach (var mesh in objects.OfType<MeshInstance3D>())
            {
                if (!mesh.HasMeta("opennv_nif_geometry_block")) continue;
                var geometry = nif.ReadGeometry(mesh.GetMeta("opennv_nif_geometry_block").AsInt32());
                var materials = Enumerable.Range(0, mesh.Mesh.GetSurfaceCount()).Select(mesh.GetActiveMaterial).Distinct().ToArray();
                foreach (var property in geometry.Properties.Where(index => index >= 0).Select(nif.ReadObject))
                    skeleton.MaterialChannels.Add(geometry.Name, nif, property, materials, owner: model);
            }
            if (nif is not null) NativeActorWeaponAttachment.BindBodyAttachments(nif, skeleton, objects, attachments);
            RuntimeNativeNifAnimation Clip(FalloutNifFile owner, FalloutNifControllerSequence clip) =>
                new(owner, clip, skeleton, link => NativeActorWeaponAttachment.BindModelChannel(owner, link, objects, skeleton.UnitsToMetres),
                    externalObjectTargets: targets);
            var pose = Clip(file, sequence);
            if (pose.UnboundChannels.Count != 0) throw new NotSupportedException("Held-item pose has unbound skeleton channels: " +
                string.Join("; ", pose.UnboundChannels.Select(row => row.Source.NodeName + ": " + row.Reason)));
            RuntimeNativeNifAnimation? grip = null;
            if (item.Grip is { } gripPath)
            {
                var gripFile = FalloutNifFile.Read(Read(gripPath));
                grip = Clip(gripFile, gripFile.Roots.Select(gripFile.ReadControllerSequence).Single());
                if (grip.UnboundChannels.Count != 0) throw new NotSupportedException("Held item grip has unbound source channels.");
            }
            if (_crouch is not null)
            {
                var low = FalloutNifFile.Read(Read(Crouched(item.Pose)));
                _heldLow = Clip(low, low.Roots.Select(low.ReadControllerSequence).Single());
            }
            var socket = new BoneAttachment3D { Name = "ClassicHeldItemSocket", BoneIdx = _actor.Skeleton.BoneIndex(item.Socket) };
            _actor.Skeleton.Node.AddChild(socket);
            socket.AddChild(model);
            committed = true;
            _sockets.Add(socket);
            _heldPose = pose;
            _heldGrip = grip;
            SetMeta("held_body_attachments", attachments.Select(part => part.BoneName.ToString()).ToArray());
            SetMeta("held_source_targets", targets.Order(StringComparer.Ordinal).ToArray());
            SetMeta("held_absent_source_targets", pose.AbsentSourceTargets.Select(row => row.NodeName).Distinct().ToArray());
            SetMeta("classic_held_item", item.Pid);
            SetMeta("held_model", item.Model);
            SetMeta("held_pose", item.Pose);
            if (item.Grip is { } selectedGrip) SetMeta("held_grip", selectedGrip);
        }
        finally
        {
            if (!committed)
            {
                foreach (var attachment in attachments) attachment.Free();
                model.Free();
            }
        }
    }

    private readonly Dictionary<int, Transform3D> _curled = [];

    // Worn or palmed: laid in the hand itself. Only the fingers close, as in the later games' own fist, so the arms stay with walking and blows.
    private void BindInPalm(ClassicHeldItem item, Func<string, byte[]> read, Func<string, Node3D?> own)
    {
        const string Fist = "meshes/characters/_male/h2haim.kf";
        var skeleton = _actor.Skeleton;
        var hand = skeleton.BoneIndex(item.Socket);
        _ = skeleton.BoneIndex("Bip01 L Hand");
        var file = FalloutNifFile.Read(read(Fist));
        var sequence = file.Roots.Select(file.ReadControllerSequence).Single();
        var before = Enumerable.Range(0, skeleton.Node.GetBoneCount()).Select(skeleton.Node.GetBonePose).ToArray();
        // The same clip also moves the parts of the later games' own power fists, which are not here.
        new RuntimeNativeNifAnimation(file, sequence, skeleton, externalObjectTargets: new HashSet<string>()).ApplySourceTime(sequence.StopTime);
        for (var bone = 0; bone < before.Length; bone++)
        {
            var name = skeleton.Node.GetBoneName(bone);
            var finger = name.Contains("Finger", StringComparison.Ordinal) || name.Contains("Thumb", StringComparison.Ordinal);
            if (finger && (name.StartsWith("Bip01 R", StringComparison.Ordinal) || item.Other is not null)) _curled[bone] = before[bone].InterpolateWith(skeleton.Node.GetBonePose(bone), item.Curl);
            skeleton.Node.SetBonePose(bone, before[bone]);
        }
        void Lay(string name, string path, int bone, bool left)
        {
            var model = own(path) ?? throw new FileNotFoundException(path);
            model.Transform = item.InPalm(left);
            var socket = new BoneAttachment3D { Name = name, BoneIdx = bone };
            skeleton.Node.AddChild(socket);
            _sockets.Add(socket);
            socket.AddChild(model);
        }
        Lay("ClassicHeldItemSocket", item.Model, hand, false);
        if (item.Other is { } other) Lay("ClassicOtherHandSocket", other, skeleton.BoneIndex("Bip01 L Hand"), true);
        if (item.Covers) foreach (var part in _actor.FindChildren("*", "", true, false).OfType<Node3D>().Where(node => node.HasMeta("opennv_source_part")))
            if (part.GetMeta("opennv_source_part").AsString() is var role && (role == "hand-right" || role == "hand-left" && item.Other is not null))
            {
                part.Visible = false;
                _covered.Add(part);
            }
        SetMeta("held_body_attachments", System.Array.Empty<string>());
        SetMeta("held_source_targets", System.Array.Empty<string>());
        SetMeta("held_absent_source_targets", System.Array.Empty<string>());
        SetMeta("classic_held_item", item.Pid);
        SetMeta("held_model", item.Model);
    }

    public override void _ExitTree()
    {
        _records?.Dispose();
        _ownedSource?.Dispose();
    }
}
