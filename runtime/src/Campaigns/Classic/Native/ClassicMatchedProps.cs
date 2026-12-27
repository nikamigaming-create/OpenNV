using System.Globalization;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The model that stands for one original picture, with the turn, size and place that make its outline the picture's own.
/// <c>Match</c> is how much of the two outlines agree. <c>Hidden</c> marks pictures that were never meant to be shown.
/// <c>With</c> names the picture whose model already includes this one, for things the original cut into several pictures.
/// <c>Wall</c> marks things that hang on the wall behind them.
/// <c>Hole</c> is the piece of floor it opens (from x and z to x and z, about its place), and <c>Below</c> how far under a high floor the land lies;
/// <c>High</c> is the part of that floor which is up there.
/// An art name may carry its picture's size, "name#64x80", where the two games use one name for different things.
/// </summary>
internal sealed record ClassicMatchedProp(string Art, string? Model = null, float Yaw = 0, float[]? Scale = null, float[]? At = null,
    float[]? Dye = null, float Match = 0, bool Hidden = false, string? With = null, string? InSecond = null, bool Wall = false,
    float[]? Hole = null, float Below = 0, float[]? High = null, ClassicEntranceLeaf? Leaf = null);
internal sealed record ClassicMatchedRecipe(string Schema, ClassicMatchedProp[] Props, Dictionary<string, ClassicFinishBinding>? Finishes = null,
    Dictionary<string, ClassicBodyPose>? Poses = null, Dictionary<string, string>? Portraits = null)
{
    internal const string Path = "config/classic-prop-models-v1.json";

    internal static ClassicMatchedRecipe Read(ReadOnlySpan<byte> bytes)
    {
        var recipe = JsonSerializer.Deserialize<ClassicMatchedRecipe>(bytes);
        return recipe?.Schema == "opennv-classic-prop-models/v1" ? recipe : throw new InvalidDataException("The prop model list is absent.");
    }
}
/// <summary>
/// What a prop's surface is made of. <c>Part</c> is the clean piece of the texture to use, <c>Colour</c> the true colour of the stuff,
/// <c>Across</c> the size of the piece across the grain, and <c>Grain</c> says the pattern follows each board.
/// </summary>
internal sealed record ClassicFinishBinding(string Texture, float[] Colour, string? Normal = null, float Meters = 1, float Across = 0, float[]? Part = null,
    float Roughness = .85f, float Metallic = 0, float Hue = .35f, float Contrast = 1, float Relief = 1, float Wear = .5f, float Patches = .35f, bool Grain = false, bool Turned = false, int Stuff = 0);

internal sealed partial class ClassicOwnedWorldAssets
{
    private static readonly Lazy<ClassicMatchedRecipe> MatchedRecipe = new(() => ClassicMatchedRecipe.Read(Godot.FileAccess.GetFileAsBytes("res://" + ClassicMatchedRecipe.Path)));
    private static readonly Lazy<Dictionary<string, ClassicMatchedProp>> MatchedArts = new(() =>
        MatchedRecipe.Value.Props.ToDictionary(row => row.Art, StringComparer.OrdinalIgnoreCase));
    private readonly Dictionary<string, (Node3D Root, bool Live)> _assemblies = [];
    private readonly Dictionary<string, (Node3D Root, bool Live)> _matched = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, ShaderMaterial> _finishes = [];
    private static readonly Lazy<Shader> PropSurface = new(() => GD.Load<Shader>("res://assets/classic/materials/prop-surface.gdshader"));

    internal static bool NeverShown(string artPath) =>
        MatchedArts.Value.TryGetValue(Path.GetFileNameWithoutExtension(Filename(artPath)), out var row) && row.Hidden;

    internal static ClassicEntranceLeaf? Hinge(string artPath) =>
        MatchedArts.Value.TryGetValue(Path.GetFileNameWithoutExtension(Filename(artPath)), out var row) ? row.Leaf : null;

    /// <summary>The first picture of the whole that this one is a slice of, or nothing when it stands alone.</summary>
    internal static string? PartOf(string artPath) =>
        MatchedArts.Value.TryGetValue(Path.GetFileNameWithoutExtension(Filename(artPath)), out var row) ? row.With : null;

    /// <summary>The piece of floor this thing opens and how far below the floor the land around it lies.</summary>
    internal static (float[]? Hole, float Below, float[]? High) Depth(string artPath) =>
        MatchedArts.Value.TryGetValue(Path.GetFileNameWithoutExtension(Filename(artPath)), out var row) ? (row.Hole, row.Below, row.High) : default;

    /// <summary>Whether a piece of wall is really a sign or a window with a model of its own.</summary>
    internal static bool Fixture(string artPath) =>
        MatchedArts.Value.TryGetValue(Path.GetFileNameWithoutExtension(Filename(artPath)), out var row) && row.Model is { } model && (row.Wall || model.StartsWith('='));

    /// <summary>What a loose heap in this picture is made of, or nothing when it is not a heap.</summary>
    internal static string? Pile(string artPath, bool second = false) =>
        MatchedArts.Value.TryGetValue(Path.GetFileNameWithoutExtension(Filename(artPath)), out var row) && row.Model?.StartsWith("pile:", StringComparison.Ordinal) == true
            ? (second && row.InSecond is { } other ? other[5..] : row.Model[5..]) is var kind && ClassicPile.Known(kind) ? kind : throw new InvalidDataException("Unknown heap: " + row.Model) : null;

    private readonly Dictionary<string, (Material Surface, Color Grain)> _piles = [];
    internal (Material Surface, Color Grain) PileSurface(string kind)
    {
        if (_piles.TryGetValue(kind, out var known)) return known;
        var name = ClassicPile.Finish(kind);
        var finish = MatchedRecipe.Value.Finishes?.GetValueOrDefault(name) ?? throw new InvalidDataException("A heap has no surface: " + name);
        var material = (ShaderMaterial)Made(name, finish, true).Duplicate();
        material.SetShaderParameter("lent", true);
        material.SetShaderParameter("grain", false);
        material.SetShaderParameter("tint", Vector3.One * .7f);
        var grain = new Color(.7f, .7f, .7f);
        return _piles[kind] = (material, grain);
    }

    private Vector3 MeanLight(ClassicFinishBinding finish)
    {
        using var image = Texture(finish.Texture).GetImage();
        if (image.IsCompressed()) image.Decompress();
        image.ClearMipmaps();
        image.Convert(Image.Format.Rgb8);
        var part = finish.Part ?? [0, 0, 1, 1];
        int left = (int)(part[0] * image.GetWidth()), top = (int)(part[1] * image.GetHeight()), right = (int)(part[2] * image.GetWidth()), low = (int)(part[3] * image.GetHeight());
        var sum = Vector3.Zero;
        var count = 0;
        int stepX = Math.Max(1, (right - left) / 64), stepY = Math.Max(1, (low - top) / 64);
        for (var y = top; y < low; y += stepY) for (var x = left; x < right; x += stepX)
        {
            var pixel = image.GetPixel(x, y).SrgbToLinear();
            sum += new Vector3(pixel.R, pixel.G, pixel.B);
            count++;
        }
        return sum / Math.Max(1, count);
    }

    private ShaderMaterial Made(string name, ClassicFinishBinding finish, bool both)
    {
        if (both) name += "|both";
        if (_finishes.TryGetValue(name, out var known)) return known;
        var material = NativeHold.Keep(new ShaderMaterial { ResourceName = name, Shader = both ? TwoSided.Value : PropSurface.Value });
        var part = finish.Part ?? [0, 0, 1, 1];
        var colour = new Color(finish.Colour[0] / 255, finish.Colour[1] / 255, finish.Colour[2] / 255).SrgbToLinear();
        material.SetShaderParameter("surface", Texture(finish.Texture));
        if (finish.Normal is { } bumps) material.SetShaderParameter("bumps", Texture(bumps));
        material.SetShaderParameter("part", new Vector4(part[0], part[1], part[2], part[3]));
        material.SetShaderParameter("metres", new Vector2(finish.Meters, finish.Across > 0 ? finish.Across : finish.Meters));
        material.SetShaderParameter("mean", MeanLight(finish));
        material.SetShaderParameter("tint", new Vector3(colour.R, colour.G, colour.B));
        material.SetShaderParameter("base_factor", Vector4.One);
        material.SetShaderParameter("hue", finish.Hue);
        material.SetShaderParameter("contrast", finish.Contrast);
        material.SetShaderParameter("relief", finish.Normal is null ? 0 : finish.Relief);
        material.SetShaderParameter("wear", finish.Wear);
        material.SetShaderParameter("patches", finish.Patches);
        material.SetShaderParameter("roughness_value", finish.Roughness);
        material.SetShaderParameter("metallic_value", finish.Metallic);
        material.SetShaderParameter("grain", finish.Grain);
        material.SetShaderParameter("turned", finish.Turned);
        material.SetShaderParameter("stuff", finish.Stuff);
        return _finishes[name] = material;
    }
    // The same surface, drawn from behind as well.
    private static readonly Lazy<Shader> TwoSided = new(() => new Shader { Code = PropSurface.Value.Code.Replace("shader_type spatial;", "shader_type spatial;\nrender_mode cull_disabled;", StringComparison.Ordinal) });

    /// <summary>Puts a prop together from its pieces. The whole stands on the ground around its own middle.</summary>
    internal (Node3D Root, bool Live) Assembly(string model)
    {
        if (_assemblies.TryGetValue(model, out var known)) return known;
        var whole = new Node3D();
        var live = false;
        try
        {
            var laid = ClassicPropPiece.IsLaidOut(model);
            var inside = new Node3D();
            whole.AddChild(inside);
            foreach (var part in ClassicPropPiece.Parse(model))
            {
                var path = part.Model;
                var piece = new Node3D { Position = part.Position, RotationDegrees = part.Degrees, Scale = Vector3.One * part.Scale };
                inside.AddChild(piece);
                if (path.StartsWith("own:", StringComparison.Ordinal))
                {
                    var own = ClassicAuthoredScenery.LoadModel($"res://assets/classic/props/{path[4..]}.glb");
                    piece.AddChild(own);
                    Finish(own);
                    ClassicMovingProp.Find(own)?.Pose(0, 2);
                    continue;
                }
                if (part.Body is { } body)
                {
                    piece.AddChild(PosedBody(body));
                    continue;
                }
                var library = Source(path);
                if (!library.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException(path);
                var built = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(bytes), RuntimeConfiguration.Load().World.GameUnitsToMeters, contentSource: library, visualDonor: true);
                piece.AddChild(built.Root);
                ClassicDonorPresentation.Prepare(piece);
                ClassicDonorPresentation.Still(piece);
                live |= !ClassicDonorPresentation.CanShareStatic(piece);
                ClassicDonorPresentation.BindEnvironment(piece, new Vector3(.22f, .23f, .20f), path.Contains("/plants/", StringComparison.Ordinal) || path.Contains("/trees/", StringComparison.Ordinal));
            }
            var bounds = ClassicSceneryPlacement.Bounds(whole);
            if (bounds.Size.Y <= 0 || Math.Max(bounds.Size.X, bounds.Size.Z) <= 0) throw new InvalidDataException("A prop model has no extent: " + model);
            if (!laid) inside.Position = new(-bounds.GetCenter().X, -bounds.Position.Y, -bounds.GetCenter().Z);
            _assemblies.Add(model, (whole, live));
            return (whole, live);
        }
        catch
        {
            whole.Free();
            throw;
        }
    }

    /// <summary>Reads a picture of the game being played. Without it our weapons keep their plain surfaces.</summary>
    internal Func<string, Image?>? Picture { get; set; }
    private readonly Dictionary<string, Texture2D> _portraits = [];
    private readonly Dictionary<(string Name, Material Plain), Material> _likenesses = [];
    private static readonly Lazy<Shader> WeaponSurface = new(() => GD.Load<Shader>("res://assets/classic/materials/weapon-surface.gdshader"));
    // The original's own picture of a weapon gives our model of it its colours and shading.
    private void Portray(string name, Node3D root, string? path = null)
    {
        path ??= MatchedRecipe.Value.Portraits?.GetValueOrDefault(name);
        if (path is null) return;
        if (!_portraits.TryGetValue(name, out var portrait) && path.Length > 0 && Picture?.Invoke(path) is { } image)
        {
            image.Convert(Image.Format.Rgba8);
            Spread(image);
            image.Resize(image.GetWidth() * 4, image.GetHeight() * 4, Image.Interpolation.Cubic);
            image.GenerateMipmaps();
            _portraits.Add(name, portrait = NativeHold.Keep(ImageTexture.CreateFromImage(image)));
            image.Dispose();
        }
        foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not ShaderMaterial plain) continue;
                if (!_likenesses.TryGetValue((name, plain), out var alike))
                {
                    var made = (ShaderMaterial)plain.Duplicate();
                    made.Shader = WeaponSurface.Value;
                    made.SetShaderParameter("stuff", plain.GetShaderParameter("stuff"));
                    made.SetShaderParameter("upright", mesh.GetAabb().Size is { } size && size.Y > size.X);
                    if (portrait is not null) made.SetShaderParameter("portrait", portrait);
                    made.SetShaderParameter("likeness", portrait is null ? 0 : .85f);
                    _likenesses.Add((name, plain), alike = made);
                }
                mesh.SetSurfaceOverrideMaterial(surface, alike);
            }
    }

    // Carries the colours at the outline outwards, so that an edge never picks up the empty ground of the picture.
    private static void Spread(Image image)
    {
        int width = image.GetWidth(), height = image.GetHeight();
        var from = Enumerable.Range(0, width * height).Where(at => image.GetPixel(at % width, at / width).A > .5f).ToList();
        var seen = from.ToHashSet();
        for (var next = 0; next < from.Count; next++)
        {
            int x = from[next] % width, y = from[next] / width;
            var colour = image.GetPixel(x, y);
            foreach (var (across, down) in new[] { (1, 0), (-1, 0), (0, 1), (0, -1) })
                if (x + across >= 0 && x + across < width && y + down >= 0 && y + down < height && seen.Add((y + down) * width + x + across))
                {
                    image.SetPixel(x + across, y + down, colour);
                    from.Add((y + down) * width + x + across);
                }
        }
    }

    // Our own models name the surface each face is made of. The surfaces come from the owned installation.
    private void Finish(Node3D root)
    {
        // Something the size of a house front needs its patterns laid out larger, or they repeat.
        var large = ClassicSceneryPlacement.Bounds(root).Size.Length() > 7;
        foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not StandardMaterial3D plain) continue;
                // On a skinned mesh vertex colour can be the entire albedo of a surface,
                // or modulate its texture. Explicit surface recipes still apply to untextured parts.
                if (mesh.Skin is not null && plain.AlbedoTexture is not null && plain.VertexColorUseAsAlbedo) continue;
                var name = plain.ResourceName.Split('.')[0];
                if (MatchedRecipe.Value.Finishes?.GetValueOrDefault(name) is not { } finish)
                {
                    // Glass and lamps keep their plain colour. The model's shade is not paint.
                    if (mesh.Skin is null && plain.VertexColorUseAsAlbedo)
                    {
                        var bare = (StandardMaterial3D)plain.Duplicate();
                        bare.VertexColorUseAsAlbedo = false;
                        mesh.SetSurfaceOverrideMaterial(surface, NativeHold.Keep(bare));
                    }
                    continue;
                }
                var both = plain.CullMode == BaseMaterial3D.CullModeEnum.Disabled;
                mesh.SetSurfaceOverrideMaterial(surface, large ? Made(name + "+", finish with { Meters = finish.Meters * 2.2f, Across = finish.Across * 2.2f }, both) : Made(name, finish, both));
            }
    }

    /// <summary>Colours a prop towards its picture without losing its own markings.</summary>
    internal static void Dye(Node3D root, float[] dye)
    {
        var done = new Dictionary<Material, Material>();
        var tint = new Color(dye[0], dye[1], dye[2]);
        foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Where(mesh => mesh.Mesh is not null))
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not { } source) continue;
                if (!done.TryGetValue(source, out var toned))
                {
                    toned = source;
                    if (source is ShaderMaterial shader && shader.GetShaderParameter("base_factor") is { VariantType: Variant.Type.Vector4 } factor)
                    {
                        var own = factor.AsVector4();
                        toned = (Material)source.Duplicate();
                        ((ShaderMaterial)toned).SetShaderParameter("base_factor", new Vector4(own.X * tint.R, own.Y * tint.G, own.Z * tint.B, own.W));
                    }
                    else if (source is StandardMaterial3D plain)
                    {
                        toned = (Material)source.Duplicate();
                        ((StandardMaterial3D)toned).AlbedoColor = plain.AlbedoColor * tint;
                    }
                    done.Add(source, toned);
                }
                if (toned != source) mesh.SetSurfaceOverrideMaterial(surface, NativeHold.Keep(toned));
            }
    }

    internal Node3D? Matched(string artPath, OpenNV.Runtime.Content.Fallout1NativeFrmFrame frame)
    {
        var name = Path.GetFileNameWithoutExtension(Filename(artPath));
        var sized = $"{name}#{frame.Width}x{frame.Height}";
        if (MatchedArts.Value.ContainsKey(sized)) name = sized;
        if (!MatchedArts.Value.TryGetValue(name, out var row) || row.Model is null || row.Model.StartsWith("pile:", StringComparison.Ordinal)) return null;
        Node3D Form()
        {
            var (root, live) = Assembly(row.Model);
            if (live) _assemblies.Remove(row.Model);
            var copy = live ? root : ClassicDonorPresentation.CloneStatic(root);
            if (row.Dye is { Length: 3 } dye) Dye(copy, dye);
            return copy;
        }
        if (!_matched.TryGetValue(name, out var form)) _matched.Add(name, form = (Form(), !ClassicDonorPresentation.CanShareStatic(Assembly(row.Model).Root)));
        var scale = row.Scale is { Length: 3 } size ? new Vector3(size[0], size[1], size[2]) : Vector3.One;
        var place = row.At is { Length: 3 } at ? new Vector3(at[0], at[1], at[2]) : Vector3.Zero;
        var result = new Node3D();
        var held = new Node3D { Transform = new(Basis.FromScale(scale) * new Basis(Vector3.Up, Mathf.DegToRad(row.Yaw)), place) };
        result.AddChild(held);
        held.AddChild(form.Live ? Form() : ClassicDonorPresentation.CloneStatic(form.Root));
        result.SetMeta("owned_model", row.Model);
        result.SetMeta("source_art", artPath);
        result.SetMeta("matched_prop", row.Match);
        if (row.Wall) result.SetMeta("hangs", new Vector3(place.X, place.Z, row.Yaw is 90 or 270 ? 0 : 1));
        return result;
    }
}
