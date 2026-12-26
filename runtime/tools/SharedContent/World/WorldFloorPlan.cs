using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>What the original's map says about one floor: what is where, what it does and where it leads.</summary>
internal sealed class WorldFloorPlan
{
    private const uint HiddenFlag = 0x1, FreeFlag = 0x10, WideFlag = 0x800, ShotsPassFlag = 0x80000000;
    private const int LockedDoor = 0x02000000;
    private const int Item = 0, Critter = 1, Scenery = 2, Wall = 3;
    private const uint SquareMask = 0xfff, Bare = 1;
    private const int RoofShift = 16;

    private readonly WorldMaking _making;
    private readonly ClassicMapCatalog _catalog;
    private readonly ClassicMapLevel _level;
    private readonly int _floor;
    private readonly ClassicGroundRelief _relief;
    private readonly Fallout1NativeMapObject[] _objects;
    private readonly Dictionary<uint, string> _scripts;

    internal WorldFloorPlan(WorldMaking making, ClassicMapCatalog catalog, ClassicMapLevel level, int floor, ClassicGroundRelief relief)
    {
        (_making, _catalog, _level, _floor, _relief) = (making, catalog, level, floor, relief);
        _objects = [.. level.Objects.TopLevelObjects.Where(row => row.Elevation == floor && row.Tile is >= 0 and < ClassicHexGrid.Count)];
        _scripts = level.BoundScripts.GroupBy(row => row.ScriptId)
            .ToDictionary(group => group.Key, group => WorldMapMaker.ScriptName(catalog, group.First().ScriptProgramIndex));
    }

    internal static bool IsCritter(Fallout1NativeMapObject row) => row.Prototype.ObjectType == Critter;

    private string Identity(Fallout1NativeMapObject row) => SharedIdentity.Placed(_making.Game, _level.Path, _floor, row.Serial);

    private float[] At(Fallout1NativeMapObject row)
    {
        var (x, z) = ClassicMapProjection.World(ClassicMapProjection.HexScreen(0).X + row.PixelX, ClassicMapProjection.HexScreen(0).Y + row.PixelY);
        return _relief.Foot(Fo1HexMath.Center(row.Tile) + new Vector3((float)x, 0, (float)z)).Row();
    }

    internal WorldGround Ground(ClassicMapNavigation ways, SharedArrays numbers)
    {
        var squares = _level.Map.Elevations[_floor];
        var pictures = Fallout1NativeLists.Read(_catalog.Read("art/tiles/tiles.lst", out _));
        List<uint> used = [];
        SharedArray Numbered(int shift) => numbers.Add<ushort>([.. squares.Select(square => Number(square >> shift & SquareMask))]);
        ushort Number(uint picture)
        {
            if (picture == Bare || picture >= pictures.Count) return ushort.MaxValue;
            if (!used.Contains(picture)) used.Add(picture);
            return (ushort)used.IndexOf(picture);
        }
        var (floor, roof) = (Numbered(0), Numbered(RoofShift));
        return new(numbers.Add<int>([.. ways.Walkable.Order()]), numbers.Add<int>([.. ways.Blocked.Order()]), floor, roof,
            [.. used.Select(picture => pictures[(int)picture]).Select(name => new WorldSquare(name, _making.Assets.GroundBinding(name)?.Wild ?? false))]);
    }

    internal WorldThing[] Things() => [.. _objects.Where(row => !IsCritter(row)).Select(row =>
    {
        var item = row.Prototype.ObjectType == Item;
        return new WorldThing(Identity(row), Kind(row.Prototype), row.Pid, Picture(row), row.Tile, At(row), row.Rotation, (row.Flags & HiddenFlag) != 0,
            row.Prototype.ObjectType is Scenery or Wall && (row.Flags & (FreeFlag | HiddenFlag)) == 0, (row.Flags & WideFlag) != 0, (row.Flags & ShotsPassFlag) != 0,
            item ? SharedIdentity.Item(_making.Game, row.Pid) : null, item ? row.Quantity : null, _scripts.GetValueOrDefault(row.ScriptId), Holds(row));
    })];

    private static string Kind(Fallout1NativePrototypeDetail prototype) => (prototype.ObjectType, prototype.Subtype) switch
    {
        (Item, 1) => "container",
        (Item, _) => "item",
        (Scenery, 0) => "door",
        (Scenery, 1) => "stairs",
        (Scenery, 2) => "elevator",
        (Scenery, 3) => "ladder up",
        (Scenery, 4) => "ladder down",
        (Scenery, _) => "scenery",
        (Wall, _) => "wall",
        _ => "marker",
    };

    private string Picture(Fallout1NativeMapObject row) => Path.GetFileNameWithoutExtension(Fallout1NativePrototypeReader.ResolveArt(_catalog, row.Fid).Replace('\\', '/')).ToLowerInvariant();

    private WorldContent[]? Holds(Fallout1NativeMapObject row) => row.Inventory.Count == 0 ? null
        : [.. row.Inventory.Select(held => new WorldContent(SharedIdentity.Item(_making.Game, held.Pid), held.Quantity, Holds(held)))];

    internal WorldDweller[] Dwellers() => [.. _objects.Where(IsCritter).Select(row =>
        new WorldDweller(Identity(row), row.Tile, At(row), row.Rotation, (row.Flags & HiddenFlag) != 0, _scripts.GetValueOrDefault(row.ScriptId)))];

    internal IEnumerable<(string Thing, Fallout1NativeMapObject Row, WorldDoor Door)> Doors => _objects.Where(ClassicDoorWorld.IsDoor).Select(row =>
    {
        var door = ClassicDoorWorld.ReadDefinition(_catalog, _level, row);
        return (Identity(row), row, new WorldDoor(Identity(row), row.Frame != 0, (row.InstanceValues[0] & LockedDoor) != 0, row.Frame, door.Frames, door.ActionFrame, door.Fps));
    });

    internal WorldWay[] Ways(SharedPart part) => [.. Edges(), .. Passages(part), .. Elevators()];

    private IEnumerable<WorldWay> Edges() => _objects.Where(row => Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype) && (row.Flags & HiddenFlag) == 0).Select(row =>
        new WorldWay("edge", row.Tile, row.InstanceValues[0] is ClassicMapCatalog.WorldExitIndex or ClassicMapCatalog.TownExitIndex ? null
            : new(row.InstanceValues[2], row.InstanceValues[1], row.InstanceValues[3], SharedIdentity.Map(_making.Game, _catalog.ResolveMap(row.InstanceValues[0]))), Identity(row)));

    private IEnumerable<WorldWay> Passages(SharedPart part)
    {
        foreach (var row in _objects.Where(ClassicPassages.Is))
        {
            var kind = row.Prototype.Subtype == 1 ? "stairs" : "ladder";
            if (ClassicPassages.Through(_catalog, _level, row) is { } exit)
                yield return new(kind, row.Tile, new(exit.Elevation, exit.Tile, exit.Rotation, SharedIdentity.Map(_making.Game, exit.MapPath)), Identity(row));
            else if (!_scripts.ContainsKey(row.ScriptId))
                part.Unsupported(Identity(row), $"The {kind} lead nowhere in the original and no program answers for them.");
        }
    }

    // Each stop comes from the map it is on, so this floor depends on all maps of its lines.
    private IEnumerable<WorldWay> Elevators()
    {
        var here = _making.Stops.Value.Where(stop => stop.Map == _level.Path && stop.Elevation == _floor).ToArray();
        foreach (var other in _making.Stops.Value.Where(stop => here.Any(own => own.Type == stop.Type)).Select(stop => stop.Map).Distinct()) _catalog.Read(other, out _);
        return here.Select(stop => new WorldWay("elevator", stop.Tile, new(_floor, stop.Arrival, 0), Line: stop.Type, Stop: stop.Floor));
    }

    internal WorldTrigger[] Triggers()
    {
        var source = _catalog.Read(_level.Path, out _);
        return [.. _level.Map.LiveScripts.Where(slot => slot.ListType == 1).Select(slot => ClassicSpatialTriggers.Decode(slot, source)).Where(site => site.Elevation == _floor)
            .Select(site => new WorldTrigger(site.Tile, site.Radius, WorldMapMaker.ScriptName(_catalog, site.Slot.ScriptProgramIndex)))];
    }
}
