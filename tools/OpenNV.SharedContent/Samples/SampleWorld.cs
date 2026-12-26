using Godot;
using OpenNV.Runtime.SharedContent;
using OpenNV.Runtime.Tools.SharedContent;

namespace OpenNV.SharedContent.Samples;

/// <summary>
/// The grid, and a room that no game has: four slabs of floor, a door that opens, a lamp and a way out. Real maps come from
/// the player's own games and cannot be in a fixture.
/// </summary>
internal sealed class SampleWorld : IContentModule
{
    private const string Room = "sample";
    private const int DoorTile = 20100, Outside = 20101;

    public string Name => WorldParts.Module;

    public int Version => new WorldModule().Version;

    public IReadOnlyList<string> Parts(ExportJob job) => [WorldParts.Grid, Room];

    public void Write(ExportJob job, IReadOnlyList<string> parts)
    {
        foreach (var name in parts)
        {
            var part = job.Begin(this, name);
            if (name == WorldParts.Grid) part.Document(name, WorldGrid.Make(), SharedOrigin.Authored);
            else
            {
                using var numbers = part.Arrays($"maps/{Room}", SharedOrigin.Authored);
                part.Document($"maps/{Room}", Map(numbers), SharedOrigin.Authored);
            }
            part.Finish();
        }
    }

    private static WorldMap Map(SharedArrays numbers)
    {
        SharedPiece[] pieces = [Sheet(numbers, new(2, 0, 0), new(0, 0, 2)), Sheet(numbers, new(1, 0, 0), new(0, -2, 0))];
        Transform3D[] places =
        [
            new(Basis.Identity, new(-1, 0, -1)), new(Basis.Identity, new(1, 0, -1)), new(Basis.Identity, new(-1, 0, 1)), new(Basis.Identity, new(1, 0, 1)),
            new(Basis.Identity, new(0, 1, 0)), new(new Basis(Vector3.Up, Mathf.Pi / 2), new(-.5f, 1, -.5f)), Transform3D.Identity,
        ];
        const int slabs = 0, closed = 4, open = 5, here = 6;
        SharedSurface[] surfaces = [Plain("slab", new(.4f, .38f, .35f)), Plain("door", new(.3f, .2f, .12f))];
        SharedLayer[][] shapes = [[new(0, slabs, 0, Count: 4)], [new(1, closed, 1)], [new(1, open, 1)]];
        var scene = new SharedScene([], surfaces, pieces, shapes, numbers.Add<float>([.. places.SelectMany(place => place.Row())], SharedNumbers.PlaceLength),
            numbers.Add<float>([], SharedNumbers.ToneLength));

        var map = SharedIdentity.Map(Fixture.Game, Room);
        var door = SharedIdentity.Placed(Fixture.Game, Room, 0, serial: 1);
        var at = WorldGrid.Make().Tiles.Single(row => row.Number == DoorTile).At;
        var bare = numbers.Add<ushort>([.. Enumerable.Repeat(ushort.MaxValue, 100 * 100)]);
        var floor = new WorldFloor(0, "Sample", Outdoors: false, new(numbers.Add<int>([DoorTile, Outside]), numbers.Add<int>([DoorTile]), bare, bare, []),
            [new(door, "door", Prototype: 0, "sample", DoorTile, at, Rotation: 0, Hidden: false, Solid: true, Wide: false, ShotsPass: false)], [],
            [new("Floor", 0, here), new("Door", 1, here, door)], [new(door, Open: false, Locked: false, Frame: 0, Frames: 2, FreeFrom: 1, FramesPerSecond: 10, [[1], [2]])],
            [new("edge", Outside), new("ladder", DoorTile, new(0, Outside, 3, map))], [],
            [new("lamp", [0, 2, 0], [0, 0, 0, 1], [1, .8f, .5f], Energy: 1, Shadows: false, Range: 6, Fade: 1)], new(StringComparer.Ordinal) { ["ambient"] = [.1f, .1f, .1f] });
        return new(map, "maps/sample.map", "A sample", new(0, Outside, 0), [floor], scene);
    }

    /// <summary>A flat sheet around its own middle, seen from the side that turns clockwise from right to down.</summary>
    private static SharedPiece Sheet(SharedArrays numbers, Vector3 right, Vector3 down)
    {
        Vector3[] corners = [(-right - down) / 2, (right - down) / 2, (right + down) / 2, (down - right) / 2];
        return new(numbers.Add<float>([.. corners.SelectMany(corner => corner.Row())], 3), numbers.Add<ushort>([0, 1, 2, 0, 2, 3]),
            corners.Aggregate((low, corner) => low.Min(corner)).Row(), corners.Aggregate((high, corner) => high.Max(corner)).Row(), Uvs: numbers.Add<float>([0, 0, 1, 0, 1, 1, 0, 1], 2));
    }

    private static SharedSurface Plain(string name, Color tint) =>
        new(SharedSurfaceKinds.Plain, "both", "solid", Unlit: false, new(StringComparer.Ordinal) { ["scale"] = Vector3.One.Row() }, name, Tint: tint.Row(), Roughness: 1, Metallic: 0);
}
