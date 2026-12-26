using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A mission of Fallout Tactics as a solid world, read from the installed game.</summary>
internal sealed partial class TacticsWorld : Node3D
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

    private readonly TacticsPaints _paints;
    private readonly Godot.Environment _air;
    private readonly bool _underSky;
    private readonly Dictionary<int, TacticsDoor> _doors = [];

    /// <summary>The doors by the numbers of their entities.</summary>
    internal IReadOnlyDictionary<int, TacticsDoor> Doors => _doors;

    /// <summary>What can be made away from the main thread: everything but the engine's own objects.</summary>
    internal sealed record Prepared(TacticsMission Mission, bool UnderSky, IReadOnlyList<byte[]> Sheets, TacticsWorldShape Shape, IReadOnlyList<TacticsDoorway> Doorways);

    internal static Prepared Prepare(TacticsInstall install, TacticsMission mission)
    {
        var seen = mission.Map.Placements.Where(placed => !placed.Traits.HasFlag(TacticsTraits.Invisible)).Select(placed => placed.Tile).Distinct();
        var tiles = seen.AsParallel().ToDictionary(number => number, number => TacticsTile.Read(install.Read(mission.Map.Names[number]), mission.Map.Names[number]));
        var doorways = TacticsDoorway.All(install, mission);
        foreach (var doorway in doorways) tiles[doorway.Tile] = doorway.Panel;
        var sheets = new TacticsSheets();
        var places = sheets.Lay(tiles);
        var ground = new TacticsGround(mission.Map);
        return new(mission, ground.UnderSky, sheets.Sheets, new(mission.Map, ground, tiles, places), doorways.ConvertAll(doorway => doorway with { Picture = places[doorway.Tile] }));
    }

    internal TacticsWorld(Prepared prepared)
    {
        Name = "TacticsWorld";
        var light = prepared.Mission.Map.Shine;
        _underSky = prepared.UnderSky;
        _air = _underSky ? ClassicCountrySky.Air() : Rooms(light.First);
        AddChild(new WorldEnvironment { Environment = _air });
        AddChild(prepared.UnderSky ? ClassicCountrySky.Sun() : FromAbove(light));
        // It is day on open land, so what burns only at night stays out there.
        AddChild(new TacticsLamps(TacticsLamp.All(prepared.Mission).Where(lamp => !(lamp.NightOnly && prepared.UnderSky))));
        _paints = new(prepared.Sheets.Select(TacticsSheets.Texture));
        foreach (var (piece, surface) in prepared.Shape.Surfaces)
            AddChild(new MeshInstance3D
            {
                Mesh = Mesh(surface, _paints.Of(piece.Sheet, piece.Look)),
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

    /// <summary>Whoever looks down from above sees nothing beyond the edges of the land and in its chasms. At eye level there is a sky.</summary>
    internal void ShowSky(bool shown)
    {
        var background = shown && _underSky ? Godot.Environment.BGMode.Sky : Godot.Environment.BGMode.Color;
        if (_air.BackgroundMode == background) return;
        _air.BackgroundColor = Colors.Black;
        _air.BackgroundMode = background;
    }

    /// <summary>Leaves out everything above a height, so that one can look into a house from above. Null shows all of it.</summary>
    internal void CutAbove(float? height) => _paints.CutAbove(height);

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
