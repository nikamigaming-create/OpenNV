using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SceneGraph;
using TacticsScenery = OpenNV.Runtime.Campaigns.Tactics.Scenery.TacticsScenery;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A mission of Fallout Tactics as a solid world, read from the installed game.</summary>
internal sealed partial class TacticsWorld : Node3D, ITacticsSurroundings
{
    /// <summary>The rooms of a bunker have only the light their mission gives them.</summary>
    private static Godot.Environment Rooms(TacticsTriple shade) => NativeHold.Keep(new Godot.Environment
    {
        BackgroundMode = Godot.Environment.BGMode.Color,
        BackgroundColor = Colors.Black,
        AmbientLightSource = Godot.Environment.AmbientSource.Color,
        AmbientLightColor = new(shade.X, shade.Y, shade.Z),
        // Two lamps close together are brighter than a picture can be, and must not turn it white.
        TonemapMode = Godot.Environment.ToneMapper.Filmic,
        TonemapWhite = 3,
        SsaoEnabled = true,
    });

    /// <summary>What comes from above in such rooms. It comes through every ceiling, so it throws no shadow.</summary>
    private static DirectionalLight3D FromAbove(TacticsShine light)
    {
        var strongest = Math.Max(light.Second.X, Math.Max(light.Second.Y, light.Second.Z));
        var colour = strongest > 0 ? new Color(light.Second.X, light.Second.Y, light.Second.Z) / strongest : Colors.White;
        return new()
        {
            Basis = Basis.LookingAt(new(light.Along.X, light.Along.Y, -light.Along.Z), Vector3.Right),
            LightColor = colour with { A = 1 },
            LightEnergy = strongest,
        };
    }

    private readonly ImageTexture[] _sheets;
    private readonly TacticsPaints _paints;
    private readonly TacticsSceneryView _view = new() { Name = "Scenery" };
    private readonly TacticsFittings _fittings = new() { Name = "Fixtures" };
    private readonly TacticsScenery? _scenery;
    // In a land that has its own there is none.
    private readonly Godot.Environment? _air;
    private readonly bool _underSky;
    private readonly Dictionary<int, TacticsDoor> _doors = [];

    public IReadOnlyDictionary<int, TacticsDoor> Doors => _doors;

    /// <summary>What its land is made of, once it is furnished.</summary>
    internal TacticsStuffs? LandStuffs => _view.LandStuffs;

    /// <summary>What can be made away from the main thread: everything but the engine's own objects.</summary>
    internal sealed record Prepared(TacticsMission Mission, bool StandsInLand, bool UnderSky, IReadOnlyList<byte[]> Sheets, TacticsWorldShape Shape, IReadOnlyList<TacticsDoorway> Doorways, TacticsScenery? Scenery);

    /// <param name="table">What the tiles are in three dimensions. Null without the later game, which lends what they are made of: then they stay painted.</param>
    /// <param name="standsInLand">Whether real land lies around it, so that none has to be made up.</param>
    internal static Prepared Prepare(TacticsInstall install, TacticsMission mission, TacticsSceneryTable? table, bool standsInLand = false)
    {
        var seen = mission.Map.Placements.Where(placed => !placed.Traits.HasFlag(TacticsTraits.Invisible)).Select(placed => placed.Tile).Distinct();
        var tiles = seen.AsParallel().ToDictionary(number => number, number => TacticsTile.Read(install.Read(mission.Map.Names[number]), mission.Map.Names[number]));
        var doorways = TacticsDoorway.All(install, mission);
        foreach (var doorway in doorways) tiles[doorway.Tile] = doorway.Panel;
        var sheets = new TacticsSheets();
        var places = sheets.Lay(tiles);
        var ground = new TacticsGround(mission.Map);
        var scenery = table is null ? null : new TacticsScenery(table, mission.Map, ground, TacticsLamp.All(mission).Select(lamp => lamp.Place), tiles, places, install, standsInLand);
        var shape = new TacticsWorldShape(mission.Map, ground, tiles, places, placed => scenery is null || !scenery.Has(placed));
        if (scenery is not null) foreach (var mark in scenery.Masonry.Paint.Marks) shape.Paint(mark);
        return new(mission, standsInLand, ground.UnderSky, sheets.Sheets, shape, doorways.ConvertAll(doorway => doorway with { Picture = places[doorway.Tile] }), scenery);
    }

    internal TacticsWorld(Prepared prepared)
    {
        Name = "TacticsWorld";
        (_scenery, _fittings.Ground) = (prepared.Scenery, Ground);
        AddChild(_view);
        AddChild(_fittings);
        var light = prepared.Mission.Map.Shine;
        _underSky = prepared.UnderSky;
        if (!prepared.StandsInLand)
        {
            _air = _underSky ? ClassicCountrySky.Air() : Rooms(light.First);
            AddChild(new WorldEnvironment { Environment = _air });
            AddChild(_underSky ? ClassicCountrySky.Sun() : FromAbove(light));
        }
        // It is day on open land, so what burns only at night stays out there.
        AddChild(new TacticsLamps(TacticsLamp.All(prepared.Mission).Where(lamp => !(lamp.NightOnly && prepared.UnderSky))));
        _sheets = prepared.Sheets.Select(TacticsSheets.Texture).ToArray();
        _paints = new(_sheets);
        foreach (var (piece, surface) in prepared.Shape.Surfaces)
            AddChild(new MeshInstance3D
            {
                Mesh = Mesh(surface, _paints.Of(piece.Sheet, piece.Look)),
                CastShadow = piece.Look == TacticsLook.WallPaint ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On,
                // The engine knows only the feet of the cards.
                ExtraCullMargin = piece.Look == TacticsLook.Card ? 12 : 0,
            });
        foreach (var doorway in prepared.Doorways)
        {
            var door = new TacticsDoor(doorway, _paints.Of(doorway.Picture.Sheet, TacticsLook.Holed));
            _doors[doorway.Slot] = door;
            AddChild(door);
        }
    }

    /// <summary>What still has to be done with models, in steps that take little time each.</summary>
    /// <param name="fixtures">What stands around in it without moving by itself.</param>
    internal IEnumerable<Action> Furnish(TacticsBodyMaker maker, IEnumerable<TacticsFixture> fixtures) => Build(maker)
        .Concat(fixtures.Select(fixture => (Action)(() => _fittings.Add(maker, fixture))))
        .Concat(_doors.Values.Select(door => (Action)(() => door.Take(maker))));

    private IEnumerable<Action> Build(TacticsBodyMaker maker)
    {
        if (_scenery is null || maker.Assets is not { } assets) yield break;
        void Missing(string what) => maker.StillMissing.Add(what);
        foreach (var step in _view.Steps(_scenery, _sheets, assets, Missing)) yield return step;
        if (_scenery.ModelPaint.Count == 0) yield break;
        yield return () =>
        {
            foreach (var (sheet, look, surface) in _scenery.ModelPaint.Finish(Missing))
                AddChild(new MeshInstance3D
                {
                    Mesh = Mesh(surface, _paints.Of(sheet, look)),
                    CastShadow = look == TacticsLook.WallPaint ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On,
                    ExtraCullMargin = look == TacticsLook.Card ? 12 : 0,
                });
        };
    }

    public void Show(Vector3 from, bool isFromAbove, float? cut)
    {
        _paints.CutAbove(cut + GlobalPosition.Y);
        _view.Show(isFromAbove, cut);
        _fittings.CutAbove(cut);
        ShowSky(!isFromAbove);
    }

    public Vector3 Ground(Vector3 place) => _scenery?.Land.Height(place) is { } height ? place with { Y = height } : place;

    /// <summary>Whoever looks down from above sees nothing beyond the edges of the land and in its chasms. At eye level there is a sky.</summary>
    private void ShowSky(bool shown)
    {
        if (_air is null) return;
        var background = shown && _underSky ? Godot.Environment.BGMode.Sky : Godot.Environment.BGMode.Color;
        if (_air.BackgroundMode == background) return;
        _air.BackgroundColor = Colors.Black;
        _air.BackgroundMode = background;
    }

    internal static ArrayMesh Mesh(TacticsSurface surface, Material material)
    {
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Godot.Mesh.ArrayType.Max);
        arrays[(int)Godot.Mesh.ArrayType.Vertex] = surface.Corners.ToArray();
        arrays[(int)Godot.Mesh.ArrayType.Normal] = surface.Normals.ToArray();
        arrays[(int)Godot.Mesh.ArrayType.TexUV] = surface.Dots.ToArray();
        if (surface.Reach.Count > 0) arrays[(int)Godot.Mesh.ArrayType.TexUV2] = surface.Reach.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        mesh.SurfaceSetMaterial(0, material);
        return mesh;
    }
}
