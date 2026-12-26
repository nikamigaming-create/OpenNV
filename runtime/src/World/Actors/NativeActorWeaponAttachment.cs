using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.World.Actors;

// Both the player and native NPCs attach the equipped source object to their
// existing skeleton. There is no second character or dropped-object physics.
internal sealed partial class NativeActorWeaponAttachment
{
    internal FalloutWeaponPresentation Weapon { get; }
    internal BoneAttachment3D Attachment { get; }
    internal Node3D Root { get; }
    internal Node3D[] Nodes { get; }
    internal IReadOnlySet<string> Targets { get; }
    internal IReadOnlyList<BoneAttachment3D> BodyAttachments => _bodyAttachments;
    private readonly List<BoneAttachment3D> _bodyAttachments = [];
    private readonly float _units;

    internal static bool CanAttachSourceModel(FalloutWeaponPresentation weapon, RuntimeLiveContentSource content)
    {
        var path = weapon.Model?.ModelPath ?? throw new InvalidDataException("Equipped weapon has no source inventory model.");
        return !FalloutNifGeometryOrder.HasSkinnedGeometry(NativeOwnedNifCache.Read(content, path, out _));
    }

    internal NativeActorWeaponAttachment(FalloutWeaponPresentation weapon, RuntimeNativeNifSkeleton skeleton,
        RuntimeLiveContentSource content)
    {
        Weapon = weapon;
        _units = skeleton.UnitsToMetres;
        var model = weapon.Model ?? throw new NotSupportedException("This weapon is embedded in its source actor skeleton and cannot attach as an inventory model.");
        var path = model.ModelPath ?? throw new InvalidDataException("Equipped weapon has no source model.");
        if (!content.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException(path);
        var source = FalloutNifFile.Read(bytes);
        if (FalloutNifGeometryOrder.HasSkinnedGeometry(source))
            throw new InvalidOperationException("Skinned inventory models do not attach as ordinary weapon objects.");
        _modelResource = path;
        _modelSha256 = source.Sha256;
        var targets = source.Blocks.Where(block => block.TypeName is "NiNode" or "NiTriShape" or "NiTriStrips")
            .Select(block => source.ReadObject(block.Index) is FalloutNifNode node ? node.Name : source.ReadGeometry(block.Index).Name).ToHashSet(StringComparer.Ordinal);
        Root = RuntimeNativeNifMeshBuilder.Build(source, _units, externalTransformTargets: targets, contentSource: content).Root;
        try
        {
            // The hand says how the model lies, as a reference does for one in the world. Some makers left a turn on the root itself.
            if (source.Roots.Count == 1 && Root.GetChildCount() > 0 && Root.GetChild(0) is Node3D top)
            {
                top.SetMeta("opennv_nif_authored_root_transform", top.Transform);
                top.SetMeta("opennv_nif_root_transform_owner", "weapon-bone");
                top.Transform = Transform3D.Identity;
            }
            NativeNifCollisionBuilder.BindAnimatedAttachment(Root);
            Attachment = new() { Name = "EquippedWeapon", BoneName = "Weapon" };
            skeleton.Node.AddChild(Attachment);
            Attachment.AddChild(Root);
            Nodes = Root.FindChildren("*", "", true, false).OfType<Node3D>().ToArray();
            _sourceNodes = Root.FindChildren("*", "", true, false).ToArray();
            Targets = Nodes.Select(node => node.GetMeta("opennv_nif_source_name", "").AsString()).ToHashSet(StringComparer.Ordinal);
            BindBodyAttachments(source, skeleton, Nodes, _bodyAttachments);
            Root.VisibilityChanged += () =>
            {
                // Combat and package owners alternate their weapon models.
                // Reparented packs must follow that same model lifetime.
                foreach (var part in _bodyAttachments) part.Visible = Root.Visible;
            };
            foreach (var mesh in Nodes.OfType<MeshInstance3D>())
            {
                if (!mesh.HasMeta("opennv_nif_geometry_block")) continue;
                var geometry = source.ReadGeometry(mesh.GetMeta("opennv_nif_geometry_block").AsInt32());
                mesh.MaterialOverride = NativeNifMeshBuilder.BuildMaterial(source, geometry,
                    texturePaths: NativeNpcMaterial.Alternate(model, source, geometry));
                foreach (var property in geometry.Properties.Where(index => index >= 0).Select(source.ReadObject))
                    skeleton.MaterialChannels.Add(geometry.Name, source, property, [mesh.MaterialOverride], owner: Root);
            }
        }
        catch
        {
            foreach (var part in _bodyAttachments) part.Free();
            Root.Free();
            Attachment?.Free();
            throw;
        }
    }

    internal static void BindBodyAttachments(FalloutNifFile source, RuntimeNativeNifSkeleton skeleton,
        IEnumerable<Node3D> nodes, List<BoneAttachment3D> bodyAttachments)
    {
        // Equipped NIF subtrees can name a different anatomical parent in
        // their export metadata (heavy-weapon packs, for example). Keep their
        // authored local transforms, but bind them to that bone rather than
        // carrying the entire model on the primary hand.
        foreach (var node in nodes.Where(node => node.HasMeta("opennv_nif_block")))
        {
            if (source.ReadObject(node.GetMeta("opennv_nif_block").AsInt32()) is not FalloutNifNode authored) continue;
            var parents = authored.ExtraData.Where(index => index >= 0).Select(source.ReadObject)
                .OfType<FalloutNifStringExtraData>().Where(extra => extra.Name is "Prn" or "UPB" &&
                    skeleton.TryBoneIndex(extra.Value.Trim(), out _)).Select(extra => extra.Value.Trim()).Distinct().ToArray();
            if (parents.Length == 0 || parents is ["Weapon"]) continue;
            if (parents.Length != 1) throw new InvalidDataException("Equipped model has ambiguous anatomical parents.");
            var attachment = new BoneAttachment3D { Name = "EquippedBodyPart", BoneName = parents[0] };
            skeleton.Node.AddChild(attachment);
            bodyAttachments.Add(attachment);
            node.Reparent(attachment, keepGlobalTransform: false);
            foreach (var mesh in node.FindChildren("*", "", true, false).OfType<GeometryInstance3D>())
                mesh.SetMeta("opennv_weapon_body_attachment", parents[0]);
        }
    }

    internal Action<float>? Bind(FalloutNifFile source, FalloutNifControllerLink link) =>
        BindModelChannel(source, link, Nodes, _units);

    internal Node3D? Target(FalloutNifControllerLink link) => ModelNode(link, Nodes);

    /// <summary>The part of the weapon with a name of its source, the one that can be seen where two share it.</summary>
    internal Node3D? Named(string name) => ModelNode(name, Nodes);

    private static Node3D? ModelNode(FalloutNifControllerLink link, IEnumerable<Node3D> objects) => ModelNode(link.NodeName, objects);
    private static Node3D? ModelNode(string name, IEnumerable<Node3D> objects)
    {
        var nodes = objects.Where(node => node.GetMeta("opennv_nif_source_name", "").AsString() == name).ToArray();
        if (nodes.Length > 1)
        {
            var rendered = nodes.Where(node => node is MeshInstance3D || node.FindChildren("*", "MeshInstance3D", true, false).Count != 0).ToArray();
            if (rendered.Length == 1) nodes = rendered;
        }
        return nodes.Length == 1 ? nodes[0] : null;
    }

    internal static Action<float>? BindModelChannel(FalloutNifFile source, FalloutNifControllerLink link,
        IEnumerable<Node3D> objects, float units)
    {
        if (ModelNode(link, objects) is not { } node) return null;
        if (link.ControllerType == "NiVisController")
        {
            var visibility = new FalloutNifBoolAnimation(source, link.Interpolator);
            return time => node.Visible = visibility.Sample(time);
        }
        if (link.PropertyType.Length == 0 && node is RuntimeNifParticleSystem particle &&
            link.ControllerType is "NiPSysEmitterCtlr" or "NiPSysEmitterSpeedCtlr" or "NiPSysEmitterLifeSpanCtlr" or
                "NiPSysEmitterInitialRadiusCtlr" or "NiPSysModifierActiveCtlr")
            return particle.Bind(source, link).Apply;
        if (link.ControllerType == "NiGeomMorpherController" && link.PropertyType.Length == 0 && link.Variable1.Length == 0)
        {
            // The band of the dart gun is drawn and let go this way. A part of the same name that has no second shape stays as it is.
            var weight = new FalloutNifFloatAnimation(source, link.Interpolator);
            var shapes = node.GetMeta("opennv_nif_morph_targets", Array.Empty<string>()).AsStringArray();
            if (node is not MeshInstance3D mesh || shapes.Length == 0) return _ => { };
            var shape = Array.IndexOf(shapes, link.Variable2);
            if (shape < 0) throw new InvalidDataException($"{link.NodeName} has no shape named {link.Variable2}.");
            return time =>
            {
                var value = weight.Sample(time);
                if (shape > 0) mesh.SetBlendShapeValue(shape - 1, value);
            };
        }
        if (link.ControllerType != "NiTransformController") return null;
        var sampler = new FalloutNifAnimationSampler(source, link.Interpolator);
        return time =>
        {
            var sample = sampler.Sample(time);
            if (sample.Translation is { } position) node.Position = GamebryoCoordinate.ConvertVector(new(position.X, position.Y, position.Z)) * units;
            if (sample.Rotation is { } rotation) node.Quaternion = new Quaternion(rotation.X, rotation.Z, -rotation.Y, rotation.W).Normalized();
            if (sample.Scale is { } scale) node.Scale = Vector3.One * scale;
        };
    }

    internal Transform3D Socket(RuntimeNativeNifSkeleton skeleton, string name)
    {
        var source = Nodes.SingleOrDefault(node => node.GetMeta("opennv_nif_source_name", "").AsString().Equals(name, StringComparison.OrdinalIgnoreCase)) ??
            throw new NotSupportedException($"Equipped source weapon has no unique {name}.");
        return skeleton.Node.GlobalTransform * TransformInSkeleton(skeleton, source);
    }

    internal Transform3D TransformInSkeleton(RuntimeNativeNifSkeleton skeleton, Node3D source)
    {
        var local = Transform3D.Identity;
        for (Node3D? node = source; node is not null; node = node.GetParent() as Node3D)
        {
            if (node is BoneAttachment3D mount && (mount == Attachment || _bodyAttachments.Contains(mount)))
            {
                if (mount.GetParent() != skeleton.Node)
                    throw new InvalidOperationException("Weapon mount left its actual source skeleton.");
                return skeleton.Node.GetBoneGlobalPose(skeleton.BoneIndex(mount.BoneName.ToString())) * local;
            }
            local = node.Transform * local;
        }
        throw new InvalidOperationException("Weapon source node left its owned attachment graph.");
    }

    /// <summary>Where shots leave the weapon: its marked muzzle, or the weapon itself when its maker marked none.</summary>
    internal Node3D Muzzle => _muzzle ??= Nodes.Where(node => MarksMuzzle(node.GetMeta("opennv_nif_source_name", "").AsString()))
        .OrderBy(node => node.GetMeta("opennv_nif_source_name", "").AsString().Length).FirstOrDefault() ?? Root;
    private Node3D? _muzzle;

    // Guns of several barrels number their marks, and one that the hands move about carries the sign of such a piece.
    internal static bool MarksMuzzle(string name) => name.AsSpan().TrimStart('#').StartsWith("ProjectileNode", StringComparison.OrdinalIgnoreCase);
    internal Transform3D MuzzleTransform(RuntimeNativeNifSkeleton skeleton) => skeleton.Node.GlobalTransform * TransformInSkeleton(skeleton, Muzzle);

    internal bool HasSocket(string name) => Nodes.Any(node =>
        node.GetMeta("opennv_nif_source_name", "").AsString().Equals(name, StringComparison.OrdinalIgnoreCase));

    internal Transform3D ReleaseTransform(RuntimeNativeNifSkeleton skeleton) =>
        skeleton.Node.GlobalTransform * TransformInSkeleton(skeleton, Root);
}
