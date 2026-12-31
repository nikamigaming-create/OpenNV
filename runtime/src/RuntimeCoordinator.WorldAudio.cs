using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private RuntimeNativeWorldSounds? _nativeWorldSounds;
    private RuntimeNativeWorldMusic? _nativeWorldMusic;
    private Task<FalloutMusicMarkerIndex>? _nativeMusicMarkers;
    private (FalloutCellScene Scene, FalloutFormKey? Room, IReadOnlyList<(FalloutFormKey Space, FalloutReferencePrimitive Volume, Transform3D Pose)> Rooms, IReadOnlyList<FalloutMusicMarker> Markers)? _nativeAudioPlace;
    private readonly HashSet<string> _nativeAudioRefusals = new(StringComparer.Ordinal);

    /// <summary>What the world sounds like by itself at the moment, for tools.</summary>
    internal string NativeWorldAudio => $"{_nativeWorldSounds?.State} | {_nativeWorldMusic?.State}";

    private void AddNativeWorldAudio()
    {
        var records = _nativePluginStack!;
        var content = RuntimeLiveContentSource.Current!;
        _nativeMusicMarkers = Task.Run(() => records.ReadSourceIndex<FalloutMusicMarkerIndex>(FalloutMusicMarkerIndex.Read));
        AddChild(_nativeWorldSounds = new(records, content, _configuration.World.GameUnitsToMeters, NativeHearing) { Name = "WorldSounds" });
        AddChild(_nativeWorldMusic = new(records, content, NativeMusicPlace, NativeMusicStanding) { Name = "WorldMusic" });
    }

    // A place is read once: what is laid out in it as a room of its own sound, and, within doors, where its music comes from.
    private (FalloutCellScene Scene, FalloutFormKey? Room, IReadOnlyList<(FalloutFormKey Space, FalloutReferencePrimitive Volume, Transform3D Pose)> Rooms, IReadOnlyList<FalloutMusicMarker> Markers)? NativeAudioPlace()
    {
        if (_nativeActiveCell is not { } scene || _nativePlayer is null || _nativeDoorLoading) return null;
        if (_nativeAudioPlace is { } known && ReferenceEquals(known.Scene, scene)) return known;
        var rooms = new List<(FalloutFormKey, FalloutReferencePrimitive, Transform3D)>();
        var markers = new List<FalloutMusicMarker>();
        foreach (var reference in scene.References)
        {
            if (!_nativePluginStack!.TryGetEffective(reference.Base, out var kind) || kind.Signature is not ("ASPC" or "STAT")) continue;
            if (kind.Signature == "STAT" && (scene.Cell.Worldspace is not null || _nativePluginStack.RuntimeFormId(reference.Base) != 0x23)) continue;
            try
            {
                var record = _nativePluginStack.GetEffective(reference.FormKey);
                if (kind.Signature == "STAT")
                {
                    if (FalloutMusicMarker.Read(record) is { } marker) markers.Add(marker);
                }
                else if (FalloutReferencePrimitive.Read(record) is { } volume) rooms.Add((reference.Base, volume, ReferenceTransform(reference)));
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or IOException)
            {
                if (_nativeAudioRefusals.Add(error.Message)) GD.PushWarning($"OPENNV_WORLD_SOUND_DIVERGENCE reference={reference.FormKey}: {error.Message}");
            }
        }
        return _nativeAudioPlace = (scene, FalloutWorldMusic.RoomOf(_nativePluginStack!, scene.Cell), rooms, markers);
    }

    private RuntimeNativeHearing? NativeHearing()
    {
        if (NativeAudioPlace() is not { } place || _nativeSkyLighting is not { } sky || _nativeGameTime is not { } time) return null;
        var units = _configuration.World.GameUnitsToMeters;
        var at = _nativePlayer!.GlobalPosition;
        // The smallest room somebody stands in is the one they hear.
        var room = place.Rooms.Where(row =>
        {
            var local = row.Pose.AffineInverse() * at / units;
            return MathF.Abs(local.X) <= row.Volume.X && MathF.Abs(local.Z) <= row.Volume.Y && MathF.Abs(local.Y) <= row.Volume.Z;
        }).OrderBy(row => row.Volume.X * row.Volume.Y * row.Volume.Z).Select(row => (FalloutFormKey?)row.Space).FirstOrDefault() ?? place.Room;
        return new(place.Scene.Cell, NativeAudioRegions(place.Scene.Cell, at / units), room, sky.Climate, place.Scene.Cell.Worldspace is null ? 15 : sky.ActiveWeather.Kind, time.Hour);
    }

    private IReadOnlyList<FalloutFormKey> NativeAudioRegions(FalloutCellDefinition cell, Vector3 at) => cell.Worldspace is null ? []
        : _nativeReferences!.PlayerRegions(cell, [at.X, -at.Z, at.Y]).Current;

    private RuntimeNativeMusicPlace? NativeMusicPlace()
    {
        if (NativeAudioPlace() is not { } place || _nativeReferences is not { } world || _nativeGameTime is not { } time) return null;
        var at = _nativePlayer!.GlobalPosition / _configuration.World.GameUnitsToMeters;
        var land = place.Scene.Cell.Worldspace;
        if (land is not null && _nativeMusicMarkers is { IsCompleted: false }) return null;
        IReadOnlyList<FalloutMusicMarker> markers = land is null ? place.Markers
            : _nativeMusicMarkers is { IsCompletedSuccessfully: true } read && read.Result.ByWorld.TryGetValue(land.Value, out var all) ? all : [];
        var near = markers.Where(marker => marker.Share(at.X, -at.Z, at.Y) <= 1 && world.IsEnabled(marker.Reference)).ToArray();
        var fighting = world.PlayerInCombat();
        return new(place.Scene.Cell, at.X, -at.Z, at.Y, time.ClockHour, fighting, !fighting && world.PlayerHunted(), _nativePlayer.IsDefeated?.Invoke() == true,
            world.PipBoyRadio.CurrentStation is not null || _nativeOpeningStageDriver?.PlaysScriptMusic == true,
            _nativeWorldSounds!.Regions(NativeAudioRegions(place.Scene.Cell, at), place.Room), near);
    }

    private uint? NativeMusicStanding(FalloutFormKey faction)
    {
        if (_nativeReferences is not { } world || !_nativePluginStack!.TryGetEffective(faction, out var record) || record.Signature != "FACT") return null;
        if (world.PlayerEnemy(faction)) return 1;
        var mine = world.ActorFactions(_nativePluginStack.RuntimeFormKey(0x14)).Where(row => row.Value >= 0).Select(row => world.FactionCombatReaction(faction, row.Key)).ToArray();
        return mine.Contains(1u) ? 1u : mine.Contains(2u) ? 2u : mine.Contains(3u) ? 3u : 0u;
    }
}
