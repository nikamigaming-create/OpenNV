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
    /// <summary>How the land beyond the full world stands, for tools.</summary>
    internal string FarLand => _nativeCurrentCellRoot?.GetChildren().OfType<Presentation.Rendering.RuntimeNativeExteriorLod>().FirstOrDefault() is { } far ? System.Text.Json.JsonSerializer.Serialize(far.State) : "none";
    internal bool GroundSettled => _nativeGridRead is null && _nativeGridUploads is null;
    internal string FlightState => $"cell={_nativeActiveCell?.Cell.FormKey} at={_nativeActiveCell?.Cell.Coordinates} resident={_nativeWalkableGrid.Count} reading={_nativeGridRead is not null} uploads={_nativeGridUploads?.Count ?? 0} player={_nativePlayer?.GlobalPosition} paused={GetTree().Paused} modal={_nativePlayer?.ModalInput} error={_nativeGridError}";

    /// <summary>Every place the owned world map names, in metres.</summary>
    internal (string Name, FalloutFormKey Marker, FalloutFormKey? World, Vector3 Place)[] NamedPlaces() =>
        [.. FalloutWorldMap.SourceMarkers(_nativePluginStack ?? throw new InvalidOperationException("Nothing is loaded.")).Where(row => _nativeReferences!.IsEnabled(row.Marker.Reference)).Select(row =>
        {
            var at = _nativeReferences!.Placement(row.Marker.Reference).Position;
            return (row.Marker.Name, row.Marker.Reference, (FalloutFormKey?)row.World, GamebryoCoordinate.ConvertVector(new(at[0], at[1], at[2])) * _configuration.World.GameUnitsToMeters);
        })];

    /// <summary>Everybody who is in the land around and can be seen, with the height of their eyes.</summary>
    internal (string Name, Vector3 Feet, bool Person)[] SeenPeople() => _nativeReferencePresentation is not { } shown ? [] :
        [.. shown.Nodes.Values.Where(node => IsInstanceValid(node) && node is World.Actors.RuntimeNativeNpc or World.Actors.RuntimeNativeCreature).Where(node => node.IsVisibleInTree())
            .Select(node => (node.Name.ToString() + " " + (node is World.Actors.RuntimeNativeNpc one ? one.Appearance.Reference?.ToString() : ""), node.GlobalPosition, node is World.Actors.RuntimeNativeNpc))];

    /// <summary>What a person is made of and where each piece stands above the feet, for tools.</summary>
    internal string Pieces(string name) => _nativeReferencePresentation?.Nodes.Values.OfType<World.Actors.RuntimeNativeNpc>().FirstOrDefault(node => IsInstanceValid(node) && name.StartsWith(node.Name.ToString(), StringComparison.Ordinal)) is not { } person ? "gone" :
        string.Join(" ", person.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>().Where(piece => piece.Layers != 0).Select(piece =>
            { var box = piece.GlobalTransform * piece.GetAabb(); return $"{piece.GetParent().Name}/{piece.Name}:{(piece.IsVisibleInTree() ? "" : "HIDDEN ")}{box.GetCenter().Y - person.GlobalPosition.Y:f2}^{box.Size.Y:f2}"; }));

    /// <summary>Has forms put beside the player exactly as a script's PlaceAtMe does, for tools. What comes back finds out how they stand.</summary>
    internal Func<(string Name, string State, bool Stands)[]> PlaceBeside(IEnumerable<string> editorIds)
    {
        var records = _nativePluginStack!; var me = records.RuntimeFormKey(0x14); var place = _nativeReferences!.PlaceAtMe(() => me, () => _nativeOpeningStageDriver!.PlayerStands, () => _configuration.World.GameUnitsToMeters); var side = 0;
        var placed = editorIds.Select(name =>
        {
            var basis = new[] { "NPC_", "CREA", "ACTI", "CONT", "FURN", "AMMO", "WEAP", "MISC", "MSTT", "STAT", "LIGH", "PROJ", "EXPL" }.SelectMany(records.EffectiveRecords).First(row => row.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID") is { } id && System.Text.Encoding.ASCII.GetString(id.Data.Span).TrimEnd('\0') == name);
            var made = place.InvokeValue([new(FalloutScriptValue.Form(records.RuntimeFormId(basis.FormKey))), new(1), new(260), new(side++ % 4)]); return (Name: name + ":" + basis.Signature, Key: made.FormKey(records));
        }).ToArray();
        return () => [.. placed.Select(one =>
        {
            var node = _nativeReferencePresentation?.Nodes.GetValueOrDefault(one.Key); var shown = node is not null && IsInstanceValid(node) && node.IsVisibleInTree();
            return (one.Name, $"{one.Key} node={node?.GetType().Name} visible={shown} away={(shown ? node!.GlobalPosition.DistanceTo(_nativePlayer!.GlobalPosition) : -1):f1} resident={_nativeReferences.IsResident(one.Key)}", shown);
        })];
    }

    /// <summary>Travels over the map as the Pip-Boy does and is interrupted on the way, for tools.</summary>
    internal void TravelAndMeet(FalloutFormKey marker) { MeetSomeone = true; _nativePendingFastTravel = marker; }
    internal void Travel(FalloutFormKey marker) { RemoveMeta("opennv_fast_travel_error"); _nativePendingFastTravel = marker; }
    internal void Refresh() => _nativeOpeningStageDriver?.Refresh();
    /// <summary>What went wrong on the last journey, and whether the traveller stands where the marker leads.</summary>
    internal string Arrival(FalloutFormKey marker)
    {
        if (HasMeta("opennv_fast_travel_error")) return "FAILED " + GetMeta("opennv_fast_travel_error").AsString();
        var wished = NativeFastTravelPlacement(marker); var at = GamebryoCoordinate.ConvertVector(new(wished.Position[0], wished.Position[1], wished.Position[2])) * _configuration.World.GameUnitsToMeters; var stands = _nativePlayer!.GlobalPosition;
        // Some markers hang over a street or a metro shaft: where one lands below them is right, so only the way across counts.
        var off = new Vector2(at.X - stands.X, at.Z - stands.Z).Length();
        return off > 12 ? $"FAILED off={off:f0}m" : _nativePlayer.IsOnFloor() ? "ok" : $"FAILED no ground at={_nativePlayer.GlobalPosition} marked={at} paused={GetTree().Paused}";
    }
    internal bool Travelling => _nativePendingFastTravel is not null || _nativeDoorLoading;
    /// <summary>Everything placed at runtime that stands in the loaded land, with how far it is from the player.</summary>
    internal (string What, float Away)[] PlacedAround() => _nativeReferencePresentation is not { } shown ? [] :
        [.. shown.Nodes.Where(pair => FalloutPluginStack.IsPlaced(pair.Key) && IsInstanceValid(pair.Value) && pair.Value.IsVisibleInTree()).Select(pair => ($"{_nativeReferences!.Get(pair.Key).Base}", pair.Value.GlobalPosition.DistanceTo(_nativePlayer!.GlobalPosition)))];

    /// <summary>Has the nearest person carry out one line of script and says what became of it, for tools.</summary>
    internal string Say(string line)
    {
        var who = _nativeReferencePresentation!.Nodes.Where(pair => IsInstanceValid(pair.Value) && pair.Value is World.Actors.RuntimeNativeNpc && pair.Value.IsVisibleInTree())
            .OrderBy(pair => pair.Value.GlobalPosition.DistanceSquaredTo(_nativePlayer!.GlobalPosition)).Select(pair => pair.Key).FirstOrDefault(NativePlayerReference);
        try { _nativeReferenceEvents!.Say(who, line); return $"{who} ok {MenuState}"; }
        catch (Exception error) { return $"{who} REFUSED {error.Message}"; }
    }
    internal string MenuState => $"menu={_nativeOpeningStageDriver?.ServiceMenu?.Name} error={_nativeOpeningStageDriver?.ServiceMenuError} time={(_nativeGameTime is null ? "" : NativeRestTime())} " +
        $"{_nativeOpeningStageDriver?.EffectState} health={_nativeOpeningStageDriver?.Vitals.ExactHitPoints:f0}/{_nativeOpeningStageDriver?.Vitals.MaximumHitPoints} sleeping={_nativeSleeping} notice={_nativeInventory.Notifications.Current?.Event.Text}";
    /// <summary>Uses the nearest thing of this kind as the player would, for tools.</summary>
    internal string UseNearest(string kind)
    {
        var near = _nativeReferencePresentation!.Nodes.Where(pair => IsInstanceValid(pair.Value) && pair.Value.IsVisibleInTree()).Select(pair => (pair.Key, pair.Value, Base: _nativePluginStack!.GetEffective(_nativeReferences!.Get(pair.Key).Base)))
            .Where(row => row.Base.Signature == "FURN" && FalloutDialogueTopic.Text(row.Base.ReadSubrecords().Single(field => field.Signature == "EDID").Data.Span).Contains(kind, StringComparison.OrdinalIgnoreCase))
            .OrderBy(row => row.Value.GlobalPosition.DistanceSquaredTo(_nativePlayer!.GlobalPosition)).ToArray();
        if (near.Length == 0) return "nothing of the kind"; _nativeReferenceEvents!.ScriptActivate(near[0].Key, NativePlayerReference, true); return $"{near[0].Key} {MenuState}";
    }

    /// <summary>Sets the clock as a script's SetGameHour would; the sky, the lights and everyone's day follow it.</summary>
    internal void SetHour(float hour) { _nativeGameTime!.SetHour(hour); _nativeGameTime.AdvanceSimulation(0); }

    /// <summary>Moves the player as a script of the game would, through the same queue.</summary>
    internal void StandAt(FalloutFormKey marker) =>
        _nativeReferences!.PlayerMoves.Enqueue(new FalloutPlayerMove(_nativePluginStack!.RuntimeFormKey(0x14), _nativeReferences.GetLinkedRef(marker) ?? marker, 0, 0, 0));
}
