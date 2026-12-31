using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>What all maps of a run have in common.</summary>
/// <param name="Parent">Where a floor is put up for as long as it is written down.</param>
/// <param name="Stops">Where the elevators of the game stop. Finding out takes reading every map.</param>
internal sealed record WorldMaking(Node Parent, string Game, ClassicOwnedWorldAssets Assets, StageFiles Stage, Lazy<IReadOnlyList<ClassicElevatorStop>> Stops);

/// <summary>Writes one map: each of its floors is built as the game builds it, and written down as it stands there.</summary>
internal static class WorldMapMaker
{
    private const uint Shown = ClassicWorldPreview.SharedLayer | ClassicWorldPreview.ModelView | ClassicWorldPreview.CaveCeilingLayer;

    internal static void Make(WorldMaking making, ClassicMapCatalog catalog, string path, SharedPart part)
    {
        var level = catalog.Load(path);
        var name = $"maps/{SharedIdentity.MapName(path)}";
        using var book = new SceneBook(part, making.Stage, name, Shown);
        var floors = level.Map.Elevations.Keys.Order().Select(floor => Floor(making, catalog, level, floor, part, book)).ToArray();
        var entrance = new WorldSpot(level.Map.EnteringElevation, level.Map.EnteringTile, level.Map.EnteringRotation);
        var script = level.Map.MapScriptIndex > 0 ? ScriptName(catalog, level.Map.MapScriptIndex - 1) : null;
        var map = new WorldMap(SharedIdentity.Map(making.Game, path), level.Path, catalog.DisplayName(path), entrance, floors, book.Close(), script);
        part.Document(name, map, SharedOrigin.Local);
    }

    internal static string ScriptName(ClassicMapCatalog catalog, int program) => Path.GetFileNameWithoutExtension(catalog.ScriptPath(program));

    private static WorldFloor Floor(WorldMaking making, ClassicMapCatalog catalog, ClassicMapLevel level, int floor, SharedPart part, SceneBook book)
    {
        var view = ClassicWorldPreview.Build(making.Parent, catalog, level.Path, floor, sharedAssets: making.Assets);
        try
        {
            var plan = new WorldFloorPlan(making, catalog, level, floor, view.Relief);
            var look = new WorldFloorLook(making.Game, level, floor, view, part, book);
            // The doors go through all their frames first and stand again as they were when the rest is looked at.
            var doors = plan.Doors.Select(look.Door).ToArray();
            return new(floor, catalog.ElevationName(level.Path, floor), view.Outdoors, plan.Ground(view.Navigation, book.Numbers), plan.Things(), plan.Dwellers(),
                look.Seen(), doors, plan.Ways(part), plan.Triggers(), look.Lights(), look.Air());
        }
        finally
        {
            making.Parent.RemoveChild(view);
            view.Free();
        }
    }
}
