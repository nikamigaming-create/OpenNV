using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Keep each MAP roof connected for overhead cutaways. Physical roofs
/// still cover the first person and tracked cameras while the plan is open.</summary>
internal sealed partial class ClassicRoofPresentation : Node3D
{
    private readonly Dictionary<int, Node3D> _byTile = [];
    private readonly List<Node3D> _buildings = [];
    private readonly List<Action<IReadOnlyList<(Vector2 From, Vector2 To, float Height)>, ClassicCanvasCover>> _raise = [];
    private Node3D? _cutaway;
    private bool _enabled = true;

    internal void Build(uint[] tiles, IReadOnlyList<string> names, ClassicArtCache art,
        ClassicBlockoutPolicy policy, ClassicOwnedWorldAssets? assets, bool[] covered, ClassicFinishedHall? hall = null, string? campaign = null)
    {
        Name = "ClassicSourceRoofs";
        int Art(int index) => (int)((tiles[index] >> 16) & 0xfff);
        string PathFor(int id) => id < names.Count ? "art/tiles/" + names[id] :
            throw new InvalidDataException("Source roof art index exceeds tiles.lst.");
        if (tiles.Length != Fo1HexMath.FloorWidth * Fo1HexMath.FloorHeight || covered.Length != tiles.Length)
            throw new InvalidDataException("Roof and floor dimensions differ.");
        // A transparent tile carries no shell. It cannot connect two buildings
        // or switch the interior lighting in an open courtyard.
        var valid = Enumerable.Range(0, tiles.Length).Select(Art).Where(id => id != 1).Distinct()
            .Where(id => art.Frame(PathFor(id)).Frame.PaletteIndexes.Any(color => color != 0)).ToHashSet();
        var remaining = Enumerable.Range(0, tiles.Length).Where(index => valid.Contains(Art(index))).ToHashSet();
        var landmarks = ClassicLandmark.Of(tiles, names, campaign);
        var finishes = assets is null ? null : new ClassicFinishes(assets, assets.Recipe.RoofFinishes);
        var originals = new Dictionary<int, ArrayMesh>();
        var dwellers = 0;
        var rooftops = assets is null ? null : ClassicRooftops.For(assets);
        while (remaining.Count > 0)
        {
            var group = new List<int>();
            var queue = new Queue<int>();
            var seed = remaining.First();
            var landmark = landmarks.GetValueOrDefault(seed);
            remaining.Remove(seed);
            queue.Enqueue(seed);
            if (landmark is not null)
                foreach (var (tile, owner) in landmarks)
                    if (owner == landmark && remaining.Remove(tile)) queue.Enqueue(tile);
            while (queue.TryDequeue(out var index))
            {
                group.Add(index);
                if (landmark is not null) continue;
                foreach (var next in new[] { index - 100, index + 100, index % 100 == 0 ? -1 : index - 1, index % 100 == 99 ? -1 : index + 1 })
                    if (!landmarks.ContainsKey(next) && remaining.Remove(next)) queue.Enqueue(next);
            }
            var building = new Node3D { Name = $"Roof_{seed}" };
            AddChild(building);
            _buildings.Add(building);
            foreach (var index in group) _byTile.Add(index, building);
            if (assets is not null && landmark is not null)
                building.AddChild(landmark.Raise(assets, ClassicWorldPreview.ModelLayer));
            else if (assets is not null)
            {
                var masked = hall is not null && group.Any(hall.Holds) && hall.Covers(PathFor(Art(group[0])));
                IReadOnlyList<int> under = masked ? [.. hall!.Squares] : group;
                string Cover(int index) => PathFor(Art(masked ? group[0] : index));
                var ceiling = assets.Recipe.RoofLining ?? throw new InvalidDataException("Missing town roof lining.");
                _raise.Add((walls, canopy) =>
                {
                    if (ClassicRoofSurface.Build(under, walls, policy.RoofSoffit, Cover, art, finishes!, assets.Material(ceiling), policy.WallCutawayRadius, canopy) is not var (shell, place, carried)) return;
                    var roof = new MeshInstance3D { Name = "RoofShell", Mesh = shell, Position = place, Layers = ClassicWorldPreview.ModelLayer | ClassicWorldPreview.CaveCeilingLayer };
                    roof.SetMeta("roof_level", place.Y);
                    roof.SetMeta("roof_walls", carried);
                    building.AddChild(roof);
                    foreach (var (shape, places) in rooftops!.Furnish(group, place.Y + ClassicRoofSurface.Thickness, index => PathFor(Art(index)), ref dwellers)) building.AddChild(ClassicRooftops.Stand(shape, places));
                });
            }
            foreach (var pieces in group.GroupBy(Art))
            {
                var path = PathFor(pieces.Key);
                var indices = pieces.ToArray();
                var texture = art.Floor(path, policy.FloorTexturePixels, false);
                if (!originals.TryGetValue(pieces.Key, out var source))
                {
                    source = ClassicHexBlockout.FloorPatch(NativeHold.Keep(new StandardMaterial3D
                    {
                        AlbedoTexture = texture,
                        Transparency = BaseMaterial3D.TransparencyEnum.AlphaScissor,
                        CullMode = BaseMaterial3D.CullModeEnum.Disabled,
                        ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                        TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest,
                    }));
                    originals.Add(pieces.Key, source);
                }
                Add(source, "SourceRoofArt", policy.RoofHeight, assets is null ? ClassicWorldPreview.SharedLayer : ClassicWorldPreview.SpriteLayer);
                if (assets is null) continue;
                foreach (var index in indices) covered[index] = true;

                void Add(Mesh mesh, string name, float height, uint layers)
                {
                    var instances = NativeHold.Keep(new MultiMesh
                    {
                        TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
                        Mesh = mesh,
                        InstanceCount = indices.Length
                    });
                    for (var i = 0; i < indices.Length; i++)
                        instances.SetInstanceTransform(i, new Transform3D(Basis.Identity,
                            Fo1HexMath.FloorPatchCenter(indices[i]) + Vector3.Up * height));
                    var roof = new MultiMeshInstance3D { Name = $"{name}_{pieces.Key}", Multimesh = instances, Layers = layers };
                    roof.SetMeta("source_art", path);
                    building.AddChild(roof);
                }
            }
        }
    }

    /// <summary>A roof lies on the walls that carry it, however high they were built.</summary>
    internal ClassicCanvasCover Settle(IReadOnlyList<(Vector2 From, Vector2 To, float Height)> walls)
    {
        var canopy = new ClassicCanvasCover();
        foreach (var raise in _raise) raise(walls, canopy);
        _raise.Clear();
        return canopy;
    }

    internal static void SetOverhead(Node3D building, bool draw)
    {
        foreach (var panel in building.GetChildren().OfType<GeometryInstance3D>())
        {
            if ((panel.Layers & ClassicWorldPreview.CaveCeilingLayer) != 0)
                panel.Layers = ClassicWorldPreview.CaveCeilingLayer | (draw ? ClassicWorldPreview.ModelLayer : 0u);
            else panel.Visible = draw;
        }
    }

    internal void Reveal(Vector3? position)
    {
        var hex = position is { } place ? Fo1HexMath.NearestTile(place) : -1;
        var next = hex < 0 ? null : _byTile.GetValueOrDefault(ClassicHexGrid.FloorIndex(hex));
        if (_cutaway == next) return;
        if (_cutaway is not null) SetOverhead(_cutaway, _enabled);
        _cutaway = next;
        if (_cutaway is not null) SetOverhead(_cutaway, false);
    }

    internal void Toggle()
    {
        _enabled = !_enabled;
        foreach (var building in _buildings) SetOverhead(building, _enabled && building != _cutaway);
    }
}
