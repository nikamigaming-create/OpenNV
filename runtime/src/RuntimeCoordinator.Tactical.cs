using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private NativeHexSurvey? _tacticalSurvey;
    private object? _tacticalResidency;

    private NativeHexSurvey? ReadHexSurvey()
    {
        if (_nativeActiveCell is not { } scene || _nativeCurrentCellRoot is not { } root || _nativePluginStack is null)
            return null;
        var cell = scene.Cell;
        var exterior = cell.Worldspace.HasValue;
        var resident = exterior ? NativeExteriorCells(root) : null;
        object residency = (object?)resident ?? root;
        if (ReferenceEquals(residency, _tacticalResidency)) return _tacticalSurvey;
        _tacticalResidency = residency;
        _tacticalSurvey = null;
        var cells = resident?.Select(def => def.FormKey).ToHashSet() ?? [cell.FormKey];
        try
        {
            if (!FalloutNavigationSources.TryScope(_nativePluginStack, cell.Worldspace ?? cell.FormKey, out var graph))
                graph = exterior
                    ? CellNavigationGraph.LoadOwned(_nativePluginStack, cells, (mesh, error) =>
                        GD.PushError($"OPENNV_HEX_NAVIGATION_UNAVAILABLE mesh={mesh} {error.Message}"))
                    : FalloutNavigationSources.Cell(_nativePluginStack, cell.FormKey);
            return _tacticalSurvey = new(graph!, cells.Select(key => key.ToString()).ToHashSet(StringComparer.OrdinalIgnoreCase),
                exterior, _configuration.World.GameUnitsToMeters)
            {
                // Snapshot only managed inputs. The worker must never touch
                // the scene tree when the next streamed cell retires these.
                Land = exterior ? root.GetChildren().OfType<RuntimeNativeLandscapeTransport>()
                    .Where(land => !land.IsQueuedForDeletion() && cells.Contains(land.Source.ActiveCell))
                    .Select(land => land.Source).ToArray() : []
            };
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
        {
            GD.PushError($"OPENNV_HEX_NAVIGATION_UNAVAILABLE cell={cell.FormKey} {error.Message}");
            return null;
        }
    }

    private IEnumerable<CharacterBody3D> HexActors()
    {
        if (_nativeReferencePresentation is null) yield break;
        foreach (var node in _nativeReferencePresentation.Nodes.Values)
            if (node is CharacterBody3D actor and (RuntimeNativeNpc or RuntimeNativeCreature) &&
                GodotObject.IsInstanceValid(actor) && actor.IsInsideTree() && actor.IsVisibleInTree() &&
                actor is not (RuntimeNativeNpc { Combat.Dead: true } or RuntimeNativeCreature { Combat.Dead: true }))
                yield return actor;
    }
}
