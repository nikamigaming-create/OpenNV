using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Shows the scenery of a mission: its land and walls at once, and its things one kind after the other.</summary>
internal sealed partial class TacticsSceneryView : Node3D
{
    // How much earth hangs over a cellar, in metres: the roots of what grows above stay in it.
    private const float Soil = .4f;

    private readonly List<ShaderMaterial> _surfaces = [];
    private readonly TacticsCrowds _crowds = new() { Name = "Things" };
    private readonly Node3D _ceiling = new() { Name = "Ceiling" };
    private float? _cut;
    private float _raised;

    /// <summary>What the land is made of, once it is shown.</summary>
    internal TacticsStuffs? LandStuffs { get; private set; }

    public TacticsSceneryView()
    {
        // A painted mission never asks for model steps. Its view must own these nodes as well.
        AddChild(_crowds);
        AddChild(_ceiling);
    }

    /// <summary>What has to be done on the main thread, in steps.</summary>
    /// <param name="sheets">The painted pictures, which guide the colours of the walls.</param>
    internal IEnumerable<Action> Steps(TacticsScenery scenery, IReadOnlyList<ImageTexture> sheets, ClassicOwnedWorldAssets assets, Action<string> missing)
    {
        foreach (var what in scenery.Missing) missing(what);
        yield return () => ShowLand(scenery, assets);
        yield return () => ShowWalls(scenery, sheets, assets);
        foreach (var model in scenery.Carvings) yield return () => ShowCarved(model);
        _crowds.Receiver = scenery.ModelPaint;
        foreach (var step in _crowds.Steps(scenery.Standing.Things, assets, missing)) yield return step;
        if (scenery.Ceiling is not { } ceiling) yield break;
        var lamp = scenery.Table.Rows.Rooms.Lamp;
        var row = new TacticsThingRow([], [lamp], Hangs: true);
        var lamps = new TacticsCrowds();
        _ceiling.AddChild(lamps);
        foreach (var step in lamps.Steps(ceiling.Lamps.ConvertAll(place => new TacticsStandingThing(lamp, row, place, Vector3.One, false, 0, 1)), assets, missing)) yield return step;
    }

    /// <summary>Shows it to somebody who looks from above and may cut it off at a height, or to somebody who stands in it.</summary>
    /// <param name="height">In the mission's own metres.</param>
    internal void Show(bool isFromAbove, float? height)
    {
        _ceiling.Visible = !isFromAbove;
        var raised = GlobalPosition.Y;
        if (height == _cut && raised == _raised) return;
        (_cut, _raised) = (height, raised);
        foreach (var surface in _surfaces) TacticsSurfaces.CutAbove(surface, height + raised);
        _crowds.CutAbove(height);
    }

    private void ShowCarved(TacticsCarvedObject item)
    {
        var page = item.Page;
        using var image = Image.CreateFromData(page.Width, page.Height, false, Image.Format.Rgba8, page.Rgba);
        image.GenerateMipmaps();
        var skin = TacticsSurfaces.OfCarving(NativeHold.Keep(ImageTexture.CreateFromImage(image)));
        _surfaces.Add(skin);
        var crowd = NativeHold.Keep(new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
            Mesh = item.Fabric.Mesh(skin),
            InstanceCount = item.Places.Count,
        });
        for (var i = 0; i < item.Places.Count; i++) crowd.SetInstanceTransform(i, item.Places[i].Pose);
        AddChild(new MultiMeshInstance3D { Multimesh = crowd });
    }

    private void ShowLand(TacticsScenery scenery, ClassicOwnedWorldAssets assets)
    {
        if (scenery.Land.Stuffs.Count == 0) return;
        LandStuffs = StuffsOf(scenery, scenery.Land.Stuffs, assets);
        var material = TacticsSurfaces.OfLand(LandStuffs);
        _surfaces.Add(material);
        var ceiling = scenery.Land.HasCellars ? TacticsSurfaces.OfLand(LandStuffs, ceiling: true) : null;
        if (ceiling is not null) _surfaces.Add(ceiling);
        foreach (var piece in scenery.Land.Fabrics)
        {
            var mesh = piece.Mesh(material);
            AddChild(new MeshInstance3D { Mesh = mesh });
            if (ceiling is not null)
                AddChild(new MeshInstance3D { Mesh = mesh, MaterialOverride = ceiling, Position = Vector3.Down * Soil, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        }
        // Far hills throw no shadow anybody would miss.
        if (scenery.Beyond is { } beyond) AddChild(new MeshInstance3D { Mesh = beyond.Fabric.Mesh(material), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    private void ShowWalls(TacticsScenery scenery, IReadOnlyList<ImageTexture> sheets, ClassicOwnedWorldAssets assets)
    {
        if (scenery.Power.Parts.Count > 0)
        {
            var light = TacticsSurfaces.OfPower();
            _surfaces.Add(light);
            foreach (var part in scenery.Power.Parts.Values)
                AddChild(new MeshInstance3D { Mesh = part.Mesh(light), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        }
        if (scenery.Stuffs.Count == 0) return;
        var stuffs = StuffsOf(scenery, scenery.Stuffs, assets);
        var materials = sheets.Select(sheet => TacticsSurfaces.OfSolids(stuffs, sheet)).ToArray();
        _surfaces.AddRange(materials);
        foreach (var (piece, fabric) in scenery.Masonry.Fabrics)
            if (!fabric.IsEmpty) AddChild(new MeshInstance3D { Mesh = fabric.Mesh(materials[piece.Sheet]) });
        if (scenery.Ceiling is { Fabric.IsEmpty: false } ceiling) _ceiling.AddChild(new MeshInstance3D { Mesh = ceiling.Fabric.Mesh(materials[0]), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    private static TacticsStuffs StuffsOf(TacticsScenery scenery, IEnumerable<string> names, ClassicOwnedWorldAssets assets) =>
        new([.. names.Select(name => scenery.Table.Rows.Stuffs[name])], assets);
}
