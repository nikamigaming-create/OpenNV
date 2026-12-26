using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private FalloutFormKey? _nativePendingFastTravel;
    private FalloutRoadEncounters? _roadEncounters;
    private FalloutReferenceWorld? _roadEncounterWorld;
    /// <summary>For tools: the next journey over the map is interrupted for certain.</summary>
    internal bool MeetSomeone { get; set; }
    private double _nativeMapDiscoverySeconds;

    private (FalloutFormKey? World, Vector3 Position) NativePipBoyMapContext(RuntimeNativePlayer player)
    {
        var position = NativePipBoyMapPosition(player);
        var source = FalloutPipBoyMapSource.Resolve(_nativePluginStack!, _nativeReferences!, _nativeActiveCell!.Cell.FormKey,
            new(position.X, position.Y, position.Z));
        return (source.World, new(source.Position.X, source.Position.Y, source.Position.Z));
    }

    private string? RequestNativeFastTravel(FalloutFormKey reference)
    {
        var records = _nativePluginStack!;
        var player = _nativePlayer!;
        var driver = _nativeOpeningStageDriver!;
        var marker = FalloutMapMarker.Read(records.GetEffective(reference));
        string? reason = !_nativeReferences!.MapMarkerState(marker).CanTravel ? "sNoFastTravelUndiscovered" :
            _nativeActiveCell!.Cell.Worldspace is not { } land || !FalloutFastTravel.AllowedFrom(records, land) ? "sNoFastTravelCell" :
            !driver.FastTravel.State.CanTravel || !player.SourceControls.Movement || player.FurnitureActive ? "sNoFastTravelScriptBlock" :
            driver.IsInCombat(records.RuntimeFormKey(0x14)) ? "sNoFastTravelCombat" :
            NativeFoesNear() ? "sNoFastTravelHostileActorsNear" :
            !player.IsOnFloor() ? "sNoFastTravelInAir" : null;
        if (player.Overencumbered && player.PerkValue(FalloutPerkPoint.AlwaysFastTravel, 0) <= 0) reason = "sNoFastTravelOverencumbered";
        else if (reason is null && driver.Hardcore && !driver.Outlives(NativeJourneyHours(reference), false)) reason = "sFastTravelNoTravelHealthDamage";
        if (reason is not null) return FalloutGameSettingStrings.Read(records, reason);
        if (driver.Vitals.HitPoints <= 0 || _nativeDoorLoading || _nativePendingFastTravel is not null || _nativeReferences.PlayerMoves.Pending)
            return "Travel is already in progress or unavailable.";
        _ = NativeFastTravelPlacement(reference);
        _nativePendingFastTravel = reference;
        _nativePipBoy!.RequestClose();
        return null;
    }

    // How long the way to a marker takes on foot, in hours of the game.
    private float NativeJourneyHours(FalloutFormKey target)
    {
        var player = _nativePlayer!;
        var marked = _nativeReferences!.Placement(target);
        var lies = FalloutPipBoyMapSource.Resolve(_nativePluginStack!, _nativeReferences!, marked.Cell, new(marked.Position[0], marked.Position[1], marked.Position[2])).Position;
        return FalloutFastTravel.ElapsedHours(NativePipBoyMapContext(player).Position.DistanceTo(new Vector3(lies.X, lies.Y, lies.Z)), player.CalculateRunSpeed(), _nativeGameTime!.TimeScale);
    }

    private void AdvanceNativePipBoyWorld(double delta)
    {
        if (_nativePendingFastTravel is { } target && _nativeOpeningStageDriver?.PipBoy.Open == false && !_nativeDoorLoading)
        {
            _nativePendingFastTravel = null;
            _nativePlayerMoveRead = ConsumeNativeFastTravel(target);
            return;
        }
        if (_nativeDoorLoading || _nativeSessionTransitioning || _retiringNativeSession ||
            _nativePlayer is not { } player || _nativeActiveCell?.Cell.Worldspace is not { } world) return;
        _nativeMapDiscoverySeconds += delta;
        if (_nativeMapDiscoverySeconds < 0.5) return;
        _nativeMapDiscoverySeconds = 0;
        var position = NativePipBoyMapPosition(player);
        var records = _nativePluginStack!;
        var visible = records.NumericSettings.IntegerBits("iMapMarkerVisibleDistance");
        var discovered = records.NumericSettings.IntegerBits("iMapMarkerRevealDistance");
        foreach (var marker in FalloutWorldMap.SourceMarkers(records).Where(marker => marker.World == world && _nativeReferences!.IsEnabled(marker.Marker.Reference)))
        {
            var distance = new Vector2(marker.X - position.X, marker.Y - position.Y).Length();
            if (distance > visible) continue;
            var newlyDiscovered = distance <= discovered && !_nativeReferences!.MapMarkerState(marker.Marker).CanTravel;
            var notice = new FalloutHudEvent(FalloutHudEventKind.LocationDiscovered, marker.Marker.Reference, 0);
            if (newlyDiscovered) _nativeInventory!.Notifications.RequirePublish([notice]);
            _nativeReferences!.ShowMap(marker.Marker.Reference, distance <= discovered);
            if (newlyDiscovered)
            {
                _nativeInventory!.Notifications.Publish([notice]);
                _nativeOpeningStageDriver!.RewardExperience(records.NumericSettings.IntegerBits("iXPRewardDiscoverMapMarker"));
                _nativeOpeningStageDriver.Discovered(marker.Marker.Reference);
            }
        }
    }

    private async Task ConsumeNativeFastTravel(FalloutFormKey target)
    {
        var player = _nativePlayer!;
        _nativeDoorLoading = true;
        player.SetModalInput(true);
        try
        {
            var placement = NativeFastTravelPlacement(target);
            // Some places on the map lie in a small land of their own, as Megaton does. The way is then measured on the land the map
            // shows: from where the traveller is on it to the marker, not to the spot behind the gate.
            if (_nativeActiveCell!.Cell.Worldspace is not { } here) throw new NotSupportedException("Fast travel starts under the open sky.");
            var (shows, departure) = NativePipBoyMapContext(player);
            var marked = _nativeReferences!.Placement(target);
            var world = shows ?? here;
            var lies = FalloutPipBoyMapSource.Resolve(_nativePluginStack!, _nativeReferences!, marked.Cell, new(marked.Position[0], marked.Position[1], marked.Position[2]));
            marked = marked with { Position = [lies.Position.X, lies.Position.Y, lies.Position.Z] };
            if (lies.World is { } other && other != world)
                throw new NotSupportedException($"The place {target} is on the map of another land.");
            var starts = new FalloutReferencePlacement(_nativeActiveCell!.Cell.FormKey, [departure.X, departure.Y, departure.Z], [0, 0, 0]);
            FalloutRoadEncounter? met = null;
            if (MeetSomeone || FalloutRoadEncounters.Wanted(_settings.Encounters, player.HexWorldView))
            {
                if (_roadEncounters is null || _roadEncounterWorld != _nativeReferences)
                {
                    _roadEncounters = new(_nativePluginStack!, _nativeReferences!);
                    _roadEncounterWorld = _nativeReferences;
                }
                met = _roadEncounters.Meet(world, starts, marked, Random.Shared, MeetSomeone);
                MeetSomeone = false;
                if (met is not null) placement = met.Stop;
            }
            if (met is not null) marked = met.Stop;
            var destination = new Vector3(marked.Position[0], marked.Position[1], marked.Position[2]);
            var clock = _nativeGameTime ?? throw new InvalidOperationException("Fast travel has no game clock owner.");
            var hours = FalloutFastTravel.ElapsedHours(departure.DistanceTo(destination), player.CalculateRunSpeed(), clock.TimeScale);
            clock.ValidateFastTravel(hours);
            var transform = new Transform3D(GamebryoCoordinate.ConvertReferenceEuler(
                new(placement.RotationRadians[0], placement.RotationRadians[1], placement.RotationRadians[2]), 1),
                GamebryoCoordinate.ConvertVector(new(placement.Position[0], placement.Position[1], placement.Position[2])) * player.UnitsToMeters);
            await ShowNativeLoadingScreens(placement.Cell);
            _nativeReferences!.HoursOnTheWay = hours;
            if (placement.Cell == _nativeActiveCell!.Cell.FormKey) await MoveNativePlayerWithFollowers(placement, transform);
            else await StreamNativePlayerMove(placement, transform);
            _nativeReferences!.HoursOnTheWay = 0;
            clock.AdvanceFastTravel(hours);
            _nativeOpeningStageDriver!.PassHour(hours * 3600 / Math.Max(1, clock.TimeScale), false);
            if (met is not null)
            {
                var there = _roadEncounters!.Appear(met);
                var who = _nativePluginStack!.GetEffective(met.Who);
                _nativeInventory!.Notifications.Publish([new(FalloutHudEventKind.Words, met.Who, 0, Text: "Something is on the road ahead.")]);
                GD.Print($"OPENNV_ROAD_ENCOUNTER who={who.FormKey} count={there.Count} done={met.Done:f2} cell={met.Stop.Cell} goingTo={target}");
            }
            SaveNativeInteraction();
            GD.Print($"OPENNV_FAST_TRAVEL destination={target} cell={_nativeActiveCell!.Cell.FormKey} elapsedHours={hours:R}");
        }
        catch (Exception error)
        {
            SetMeta("opennv_fast_travel_error", error.Message);
            GD.PushError($"OPENNV_FAST_TRAVEL_FAIL {error}");
        }
        finally
        {
            _nativeReferences?.HoursOnTheWay = 0;
            CloseNativeLoadingScreens();
            _nativeDoorLoading = false;
            player.SetModalInput(false);
        }
    }

    private FalloutReferencePlacement NativeFastTravelPlacement(FalloutFormKey marker) =>
        _nativeReferences!.Placement(_nativeReferences.GetLinkedRef(marker) ?? marker);

    private string NativePipBoyDateTime()
    {
        if (_nativeGameTime is not { } time) return "";
        var date = time.ScheduleTime();
        return $"{date.Month + 1:00}.{date.Date:00}.{time.Year % 100:00}, {(int)date.Hour}:{(int)((date.Hour % 1) * 60):00}";
    }
}
