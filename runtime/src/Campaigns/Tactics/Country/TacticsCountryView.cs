using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Country;

/// <summary>
/// A stretch of the land as one sees it: its hills, what grows on them, and the towns with all that stands in them. While a mission of one of
/// the towns is played, the whole land is moved so that the mission begins where it always does.
/// </summary>
internal sealed partial class TacticsCountryView : Node3D
{
    // The land lies in the middle of the continent: what grows only in the desert, and boards that praise things of the west, stay away.
    private static readonly string[] Foreign = ["cactus", "yucca", "treejosh", "own:ad_"];

    private readonly Dictionary<TacticsTown, TacticsWorld> _towns;
    private readonly Godot.Environment _air = ClassicCountrySky.Air();
    private readonly ClassicCountryLand _land = new();
    private readonly ClassicCountryGrowth _growth = new();
    private readonly List<Node3D> _doors = [];

    internal ClassicCountryLand Land => _land;
    internal ClassicCountryGrowth Growth => _growth;
    /// <summary>What shows of the places that lie under the land.</summary>
    internal IReadOnlyList<Node3D> Doors => _doors;
    /// <summary>What may grow here.</summary>
    internal static IReadOnlyList<ClassicCountryKind> Kinds { get; } = [.. ClassicCountryKind.All.Where(kind => !Foreign.Any(kind.Model.Contains))];

    internal TacticsCountryside Side { get; }

    internal TacticsCountryView(TacticsCountryside side)
    {
        (Name, Side) = ("TacticsCountry", side);
        AddChild(new WorldEnvironment { Environment = _air });
        AddChild(ClassicCountrySky.Sun());
        AddChild(_land);
        AddChild(_growth);
        _towns = side.Towns.ToDictionary(town => town, town => new TacticsWorld(town.Setup.World) { Position = town.Metres });
        foreach (var world in _towns.Values) AddChild(world);
    }

    /// <summary>What still has to be done before it can be seen, in steps.</summary>
    internal IEnumerable<Action> Furnish(TacticsBodyMaker maker, ClassicOwnedWorldAssets assets)
    {
        foreach (var step in Raise(assets)) yield return step;
        foreach (var what in _growth.Missing) maker.StillMissing.Add(what);
        foreach (var (town, world) in _towns)
        {
            foreach (var step in world.Furnish(maker, town.Setup.Mission.Fixtures)) yield return step;
            yield return () => ShowSeam(town, world);
        }
    }

    /// <summary>The land alone, without its towns, in steps.</summary>
    internal IEnumerable<Action> Raise(ClassicOwnedWorldAssets assets)
    {
        yield return () => _land.Configure(Side.Ground, assets);
        yield return () => Plant(assets);
        foreach (var (_, place) in Side.Doors) yield return () => Open(ClassicCountry.WayIn(place, assets));
    }

    private void Plant(ClassicOwnedWorldAssets assets)
    {
        _growth.Configure(Side.Ground, assets, [], Kinds);
        Side.Blocks = _growth.Blocks;
    }

    private void Open(Node3D door)
    {
        AddChild(door);
        _doors.Add(door);
    }

    private void ShowSeam(TacticsTown town, TacticsWorld world)
    {
        if (world.LandStuffs is not { } stuffs) return;
        var field = new Rect2(town.Field.Position - new Vector2(town.Metres.X, town.Metres.Z), town.Field.Size);
        var material = TacticsSurfaces.OfSeam(stuffs, _land, town.Metres, field, TacticsCountryGround.Seam);
        world.AddChild(new MeshInstance3D { Name = "Seam", Mesh = Side.Seams[town].Mesh(material) });
    }

    /// <summary>Moves the land so that a town lies where its mission is played. Without one the land lies as it is counted afield.</summary>
    internal void StandAt(TacticsTown? town)
    {
        Position = -(town?.Metres ?? Vector3.Zero);
        _land.Moved(Position);
    }

    /// <summary>Lets everything grow that can be seen from a place of the land. It is done before anybody looks.</summary>
    internal void Settle(Vector3 from)
    {
        _growth.Look(ClassicCountryTerrain.Map(new(from.X, from.Z)));
        _growth.Finish();
    }

    /// <summary>The land as those know it who are in one of its towns, or on the way when there is none.</summary>
    internal ITacticsSurroundings Around(TacticsTown? town) => new Surroundings(this, town);

    private Vector3 Ground(Vector3 place)
    {
        var ground = new Vector2(place.X, place.Z);
        return Side.Ground.TownAt(ground) is { } town ? _towns[town].Ground(place - town.Metres) + town.Metres : place with { Y = Side.Ground.HeightOn(ground) };
    }

    private void Show(Vector3 from, bool isFromAbove, float? cut)
    {
        var ground = new Vector2(from.X, from.Z);
        ClassicCountrySky.AboveGround(_air, from.Y - Side.Ground.HeightOn(ground));
        _growth.Look(ClassicCountryTerrain.Map(ground));
        foreach (var (town, world) in _towns) world.Show(from - town.Metres, isFromAbove, cut - town.Metres.Y);
    }

    private sealed class Surroundings(TacticsCountryView country, TacticsTown? town) : ITacticsSurroundings
    {
        private readonly Vector3 _beginning = town?.Metres ?? Vector3.Zero;

        public IReadOnlyDictionary<int, TacticsDoor> Doors { get; } = town is null ? new Dictionary<int, TacticsDoor>() : country._towns[town].Doors;

        public Vector3 Ground(Vector3 place) => country.Ground(place + _beginning) - _beginning;

        public void Show(Vector3 from, bool isFromAbove, float? cut) => country.Show(from + _beginning, isFromAbove, cut + _beginning.Y);
    }
}
