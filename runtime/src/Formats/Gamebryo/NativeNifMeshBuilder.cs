using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static partial class RuntimeNativeNifMeshBuilder
{
    private static readonly StringName EmissiveColorParameter = "emissive_color";
    private static readonly StringName EmissiveMultipleParameter = "emissive_multiple";
    private static readonly StringName SourceSpecularParameter = "source_specular";
    private static readonly StringName BaseFactorParameter = "base_factor";
    private static readonly StringName SourceColorMultiplierParameter = "source_color_multiplier";
    private static readonly StringName SourceUvOffsetParameter = "source_uv_offset";
    private const ushort HiddenFlag = 0x0001;
    private const int TangentComponents = 4;
    private const uint SupportedShaderType = 1;
    private const uint ShaderFlagSpecular = 1U << 0;
    private const uint ShaderFlagSkinned = 1U << 1;
    private const uint ShaderFlagVertexAlpha = 1U << 3;
    private const uint ShaderFlagUseFalloff = 1U << 6;
    private const uint ShaderFlagEnvironmentMapping = 1U << 7;
    private const uint ShaderFlagAlphaTexture = 1U << 8;
    private const uint ShaderFlagEyeEnvironmentMapping = 1U << 17;
    private const uint ShaderFlagDynamicAlpha = 1U << 19;
    private const uint ShaderFlagWindowEnvironmentMapping = 1U << 21;
    private const uint ShaderFlagRemappableTextures = 1U << 25;
    private const uint ShaderFlagDecal = 1U << 26;
    private const uint ShaderFlagDynamicDecal = 1U << 27;
    private const uint ShaderFlagExternalEmittance = 1U << 29;
    private const uint ShaderFlagZBufferTest = 1U << 31;
    private const uint ShaderFlagZBufferWrite = 1U << 0;
    private const uint ShaderFlagNoFade = 1U << 3;
    private const uint ShaderFlagBillboardAndEnvironmentMapLightFade = 1U << 13;
    private const uint ShaderFlagNoLodLandBlend = 1U << 14;
    private const uint ShaderFlagEnvironmentMapLightFade = 1U << 15;
    private const uint SupportedShaderFlags = ShaderFlagSpecular |
        ShaderFlagVertexAlpha | ShaderFlagDynamicAlpha |
        ShaderFlagUseFalloff |
        ShaderFlagEnvironmentMapping | ShaderFlagAlphaTexture |
        ShaderFlagEyeEnvironmentMapping |
        ShaderFlagWindowEnvironmentMapping | ShaderFlagRemappableTextures |
        FalloutNifSurfaceInputs.LocalMapHideSecretFlag |
        FalloutNifSurfaceInputs.SinglePassDecalFlags | FalloutNifSurfaceInputs.ParallaxFlag |
        ShaderFlagExternalEmittance |
        ShaderFlagZBufferTest;
    // These ordinary lighting paths do not select landscape or LOD-landscape
    // blending. Retain the source's disable-blend bit without selecting either.
    private const uint SupportedShaderFlags2 = ShaderFlagZBufferWrite | (1U << 5) | ShaderFlagNoLodLandBlend |
        ShaderFlagEnvironmentMapLightFade;
    private const uint SupportedNoLightingShaderType = 33;
    private const uint SupportedNoLightingShaderFlags = ShaderFlagVertexAlpha |
        ShaderFlagSpecular | ShaderFlagEnvironmentMapping |
        ShaderFlagUseFalloff | ShaderFlagDynamicAlpha |
        ShaderFlagRemappableTextures | ShaderFlagDecal | ShaderFlagDynamicDecal |
        ShaderFlagExternalEmittance | ShaderFlagZBufferTest;
    private const uint SupportedNoLightingShaderFlags2 = SupportedShaderFlags2 | ShaderFlagNoFade;
    private const ushort CollisionFlagActive = 1 << 0;
    private const ushort CollisionFlagNotify = 1 << 2;
    private const ushort CollisionFlagSetLocal = 1 << 3;
    private const ushort CollisionFlagAnimatedStatic = 1 << 5;
    private const ushort CollisionFlagReset = 1 << 6;
    private const ushort SupportedCollisionFlags = CollisionFlagActive | CollisionFlagNotify |
        CollisionFlagSetLocal | CollisionFlagAnimatedStatic | CollisionFlagReset;
    private const ushort AlphaBlendEnabled = 0x0001;
    private const ushort AlphaTestEnabled = 0x0200;
    private const ushort DisabledDoubleSidedStencilFlags = 0x4d80;
    private const ushort LegacyTexturingFlags = 0x0004;
    private const uint LegacyTextureUvSet = 0;
    private const ushort MaterialColorSelfIllumination = 3;
    private const uint TextureTransformBaseSlot = 0;
    private const uint TextureTransformTranslateV = 1;
    private const uint QuadraticControllerKeyType = 2;
    private const byte ManagerControlledBlendFlags = 1;
    private const byte ManagerControlledBlendArraySize = 2;
    private const int LegacyTextureSlotCount = 9;
    private const uint LegacySourcePixelLayout = 6;
    private const uint LegacySourceMipmapMode = 1;
    private const float ByteMaximum = 255.0f;
    private const float HalfAngleScale = 0.5f;
    private const float ConstantBindTransformTolerance = 0.00001f;
    private const int DiffuseTextureSlot = 0;
    private const int NormalTextureSlot = 1;
    private const int EmissiveTextureSlot = 2;
    private const int EnvironmentTextureSlot = 4;
    private const int EnvironmentMaskTextureSlot = 5;
    private const int FalloutTextureSlots = 6;
    private const ushort DormantManagerFlags = 0x004c;
    private const ushort DormantMultiTargetFlags = 0x006c;
    private const ushort DormantDirectTransformFlags = 0x0068;
    private const string EnvironmentShader = """
        shader_type spatial;
        render_mode unshaded, blend_add, depth_draw_never, cull_back;

        uniform sampler2D normal_map : hint_normal;
        uniform samplerCube environment_cube;
        uniform sampler2D environment_2d;
        uniform bool use_environment_2d;
        uniform sampler2D environment_mask;
        uniform bool use_environment_mask;
        uniform float environment_scale;

        void fragment() {
            vec3 tangent_normal = normalize(texture(normal_map, UV).xyz * 2.0 - 1.0);
            vec3 view_normal = normalize(
                TANGENT * tangent_normal.x + BINORMAL * tangent_normal.y + NORMAL * tangent_normal.z);
            vec3 reflected_view = reflect(-normalize(VIEW), view_normal);
            vec3 reflected_world = normalize((INV_VIEW_MATRIX * vec4(reflected_view, 0.0)).xyz);
            float mask = use_environment_mask
                ? texture(environment_mask, UV).r
                : texture(normal_map, UV).a;
            vec3 sample_color = use_environment_2d ? texture(environment_2d, reflected_world.xy).rgb
                : texture(environment_cube, reflected_world).rgb;
            ALBEDO = sample_color * mask * environment_scale;
            ALPHA = 1.0;
        }
        """;
    private const string EnvironmentLightFadeShader = """
        shader_type spatial;
        render_mode blend_add, depth_draw_never, cull_back;

        uniform sampler2D normal_map : hint_normal;
        uniform samplerCube environment_cube;
        uniform sampler2D environment_2d;
        uniform bool use_environment_2d;
        uniform sampler2D environment_mask;
        uniform bool use_environment_mask;
        uniform float environment_scale;

        void fragment() {
            vec3 tangent_normal = normalize(texture(normal_map, UV).xyz * 2.0 - 1.0);
            vec3 view_normal = normalize(
                TANGENT * tangent_normal.x + BINORMAL * tangent_normal.y + NORMAL * tangent_normal.z);
            vec3 reflected_view = reflect(-normalize(VIEW), view_normal);
            vec3 reflected_world = normalize((INV_VIEW_MATRIX * vec4(reflected_view, 0.0)).xyz);
            float mask = use_environment_mask
                ? texture(environment_mask, UV).r
                : texture(normal_map, UV).a;
            vec3 sample_color = use_environment_2d ? texture(environment_2d, reflected_world.xy).rgb
                : texture(environment_cube, reflected_world).rgb;
            ALBEDO = sample_color * mask * environment_scale;
            ROUGHNESS = 0.0;
            METALLIC = 0.0;
            ALPHA = 1.0;
        }
        """;

    internal static RuntimeNativeNifScene Build(
        ReadOnlyMemory<byte> payload,
        float unitsToMetres,
        string? preferredTextureArchive = null) => Build(FalloutNifFile.Read(payload), unitsToMetres, preferredTextureArchive);

    internal static RuntimeNativeNifScene Build(
        FalloutNifFile source,
        float unitsToMetres,
        string? preferredTextureArchive = null,
        RuntimeLiveContentSource? contentSource = null,
        Action<FalloutNifGeometry>? unboundPropertyFreeLod = null,
        IReadOnlySet<string>? externalTransformTargets = null, HashSet<uint>? addonAncestors = null, bool autoStartManagedLoops = true,
        bool shareImmutableGeometry = false, bool visualDonor = false)
    {
        if (!float.IsFinite(unitsToMetres) || unitsToMetres <= 0.0f)
            throw new ArgumentOutOfRangeException(
                nameof(unitsToMetres), "NIF-to-Godot scale must be finite and positive.");
        var root = new Node3D();
        try
        {
            // Source discovery can reject before any subtree is returned.
            // Keep the detached native root owned through that work too.
            root.Name = "NativeNif";
            root.SetMeta("opennv_nif_fixed_strings", source.Strings.ToArray());
            var state = new BuildState(source, unitsToMetres, preferredTextureArchive, externalSkeleton: externalTransformTargets is not null, contentSource: contentSource)
            { VisualDonor = visualDonor, AutoStartManagedLoops = autoStartManagedLoops, ShareImmutableGeometry = shareImmutableGeometry, UnboundPropertyFreeLod = unboundPropertyFreeLod, ExternalTransformTargets = externalTransformTargets, AddonAncestors = addonAncestors ?? [] };
            foreach (var rootIndex in source.Roots)
                if (unboundPropertyFreeLod is not null && source.Blocks[rootIndex].TypeName is ("NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape") &&
                    source.ReadGeometry(rootIndex) is { } unbound && unbound.Properties.All(index => index == -1))
                    unboundPropertyFreeLod(unbound);
                else if (source.Roots.Count == 1) root.AddChild(state.Build(rootIndex));
                else if (state.BuildBranch(rootIndex) is { } branch) root.AddChild(branch);
            if (!visualDonor) state.BuildModelConstraints(root);
            state.BuildControllerPlayers(root);
            state.BindEmbeddedSkins();
            state.PublishRefusedParts(root);
            return new RuntimeNativeNifScene(root, state.NodeCount, state.SurfaceCount,
                state.VertexCount, state.TriangleCount, state.CollisionBodyCount,
                state.CollisionShapeCount, state.CollisionTriangleCount);
        }
        catch
        {
            root.Free();
            throw;
        }
    }

    internal static RuntimeNativeNifSkeleton BuildActorSkeleton(
        ReadOnlyMemory<byte> payload, float unitsToMetres)
    {
        if (!float.IsFinite(unitsToMetres) || unitsToMetres <= 0.0f)
            throw new ArgumentOutOfRangeException(nameof(unitsToMetres));
        return BuildActorSkeleton(FalloutNifFile.Read(payload), unitsToMetres);
    }

    internal static RuntimeNativeNifSkeleton BuildActorSkeleton(
        FalloutNifFile source, float unitsToMetres)
    {
        ArgumentNullException.ThrowIfNull(source);
        if (!float.IsFinite(unitsToMetres) || unitsToMetres <= 0.0f)
            throw new ArgumentOutOfRangeException(nameof(unitsToMetres));
        return new RuntimeNativeNifSkeleton(source, unitsToMetres);
    }

    internal static MeshInstance3D BuildSkeletonAttachment(RuntimeNativeNifSkeleton skeleton, FalloutNifGeometry geometry,
        FalloutNifMorphGeometry? morph)
    {
        var state = new BuildState(skeleton.Source, skeleton.UnitsToMetres, null, externalSkeleton: true,
            geometryOwner: morph is null ? null : (_, _, data) => morph.BaseGeometry(data))
        {
            ExternalControllerBlocks = morph?.ControllerBlocks,
            MorphOwner = morph is null ? null : (_, _, _) => morph.RelativeDeltas(),
        };
        var built = state.Build(geometry.Block.Index);
        if (built is MeshInstance3D mesh) return mesh;
        var holder = new MeshInstance3D { Name = built.Name + "Holder" };
        holder.AddChild(built);
        return holder;
    }

    internal static Material BuildMaterial(
        FalloutNifFile source, FalloutNifGeometry geometry, string? preferredTextureArchive, Color? hairColor,
        RuntimeLiveContentSource? contentSource = null, IReadOnlyList<string>? texturePaths = null) =>
        new BuildState(source, 1.0f, preferredTextureArchive, externalSkeleton: true, contentSource: contentSource).BuildMaterial(geometry, hairColor, texturePaths);

    internal static RuntimeNativeNifScene AddActorPart(
        ReadOnlyMemory<byte> payload,
        RuntimeNativeNifSkeleton skeleton,
        string? preferredTextureArchive,
        Func<FalloutNifFile, FalloutNifGeometry, Material?>? materialOverride,
        Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, FalloutNifMeshData>? geometryOwner,
        IReadOnlySet<string>? externalTransformTargets,
        IReadOnlyDictionary<string, FalloutNifTransform>? rigidFaceBinds,
        string? selectedGeometryName,
        Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, IReadOnlyDictionary<string, System.Numerics.Vector3[]>>? morphOwner,
        RuntimeLiveContentSource? contentSource = null, uint bipedSlots = 0,
        RuntimeNativeNifMaterialChannels? materialChannels = null) =>
        AddActorPart(FalloutNifFile.Read(payload), skeleton, preferredTextureArchive, materialOverride, geometryOwner,
            externalTransformTargets, rigidFaceBinds, selectedGeometryName, morphOwner, contentSource, bipedSlots, materialChannels);

    internal static RuntimeNativeNifScene AddActorPart(
        FalloutNifFile source,
        RuntimeNativeNifSkeleton skeleton,
        string? preferredTextureArchive,
        Func<FalloutNifFile, FalloutNifGeometry, Material?>? materialOverride,
        Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, FalloutNifMeshData>? geometryOwner,
        IReadOnlySet<string>? externalTransformTargets,
        IReadOnlyDictionary<string, FalloutNifTransform>? rigidFaceBinds,
        string? selectedGeometryName,
        Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, IReadOnlyDictionary<string, System.Numerics.Vector3[]>>? morphOwner,
        RuntimeLiveContentSource? contentSource = null, uint bipedSlots = 0,
        RuntimeNativeNifMaterialChannels? materialChannels = null)
    {
        var state = new BuildState(source, skeleton.UnitsToMetres, preferredTextureArchive,
            externalSkeleton: true, materialOverride, geometryOwner, contentSource)
        { ExternalTransformTargets = externalTransformTargets, SelectedGeometryName = selectedGeometryName, MorphOwner = morphOwner };
        if (selectedGeometryName is not null && source.Blocks
            .Where(block => block.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape")
            .Count(block => source.ReadGeometry(block.Index).Name.Equals(selectedGeometryName, StringComparison.OrdinalIgnoreCase)) != 1)
            throw new InvalidDataException($"Source model has no unique equipped geometry named {selectedGeometryName}.");
        var result = new Node3D { Name = $"NativePart{skeleton.Node.GetChildCount()}" };
        result.SetMeta("opennv_nif_fixed_strings", source.Strings.ToArray());
        try
        {
            foreach (var rootIndex in source.Roots)
            {
                state.RigidFaceBind = null;
                var root = source.ReadNode(rootIndex);
                var parentNames = root.ExtraData.Where(reference => reference >= 0)
                    .Select(source.ReadObject).OfType<FalloutNifStringExtraData>()
                    .Where(extra => extra.Name == "Prn").Select(extra => extra.Value).ToArray();
                if (parentNames.Length > 1)
                    throw new InvalidDataException("Actor NIF has multiple source parent attachments.");
                if (parentNames.Length == 0 && rigidFaceBinds is not null)
                {
                    // FaceGen's rigid components belong to its head-model
                    // assembly even when their export omits biped Prn data.
                    // Require the selected head's actual inverse bind; this
                    // path is unavailable to ordinary unskinned actor parts.
                    if (!rigidFaceBinds.ContainsKey(FalloutNpcFaceAttachment.HeadBone))
                        throw new InvalidDataException("Rigid FaceGen component has no source head inverse bind.");
                    var shapes = source.Blocks
                        .Where(block => block.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape")
                        .Select(block => source.ReadGeometry(block.Index)).ToArray();
                    if (shapes.Length == 0 || shapes.Any(shape => shape.SkinInstance >= 0))
                        throw new NotSupportedException("Implicit FaceGen attachment requires unskinned source geometry.");
                    parentNames = [FalloutNpcFaceAttachment.HeadBone];
                }
                var bipedHead = rigidFaceBinds is null &&
                    (parentNames.Length == 0 || parentNames.Length == 1 && parentNames[0] == FalloutNpcFaceAttachment.HeadBone) &&
                    FalloutNpcFaceAttachment.IsRigidHeadEquipment(bipedSlots) &&
                    source.Blocks.Where(block => block.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape")
                        .All(block => source.ReadGeometry(block.Index).SkinInstance < 0);
                if (bipedHead)
                {
                    parentNames = [FalloutNpcFaceAttachment.HeadBone];
                    state.RigidFaceBind = skeleton.Convert(FalloutNpcFaceAttachment.RigidHeadEquipmentBind);
                }
                if (parentNames.Length == 1)
                {
                    _ = skeleton.BoneIndex(parentNames[0]);
                    if (rigidFaceBinds is not null)
                    {
                        if (!rigidFaceBinds.TryGetValue(parentNames[0], out var faceBind))
                            throw new InvalidDataException($"Source head skin has no Prn inverse bind for {parentNames[0]}.");
                        state.RigidFaceBind = skeleton.Convert(faceBind);
                    }
                    var attachment = new BoneAttachment3D
                    {
                        Name = $"SourceAttachment{rootIndex}",
                        BoneName = parentNames[0],
                        UseExternalSkeleton = true,
                        ExternalSkeleton = new NodePath("../.."),
                    };
                    attachment.SetMeta("opennv_nif_parent_bone", parentNames[0]);
                    result.AddChild(attachment);
                    attachment.AddChild(state.Build(rootIndex));
                    if (rigidFaceBinds is not null)
                        attachment.SetMeta("opennv_rigid_face_basis", "source-head-skin-inverse-bind");
                    if (bipedHead)
                        attachment.SetMeta("opennv_biped_attachment", "head-equipment-model-basis");
                }
                else
                {
                    if (rigidFaceBinds is not null)
                        throw new NotSupportedException("Rigid FaceGen component has no unique source Prn owner.");
                    state.BuildHardwareSkinTree(rootIndex, Transform3D.Identity, true, result, skeleton, []);
                }
            }
            state.BuildModelConstraints(result);
            state.BuildControllerPlayers(result);
            state.PublishRefusedParts(result);
            state.RegisterActorMaterialChannels(materialChannels ?? skeleton.MaterialChannels, result);
            if (state.SurfaceCount == 0)
                throw new InvalidDataException("Actor part contains no presented source surfaces.");
            skeleton.Node.AddChild(result);
            return new RuntimeNativeNifScene(result, state.NodeCount, state.SurfaceCount,
                state.VertexCount, state.TriangleCount, state.CollisionBodyCount,
                state.CollisionShapeCount, state.CollisionTriangleCount);
        }
        catch
        {
            result.Free();
            throw;
        }
    }

    private sealed partial class BuildState
    {
        internal IReadOnlySet<string>? ExternalTransformTargets { get; init; }
        internal IReadOnlySet<int>? ExternalControllerBlocks { get; init; }
        internal IReadOnlyDictionary<int, IReadOnlyList<FalloutNifHardwareSkinPartition>>? PreparedHardwarePartitions { get; init; }
        internal Transform3D? RigidFaceBind { get; set; }
        internal string? SelectedGeometryName { get; init; }
        internal Action<FalloutNifGeometry>? UnboundPropertyFreeLod { get; init; }
        internal Action<Node3D, int, bool>? DeferStaticChild { get; init; }
        private bool _animationReported;
        // A colour that cannot be shown changing stays as it is. The rest of the
        // model, and whatever it belongs to, is not lost over it.
        private void UnownedMaterialAnimation(string controller, Material material)
        {
            if (_animationReported) return;
            _animationReported = true;
            GD.PushWarning($"OPENNV_NIF_MATERIAL_ANIMATION_UNBOUND source={_source.Sha256} controller={controller} material={material.ResourceName}");
        }

        private readonly FalloutNifFile _source;
        private readonly float _unitsToMetres;
        private readonly string? _preferredTextureArchive;
        private readonly RuntimeLiveContentSource? _contentSource;
        private readonly HashSet<int> _active = [];
        private readonly HashSet<int> _owned = [];
        private readonly Dictionary<int, int> _oneBoneSkinInstances = [];
        private readonly Dictionary<int, Node3D> _nodes = [];
        internal HashSet<uint> AddonAncestors { get; init; } = [];
        private readonly Dictionary<int, List<Material>> _materials = [];
        private readonly List<FalloutNifControllerManager> _controllerManagers = [];
        private bool _omitInheritedEditorMarkers;
        private readonly List<RuntimeNifControllerSequence> _directControllerSequences = [];
        private readonly HashSet<int> _referencedDynamicEffects = [];
        private readonly Func<FalloutNifFile, FalloutNifGeometry, Material?>? _materialOverride;
        private readonly Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, FalloutNifMeshData>? _geometryOwner;
        internal Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, IReadOnlyDictionary<string, System.Numerics.Vector3[]>>? MorphOwner { get; init; }

        internal bool AutoStartManagedLoops { get; init; } = true;
        internal bool ShareImmutableGeometry { get; init; }
        // A classic prop borrows visual geometry only. MAP/PRO owns every
        // blocking hex and no donor body or joint may simulate in that world.
        internal bool VisualDonor { get; init; }

        internal BuildState(
            FalloutNifFile source,
            float unitsToMetres,
            string? preferredTextureArchive,
            bool externalSkeleton = false,
            Func<FalloutNifFile, FalloutNifGeometry, Material?>? materialOverride = null,
            Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, FalloutNifMeshData>? geometryOwner = null,
            RuntimeLiveContentSource? contentSource = null)
        {
            _source = source;
            _unitsToMetres = unitsToMetres;
            _preferredTextureArchive = preferredTextureArchive;
            _contentSource = contentSource;
            _materialOverride = materialOverride;
            _geometryOwner = geometryOwner;
            foreach (var nodeBlock in source.Blocks.Where(block =>
                block.TypeName is "NiNode" or "NiBone" or "BSFadeNode" or "BSMultiBoundNode"))
            {
                foreach (var effect in source.ReadNode(nodeBlock.Index).Effects.Where(reference => reference != -1))
                    _referencedDynamicEffects.Add(effect);
            }
            foreach (var block in source.Blocks.Where(block => !externalSkeleton &&
                (block.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape")))
            {
                var geometry = source.ReadGeometry(block.Index);
                if (geometry.SkinInstance == -1 ||
                    source.ReadObject(geometry.SkinInstance) is not FalloutNifSkinInstance instance ||
                    instance.Bones.Length != 1)
                    continue;
                if (!UsesCompactSkin(geometry, instance) || !_oneBoneSkinInstances.TryAdd(instance.Bones[0], instance.Block.Index))
                    _sharedSkinBones.Add(instance.Bones[0]);
            }
            foreach (var shared in _sharedSkinBones) _oneBoneSkinInstances.Remove(shared);
        }

        internal int NodeCount { get; private set; }
        internal int SurfaceCount { get; private set; }
        internal int VertexCount { get; private set; }
        internal int TriangleCount { get; private set; }
        internal int CollisionBodyCount { get; private set; }
        internal int CollisionShapeCount { get; private set; }
        internal int CollisionTriangleCount { get; private set; }

        private sealed class DeferredSkinPartition : IDisposable
        {
            internal Skin? Skin;
            internal ArrayMesh? Mesh;
            internal Godot.Collections.Array? Arrays;
            internal int TriangleCount;

            public void Dispose()
            {
                Arrays?.Dispose(); Arrays = null;
                Mesh?.Dispose(); Mesh = null;
                Skin?.Dispose(); Skin = null;
            }
        }

        internal void BuildHardwareSkinTree(
            int blockIndex,
            Transform3D parent,
            bool visible,
            Node3D output,
            RuntimeNativeNifSkeleton skeleton,
            HashSet<int> visited,
            Action<int, Transform3D, bool>? deferChild = null,
            Action<string, Action>? deferPartition = null,
            Action<IDisposable>? retainPartition = null)
        {
            if (!visited.Add(blockIndex))
                throw new InvalidDataException("Actor part has a cycle or multiply owned source node.");
            if (_source.ReadObject(blockIndex) is FalloutNifNode node)
            {
                RequirePlainVisualState(node.Block, node.Controller, [], node.Properties, node.CollisionObject);
                if (node.Effects.Any(reference => reference >= 0))
                    throw new NotSupportedException($"Actor part source node {blockIndex} has unbound dynamic effects.");
                _ = ValidateExtraData(node.Block, node.ExtraData, collisionContract: false);
                var transform = parent * ConvertTransform(node.Transform);
                var childVisible = visible && (node.Flags & HiddenFlag) == 0;
                var children = node.Children.Where(child => child >= 0);
                if (deferChild is null)
                    foreach (var child in children)
                        BuildHardwareSkinTree(child, transform, childVisible, output, skeleton, visited);
                else
                    foreach (var child in children.Reverse()) deferChild(child, transform, childVisible);
                return;
            }
            if (_source.ReadObject(blockIndex) is not FalloutNifGeometry geometry || geometry.SkinInstance < 0)
                throw new NotSupportedException(
                    $"Actor source block {blockIndex} requires a skinned mesh or an explicit Prn attachment.");
            RequirePlainVisualState(geometry.Block, geometry.Controller, [], [], geometry.CollisionObject);
            _ = ValidateExtraData(geometry.Block, geometry.ExtraData, collisionContract: false);
            if (geometry.MaterialNames.Length != 0 || geometry.MaterialExtraData.Length != 0)
                throw new NotSupportedException($"Actor geometry {blockIndex} uses an unsupported material table.");
            var data = ReadOwnedMeshData(geometry);
            var instance = (FalloutNifSkinInstance)_source.ReadObject(geometry.SkinInstance);
            var skinData = (FalloutNifSkinData)_source.ReadObject(instance.Data);
            var partitionData = (FalloutNifSkinPartition)_source.ReadObject(instance.SkinPartition);
            var sourceRoot = _source.ReadNode(instance.SkeletonRoot);
            // The skin root identifies this model's coordinate frame. Its
            // display name need not name an actor bone; only the influence
            // palette is rebound to the external skeleton by source name.
            if (!_source.Roots.Contains(instance.SkeletonRoot))
            {
                var rootBone = skeleton.BoneIndex(sourceRoot.Name);
                if (skeleton.Node.GetBoneParent(rootBone) != -1)
                    throw new NotSupportedException("Actor skin root is not a root of the external source skeleton.");
            }
            var partitions = PreparedHardwarePartitions is not null && PreparedHardwarePartitions.TryGetValue(blockIndex, out var prepared)
                ? prepared : FalloutNifHardwareSkin.Read(instance, skinData, partitionData, data.Vertices.Length, data.Triangles);
            void PrepareMaterialAndPartitions()
            {
                var material = BuildMaterial(geometry);
                void PublishPartition(FalloutNifHardwareSkinPartition partition)
                {
                    var skin = new Skin();
                    skin.SetBindCount(partition.BonePalette.Length);
                    for (var bind = 0; bind < partition.BonePalette.Length; bind++)
                    {
                        var sourceBone = partition.BonePalette[bind];
                        var boneName = _source.ReadNode(instance.Bones[sourceBone]).Name;
                        skin.SetBindBone(bind, skeleton.BoneIndex(boneName));
                        skin.SetBindName(bind, boneName);
                        skin.SetBindPose(bind, ConvertTransform(skinData.Bones[sourceBone].SkinTransform));
                    }
                    var mesh = new ArrayMesh();
                    var arrays = BuildHardwareSkinArrays(geometry, data, partition);
                    var morphs = BuildMorphArrays(mesh, geometry, data, arrays, partition.VertexMap.Select(value => (int)value).ToArray());
                    var format = partition.InfluencesPerVertex == 8 ? Mesh.ArrayFormat.FlagUse8BoneWeights : 0;
                    mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays, morphs, flags: format);
                    mesh.SurfaceSetMaterial(0, material);
                    var rendered = new MeshInstance3D
                    {
                        Name = $"{SourceName(geometry.Name, blockIndex)}_Partition{partition.PartitionIndex}",
                        // Bones alone place a skinned vertex. The placement stored on the geometry itself
                        // is a leftover of its export and is not consulted.
                        Transform = Transform3D.Identity,
                        Visible = visible && (geometry.Flags & HiddenFlag) == 0 &&
                            FalloutNifHardwareSkin.VisibleOnIntactBody(partition.BodyPart),
                        Mesh = mesh,
                        Skin = skin,
                        Skeleton = new NodePath("../.."),
                    };
                    rendered.SetMeta("opennv_nif_geometry_block", blockIndex);
                    rendered.SetMeta("opennv_nif_source_name", geometry.Name);
                    PreserveExtraDataMetadata(rendered, geometry.ExtraData);
                    rendered.SetMeta("opennv_nif_skin_instance", instance.Block.Index);
                    rendered.SetMeta("opennv_nif_skin_partition", partition.PartitionIndex);
                    rendered.SetMeta("opennv_nif_skin_vertex_map", partition.VertexMap.Select(value => (int)value).ToArray());
                    rendered.SetMeta("opennv_nif_authored_visible", visible && (geometry.Flags & HiddenFlag) == 0);
                    if (partition.BodyPart is { } bodyPart)
                    {
                        rendered.SetMeta("opennv_nif_body_part", bodyPart.BodyPart);
                        rendered.SetMeta("opennv_nif_body_part_flags", bodyPart.Flags);
                    }
                    output.AddChild(rendered);
                    NodeCount++;
                    SurfaceCount++;
                    VertexCount += partition.VertexMap.Length;
                    TriangleCount += arrays[(int)Mesh.ArrayType.Index].AsInt32Array().Length / 3;
                }

                void SchedulePartition(FalloutNifHardwareSkinPartition partition)
                {
                    var resources = new DeferredSkinPartition();
                    retainPartition!(resources);
                    void Prepare()
                    {
                        resources.Skin = new Skin();
                        var skin = resources.Skin;
                        skin.SetBindCount(partition.BonePalette.Length);
                        for (var bind = 0; bind < partition.BonePalette.Length; bind++)
                        {
                            var sourceBone = partition.BonePalette[bind];
                            var boneName = _source.ReadNode(instance.Bones[sourceBone]).Name;
                            skin.SetBindBone(bind, skeleton.BoneIndex(boneName));
                            skin.SetBindName(bind, boneName);
                            skin.SetBindPose(bind, ConvertTransform(skinData.Bones[sourceBone].SkinTransform));
                        }
                        resources.Arrays = BuildHardwareSkinArrays(geometry, data, partition);
                        resources.TriangleCount = resources.Arrays[(int)Mesh.ArrayType.Index].AsInt32Array().Length / 3;
                    }
                    void Upload()
                    {
                        resources.Mesh = new ArrayMesh();
                        var mesh = resources.Mesh;
                        var arrays = resources.Arrays ?? throw new InvalidOperationException("Partition arrays were not prepared.");
                        var morphs = BuildMorphArrays(mesh, geometry, data, arrays, partition.VertexMap.Select(value => (int)value).ToArray());
                        var format = partition.InfluencesPerVertex == 8 ? Mesh.ArrayFormat.FlagUse8BoneWeights : 0;
                        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays, morphs, flags: format);
                        mesh.SurfaceSetMaterial(0, material);
                        resources.Arrays.Dispose();
                        resources.Arrays = null;
                    }
                    void Publish()
                    {
                        var skin = resources.Skin ?? throw new InvalidOperationException("Partition skin was not prepared.");
                        var mesh = resources.Mesh ?? throw new InvalidOperationException("Partition mesh was not uploaded.");
                        var rendered = new MeshInstance3D
                        {
                            Name = $"{SourceName(geometry.Name, blockIndex)}_Partition{partition.PartitionIndex}",
                            // Bones alone place a skinned vertex. The placement stored on the geometry itself
                            // is a leftover of its export and is not consulted.
                            Transform = Transform3D.Identity,
                            Visible = visible && (geometry.Flags & HiddenFlag) == 0 &&
                                FalloutNifHardwareSkin.VisibleOnIntactBody(partition.BodyPart),
                            Mesh = mesh,
                            Skin = skin,
                            Skeleton = new NodePath("../.."),
                        };
                        rendered.SetMeta("opennv_nif_geometry_block", blockIndex);
                        rendered.SetMeta("opennv_nif_source_name", geometry.Name);
                        PreserveExtraDataMetadata(rendered, geometry.ExtraData);
                        rendered.SetMeta("opennv_nif_skin_instance", instance.Block.Index);
                        rendered.SetMeta("opennv_nif_skin_partition", partition.PartitionIndex);
                        rendered.SetMeta("opennv_nif_skin_vertex_map", partition.VertexMap.Select(value => (int)value).ToArray());
                        rendered.SetMeta("opennv_nif_authored_visible", visible && (geometry.Flags & HiddenFlag) == 0);
                        if (partition.BodyPart is { } bodyPart)
                        {
                            rendered.SetMeta("opennv_nif_body_part", bodyPart.BodyPart);
                            rendered.SetMeta("opennv_nif_body_part_flags", bodyPart.Flags);
                        }
                        try { output.AddChild(rendered); }
                        catch { if (GodotObject.IsInstanceValid(rendered) && rendered.GetParent() is null) rendered.Free(); throw; }
                        resources.Skin = null; resources.Mesh = null;
                        NodeCount++;
                        SurfaceCount++;
                        VertexCount += partition.VertexMap.Length;
                        TriangleCount += resources.TriangleCount;
                    }
                    // The queue is LIFO; retain source partition order.
                    deferPartition!("partition-publish", Publish);
                    deferPartition("partition-upload", Upload);
                    deferPartition("partition-prepare", Prepare);
                }
                if (deferPartition is null)
                    foreach (var partition in partitions) PublishPartition(partition);
                else if (PreparedHardwarePartitions is not null && retainPartition is not null)
                    foreach (var partition in partitions.Reverse()) SchedulePartition(partition);
                else
                    foreach (var partition in partitions.Reverse())
                        deferPartition("partition", () => PublishPartition(partition));
            }
            if (deferPartition is null) PrepareMaterialAndPartitions();
            else
            {
                deferPartition("material", PrepareMaterialAndPartitions);
                // A creature's source texture payloads have already been read
                // by its worker. Publish each ordinary 2D texture in its own
                // scene-thread slice; the real material still validates and
                // resolves every source input, including any failed warm-up.
                if (PreparedHardwarePartitions is not null && _materialOverride is null)
                {
                    var warm = new List<(string Path, bool Normal, int Slot)>();
                    try
                    {
                        var shaders = geometry.Properties.Where(index => index >= 0).Select(_source.ReadObject)
                            .OfType<FalloutNifShaderProperty>().ToArray();
                        if (shaders.Length == 1 && shaders[0].TextureSet >= 0 &&
                            _source.ReadObject(shaders[0].TextureSet) is FalloutNifShaderTextureSet textures &&
                            textures.Textures.Length == FalloutTextureSlots)
                            for (var slot = DiffuseTextureSlot; slot <= EmissiveTextureSlot; slot++)
                                if (!string.IsNullOrEmpty(textures.Textures[slot]))
                                    warm.Add((textures.Textures[slot], slot == NormalTextureSlot, slot));
                    }
                    catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
                    {
                        // Preserve the real material owner's source-specific refusal.
                    }
                    // Shader code/resource creation is a separate scene-thread slice.
                    // The material owner still validates all properties and inputs.
                    deferPartition("lighting-shader", () =>
                    {
                        try
                        {
                            var properties = geometry.Properties.Where(index => index >= 0).Select(_source.ReadObject).ToArray();
                            var shaders = properties.OfType<FalloutNifShaderProperty>().ToArray();
                            var alphas = properties.OfType<FalloutNifAlphaProperty>().ToArray();
                            var stencils = properties.OfType<FalloutNifStencilProperty>().ToArray();
                            if (shaders.Length != 1 || alphas.Length > 1 || stencils.Length > 1 ||
                                (shaders[0].ShaderFlags & NativeNifRefractionMaterial.Flags) != 0) return;
                            using var material = new StandardMaterial3D
                            {
                                TextureRepeat = FalloutNifTextureAddressing.RepeatForGodot(shaders[0].TextureClampMode),
                            };
                            ApplyStencil(material, stencils.SingleOrDefault());
                            if (alphas.Length == 0 && shaders[0].TextureSet >= 0 && _source.ReadObject(shaders[0].TextureSet) is FalloutNifShaderTextureSet stone && Stone(stone.Textures)) material.CullMode = BaseMaterial3D.CullModeEnum.Disabled;
                            NativeNifLightingMaterial.WarmShader(shaders[0], alphas.SingleOrDefault(),
                                material.CullMode, material.TextureRepeat);
                        }
                        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
                        {
                            // The normal material build retries and reports its own source error.
                        }
                    });
                    foreach (var texture in warm.AsEnumerable().Reverse())
                        deferPartition($"texture:{texture.Slot}", () =>
                        {
                            try { _ = LoadTexture(texture.Path, texture.Normal); }
                            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
                            {
                                // Failed speculative warming is retried by BuildMaterial.
                            }
                        });
                }
            }
        }

        private Godot.Collections.Array BuildHardwareSkinArrays(
            FalloutNifGeometry geometry, FalloutNifMeshData data, FalloutNifHardwareSkinPartition partition)
        {
            if (data.AdditionalData != -1)
                throw new NotSupportedException("Actor source mesh has unsupported additional attributes.");
            RequireAttributeCount(data.Normals.Length, data.Vertices.Length, "normals", data.Block.Index);
            RequireAttributeCount(data.Tangents.Length, data.Vertices.Length, "tangents", data.Block.Index);
            RequireAttributeCount(data.Bitangents.Length, data.Vertices.Length, "bitangents", data.Block.Index);
            RequireAttributeCount(data.Colors.Length, data.Vertices.Length, "colors", data.Block.Index);
            var map = partition.VertexMap;
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = map.Select(index => ConvertVector(data.Vertices[index]) * _unitsToMetres).ToArray();
            if (data.Normals.Length > 0)
                arrays[(int)Mesh.ArrayType.Normal] = map.Select(index => ConvertVector(data.Normals[index])).ToArray();
            if (data.Tangents.Length > 0)
                arrays[(int)Mesh.ArrayType.Tangent] = BuildTangents(data with
                {
                    Normals = map.Select(index => data.Normals[index]).ToArray(),
                    Tangents = map.Select(index => data.Tangents[index]).ToArray(),
                    Bitangents = map.Select(index => data.Bitangents[index]).ToArray(),
                });
            if (data.Colors.Length > 0)
            {
                var colors = VertexColors(geometry, data);
                arrays[(int)Mesh.ArrayType.Color] = map.Select(index => colors[index]).ToArray();
            }
            if (data.TextureCoordinates.Length > 0)
            {
                RequireAttributeCount(data.TextureCoordinates[0].Length, data.Vertices.Length, "UVs", data.Block.Index);
                arrays[(int)Mesh.ArrayType.TexUV] = map.Select(index => data.TextureCoordinates[0][index])
                    .Select(uv => new Vector2(uv.U, uv.V)).ToArray();
            }
            arrays[(int)Mesh.ArrayType.Bones] = partition.BoneIndices;
            arrays[(int)Mesh.ArrayType.Weights] = partition.Weights;
            arrays[(int)Mesh.ArrayType.Index] = FalloutNifTriangleWinding.ToGodotIndices(partition.Triangles);
            return arrays;
        }

        internal Node3D Build(int blockIndex)
        {
            if (!_active.Add(blockIndex))
                throw new InvalidDataException($"NIF visual hierarchy contains a cycle at block {blockIndex}.");
            if (!_owned.Add(blockIndex))
                throw new InvalidDataException(
                    $"NIF visual block {blockIndex} has more than one owning parent.");
            try
            {
                var block = _source.Blocks[blockIndex];
                return block.TypeName switch
                {
                    "NiNode" or "NiBone" or "BSFadeNode" or "BSMultiBoundNode" or "BSRangeNode" or "BSBlastNode" or "BSDamageStage" or "BSDebrisNode" or "NiBillboardNode" or "BSValueNode" or "BSMasterParticleSystem" or "BSOrderedNode" => BuildNode(_source.ReadNode(blockIndex)),
                    "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape" => BuildGeometry(_source.ReadGeometry(blockIndex)),
                    "NiParticleSystem" or "BSStripParticleSystem" => BuildParticleSystem((FalloutNifParticleSystem)_source.ReadObject(blockIndex)),
                    "NiAmbientLight" => BuildAmbientLight(
                        (FalloutNifAmbientLight)_source.ReadObject(blockIndex)),
                    "NiPointLight" => BuildPointLight(
                        (FalloutNifPointLight)_source.ReadObject(blockIndex)),
                    "NiCamera" => BuildCameraMount((FalloutNifCamera)_source.ReadObject(blockIndex)),
                    _ => throw new NotSupportedException(
                        $"Reachable NIF visual block {blockIndex} type {block.TypeName} is unsupported."),
                };
            }
            finally
            {
                _active.Remove(blockIndex);
            }
        }

        internal Node3D BuildStaticChild(int blockIndex, bool omitEditorMarkers)
        {
            var inherited = _omitInheritedEditorMarkers;
            try
            {
                _omitInheritedEditorMarkers = omitEditorMarkers;
                return BuildBranch(blockIndex) ?? new Node3D { Name = $"NifBlock{blockIndex}Refused" };
            }
            finally { _omitInheritedEditorMarkers = inherited; }
        }

        // A camera block is a place to look from. Whoever films with it reads its transform and lens; it draws nothing itself.
        private Node3D BuildCameraMount(FalloutNifCamera source)
        {
            var result = CreateNode(source.Name, source.Block.Index, source.Transform, source.Flags);
            result.SetMeta("opennv_nif_camera_frustum", new float[] { source.Left, source.Right, source.Top, source.Bottom, source.Near, source.Far });
            result.SetMeta("opennv_nif_camera_orthographic", source.Orthographic);
            _nodes.Add(source.Block.Index, result); NodeCount++;
            return result;
        }

        private Node3D BuildNode(FalloutNifNode source)
        {
            if (source.MultiBound >= 0)
            {
                var bound = _source.ReadObject(source.MultiBound) as FalloutNifMultiBound ??
                    throw new InvalidDataException("Multi-bound node has an invalid bounds link.");
                // Bounds only decide when the engine may skip a branch; the renderer measures its own.
                _ = Part("bounds", bound.Data, () => _source.ReadObject(bound.Data));
            }
            if (_oneBoneSkinInstances.TryGetValue(source.Block.Index, out var skinInstance))
            {
                if (source.Value is { Flags: not 0 })
                    throw new NotSupportedException("BSValueNode one-bone world-axis skin publication is unbound.");
                return BuildOneBoneSkeleton(source, skinInstance);
            }
            RequirePlainVisualState(source.Block, -1, [], [], -1);
            var collision = VisualDonor ? null : Part("collision", source.Block.Index, () => ValidateVisualCollision(source.Block, source.CollisionObject));
            if (source.Effects.Any(reference => reference != -1))
                Refuse("effects", source.Block.Index, new NotSupportedException(
                    $"NIF node {source.Block.Index} has unsupported dynamic effects."));
            var result = CreateNode(source.Name, source.Block.Index, source.Transform, source.Flags);
            result.SetMeta("opennv_nif_source_node", true);
            var inheritedEditorMarkers = _omitInheritedEditorMarkers;
            try
            {
                var children = source.Value is { } value ? NativeNifWorldAxes.Attach(result, value.Flags) : result;
                if (children != result && collision is not null)
                    throw new NotSupportedException("BSValueNode world-axis collision publication has no qualified Havok owner.");
                if (source.Block.TypeName == "BSFadeNode") result.SetMeta("opennv_nif_fade_node", true);
                if (source.Range is { } range)
                {
                    result.SetMeta("opennv_nif_range", new int[] { range.Minimum, range.Maximum, range.Current });
                    result.SetMeta("opennv_nif_range_type", source.Block.TypeName);
                    if (range.Minimum > range.Maximum) throw new InvalidDataException("NIF damage range is inverted.");
                    result.Visible = range.Current >= range.Minimum && range.Current <= range.Maximum;
                    result.ProcessMode = result.Visible ? Node.ProcessModeEnum.Inherit : Node.ProcessModeEnum.Disabled;
                }
                if (RigidFaceBind is not null)
                {
                    if (source.Controller != -1 || source.CollisionObject != -1)
                        throw new NotSupportedException("Rigid FaceGen export hierarchy has an unbound transform or collision owner.");
                    result.Transform = Transform3D.Identity;
                }
                _nodes.Add(source.Block.Index, result);
                PreserveCollisionMetadata(result, collision);
                AddCollision(children, collision);
                _ = Part("controller", source.Block.Index, () => ValidateNodeController(source, result));
                var reachableCollision = HasReachableCollision(source.Block.Index, []);
                var omitEditorMarkers = ValidateExtraData(
                    source.Block,
                    source.ExtraData,
                    reachableCollision) || inheritedEditorMarkers;
                _omitInheritedEditorMarkers = omitEditorMarkers;
                PreserveExtraDataMetadata(result, source.ExtraData);
                NodeCount++;
                foreach (var child in source.Children)
                    if (child != -1)
                    {
                        if (omitEditorMarkers && IsEditorMarkerRoot(child))
                            // Whatever hangs under the editor's marker is the editor's. The game drops the whole branch.
                            result.SetMeta("opennv_nif_editor_marker_dropped", child);
                        else if (UnboundPropertyFreeLod is not null &&
                            _source.Blocks[child].TypeName is ("NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape") &&
                            _source.ReadGeometry(child) is { } unbound && unbound.Properties.All(index => index == -1))
                            UnboundPropertyFreeLod(unbound);
                        else if (SelectedGeometryName is not null && _source.Blocks[child].TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape" &&
                            !_source.ReadGeometry(child).Name.Equals(SelectedGeometryName, StringComparison.OrdinalIgnoreCase))
                        {
                            var omitted = CreateNode(_source.ReadGeometry(child).Name, child, _source.ReadGeometry(child).Transform, 0);
                            omitted.SetMeta("opennv_nif_geometry_disposition", "not-selected-by-equipment");
                            children.AddChild(omitted);
                        }
                        else if (DeferStaticChild is { } defer)
                            defer(children, child, omitEditorMarkers);
                        else if (BuildBranch(child) is { } branch)
                            children.AddChild(branch);
                    }
                if (source.ParticleMaster is { } master)
                {
                    if (master.MaximumEmitters == 0 || master.ParticleSystems.Length == 0)
                        throw new InvalidDataException("Particle master has no source emitter capacity or systems.");
                    foreach (var system in master.ParticleSystems)
                    {
                        if (_source.Blocks[system].TypeName is not ("NiParticleSystem" or "BSStripParticleSystem"))
                            throw new InvalidDataException("Particle master refers to a non-particle system.");
                        if (!_nodes.ContainsKey(system) && !_owned.Contains(system) && BuildBranch(system) is { } branch) children.AddChild(branch);
                    }
                    result.SetMeta("opennv_particle_master_capacity", master.MaximumEmitters);
                }
                if (source.Value is { } addon) _ = Part("addon", source.Block.Index, () => BindAddon(result, addon, children));
                if (source.SortBound is { } sort)
                {
                    var sorting = new NativeNifAlphaSortBound();
                    sorting.SetMeta("center", ConvertVector(sort.Center) * _unitsToMetres);
                    sorting.SetMeta("radius", sort.Radius * _unitsToMetres);
                    sorting.SetMeta("static", sort.Static);
                    children.AddChild(sorting);
                }
                if (source.Billboard is { } mode)
                {
                    var billboard = new NativeNifBillboard();
                    children.AddChild(billboard);
                    _ = Part("billboard", source.Block.Index, () => billboard.Configure(children, mode));
                }
                return result;
            }
            catch
            {
                // This subtree is not attached to its caller until Build returns.
                // A rejected descendant must release its already-built siblings
                // and Havok bodies here, before the outer scene cleanup runs.
                result.Free();
                throw;
            }
            finally { _omitInheritedEditorMarkers = inheritedEditorMarkers; }
        }

        private Node3D BuildAmbientLight(FalloutNifAmbientLight source, bool managed = false)
        {
            RequirePlainVisualState(source.Block, managed ? -1 : source.Controller, source.ExtraData,
                source.Properties, source.CollisionObject);
            if (_referencedDynamicEffects.Contains(source.Block.Index))
                throw new NotSupportedException(
                    $"NIF ambient light {source.Block.Index} requires an exact subtree-lighting contract " +
                    $"(switch={source.SwitchState}, dimmer={source.Dimmer:R}, " +
                    $"ambient={source.Ambient.R:R},{source.Ambient.G:R},{source.Ambient.B:R}, " +
                    $"diffuse={source.Diffuse.R:R},{source.Diffuse.G:R},{source.Diffuse.B:R}, " +
                    $"specular={source.Specular.R:R},{source.Specular.G:R},{source.Specular.B:R}, " +
                    $"affected=[{string.Join(',', source.AffectedNodes)}]).");
            var result = CreateNode(source.Name, source.Block.Index, source.Transform, source.Flags, managed);
            result.SetMeta("opennv_nif_unreferenced_ambient_light", true);
            result.SetMeta("opennv_nif_ambient_switch", source.SwitchState);
            result.SetMeta("opennv_nif_ambient_dimmer", source.Dimmer);
            NodeCount++;
            return result;
        }

        private Node3D BuildPointLight(FalloutNifPointLight source)
        {
            // A NiDynamicEffect is applied through the node effect lists. Mere
            // presence in the visual tree does not light every mesh in a cell.
            // Keep the authored object and its parameters; an actual reference
            // still requires the subtree-lighting owner and fails closed above.
            var light = source.Light;
            var managed = light.Controller >= 0 && _source.ReadObject(light.Controller) is FalloutNifLightColorController;
            var result = BuildAmbientLight(light, managed);
            if (result is NativeNifLightSocket socket)
            {
                _nodes.Add(light.Block.Index, socket);
                socket.Sample(new Color(light.Diffuse.R, light.Diffuse.G, light.Diffuse.B));
            }
            result.RemoveMeta("opennv_nif_unreferenced_ambient_light");
            result.SetMeta("opennv_nif_unreferenced_point_light", true);
            result.SetMeta("opennv_nif_point_attenuation", new Vector3(source.ConstantAttenuation,
                source.LinearAttenuation, source.QuadraticAttenuation));
            return result;
        }

        private Skeleton3D BuildOneBoneSkeleton(FalloutNifNode source, int skinInstance)
        {
            RequirePlainVisualState(source.Block, source.Controller, source.ExtraData,
                source.Properties, source.CollisionObject);
            if (source.Children.Any(reference => reference != -1) ||
                source.Effects.Any(reference => reference != -1))
                throw new NotSupportedException(
                    $"NIF skin bone {source.Block.Index} has descendants outside the proven one-bone contract.");
            var boneName = SourceName(source.Name, source.Block.Index);
            var result = new Skeleton3D
            {
                Name = boneName,
                Visible = (source.Flags & HiddenFlag) == 0,
            };
            result.AddBone(boneName);
            result.SetBoneRest(0, ConvertTransform(source.Transform));
            result.SetMeta("opennv_nif_skin_instance", skinInstance);
            result.SetMeta("opennv_nif_bone_block", source.Block.Index);
            _nodes.Add(source.Block.Index, result);
            NodeCount++;
            return result;
        }

        private bool HasReachableCollision(int blockIndex, HashSet<int> visited)
        {
            if (!visited.Add(blockIndex))
                return false;
            var block = _source.Blocks[blockIndex];
            if (block.TypeName is "NiNode" or "NiBone" or "BSFadeNode" or "BSMultiBoundNode")
            {
                var node = _source.ReadNode(blockIndex);
                if (node.CollisionObject != -1 &&
                    _source.ReadObject(node.CollisionObject) is FalloutNifCollisionObject)
                    return true;
                return node.Children.Where(reference => reference != -1)
                    .Any(reference => HasReachableCollision(reference, visited));
            }
            if (block.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape")
            {
                var geometry = _source.ReadGeometry(blockIndex);
                return geometry.CollisionObject != -1 &&
                    _source.ReadObject(geometry.CollisionObject) is FalloutNifCollisionObject;
            }
            return false;
        }

        private void BuildDirectVisibilityController(FalloutNifVisibilityController controller, Node3D node)
        {
            FalloutNifControllerClock.Validate(controller.Time);
            var sampler = new FalloutNifBoolAnimation(_source, controller.Interpolator);
            _directControllerSequences.Add(new RuntimeNifControllerSequence(
                $"DirectVisibility{controller.Block.Index}", (uint)(controller.Time.Flags >> 1) & 3U,
                controller.Time.Frequency, controller.Time.StartTime, controller.Time.StopTime,
                [new RuntimeNifControllerChannel(time => node.Visible = sampler.Sample(time))])
            { DirectClock = controller.Time });
            node.SetMeta("opennv_nif_direct_visibility_controller", controller.Block.Index);
        }

        private bool TryPreserveConstantBindTransform(
            FalloutNifNode owner,
            Node3D node,
            FalloutNifTransformController controller)
        {
            if (controller.Time.Flags != DormantManagerFlags ||
                controller.Time.Frequency != 1.0f || controller.Time.Phase != 0.0f ||
                controller.Time.StopTime <= controller.Time.StartTime ||
                controller.Time.Target != owner.Block.Index || controller.Time.UnknownInteger != 0 ||
                controller.Interpolator == -1 ||
                _source.ReadObject(controller.Interpolator) is not
                    FalloutNifTransformInterpolator interpolator ||
                interpolator.Data != -1 || interpolator.Scale != float.MinValue)
                return false;

            var source = owner.Transform;
            if (!NearlyEqual(interpolator.Translation.X, source.Translation.X) ||
                !NearlyEqual(interpolator.Translation.Y, source.Translation.Y) ||
                !NearlyEqual(interpolator.Translation.Z, source.Translation.Z))
                return false;
            var quaternionLengthSquared = interpolator.Rotation.W * interpolator.Rotation.W +
                interpolator.Rotation.X * interpolator.Rotation.X +
                interpolator.Rotation.Y * interpolator.Rotation.Y +
                interpolator.Rotation.Z * interpolator.Rotation.Z;
            if (!NearlyEqual(quaternionLengthSquared, 1.0f))
                return false;
            var rotation = QuaternionRowMajor(interpolator.Rotation);
            if (!rotation.Zip(source.RotationRowMajor, NearlyEqual).All(value => value))
                return false;

            node.SetMeta("opennv_nif_constant_bind_transform_controller", controller.Block.Index);
            node.SetMeta("opennv_nif_constant_bind_transform_interpolator", interpolator.Block.Index);
            node.SetMeta("opennv_nif_constant_bind_transform_start", controller.Time.StartTime);
            node.SetMeta("opennv_nif_constant_bind_transform_stop", controller.Time.StopTime);
            node.SetMeta("opennv_nif_constant_bind_transform_runtime_enabled", false);
            return true;
        }

        private bool TryBuildDirectTransformController(
            FalloutNifNode owner,
            Node3D node,
            FalloutNifTransformController controller)
        {
            if (controller.Time.StopTime <= controller.Time.StartTime || controller.Time.StartTime == float.MaxValue ||
                controller.Time.Target != owner.Block.Index || controller.Interpolator == -1)
                return false;
            if ((controller.Time.Flags & 0x38) == 0)
            {
                // The owned sniper-rifle channels retain complete negative-
                // time keys but have their source Active bit cleared. Decode
                // those declarations; an inactive controller publishes no pose.
                _ = new FalloutNifAnimationSampler(_source, controller.Interpolator);
                node.SetMeta("opennv_nif_inactive_transform_controller", controller.Block.Index);
                return true;
            }
            FalloutNifControllerClock.Validate(controller.Time);
            var cycleType = (uint)(controller.Time.Flags >> 1) & 3U;
            var sampler = new FalloutNifAnimationSampler(_source, controller.Interpolator);
            var sourceTransform = owner.Transform;
            var channel = new RuntimeNifControllerChannel(time =>
            {
                var sample = sampler.Sample(time);
                var rotation = sample.Rotation is { } value ? QuaternionRowMajor(value) : sourceTransform.RotationRowMajor;
                node.Transform = ConvertTransform(new FalloutNifTransform(
                    sample.Translation ?? sourceTransform.Translation, rotation, sample.Scale ?? sourceTransform.Scale));
            });
            _directControllerSequences.Add(new RuntimeNifControllerSequence(
                $"DirectTransform{controller.Block.Index}",
                cycleType,
                controller.Time.Frequency,
                controller.Time.StartTime,
                controller.Time.StopTime,
                [channel])
            { DirectClock = controller.Time });
            node.SetMeta("opennv_nif_direct_transform_controller", controller.Block.Index);
            return true;
        }

        private bool TryApplyStaticTransformController(
            FalloutNifNode owner,
            Node3D node,
            FalloutNifTransformController controller)
        {
            if (controller.Time.StopTime != controller.Time.StartTime ||
                controller.Time.Target != owner.Block.Index || controller.Interpolator == -1 ||
                _source.ReadObject(controller.Interpolator) is not FalloutNifTransformInterpolator interpolator)
                return false;
            var translation = interpolator.Translation.X == float.MinValue &&
                interpolator.Translation.Y == float.MinValue &&
                interpolator.Translation.Z == float.MinValue
                ? owner.Transform.Translation
                : interpolator.Translation;
            var scale = interpolator.Scale == float.MinValue
                ? owner.Transform.Scale
                : interpolator.Scale;
            var lengthSquared = interpolator.Rotation.W * interpolator.Rotation.W +
                interpolator.Rotation.X * interpolator.Rotation.X +
                interpolator.Rotation.Y * interpolator.Rotation.Y +
                interpolator.Rotation.Z * interpolator.Rotation.Z;
            var rotation = NearlyEqual(lengthSquared, 1.0f)
                ? QuaternionRowMajor(interpolator.Rotation)
                : owner.Transform.RotationRowMajor;
            if (interpolator.Data != -1)
            {
                if (_source.ReadObject(interpolator.Data) is not FalloutNifTransformData data)
                    return false;
                if (data.QuaternionRotations.Length != 0)
                    rotation = QuaternionRowMajor(data.QuaternionRotations[0].Value);
                else if (data.XyzRotations.Length == 3 &&
                    data.XyzRotations.All(keys => keys.Length != 0))
                    rotation = EulerXyzRowMajor(
                        data.XyzRotations[0][0].Value,
                        data.XyzRotations[1][0].Value,
                        data.XyzRotations[2][0].Value);
                if (data.Translations.Length != 0)
                    translation = data.Translations[0].Value;
                if (data.Scales.Length != 0)
                    scale = data.Scales[0].Value;
            }
            node.Transform = ConvertTransform(new FalloutNifTransform(translation, rotation, scale));
            node.SetMeta("opennv_nif_static_transform_controller", controller.Block.Index);
            return true;
        }

        private static bool ValidateDirectRotation(
            FalloutNifTransformData data,
            float start,
            float stop)
        {
            if (data.RotationType == 4)
                return data.XyzRotations.Length == 3 &&
                    data.QuaternionRotations.Length == 0 &&
                    data.XyzRotations.All(keys => ValidateQuadraticKeys(keys, start, stop));
            return data.RotationType is 1U or 2U && data.XyzRotations.Length == 0 &&
                data.QuaternionRotations.Length >= 2 &&
                data.QuaternionRotations[0].Time == start &&
                data.QuaternionRotations[^1].Time == stop &&
                data.QuaternionRotations.Zip(data.QuaternionRotations.Skip(1),
                    (left, right) => right.Time > left.Time).All(value => value);
        }

        private static FalloutNifQuaternion SampleQuaternion(
            IReadOnlyList<FalloutNifQuaternionKey> keys,
            float time)
        {
            if (time <= keys[0].Time)
                return keys[0].Value;
            if (time >= keys[^1].Time)
                return keys[^1].Value;
            for (var index = 0; index + 1 < keys.Count; ++index)
            {
                var first = keys[index];
                var second = keys[index + 1];
                if (time > second.Time)
                    continue;
                var amount = (time - first.Time) / (second.Time - first.Time);
                var left = new Quaternion(
                    first.Value.X, first.Value.Y, first.Value.Z, first.Value.W).Normalized();
                var right = new Quaternion(
                    second.Value.X, second.Value.Y, second.Value.Z, second.Value.W).Normalized();
                var value = left.Slerp(right, amount).Normalized();
                return new FalloutNifQuaternion(value.W, value.X, value.Y, value.Z);
            }
            throw new InvalidDataException("NIF quaternion controller interval was not found.");
        }

        private static float[] QuaternionRowMajor(FalloutNifQuaternion value)
        {
            var xx = value.X * value.X;
            var yy = value.Y * value.Y;
            var zz = value.Z * value.Z;
            var xy = value.X * value.Y;
            var xz = value.X * value.Z;
            var yz = value.Y * value.Z;
            var wx = value.W * value.X;
            var wy = value.W * value.Y;
            var wz = value.W * value.Z;
            return
            [
                1.0f - 2.0f * (yy + zz), 2.0f * (xy - wz), 2.0f * (xz + wy),
                2.0f * (xy + wz), 1.0f - 2.0f * (xx + zz), 2.0f * (yz - wx),
                2.0f * (xz - wy), 2.0f * (yz + wx), 1.0f - 2.0f * (xx + yy),
            ];
        }

        private static bool NearlyEqual(float left, float right) =>
            MathF.Abs(left - right) <= ConstantBindTransformTolerance;

        private void ValidateBoneLodController(
            FalloutNifNode owner,
            Node3D node,
            FalloutNifBoneLodController controller)
        {
            if (controller.Time.Flags != DormantManagerFlags ||
                controller.Time.Frequency != 1.0f || controller.Time.Phase != 0.0f ||
                controller.Time.StartTime != float.MaxValue ||
                controller.Time.StopTime != float.MinValue ||
                controller.Time.Target != owner.Block.Index || controller.Time.UnknownInteger != 0 ||
                controller.LodCount == 0 || controller.Lod >= controller.LodCount ||
                controller.DeclaredNodeGroupCount != controller.LodCount ||
                controller.NodeGroups.Length != controller.LodCount ||
                controller.Time.NextController == -1 ||
                _source.Blocks[controller.Time.NextController].TypeName != "NiTransformController")
                throw new NotSupportedException(
                    $"NIF bone LOD controller {controller.Block.Index} is outside the admitted metadata contract.");

            var descendants = new HashSet<int>();
            CollectNodeDescendants(owner.Block.Index, descendants);
            descendants.Remove(owner.Block.Index);
            var groupedNodes = new HashSet<int>();
            foreach (var group in controller.NodeGroups)
            {
                foreach (var reference in group)
                {
                    if (reference == -1 || !descendants.Contains(reference) ||
                        _source.Blocks[reference].TypeName is not ("NiNode" or "NiBone" or "BSFadeNode" or "BSMultiBoundNode") ||
                        !groupedNodes.Add(reference))
                        throw new NotSupportedException(
                            $"NIF bone LOD controller {controller.Block.Index} has an invalid or repeated bone.");
                }
            }

            node.SetMeta("opennv_nif_bone_lod_controller", controller.Block.Index);
            node.SetMeta("opennv_nif_bone_lod_current", controller.Lod);
            node.SetMeta("opennv_nif_bone_lod_count", controller.LodCount);
            node.SetMeta("opennv_nif_bone_lod_declared_node_group_count",
                controller.DeclaredNodeGroupCount);
            for (var groupIndex = 0; groupIndex < controller.NodeGroups.Length; ++groupIndex)
                node.SetMeta($"opennv_nif_bone_lod_group_{groupIndex}",
                    controller.NodeGroups[groupIndex]);
            node.SetMeta("opennv_nif_bone_lod_runtime_enabled", false);
        }

        private void CollectNodeDescendants(int blockIndex, HashSet<int> descendants)
        {
            if (!descendants.Add(blockIndex))
                return;
            var node = _source.ReadNode(blockIndex);
            foreach (var child in node.Children.Where(reference => reference != -1 &&
                _source.Blocks[reference].TypeName is "NiNode" or "NiBone" or "BSFadeNode" or "BSMultiBoundNode"))
                CollectNodeDescendants(child, descendants);
        }

        internal void BuildControllerPlayers(Node3D root, bool particlesAlreadyConfigured = false)
        {
            if (!particlesAlreadyConfigured) ConfigureParticleSystems();
            foreach (var manager in _controllerManagers)
            {
                var palette = (FalloutNifDefaultAvObjectPalette)_source.ReadObject(manager.ObjectPalette);
                var paletteByName = new Dictionary<string, int>(StringComparer.Ordinal);
                foreach (var value in palette.Objects) paletteByName.TryAdd(value.Name, value.Object);
                var sequences = manager.Sequences.Where(reference => reference != -1).Select(reference => Part("clip", reference, () => BuildControllerSequence(
                    manager,
                    paletteByName,
                    _source.ReadControllerSequence(reference)))).OfType<RuntimeNifControllerSequence>().ToArray();
                if (sequences.Length == 0) continue;
                var player = new RuntimeNifControllerPlayer
                {
                    Name = $"NifControllerManager{manager.Block.Index}",
                    SourceController = manager.Block.Index,
                    SourceSha256 = _source.Sha256,
                };
                // Own the node before source validation can reject its configuration.
                root.AddChild(player);
                player.Configure(sequences, autoStartManagedLoops: AutoStartManagedLoops);
                player.SetMeta("opennv_nif_controller_manager", manager.Block.Index);
                player.SetMeta("opennv_nif_source_sequences", sequences.Select(value => value.Name).ToArray());
            }
            foreach (var socket in _nodes.Values.OfType<NativeNifLightSocket>())
                if (!socket.HasChannel)
                    Refuse("light", -1, new NotSupportedException($"NIF point light {socket.Name} has no bound diffuse channel."));
            foreach (var sequence in _directControllerSequences)
            {
                var player = new RuntimeNifControllerPlayer
                {
                    Name = sequence.Name,
                };
                root.AddChild(player);
                player.Configure([sequence]);
                if (sequence.DirectClock is { } clock && (clock.Flags & 8) != 0 && player.ActiveSequence is null) player.PlaySourceSequence(sequence.Name);
                player.SetMeta("opennv_nif_direct_controller", true);
            }
        }

        private RuntimeNifControllerSequence BuildControllerSequence(
            FalloutNifControllerManager manager,
            IReadOnlyDictionary<string, int> palette,
            FalloutNifControllerSequence sequence)
        {
            if (!float.IsFinite(sequence.Frequency) || sequence.Frequency <= 0 || !float.IsFinite(sequence.StartTime) ||
                !float.IsFinite(sequence.StopTime) || sequence.StopTime <= sequence.StartTime)
                throw new NotSupportedException(
                    $"NIF sequence {sequence.Block.Index} has an unsupported timing contract.");
            _ = Part("notes", sequence.Block.Index, () => _source.RequireNoActiveAnimationNotes(sequence));
            var channels = new List<RuntimeNifControllerChannel>();
            foreach (var link in sequence.ControlledBlocks)
            {
                // A clip may name a curve it never filled in, or an object this copy of the model no longer has. The engine plays the rest.
                if (link.Interpolator == -1) continue;
                if (!palette.TryGetValue(link.NodeName, out var targetBlock) ||
                    !_nodes.TryGetValue(targetBlock, out var targetNode))
                {
                    Refuse("clip-target", sequence.Block.Index, new NotSupportedException(
                        $"NIF sequence {sequence.Block.Index} target {link.NodeName} is not uniquely reachable."));
                    continue;
                }
                if (Part($"clip-link:{link.NodeName}:{link.ControllerType}", sequence.Block.Index, () => link.ControllerType switch
                {
                    "NiTransformController" => BuildTransformChannel(
                        sequence, link, targetBlock, targetNode),
                    "NiVisController" => BuildManagedVisibilityChannel(sequence, link, targetBlock, targetNode),
                    "NiLightColorController" => BuildLightChannel(sequence, link, targetBlock, targetNode),
                    "NiMaterialColorController" or "NiTextureTransformController" or
                        "NiAlphaController" or "BSMaterialEmittanceMultController" => BuildManagedMaterialChannel(
                        sequence, link, targetBlock),
                    "BSRefractionStrengthController" or "BSRefractionFirePeriodController" => BuildRefractionChannel(sequence, link, targetBlock),
                    "NiGeomMorpherController" => BuildManagedMorphChannel(sequence, link, targetBlock),
                    "NiPSysEmitterCtlr" or "NiPSysEmitterSpeedCtlr" or "NiPSysEmitterLifeSpanCtlr" or
                        "NiPSysEmitterInitialRadiusCtlr" or "NiPSysModifierActiveCtlr" or "NiPSysGravityStrengthCtlr" => BuildParticleChannel(sequence, link, targetBlock),
                    _ => throw new NotSupportedException(
                        $"NIF sequence {sequence.Block.Index} controller {link.ControllerType} is unsupported."),
                }) is { } channel) channels.Add(channel);
            }
            return new RuntimeNifControllerSequence(
                sequence.Name, sequence.CycleType, sequence.Frequency,
                sequence.StartTime, sequence.StopTime, channels)
            {
                SourceSequence = sequence.Block.Index,
                TextKeys = sequence.TextKeys == -1 ? [] : ((FalloutNifTextKeyExtraData)_source.ReadObject(sequence.TextKeys)).Keys,
            };
        }

        private RuntimeNifControllerChannel BuildTransformChannel(
            FalloutNifControllerSequence sequence,
            FalloutNifControllerLink link,
            int targetBlock,
            Node3D target)
        {
            // The palette names the target. The companion's own list is only the engine's allocation of blend slots.
            if (!string.IsNullOrEmpty(link.PropertyType) || !string.IsNullOrEmpty(link.Variable1) || !string.IsNullOrEmpty(link.Variable2))
                throw new NotSupportedException(
                    $"NIF sequence {sequence.Block.Index} transform target is outside its manager binding.");
            var sourceTransform = _source.ReadObject(targetBlock) switch
            {
                FalloutNifNode node => node.Transform,
                FalloutNifGeometry geometry => geometry.Transform,
                FalloutNifParticleSystem particle => particle.Geometry.Transform,
                _ => throw new NotSupportedException("Managed transform target has no source-local transform."),
            };
            // Managed NIFs use the same keyed/constant/spline interpolator
            // contract as KF playback. A component without authored data keeps
            // the instance's source bind value; it is not a missing clip.
            var sampler = new FalloutNifAnimationSampler(_source, link.Interpolator);
            return new RuntimeNifControllerChannel(time =>
            {
                var sample = sampler.Sample(time);
                var rotation = sample.Rotation is { } value ? QuaternionRowMajor(value) : sourceTransform.RotationRowMajor;
                target.Transform = ConvertTransform(new FalloutNifTransform(
                    sample.Translation ?? sourceTransform.Translation, rotation, sample.Scale ?? sourceTransform.Scale));
            });
        }

        private RuntimeNifControllerChannel BuildLightChannel(FalloutNifControllerSequence sequence,
            FalloutNifControllerLink link, int block, Node3D node)
        {
            // One colour controller can span several individually timed clips.
            // It must contain the sequence and bind that same point, blend
            // interpolator, palette link and diffuse target in every clip.
            if (node is not NativeNifLightSocket socket || link.PropertyType.Length != 0 ||
                link.Variable1 != "Diffuse" || link.Variable2.Length != 0 ||
                _source.ReadObject(block) is not FalloutNifPointLight point || point.Light.Controller != link.Controller ||
                _source.ReadObject(link.Controller) is not FalloutNifLightColorController { TargetColor: 0 } controller ||
                controller.Time.Target != block ||
                _source.ReadObject(link.Interpolator) is not FalloutNifPoint3Interpolator interpolator ||
                interpolator.Data >= 0 && (_source.ReadObject(interpolator.Data) is not FalloutNifPositionData { Keys: var written } ||
                    !ValidateQuadraticKeys(written, sequence.StartTime, sequence.StopTime)))
                throw new NotSupportedException($"NIF sequence {sequence.Block.Index} point-light colour binding is incomplete.");
            socket.HasChannel = true;
            var keys = interpolator.Data >= 0 ? ((FalloutNifPositionData)_source.ReadObject(interpolator.Data)).Keys : null;
            return new RuntimeNifControllerChannel(time =>
            {
                var value = keys is null ? interpolator.Value : SampleVector(keys, time);
                socket.Sample(new Color(Math.Max(0, value.X), Math.Max(0, value.Y), Math.Max(0, value.Z)));
            });
        }

        private RuntimeNifControllerChannel BuildMaterialColorChannel(
            FalloutNifControllerSequence sequence,
            FalloutNifControllerLink link,
            int targetBlock)
        {
            if (link.PropertyType != "NiMaterialProperty" || link.Variable1 != "SELF_ILLUM" ||
                !string.IsNullOrEmpty(link.Variable2) ||
                _source.ReadObject(link.Controller) is not FalloutNifMaterialColorController controller ||
                controller.TargetColor != MaterialColorSelfIllumination ||
                !ValidateManagedControllerTime(controller.Time, sequence) ||
                _source.ReadObject(controller.Interpolator) is not FalloutNifBlendPoint3Interpolator blend ||
                !ValidateBlend(blend.Flags, blend.ArraySize, blend.WeightThreshold, blend.Value) ||
                _source.ReadObject(link.Interpolator) is not FalloutNifPoint3Interpolator interpolator ||
                interpolator.Data == -1 ||
                _source.ReadObject(interpolator.Data) is not FalloutNifPositionData data ||
                !ValidateQuadraticKeys(data.Keys, sequence.StartTime, sequence.StopTime) ||
                !_source.ReadGeometry(targetBlock).Properties.Contains(controller.Time.Target) ||
                !_materials.TryGetValue(controller.Time.Target, out var materials))
                throw new NotSupportedException(
                    $"NIF sequence {sequence.Block.Index} material-color channel is incomplete.");
            return new RuntimeNifControllerChannel(time =>
            {
                var value = SampleVector(data.Keys, time);
                var color = new Color(value.X, value.Y, value.Z);
                foreach (var material in materials)
                {
                    if (material is ShaderMaterial effect && material.ResourceName == NativeNifEffectMaterial.ResourceIdentity)
                        NativeNifEffectMaterial.ApplyEmissiveColor(effect, new Vector3(color.R, color.G, color.B));
                    else if (material is ShaderMaterial shader)
                        shader.SetShaderParameter(EmissiveColorParameter, new Vector3(color.R, color.G, color.B));
                    else if (material is StandardMaterial3D standard)
                    {
                        standard.EmissionEnabled = true;
                        standard.Emission = color;
                        if (standard.ShadingMode == BaseMaterial3D.ShadingModeEnum.Unshaded)
                            standard.AlbedoColor = new Color(color.R, color.G, color.B, standard.AlbedoColor.A);
                    }
                }
            });
        }

        private RuntimeNifControllerChannel BuildTextureTransformChannel(
            FalloutNifControllerSequence sequence,
            FalloutNifControllerLink link,
            int targetBlock)
        {
            if (link.PropertyType != "NiTexturingProperty" || link.Variable1 is not ("0-0-TT_TRANSLATE_V" or "0-0-TT_TRANSLATE_U") ||
                !string.IsNullOrEmpty(link.Variable2) ||
                _source.ReadObject(link.Controller) is not FalloutNifTextureTransformController controller ||
                controller.ShaderMap || controller.TextureSlot != TextureTransformBaseSlot ||
                controller.Operation is not (0 or TextureTransformTranslateV) ||
                link.Variable1 != (controller.Operation == 0 ? "0-0-TT_TRANSLATE_U" : "0-0-TT_TRANSLATE_V") ||
                (controller.Time.Flags & 0x40) == 0 ||
                _source.ReadObject(controller.Interpolator) is not FalloutNifBlendFloatInterpolator { Flags: 1 } ||
                !_source.ReadGeometry(targetBlock).Properties.Contains(controller.Time.Target) ||
                !_materials.TryGetValue(controller.Time.Target, out var materials))
                throw new NotSupportedException(
                    $"NIF sequence {sequence.Block.Index} texture-transform channel is incomplete.");
            var sampler = new FalloutNifFloatAnimation(_source, link.Interpolator);
            return new RuntimeNifControllerChannel(time =>
            {
                var value = sampler.Sample(time);
                foreach (var material in materials)
                {
                    if (material is ShaderMaterial effect && material.ResourceName == NativeNifEffectMaterial.ResourceIdentity)
                    {
                        var offset = effect.GetShaderParameter(SourceUvOffsetParameter).AsVector2();
                        effect.SetShaderParameter(SourceUvOffsetParameter, controller.Operation == 0 ? new Vector2(value, offset.Y) : new Vector2(offset.X, value));
                    }
                    else if (material is StandardMaterial3D standard)
                        standard.Uv1Offset = controller.Operation == 0 ? new Vector3(value, standard.Uv1Offset.Y, standard.Uv1Offset.Z) : new Vector3(standard.Uv1Offset.X, value, standard.Uv1Offset.Z);
                    else throw new NotSupportedException("Texture transform material has no parameter owner.");
                }
            });
        }

        private static bool ValidateManagedControllerTime(
            FalloutNifTimeController time,
            FalloutNifControllerSequence sequence) =>
            time.NextController == -1 && time.Flags == DormantMultiTargetFlags &&
            time.Frequency == 1.0f && time.Phase == 0.0f &&
            time.StartTime == sequence.StartTime && time.StopTime == sequence.StopTime &&
            time.Target != -1;

        private static bool ValidateBlend(
            byte flags,
            byte arraySize,
            float threshold,
            float value) =>
            flags == ManagerControlledBlendFlags &&
            arraySize == ManagerControlledBlendArraySize && threshold == 0.0f &&
            value == float.MinValue;

        private static bool ValidateBlend(
            byte flags,
            byte arraySize,
            float threshold,
            FalloutNifVector3 value) =>
            flags == ManagerControlledBlendFlags &&
            arraySize == ManagerControlledBlendArraySize && threshold == 0.0f &&
            value.X == float.MinValue && value.Y == float.MinValue && value.Z == float.MinValue;

        private static bool ValidateQuadraticKeys(
            IReadOnlyList<FalloutNifScalarKey> keys,
            float start,
            float stop) =>
            keys.Count >= 2 && keys[0].Time == start && keys[^1].Time == stop &&
            keys.All(key => key.Interpolation == QuadraticControllerKeyType &&
                key.Forward is not null && key.Backward is not null);

        private static bool ValidateQuadraticKeys(
            IReadOnlyList<FalloutNifVectorKey> keys,
            float start,
            float stop) =>
            keys.Count >= 2 && keys[0].Time == start && keys[^1].Time == stop &&
            keys.All(key => key.Interpolation == QuadraticControllerKeyType &&
                key.Forward is not null && key.Backward is not null);

        private static float SampleScalar(IReadOnlyList<FalloutNifScalarKey> keys, float time)
        {
            if (time <= keys[0].Time)
                return keys[0].Value;
            if (time >= keys[^1].Time)
                return keys[^1].Value;
            for (var index = 0; index + 1 < keys.Count; ++index)
            {
                var first = keys[index];
                var second = keys[index + 1];
                if (time > second.Time)
                    continue;
                var amount = (time - first.Time) / (second.Time - first.Time);
                var squared = amount * amount;
                var cubed = squared * amount;
                return first.Value * (2.0f * cubed - 3.0f * squared + 1.0f) +
                    second.Value * (-2.0f * cubed + 3.0f * squared) +
                    first.Backward!.Value * (cubed - 2.0f * squared + amount) +
                    second.Forward!.Value * (cubed - squared);
            }
            throw new InvalidDataException("NIF scalar controller interval was not found.");
        }

        private static FalloutNifVector3 SampleVector(
            IReadOnlyList<FalloutNifVectorKey> keys,
            float time)
        {
            if (time <= keys[0].Time)
                return keys[0].Value;
            if (time >= keys[^1].Time)
                return keys[^1].Value;
            for (var index = 0; index + 1 < keys.Count; ++index)
            {
                var first = keys[index];
                var second = keys[index + 1];
                if (time > second.Time)
                    continue;
                var amount = (time - first.Time) / (second.Time - first.Time);
                var squared = amount * amount;
                var cubed = squared * amount;
                return HermiteVector(
                    first.Value,
                    second.Value,
                    first.Backward!.Value,
                    second.Forward!.Value,
                    amount,
                    squared,
                    cubed);
            }
            throw new InvalidDataException("NIF vector controller interval was not found.");
        }

        private static FalloutNifVector3 HermiteVector(
            FalloutNifVector3 first,
            FalloutNifVector3 second,
            FalloutNifVector3 firstTangent,
            FalloutNifVector3 secondTangent,
            float amount,
            float squared,
            float cubed) => new(
            Hermite(first.X, second.X, firstTangent.X, secondTangent.X, amount, squared, cubed),
            Hermite(first.Y, second.Y, firstTangent.Y, secondTangent.Y, amount, squared, cubed),
            Hermite(first.Z, second.Z, firstTangent.Z, secondTangent.Z, amount, squared, cubed));

        private static float Hermite(
            float first,
            float second,
            float firstTangent,
            float secondTangent,
            float amount,
            float squared,
            float cubed) =>
            first * (2.0f * cubed - 3.0f * squared + 1.0f) +
            second * (-2.0f * cubed + 3.0f * squared) +
            firstTangent * (cubed - 2.0f * squared + amount) +
            secondTangent * (cubed - squared);

        private static float[] EulerXyzRowMajor(float x, float y, float z)
        {
            var halfX = x * HalfAngleScale;
            var halfY = y * HalfAngleScale;
            var halfZ = z * HalfAngleScale;
            var cx = MathF.Cos(halfX);
            var cy = MathF.Cos(halfY);
            var cz = MathF.Cos(halfZ);
            var sx = MathF.Sin(halfX);
            var sy = MathF.Sin(halfY);
            var sz = MathF.Sin(halfZ);
            var w = cx * cy * cz - sx * sy * sz;
            var qx = sx * cy * cz + cx * sy * sz;
            var qy = cx * sy * cz - sx * cy * sz;
            var qz = cx * cy * sz + sx * sy * cz;
            return
            [
                1.0f - 2.0f * (qy * qy + qz * qz), 2.0f * (qx * qy + qz * w),
                2.0f * (qx * qz - qy * w), 2.0f * (qx * qy - qz * w),
                1.0f - 2.0f * (qx * qx + qz * qz), 2.0f * (qy * qz + qx * w),
                2.0f * (qx * qz + qy * w), 2.0f * (qy * qz - qx * w),
                1.0f - 2.0f * (qx * qx + qy * qy),
            ];
        }

        private Node3D BuildGeometry(FalloutNifGeometry source)
        {
            var geometryMorph = Part("morph", source.Block.Index, () => ReadManagedMorph(source));
            _ = Part("controller", source.Block.Index, () => RequirePlainVisualState(source.Block, source.Controller, [], [], -1, geometryMorph?.ControllerBlocks));
            var collision = VisualDonor ? null : Part("collision", source.Block.Index, () => ValidateVisualCollision(source.Block, source.CollisionObject));
            _ = ValidateExtraData(
                source.Block,
                source.ExtraData,
                collisionContract: collision is not null);
            if (source.MaterialNames.Length != 0 || source.MaterialExtraData.Length != 0)
                Refuse("material-table", source.Block.Index, new NotSupportedException(
                    $"NIF geometry {source.Block.Index} uses an unsupported material table."));
            // Far-land squares under the sea and emptied placeholders keep their name and place and draw nothing.
            if (source.Data == -1 || !_source.ReadMeshData(source.Data).Triangles.Any(triangle =>
                triangle.A != triangle.B && triangle.B != triangle.C && triangle.A != triangle.C))
            {
                var nothing = CreateNode(source.Name, source.Block.Index, source.Transform, source.Flags);
                nothing.SetMeta("opennv_nif_geometry_disposition", "authored-without-triangles");
                _nodes.Add(source.Block.Index, nothing); NodeCount++;
                PreserveCollisionMetadata(nothing, collision); AddCollision(nothing, collision);
                return nothing;
            }
            var data = ReadOwnedMeshData(source);
            if (geometryMorph is not null) data = geometryMorph.BaseGeometry(data);
            FalloutNifLandscapeMorphData? morph = null;
            if (data.AdditionalData != -1)
            {
                morph = _source.ReadObject(data.AdditionalData) as FalloutNifLandscapeMorphData ??
                    throw new NotSupportedException($"NIF geometry data {data.Block.Index} has unbound additional vertex data.");
                RequireAttributeCount(morph.Heights.Length, data.Vertices.Length, "LOD morph heights", data.Block.Index);
            }
            if (data.Vertices.Length == 0 || data.Triangles.Length == 0)
                throw new InvalidDataException($"NIF geometry data {data.Block.Index} is empty.");
            RequireAttributeCount(data.Normals.Length, data.Vertices.Length, "normals", data.Block.Index);
            RequireAttributeCount(data.Tangents.Length, data.Vertices.Length, "tangents", data.Block.Index);
            RequireAttributeCount(data.Bitangents.Length, data.Vertices.Length, "bitangents", data.Block.Index);
            RequireAttributeCount(data.Colors.Length, data.Vertices.Length, "colors", data.Block.Index);
            // Every shader of the engine draws from the first set; one robot carries a spare.
            if (data.TextureCoordinates.Length >= 1)
                RequireAttributeCount(data.TextureCoordinates[0].Length, data.Vertices.Length,
                    "UVs", data.Block.Index);

            if (source.SkinInstance >= 0 && _source.ReadObject(source.SkinInstance) is FalloutNifSkinInstance embedded &&
                (embedded.Bones.Length > 1 || _sharedSkinBones.Contains(embedded.Bones[0])))
                return BuildEmbeddedSkin(source, data, embedded, collision, geometryMorph);

            FalloutNifOneBoneBinding? skinBinding = null;
            FalloutNifNode? skinBone = null;
            if (source.SkinInstance != -1)
            {
                var instance = _source.ReadObject(source.SkinInstance) as FalloutNifSkinInstance ??
                    throw new InvalidDataException(
                        $"NIF geometry {source.Block.Index} has an invalid skin-instance block.");
                var skinData = _source.ReadObject(instance.Data) as FalloutNifSkinData ??
                    throw new InvalidDataException(
                        $"NIF skin {instance.Block.Index} has an invalid skin-data block.");
                var partition = _source.ReadObject(instance.SkinPartition) as FalloutNifSkinPartition ??
                    throw new InvalidDataException(
                        $"NIF skin {instance.Block.Index} has an invalid skin-partition block.");
                try
                {
                    skinBinding = FalloutNifOneBoneSkin.Validate(
                        instance, skinData, partition, data.Vertices.Length);
                }
                catch (NotSupportedException)
                {
                    // One source bone does not imply the specialized head
                    // layout. Use the same partition and live-bone owner as
                    // other embedded skins; malformed data still fails there.
                    return BuildEmbeddedSkin(source, data, instance, collision, geometryMorph);
                }
                var skeletonRoot = _source.ReadNode(skinBinding.SkeletonRoot);
                skinBone = _source.ReadNode(skinBinding.Bone);
                if (!skeletonRoot.Children.Contains(source.Block.Index) ||
                    !skeletonRoot.Children.Contains(skinBinding.Bone))
                    throw new NotSupportedException(
                        $"NIF skin {instance.Block.Index} does not use the proven sibling-root hierarchy.");
            }

            var immutable = source.SkinInstance == -1 && geometryMorph is null && _geometryOwner is null && MorphOwner is null;
            var shareMesh = ShareImmutableGeometry && immutable && morph is null && collision is null;
            var prepared = PreparedArrays(source, data, morph, cache: immutable && (source.Controller == -1 || shareMesh));
            var vertices = prepared.Vertices;
            var indices = prepared.Indices;
            if (indices.Length == 0)
                throw new InvalidDataException($"NIF geometry data {data.Block.Index} contains no non-degenerate triangles.");

            ArrayMesh CreateMesh()
            {
                using var arrays = new Godot.Collections.Array();
                arrays.Resize((int)Mesh.ArrayType.Max);
                arrays[(int)Mesh.ArrayType.Vertex] = vertices;
                if (prepared.Normals.Length != 0) arrays[(int)Mesh.ArrayType.Normal] = prepared.Normals;
                if (prepared.Tangents.Length != 0) arrays[(int)Mesh.ArrayType.Tangent] = prepared.Tangents;
                if (prepared.Colors.Length != 0) arrays[(int)Mesh.ArrayType.Color] = prepared.Colors;
                if (prepared.Uv.Length != 0) arrays[(int)Mesh.ArrayType.TexUV] = prepared.Uv;
                if (morph is not null) arrays[(int)Mesh.ArrayType.TexUV2] = prepared.MorphHeights;
                if (skinBinding is not null)
                {
                    arrays[(int)Mesh.ArrayType.Bones] = skinBinding.BoneIndices;
                    arrays[(int)Mesh.ArrayType.Weights] = skinBinding.Weights;
                }
                arrays[(int)Mesh.ArrayType.Index] = indices;
                var mesh = new ArrayMesh();
                if (shareMesh) mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
                else mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays,
                    BuildMorphArrays(mesh, source, data, arrays, Enumerable.Range(0, data.Vertices.Length).ToArray()));
                return mesh;
            }

            var material = BuildMaterial(source);
            var mesh = shareMesh ? ImmutableMesh(source.Block.Index, CreateMesh) : CreateMesh();
            if (!shareMesh) mesh.SurfaceSetMaterial(0, material);
            var result = new MeshInstance3D();
            try
            {
                result.Name = SourceName(source.Name, source.Block.Index);
                result.Transform = ConvertTransform(source.Transform);
                result.Visible = (source.Flags & HiddenFlag) == 0;
                result.Mesh = mesh;
                if (shareMesh) result.SetSurfaceOverrideMaterial(0, material);
                // A retained export shape without a shader has no runtime
                // draw pass. Keep its source geometry and identity; Godot's
                // default material must not turn it into a visible solid.
                result.Layers = material.HasMeta("opennv_nif_no_render_shader") ? 0u : 1u;
                result.SetMeta("opennv_nif_geometry_block", source.Block.Index);
                result.SetMeta("opennv_nif_nonfinite_uv_components", prepared.Uv.Sum(uv =>
                    (float.IsFinite(uv.X) ? 0 : 1) + (float.IsFinite(uv.Y) ? 0 : 1)));
                if (geometryMorph is not null) RegisterManagedMorph(source, geometryMorph, result);
                if (morph is not null) result.SetMeta("opennv_landscape_morph_targets", morph.Heights.Length);
                result.SetMeta("opennv_nif_source_name", source.Name);
                if (RigidFaceBind is { } faceBind)
                {
                    if (skinBinding is not null)
                        throw new NotSupportedException("Rigid FaceGen shape must be unskinned.");
                    // FaceGen uses the head's model basis, including its scale.
                    // Component export rotation/scale are not applied again; owned
                    // mouth/eye exports also contain non-unit rounding residues.
                    result.Transform = faceBind * new Transform3D(Basis.Identity,
                        ConvertVector(source.Transform.Translation) * _unitsToMetres);
                }
                _nodes.Add(source.Block.Index, result);
                if (skinBinding is not null && skinBone is not null)
                {
                    var boneName = SourceName(skinBone.Name, skinBone.Block.Index);
                    var skin = new Skin();
                    skin.SetBindCount(1);
                    skin.SetBindBone(0, 0);
                    skin.SetBindName(0, boneName);
                    skin.SetBindPose(0, ConvertTransform(skinBinding.InverseBind));
                    result.Skin = skin;
                    result.Skeleton = new NodePath($"../{boneName}");
                    result.SetMeta("opennv_nif_skin_instance", source.SkinInstance);
                }
                PreserveCollisionMetadata(result, collision);
                AddCollision(result, collision);
                NodeCount++;
                SurfaceCount++;
                VertexCount += vertices.Length;
                TriangleCount += indices.Length / 3;
                return result;
            }
            catch
            {
                // Geometry remains detached until Build returns it to its
                // visual parent. Own its skin, mesh and attached collision
                // through every late binding or source rejection.
                result.Free();
                throw;
            }
        }

        private Color[] VertexColors(FalloutNifGeometry geometry, FalloutNifMeshData data)
        {
            var shader = geometry.Properties.Where(index => index >= 0).Select(_source.ReadObject)
                .OfType<FalloutNifShaderProperty>().SingleOrDefault();
            var usesAlpha = shader is null || (shader.ShaderFlags & ShaderFlagVertexAlpha) != 0;
            return data.Colors.Select(value => FalloutNifVertexColorState.Project(value, usesAlpha))
                .Select(value => new Color(value.R, value.G, value.B, value.A)).ToArray();
        }

        private Godot.Collections.Array<Godot.Collections.Array> BuildMorphArrays(ArrayMesh mesh, FalloutNifGeometry geometry,
            FalloutNifMeshData data, Godot.Collections.Array sourceArrays, int[] vertexMap)
        {
            var result = new Godot.Collections.Array<Godot.Collections.Array>();
            var targets = MorphOwner?.Invoke(_source, geometry, data);
            if (targets is null) targets = ReadManagedMorph(geometry)?.RelativeDeltas();
            if (targets is null) return result;
            // Godot packs every blend-shape normal/tangent as a unit direction;
            // a zero relative delta cannot survive that representation. Use
            // absolute targets with normalized blending so the source basis
            // cancels independently of simultaneous expression weights.
            mesh.BlendShapeMode = Mesh.BlendShapeMode.Normalized;
            var baseVertices = sourceArrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            foreach (var (name, values) in targets)
            {
                if (values.Length != data.Vertices.Length) throw new InvalidDataException("Source morph vertex order differs from geometry.");
                mesh.AddBlendShape(name);
                var arrays = new Godot.Collections.Array();
                arrays.Resize((int)Mesh.ArrayType.Max);
                arrays[(int)Mesh.ArrayType.Vertex] = vertexMap.Select((index, row) => baseVertices[row] +
                    GamebryoCoordinate.ConvertVector(new(values[index].X, values[index].Y, values[index].Z)) * _unitsToMetres).ToArray();
                // Dynamic expression normal recomputation is a separate lane;
                // blinking must not add an unrelated packed unit direction.
                if (sourceArrays[(int)Mesh.ArrayType.Normal].VariantType != Variant.Type.Nil)
                    arrays[(int)Mesh.ArrayType.Normal] = sourceArrays[(int)Mesh.ArrayType.Normal];
                if (sourceArrays[(int)Mesh.ArrayType.Tangent].VariantType != Variant.Type.Nil)
                    arrays[(int)Mesh.ArrayType.Tangent] = sourceArrays[(int)Mesh.ArrayType.Tangent];
                result.Add(arrays);
            }
            return result;
        }

        private FalloutNifMeshData ReadOwnedMeshData(FalloutNifGeometry geometry)
        {
            var source = _source.ReadMeshData(geometry.Data);
            if (_geometryOwner is null)
                return source;
            var result = _geometryOwner(_source, geometry, source);
            if (result.Block != source.Block || result.Vertices.Length != source.Vertices.Length ||
                !result.Triangles.SequenceEqual(source.Triangles))
                throw new InvalidDataException("Actor geometry owner changed source mesh identity, vertex count or topology.");
            return result;
        }

        private bool ValidateExtraData(
            FalloutNifBlock owner,
            IReadOnlyList<int> references,
            bool collisionContract)
        {
            var omitEditorMarkers = false;
            foreach (var reference in references.Where(reference => reference != -1))
            {
                if (Part("extra-data", reference, () => _source.ReadObject(reference)) is not { } declared) continue;
                switch (declared)
                {
                    case FalloutNifBsxFlags flags:
                        var hasEditorMarker = HasDirectEditorMarker(owner);
                        try
                        {
                            FalloutNifBsxContract.Validate(flags.Flags, new FalloutNifBsxEvidence(
                                collisionContract,
                                HasReachableBlendCollision(owner.Index, []),
                                HasReachableConstrainedCollision(owner.Index, []),
                                hasEditorMarker,
                                HasExternalEmittanceShader(), _source.Blocks.Any(block => block.TypeName == "BSValueNode")));
                        }
                        catch (NotSupportedException error)
                        {
                            Refuse("bsx-flags", owner.Index, new NotSupportedException(
                                $"NIF visual block {owner.Index} has unsupported BSX flags " +
                                $"0x{flags.Flags:x8}: {error.Message}", error));
                        }
                        omitEditorMarkers |=
                            (flags.Flags & FalloutNifBsxContract.EditorMarkers) != 0;
                        break;
                    case FalloutNifStringExtraData:
                    case FalloutNifIntegerExtraData:
                    case FalloutNifFloatExtraData:
                    case FalloutNifDecalPlacementExtraData:
                    case FalloutNifTextKeyExtraData:
                    case FalloutNifBound:
                    case FalloutNifFurnitureMarker:
                    case FalloutNifBinaryExtraData:
                        break;
                    default:
                        Refuse("extra-data", owner.Index, new NotSupportedException(
                            $"NIF visual block {owner.Index} has unsupported extra-data block {reference} " +
                            $"({_source.ReadObject(reference).Block.TypeName})."));
                        break;
                }
            }
            return omitEditorMarkers;
        }

        private bool HasDirectEditorMarker(FalloutNifBlock owner) =>
            owner.TypeName is "NiNode" or "NiBone" or "BSFadeNode" or "BSMultiBoundNode" &&
            _source.ReadNode(owner.Index).Children
                .Any(reference => reference != -1 && IsEditorMarkerRoot(reference));

        private bool HasReachableBlendCollision(int blockIndex, HashSet<int> visited) =>
            HasReachableCollisionMatching(blockIndex, visited, collision => collision.IsBlend);

        private bool HasReachableConstrainedCollision(int blockIndex, HashSet<int> visited) =>
            HasReachableCollisionMatching(blockIndex, visited, collision =>
                collision.Body != -1 &&
                _source.ReadObject(collision.Body) is FalloutNifRigidBody body &&
                body.Constraints.Length != 0);

        private bool HasReachableCollisionMatching(
            int blockIndex,
            HashSet<int> visited,
            Func<FalloutNifCollisionObject, bool> predicate)
        {
            if (!visited.Add(blockIndex))
                return false;
            var block = _source.Blocks[blockIndex];
            if (block.TypeName is "NiNode" or "NiBone" or "BSFadeNode" or "BSMultiBoundNode")
            {
                var node = _source.ReadNode(blockIndex);
                if (node.CollisionObject != -1 &&
                    _source.ReadObject(node.CollisionObject) is FalloutNifCollisionObject collision &&
                    predicate(collision))
                    return true;
                return node.Children.Where(reference => reference != -1)
                    .Any(reference => HasReachableCollisionMatching(reference, visited, predicate));
            }
            if (block.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape")
            {
                var geometry = _source.ReadGeometry(blockIndex);
                return geometry.CollisionObject != -1 &&
                    _source.ReadObject(geometry.CollisionObject) is FalloutNifCollisionObject collision &&
                    predicate(collision);
            }
            return false;
        }

        private bool IsEditorMarkerRoot(int blockIndex) =>
            _source.Blocks[blockIndex].TypeName is "NiNode" or "NiBone" or "BSFadeNode" or "BSMultiBoundNode" &&
            _source.ReadNode(blockIndex).Name.Equals("EditorMarker", StringComparison.Ordinal);

        private void PreserveExtraDataMetadata(Node3D node, IReadOnlyList<int> references)
        {
            var integerIndex = 0;
            foreach (var reference in references.Where(reference => reference != -1))
            {
                switch (Part("extra-data", reference, () => _source.ReadObject(reference)))
                {
                    case FalloutNifBsxFlags flags:
                        node.SetMeta("opennv_nif_bsx_flags", flags.Flags);
                        break;
                    case FalloutNifFurnitureMarker furniture:
                        node.SetMeta("opennv_nif_furniture_positions", furniture.Positions.Length);
                        break;
                    case FalloutNifIntegerExtraData integer:
                        node.SetMeta($"opennv_nif_integer_extra_data_{integerIndex}_name", integer.Name);
                        node.SetMeta($"opennv_nif_integer_extra_data_{integerIndex}_value", integer.Value);
                        integerIndex++;
                        break;
                }
            }
            if (integerIndex != 0)
                node.SetMeta("opennv_nif_integer_extra_data_count", integerIndex);
        }

        private bool HasExternalEmittanceShader() => _source.Blocks
            .Where(block => block.TypeName is "BSShaderPPLightingProperty" or
                "BSShaderNoLightingProperty")
            .Select(block => _source.ReadObject(block.Index))
            .Any(shader => shader switch
            {
                FalloutNifShaderProperty lighting =>
                    (lighting.ShaderFlags & ShaderFlagExternalEmittance) != 0,
                FalloutNifNoLightingProperty unlit =>
                    (unlit.ShaderFlags & ShaderFlagExternalEmittance) != 0,
                _ => false,
            });

        private FalloutNifCollisionObject? ValidateVisualCollision(
            FalloutNifBlock owner,
            int reference)
        {
            if (reference == -1)
                return null;
            if (_source.ReadObject(reference) is FalloutNifCollisionObject phantomAttachment &&
                phantomAttachment.Body >= 0 &&
                _source.ReadObject(phantomAttachment.Body) is FalloutNifSimpleShapePhantom or FalloutNifAabbPhantom)
                return phantomAttachment;
            if (_source.ReadObject(reference) is not FalloutNifCollisionObject collision ||
                collision.Target != owner.Index ||
                (collision.Flags & ~SupportedCollisionFlags) != 0 ||
                collision.Body == -1 ||
                _source.Blocks[collision.Body].TypeName is not ("bhkRigidBody" or "bhkRigidBodyT"))
                throw new NotSupportedException(
                    $"NIF visual block {owner.Index} has an unsupported collision attachment.");
            return collision;
        }

        private static void PreserveCollisionMetadata(
            Node3D node,
            FalloutNifCollisionObject? collision)
        {
            if (collision is null)
                return;
            node.SetMeta("opennv_nif_collision_object", collision.Block.Index);
            node.SetMeta("opennv_nif_collision_body", collision.Body);
            node.SetMeta("opennv_nif_blend_collision", collision.IsBlend);
            node.SetMeta("opennv_nif_collision_flags", collision.Flags);
        }

        private void AddCollision(Node3D owner, FalloutNifCollisionObject? attachment)
        {
            if (attachment is null || Part("collision", attachment.Block.Index, () => _source.ReadObject(attachment.Body) is (FalloutNifSimpleShapePhantom or FalloutNifAabbPhantom) and var phantom
                ? NativeNifCollisionBuilder.BuildPhantom(_source, attachment, phantom, _unitsToMetres)
                : NativeNifCollisionBuilder.Build(_source, attachment, _unitsToMetres)) is not { } built)
                return;
            owner.AddChild(built.Body);
            if (built.Body is PhysicsBody3D body) _collisionBodies.Add(attachment.Body, body);
            CollisionBodyCount++;
            CollisionShapeCount += built.Shapes;
            CollisionTriangleCount += built.Triangles;
        }

        private readonly Dictionary<int, PhysicsBody3D> _collisionBodies = [];

        internal void BuildModelConstraints(Node3D root)
        {
            var constraints = _collisionBodies.Where(body => !body.Value.GetMeta("opennv_nif_collision_pinned").AsBool())
                .SelectMany(body => ((FalloutNifRigidBody)_source.ReadObject(body.Key)).Constraints).Where(_source.IsJoint).Distinct();
            foreach (var index in constraints.ToArray()) _ = Part("joint", index, () => BuildModelConstraint(root, index));
        }

        private void BuildModelConstraint(Node3D root, int index)
        {
            var header = _source.ReadConstraintHeader(index);
            if (!_collisionBodies.TryGetValue(header.EntityA, out var first) ||
                !_collisionBodies.TryGetValue(header.EntityB, out var second) ||
                first.GetMeta("opennv_nif_collision_pinned").AsBool() || second.GetMeta("opennv_nif_collision_pinned").AsBool())
                throw new NotSupportedException("Source hinge has no independent pair of model bodies.");
            Node joint = header.WrappedType == 7 ? new RuntimeNifRagdollJoint() : new RuntimeNifHingeJoint();
            {
                try
                {
                    if (joint is RuntimeNifRagdollJoint cone) cone.Configure(_source.ReadRagdollConstraint(index), first, second, _unitsToMetres);
                    else ((RuntimeNifHingeJoint)joint).Configure(_source.ReadHingeConstraint(index), first, second, _unitsToMetres);
                    root.AddChild(joint);
                }
                catch
                {
                    // The scene owns the joint only after AddChild succeeds.
                    joint.Free();
                    throw;
                }
            }
        }

        internal Material BuildMaterial(FalloutNifGeometry geometry, Color? hairColor = null, IReadOnlyList<string>? texturePaths = null)
        {
            var overridden = _materialOverride?.Invoke(_source, geometry);
            if (overridden is not null)
                return overridden;
            var result = Part<Material>("material", geometry.Block.Index, () => BuildMaterialCore(geometry, hairColor, texturePaths)) ?? PlainMaterial(geometry);
            if (result is not StandardMaterial3D && result.ResourceName is not
                (NativeNifLightingMaterial.ResourceIdentity or NativeNifEffectMaterial.ResourceIdentity or NativeNifRefractionMaterial.ResourceIdentity))
                return result;
            foreach (var reference in geometry.Properties.Where(reference => reference != -1))
            {
                if (Part("property", reference, () => _source.ReadObject(reference)) is not (FalloutNifMaterialProperty or
                    FalloutNifTexturingProperty or FalloutNifShaderProperty))
                    continue;
                if (!_materials.TryGetValue(reference, out var values))
                {
                    values = [];
                    _materials.Add(reference, values);
                }
                values.Add(result);
                if (values.Count == 1 && _source.ReadObject(reference) is FalloutNifMaterialProperty property &&
                    property.Controller >= 0)
                    _ = Part("material-controller", property.Block.Index, () => BindDirectMaterialControllers(property, values));
                if (values.Count == 1 && _source.ReadObject(reference) is FalloutNifShaderProperty shader &&
                    shader.Controller >= 0 && NativeNifRefractionMaterial.HasDirectController(_source, shader))
                    if (Part("refraction-controller", shader.Block.Index, () => NativeNifRefractionMaterial.DirectChannel(_source, shader, values)) is { } channel)
                        _directControllerSequences.Add(channel);
            }
            return result;
        }

        private Material BuildMaterialCore(FalloutNifGeometry geometry, Color? hairColor, IReadOnlyList<string>? texturePaths)
        {
            if (Part<Material>("sky", geometry.Block.Index, () => NativeNifSkyMaterial.TryBuild(_source, geometry)) is { } sky) return sky;
            if (Part<Material>("far-land", geometry.Block.Index, () => NativeNifLodMaterial.TryBuild(_source, geometry)) is { } lod) return lod;
            FalloutNifShaderProperty? shader = null;
            FalloutNifNoLightingProperty? noLighting = null;
            FalloutNifMaterialProperty? material = null;
            FalloutNifAlphaProperty? alpha = null;
            FalloutNifTexturingProperty? texturing = null;
            FalloutNifStencilProperty? stencil = null;
            foreach (var reference in geometry.Properties.Where(reference => reference != -1))
            {
                switch (_source.ReadObject(reference))
                {
                    case FalloutNifTallGrassShaderProperty grass when shader is null && noLighting is null:
                        shader = Lit(grass.Block, grass.Name, grass.ExtraData, grass.Controller, grass.Smooth, grass.ShaderFlags, grass.ShaderFlags2, 0);
                        texturePaths ??= [grass.FileName, "", "", "", "", ""];
                        break;
                    case FalloutNifTileShaderProperty tile when noLighting is null:
                        noLighting = Unlit(tile.Block, tile.Name, tile.ExtraData, tile.Controller, tile.Smooth, tile.ShaderFlags & ~64u, tile.ShaderFlags2,
                            tile.EnvironmentMapScale, tile.TextureClampMode, tile.FileName);
                        break;
                    case FalloutNifSkyShaderProperty dome when noLighting is null:
                        noLighting = Unlit(dome.Block, dome.Name, dome.ExtraData, dome.Controller, dome.Smooth, dome.ShaderFlags & ~64u, dome.ShaderFlags2,
                            dome.EnvironmentMapScale, dome.TextureClampMode, dome.FileName);
                        break;
                    case FalloutNifWaterShaderProperty:
                        return PlacedWater();
                    case FalloutNifShaderProperty value when shader is null:
                        shader = value;
                        break;
                    case FalloutNifMaterialProperty value when material is null:
                        material = value;
                        break;
                    case FalloutNifNoLightingProperty value when noLighting is null:
                        noLighting = value;
                        break;
                    case FalloutNifAlphaProperty value when alpha is null:
                        alpha = value;
                        break;
                    case FalloutNifTexturingProperty value when texturing is null:
                        texturing = value;
                        break;
                    case FalloutNifStencilProperty value when stencil is null:
                        stencil = value;
                        break;
                    case FalloutNifShaderProperty:
                        throw new NotSupportedException(
                            $"NIF geometry {geometry.Block.Index} has multiple lighting shaders.");
                    case FalloutNifMaterialProperty:
                        throw new NotSupportedException(
                            $"NIF geometry {geometry.Block.Index} has multiple material properties.");
                    case FalloutNifNoLightingProperty:
                        throw new NotSupportedException(
                            $"NIF geometry {geometry.Block.Index} has multiple no-lighting shaders.");
                    case FalloutNifAlphaProperty:
                        throw new NotSupportedException(
                            $"NIF geometry {geometry.Block.Index} has multiple alpha properties.");
                    case FalloutNifTexturingProperty:
                        throw new NotSupportedException(
                            $"NIF geometry {geometry.Block.Index} has multiple legacy texturing properties.");
                    case FalloutNifStencilProperty:
                        throw new NotSupportedException(
                            $"NIF geometry {geometry.Block.Index} has multiple stencil properties.");
                    default:
                        throw new NotSupportedException(
                            $"NIF geometry {geometry.Block.Index} has unsupported property block {reference}.");
                }
            }
            if (shader is null && noLighting is null)
                return BuildVertexMaterialOnly(geometry, material);
            if (shader is not null && noLighting is not null)
                throw new NotSupportedException(
                    $"NIF geometry {geometry.Block.Index} must have exactly one supported shader.");
            if (noLighting is not null)
            {
                if (texturePaths is not null)
                {
                    if (texturePaths.Count != FalloutTextureSlots) throw new InvalidDataException("Record texture override requires six source slots.");
                    noLighting = noLighting with { FileName = texturePaths[0] };
                }
                return BuildNoLightingMaterial(noLighting, material, alpha, texturing, stencil, geometry.SkinInstance >= 0);
            }
            // The lighting shader owns every picture it draws. A leftover texture block from the exporter is not a second look.
            if (shader is null)
                throw new InvalidDataException(
                    $"NIF geometry {geometry.Block.Index} lost its validated lighting shader.");
            var supportedLightingFlags = SupportedShaderFlags | NativeNifRefractionMaterial.Flags |
                (geometry.SkinInstance == -1 ? 0U : ShaderFlagSkinned) |
                FalloutNpcAppearanceHairColor.ShaderFlag | FaceGenFlag | ParallaxOcclusionFlag;
            // Authored decal/single-pass surfaces already supply their mesh,
            // UVs and NiAlphaProperty. They use the same single lighting pass;
            // these flags do not request a projected Godot decal or new geometry.
            // Preserve their source depth and alpha states with the other draws.
            // Only the flags select refraction; ordinary glass can retain dormant values.
            var windowEnvironment = (shader.ShaderFlags & ShaderFlagWindowEnvironmentMapping) != 0;
            var parallax = (shader.ShaderFlags & (FalloutNifSurfaceInputs.ParallaxFlag | ParallaxOcclusionFlag)) != 0;
            var eyeEnvironment = (shader.ShaderFlags & ShaderFlagEyeEnvironmentMapping) != 0;
            var environment = (shader.ShaderFlags & ShaderFlagEnvironmentMapping) != 0 ||
                windowEnvironment || eyeEnvironment;
            FalloutNifShaderTextureSet textures;
            if (shader.TextureSet >= 0 && _source.ReadObject(shader.TextureSet) is FalloutNifShaderTextureSet declaredTextures) textures = declaredTextures;
            else if (texturePaths is not null) textures = new(shader.Block, texturePaths.ToArray());
            else
                throw new NotSupportedException(
                    $"NIF shader {shader.Block.Index} has no decoded texture set: " +
                    $"flags1=0x{shader.ShaderFlags:x8} textureSet={shader.TextureSet}.");
            if (texturePaths is not null)
            {
                if (texturePaths.Count != FalloutTextureSlots) throw new InvalidDataException("Record texture override requires six source slots.");
                textures = textures with { Textures = texturePaths.ToArray() };
            }
            if (textures.Textures.Length == FalloutTextureSlots &&
                textures.Textures[EnvironmentTextureSlot].Length != 0 && shader.ShaderType != SkinShaderType)
                environment = true;
            // A retained mask in slot 5 cannot select environment mapping by
            // itself. Only the selected environment path consumes that input;
            // dormant mask metadata must not reject the entire source model.
            if (textures.Textures.Length != FalloutTextureSlots)
                throw new NotSupportedException(
                    $"NIF shader {shader.Block.Index} uses an unsupported texture set: " +
                    $"flags1=0x{shader.ShaderFlags:x8} slots=" +
                    $"[{string.Join(',', textures.Textures.Select((path, index) => $"{index}:{path}"))}].");

            // Owned ordinary environment surfaces co-assert the shared bit
            // with the explicit environment-light-fade selector. Their fade
            // contribution has an owner; the shared bit does not select tree
            // billboarding. Keep rejecting that selector and shared-bit-only
            // environment variants whose lighting behavior remains unowned.
            var environmentLightFade = (shader.ShaderFlags2 & ShaderFlagEnvironmentMapLightFade) != 0;
            // NoFade disables decal distance fading only. Non-decal draws
            // retain their ordinary material alpha; explicit reference and
            // BSFadeNode opacity still belongs to the shared geometry owner.
            // Ordinary decal distance fading remains a separate unbound lane.
            var supportedLightingFlags2 = SupportedShaderFlags2 | ShaderFlagNoFade | NoMultisamplingFlag |
                (!environment || environmentLightFade ? ShaderFlagBillboardAndEnvironmentMapLightFade : 0U);
            if (shader.Controller != -1 && !IsManagedRefractionController(shader) &&
                !NativeNifRefractionMaterial.HasDirectController(_source, shader) || shader.ExtraData.Any(reference => reference != -1) ||
                shader.ShaderType is not (SupportedShaderType or SkinShaderType or 15 or 29) ||
                (shader.ShaderFlags & ~supportedLightingFlags) != 0 ||
                (shader.ShaderFlags2 & ~supportedLightingFlags2) != 0)
                // The surface still has its pictures and its light; only the extra effect the flag asks for is missing.
                Refuse("shader-effect", shader.Block.Index, new NotSupportedException(
                    $"NIF shader {shader.Block.Index} uses unsupported lighting semantics: " +
                    $"type={shader.ShaderType} flags1=0x{shader.ShaderFlags:x8} " +
                    $"flags2=0x{shader.ShaderFlags2:x8} clamp={shader.TextureClampMode} " +
                    $"refraction={shader.RefractionStrength}/{shader.RefractionFirePeriod}."));

            // The parallax flag selects slot 3. Owned hair/armor can retain an
            // inactive texture there; its presence alone does not select a
            // different shader or remove the whole actor.
            var result = new StandardMaterial3D
            {
                TextureRepeat = Repeats(shader.TextureClampMode, shader.Block.Index),
                Metallic = 0.0f,
                SpecularMode = (shader.ShaderFlags & ShaderFlagSpecular) == 0
                    ? BaseMaterial3D.SpecularModeEnum.Disabled
                    : BaseMaterial3D.SpecularModeEnum.SchlickGgx,
                Roughness = material is null ? 1.0f : GlossToRoughness(material.Glossiness),
                VertexColorUseAsAlbedo =
                    (shader.ShaderFlags & ShaderFlagVertexAlpha) != 0,
            };
            if (material is not null)
            {
                if ((material.Controller != -1 &&
                        !IsManagedMaterialController(material.Controller, material.Block.Index)) ||
                    material.ExtraData.Any(reference => reference != -1))
                    Refuse("material-controller", material.Block.Index, new NotSupportedException(
                        $"NIF material {material.Block.Index} uses unsupported controllers or extra data."));
                result.AlbedoColor = new Color(1.0f, 1.0f, 1.0f, material.Alpha);
                if (material.Controller != -1 || (material.EmissiveMultiple > 0.0f &&
                    (material.Emissive.R != 0.0f || material.Emissive.G != 0.0f || material.Emissive.B != 0.0f))
                    )
                {
                    result.EmissionEnabled = true;
                    result.Emission = new Color(material.Emissive.R, material.Emissive.G, material.Emissive.B);
                    result.EmissionEnergyMultiplier = material.EmissiveMultiple;
                }
            }
            result.AlbedoTexture = TextureOr(textures.Textures[DiffuseTextureSlot], normal: false, () => Absent(effect: false));
            var normal = TextureOr(textures.Textures[NormalTextureSlot], normal: true, () => null);
            if (normal is not null)
            {
                result.NormalEnabled = true;
                result.NormalTexture = normal;
            }
            // On skin that slot holds the blood-under-the-skin map. It is not a glow.
            var emissive = shader.ShaderType == SkinShaderType || (shader.ShaderFlags & FaceGenFlag) != 0
                ? null : LoadOptionalTexture(result, textures.Textures[EmissiveTextureSlot]);
            if (emissive is not null)
            {
                result.EmissionEnabled = true;
                result.Emission = Colors.White;
                result.EmissionTexture = emissive;
                result.EmissionOperator = BaseMaterial3D.EmissionOperatorEnum.Multiply;
            }
            if (environment)
            {
                // Without a bump picture the reflection follows the plain surface.
                normal ??= FlatNormal();
                var environmentMask = LoadOptionalTexture(result, textures.Textures[EnvironmentMaskTextureSlot]);
                var environmentScale = eyeEnvironment ? 1.0f : shader.EnvironmentMapScale;
                var environmentPicture = textures.Textures[EnvironmentTextureSlot].Length == 0 ? null
                    : Part<Texture>("environment", shader.Block.Index, () => LoadEnvironmentTexture(textures.Textures[EnvironmentTextureSlot]));
                if (environmentPicture is null)
                {
                    result.Metallic = Math.Clamp(environmentScale, 0.0f, 1.0f);
                    result.MetallicTexture = environmentMask;
                }
                else
                {
                    result.NextPass = BuildEnvironmentPass(
                        environmentPicture,
                        normal,
                        environmentMask,
                        environmentScale,
                        environmentLightFade);
                }
            }
            if ((shader.ShaderFlags & FalloutNpcAppearanceHairColor.ShaderFlag) != 0)
            {
                // Half grey leaves the picture's own colour. A wig on a shelf has no wearer to tint it.
                var tint = hairColor ?? new Color(.5f, .5f, .5f);
                result.AlbedoColor = new Color(tint.R, tint.G, tint.B, result.AlbedoColor.A);
                result.SetMeta("opennv_hair_rgb", new Vector3(tint.R, tint.G, tint.B));
                result.SetMeta("opennv_hair_lighting_parity", "unverified");
            }
            ApplyAlpha(result, alpha);
            ApplyStencil(result, stencil);
            if (alpha is null && Stone(textures.Textures)) result.CullMode = BaseMaterial3D.CullModeEnum.Disabled;
            var meshData = _source.ReadMeshData(geometry.Data);
            Texture2D? height = null;
            if (parallax)
                height = Part("parallax", shader.Block.Index, () =>
                {
                    FalloutNifSurfaceInputs.RequireParallaxInputs(meshData, result.AlbedoTexture is not null,
                        normal is not null, textures.Textures[3].Length != 0);
                    return LoadTexture(textures.Textures[3], normal: false);
                });
            var vertexColors = FalloutNifVertexColorState.Resolve(shader.ShaderFlags2,
                meshData.Vertices.Length, meshData.Colors.Length);
            if ((shader.ShaderFlags & NativeNifRefractionMaterial.Flags) != 0)
            {
                if (result.NormalTexture is null) { result.NormalEnabled = true; result.NormalTexture = FlatNormal(); }
                if (Part("refraction", shader.Block.Index, () => NativeNifRefractionMaterial.Build(result, shader, material, alpha)) is { } bent) return bent;
            }
            return NativeNifLightingMaterial.Build(result, shader, material, alpha, vertexColors, height);
        }

        private StandardMaterial3D BuildVertexMaterialOnly(
            FalloutNifGeometry geometry,
            FalloutNifMaterialProperty? material)
        {
            // The engine draws nothing without one of its own shader blocks: such a shape is a leftover of the modeller, whatever else it wears.
            var mesh = _source.ReadMeshData(geometry.Data);
            var result = new StandardMaterial3D
            {
                VertexColorUseAsAlbedo = mesh.Colors.Length != 0,
                AlbedoColor = new Color(1.0f, 1.0f, 1.0f, material?.Alpha ?? 1),
                Metallic = 0.0f,
                Roughness = material is null ? 1 : GlossToRoughness(material.Glossiness),
                ResourceName = $"NIF vertex material {material?.Block.Index ?? geometry.Block.Index}",
            };
            result.SetMeta("opennv_nif_no_render_shader", true);
            return result;
        }

        private Material BuildNoLightingMaterial(
            FalloutNifNoLightingProperty shader,
            FalloutNifMaterialProperty? material,
            FalloutNifAlphaProperty? alpha,
            FalloutNifTexturingProperty? texturing,
            FalloutNifStencilProperty? stencil, bool skinned)
        {
            // NOLIGHT programs consume the property-owned 2D diffuse texture.
            // The common specular/environment bits do not introduce lighting
            // passes or another texture slot in this shader family. The owned
            // NOLIGHT vertex/pixel program inventory confirms this contract.
            // The giant-rat fur shell carries its alpha texture in the shader
            // itself, without NiTexturingProperty. Hardware skinning has already
            // bound its bone palette; this material needs no second skin path.
            var supportedShaderFlags = SupportedNoLightingShaderFlags | ShaderFlagAlphaTexture |
                (skinned ? ShaderFlagSkinned : 0U);
            if (shader.Controller != -1 || shader.ExtraData.Any(reference => reference != -1) ||
                shader.ShaderType != SupportedNoLightingShaderType ||
                (shader.ShaderFlags & ~supportedShaderFlags) != 0 ||
                (shader.ShaderFlags2 & ~(SupportedNoLightingShaderFlags2 | NoMultisamplingFlag)) != 0)
                Refuse("shader-effect", shader.Block.Index, new NotSupportedException(
                    $"NIF no-lighting shader {shader.Block.Index} uses unsupported semantics: " +
                    $"type={shader.ShaderType} flags1=0x{shader.ShaderFlags:x8} " +
                    $"flags2=0x{shader.ShaderFlags2:x8} clamp={shader.TextureClampMode} " +
                    $"environmentScale={shader.EnvironmentMapScale:R} " +
                    $"falloff={shader.FalloffStartAngle:R}/{shader.FalloffStopAngle:R}/" +
                    $"{shader.FalloffStartOpacity:R}/{shader.FalloffStopOpacity:R}."));
            if (material is not null &&
                ((material.Controller != -1 &&
                    !IsManagedMaterialController(material.Controller, material.Block.Index)) ||
                 material.ExtraData.Any(reference => reference != -1)))
                Refuse("material-controller", material.Block.Index, new NotSupportedException(
                    $"NIF material {material.Block.Index} uses unsupported controllers or extra data."));
            var texturePath = shader.FileName;
            if (texturing is not null)
            {
                _ = Part("legacy-texturing", texturing.Block.Index, () => ValidateLegacyTexturing(texturing));
                // The shader owns its texture and sampler. A dormant legacy
                // declaration is not a fallback for an empty shader filename.
                // Base-slot UV animation binds this property/UV set independently
                // of pixel identity. Owned models deliberately name a different
                // texture in their no-lighting shader and legacy descriptor.
            }
            using var result = new StandardMaterial3D
            {
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                VertexColorUseAsAlbedo = true,
                AlbedoTexture = TextureOr(texturePath, normal: false, () => Absent(effect: true)),
                AlbedoColor = new Color(1.0f, 1.0f, 1.0f, material?.Alpha ?? 1.0f),
            };
            ApplyAlpha(result, alpha);
            if ((shader.ShaderFlags2 & ShaderFlagZBufferWrite) == 0)
                result.DepthDrawMode = BaseMaterial3D.DepthDrawModeEnum.Disabled;
            ApplyStencil(result, stencil);
            var effect = NativeNifEffectMaterial.Build(shader, material, alpha,
                result.AlbedoTexture,
                result.CullMode == BaseMaterial3D.CullModeEnum.Disabled);
            if (texturing?.BaseTexture?.Transform is { } transform)
                NativeNifTextureTransform.Configure(effect, transform);
            return effect;
        }

        private string ValidateLegacyTexturing(FalloutNifTexturingProperty texturing)
        {
            if ((texturing.Controller != -1 &&
                    !IsManagedTextureController(texturing.Controller, texturing.Block.Index)) ||
                texturing.ExtraData.Any(reference => reference != -1) ||
                texturing.Flags != LegacyTexturingFlags ||
                texturing.TextureCount != LegacyTextureSlotCount ||
                texturing.BaseTexture is not { } descriptor ||
                descriptor.UvSet != LegacyTextureUvSet ||
                (descriptor.Transform is not null && !NativeNifTextureTransform.Valid(descriptor.Transform)) ||
                texturing.DarkTexture is not null || texturing.DetailTexture is not null ||
                texturing.GlossTexture is not null || texturing.GlowTexture is not null ||
                texturing.BumpTexture is not null || texturing.BumpParameters is not null ||
                texturing.NormalTexture is not null || texturing.ParallaxTexture is not null ||
                texturing.ParallaxOffset is not null || texturing.Decal0Texture is not null ||
                texturing.Decal1Texture is not null || texturing.ShaderTextures.Length != 0)
                throw new NotSupportedException(
                    $"NIF legacy texturing property {texturing.Block.Index} is outside the supported base-only contract " +
                    $"(flags=0x{texturing.Flags:x4}, slots={texturing.TextureCount}, base={texturing.BaseTexture is not null}, " +
                    $"dark={texturing.DarkTexture is not null}, detail={texturing.DetailTexture is not null}, " +
                    $"gloss={texturing.GlossTexture is not null}, glow={texturing.GlowTexture is not null}, " +
                    $"bump={texturing.BumpTexture is not null}, normal={texturing.NormalTexture is not null}, " +
                    $"parallax={texturing.ParallaxTexture is not null}, decal0={texturing.Decal0Texture is not null}, " +
                    $"decal1={texturing.Decal1Texture is not null}, shaderTextures={texturing.ShaderTextures.Length}, " +
                    $"controller={texturing.Controller}, extra=[{string.Join(',', texturing.ExtraData)}], " +
                    $"baseFlags=0x{texturing.BaseTexture?.Flags:x4}, baseUv={texturing.BaseTexture?.UvSet}, " +
                    $"baseTransform={FormatTextureTransform(texturing.BaseTexture?.Transform)}).");
            _ = FalloutNifTextureAddressing.LegacyTrilinearClampMode(descriptor.Flags);
            if (_source.ReadObject(descriptor.Source) is not FalloutNifSourceTexture source ||
                source.Controller != -1 || source.ExtraData.Any(reference => reference != -1) ||
                source.UnknownLink != -1 || source.PixelLayout != LegacySourcePixelLayout ||
                source.MipmapMode != LegacySourceMipmapMode ||
                source.AlphaFormat > 3 || source.StaticFlag != 1 ||
                !source.DirectRender || source.PersistentRenderData ||
                string.IsNullOrWhiteSpace(source.FileName))
                throw new NotSupportedException(
                    $"NIF legacy texturing property {texturing.Block.Index} has an unsupported source texture contract.");
            // NiTexture::FormatPrefs requests a storage format; it is not draw
            // state. External DDS pixels already carry that format. Preserve
            // their alpha and let NiAlphaProperty own blending and testing.
            return source.FileName;
        }

        private static string FormatTextureTransform(FalloutNifTextureTransform? transform) =>
            transform is null ? "none" :
            $"offset={transform.Translation.U:R},{transform.Translation.V:R};" +
            $"scale={transform.Tiling.U:R},{transform.Tiling.V:R};" +
            $"rotation={transform.Rotation:R};method={transform.TransformType};" +
            $"center={transform.Center.U:R},{transform.Center.V:R}";

        private bool IsManagedMaterialController(int reference, int target)
        {
            var seen = new HashSet<int>();
            while (reference >= 0)
            {
                if (!seen.Add(reference)) throw new InvalidDataException("Material controller chain contains a cycle.");
                var time = _source.ReadObject(reference) switch
                {
                    FalloutNifMaterialColorController controller when controller.TargetColor is MaterialColorSelfIllumination or 2 => controller.Time,
                    FalloutNifAlphaController controller => controller.Time,
                    FalloutNifEmittanceController controller => controller.Time,
                    _ => null,
                };
                if (time is null || time.Target != target || (time.Flags & 0x40) == 0) return false;
                reference = time.NextController;
            }
            return true;
        }

        private void BindDirectMaterialControllers(FalloutNifMaterialProperty property, IReadOnlyList<Material> materials)
        {
            var emissive = new Vector3(property.Emissive.R, property.Emissive.G, property.Emissive.B);
            var specular = new Vector3(property.Specular.R, property.Specular.G, property.Specular.B);
            var multiple = property.EmissiveMultiple;
            var alpha = property.Alpha;
            var cursor = property.Controller;
            while (cursor >= 0)
            {
                var controller = _source.ReadObject(cursor);
                var clock = controller switch
                {
                    FalloutNifEmittanceController value => value.Time,
                    FalloutNifAlphaController value => value.Time,
                    FalloutNifMaterialColorController value => value.Time,
                    _ => throw new NotSupportedException("Material controller has no native channel owner."),
                };
                cursor = clock.NextController;
                if ((clock.Flags & 0x20) != 0) continue;
                Action<float> sample;
                switch (controller)
                {
                    case FalloutNifEmittanceController emittance:
                        {
                            var sampler = new FalloutNifFloatAnimation(_source, emittance.Interpolator);
                            sample = time => multiple = sampler.Sample(time);
                            break;
                        }
                    case FalloutNifAlphaController opacity:
                        {
                            var sampler = new FalloutNifFloatAnimation(_source, opacity.Interpolator);
                            sample = time => alpha = sampler.Sample(time);
                            break;
                        }
                    case FalloutNifMaterialColorController color:
                        {
                            var sampler = new FalloutNifPoint3Animation(_source, color.Interpolator);
                            sample = time =>
                            {
                                var value = sampler.Sample(time);
                                if (color.TargetColor == MaterialColorSelfIllumination) emissive = new(value.X, value.Y, value.Z);
                                else if (color.TargetColor == 2) specular = new(value.X, value.Y, value.Z);
                                else throw new NotSupportedException("Source material color target has no shader owner.");
                            };
                            break;
                        }
                    default: throw new NotSupportedException("Direct material channel is unsupported.");
                }
                void Apply(float time)
                {
                    sample(time);
                    if (!float.IsFinite(multiple) || !float.IsFinite(alpha) ||
                        !float.IsFinite(emissive.X) || !float.IsFinite(emissive.Y) || !float.IsFinite(emissive.Z) ||
                        !float.IsFinite(specular.X) || !float.IsFinite(specular.Y) || !float.IsFinite(specular.Z))
                        throw new InvalidDataException("Source animated material value is nonfinite.");
                    foreach (var material in materials)
                    {
                        if (material is ShaderMaterial lighting && lighting.ResourceName == NativeNifLightingMaterial.ResourceIdentity)
                        {
                            // Each controller owns one field. Other fields may
                            // be driven by a managed sequence on this material.
                            if (controller is FalloutNifEmittanceController) lighting.SetShaderParameter(EmissiveMultipleParameter, multiple);
                            else if (controller is FalloutNifMaterialColorController color)
                                lighting.SetShaderParameter(color.TargetColor == 2 ? SourceSpecularParameter : EmissiveColorParameter,
                                    color.TargetColor == 2 ? specular : emissive);
                            else
                            {
                                var factor = lighting.GetShaderParameter(BaseFactorParameter).AsVector4();
                                factor.W = alpha;
                                lighting.SetShaderParameter(BaseFactorParameter, factor);
                            }
                        }
                        else if (material is ShaderMaterial effect && effect.ResourceName == NativeNifEffectMaterial.ResourceIdentity &&
                            specular == new Vector3(property.Specular.R, property.Specular.G, property.Specular.B))
                        {
                            if (controller is FalloutNifEmittanceController) NativeNifEffectMaterial.ApplyEmissiveMultiple(effect, multiple);
                            else if (controller is FalloutNifMaterialColorController { TargetColor: MaterialColorSelfIllumination })
                                NativeNifEffectMaterial.ApplyEmissiveColor(effect, emissive);
                            else if (controller is FalloutNifAlphaController)
                            {
                                var factor = effect.GetShaderParameter(SourceColorMultiplierParameter).AsVector4();
                                factor.W = alpha;
                                effect.SetShaderParameter(SourceColorMultiplierParameter, factor);
                            }
                        }
                        else if (material is not StandardMaterial3D || property.EmissiveMultiple != multiple || property.Alpha != alpha ||
                            property.Emissive.R != emissive.X || property.Emissive.G != emissive.Y || property.Emissive.B != emissive.Z ||
                            property.Specular.R != specular.X || property.Specular.G != specular.Y || property.Specular.B != specular.Z)
                            UnownedMaterialAnimation(controller.GetType().Name, material);
                    }
                }
                if (clock.StartTime == clock.StopTime)
                {
                    if (!float.IsFinite(clock.StartTime) || !float.IsFinite(clock.Frequency) || clock.Frequency <= 0 ||
                        !float.IsFinite(clock.Phase) || (clock.Flags & 0x30) != 0 || ((clock.Flags >> 1) & 3) is not (0 or 2) ||
                        (clock.Flags & 8) == 0)
                        throw new NotSupportedException("Constant material channel requires an active forward source clock.");
                    Apply(clock.StartTime);
                    continue;
                }
                FalloutNifControllerClock.Validate(clock);
                _directControllerSequences.Add(new RuntimeNifControllerSequence(
                    $"DirectMaterial{controller.Block.Index}", (uint)(clock.Flags >> 1) & 3,
                    clock.Frequency, clock.StartTime, clock.StopTime, [new RuntimeNifControllerChannel(Apply)])
                { DirectClock = clock });
            }
        }

        private bool IsManagedTextureController(int reference, int target) =>
            _source.ReadObject(reference) is FalloutNifTextureTransformController controller &&
            controller.Time.Target == target && !controller.ShaderMap &&
            controller.TextureSlot == TextureTransformBaseSlot &&
            controller.Operation <= 4;

        private const uint SkinShaderType = 14;
        private const uint FaceGenFlag = 1U << 10;
        private const uint ParallaxOcclusionFlag = 1U << 28;
        private const uint NoMultisamplingFlag = 1U << 22;
        private static ImageTexture? _flatNormal;

        private static ImageTexture FlatNormal()
        {
            lock (ReportedParts)
            {
                if (_flatNormal is not null && GodotObject.IsInstanceValid(_flatNormal)) return _flatNormal;
                var image = Image.CreateEmpty(4, 4, false, Image.Format.Rgba8); image.Fill(new Color(.5f, .5f, 1, 1));
                return _flatNormal = ImageTexture.CreateFromImage(image);
            }
        }

        // One sampler repeats both ways or neither. A picture meant to repeat one way only keeps the way that would otherwise smear.
        private bool Repeats(uint clampMode, int block)
        {
            var repeats = true;
            return Part("clamp", block, () => { repeats = FalloutNifTextureAddressing.RepeatForGodot(clampMode); }) ? repeats : true;
        }

        /// <summary>Water modelled into an object (basins, falls) wears the game's default water.</summary>
        private Material PlacedWater()
        {
            var content = _contentSource ?? RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Water needs the owned installation.");
            return NativeWaterMaterial.Default(content, _unitsToMetres);
        }

        // Rocks and cliffs are shells without a bottom or a back. Wherever one of them can be seen from behind it is stone and not a hole.
        private static bool Stone(IReadOnlyList<string> textures) => textures.Count > 0 && System.Text.RegularExpressions.Regex.IsMatch(textures[0], @"rock|cliff|canyon|boulder|stalag",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase | System.Text.RegularExpressions.RegexOptions.CultureInvariant);

        private static void ApplyStencil(
            StandardMaterial3D material,
            FalloutNifStencilProperty? stencil)
        {
            if (stencil is null)
                return;
            if (stencil.Controller != -1 || stencil.ExtraData.Any(reference => reference != -1) ||
                stencil.Flags != DisabledDoubleSidedStencilFlags || stencil.Reference != 0 ||
                stencil.Mask != uint.MaxValue)
                throw new NotSupportedException(
                    $"NIF stencil property {stencil.Block.Index} uses unsupported stencil semantics: " +
                    $"flags=0x{stencil.Flags:x4} reference={stencil.Reference} mask=0x{stencil.Mask:x8}.");
            // The SLS material combines diffuse and environment sampling in
            // one shader and inherits this cull mode for both contributions.
            material.CullMode = BaseMaterial3D.CullModeEnum.Disabled;
        }

        private static void ApplyAlpha(StandardMaterial3D material, FalloutNifAlphaProperty? alpha)
        {
            if (alpha is null)
                return;
            if (alpha.Controller != -1 || alpha.ExtraData.Any(reference => reference != -1))
                throw new NotSupportedException(
                    $"NIF alpha property {alpha.Block.Index} uses unsupported controllers or extra data.");
            var state = FalloutNifAlphaState.Read(alpha.Flags, alpha.Threshold);
            material.BlendMode = state.Blend switch
            {
                FalloutNifBlendMode.Add or FalloutNifBlendMode.AddOne => BaseMaterial3D.BlendModeEnum.Add,
                FalloutNifBlendMode.Premultiplied => BaseMaterial3D.BlendModeEnum.PremultAlpha,
                FalloutNifBlendMode.Multiply => BaseMaterial3D.BlendModeEnum.Mul,
                _ => BaseMaterial3D.BlendModeEnum.Mix,
            };
            if ((alpha.Flags & AlphaTestEnabled) != 0)
            {
                material.Transparency = BaseMaterial3D.TransparencyEnum.AlphaScissor;
                material.AlphaScissorThreshold = alpha.Threshold / ByteMaximum;
            }
            else if ((alpha.Flags & AlphaBlendEnabled) != 0)
                material.Transparency = BaseMaterial3D.TransparencyEnum.Alpha;
        }

        private Texture2D? LoadTexture(string logicalPath, bool normal)
        {
            if (string.IsNullOrEmpty(logicalPath))
                return null;
            var (payload, source) = ReadTexture(logicalPath);
            var owner = _contentSource ?? RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned texture source is absent.");
            var texture = NativeDdsTexture.LoadCached(owner, payload, source, normal, logicalPath);
            texture.SetMeta("opennv_source_texture", source);
            texture.SetMeta("opennv_logical_texture", logicalPath);
            return texture;
        }

        /// <summary>Some shipped models name a glow or shine mask that was never shipped; those surfaces go without it, and say so.</summary>
        private Texture2D? LoadOptionalTexture(Material owner, string logicalPath)
        {
            try { return LoadTexture(logicalPath, normal: false); }
            catch (FileNotFoundException) { owner.SetMeta("opennv_absent_texture", logicalPath); return null; }
        }

        private Texture LoadEnvironmentTexture(string logicalPath)
        {
            var (payload, source) = ReadTexture(logicalPath);
            var texture = NativeNifEnvironmentTexture.Load(payload, source);
            texture.SetMeta("opennv_source_texture", source);
            texture.SetMeta("opennv_logical_texture", logicalPath);
            return texture;
        }

        private static ShaderMaterial BuildEnvironmentPass(
            Texture environment,
            Texture2D normal,
            Texture2D? mask,
            float scale,
            bool lightFade)
        {
            var result = new ShaderMaterial
            {
                Shader = new Shader
                {
                    Code = lightFade ? EnvironmentLightFadeShader : EnvironmentShader,
                },
            };
            result.SetShaderParameter("normal_map", normal);
            result.SetShaderParameter(environment is Texture2D ? "environment_2d" : "environment_cube", environment);
            result.SetShaderParameter("use_environment_2d", environment is Texture2D);
            result.SetMeta("opennv_environment_texture_kind", environment.GetMeta("opennv_environment_texture_kind"));
            result.SetShaderParameter("environment_mask", mask ?? normal);
            result.SetShaderParameter("use_environment_mask", mask is not null);
            result.SetShaderParameter("environment_scale", scale);
            result.SetMeta("opennv_environment_light_fade", lightFade);
            return result;
        }

        private (byte[] Payload, string Source) ReadTexture(string logicalPath)
        {
            var owned = _contentSource ?? RuntimeLiveContentSource.Current ??
                throw new InvalidOperationException(
                    $"Native NIF texture resolution is not configured: {logicalPath}");
            var observer = NativeDdsTexture.ResolveObserver;
            var started = observer is null ? 0 : System.Diagnostics.Stopwatch.GetTimestamp();
            var found = owned.TryRead(FalloutNifSurfaceInputs.TexturePath(logicalPath), _preferredTextureArchive, out var payload, out var source);
            observer?.Invoke(logicalPath, System.Diagnostics.Stopwatch.GetElapsedTime(started).TotalMilliseconds);
            if (!found)
                throw new FileNotFoundException($"Native NIF texture is missing: {logicalPath}");
            return (payload, source);
        }

        private static float GlossToRoughness(float glossiness)
        {
            if (!float.IsFinite(glossiness) || glossiness < 0.0f)
                throw new InvalidDataException("NIF material glossiness is invalid.");
            return 1.0f / MathF.Sqrt(glossiness + 1.0f);
        }

        private Node3D CreateNode(
            string sourceName,
            int blockIndex,
            FalloutNifTransform transform,
            uint flags, bool lightSocket = false)
        {
            Node3D node = lightSocket ? new NativeNifLightSocket() : new Node3D();
            node.Name = SourceName(sourceName, blockIndex);
            node.Transform = ConvertTransform(transform);
            node.Visible = (flags & HiddenFlag) == 0;
            node.SetMeta("opennv_nif_block", blockIndex);
            node.SetMeta("opennv_nif_source_name", sourceName);
            node.SetMeta("opennv_nif_flags", flags);
            return node;
        }

        private Transform3D ConvertTransform(FalloutNifTransform source) => new(
            GamebryoCoordinate.ConvertBasis(source.RotationRowMajor, source.Scale, "NIF local transform"),
            GamebryoCoordinate.ConvertVector(new Vector3(
                source.Translation.X, source.Translation.Y, source.Translation.Z)) * _unitsToMetres);

        private static float[] BuildTangents(FalloutNifMeshData source)
        {
            var values = new float[checked(source.Tangents.Length * TangentComponents)];
            for (var index = 0; index < source.Tangents.Length; ++index)
            {
                var normal = ConvertVector(source.Normals[index]).Normalized();
                var tangent = ConvertVector(source.Tangents[index]).Normalized();
                var bitangent = ConvertVector(source.Bitangents[index]).Normalized();
                values[index * TangentComponents] = tangent.X;
                values[index * TangentComponents + 1] = tangent.Y;
                values[index * TangentComponents + 2] = tangent.Z;
                values[index * TangentComponents + 3] = normal.Cross(tangent).Dot(bitangent) < 0.0f
                    ? -1.0f : 1.0f;
            }
            return values;
        }

        private static Vector3 ConvertVector(FalloutNifVector3 value) =>
            GamebryoCoordinate.ConvertVector(new Vector3(value.X, value.Y, value.Z));

        private static string SourceName(string value, int blockIndex) =>
            string.IsNullOrWhiteSpace(value) ? $"NifBlock{blockIndex}" : value;

        private void RequirePlainVisualState(
            FalloutNifBlock block,
            int controller,
            IReadOnlyList<int> extraData,
            IReadOnlyList<int> properties,
            int collision,
            IReadOnlySet<int>? ownedControllers = null)
        {
            if (controller != -1 && ExternalControllerBlocks?.Contains(controller) != true && ownedControllers?.Contains(controller) != true)
            {
                var dormant = _source.Blocks[controller].TypeName == "NiTransformController" &&
                    _source.ReadObject(controller) is FalloutNifTransformController direct &&
                    direct.Time.Flags is (DormantDirectTransformFlags or DormantMultiTargetFlags or DormantManagerFlags) &&
                    direct.Time.Frequency == 1.0f && direct.Time.Phase == 0.0f &&
                    direct.Time.StartTime == float.MaxValue && direct.Time.StopTime == float.MinValue &&
                    direct.Time.Target == block.Index && direct.Interpolator == -1;
                if (!dormant)
                    throw new NotSupportedException(
                        $"NIF visual block {block.Index} has unsupported controller {controller} " +
                        $"type {_source.Blocks[controller].TypeName}.");
            }
            if (extraData.Any(reference => reference != -1))
                throw new NotSupportedException(
                    $"NIF visual block {block.Index} has unsupported extra data.");
            if (properties.Any(reference => reference != -1))
                throw new NotSupportedException(
                    $"NIF visual block {block.Index} has unsupported material properties.");
            if (collision != -1)
                throw new NotSupportedException(
                    $"NIF visual block {block.Index} has unsupported collision.");
        }

        private static void RequireAttributeCount(
            int actual,
            int expected,
            string label,
            int blockIndex)
        {
            if (actual != 0 && actual != expected)
                throw new InvalidDataException(
                    $"NIF geometry data {blockIndex} {label} count differs from its vertices.");
        }
    }
}

internal sealed record RuntimeNativeNifScene(
    Node3D Root,
    int Nodes,
    int Surfaces,
    int Vertices,
    int Triangles,
    int CollisionBodies,
    int CollisionShapes,
    int CollisionTriangles);

internal sealed class RuntimeNativeNifPrototype
{
    private readonly FalloutNifFile _source;
    private readonly float _unitsToMetres;
    private readonly bool _requiresFreshOwners;
    private readonly RuntimeLiveContentSource? _contentSource;
    private readonly bool _shareImmutableGeometry;
    internal RuntimeNativeNifScene Scene { get; }
    internal bool RequiresFreshOwners => _requiresFreshOwners;
    internal FalloutNifFile Source => _source;

    internal RuntimeNativeNifPrototype(ReadOnlyMemory<byte> payload, float unitsToMetres)
        : this(FalloutNifFile.Read(payload), unitsToMetres) { }

    internal RuntimeNativeNifPrototype(FalloutNifFile source, float unitsToMetres, bool shareImmutableGeometry = false,
        RuntimeLiveContentSource? contentSource = null)
        : this(source, unitsToMetres, RuntimeNativeNifMeshBuilder.Build(source, unitsToMetres,
            contentSource: contentSource, shareImmutableGeometry: shareImmutableGeometry), shareImmutableGeometry, contentSource)
    { }

    internal RuntimeNativeNifPrototype(FalloutNifFile source, float unitsToMetres, RuntimeNativeNifScene scene,
        bool shareImmutableGeometry = false, RuntimeLiveContentSource? contentSource = null)
    {
        _source = source;
        _unitsToMetres = unitsToMetres;
        _shareImmutableGeometry = shareImmutableGeometry;
        _contentSource = contentSource;
        Scene = scene;
        _requiresFreshOwners = shareImmutableGeometry || Scene.Root.FindChildren("*", "", true, false).Any(node => node is RuntimeNifControllerPlayer or RuntimeNifParticleSystem or NativeNifBillboard or RuntimeNifHingeJoint or NativeNifWorldAxes);
    }

    internal Node3D Instantiate(bool autoStartManagedLoops = true)
    {
        // Godot Duplicate copies engine properties, not configured C# delegates
        // and their target objects. Reuse the decoded source, but create fresh
        // controllers/material/joint owners for each reference.
        if (_requiresFreshOwners)
            return RuntimeNativeNifMeshBuilder.Build(_source, _unitsToMetres, contentSource: _contentSource,
                autoStartManagedLoops: autoStartManagedLoops, shareImmutableGeometry: _shareImmutableGeometry).Root;
        // Dynamic-body scripts bind their cloned visual parent on tree entry;
        // no configured delegates or source-instance references are copied.
        return Scene.Root.Duplicate((int)(Node.DuplicateFlags.UseInstantiation | Node.DuplicateFlags.Scripts)) as Node3D ??
            throw new InvalidOperationException("Could not instantiate a static native NIF.");
    }

    internal Node3D InstantiatePlaced(Transform3D placement, bool autoStartManagedLoops = true)
    {
        if (_source.Roots.Count != 1)
            throw new NotSupportedException("Placed multi-root NIF ownership has not been established.");
        return PlaceOwnedRoot(Instantiate(autoStartManagedLoops), _source, placement);
    }

    // Transfer a fully assembled, independently owned tree into one placed
    // reference without duplicating its configured controller owners.
    internal static Node3D PlaceOwnedRoot(Node3D instance, FalloutNifFile source, Transform3D placement)
    {
        // A placed TES reference owns the loaded scene root's complete local
        // transform. Native placement replaces the exported root transform;
        // composing both rotates/translates whole room modules a second time.
        // Descendant transforms and standalone/menu model assembly are intact.
        if (source.Roots.Count != 1)
            throw new NotSupportedException("Placed multi-root NIF ownership has not been established.");
        var modelRoot = instance.GetChild<Node3D>(0);
        modelRoot.SetMeta("opennv_nif_authored_root_transform", modelRoot.Transform);
        modelRoot.SetMeta("opennv_nif_root_transform_owner", "placed-reference");
        modelRoot.Transform = Transform3D.Identity;
        instance.Transform = placement;
        return instance;
    }
}

internal static class NativeNifMeshBuilder
{
    internal static Material BuildMaterial(
        FalloutNifFile source, FalloutNifGeometry geometry, string? preferredTextureArchive = null, Color? hairColor = null,
        RuntimeLiveContentSource? contentSource = null, IReadOnlyList<string>? texturePaths = null) =>
        RuntimeNativeNifMeshBuilder.BuildMaterial(source, geometry, preferredTextureArchive, hairColor, contentSource, texturePaths);

    internal static RuntimeNativeNifSkeleton BuildActorSkeleton(
        ReadOnlyMemory<byte> payload, float unitsToMetres) =>
        RuntimeNativeNifMeshBuilder.BuildActorSkeleton(payload, unitsToMetres);

    internal static RuntimeNativeNifSkeleton BuildActorSkeleton(
        FalloutNifFile source, float unitsToMetres) =>
        RuntimeNativeNifMeshBuilder.BuildActorSkeleton(source, unitsToMetres);

    internal static RuntimeNativeNifScene AddActorPart(
        ReadOnlyMemory<byte> payload,
        RuntimeNativeNifSkeleton skeleton,
        string? preferredTextureArchive = null,
        Func<FalloutNifFile, FalloutNifGeometry, Material?>? materialOverride = null,
        Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, FalloutNifMeshData>? geometryOwner = null,
        IReadOnlySet<string>? externalTransformTargets = null,
        IReadOnlyDictionary<string, FalloutNifTransform>? rigidFaceBinds = null,
        string? selectedGeometryName = null,
        Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, IReadOnlyDictionary<string, System.Numerics.Vector3[]>>? morphOwner = null,
        RuntimeLiveContentSource? contentSource = null, uint bipedSlots = 0,
        RuntimeNativeNifMaterialChannels? materialChannels = null) =>
        RuntimeNativeNifMeshBuilder.AddActorPart(payload, skeleton, preferredTextureArchive, materialOverride, geometryOwner, externalTransformTargets, rigidFaceBinds, selectedGeometryName, morphOwner, contentSource, bipedSlots, materialChannels);

    internal static RuntimeNativeNifScene AddActorPart(
        FalloutNifFile source,
        RuntimeNativeNifSkeleton skeleton,
        string? preferredTextureArchive = null,
        Func<FalloutNifFile, FalloutNifGeometry, Material?>? materialOverride = null,
        Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, FalloutNifMeshData>? geometryOwner = null,
        IReadOnlySet<string>? externalTransformTargets = null,
        IReadOnlyDictionary<string, FalloutNifTransform>? rigidFaceBinds = null,
        string? selectedGeometryName = null,
        Func<FalloutNifFile, FalloutNifGeometry, FalloutNifMeshData, IReadOnlyDictionary<string, System.Numerics.Vector3[]>>? morphOwner = null,
        RuntimeLiveContentSource? contentSource = null, uint bipedSlots = 0,
        RuntimeNativeNifMaterialChannels? materialChannels = null) =>
        RuntimeNativeNifMeshBuilder.AddActorPart(source, skeleton, preferredTextureArchive, materialOverride, geometryOwner, externalTransformTargets, rigidFaceBinds, selectedGeometryName, morphOwner, contentSource, bipedSlots, materialChannels);

    internal static RuntimeNativeNifScene Build(
        ReadOnlyMemory<byte> payload,
        float unitsToMetres,
        string? preferredTextureArchive = null) =>
        RuntimeNativeNifMeshBuilder.Build(payload, unitsToMetres, preferredTextureArchive);
}
