using System.Text.Json;
using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicSurfaceProfile(string Albedo, string Normal, string Tint, float RepeatMeters, float Roughness, float NormalScale, string? SourceGame = null);
internal sealed record ClassicWallShape(int SmoothPasses, float SmoothStrength, int Layers, float BulgeMeters, float HeightNoiseMeters, float NoiseWavelength);
internal sealed record ClassicPropBinding(string ArtPattern, string Model, int Count = 1, float YawDegrees = 0, string? SourceGame = null,
    float PitchDegrees = 0, float RollDegrees = 0, ClassicPropPalette[]? Palette = null, int[]? Pids = null, bool FitSourceArt = true,
    string[]? Campaigns = null, bool AnimatedOverlay = false, bool Vegetation = false, float[]? Dye = null, bool Exact = false);
internal sealed record ClassicWorldAssetRecipe(string Schema, string CaveWallPattern, string VaultWallPattern, string RockPattern, string StalagmitePattern,
    string RockModel, string StalagmiteModel, float GroundSinkFraction, ClassicSurfaceProfile CaveWall, ClassicSurfaceProfile VaultWall,
    ClassicSurfaceProfile CaveFloor, ClassicWallShape WallShape, ClassicPropBinding[]? Props = null,
    string VaultFramePattern = "^vd[0-9]+\\.frm$", ClassicGroundBinding[]? GroundLayers = null, ClassicSurfaceProfile? OutdoorStone = null,
    ClassicSurfaceProfile? IndustrialFinish = null,
    ClassicFloorAssembly[]? FloorAssemblies = null, ClassicSurfaceProfile? RoofLining = null,
    ClassicSurfaceProfile? Joinery = null, ClassicGorgeBinding? Gorge = null, ClassicFinish[]? WallFinishes = null, ClassicFinish[]? RoofFinishes = null)
{
    internal const string Path = "config/classic-world-assets-v1.json";

    internal static ClassicWorldAssetRecipe Read(ReadOnlySpan<byte> bytes)
    {
        var recipe = JsonSerializer.Deserialize<ClassicWorldAssetRecipe>(bytes) ?? throw new InvalidDataException("Classic world material recipe is absent.");
        return recipe.Schema == "opennv-classic-owned-world/v1" ? recipe : throw new InvalidDataException("Classic world material recipe is unsupported.");
    }

    /// <summary>What stands for a picture. Many weapons lie on the ground as one picture. Those marked as exact are told apart by what they are.</summary>
    internal ClassicPropBinding? Prop(string picture, int? pid, string? campaign) =>
        Props?.FirstOrDefault(row => (row.Campaigns is null || campaign is not null && row.Campaigns.Contains(campaign, StringComparer.Ordinal)) &&
            (row.Pids is null || pid is { } kind && row.Pids.Contains(kind)) &&
            Regex.IsMatch(picture, row.ArtPattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant));
}

/// <summary>The older cave's materials and prop donors, decoded directly from owned NIF/DDS resources.</summary>
internal sealed partial class ClassicOwnedWorldAssets : IDisposable
{
    internal ClassicWorldAssetRecipe Recipe { get; }
    /// <summary>What stands on the roofs of towns, near and far alike.</summary>
    internal ClassicRooftops? Rooftops { get; set; }
    private readonly List<RuntimeLiveContentSource> _sources = [];
    private readonly Dictionary<ClassicSurfaceProfile, StandardMaterial3D> _materials = [];
    private readonly Dictionary<string, (Node3D Root, Aabb Bounds, bool Live)> _models = [];
    private readonly Dictionary<(ClassicPropBinding, int, int, int, float), (Vector3 Scale, Vector2 Center)> _plants = [];
    private readonly ClassicOwnedCreatures _creatures = new();
    private ClassicOwnedHumanoids? _humanoids;
    private RuntimeLiveContentSource? _appearanceSource;
    private ClassicOwnedHumanoids? _customHumanoids;
    internal bool Prefer3D { get; set; } = true;
    internal ClassicPlayerBody? Humanoid(string path, ClassicCharacterDraft? choice = null, Fallout1NativeMapObject? placed = null, ClassicInventoryEntry? equipped = null, HashSet<uint>? taken = null, ClassicIdentity? who = null, string? idle = null)
    {
        var source = _sources.FirstOrDefault(row => row.Game == RuntimeLiveContentSource.FalloutNewVegasGame);
        if (source is null) return null;
        // The character studio records the player's selected stack. Preserve its
        // exact identity even when the scenery library adds official DLC.
        if (choice?.Appearance is { } approved && approved.AppearanceStackId != source.StackId)
        {
            _appearanceSource ??= RuntimeLiveContentSource.Open(source.ContentRoot, source.Game);
            if (_appearanceSource.StackId != approved.AppearanceStackId)
                throw new InvalidDataException("Custom face belongs to another owned appearance stack.");
            return (_customHumanoids ??= new ClassicOwnedHumanoids(_appearanceSource, OwnWeapon)).Create(path, Remains, choice, placed, equipped, taken);
        }
        var body = (_humanoids ??= new ClassicOwnedHumanoids(source, OwnWeapon, OwnSculpture)).Create(path, Remains, choice, placed, equipped, taken, who, idle);
        if (who is not null) body?.SetMeta("plays", who.Key);
        return body;
    }

    /// <summary>The library of the later game that bodies and creatures come from, for games without lists of pictures of their own.</summary>
    internal RuntimeLiveContentSource NewVegas => _sources.FirstOrDefault(row => row.Game == RuntimeLiveContentSource.FalloutNewVegasGame) ?? throw new FileNotFoundException("Bodies need Fallout: New Vegas.");

    /// <summary>Somebody no record names, who can fight, fall, run and crouch.</summary>
    internal ClassicPlayerBody Stranger(ClassicHumanBinding binding, int number, HashSet<uint> taken, IReadOnlyDictionary<string, ClassicBodyPose> stances, string? hairColor = null, Node3D? sculpture = null) =>
        Taught(Humanoids.Stranger(binding, number, taken, hairColor, sculpture), binding.Female, stances);

    /// <summary>The same for somebody whom words describe.</summary>
    internal ClassicPlayerBody Described(ClassicHumanBinding binding, int number, IReadOnlyDictionary<string, ClassicBodyPose> stances, Func<ClassicLook, ClassicPerson> describe) =>
        Taught(Humanoids.Described(binding, number, describe), binding.Female, stances);

    private ClassicOwnedHumanoids Humanoids => _humanoids ??= new ClassicOwnedHumanoids(NewVegas, OwnWeapon, OwnSculpture);

    private ClassicPlayerBody Taught(ClassicPlayerBody body, bool female, IReadOnlyDictionary<string, ClassicBodyPose> stances)
    {
        body.ConfigureActions(Humanoids.Recipe.Actions ?? [], new(stances.Concat(Humanoids.Recipe.Poses ?? [])), Remains, rest: 0);
        body.LearnGaits(female);
        return body;
    }

    /// <summary>A model of ours from anywhere in the project, with the surfaces its faces name.</summary>
    internal Node3D OwnModel(string path)
    {
        var model = ClassicAuthoredScenery.LoadModel(path);
        Finish(model);
        return model;
    }

    private Node3D Remains(string model) => ClassicDonorPresentation.CloneStatic(Assembly(model).Root);
    /// <summary>A model put together to stand by itself, around its own middle and on the ground.</summary>
    internal Node3D Placed(string model)
    {
        var (root, live) = Assembly(model);
        if (live) _assemblies.Remove(model);
        return live ? root : ClassicDonorPresentation.CloneStatic(root);
    }
    private Node3D PosedBody(ClassicPosedPerson person)
    {
        var source = _sources.FirstOrDefault(row => row.Game == RuntimeLiveContentSource.FalloutNewVegasGame) ?? throw new FileNotFoundException("Bodies need Fallout: New Vegas.");
        var body = (_humanoids ??= new ClassicOwnedHumanoids(source, OwnWeapon, OwnSculpture)).Posed(person, MatchedRecipe.Value.Poses ?? []);
        ClassicDonorPresentation.BindEnvironment(body, new Vector3(.22f, .23f, .20f));
        return body;
    }

    private readonly string? _newVegasRoot, _fallout3Root;
    /// <summary>The same installation opened once more, for work on another thread. Nothing is shared between the two.</summary>
    internal ClassicOwnedWorldAssets Again() => new(_newVegasRoot, _fallout3Root);
    internal ClassicOwnedWorldAssets(string? newVegasRoot, string? fallout3Root = null)
    {
        (_newVegasRoot, _fallout3Root) = (newVegasRoot, fallout3Root);
        Recipe = ClassicWorldAssetRecipe.Read(Godot.FileAccess.GetFileAsBytes("res://" + ClassicWorldAssetRecipe.Path));
        try
        {
            if (!string.IsNullOrWhiteSpace(newVegasRoot))
                _sources.Add(RuntimeLiveContentSource.Open(newVegasRoot, RuntimeLiveContentSource.FalloutNewVegasGame,
                    activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(newVegasRoot), includeImplicitPlugins: false));
            if (!string.IsNullOrWhiteSpace(fallout3Root))
                _sources.Add(RuntimeLiveContentSource.Open(fallout3Root, RuntimeLiveContentSource.Fallout3Game,
                    activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(fallout3Root), includeImplicitPlugins: false));
        }
        catch
        {
            Dispose();
            throw;
        }
    }

    private RuntimeLiveContentSource Source(string logicalPath, string? game = null, string? companion = null) =>
        _sources.FirstOrDefault(source => (game is null || source.Game == game) &&
            source.TryResolve(logicalPath, null, out _) && (companion is null || source.TryResolve(companion, null, out _)))
        ?? throw new FileNotFoundException($"Owned scenery resource absent from selected donor libraries ({game ?? "FNV / FO3"}): {logicalPath}");

    /// <summary>The bytes of a file as its library holds them.</summary>
    internal byte[] Read(string logicalPath) =>
        Source(logicalPath).TryRead(logicalPath, null, out var bytes, out _) ? bytes : throw new FileNotFoundException(logicalPath);

    private static string Filename(string path) => Path.GetFileName(path.Replace('\\', '/'));
    // A map asks this for each of its ten thousand squares, of a few dozen pictures.
    private readonly System.Collections.Concurrent.ConcurrentDictionary<string, ClassicGroundBinding?> _grounds = new(StringComparer.OrdinalIgnoreCase);
    private readonly System.Collections.Concurrent.ConcurrentDictionary<string, bool> _matches = new(StringComparer.OrdinalIgnoreCase);
    private bool Matches(string path, string pattern) => _matches.GetOrAdd(pattern + '\n' + Filename(path), _ => Regex.IsMatch(Filename(path), pattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant));
    internal ClassicGroundBinding? GroundBinding(string path) => _grounds.GetOrAdd(Filename(path), name => Recipe.GroundLayers?.SingleOrDefault(row =>
        Regex.IsMatch(name, row.ArtPattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)));
    internal bool HasGround(string path) => GroundBinding(path) is not null;
    internal Material? Ground(string path, Texture2D original)
    {
        var binding = GroundBinding(path);
        return binding is null ? null : ClassicGroundLayers.Build(original, Material(binding.Surface), binding);
    }
    internal bool IsCaveWall(string path) => Matches(path, Recipe.CaveWallPattern);
    internal bool IsVaultWall(string path) => Matches(path, Recipe.VaultWallPattern);
    internal bool IsVaultFrame(string path) => Matches(path, Recipe.VaultFramePattern);

    /// <summary>An animal of a kind, by the name of its pictures, that was not put anywhere by a map.</summary>
    internal ClassicCreatureBody? Animal(string kind, ClassicArtCache art)
    {
        var pictures = Fallout1NativeLists.Read(art.Read("art/critters/critters.lst"));
        var number = Enumerable.Range(0, pictures.Count).FirstOrDefault(index => pictures[index].Split(',')[0].Equals(kind, StringComparison.OrdinalIgnoreCase), -1);
        if (number < 0) throw new InvalidDataException($"No {kind} in this campaign's art/critters/critters.lst.");
        var fid = 0x01000000u | (uint)number;
        var placed = new Fallout1NativeMapObject(0, 0, "", 0, 20100, 0, 0, 0, 1, fid, 0, 0, 0, uint.MaxValue, 0, 0, [], 0, new(0, 1, null, fid, null, null), []);
        var made = Creature($"art/critters/{kind}aa.frm", art, placed, ClassicWorldPreview.ReadPolicy());
        foreach (var part in made?.FindChildren("*", "VisualInstance3D", true, false).OfType<VisualInstance3D>().Where(part => part.Layers != 0) ?? []) part.Layers = ClassicWorldPreview.PresentationLayer;
        return made;
    }

    internal ClassicCreatureBody? Creature(string artPath, ClassicArtCache art, Fallout1NativeMapObject placed, ClassicBlockoutPolicy policy, ClassicIdentity? who = null)
    {
        var body = _creatures.Create(artPath, art, placed, policy, (path, game) => Source(path, game), OwnCreature, WeaponModel, OwnWeapon, who?.Person?.Body);
        if (body is not null && who?.Person?.Lamps is { } lamps) body.Lamps = lamps;
        if (body is not null && who?.Person?.Framing is { } framing) body.Framing = framing;
        return body;
    }
    private Node3D OwnCreature(string name) => OwnSculpture("creatures/" + name);
    private Node3D OwnSculpture(string path)
    {
        var model = ClassicAuthoredScenery.LoadModel($"res://assets/classic/{path}.glb");
        Finish(model);
        return model;
    }
    private string? WeaponModel(Fallout1NativeMapObject placed, int weapon) => _sources.FirstOrDefault(row => row.Game == RuntimeLiveContentSource.FalloutNewVegasGame) is { } source
        ? (_humanoids ??= new ClassicOwnedHumanoids(source, OwnWeapon, OwnSculpture)).Weapon(placed, weapon)?.Model : null;
    /// <summary>One of our own weapons, turned the way the later games' weapon models lie in the hand.</summary>
    internal Node3D? OwnWeapon(string name)
    {
        var (path, turn) = ClassicHeldItem.Lay(name);
        var model = path.StartsWith("res://assets/", StringComparison.Ordinal) ? OwnModel(path) : OwnStation(path);
        if (model is null) return null;
        var held = new Node3D { Name = "OwnWeapon" };
        model.Basis = turn;
        held.AddChild(model);
        return held;
    }
    /// <summary>The chair, desk or other seat that belongs to one person's picture. One that starts with "=" is laid out from several models.</summary>
    internal Node3D? OwnStation(string name)
    {
        if (name.StartsWith('=')) return Placed(name);
        if (!name.StartsWith("own:", StringComparison.Ordinal)) return null;
        var model = ClassicAuthoredScenery.LoadModel($"res://assets/classic/props/{name[4..]}.glb");
        Finish(model);
        Portray(name[4..], model);
        return model;
    }

    /// <summary>Gives somebody the seat that belongs to them. Without a model of ours the room itself has to have it: then this says no.</summary>
    internal bool Seat(ClassicPlayerBody body)
    {
        if (OwnStation(body.Station) is not { } seat) return false;
        body.AttachStation(seat);
        return true;
    }

    internal StandardMaterial3D Material(ClassicSurfaceProfile profile)
    {
        if (_materials.TryGetValue(profile, out var cached)) return cached;
        var source = Source(profile.Albedo, profile.SourceGame, profile.Normal);
        Texture2D Texture(string path)
        {
            if (!source.TryRead(path, null, out var bytes, out var identity)) throw new FileNotFoundException(path);
            using var image = new Image();
            if (image.LoadDdsFromBuffer(bytes) != Error.Ok || image.IsEmpty()) throw new InvalidDataException("Owned cave texture failed to decode: " + path);
            var texture = NativeHold.Keep(ImageTexture.CreateFromImage(image));
            texture.SetMeta("owned_source", identity);
            return texture;
        }
        var material = NativeHold.Keep(new StandardMaterial3D
        {
            ResourceName = "Classic owned stone " + profile.Albedo,
            AlbedoTexture = Texture(profile.Albedo),
            NormalTexture = Texture(profile.Normal),
            AlbedoColor = new Color(profile.Tint),
            Roughness = profile.Roughness,
            NormalEnabled = true,
            NormalScale = profile.NormalScale,
            MetallicSpecular = profile.Roughness >= 1 ? .06f : .5f,
            Uv1Triplanar = true,
            Uv1WorldTriplanar = true,
            Uv1TriplanarSharpness = 3.5f,
            Uv1Scale = Vector3.One / profile.RepeatMeters,
            TextureRepeat = true,
            TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
            CullMode = BaseMaterial3D.CullModeEnum.Back
        });
        material.SetMeta("owned_game", source.Game);
        _materials.Add(profile, material);
        return material;
    }

    private readonly Dictionary<string, Texture2D> _textures = new(StringComparer.OrdinalIgnoreCase);
    /// <summary>Whether the installation has a file; what came with an add-on may be missing.</summary>
    internal bool Holds(string path) => Source(path).TryRead(path, null, out _, out _);
    internal Texture2D Texture(string path)
    {
        if (_textures.TryGetValue(path, out var known)) return known;
        using var image = Dots(path, out var identity);
        var texture = NativeHold.Keep(ImageTexture.CreateFromImage(image));
        texture.SetMeta("owned_source", identity);
        return _textures[path] = texture;
    }

    /// <summary>A picture of the installation, for whoever only needs a part of it.</summary>
    internal Image Dots(string path) => Dots(path, out _);

    private Image Dots(string path, out string identity)
    {
        if (!Source(path).TryRead(path, null, out var bytes, out identity)) throw new FileNotFoundException(path);
        var image = new Image();
        if (image.LoadDdsFromBuffer(bytes) != Error.Ok || image.IsEmpty()) throw new InvalidDataException("Owned landscape texture failed to decode: " + path);
        return image;
    }

    /// <summary>Whether the installation has the ground, rocks and plants open country is made of.</summary>
    internal bool HasLandscape
    {
        get
        {
            try
            {
                Source("textures/landscape/scrubdirtcanyon01.dds");
                Source("meshes/landscape/trees/treejoshanv.nif");
                return true;
            }
            catch (FileNotFoundException)
            {
                return false;
            }
        }
    }
    private static Shader? _grass;
    private const string GrassProgram = """
        shader_type spatial;
        render_mode cull_disabled, diffuse_lambert_wrap, specular_disabled;
        uniform sampler2D blades : source_color, filter_linear_mipmap, repeat_disable;
        uniform float cut;
        varying float whole;
        void vertex() {
            vec3 stands = MODEL_MATRIX[3].xyz;
            // Each tuft goes at a distance of its own, most of them far off, so that the grass has no edge.
            float reach = GRASS_REACH * mix(.3, 1., sqrt(fract(sin(dot(stands.xz, vec2(12.9898, 78.233))) * 43758.5453)));
            whole = 1. - smoothstep(reach * .75, reach, distance(MAIN_CAM_INV_VIEW_MATRIX[3].xyz, stands)); VERTEX *= mix(.25, 1., whole);
            vec3 sway = (inverse(MODEL_MATRIX) * vec4(sin(TIME * 1.7 + stands.x * .35 + stands.z * .22), 0, cos(TIME * 1.3 + stands.x * .2), 0)).xyz;
            VERTEX += sway * COLOR.a * COLOR.a * .06; NORMAL = normalize((inverse(MODEL_MATRIX) * vec4(0, 1, 0, 0)).xyz);
        }
        void fragment() {
            vec4 leaf = texture(blades, UV);
            // Dry grass has bleached in the sun.
            leaf.rgb = mix(vec3(dot(leaf.rgb, vec3(.3, .59, .11))) * vec3(1.12, 1., .74), leaf.rgb, .45);
            ALBEDO = leaf.rgb * mix(.55, 1.05, COLOR.r); ALPHA = leaf.a; ALPHA_SCISSOR_THRESHOLD = clamp(cut, .2, .6) + (1. - whole) * .5; ROUGHNESS = 1.; BACKLIGHT = leaf.rgb * .25;
        }
        """;

    /// <summary>The meshes of a model that stands still, each with its own materials, to be drawn many times over.</summary>
    internal (Mesh Mesh, Transform3D At)[] Parts(string model, bool plant)
    {
        if (OwnStation(model) is { } made) try { return Pieces(made, model); } finally { made.Free(); }
        var library = Source(model.Contains('#') ? model.Split('#')[0] + ".spt" : model);
        if (model.EndsWith(".spt", StringComparison.OrdinalIgnoreCase))
        {
            // Name of the tree file and of its leaves: "trees/wastelandshrub01#WastelandShrub01Foliage.dds#3.spt", the last its seed.
            var words = model[..^4].Split('#');
            return [(Presentation.Rendering.RuntimeNativeSpeedTree.Shape(library, words[0].Replace('/', '\\') + ".spt", words[1], int.Parse(words[2], System.Globalization.CultureInfo.InvariantCulture), RuntimeConfiguration.Load().World.GameUnitsToMeters), Transform3D.Identity)];
        }
        if (!library.TryRead(model, null, out var bytes, out _)) throw new FileNotFoundException(model);
        if (model.StartsWith("meshes/landscape/grass/", StringComparison.OrdinalIgnoreCase))
        {
            var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
            var blades = Presentation.Rendering.RuntimeNativeGrassModel.Read(library, model);
            var look = NativeHold.Keep(new ShaderMaterial { Shader = _grass ??= new Shader { Code = GrassProgram.Replace("GRASS_REACH", $"{ClassicCountryGrowth.GrassReach:f1}") } });
            look.SetShaderParameter("blades", blades.Texture);
            look.SetShaderParameter("cut", blades.AlphaCutoff);
            blades.Mesh.SurfaceSetMaterial(0, look);
            return [(blades.Mesh, new(new Basis(new(units, 0, 0), new(0, 0, -units), new(0, units, 0)), Vector3.Zero))];
        }
        var built = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(bytes), RuntimeConfiguration.Load().World.GameUnitsToMeters, contentSource: library, visualDonor: true);
        try
        {
            ClassicDonorPresentation.Prepare(built.Root);
            ClassicDonorPresentation.BindEnvironment(built.Root, new Vector3(0.22f, 0.23f, 0.20f), plant);
            return Pieces(built.Root, model);
        }
        finally { built.Root.Free(); }
    }

    private (Mesh Mesh, Transform3D At)[] Pieces(Node3D root, string model)
    {
        var parts = new List<(Mesh, Transform3D)>();
        void Visit(Node3D node, Transform3D at)
        {
            if (!node.Visible) return;
            at *= node.Transform;
            if (node is MeshInstance3D { Layers: not 0, Mesh: { } mesh } drawn && drawn.Skin is null)
            {
                var own = (Mesh)mesh.Duplicate();
                for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++) if (drawn.GetActiveMaterial(surface) is { } material)
                {
                    // Loose rock is of the same stone as the cliffs it came down from.
                    if (material is ShaderMaterial stone && model.Contains("/nv_rocks/", StringComparison.OrdinalIgnoreCase)) stone.SetShaderParameter("base_map", Texture("textures/landscape/rockcanyon01nv.dds"));
                    own.SurfaceSetMaterial(surface, material);
                }
                parts.Add((own, at));
            }
            foreach (var child in node.GetChildren().OfType<Node3D>()) Visit(child, at);
        }
        Visit(root, Transform3D.Identity);
        return parts.Count != 0 ? [.. parts] : throw new InvalidDataException("Nothing in it can be drawn: " + model);
    }

    internal Node3D? Prop(string artPath, Fallout1NativeFrmFrame frame, float pixelsPerMeter, int sourceRotation = 0, int? sourcePid = null, string? campaign = null)
    {
        var name = Filename(artPath);
        var binding = Recipe.Prop(name, sourcePid, campaign);
        if (binding is not { Exact: true } && Matched(artPath, frame) is { } matched) return matched;
        var model = binding?.Model ?? (Regex.IsMatch(name, Recipe.StalagmitePattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant) ? Recipe.StalagmiteModel :
            Regex.IsMatch(name, Recipe.RockPattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant) ? Recipe.RockModel : null);
        if (model is null) return null;
        var made = model.StartsWith("own:", StringComparison.Ordinal);
        var library = made ? null : Source(model, binding?.SourceGame);
        var key = (library?.Game ?? "own") + ":" + model + ":" + JsonSerializer.Serialize(new { binding?.PitchDegrees, binding?.RollDegrees, binding?.Palette, binding?.Vegetation, binding?.Dye });
        (Node3D Root, Aabb Bounds, bool Live) BuildPrototype()
        {
            var root = new Node3D { RotationDegrees = new(binding?.PitchDegrees ?? 0, 0, binding?.RollDegrees ?? 0) };
            try
            {
                var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
                if (library is null)
                {
                    root.AddChild(OwnStation(model)!);
                    return (root, ClassicSceneryPlacement.Bounds(root), false);
                }
                if (!library.TryRead(model, null, out var bytes, out _)) throw new FileNotFoundException(model);
                var source = FalloutNifFile.Read(bytes);
                var built = RuntimeNativeNifMeshBuilder.Build(source, units, contentSource: library, visualDonor: true);
                root.AddChild(built.Root);
                ClassicDonorPresentation.Prepare(root);
                ClassicPropMaterials.Apply(root, source, binding?.Palette);
                var bounds = new Aabb();
                var first = true;
                void Visit(Node3D node, Transform3D transform)
                {
                    if (!node.Visible) return;
                    transform *= node.Transform;
                    if (node is MeshInstance3D { Layers: not 0, Mesh: not null } mesh)
                    {
                        var box = transform * ClassicSceneryPlacement.MeshBounds(mesh);
                        bounds = first ? box : bounds.Merge(box);
                        first = false;
                    }
                    foreach (var child in node.GetChildren().OfType<Node3D>()) Visit(child, transform);
                }
                Visit(root, Transform3D.Identity);
                if (first || bounds.Size.Y <= 0 || Math.Max(bounds.Size.X, bounds.Size.Z) <= 0)
                    throw new InvalidDataException("Owned cave prop has no complete 3D bounds: " + model);
                var live = !ClassicDonorPresentation.CanShareStatic(root);
                ClassicDonorPresentation.BindEnvironment(root, new Vector3(0.22f, 0.23f, 0.20f), binding?.Vegetation == true, binding?.Dye is [var red, var green, var blue] ? new Vector3(red, green, blue) : null);
                return (root, bounds, live);
            }
            catch
            {
                root.Free();
                throw;
            }
        }
        if (!_models.TryGetValue(key, out var prototype))
        {
            prototype = BuildPrototype();
            _models.Add(key, prototype);
        }
        var result = new Node3D();
        var assembly = new Node3D { RotationDegrees = new(0, binding?.YawDegrees ?? 0, 0) };
        result.AddChild(assembly);
        var size = prototype.Bounds.Size;
        var count = binding?.Count ?? 1;
        if (count is < 1 or > 16) throw new InvalidDataException("Source scenery assembly count is invalid.");
        // A FRM's height includes the ground footprint in the original view.
        // Treating it all as vertical height inflated rocks and shifted their
        // art anchor into adjacent hexes. Fit the complete rotated silhouette,
        // preserving the donor's proportions for geology and furniture alike.
        var stackBounds = new Aabb(-new Vector3(size.X, 0, size.Z) / 2, new(size.X, size.Y * count, size.Z));
        var orientation = new Transform3D(new Basis(Vector3.Up, -sourceRotation * Mathf.Pi / 3), Vector3.Zero);
        var projected = ClassicSceneryPlacement.Project(stackBounds, pixelsPerMeter, orientation * assembly.Transform);
        // Inventory donors retain the same physical units in the hand and on
        // the floor; a large source pickup icon must not inflate the item mesh.
        var scale = binding is { FitSourceArt: false } ? 1 : Math.Min(frame.Width / projected.Size.X, frame.Height / projected.Size.Y);
        if (!float.IsFinite(scale) || scale <= 0) throw new InvalidDataException("Owned scenery scale is invalid: " + model);
        var center = prototype.Bounds.GetCenter();
        var fit = Vector3.One * scale;
        if (binding is { Vegetation: true })
        {
            var measurement = (binding, sourceRotation, frame.Width, frame.Height, pixelsPerMeter);
            if (!_plants.TryGetValue(measurement, out var plant))
            {
                plant = ClassicSceneryPlacement.FitPlant(prototype.Root, prototype.Bounds, frame,
                    pixelsPerMeter, orientation * assembly.Transform);
                if (!prototype.Live) _plants.Add(measurement, plant);
            }
            fit = plant.Scale;
            result.SetMeta("authored_reference_center_px", plant.Center);
            result.SetMeta("vegetation_fit", fit);
        }
        for (var index = 0; index < count; index++)
        {
            // Godot duplicates node properties, not a C# controller's bound
            // delegates. Animated appearances need their own live assembly.
            var meshRoot = prototype.Live ? BuildPrototype().Root : ClassicDonorPresentation.CloneStatic(prototype.Root);
            assembly.AddChild(meshRoot);
            meshRoot.Scale = fit;
            meshRoot.Position = new(-center.X * fit.X,
                (-prototype.Bounds.Position.Y + size.Y * index) * fit.Y -
                (binding is null ? frame.Height / pixelsPerMeter * Recipe.GroundSinkFraction : 0) +
                // A rug or a mat has a thickness; its weave never lies in the floor itself.
                (size.Y * fit.Y < .06f ? .012f : 0), -center.Z * fit.Z);
        }
        result.SetMeta("owned_model", model);
        result.SetMeta("source_art", artPath);
        if (binding?.AnimatedOverlay == true) result.SetMeta("source_animated_overlay", true);
        result.SetMeta("owned_game", (library?.Game ?? "own"));
        result.SetMeta("owned_stack", (library?.StackId ?? "own"));
        result.SetMeta("source_assembly_parts", count);
        result.SetMeta("live_item_model", prototype.Live);
        result.SetMeta("physical_item_anchor", binding is { FitSourceArt: false });
        return result;
    }

    public void Dispose()
    {
        _customHumanoids?.Dispose();
        _appearanceSource?.Dispose();
        _humanoids?.Dispose();
        foreach (var model in _models.Values) model.Root.Free();
        foreach (var assembly in _assemblies.Values.Concat(_matched.Values)) if (GodotObject.IsInstanceValid(assembly.Root)) assembly.Root.Free();
        _assemblies.Clear();
        _matched.Clear();
        _models.Clear();
        _materials.Clear();
        foreach (var source in _sources) source.Dispose();
        _sources.Clear();
    }
}
