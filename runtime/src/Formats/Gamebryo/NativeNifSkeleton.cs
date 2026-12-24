using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal sealed class RuntimeNativeNifSkeleton
{
    private readonly Dictionary<string, int> _boneIndices = new(StringComparer.Ordinal);
    private readonly List<float> _sourceBoneScales = [];
    private readonly List<(int ParentBone, FalloutNifGeometry Geometry)> _geometryAttachments = [];
    private sealed record Attachment(int ParentBone, FalloutNifGeometry Source, MeshInstance3D Mesh,
        BoneAttachment3D Parent, FalloutNifMorphGeometry? Morph);
    private readonly Dictionary<string, Attachment> _attachments = new(StringComparer.Ordinal);
    private readonly Dictionary<string, bool> _visibility = new(StringComparer.Ordinal);
    private readonly Dictionary<(string Node, int Index), float> _morphWeights = [];
    private readonly Dictionary<(string Node, int Index), float> _morphDefaults = [];
    private NativeNifAnimationBlend? _animationBlend;
    internal NativeNifAnimationBlend AnimationBlend => _animationBlend ??= new(Node.GetBoneCount());

    internal RuntimeNativeNifSkeleton(FalloutNifFile source, float unitsToMetres, bool deferred = false)
    {
        Source = source;
        UnitsToMetres = unitsToMetres;
        Node = new Skeleton3D { Name = "NativeSkeleton" };
        Node.TreeEntered += PublishRetainedPoses;
        if (deferred) return;
        try
        {
            var visited = new HashSet<int>();
            foreach (var root in source.Roots)
                AddBone(root, -1, visited);
            FinishConstruction();
        }
        catch
        {
            Node.Free();
            throw;
        }
    }

    private void FinishConstruction()
    {
        ResetSourceBonePoses();
        BuildAttachments();
        Node.SetMeta("opennv_nif_source_bones", _boneIndices.Count);
        Node.SetMeta("opennv_nif_controller_owner", "external-gameplay-animation");
        Node.SetMeta("opennv_nif_fixed_strings", Source.Strings.ToArray());
        Node.SetMeta("opennv_nif_source_sha256", Source.Sha256);
        Node.SetMeta("opennv_nif_source_root_blocks", Source.Roots.ToArray());
        Node.SetMeta("opennv_nif_geometry_attachments",
            _geometryAttachments.Select(value => value.Geometry.Block.Index).ToArray());
    }

    // Builds the same detached source tree in bounded batches. No source pose,
    // controller or gameplay owner is published until Take succeeds.
    internal sealed class Assembly : IDisposable
    {
        private const int BonesPerStep = 8;
        private readonly Stack<(int Block, int Parent)> _pending = [];
        private readonly HashSet<int> _visited = [];
        private RuntimeNativeNifSkeleton? _skeleton;
        private bool _complete;

        internal Assembly(FalloutNifFile source, float unitsToMetres)
        {
            ArgumentNullException.ThrowIfNull(source);
            if (!float.IsFinite(unitsToMetres) || unitsToMetres <= 0)
                throw new ArgumentOutOfRangeException(nameof(unitsToMetres));
            _skeleton = new(source, unitsToMetres, deferred: true);
            foreach (var root in source.Roots.Reverse()) _pending.Push((root, -1));
        }

        internal string NextStage => _pending.Count > 0 ? "skeleton-bones" : "skeleton-finalize";

        internal bool Advance()
        {
            ObjectDisposedException.ThrowIf(_skeleton is null, this);
            if (_complete) return true;
            if (_pending.Count > 0)
            {
                for (var i = 0; i < BonesPerStep && _pending.TryPop(out var next); i++)
                    _skeleton.AddBone(next.Block, next.Parent, _visited,
                        (child, parent) => _pending.Push((child, parent)));
                return false;
            }
            _skeleton.FinishConstruction();
            return _complete = true;
        }

        internal RuntimeNativeNifSkeleton Take()
        {
            if (!_complete || _skeleton is null) throw new InvalidOperationException("Skeleton assembly is incomplete.");
            var result = _skeleton;
            _skeleton = null;
            return result;
        }

        public void Dispose()
        {
            _pending.Clear();
            _skeleton?.Node.Free();
            _skeleton = null;
        }
    }

    internal FalloutNifFile Source { get; }
    internal Skeleton3D Node { get; }
    internal float UnitsToMetres { get; }
    internal FalloutNifFloatExtraDataState FloatExtraData { get; } = new();
    internal RuntimeNativeNifMaterialChannels MaterialChannels { get; } = new();
    internal IReadOnlyList<(int ParentBone, FalloutNifGeometry Geometry)> GeometryAttachments => _geometryAttachments;

    internal void ResetSourceBonePoses()
    {
        Node.ResetBonePoses();
        // NiTransform stores scale separately from its Float32 rotation matrix.
        // Godot decomposes each rest-matrix column length on reset; rounding in
        // the authored rotation must not invent three different local scales.
        // Apply this only at an explicit source reset, never over a live pose.
        for (var index = 0; index < _sourceBoneScales.Count; ++index)
            Node.SetBonePoseScale(index, Vector3.One * _sourceBoneScales[index]);
    }

    internal void BindSoundSource(Node3D actor)
    {
        if (Node.GetParent() != actor)
            throw new InvalidDataException("Actor sound scene is not owned by its actual source skeleton.");
        // Called only after all selected body parts have assembled successfully.
        // Each part keeps its own catalog as it enters/leaves this scene.
        actor.SetMeta("opennv_nif_fixed_strings", Source.Strings.ToArray());
        actor.SetMeta("opennv_nif_actor_skeleton", actor.GetPathTo(Node));
    }

    private void PublishRetainedPoses()
    {
        // Godot pose setters invalidate global bone caches only inside the
        // scene tree. Skin binding can populate those caches during assembly,
        // before source package/animation owners publish their initial poses.
        // Republish the retained local poses on entry; never replace them with
        // rest transforms or change the authored actor/furniture placement.
        for (var bone = 0; bone < Node.GetBoneCount(); bone++)
        {
            // Republish components directly. Matrix decomposition here rounds
            // rotations/scales again and makes a restored pose differ from the
            // same continuously running animation.
            Node.SetBonePosePosition(bone, Node.GetBonePosePosition(bone));
            Node.SetBonePoseRotation(bone, Node.GetBonePoseRotation(bone));
            Node.SetBonePoseScale(bone, Node.GetBonePoseScale(bone));
        }
    }
    internal object VisualChannelState => new
    {
        visibility = _visibility.Select(row => new { node = row.Key, visible = row.Value }).ToArray(),
        morphs = _morphWeights.Select(row => new { node = row.Key.Node, target = row.Key.Index, weight = row.Value }).ToArray(),
        surfaces = _attachments.Count,
    };

    internal bool HasSourceTarget(string name) => _boneIndices.ContainsKey(name) || _attachments.ContainsKey(name);

    internal IEnumerable<(string Node, string Name, float Weight)> NamedMorphWeights => _morphWeights.Select(row =>
        (row.Key.Node, _attachments[row.Key.Node].Morph!.Data.Morphs[row.Key.Index].Name, row.Value));

    internal void ResetMorphPublication()
    {
        foreach (var (key, value) in _morphDefaults)
        {
            _morphWeights[key] = value;
            if (key.Index > 0) _attachments[key.Node].Mesh.SetBlendShapeValue(key.Index - 1, value);
        }
    }

    internal Action<float>? BindVisualChannel(FalloutNifFile source, FalloutNifControllerLink link) => MaterialChannels.Bind(source, link);

    internal RuntimeNifScalarBinding? BindScalarChannel(FalloutNifFile source, FalloutNifControllerLink link)
    {
        if (link.PropertyType.Length != 0 || link.Variable1.Length != 0) return null;
        if (link.ControllerType == "NiVisController" && link.Variable2.Length == 0 && HasSourceTarget(link.NodeName))
        {
            var block = _boneIndices.TryGetValue(link.NodeName, out var bone)
                ? Node.GetBoneMeta(bone, "opennv_nif_block").AsInt32() : _attachments[link.NodeName].Source.Block.Index;
            var controllers = Source.Blocks.Where(value => value.TypeName == "NiVisController")
                .Select(value => (FalloutNifVisibilityController)Source.ReadObject(value.Index)).Where(value => value.Time.Target == block).ToArray();
            if (controllers.Length != 1) throw new InvalidDataException("Visibility channel has no unique declared source controller.");
            return RuntimeNifScalarBinding.Visibility(source, link, () => _visibility[link.NodeName],
                value => { _visibility[link.NodeName] = value; RefreshVisibility(); });
        }
        if (link.ControllerType == "NiGeomMorpherController" && link.PropertyType.Length == 0 && link.Variable1.Length == 0 &&
            _attachments.TryGetValue(link.NodeName, out var attachment) && attachment.Morph is { } morph)
        {
            var index = morph.Index(link.Variable2);
            var sampler = new FalloutNifFloatAnimation(source, link.Interpolator);
            return new(new(FalloutNifScalarKind.MorphWeight, link.NodeName, link.Variable2), link.Priority, sampler,
                () => _morphWeights[(link.NodeName, index)], value =>
            {
                value = morph.EffectiveWeight(index, value);
                _morphWeights[(link.NodeName, index)] = value;
                if (index > 0) attachment.Mesh.SetBlendShapeValue(index - 1, value);
            }, value => morph.EffectiveWeight(index, value));
        }
        return null;
    }

    private void BuildAttachments()
    {
        foreach (var (parentBone, geometry) in _geometryAttachments)
        {
            if (_boneIndices.ContainsKey(geometry.Name) || _attachments.ContainsKey(geometry.Name))
                throw new InvalidDataException("Skeleton geometry has an ambiguous source name.");
            var morph = Source.Blocks.Any(block => block.TypeName == "NiGeomMorpherController" &&
                ((FalloutNifMorphController)Source.ReadObject(block.Index)).Time.Target == geometry.Block.Index)
                ? new FalloutNifMorphGeometry(Source, geometry) : null;
            var parent = new BoneAttachment3D { Name = $"SourceGeometry_{geometry.Block.Index}", BoneIdx = parentBone };
            Node.AddChild(parent);
            var mesh = RuntimeNativeNifMeshBuilder.BuildSkeletonAttachment(this, geometry, morph);
            parent.AddChild(mesh);
            _attachments.Add(geometry.Name, new(parentBone, geometry, mesh, parent, morph));
            _visibility.Add(geometry.Name, (geometry.Flags & 1) == 0);
            if (morph is not null)
                for (var index = 0; index < morph.Data.Morphs.Length; index++)
                {
                    var input = morph.Controller.Weights[index];
                    var weight = morph.EffectiveWeight(index, input.Interpolator < 0 ? input.Weight :
                        new FalloutNifFloatAnimation(Source, input.Interpolator).Sample(morph.Controller.Time.StartTime));
                    _morphWeights.Add((geometry.Name, index), weight);
                    _morphDefaults.Add((geometry.Name, index), weight);
                    if (index > 0) mesh.SetBlendShapeValue(index - 1, weight);
                }
        }
        foreach (var block in Source.Blocks.Where(block => block.TypeName == "NiVisController"))
        {
            var controller = (FalloutNifVisibilityController)Source.ReadObject(block.Index);
            var name = Source.ReadObject(controller.Time.Target) switch { FalloutNifNode node => node.Name, FalloutNifGeometry mesh => mesh.Name, _ => "" };
            if (!_visibility.ContainsKey(name) || controller.Interpolator < 0 || (controller.Time.Flags & 8) == 0) continue;
            _visibility[name] = new FalloutNifBoolAnimation(Source, controller.Interpolator).Sample(controller.Time.StartTime);
        }
        RefreshVisibility();
    }

    private void RefreshVisibility()
    {
        foreach (var attachment in _attachments.Values)
        {
            var visible = _visibility[attachment.Source.Name];
            for (var bone = attachment.ParentBone; visible && bone >= 0; bone = Node.GetBoneParent(bone))
                visible &= _visibility[Node.GetBoneName(bone).ToString()];
            attachment.Parent.Visible = visible;
        }
    }

    internal int BoneIndex(string sourceName) => _boneIndices.TryGetValue(sourceName, out var index)
        ? index : throw new InvalidDataException($"Actor skeleton has no source bone '{sourceName}'.");
    internal bool TryBoneIndex(string sourceName, out int index) => _boneIndices.TryGetValue(sourceName, out index);

    internal Transform3D Convert(FalloutNifTransform source) => new(
        GamebryoCoordinate.ConvertBasis(source.RotationRowMajor, source.Scale, "NIF skin transform"),
        GamebryoCoordinate.ConvertVector(new Vector3(source.Translation.X,
            source.Translation.Y, source.Translation.Z)) * UnitsToMetres);

    private void AddBone(int blockIndex, int parentIndex, HashSet<int> visited, Action<int, int>? deferChild = null)
    {
        if (!visited.Add(blockIndex))
            throw new InvalidDataException("NIF skeleton contains a cycle or multiply owned bone.");
        if (Source.ReadObject(blockIndex) is FalloutNifGeometry geometry)
        {
            if (parentIndex < 0)
                throw new InvalidDataException("NIF skeleton geometry has no parent bone.");
            _geometryAttachments.Add((parentIndex, geometry));
            return;
        }
        var source = Source.ReadNode(blockIndex);
        // A place for an effect that keeps to the world's own axes (a tank's exhaust). As a bone it moves like any other;
        // the effect itself is not shown from here.
        if (source.Value is { Flags: not 0 } effect) Console.WriteLine($"OPENNV_SKELETON_EFFECT_DIVERGENCE bone={source.Name} effect={effect.Value} not shown");
        var controllerChain = FalloutNifNodeControllerChain.Read(Source, source);
        foreach (var blend in controllerChain.OfType<FalloutNifBlendController>())
            FalloutNifNodeControllerChain.RequireDormantBlend(source, blend);
        if (string.IsNullOrWhiteSpace(source.Name)) throw new InvalidDataException("NIF skeleton has an unnamed bone.");
        // Two bones of one name: whoever asks by name gets the first, and the second goes where its parent goes.
        var called = source.Name; for (var twin = 2; !_boneIndices.TryAdd(called, _boneIndices.Count); twin++) called = $"{source.Name}#{twin}";
        var index = Node.AddBone(called);
        _sourceBoneScales.Add(source.Transform.Scale);
        _visibility.Add(called, (source.Flags & 1) == 0);
        if (parentIndex >= 0)
            Node.SetBoneParent(index, parentIndex);
        Node.SetBoneRest(index, Convert(source.Transform));
        Node.SetBoneMeta(index, "opennv_nif_block", blockIndex);
        Node.SetBoneMeta(index, "opennv_nif_controller", source.Controller);
        Node.SetBoneMeta(index, "opennv_nif_controller_chain",
            controllerChain.Select(value => value.Block.Index).ToArray());
        Node.SetBoneMeta(index, "opennv_nif_collision", source.CollisionObject);
        Node.SetBoneMeta(index, "opennv_nif_flags", source.Flags);
        foreach (var extra in source.ExtraData.Where(reference => reference >= 0)
            .Select(Source.ReadObject).OfType<FalloutNifFloatExtraData>())
            FloatExtraData.Add(called, extra.Name, extra.Value);
        var children = source.Children.Where(child => child >= 0);
        if (deferChild is null)
            foreach (var child in children) AddBone(child, index, visited);
        else
            foreach (var child in children.Reverse()) deferChild(child, index);
    }
}
