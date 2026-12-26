using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    /// <summary>Every room of the loaded games that some door leads into, with where one stands behind that door, for tools.</summary>
    internal (string Name, FalloutFormKey Cell, FalloutTeleportDestination Arrival)[] Rooms()
    {
        var records = _nativePluginStack ?? throw new InvalidOperationException("Nothing is loaded.");
        var found = new Dictionary<FalloutFormKey, (string Name, FalloutFormKey Cell, FalloutTeleportDestination Arrival, bool Outside)>();
        foreach (var door in records.EffectiveRecords("REFR"))
        {
            if (door.IsDeleted || FalloutCellSceneReader.ReadTeleport(door) is not { } arrival) continue;
            if (!records.TryGetEffective(arrival.Door, out var inside) || inside.IsDeleted || FalloutCellSceneReader.ParentCell(inside) is not { } key) continue;
            var cell = FalloutCellSceneReader.ReadDefinition(records, key);
            if ((cell.Flags & FalloutCellSceneReader.InteriorCellFlag) == 0) continue;
            var outside = FalloutCellSceneReader.ParentWorldspace(door) is not null;
            if (!found.TryGetValue(key, out var known) || outside && !known.Outside) found[key] = (cell.EditorId, key, arrival, outside);
        }
        return [.. found.Values.OrderBy(row => records.RuntimeFormId(row.Cell)).Select(row => (row.Name, row.Cell, row.Arrival))];
    }

    /// <summary>Takes the player into a room as its door does.</summary>
    internal void Enter(FalloutFormKey cell, FalloutTeleportDestination arrival)
    {
        if (!FlightReady) throw new InvalidOperationException("The player is on the way somewhere.");
        RemoveMeta("opennv_room_error");
        _nativePlayerMoveRead = Go();
        async Task Go()
        {
            var player = _nativePlayer!;
            _nativeDoorLoading = true;
            player.SetModalInput(true);
            try
            {
                await ShowNativeLoadingScreens(cell);
                await StreamNativePlayerMove(new(cell, arrival.Position, arrival.RotationRadians), TeleportTransform(arrival));
            }
            catch (Exception error)
            {
                SetMeta("opennv_room_error", error.Message);
                GD.PushError($"OPENNV_ROOM_FAIL cell={cell} {error}");
            }
            finally
            {
                CloseNativeLoadingScreens();
                _nativeDoorLoading = false;
                player.SetModalInput(false);
            }
        }
    }

    /// <summary>How the player stands in the room just entered.</summary>
    internal string Entered(FalloutFormKey cell, FalloutTeleportDestination arrival)
    {
        if (HasMeta("opennv_room_error")) return "FAILED " + GetMeta("opennv_room_error").AsString();
        if (_nativeActiveCell?.Cell.FormKey != cell) return $"FAILED stands in {_nativeActiveCell?.Cell.FormKey}";
        var wished = TeleportTransform(arrival).Origin;
        var stands = _nativePlayer!.GlobalPosition;
        return stands.Y < wished.Y - 4 ? $"FAILED fell {wished.Y - stands.Y:f0}m" : _nativePlayer.IsOnFloor() ? "ok" : $"FAILED no ground off={wished.DistanceTo(stands):f1}m";
    }

    /// <summary>Tunes the Pip-Boy to the first station whose name holds these words, or says what is on the air, for tools.</summary>
    internal string Tune(string? words) => _nativeOpeningStageDriver!.Tune(words);
}
