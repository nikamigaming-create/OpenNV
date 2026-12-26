using System.Globalization;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicSceneryFitAudit
{
    // Build ordinary game scenes. Keep only counts, source identifiers and
    // error messages in the caller's private report. Never export meshes.
    private async Task<int> Survey(string[] args)
    {
        if (args.Length != 6 || DisplayServer.GetName() != "headless" ||
            !int.TryParse(args[4], NumberStyles.None, CultureInfo.InvariantCulture, out var start) ||
            !int.TryParse(args[5], NumberStyles.None, CultureInfo.InvariantCulture, out var count) || count == 0)
            throw new ArgumentException("Headless --survey requires campaign install NV firstIndex count.");
        IFalloutClassicOwnedSource source = args[1] switch
        {
            "fallout-1" => Fallout1OwnedContentSource.LoadInstall(args[2]),
            "fallout-2" => Fo2NativeOwnedSource.LoadInstall(args[2]),
            _ => throw new ArgumentException("Select a classic campaign.")
        };
        using var catalog = new ClassicMapCatalog(source, args[1]);
        using var assets = new ClassicOwnedWorldAssets(args[3], System.Environment.GetEnvironmentVariable("OPENNV_TEST_FO3_ROOT"));
        using var scenery = new ClassicAuthoredScenery();
        if (start >= catalog.Maps.Count) throw new ArgumentException("No source maps in this range.");
        var end = Math.Min(checked(start + count), catalog.Maps.Count);
        var failures = 0;
        GD.Print($"OPENNV_SURVEY_RANGE start={start} end={end} maps={catalog.Maps.Count}");
        for (var index = start; index < end; index++)
        {
            var path = catalog.Maps[index];
            void ErrorRow(int floor, Exception error)
            {
                failures++;
                GD.Print("OPENNV_SURVEY_FLOOR " + JsonSerializer.Serialize(new
                {
                    index,
                    path,
                    floor,
                    failure = error.GetType().Name + " " + error.Message
                }));
            }
            ClassicMapLevel map;
            try { map = catalog.Load(path); }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                ErrorRow(-1, error);
                continue;
            }
            if (map.Map.Elevations.Count == 0)
                ErrorRow(-1, new InvalidDataException("This MAP has no stored floors."));
            foreach (var floor in map.Map.Elevations.Keys.Order())
            {
                ClassicWorldPreview? world = null;
                try
                {
                    world = ClassicWorldPreview.Build(this, catalog, map.Path, floor, sharedAssets: assets, sharedAuthored: scenery);
                    var missing = world.MissingModels;
                    var errors = world.Unresolved.Count;
                    using var art = JsonDocument.Parse(world.GetMeta("sprite_replacements_missing").AsString());
                    if (errors != 0 || missing != 0) failures++;
                    GD.Print("OPENNV_SURVEY_FLOOR " + JsonSerializer.Serialize(new
                    {
                        index,
                        path,
                        floor,
                        world.PresentedObjects,
                        world.VisibleWallObjects,
                        missing,
                        errors,
                        art = art.RootElement,
                        issues = world.Unresolved
                    }));
                }
                catch (Exception error) when (error is not OutOfMemoryException) { ErrorRow(floor, error); }
                finally
                {
                    if (world is not null)
                    {
                        RemoveChild(world);
                        world.Free();
                    }
                }
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
        }
        GD.Print($"OPENNV_SURVEY_COMPLETE maps={end - start} incomplete={failures}");
        return failures == 0 ? 0 : 2;
    }
}
