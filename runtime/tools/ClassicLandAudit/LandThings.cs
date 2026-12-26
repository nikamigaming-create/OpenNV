using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>Tells what is ground and what stands on it in the scene as it is drawn now. The land has no collision to ask instead.</summary>
internal static class LandThings
{
    /// <summary>What a player in the open can see: everything but the pictures of the original.</summary>
    internal const uint Seen = ClassicWorldPreview.SharedLayer | ClassicWorldPreview.ModelView | ClassicWorldPreview.CaveCeilingLayer;

    /// <summary>The land itself without its sea, and the floors of the whole towns on it.</summary>
    internal static IEnumerable<LandPiece> Ground(ClassicCountry country, LandTowns towns)
    {
        var land = country.Land.GetChildren().OfType<Node3D>().Where(node => node.Name != "Sea");
        var floors = towns.Whole.Values.SelectMany(town => town.GetChildren().OfType<Node3D>()).Where(IsFloor);
        return land.Concat(floors).SelectMany(Pieces);
    }

    private static bool IsFloor(Node3D node)
    {
        var name = node.Name.ToString();
        return name.StartsWith("Floor_", StringComparison.Ordinal) || name.StartsWith("Recess_", StringComparison.Ordinal) || name.StartsWith("ClassicFloorAssembly", StringComparison.Ordinal);
    }

    /// <summary>The brush, trees, rocks and wrecks of a square, and those that may reach into it from beside it.</summary>
    internal static IEnumerable<LandThing> Grown(ClassicCountry country, LandSquare square)
    {
        const float beside = 10;
        var within = square.Cells.Grow(beside / ClassicCountryMap.Metres);
        return country.Growth.Standing().Where(thing => within.HasPoint(ClassicCountryMap.Map(new(thing.Place.Origin.X, thing.Place.Origin.Z))))
            .Select(thing => new LandThing(LandThing.OpenLand, thing.Model, thing.Model, [new(thing.Shape, country.Transform * thing.Place)]));
    }

    /// <summary>Everything set up by hand or by a map: the sites, the signs, the ways underground and all that stands in the whole towns.</summary>
    internal static IEnumerable<LandThing> Built(ClassicCountry country, LandTowns towns)
    {
        var sites = Children(country.Sites).SelectMany(Children).Select(node => Thing(Said(node, "source_site"), node));
        var signs = Children(country.Signs).Select(node => Thing("roadside", node));
        var mouths = Children(country).Where(node => node.Name.ToString().StartsWith("WayIn", StringComparison.Ordinal)).Select(node => Thing("way underground", node));
        var town = towns.Whole.SelectMany(row => Children(row.Value).Where(node => node is not Camera3D && !IsFloor(node))
            .SelectMany(node => node is ClassicRoofPresentation ? Children(node) : [node]).Select(node => Thing(row.Key.Name, node)));
        return sites.Concat(signs).Concat(mouths).Concat(town).Where(thing => thing.Pieces.Length != 0);
    }

    private static IEnumerable<Node3D> Children(Node node) => node.GetChildren().OfType<Node3D>();
    private static LandThing Thing(string place, Node3D node) => new(place, node.Name, Said(node, "source_model", "source_art", "authored_model"), [.. Pieces(node)]);
    private static string Said(Node node, params string[] names) => names.Where(name => node.HasMeta(name)).Select(name => node.GetMeta(name).AsString()).FirstOrDefault("");

    private static IEnumerable<LandPiece> Pieces(Node3D root) => root.FindChildren("*", nameof(GeometryInstance3D), true, false).Prepend(root).OfType<GeometryInstance3D>()
        .Where(node => (node.Layers & Seen) != 0 && node.CastShadow != GeometryInstance3D.ShadowCastingSetting.ShadowsOnly && node.IsVisibleInTree()).SelectMany(Shapes);

    // The mesh of a body lies where it was modelled and not where its bones carry it, so bodies are left out.
    private static IEnumerable<LandPiece> Shapes(GeometryInstance3D node) => node switch
    {
        MeshInstance3D { Skin: null, Mesh: { } mesh } => [new(mesh, node.GlobalTransform)],
        MultiMeshInstance3D { Multimesh: { Mesh: { } mesh } many } => Enumerable.Range(0, many.InstanceCount).Select(index => new LandPiece(mesh, node.GlobalTransform * many.GetInstanceTransform(index))),
        _ => [],
    };
}
