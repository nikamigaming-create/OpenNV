using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Use the running game's builders. No re-fitting to the elevation or camera of a second scene.</summary>
internal sealed class DistrictParts : IPartMaker
{
    internal const string Module = "districts";
    private readonly TacticsInstall _install;
    private readonly Dictionary<string, string> _files;
    private readonly ClassicOwnedWorldAssets _assets;
    private readonly StageFiles _stage;

    internal DistrictParts(SharedRequest request)
    {
        _install = new(request.Install);
        _files = _install.Files(".mis").ToDictionary(file => SharedIdentity.Mission(request.Game, file).Split('/')[^1], StringComparer.Ordinal);
        _assets = new(request.Stage);
        _stage = new(request.Stage, _assets);
    }

    public void Make(string name, SharedPart part)
    {
        var table = TacticsSceneryTable.Read(part.ReadRepository(SharedContentHost.Repository, $"runtime/{TacticsSceneryTable.Path}"));
        var file = _files[name];
        TacticsWorld.Prepared world;
        _install.Observer = (path, data) =>
        {
            path = path.Replace('\\', '/').ToLowerInvariant();
            lock (part)
            {
                if (data is null) part.MadeFrom(SharedStore.Game, path, (string?)null);
                else part.MadeFrom(SharedStore.Game, path, data);
            }
        };
        try { world = TacticsWorld.Prepare(_install, TacticsMission.Read(_install.Read(file), file), table, IsTown(file)); }
        finally { _install.Observer = null; }

        var map = world.Mission.Map;
        var scenery = world.Scenery ?? throw new InvalidDataException("Missing mission geometry.");
        foreach (var reason in scenery.Missing) part.Unsupported(file, reason);
        foreach (var nameOfMaterial in scenery.Land.Stuffs.Union(scenery.Stuffs))
        {
            var material = table.Rows.Stuffs[nameOfMaterial];
            _stage.Note(part, material.Picture);
            _stage.Note(part, material.Bumps ?? material.Picture.Replace(".dds", "_n.dds", StringComparison.OrdinalIgnoreCase));
        }
        using var book = new SceneBook(part, _stage, name, uint.MaxValue);
        var surfaces = new DistrictGeometry(book, world.Sheets);
        foreach (var mesh in scenery.Land.Fabrics) surfaces.Land(mesh);
        foreach (var (piece, mesh) in scenery.Masonry.Fabrics)
            if (!mesh.IsEmpty) surfaces.Building(mesh, piece.Sheet, piece.Solid);
        if (scenery.Ceiling is { Fabric.IsEmpty: false } ceiling) surfaces.Building(ceiling.Fabric, null, true);
        foreach (var beam in scenery.Power.Parts.Values)
            if (!beam.IsEmpty) surfaces.Power(beam);

        var groups = Models(scenery, book, part);
        foreach (var _ in scenery.ModelPaint.Finish(reason => part.Unsupported(file, reason))) { }
        foreach (var mark in scenery.Masonry.Paint.Marks)
            if (mark.Surface.Corners.Count != 0) surfaces.Mark(mark);

        static float[] Metres(TacticsPoint at) => [at.X * TacticsPoint.Metres, at.Y * TacticsPoint.Metres, -at.Z * TacticsPoint.Metres];
        part.Document(name, new DistrictScene(file, world.UnderSky, Metres(map.From), Metres(map.To),
            [.. scenery.Land.Stuffs], [.. scenery.Stuffs], [.. surfaces.Meshes], [.. surfaces.Marks], groups,
            [.. scenery.Carvings.Select(surfaces.Carving)], book.Close()), SharedOrigin.Local);
    }

    // Round a town of the built land lies that land, so that none is made up for it.
    private static bool IsTown(string file) => TacticsStretch.With(file)?.HasTown(file) == true;

    private DistrictGroup[] Models(TacticsScenery scenery, SceneBook book, SharedPart part)
    {
        var things = scenery.Standing.Things.Take(scenery.LocalThings);
        if (scenery.Ceiling is { } ceiling)
        {
            var lamp = scenery.Table.Rows.Rooms.Lamp;
            var hanging = new TacticsThingRow([], [lamp], Hangs: true);
            things = things.Concat(ceiling.Lamps.Select(place => new TacticsStandingThing(lamp, hanging, place, Vector3.One, false, 0, 1)));
        }
        var groups = new List<DistrictGroup>();
        foreach (var alike in things.GroupBy(thing => (thing.Model, thing.Row.Plant)))
        {
            var (model, plant) = alike.Key;
            if (model.StartsWith("own:", StringComparison.Ordinal))
                part.ReadRepository(SharedContentHost.Repository, $"runtime/assets/classic/props/{model[4..]}.glb");
            else _stage.Note(part, model.Contains('#') ? model.Split('#')[0] + ".spt" : model);
            var shape = new ClassicCountryModel(_assets.Parts(model, plant));
            Vector3[]? faces = null;
            foreach (var group in alike.GroupBy(thing => thing.Origin is { } tile && !tile.Traits.HasFlag(TacticsTraits.Ethereal)))
            {
                var places = new List<Transform3D>();
                foreach (var thing in group)
                {
                    var pose = TacticsCrowds.Place(shape.Box, thing);
                    if (!pose.IsFinite() || Math.Abs(pose.Basis.Determinant()) < 1e-12f)
                        throw new InvalidDataException($"Invalid transform for {model}.");
                    places.Add(pose);
                    if (thing.Origin is { } tile && scenery.ModelPaint.Needs(tile))
                        scenery.ModelPaint.Place(tile, pose, faces ??= shape.Shape.GetFaces());
                }
                var number = book.Shapes.Number(shape.Shape, places) ?? throw new InvalidDataException($"Empty standing model {model}.");
                groups.Add(new(model, number, places.Count, group.Key, plant));
            }
        }
        return [.. groups];
    }

    public void Dispose()
    {
        _install.Dispose();
        _assets.Dispose();
    }
}
