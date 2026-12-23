using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private Presentation.FreeFlight _flight = null!;
    internal Presentation.FreeFlight Flight => _flight;

    /// <summary>The player stands in a loaded cell and nothing is being moved.</summary>
    internal bool FlightReady => _nativePlayer is { } player && player.IsInsideTree() && _nativeActiveCell is not null && !_nativeDoorLoading && !_nativeSessionTransitioning && _nativeReferences?.PlayerMoves.Pending == false;
    internal bool UnderOpenSky => FlightReady && _nativeActiveCell!.Cell.Worldspace is not null;
    internal bool GroundSettled => _nativeGridRead is null && _nativeGridUploads is null;
    internal string FlightState => $"cell={_nativeActiveCell?.Cell.FormKey} at={_nativeActiveCell?.Cell.Coordinates} resident={_nativeWalkableGrid.Count} reading={_nativeGridRead is not null} uploads={_nativeGridUploads?.Count ?? 0} player={_nativePlayer?.GlobalPosition} paused={GetTree().Paused} modal={_nativePlayer?.ModalInput} error={_nativeGridError}";

    /// <summary>Every place the owned world map names, in metres.</summary>
    internal (string Name, FalloutFormKey Marker, FalloutFormKey? World, Vector3 Place)[] NamedPlaces() =>
        [.. FalloutWorldMap.SourceMarkers(_nativePluginStack ?? throw new InvalidOperationException("Nothing is loaded.")).Select(row =>
        {
            var at = _nativeReferences!.Placement(row.Marker.Reference).Position;
            return (row.Marker.Name, row.Marker.Reference, (FalloutFormKey?)row.World, GamebryoCoordinate.ConvertVector(new(at[0], at[1], at[2])) * _configuration.World.GameUnitsToMeters);
        })];

    /// <summary>Everybody who is in the land around and can be seen, with the height of their eyes.</summary>
    internal (string Name, Vector3 Feet, bool Person)[] SeenPeople() => _nativeReferencePresentation is not { } shown ? [] :
        [.. shown.Nodes.Values.Where(node => IsInstanceValid(node) && node is World.Actors.RuntimeNativeNpc or World.Actors.RuntimeNativeCreature).Where(node => node.IsVisibleInTree())
            .Select(node => (node.Name.ToString() + " " + (node is World.Actors.RuntimeNativeNpc one ? one.Appearance.Reference?.ToString() : ""), node.GlobalPosition, node is World.Actors.RuntimeNativeNpc))];

    /// <summary>Sets the clock as a script's SetGameHour would; the sky, the lights and everyone's day follow it.</summary>
    internal void SetHour(float hour) { _nativeGameTime!.SetHour(hour); _nativeGameTime.AdvanceSimulation(0); }

    /// <summary>Moves the player as a script of the game would, through the same queue.</summary>
    internal void StandAt(FalloutFormKey marker) =>
        _nativeReferences!.PlayerMoves.Enqueue(new FalloutPlayerMove(_nativePluginStack!.RuntimeFormKey(0x14), _nativeReferences.GetLinkedRef(marker) ?? marker, 0, 0, 0));
}
