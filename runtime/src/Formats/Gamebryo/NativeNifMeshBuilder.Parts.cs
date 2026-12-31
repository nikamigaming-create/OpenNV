using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static partial class RuntimeNativeNifMeshBuilder
{
    /// <summary>
    /// The shipped engine draws a model even when one of its parts names something it cannot use. So does this builder: the odd part is left
    /// out, named on the model and reported once. Checks that read a single rule set this to have the refusal raised instead.
    /// </summary>
    internal static bool RaisePartRefusals { get; set; }
    /// <summary>Hears of every part left out: what it was, the block, and why.</summary>
    internal static Action<string, int, string>? PartObserver { get; set; }
    private static readonly HashSet<string> ReportedParts = [];

    private static bool IsPartRefusal(Exception error) =>
        !RaisePartRefusals && error is NotSupportedException or InvalidDataException or FileNotFoundException;

    private static void ReportPart(FalloutNifFile source, string part, int block, string reason)
    {
        PartObserver?.Invoke(part, block, reason);
        lock (ReportedParts) if (!ReportedParts.Add($"{source.Sha256}/{part}/{block}")) return;
        GD.PushWarning($"OPENNV_NIF_PART_DIVERGENCE model={source.Sha256[..12]} part={part} block={block} reason={reason}");
    }

    private sealed partial class BuildState
    {
        private readonly List<string> _refusedParts = [];
        private readonly HashSet<int> _sharedSkinBones = [];

        internal void PublishRefusedParts(Node3D root)
        {
            if (_refusedParts.Count != 0) root.SetMeta("opennv_nif_refused_parts", _refusedParts.ToArray());
        }

        private void Refuse(string part, int block, Exception error)
        {
            if (RaisePartRefusals) throw error;
            _refusedParts.Add($"{part}:{block}:{error.Message}");
            ReportPart(_source, part, block, error.Message);
        }

        private bool Part(string part, int block, Action build)
        {
            try
            {
                build();
                return true;
            }
            catch (Exception error) when (IsPartRefusal(error))
            {
                Refuse(part, block, error);
                return false;
            }
        }

        private T? Part<T>(string part, int block, Func<T?> build) where T : class
        {
            try { return build(); }
            catch (Exception error) when (IsPartRefusal(error))
            {
                Refuse(part, block, error);
                return null;
            }
        }

        /// <summary>Builds one branch. If it cannot be built, everything it had registered goes with it and its siblings stay.</summary>
        internal Node3D? BuildBranch(int block)
        {
            var sequences = _directControllerSequences.Count;
            var managers = _controllerManagers.Count;
            var skins = _embeddedSkins.Count;
            try { return Build(block); }
            catch (Exception error) when (IsPartRefusal(error))
            {
                Refuse(_source.Blocks[block].TypeName, block, error);
                _directControllerSequences.RemoveRange(sequences, _directControllerSequences.Count - sequences);
                foreach (var manager in _controllerManagers.Skip(managers)) _managerTargets.Remove(manager.Block.Index);
                _controllerManagers.RemoveRange(managers, _controllerManagers.Count - managers);
                _embeddedSkins.RemoveRange(skins, _embeddedSkins.Count - skins);
                foreach (var gone in _nodes.Where(row => !GodotObject.IsInstanceValid(row.Value)).Select(row => row.Key).ToArray()) _nodes.Remove(gone);
                foreach (var gone in _particles.Where(row => !GodotObject.IsInstanceValid(row.Value.Runtime)).Select(row => row.Key).ToArray()) _particles.Remove(gone);
                foreach (var gone in _collisionBodies.Where(row => !GodotObject.IsInstanceValid(row.Value)).Select(row => row.Key).ToArray()) _collisionBodies.Remove(gone);
                return null;
            }
        }

        // One bone and one mesh side by side is the compact head layout. Every other one-bone skin follows its live bone like a larger skin.
        private bool UsesCompactSkin(FalloutNifGeometry geometry, FalloutNifSkinInstance instance)
        {
            if (instance.Bones[0] < 0 || _source.ReadObject(instance.Bones[0]) is not FalloutNifNode bone ||
                bone.Children.Any(child => child != -1) || bone.Effects.Any(effect => effect != -1) || bone.Controller != -1 ||
                bone.CollisionObject != -1 || bone.ExtraData.Any(extra => extra != -1) || bone.Properties.Any(property => property != -1) ||
                instance.SkeletonRoot < 0 || _source.ReadObject(instance.SkeletonRoot) is not FalloutNifNode root ||
                !root.Children.Contains(geometry.Block.Index) || !root.Children.Contains(instance.Bones[0]) || geometry.Data < 0 ||
                _source.ReadObject(instance.Data) is not FalloutNifSkinData data ||
                _source.ReadObject(instance.SkinPartition) is not FalloutNifSkinPartition partition) return false;
            try
            {
                _ = FalloutNifOneBoneSkin.Validate(instance, data, partition, _source.ReadMeshData(geometry.Data).Vertices.Length);
                return true;
            }
            catch (NotSupportedException) { return false; }
        }

        private static ImageTexture? _absentSurface, _absentEffect;

        /// <summary>A picture the installation never shipped: solid surfaces show plain grey plaster, light effects show nothing.</summary>
        private static ImageTexture Absent(bool effect)
        {
            lock (ReportedParts)
            {
                ref var kept = ref effect ? ref _absentEffect : ref _absentSurface;
                if (kept is not null && GodotObject.IsInstanceValid(kept)) return kept;
                using var picture = new PassingPicture(Image.CreateEmpty(4, 4, false, Image.Format.Rgba8));
                picture.Image.Fill(effect ? new Color(0, 0, 0, 0) : new Color(.47f, .45f, .42f));
                return kept = NativeShare.Share(ImageTexture.CreateFromImage(picture.Image));
            }
        }

        private Texture2D? TextureOr(string logicalPath, bool normal, Func<Texture2D?> otherwise, bool holes = false)
        {
            try { return LoadTexture(logicalPath, normal, holes); }
            catch (Exception error) when (IsPartRefusal(error))
            {
                Refuse("texture", -1, error);
                return otherwise();
            }
        }

        /// <summary>What a surface wears when its own look has no owner: its picture, plainly lit.</summary>
        private StandardMaterial3D PlainMaterial(FalloutNifGeometry geometry)
        {
            var properties = geometry.Properties.Where(index => index != -1).Select(index => Part("property", index, () => _source.ReadObject(index))).ToArray();
            var picture = properties.OfType<FalloutNifShaderProperty>().Select(value => value.TextureSet).Where(set => set >= 0)
                .Select(set => _source.ReadObject(set)).OfType<FalloutNifShaderTextureSet>().Select(set => set.Textures.FirstOrDefault())
                .Concat(properties.OfType<FalloutNifNoLightingProperty>().Select(value => value.FileName)).FirstOrDefault(path => !string.IsNullOrEmpty(path));
            var alpha = properties.OfType<FalloutNifAlphaProperty>().FirstOrDefault();
            var bright = properties.OfType<FalloutNifNoLightingProperty>().Any();
            var result = NativeHold.Keep(new StandardMaterial3D
            {
                AlbedoTexture = picture is null ? Absent(bright) : TextureOr(picture, false, () => Absent(bright)),
                Roughness = 1,
                ShadingMode = bright ? BaseMaterial3D.ShadingModeEnum.Unshaded : BaseMaterial3D.ShadingModeEnum.PerPixel,
                Transparency = alpha is null && !bright ? BaseMaterial3D.TransparencyEnum.Disabled : alpha is { } tested && (tested.Flags & 0x200) != 0 && (tested.Flags & 1) == 0
                    ? BaseMaterial3D.TransparencyEnum.AlphaScissor : BaseMaterial3D.TransparencyEnum.Alpha,
                CullMode = properties.OfType<FalloutNifStencilProperty>().Any() ? BaseMaterial3D.CullModeEnum.Disabled : BaseMaterial3D.CullModeEnum.Back,
                ResourceName = "Owned NIF plain surface",
            });
            result.SetMeta("opennv_nif_plain_surface", true);
            return result;
        }

        // Grass, screen and sky pictures carry the same fields as the two shader families that draw them.
        private static FalloutNifShaderProperty Lit(FalloutNifBlock block, string name, int[] extra, int controller, ushort smooth, uint flags, uint flags2, float scale) =>
            new(block, name, extra, controller, smooth, SupportedShaderType, flags, flags2 & ~(uint)(1 << 13), scale, 3, -1, 0, 0, 0, 0);

        private static FalloutNifNoLightingProperty Unlit(FalloutNifBlock block, string name, int[] extra, int controller, ushort smooth, uint flags,
            uint flags2, float scale, uint clamp, string file) =>
            new(block, name, extra, controller, smooth, SupportedNoLightingShaderType, flags, flags2, scale, clamp, file, 1, 0, 1, 1);
    }
}
