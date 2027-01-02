extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Content;
using Native::OpenNV.Runtime.Formats.FaceGen;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using Point3 = System.Numerics.Vector3;

// Oblivion supplies different part records and animation files, but uses the
// same native skeleton, partition weights, FaceGen and KF playback as Fallout.
internal sealed class OblivionRig
{
    private readonly Archives library;
    private readonly OblivionRecords.Appearance look;
    private readonly RuntimeNativeNifSkeleton skeleton;
    private readonly RuntimeNativeNifAnimation stand, walk;
    private readonly Dictionary<string, FalloutNifFile> files;
    private readonly float width;
    private bool moving;
    private float phase;
    internal Skeleton3D Bones => skeleton.Node;
    internal Node3D Root { get; } = new();
    internal int Surfaces { get; private set; }
    internal float IdleTime => (stand.Sequence.StopTime - stand.Sequence.StartTime) / stand.Sequence.Frequency;

    private FalloutNifFile File(string name)
    {
        string key = Archives.Key("meshes", name);
        if (!files.TryGetValue(key, out var value)) files[key] = value = FalloutNifFile.Read(library.Read(key));
        return value;
    }

    internal OblivionRig(Archives library, Dictionary<string, FalloutNifFile> files, OblivionRecords.Appearance look,
        Landscape.Placement placement)
    {
        this.library = library;
        this.files = files;
        this.look = look;
        try
        {
            string path = look.Person.Text("MODL");
            if (string.IsNullOrWhiteSpace(path)) throw new InvalidDataException("NPC has no skeleton file");
            skeleton = RuntimeNativeNifMeshBuilder.BuildActorSkeleton(File(path), 1);
            Root.Name = $"Resident{placement.Reference:x8}";
            Root.AddChild(skeleton.Node);
            width = look.Weight * placement.Scale;
            Root.Transform = new(GamebryoCoordinate.ConvertReferenceEuler(new(placement.Rotation.X, placement.Rotation.Y, placement.Rotation.Z), 1),
                Convert(placement.Position));
            skeleton.Node.Scale = new Vector3(width, look.Height * placement.Scale, width) / 4096f;
            foreach (var part in look.Body.Values.Where(p => p.Model.Length != 0)) Attach(part);
            if (look.Face.Count > 0)
            {
                var head = look.Face[0];
                var inverse = FalloutNpcFaceAttachment.ReadHeadBinds(File(head.Model));
                Attach(head, face: true);
                foreach (var (index, part) in look.Face.OrderBy(p => p.Key))
                {
                    if (index == 0 || (index == 1 && look.Female) || (index == 2 && !look.Female) || part.Model.Length == 0) continue;
                    Attach(part, inverse, face: true);
                }
                if (look.Hair != null) Attach(look.Hair, inverse, face: true, hair: true);
            }
            foreach (var (model, mask) in look.Worn)
                Attach(new() { Model = model }, equipment: mask);
            RuntimeNativeNifAnimation Bind(string group)
            {
                var file = File(Path.Combine(Path.GetDirectoryName(path)!, group + ".kf"));
                var clip = file.ReadControllerSequence(file.Roots.Single());
                var animation = new RuntimeNativeNifAnimation(file, clip, skeleton,
                    externalObjectTargets: new HashSet<string>(), externalAccumulationRoot: true);
                if (!animation.HasAccumulationController || animation.TransformChannelCount == 0 ||
                    !(clip.StopTime > clip.StartTime)) throw new InvalidDataException($"No playable {group} cycle");
                // The external accumulation channel belongs to the path follower.
                // Leaving its bind transform on Bip01 turns the non-accumulated
                // leg motion sideways and adds the bind height to the idle pose.
                var root = skeleton.Node.FindBone(clip.TargetName);
                if (root < 0) throw new InvalidDataException($"Missing accumulation bone {clip.TargetName}");
                ExtractRoot(skeleton.Node, root);
                animation.ApplySourceTime(clip.StartTime);
                animation.RestoreAccumulationTime(clip.StartTime);
                return animation;
            }
            walk = Bind("walkforward");
            stand = Bind("idle");
            stand.ApplySourceTime(stand.Sequence.StartTime);
        }
        catch { Root.Free(); throw; }
    }

    internal static void ExtractRoot(Skeleton3D bones, int root)
    {
        bones.SetBonePosePosition(root, Vector3.Zero);
        bones.SetBonePoseRotation(root, Quaternion.Identity);
    }

    internal static Vector3 Convert(Point3 p) => GamebryoCoordinate.ConvertVector(new(p.X, p.Y, p.Z)) / 4096f;

    internal float Step(bool walking, float delta, bool visible)
    {
        var clip = walking ? walk : stand;
        var seq = clip.Sequence;
        if (moving != walking)
        {
            moving = walking;
            phase = 0;
            clip.RestoreAccumulationTime(seq.StartTime);
        }
        phase = (phase + delta * seq.Frequency) % (seq.StopTime - seq.StartTime);
        float time = MathF.Min(seq.StartTime + phase, seq.StopTime);
        if (visible) clip.ApplySourceTime(time);
        if (!walking) return 0;
        var motion = RuntimeNativeNifAnimation.ConsumeAccumulationLayers([(clip, time, 1f)], []);
        return new Vector2(motion.X, motion.Z).Length() * width;
    }

    private float[] Weights(string channel, int count) => FalloutFaceGenCoefficients.AddSourceGeometry(
        look.Person.Data(channel), look.Race.Data(channel), count);

    private void Attach(OblivionRecords.Part part, IReadOnlyDictionary<string, FalloutNifTransform>? inverse = null,
        bool face = false, bool hair = false, ushort equipment = 0)
    {
        string key = Archives.Key("meshes", part.Model);
        try
        {
            var source = File(key);
            bool morph = face || (equipment & 3) != 0;
            var shape = Path.ChangeExtension(key, "egm");
            var tint = Path.ChangeExtension(key, "egt");
            FalloutEgmFile? egm = morph && library.Contains(shape) ? FalloutEgmFile.Read(library.Read(shape)) : null;
            Texture2D? color = null;
            if (face && library.Contains(tint))
            {
                var egt = FalloutEgtFile.Read(library.Read(tint));
                var delta = egt.EvaluateDelta(Weights("FGTS", egt.SymmetricModes.Count), []);
                using var bitmap = Image.CreateFromData(egt.Width, egt.Height, false, Image.Format.Rgba8,
                    FalloutFaceGenTexture.EncodeBaseMod(delta));
                bitmap.GenerateMipmaps();
                color = ImageTexture.CreateFromImage(bitmap);
            }

            FalloutNifMeshData Adjust(FalloutNifFile file, FalloutNifGeometry geometry, FalloutNifMeshData mesh)
            {
                if (egm == null) return mesh;
                var vertices = mesh.Vertices.Select(v => new Point3(v.X, v.Y, v.Z)).ToArray();
                var output = egm.EvaluateSourcePrefixPositions(vertices, Weights("FGGS", egm.SymmetricModes.Count),
                    Weights("FGGA", egm.AsymmetricModes.Count));
                return mesh with { Vertices = output.Select(p => new FalloutNifVector3(p.X, p.Y, p.Z)).ToArray() };
            }

            var result = RuntimeNativeNifMeshBuilder.AddActorPart(source, skeleton, null,
                (file, geometry) => Paint(file, geometry, part.Texture, color, hair, equipment), Adjust,
                null, inverse, null, null, bipedSlots: equipment);
            Surfaces += result.Surfaces;
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or NotSupportedException or
            KeyNotFoundException or ArgumentException or InvalidOperationException)
        {
            throw new InvalidDataException($"{key} {ex.Message}", ex);
        }
    }

    private Material Paint(FalloutNifFile source, FalloutNifGeometry geometry, string replacement, Texture2D? tint, bool hair, ushort mask)
    {
        var properties = geometry.Properties.Where(id => id >= 0).Select(source.ReadObject).ToArray();
        var material = properties.OfType<FalloutNifMaterialProperty>().SingleOrDefault();
        var maps = properties.OfType<FalloutNifTexturingProperty>().SingleOrDefault();
        var stencil = properties.OfType<FalloutNifStencilProperty>().SingleOrDefault();
        var opacity = properties.OfType<FalloutNifAlphaProperty>().SingleOrDefault();
        if (maps?.BaseTexture is not { Source: >= 0, UvSet: 0, Transform: null } map)
            throw new NotSupportedException($"Missing or transformed texture on {geometry.Name}");
        string path = Archives.Key("textures", ((FalloutNifSourceTexture)source.ReadObject(map.Source)).FileName);
        if (!string.IsNullOrWhiteSpace(replacement)) path = Archives.Key("textures", replacement);
        else if (mask != 0 && path.StartsWith(@"textures\characters\", StringComparison.OrdinalIgnoreCase))
        {
            var name = Path.GetFileName(path);
            string[] roles = ["UpperBody", "Leg", "Hand", "Foot", "Tail"];
            for (int i = 0; i < roles.Length; i++)
                if (name.StartsWith(roles[i], StringComparison.OrdinalIgnoreCase) && look.Skin.TryGetValue(i, out var skin))
                    path = Archives.Key("textures", skin);
        }
        var image = library.Texture(path) ?? throw new InvalidDataException($"Unavailable diffuse {path}");
        string normalPath = Path.ChangeExtension(path, null) + "_n.dds";
        var mesh = source.ReadShapeData(geometry);
        bool normal = mesh.Tangents.Length > 0 && library.Contains(normalPath);
        bool vertex = mesh.Colors.Length != 0 && properties.OfType<FalloutNifLegacyProperty>().Any(p => p.VertexMode == 2);
        bool twoSided = stencil != null && (stencil.Flags & 0xc00) == 0xc00;
        var alpha = opacity == null ? default : FalloutNifAlphaState.Read(opacity.Flags, opacity.Threshold);
        bool blend = alpha.Blend == FalloutNifBlendMode.SourceAlpha && !alpha.TestEnabled;
        string shaderKey = $"ob_actor_{twoSided}_{normal}_{vertex}_{hair}_{tint != null}_{alpha}_{blend}";
        if (!shaders.TryGetValue(shaderKey, out var shader))
        {
            shader = new Shader
            {
                Code = "shader_type spatial;\nrender_mode diffuse_burley,specular_schlick_ggx," +
                (twoSided ? "cull_disabled" : "cull_back") + (blend ? ",depth_prepass_alpha" : "") + ";\n" +
                "uniform sampler2D diffuse_map : filter_linear_mipmap_anisotropic, repeat_enable;\n" +
                "uniform sampler2D pigment : filter_linear_mipmap;\n" +
                "uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;\n" +
                "uniform vec4 dye=vec4(1.0);\nvoid fragment(){vec4 c=texture(diffuse_map,UV);\n" +
                (hair ? "c.rgb *= dye.rgb;" : "") +
                (tint == null ? "" : "c.rgb += 2.0*texture(pigment,UV).rgb-1.0;") +
                (vertex ? "c*=COLOR;" : "") +
                (alpha.TestEnabled ? "if(!(" + alpha.ShaderTest("c.a") + "))discard;" : "") +
                (blend ? "ALPHA=c.a;" : "") +
                (normal ? "NORMAL_MAP=texture(normal_map,UV).rgb;" : "") +
                "ALBEDO=pow(clamp(c.rgb,vec3(0.),vec3(1.)),vec3(2.2)); ROUGHNESS=dye.a;}\n"
            };
            shaders[shaderKey] = shader;
        }
        var result = new ShaderMaterial { Shader = shader };
        result.SetShaderParameter("diffuse_map", image);
        if (normal) result.SetShaderParameter("normal_map", library.Texture(normalPath) ?? throw new InvalidDataException($"Unavailable normal {normalPath}"));
        if (tint != null) result.SetShaderParameter("pigment", tint);
        var rgb = hair ? look.HairTint : 0xffffff;
        var rough = Mathf.Clamp(Mathf.Sqrt(2f / (2f + Mathf.Max(0, material?.Glossiness ?? 0))), .28f, 1);
        result.SetShaderParameter("dye", new Vector4((rgb & 255) / 255f, ((rgb >> 8) & 255) / 255f, ((rgb >> 16) & 255) / 255f, rough));
        return result;
    }

    private static readonly Dictionary<string, Shader> shaders = [];
}
