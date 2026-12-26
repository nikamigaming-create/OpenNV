using System.Globalization;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private static Dictionary<string, string>? _nextSessionOptions;
    private static bool _nextSessionContinue;
    private static bool _nextSessionPauseAfterCheckpointLoad;
    private static RuntimeSaveSlotMetadata? _nextSessionCheckpoint;
    private static RuntimeSaveSlotActivation? _nextSessionActivation;
    private RuntimeSaveSlotActivation? _pendingSaveActivation;
    private static string? _nextSessionLoadFailure;
    private string? _sessionLoadFailure;
    private static string? _scriptEventSourceIdentity;
    private static FalloutScriptEvents? _scriptEvents;
    private bool _continueAfterRestart;
    private bool _pauseAfterCheckpointLoad;
    private RuntimeSaveSlotMetadata? _pendingCheckpointRestore, _restoredNativeCheckpoint;
    private bool _retiringNativeSession;
    private bool _nativeSessionTransitioning;
    private Task? _nativeMenuRead;
    private readonly CancellationTokenSource _nativeIndexCancellation = new();
    private CanvasLayer? _nativeSessionLayer;
    private NativeGameSessionMenu? _nativeSessionMenu;
    private bool _sessionWasPaused;
    private Input.MouseModeEnum _sessionMouseMode;
    private Control? _sessionPreviousMenu;
    private bool _nativeDeathPresented;

    private FalloutScriptEvents NativeScriptEvents()
    {
        // A scene reload is still the same application session. Changing the
        // selected plugin graph starts a new logical engine session instead.
        var identity = string.Join('\n', _nativePluginStack!.Plugins.Select(plugin =>
            $"{plugin.Plugin.Path}|{plugin.Bytes}|{plugin.MtimeUnixMilliseconds}"));
        if (_scriptEventSourceIdentity != identity)
        {
            _scriptEventSourceIdentity = identity;
            _scriptEvents = new();
        }
        return _scriptEvents!;
    }

    private void AdvanceNativeDeath()
    {
        if (_nativeDeathPresented || _nativeDoorLoading || _nativePlayer is null ||
            _nativeOpeningStageDriver?.Vitals.HitPoints != 0) return;
        CancelNativeManualSave("Player defeated before the pending manual save could commit.");
        _nativeDeathPresented = true;
        if (_nativeXr?.PointAtPipBoy is not null) FocusNativeXrPipBoy(false);
        _nativePlayer.SetModalInput(true);
        OpenNativeSessionMenu(showSaves: false);
        GD.Print("OPENNV_NATIVE_PLAYER_DEFEATED health=0 owner=shared-vitals recovery=save-browser");
    }

    private RuntimeSaveSlotCatalog NativeSaveSlots()
    {
        var sourceIdentity = RuntimeLiveContentSource.Current!.SaveCompatibilityId;
        return new(Path.GetFullPath(RequireOption(_options, "save-path")), root =>
        {
            if (!root.TryGetProperty("Schema", out var schema) || schema.ValueKind != JsonValueKind.String ||
                !schema.GetString()!.StartsWith("opennv-native-fnv-campaign-save/", StringComparison.Ordinal) ||
                !root.TryGetProperty("SaveCompatibilityId", out var identity) ||
                identity.GetString() != sourceIdentity)
                throw new InvalidDataException("This save belongs to a different game or source stack.");
        });
    }

    private FalloutNativeCampaignRestore ReadNativeSave(string path) => FalloutNativeCampaignSave.Read(path,
        RuntimeLiveContentSource.Current!.SaveCompatibilityId, _nativePluginStack!, _nativeVigorContract!,
        _nativeTagSkillContract!, _nativeOpeningGrant!, _nativeTraitFarewellContract!);

    internal RuntimeSaveSlotMetadata CreateNativeCheckpoint(Guid id)
    {
        if (_nativeSessionTransitioning || _retiringNativeSession || _nativeDoorLoading || _nativePlayer is null ||
            _nativeActiveCell is null || _nativeOpeningStageDriver is null)
            throw new InvalidOperationException("A checkpoint requires a settled native campaign session.");
        var slot = NativeSaveSlots().Create(id, () => _nativeOpeningStageDriver.PersistWorldState(_nativeActiveCell.Cell.FormKey),
            quickSave: IsNativeQuickSave(id));
        GD.Print($"OPENNV_NATIVE_CHECKPOINT_CREATED id={slot.Id} save={slot.Path} owner=shared-campaign-state");
        return slot;
    }

    private RuntimeManualSaveWork CreateNativeCheckpointBackground(Guid id)
    {
        if (_nativeSessionTransitioning || _retiringNativeSession || _nativeDoorLoading || _nativePlayer is null ||
            _nativeActiveCell is null || _nativeOpeningStageDriver is null)
            throw new InvalidOperationException("A checkpoint requires a settled native campaign session.");
        var driver = _nativeOpeningStageDriver;
        var cell = _nativeActiveCell.Cell.FormKey;
        var references = new List<FalloutReferenceSnapshot>();
        var sequence = _nativeReferences!.CaptureSequence().GetEnumerator();
        var catalog = NativeSaveSlots();
        var quickSave = IsNativeQuickSave(id);
        var path = Path.GetFullPath(RequireOption(_options, "save-path"));
        double maximumSlice = 0;
        var slices = 0;
        bool CaptureStep()
        {
            var started = System.Diagnostics.Stopwatch.GetTimestamp();
            try
            {
                do
                {
                    if (!sequence.MoveNext())
                    {
                        sequence.Dispose();
                        return true;
                    }
                    references.Add(sequence.Current);
                } while (System.Diagnostics.Stopwatch.GetElapsedTime(started).TotalMilliseconds < 2);
                return false;
            }
            catch
            {
                sequence.Dispose();
                throw;
            }
            finally
            {
                slices++;
                maximumSlice = Math.Max(maximumSlice, System.Diagnostics.Stopwatch.GetElapsedTime(started).TotalMilliseconds);
            }
        }
        return new(CaptureStep, () =>
        {
            var started = System.Diagnostics.Stopwatch.GetTimestamp();
            var state = driver.CaptureCheckpoint(cell, references);
            GD.Print($"OPENNV_NATIVE_SAVE_CAPTURE references={references.Count} slices={slices} maximumSliceMilliseconds={maximumSlice:F3} finalCaptureMilliseconds={System.Diagnostics.Stopwatch.GetElapsedTime(started).TotalMilliseconds:F3} commit=background");
            // The preparation owner holds gameplay/source producers paused.
            // Native callbacks run above; commit reads only the managed snapshot.
            return Task.Run(() => catalog.Create(id, () => FalloutNativeCampaignSave.Write(path, state), quickSave));
        });
    }

    internal RuntimeSaveSlotMetadata LoadNativeCheckpoint(Guid id, bool pauseAfterLoad)
    {
        if (_nativeSessionTransitioning || _nativeDoorLoading || _nativePluginStack is null ||
            _nativeVigorContract is null || _nativeTagSkillContract is null ||
            _nativeOpeningGrant is null || _nativeTraitFarewellContract is null)
            throw new InvalidOperationException("Checkpoint loading requires an indexed native source stack.");
        var slot = NativeSaveSlots().ReadSlot(id.ToString("N"));
        SelectNativeSave(slot, pauseAfterLoad);
        return slot;
    }

    private RuntimeManualSaveReceipt SaveNativeMenuSlot() => RequestNativeManualSave(RuntimeManualSaveOrigin.SessionMenu);

    private bool IsNativeQuickSave(Guid id) => _nativeManualSaves.Receipt is
    { Disposition: "pending", Origin: RuntimeManualSaveOrigin.PlayerInput } receipt && receipt.Slot == id;

    private void QuickLoadNativeSlot()
    {
        if (_nativeSessionTransitioning || _nativeDoorLoading || _retiringNativeSession ||
            _nativeManualSaves.Pending || _nativeManualSavePreparation is not null ||
            _nativePlayer is null || _nativePlayer.ModalInput || GetTree().Paused ||
            _nativeActiveCell is null || _nativeOpeningStageDriver is null)
        {
            GD.Print("OPENNV_NATIVE_QUICKLOAD_BLOCKED reason=unsettled-session");
            return;
        }
        try
        {
            var slot = NativeSaveSlots().ReadQuickSave() ??
                throw new InvalidOperationException("No committed quicksave is available. Select an ordinary saved game or create a quicksave.");
            // The source control loads its dedicated quicksave directly. Use
            // the ordinary complete-state validation/activation/reload owner.
            GD.Print($"OPENNV_NATIVE_QUICKLOAD_REQUEST slot={slot.Id}");
            SelectNativeSave(slot, pauseAfterLoad: false);
        }
        catch (Exception error)
        {
            OpenNativeSessionMenu(showSaves: true);
            _nativeSessionMenu?.ShowFailure(error.Message);
            GD.PushError($"OPENNV_NATIVE_QUICKLOAD_REJECTED {error}");
        }
    }

    private void ToggleNativeSessionMenu()
    {
        if (_nativeManualSaves.Pending)
        {
            CancelNativeManualSaveFromInput();
            return;
        }
        if (_nativeSessionTransitioning) return;
        if (_nativeSessionMenu is not null)
        {
            _nativeSessionMenu.Back();
            return;
        }
        if (_titleSettings is not null)
        {
            _titleSettings.Dismiss();
            return;
        }
        if (_titleDownloads is not null)
        {
            _titleDownloads.Back();
            return;
        }
        if (_nativePlayer is null || _nativeDoorLoading || _nativeOpeningStageDriver is null) return;
        if (_nativeXr?.PointAtPipBoy is not null)
        {
            FocusNativeXrPipBoy(false);
            return;
        }
        if (_nativePlayer.ModalInput)
        {
            _nativeXr?.CancelModal();
            return;
        }
        OpenNativeSessionMenu(showSaves: false);
    }

    private void OpenNativeSessionMenu(bool showSaves, Control? previousMenu = null)
    {
        if (_nativeSessionLayer is not null) return;
        CloseNativeManualSaveStatus();
        _sessionWasPaused = GetTree().Paused;
        _sessionMouseMode = Input.MouseMode;
        _sessionPreviousMenu = previousMenu;
        if (previousMenu is not NativeGamebryoStartMenu) previousMenu?.Hide();
        _nativeSessionLayer = new CanvasLayer { Name = "NativeSessionLayer", Layer = 150, ProcessMode = ProcessModeEnum.Always };
        _nativeSessionMenu = new(NativeSaveSlots(), _nativePlayer is not null, showSaves, _nativeOpeningStageDriver?.Vitals.HitPoints == 0,
            CloseNativeSessionMenu, SaveNativeMenuSlot, CancelNativeManualSaveFromInput, LoadNativeSelectedSlot,
            () => RestartNativeSession(false), () => QuitNativeSession(), DescribeNativeSave,
            (previousMenu as NativeGamebryoStartMenu)?.Style)
        {
            Switches = [("Difficulty", () => "DIFFICULTY: " + FalloutDifficulty.Label(_settings.Difficulty).ToUpperInvariant(), () =>
            {
                _settings.SetDifficulty(FalloutDifficulty.After(_settings.Difficulty));
                _nativePluginStack!.Difficulty.Level = _settings.Difficulty;
            })]
        };
        AddChild(_nativeSessionLayer);
        _nativeSessionLayer.AddChild(_nativeSessionMenu);
        _nativePlayer?.SetModalInput(true);
        Input.MouseMode = Input.MouseModeEnum.Visible;
        GetTree().Paused = true;
        _nativeSessionMenu.ShowManualSaveReceipt(_nativeManualSaves.Receipt);
        GD.Print($"OPENNV_NATIVE_SESSION_MENU_OPEN browser={showSaves} xr={_nativeXr is not null}");
    }

    private void CloseNativeSessionMenu()
    {
        if (_nativeSessionTransitioning || _retiringNativeSession || _nativeDeathPresented) return;
        CancelNativeManualSave("Session menu closed before the pending manual save committed.");
        _nativeSessionLayer?.QueueFree();
        _nativeSessionLayer = null;
        _nativeSessionMenu = null;
        _nativePlayer?.SetModalInput(false);
        GetTree().Paused = _sessionWasPaused;
        Input.MouseMode = _sessionMouseMode;
        if (_sessionPreviousMenu is NativeGamebryoStartMenu title) title.ReturnFrom("sLoad");
        else _sessionPreviousMenu?.Show();
        _sessionPreviousMenu = null;
        GD.Print("OPENNV_NATIVE_SESSION_MENU_CLOSED");
    }

    private string DescribeNativeSave(RuntimeSaveSlotMetadata slot)
    {
        var location = slot.MapName ?? "Unknown location";
        var parts = location.Split(':');
        if (parts.Length == 2 && uint.TryParse(parts[1], NumberStyles.HexNumber, CultureInfo.InvariantCulture, out var id))
        {
            var record = _nativePluginStack!.GetEffective(new(parts[0], id));
            var fields = record.ReadSubrecords().ToArray();
            var label = fields.SingleOrDefault(field => field.Signature == "FULL").Data;
            if (label.IsEmpty) label = fields.SingleOrDefault(field => field.Signature == "EDID").Data;
            if (!label.IsEmpty) location = FalloutDialogueTopic.Text(label.Span);
        }
        var kind = slot.Id == "current" ? "CURRENT" : "SAVE";
        return $"{kind} · {slot.CharacterName} · {location} · HP {slot.HitPoints}\n{slot.WrittenUtc.ToLocalTime():g}";
    }

    private void LoadNativeSelectedSlot(RuntimeSaveSlotMetadata slot)
        => SelectNativeSave(slot, pauseAfterLoad: false);

    private string RejectNativePendingLoad(Exception failure)
    {
        try { _pendingSaveActivation?.Dispose(); }
        catch (Exception rollback) { failure = new AggregateException("Load failed and Continue recovery also failed.", failure, rollback); }
        _pendingSaveActivation = null;
        _pendingCheckpointRestore = null;
        _continueAfterRestart = false;
        GD.PushError($"OPENNV_NATIVE_LOAD_REJECTED {failure}");
        return failure.Message;
    }

    private void SelectNativeSave(RuntimeSaveSlotMetadata slot, bool pauseAfterLoad)
    {
        if (_nativeSessionTransitioning || _nativeDoorLoading || _retiringNativeSession)
            throw new InvalidOperationException("Another native loading transition is already active.");
        // Validate the complete source-bound state before replacing Continue.
        _ = ReadNativeSave(slot.Path);
        _pendingSaveActivation = NativeSaveSlots().BeginActivation(slot.Id);
        GD.Print($"OPENNV_NATIVE_SAVE_SLOT_SELECTED id={slot.Id}");
        RestartNativeSession(true, pauseAfterLoad, slot);
    }

    private async void RestartNativeSession(bool continueSave, bool pauseAfterLoad = false, RuntimeSaveSlotMetadata? checkpoint = null)
    {
        if (_nativeSessionTransitioning) return;
        CancelNativeManualSave("Native session transition started before the pending manual save could commit.");
        _nativeSessionTransitioning = true;
        _nativePlayer?.XrReleaseGrab();
        try
        {
            BeginLoadingScreen(continueSave ? "Preparing saved game" : "Returning to the main menu");
            if (DisplayServer.GetName() != "headless")
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            await DrainNativeSourceReaders();
            _nextSessionOptions = new(_options, StringComparer.OrdinalIgnoreCase);
            _nextSessionOptions.Remove("launcher");
            _nextSessionOptions.Remove("new-game");
            _nextSessionContinue = continueSave;
            _nextSessionPauseAfterCheckpointLoad = continueSave && pauseAfterLoad;
            _nextSessionCheckpoint = continueSave ? checkpoint : null;
            _nextSessionActivation = continueSave ? _pendingSaveActivation : null;
            if (DisplayServer.GetName() != "headless")
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            _retiringNativeSession = true;
            _nativeQuestScripts?.Scripts.Events.EnterMainMenu();
            _nativeScriptStorage?.Controls?.Flush();
            RetireNativeSessionBindings();
            GetTree().Paused = false;
            var error = GetTree().ReloadCurrentScene();
            if (error != Error.Ok) throw new InvalidOperationException($"Session reload failed: {error}.");
            _pendingSaveActivation = null;
        }
        catch (Exception error)
        {
            _nextSessionOptions = null;
            _nextSessionContinue = false;
            _nextSessionPauseAfterCheckpointLoad = false;
            _nextSessionCheckpoint = null;
            _nextSessionActivation = null;
            var failure = RejectNativePendingLoad(error);
            _nativeSessionTransitioning = false;
            GD.PushError($"OPENNV_NATIVE_SESSION_RELOAD_FAILURE {error}");
            DismissLoadingScreen();
            GetTree().Paused = true;
            ShowNativeSessionTransitionFailure(failure);
        }
    }

    private void ShowNativeSessionTransitionFailure(string message)
    {
        if (_retiringNativeSession)
        {
            // Source callbacks have been retired irreversibly. Only a fresh
            // scene or application exit may leave this failure screen.
            GetTree().Paused = true;
            OpenNativeSessionMenu(showSaves: false);
            _nativeSessionMenu?.ShowRetiredFailure(message);
        }
        else _nativeSessionMenu?.ShowFailure(message);
    }

    private async Task DrainNativeSourceReaders()
    {
        GetTree().Paused = true;
        _nativeIndexCancellation.Cancel();
        var pending = new List<Task>();
        if (_nativeMenuRead is { } menuRead) pending.Add(menuRead);
        if (_nativePlayerMoveRead is { } moveRead) pending.Add(moveRead);
        if (_nativeDoorRead is { } doorRead) pending.Add(doorRead);
        if (_nativeGridRead is { } gridRead) pending.Add(gridRead);
        pending.AddRange(StopDistantLands());
        CancelNativeGridRead();
        pending.AddRange(_retiredGridReads);
        try { await Task.WhenAll(pending); }
        catch (Exception readError) { GD.Print($"OPENNV_SESSION_OLD_READ_FINISHED {readError.Message}"); }
        // Staged actors are detached from the tree, but already own source
        // callbacks and native resources. Scene teardown cannot retire them.
        // Release them while the world and engine still exist, after readers
        // stop, rather than leaving finalizers to run during engine shutdown.
        DiscardNativeArrivals();
        FreeWaitingDistantLands();
        RetireNativeGridPreparation();
        _retiredGridReads.Clear();
    }

    private void OnNativeCloseRequested() => QuitNativeSession();

    private void RetireNativeSessionBindings()
    {
        if (_nativeCurrentCellRoot is not { } sourceRoot) return;
        // Retain actor continuations before descendant ExitTree callbacks retire
        // their sound, physical and pose owners. The same boundary applies to
        // quitting and replacing the entire session during a load/menu return.
        try { RetireNativeActorBindings(sourceRoot); }
        catch (Exception error) { GD.PushError($"OPENNV_NATIVE_SESSION_ACTOR_RETIRE_FAILURE {error}"); }
        if (sourceRoot.GetChildren().OfType<RuntimeNativeReferencePresentation>().SingleOrDefault() is { } presentation)
        {
            try { presentation.RetireBindings(); }
            catch (Exception error) { GD.PushError($"OPENNV_NATIVE_SESSION_RETIRE_FAILURE {error}"); }
        }
    }

    internal async void QuitNativeSession(int exitCode = 0)
    {
        if (_nativeSessionTransitioning) return;
        CancelNativeManualSave("Native session transition started before the pending manual save could commit.");
        _nativeSessionTransitioning = true;
        _nativePlayer?.XrReleaseGrab();
        try
        {
            await DrainNativeSourceReaders();
            if (DisplayServer.GetName() != "headless")
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            if (_pendingSaveActivation is not null) RejectNativePendingLoad(new OperationCanceledException("Selected load was cancelled by quitting."));
            _nativeScriptStorage?.Controls?.Flush();
            _retiringNativeSession = true;
            RetireNativeSessionBindings();
            PrepareNativeOpenXrExit();
            GD.Print($"OPENNV_NATIVE_SESSION_QUIT prototypes={_nativeNifPrototypes.Count} sourceReaders=drained");
            GetTree().Quit(exitCode);
            GD.Print("OPENNV_NATIVE_SESSION_QUIT_FLAG_SET");
        }
        catch (Exception error)
        {
            _nativeSessionTransitioning = false;
            GD.PushError($"OPENNV_NATIVE_SESSION_QUIT_FAILURE {error}");
            if (exitCode != 0 || DisplayServer.GetName() == "headless") GetTree().Quit(1);
            else ShowNativeSessionTransitionFailure(error.Message);
        }
    }
}
