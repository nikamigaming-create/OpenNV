using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Raises the whole towns of the land where the survey comes to them, the way the game does for a traveller, so that their
/// real walls and things are looked at and not only the light form that stands for them from afar.
/// </summary>
internal sealed class LandTowns(Node3D scene, ClassicCountry country, ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets)
{
    // As many as the game keeps. A town lies in up to four squares and is met again a row later.
    private const int Most = 3;
    // Long enough for any light form to dissolve or to come back altogether.
    private const float Settled = 10;

    private readonly Dictionary<ClassicCountryPlace, ClassicWorldPreview> _whole = [];
    private readonly HashSet<ClassicCountryPlace> _unfit = [];

    internal IReadOnlyDictionary<ClassicCountryPlace, ClassicWorldPreview> Whole => _whole;

    /// <summary>Has every town that reaches into a square stand there whole, on the land as it lies in the scene now.</summary>
    internal async Task Raise(LandSquare square)
    {
        var wanted = country.Map.Places.Where(place => !place.Under && !place.AtSea && !_unfit.Contains(place) && (square.Meets(place) || square.NearRoads(place))).ToArray();
        var missing = wanted.Where(place => !_whole.ContainsKey(place)).ToArray();
        var spare = _whole.Keys.Except(wanted).OrderByDescending(place => place.At.DistanceTo(square.Middle)).ToArray();
        foreach (var place in spare.Take(_whole.Count + missing.Length - Most)) Drop(place);
        foreach (var place in missing) await Build(place);
        foreach (var (place, town) in _whole)
        {
            var ground = ClassicCountryMap.Ground(place.At);
            town.Position = country.Position + new Vector3(ground.X, place.Level + .03f, ground.Y) - ClassicCountry.Middle;
            town.Wear(country, country.Position);
        }
        country.FarTowns.Advance(Settled, _whole.ContainsKey);
    }

    // Is this particular blocked hex accounted for by one movable source
    // object? Retain all the other objects, walls, closed backs and floor rules.
    internal LandRoads.Gate? Occupant(ClassicWorldPreview town, int tile)
    {
        var place = _whole.First(pair => ReferenceEquals(pair.Value, town)).Key;
        var level = catalog.Load(place.Ways[0].MapPath);
        if (level.Map.Name != town.MapName) return null;
        var elevation = town.MapElevation;
        foreach (var row in level.Objects.TopLevelObjects)
        {
            if (row.Elevation != elevation || row.Tile != tile || (row.Flags & 0x11) != 0 || (row.Flags & 0x800) != 0) continue;
            var actor = row.Prototype.ObjectType == 1;
            if (!actor && !ClassicDoorWorld.IsDoor(row)) continue;
            var rest = new ClassicMapNavigation(level.Map, level.Objects, elevation, other => other.Serial == row.Serial ? false : null);
            if (rest.Walkable.Contains(tile))
                return new(level.Path, elevation, tile, row.Serial, actor ? "actor" : "door");
        }
        return null;
    }

    private void Drop(ClassicCountryPlace place)
    {
        if (!_whole.Remove(place, out var town)) return;
        scene.RemoveChild(town);
        town.Free();
    }

    private async Task Build(ClassicCountryPlace place)
    {
        try
        {
            var entrance = place.Ways[0].Resolve(catalog);
            var work = Task.Factory.StartNew(() => ClassicWorldPreview.BuildAside(false, catalog, entrance.MapPath, entrance.Elevation, assets, CancellationToken.None),
                CancellationToken.None, TaskCreationOptions.LongRunning, TaskScheduler.Default);
            // The loader can request resources which finish on the main thread. RenderingServer
            // synchronisation alone does not dispatch those tasks. Give the scene tree its frames.
            var town = await work ?? throw new InvalidOperationException("The town was given up.");
            if (!town.Outdoors)
            {
                town.Discard();
                throw new NotSupportedException("The town has no open ground.");
            }
            town.Distant();
            if (town.Yard is { } yard) country.Growth.Yard(place, yard);
            town.ProcessMode = Node.ProcessModeEnum.Disabled;
            town.Visible = true;
            scene.AddChild(town);
            _whole.Add(place, town);
        }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
        {
            _unfit.Add(place);
            GD.PushWarning($"OPENNV_CLASSIC_GRID_TOWN_MISSING {place.Name}: {error.Message}");
        }
    }
}
