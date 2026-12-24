using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

/// <summary>
/// What a tool needs to play a quest in the running game: it goes to somebody, talks, takes, reads, kills and opens as a player does,
/// and looks at what came of it. The way there is a script's own move. Nothing here sets a stage or answers for the game.
/// </summary>
public partial class RuntimeCoordinator
{
    internal Diagnostics.Parity.RuntimeLiveHarness? LiveHarness { get; private set; }
    internal FalloutFormKey PlayKey(uint form) => _nativePluginStack!.RuntimeFormKey(form);
    internal FalloutQuestState PlayQuests => _nativeQuestState!;
    internal bool PlayExists(uint form) { try { return _nativePluginStack!.TryGetEffective(PlayKey(form), out _); } catch (Exception) { return false; } }

    /// <summary>Why somebody or something cannot be met now, or nothing.</summary>
    internal string? PlayAbsent(FalloutFormKey reference)
    {
        var world = _nativeReferences!;
        try { return !world.IsEnabled(reference) ? "switched off" : world.Get(reference) is { Deleted: true } or { DeletePending: true } ? "gone" : null; }
        catch (Exception error) { return error.Message; }
    }
    internal bool PlayDead(FalloutFormKey reference) => _nativeReferences!.IsDead(reference);
    internal string PlayKind(FalloutFormKey reference) => _nativePluginStack!.GetEffective(_nativeReferences!.Get(reference).Base).Signature;
    internal Node3D? PlayNode(FalloutFormKey reference) => _nativeReferencePresentation?.Nodes.GetValueOrDefault(reference) is { } node && IsInstanceValid(node) && node.IsInsideTree() ? node : null;
    internal bool PlayNear(FalloutFormKey reference) => PlayNode(reference) is { } node && node.GlobalPosition.DistanceTo(_nativePlayer!.GlobalPosition) < 25;
    internal float PlayAway(FalloutFormKey reference) => PlayNode(reference)?.GlobalPosition.DistanceTo(_nativePlayer!.GlobalPosition) ?? float.MaxValue;
    internal void PlayGo(FalloutFormKey reference) => _nativeReferences!.PlayerMoves.Enqueue(new FalloutPlayerMove(_nativePluginStack!.RuntimeFormKey(0x14), reference, 0, 0, 0));

    /// <summary>Stands a step in front of somebody or something, facing it.</summary>
    internal void PlayFace(FalloutFormKey reference, float metres)
    {
        if (PlayNode(reference) is not { } node) return;
        // Whoever already stands there only turns.
        if (metres is > 0 and < 2 && PlayAway(reference) is > .5f and < 2.6f) { _nativePlayer!.LookToward(node.GlobalPosition + Vector3.Up * 1.2f); return; }
        var side = node.GlobalBasis.Orthonormalized() * Vector3.Forward; side.Y = 0; if (side.LengthSquared() < .01f) side = Vector3.Forward;
        _nativePlayer!.GlobalPosition = node.GlobalPosition + side.Normalized() * metres + Vector3.Up * (_configuration.Player.SpawnCenterHeightMeters + .05f);
        _nativePlayer.LookToward(node.GlobalPosition + Vector3.Up * 1.2f);
    }

    internal string PlayWhere => $"{_nativePlayer!.GlobalPosition:f1} health={_nativeOpeningStageDriver?.Vitals.HitPoints}";
    /// <summary>What somebody is about, for whoever watches from outside.</summary>
    internal string PlayAbout(FalloutFormKey who) => PlayNode(who) is not { } node ? "not shown" :
        $"{node.GlobalPosition:f1} away={PlayAway(who):f1} package={_nativeReferences!.CurrentPackage(who)}{(PlayDead(who) ? " dead" : "")}{(_nativeReferences.Get(who).Engagement is not null ? " fighting" : "")}" +
        (World.Actors.RuntimeNativeActorCombat.Find(node) is { PackageRouteFailure: { } fault } ? $" finds no way: {fault.Error}" : "");
    internal FalloutFormKey PlayPlace => _nativeReferences!.TravelRegion(_nativeActiveCell!.Cell.FormKey);
    /// <summary>The ten-metre corner of the place where the player stands, so that a way learned from here is known again.</summary>
    internal string PlayCorner => $"{Mathf.FloorToInt(_nativePlayer!.GlobalPosition.X / 10)},{Mathf.FloorToInt(_nativePlayer.GlobalPosition.Z / 10)}";
    internal bool PlaySamePlace(FalloutFormKey reference)
    { var world = _nativeReferences!; return world.TravelRegion(world.Placement(reference).Cell) == world.TravelRegion(_nativeActiveCell!.Cell.FormKey); }
    /// <summary>The doors from here to somebody or something: none in the same place, nothing where no way is known.</summary>
    internal IReadOnlyList<FalloutFormKey>? PlayDoors(FalloutFormKey reference)
    {
        try { return _nativeReferences!.PlayerDoors(_nativeActiveCell!.Cell.FormKey, _nativeReferences.Placement(reference).Cell); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException) { return null; }
    }
    internal bool PlayTouch(FalloutFormKey reference) => PlayNode(reference) is { } node && _nativeReferenceEvents!.TryActivate(node);
    internal bool PlayKill(FalloutFormKey reference) => _nativeReferences!.KillActor(reference, NativePlayerReference, 1, _nativeGlobals);
    internal string PlaySay(FalloutFormKey who, string line)
    {
        try { _nativeReferenceEvents!.Say(who, line); return "ok"; }
        catch (Exception error) { return error.Message; }
    }
    internal bool PlayModal => GetTree().Paused || _nativePlayer is { ModalInput: true };
    /// <summary>Takes the last gun of the pack in hand and says which.</summary>
    internal string PlayGun()
    {
        var gun = _nativeInventory.Items.LastOrDefault(row => row.RecordType == "WEAP" && FalloutWeaponPresentation.Read(_nativePluginStack!, row.FormKey).WeaponAnimationType is >= 3 and <= 9); if (gun is null) return "nothing";
        PlaySay(NativePlayerReference, $"player.equipitem {gun.EditorId}"); return gun.EditorId;
    }
    internal void PlayAim(FalloutFormKey reference)
    { if (PlayNode(reference) is { } node) _nativePlayer!.LookToward(node.FindChildren("*", "VisualInstance3D", true, false).OfType<VisualInstance3D>().Where(part => part.IsVisibleInTree()).Select(part => (Vector3?)(part.GlobalTransform * part.GetAabb()).GetCenter()).FirstOrDefault() ?? node.GlobalPosition); }
    internal FalloutFormKey PlayBase(FalloutFormKey reference) => _nativeReferences!.Get(reference).Base;
    internal bool PlayQuestless(uint form) => _nativePluginStack!.GetEffective(PlayKey(form)).Signature != "QUST";
    internal bool PlayTopic(uint topic) => _nativeOpeningStageDriver!.BroughtUp(PlayKey(topic));
    internal double PlayGlobal(uint form) => _nativeGlobals!.Get(PlayKey(form));
    internal double PlayVariable(uint owner, uint index) => _nativeReferences!.ReadVariable(_nativeQuestState!, PlayKey(owner), index);
    internal double PlayHas(FalloutFormKey item) => _nativeInventory.Items.Where(row => row.FormKey == item).Sum(row => (double)row.Count);
    internal RuntimeNativeConversation? PlayTalk => _nativeOpeningStageDriver?.PlayTalk;
    internal string? PlayFault => _nativeOpeningStageDriver?.BlockingExecutionFault ?? _nativeQuestScripts?.StartupError;
    internal bool PlayReading => _nativeTerminalMenu is { } menu && IsInstanceValid(menu) && menu.IsInsideTree();
    internal string PlayHello(FalloutFormKey who) { try { return _nativeOpeningStageDriver!.Hello(who); } catch (Exception error) { return error.Message; } }
}
