using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent.People;

/// <summary>
/// Everybody on one map, looked at in the order in which the running game makes their bodies. That order counts: on one floor
/// two members of the crowd who would come out alike are given different faces, and the later one is the one who changes.
/// </summary>
internal sealed class PlacedPeopleWriter
{
    private const int Critter = 1;
    private const uint HiddenFlag = 1, LeftHand = 0x01000000, RightHand = 0x02000000, Worn = 0x04000000;

    private readonly ExportJob _job;
    private readonly SharedPart _part;
    private readonly ClassicMapCatalog _catalog;
    private readonly ClassicArtCache _art;
    private readonly PeopleStage _stage;
    private readonly ClassicCreatureRecipe _creatures;
    private readonly Dictionary<int, HashSet<uint>> _facesOfFloor = [];

    internal PlacedPeopleWriter(ExportJob job, SharedPart part)
    {
        (_job, _part) = (job, part);
        _catalog = job.OpenGame(part);
        _art = new(path => _catalog.Read(path, out _));
        _stage = new(job, part);
        _creatures = ClassicCreatureRecipe.Read(part.ReadRepository(job.Repository, "runtime/" + ClassicCreatureRecipe.Path));
    }

    internal PlacedPeople Write(string map)
    {
        var level = _catalog.Load(map);
        // Whoever is hidden gets a body only when a script shows them, after all the others.
        var actors = level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == Critter).OrderBy(IsHidden)
            .Select(placed => Describe(level, placed)).OrderBy(actor => actor.Serial);
        return new(SharedIdentity.Map(_job.Game, map), [.. actors]);
    }

    private static bool IsHidden(Fallout1NativeMapObject placed) => (placed.Flags & HiddenFlag) != 0;

    private PlacedActor Describe(ClassicMapLevel level, Fallout1NativeMapObject placed)
    {
        var id = SharedIdentity.Placed(_job.Game, level.Path, placed.Elevation, placed.Serial);
        var who = _catalog.People.Who(level, placed);
        var (path, _) = _art.Critter(placed.Fid, placed.Frame);
        var picture = Path.GetFileNameWithoutExtension(path).ToLowerInvariant();
        var voice = ClassicVoices.For(_job.Game, who);
        var isCreature = _creatures.Binding(picture) is not null;
        // A picture can be shared by creatures and people with an authored
        // face. Let ClassicDressing evaluate its KnownOnly rule for the latter.
        // If no human binding applies, the creature still owns this picture.
        var dressed = isCreature && who.Person?.Face is null ? null : Dress(id, path, placed, who);
        return new(id, placed.Elevation, placed.Serial, placed.ObjectId, placed.Tile, placed.Rotation, Position(placed), Turn(placed.Rotation),
            SharedIdentity.Critter(_job.Game, placed.Pid), picture[..^2], who.Kind, who.Female, who.Old, who.Key, new(voice.Id, voice.Pitch, voice.Seed), IsHidden(placed),
            [.. placed.Inventory.Select(Carried)],
            who.Person?.Identity,
            isCreature && dressed is null ? SharedIdentity.Creature(_job.Game, picture[..^2]) : null,
            dressed is null || dressed.Person is not null ? null : _stage.Writer.Human(dressed),
            dressed is null ? null : Stance(dressed, id),
            _catalog.People.Script(level, placed) is { } script ? SharedIdentity.Talk(_job.Game, script.ToLowerInvariant()) : null,
            _catalog.People.Name(level, placed));
    }

    private ClassicDressed? Dress(string id, string path, Fallout1NativeMapObject placed, ClassicIdentity who)
    {
        if (!_facesOfFloor.TryGetValue(placed.Elevation, out var taken)) _facesOfFloor[placed.Elevation] = taken = [];
        var dressed = _stage.Dressing.Dress(path, placed: placed, taken: taken, who: who);
        if (dressed is null) _part.Unsupported(id, $"There is no 3D body for {Path.GetFileName(path)}; the game shapes one from its pictures.");
        else if (!dressed.Appearance.CanConstruct) _part.Unsupported(id, string.Join("; ", dressed.Appearance.Blockers));
        return dressed;
    }

    private HumanStance Stance(ClassicDressed dressed, string id) => new(dressed.Scale, dressed.Shoulders, dressed.Waist, dressed.Rest,
        dressed.Held is { } held ? SharedIdentity.Item(_job.Game, held.Pid) : null, dressed.Binding.Idle, Station(dressed.Binding.Station, id), dressed.Binding.Build);

    private PropPiece[]? Station(string? station, string id) => station switch
    {
        null => null,
        _ when OurModels.IsOurs(station) || ClassicPropPiece.IsLaidOut(station) => _stage.Pieces.Read(station, id),
        // The rooms of a vault bring some of their seats with them.
        _ => [new([0, 0, 0], [0, 0, 0, 1], 1, _part.Model($"architecture/{station}"))],
    };

    private CarriedItem Carried(Fallout1NativeMapObject item) => new(SharedIdentity.Item(_job.Game, item.Pid), item.Quantity,
        (item.Flags & Worn) != 0, (item.Flags & (LeftHand | RightHand)) != 0);

    private static float[] Position(Fallout1NativeMapObject placed)
    {
        if (placed.Tile < 0) return [];
        var beside = ClassicMapProjection.World(4816 + placed.PixelX, 11 + placed.PixelY);
        var center = Fo1HexMath.Center(placed.Tile);
        return [center.X + (float)beside.X, 0, center.Z + (float)beside.Z];
    }

    private static float[] Turn(int rotation)
    {
        const int anyTile = 20100;
        var facing = Fo1HexMath.Center(Fo1HexMath.TileInDirection(anyTile, rotation)) - Fo1HexMath.Center(anyTile);
        var turn = new Quaternion(Vector3.Forward, facing.Normalized());
        return [turn.X, turn.Y, turn.Z, turn.W];
    }
}
