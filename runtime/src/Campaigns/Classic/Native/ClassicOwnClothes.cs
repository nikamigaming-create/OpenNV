using System.Collections.Concurrent;
using System.Text.Json.Serialization;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What of the owned person cannot be seen under our clothes: nothing of it, all but the skin, all but the head, or all.</summary>
[JsonConverter(typeof(JsonStringEnumConverter<ClassicHiddenUnder>))]
internal enum ClassicHiddenUnder { Nothing, Clothes, Body, Everything }

/// <summary>
/// An outfit of our own making, for what the owned games have no clothes for. File is the model it is in and Pieces are the parts of it
/// that are worn. Over names the owned garment beneath and Hides what of that is not shown. Dye tones our pieces.
/// </summary>
internal sealed record ClassicOwnOutfit(string File, string[] Pieces, string? Over = null,
    ClassicHiddenUnder Hides = ClassicHiddenUnder.Nothing, string? Dye = null);

/// <summary>Puts our own clothes and gear on an owned person or creature. They follow the same bones, by name.</summary>
internal sealed class ClassicOwnClothes(ClassicOwnOutfit[] outfits)
{
    private const uint SkinShader = 14;

    /// <summary>One part of an outfit as it was modelled: Bones are what it follows, in the order its points number them.</summary>
    private sealed record Pattern(Mesh Mesh, string[] Bones, Material[] Materials);

    // A village shares its patterns: a wardrobe is read once for the whole program.
    private static readonly ConcurrentDictionary<string, Lazy<Dictionary<string, Pattern>>> Wardrobes = [];
    private static readonly ConcurrentDictionary<(Material Cloth, string Dye), Material> Dyed = [];

    private readonly ClassicHiddenUnder _hides = outfits.Select(outfit => outfit.Hides).DefaultIfEmpty().Max();
    private readonly HashSet<(string? Model, int Shape)> _covered = [];

    /// <summary>Remembers a shape of the owned person if our clothes leave nothing of it to be seen.</summary>
    internal void Notice(FalloutNpcAppearancePart part, FalloutNifFile file, FalloutNifGeometry geometry)
    {
        var armour = part.Role.StartsWith("armor", StringComparison.Ordinal);
        var covered = _hides switch
        {
            ClassicHiddenUnder.Nothing => false,
            ClassicHiddenUnder.Clothes => armour && !IsSkin(file, geometry),
            ClassicHiddenUnder.Body => armour || part.Role is "body" or "hand-left" or "hand-right",
            _ => true,
        };
        if (covered) _covered.Add((part.ModelPath, geometry.Block.Index));
    }

    internal void Dress(RuntimeNativeNpc wearer)
    {
        foreach (var part in wearer.Parts.Select(scene => scene.Root))
            foreach (var shape in Shapes(part).Where(shape => shape.HasMeta("opennv_nif_geometry_block")))
                if (_covered.Contains((part.GetMeta("opennv_source_model").AsString(), shape.GetMeta("opennv_nif_geometry_block").AsInt32())))
                    shape.Visible = false;
        PutOn(wearer.Skeleton);
    }

    internal void PutOn(RuntimeNativeNifSkeleton skeleton)
    {
        foreach (var outfit in outfits)
        {
            var wardrobe = Wardrobes.GetOrAdd(outfit.File, file => new(() => Read(file))).Value;
            foreach (var piece in outfit.Pieces)
            {
                var pattern = wardrobe.GetValueOrDefault(piece) ?? throw new InvalidDataException($"The outfit {outfit.File} has no {piece}.");
                skeleton.Node.AddChild(Fit(piece, pattern, skeleton, outfit.Dye));
            }
        }
    }

    private static bool IsSkin(FalloutNifFile file, FalloutNifGeometry geometry) => geometry.Properties.Where(index => index >= 0)
        .Select(file.ReadObject).OfType<FalloutNifShaderProperty>().Any(shader => shader.ShaderType == SkinShader);

    private static IEnumerable<MeshInstance3D> Shapes(Node model) => model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>();

    private static Dictionary<string, Pattern> Read(string file)
    {
        var model = ClassicAuthoredScenery.LoadModel($"res://assets/classic/people/{file}.glb");
        try { return Shapes(model).ToDictionary(piece => piece.Name.ToString(), Trace); }
        finally { model.Free(); }
    }

    private static Pattern Trace(MeshInstance3D piece)
    {
        var skin = piece.Skin ?? throw new InvalidDataException($"{piece.Name} does not say which bones it follows.");
        var modelled = piece.GetNode<Skeleton3D>(piece.Skeleton);
        var bones = Enumerable.Range(0, skin.GetBindCount()).Select(bind => modelled.GetBoneName(Follows(skin, bind, modelled)));
        ClassicOwnSkin.SurfaceResponse(piece);
        var materials = Enumerable.Range(0, piece.Mesh.GetSurfaceCount()).Select(piece.GetActiveMaterial);
        return new(piece.Mesh, [.. bones], [.. materials]);
    }

    // Imported files name the bone, files read as they are number it.
    private static int Follows(Skin skin, int bind, Skeleton3D modelled) =>
        skin.GetBindBone(bind) is >= 0 and var bone ? bone : modelled.FindBone(skin.GetBindName(bind));

    /// <summary>The clothes were modelled on a body at rest, so each bone takes along what lies round it there.</summary>
    private static MeshInstance3D Fit(string name, Pattern pattern, RuntimeNativeNifSkeleton skeleton, string? dye)
    {
        var skin = NativeHold.Keep(new Skin());
        foreach (var bone in pattern.Bones.Select(skeleton.BoneIndex))
            skin.AddBind(bone, skeleton.Node.GetBoneGlobalRest(bone).AffineInverse());
        var worn = new MeshInstance3D { Name = name, Mesh = pattern.Mesh, Skin = skin, Skeleton = "..", ExtraCullMargin = 1 };
        for (var surface = 0; surface < pattern.Materials.Length; surface++)
            worn.SetSurfaceOverrideMaterial(surface, dye is null ? pattern.Materials[surface] : InColour(pattern.Materials[surface], dye));
        return worn;
    }

    private static Material InColour(Material cloth, string dye) => Dyed.GetOrAdd((cloth, dye), _ =>
    {
        var toned = (StandardMaterial3D)cloth.Duplicate();
        toned.AlbedoColor = Color.FromHtml(dye);
        return toned;
    });
}
