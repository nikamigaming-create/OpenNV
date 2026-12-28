using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The open land of a classic campaign, all of it in one piece. The map the player is on lies at the origin; the land is
/// moved under it, so that walking off the map leads straight on into the country.
/// </summary>
internal sealed partial class ClassicCountry : Node3D
{
    internal ClassicCountryMap Map { get; private set; } = null!;
    internal ClassicCountryLand Land { get; private set; } = null!;
    internal ClassicCountryGrowth Growth { get; private set; } = null!;
    internal ClassicCountrySites Sites { get; private set; } = null!;
    internal ClassicCountrySigns Signs { get; private set; } = null!;
    internal ClassicCountryLines Lines { get; private set; } = null!;
    internal ClassicCountryFarTowns FarTowns { get; private set; } = null!;
    internal ClassicCountryWildlife Wildlife { get; private set; } = null!;
    internal ClassicCountryTumbleweeds Tumbleweeds { get; private set; } = null!;
    /// <summary>A map lies a little above the level ground made for it.</summary>
    internal const float MapAbove = .03f;
    /// <summary>The middle of the square of ground every classic map covers.</summary>
    internal static readonly Vector3 Middle = (Fallout1.Fo1HexMath.FloorPatchCenter(0) + Fallout1.Fo1HexMath.FloorPatchCenter(9999)) / 2;

    private readonly List<Node3D> _doors = [];
    internal void Configure(ClassicMapCatalog catalog, ClassicArtCache art, ClassicOwnedWorldAssets assets)
    {
        Name = "ClassicCountry";
        var sheet = catalog.TravelArt();
        var tiles = sheet.Paths.Select(path => art.Frame(path).Texture).ToArray();
        var size = (Vector2I)tiles[0].GetSize();
        using var picture = Image.CreateEmpty(size.X * sheet.Columns, size.Y * (tiles.Length / sheet.Columns), false, Image.Format.Rgba8);
        for (var index = 0; index < tiles.Length; index++)
        {
            using var tile = tiles[index].GetImage();
            tile.ClearMipmaps();
            tile.Convert(Image.Format.Rgba8);
            picture.BlitRect(tile, new(Vector2I.Zero, size), new(index % sheet.Columns * size.X, index / sheet.Columns * size.Y));
        }
        var clock = System.Diagnostics.Stopwatch.StartNew();
        long Lap()
        {
            var at = clock.ElapsedMilliseconds;
            clock.Restart();
            return at;
        }
        var (scenes, craters) = ClassicSiteRecipes.Of(catalog.Campaign);
        var plan = ClassicLandformRecipes.Of(catalog.Campaign);
        Map = new(picture.GetData(), picture.GetWidth(), picture.GetHeight(), catalog.Overland, Places(catalog, art, assets, picture.GetWidth(), picture.GetHeight(), scenes), scenes, craters, plan);
        var raised = Lap();
        Land = new();
        AddChild(Land);
        Land.Configure(Map, assets);
        var drawn = Lap();
        Sites = new();
        AddChild(Sites);
        Sites.Configure(Map, assets, Land.Drift());
        Lines = new();
        AddChild(Lines);
        Lines.Configure(Map, assets, plan.Lines);
        Signs = new();
        AddChild(Signs);
        Signs.Configure(Map, assets);
        var signs = Lap();
        Growth = new();
        AddChild(Growth);
        Growth.Configure(Map, assets, Signs.Standing, ClassicCountryKind.All);
        GD.Print($"OPENNV_CLASSIC_COUNTRY_RAISED map={raised}ms ground={drawn}ms signs={signs}ms growth={Lap()}ms missing={string.Join(" | ", Growth.Missing)}");
        Lap();
        FarTowns = new();
        AddChild(FarTowns);
        FarTowns.Configure(Map, catalog, art, assets);
        GD.Print($"OPENNV_CLASSIC_COUNTRY_FAR towns={FarTowns.Count} corners={FarTowns.Corners} ms={Lap()}");
        Wildlife = new();
        AddChild(Wildlife);
        Wildlife.Configure(this, catalog, assets);
        Tumbleweeds = new();
        AddChild(Tumbleweeds);
        Tumbleweeds.Configure(this, assets);
        foreach (var place in Map.Places.Where(place => place.Under))
        {
            var mouth = WayIn(place, assets);
            AddChild(mouth);
            _doors.Add(mouth);
        }
    }

    /// <summary>What shows on the land of a place that lies under it.</summary>
    internal static Node3D WayIn(ClassicCountryPlace place, ClassicOwnedWorldAssets assets)
    {
        var mouth = new Node3D { Name = "WayIn" + place.Area };
        var ground = ClassicCountryMap.Ground(place.At);
        mouth.Position = new(ground.X, place.Level - .1f, ground.Y);
        mouth.Rotation = new(0, Mathf.Atan2(place.Opens.X, place.Opens.Y), 0);
        foreach (var (mesh, at) in assets.Parts("meshes/landscape/rocks/cliffs/canyoncavesentrance03anv.nif", false)) mouth.AddChild(new MeshInstance3D { Mesh = mesh, Transform = at, Layers = ClassicWorldPreview.PresentationLayer });
        return mouth;
    }

    /// <summary>Lays the map of a place, or of a chance meeting where the traveller stands, over its ground.</summary>
    internal void Lay(ClassicCountryPlace? place, Vector2 at, bool here, ClassicCountryYard? yard = null)
    {
        Clear(place is null ? at : null);
        if (yard is not null) Growth.Yard((place ?? Map.Clearing)!, yard);
        Anchor(place?.At ?? at, Middle + Vector3.Down * MapAbove, (place ?? Map.Clearing)!.Level);
        Land.Under(here);
        Look(Middle);
    }

    /// <summary>Levels the land for a chance meeting at a spot, and gives back what was levelled before. Without a spot it only does the latter.</summary>
    internal void Clear(Vector2? at)
    {
        var changed = new[] { Map.Clearing?.At, at }.OfType<Vector2>().ToArray();
        if (changed.Length == 0) return;
        Map.Clear(at);
        foreach (var spot in changed)
        {
            Land.Renew(spot);
            Growth.Replant(spot);
            Sites.Renew(spot);
        }
        Growth.Finish();
    }

    internal ClassicCountryPlace? PlaceAt((int X, int Y)? at) => at is { } spot ? Map.Places.FirstOrDefault(place => place.Address == new Vector2(spot.X, spot.Y)) : null;

    // One place for every town with a spot on the map. Craters stand where the town was; meetings on the road stand nowhere.
    internal static ClassicCountryPlace[] Places(ClassicMapCatalog catalog, ClassicArtCache art, ClassicOwnedWorldAssets assets, int width, int height, ClassicSiteRecipe[] scenes)
    {
        ClassicCountryPlace[] places = [.. catalog.Destinations.Where(stop => stop is { X: not null, Y: not null } && stop.AreaId >= 0 &&
            !stop.Area.Equals("Random", StringComparison.OrdinalIgnoreCase) && !stop.Area.StartsWith("Special", StringComparison.OrdinalIgnoreCase) && !stop.Area.StartsWith("Fake", StringComparison.OrdinalIgnoreCase) &&
            !stop.Area.Contains("Out of Gas", StringComparison.OrdinalIgnoreCase) && !stop.Area.Contains("Outta Gas", StringComparison.OrdinalIgnoreCase) && !stop.Area.StartsWith("Shadow", StringComparison.OrdinalIgnoreCase))
        .GroupBy(stop => (stop.X!.Value, stop.Y!.Value)).Select(group => new ClassicCountryPlace(group.First().AreaId, group.First().Area, new(group.Key.Item1, group.Key.Item2), [.. group]) { Under = ClassicWorldPreview.Enclosed(catalog, art, assets, group.First().MapPath) })
        // Places left out of the game share a map with others that were left out.
        .Where(place => catalog.Destinations.Where(stop => stop.MapPath == place.Ways[0].MapPath).Select(stop => stop.AreaId).Distinct().Count() is 1 or 2 && !place.Ways[0].MapPath.Contains("/desert"))];
        ClassicCountryPlots.Separate(places, width, height, scenes);
        var names = OpenNV.Runtime.Content.Fallout1NativeLists.Read(art.Read("art/tiles/tiles.lst"));
        return [.. places.Select(place => place.Under ? place : place with { Streets = new(catalog, assets, names, place, art) })];
    }

    /// <summary>Puts a spot of the world map, at the height of its ground, under a point of the scene.</summary>
    internal void Anchor(Vector2 at, Vector3 under, float? level = null)
    {
        var ground = ClassicCountryMap.Ground(at);
        StandAt(under - new Vector3(ground.X, level ?? Map.HeightAt(at), ground.Y));
    }

    internal void StandAt(Vector3 origin)
    {
        Position = origin;
        Land.Moved(origin);
    }

    internal Vector2 MapPoint(Vector3 scene)
    {
        var local = scene - Position;
        return ClassicCountryMap.Map(new(local.X, local.Z));
    }
    internal Vector3 Foot(Vector3 scene)
    {
        scene.Y = Map.HeightAt(MapPoint(scene)) + Position.Y;
        return scene;
    }
    internal Vector3 Scene(Vector2 at)
    {
        var ground = ClassicCountryMap.Ground(at);
        return Position + new Vector3(ground.X, Map.HeightAt(at), ground.Y);
    }

    internal bool Blocks(Vector2 at, float girth) => Growth.Blocks(at, girth) || Sites.Blocks(at, girth) || Lines.Blocks(at);
    // Shared by the controller and the road survey. Town navigation and the gorge are checked by the caller.
    internal enum Obstruction { None, Boundary, Water, Solid, Climb, Town, Chasm }

    internal Obstruction Passage(Vector2 from, Vector2 to, float run, float girth)
    {
        const float steepest = 1.15f;
        if (to.X < 6 || to.Y < 6 || to.X > Map.Width - 7 || to.Y > Map.Height - 7) return Obstruction.Boundary;
        if (!Map.Dry(to)) return Obstruction.Water;
        if (Blocks(to, girth)) return Obstruction.Solid;
        return run > .001f && (Map.HeightAt(to) - Map.HeightAt(from)) / run > steepest ? Obstruction.Climb : Obstruction.None;
    }

    internal void Look(Vector3 from)
    {
        if (IsInsideTree()) ClassicCountrySky.AboveGround(GetWorld3D().Environment, from.Y - Foot(from).Y);
        Growth.Look(MapPoint(from));
        Wildlife.Look(from);
        Tumbleweeds.Look(from);
    }
    internal void Finish()
    {
        Growth.Finish();
        Sites.Finish();
    }

    /// <summary>Takes the whole land, as it is, into another scene.</summary>
    internal void MoveTo(Node scene)
    {
        Sites.Moving = true;
        Reparent(scene, keepGlobalTransform: false);
        Sites.Moving = false;
    }
}
