using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Diagnostics.Performance;


using OpenNV.Runtime.Content;
using OpenNV.Runtime.InputSystem;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.Campaigns.NewVegas.Opening;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Gameplay.Settings;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator : Node3D
{
    private const string DefaultNewVegasOpeningSavePath =
        "user://saves/new-vegas-opening-v1.json";

    private static readonly HashSet<string> DirectPreparedContentOptions = new(
        new[]
        {
            "capture-root",
            "cell-recipe",
            "flat-controls-proof",
            "gameplay-proof",
            "gameplay-reload-proof",
            "new-game",
            "opening-character-video",
            "opening-proof",
            "open-proof-door",
            "pipboy-visual-proof",
            "pipboy-screenshot",
            "pool-proof",
            "portal-proof",
            "quit-after-load",
            "report",
            "route-travel-proof",
            "xr-simulator-proof",
            "world-interaction-proof",
        },
        StringComparer.OrdinalIgnoreCase);

    private Dictionary<string, string> _options = new(StringComparer.OrdinalIgnoreCase);
    private RuntimeConfiguration _configuration = null!;
    private RuntimeSettingsState _settings = null!;
    private NativeGameInstallation? _nativeInstallation;
    private XRInterface? _openXr;
    private LoadingScreen? _loadingScreen;
    private string? _acceptedOpeningMenuAction;
    private ulong _loadingStartedMilliseconds;
    private ulong _loadingPhaseStartedMilliseconds;
    private string? _loadingPhase;

    public override void _Ready()
    {
        World.Cells.NativeWorkerClasses.Prepare();
        Content.FalloutPackageParts.Observer ??= (package, part) => GD.Print($"OPENNV_PACKAGE_PART_DIVERGENCE package={package} {part}");
        AddChild(new Formats.Gamebryo.RuntimeNifApplicationClock());
        _flight = Presentation.FreeFlight.Attach(this, () => _nativePlayer is not null && !GetTree().Paused, () => GroundWholeAroundPlayer);
        BeginLoadingScreen("Starting OpenNV");
        Callable.From(StartRuntimeAfterLoadingFrame).CallDeferred();
    }

    private async void StartRuntimeAfterLoadingFrame()
    {
        if (_loadingScreen is not null)
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        StartRuntime();
    }

    private void StartRuntime()
    {
        try
        {
            _configuration = RuntimeConfiguration.Load();
            _options = _nextSessionOptions ?? ParseOptions(OS.GetCmdlineUserArgs());
            RuntimeLaunchValidator.NormalizePresentation(_options);
            if (_options.ContainsKey("fullscreen") && DisplayServer.GetName() != "headless")
                GetWindow().Mode = Window.ModeEnum.Fullscreen;
            _continueAfterRestart = _nextSessionContinue;
            _pauseAfterCheckpointLoad = _nextSessionPauseAfterCheckpointLoad;
            _pendingCheckpointRestore = _nextSessionCheckpoint;
            _pendingSaveActivation = _nextSessionActivation;
            _nextSessionActivation = null;
            _sessionLoadFailure = _nextSessionLoadFailure;
            _nextSessionLoadFailure = null;
            _nextSessionOptions = null;
            _nextSessionContinue = false;
            _nextSessionPauseAfterCheckpointLoad = false;
            _nextSessionCheckpoint = null;
            if (_options.TryGetValue("parity-channel", out var parityChannel))
                EnableParityPublisher(parityChannel, _options.GetValueOrDefault("parity-capture"));
            else if (_options.ContainsKey("parity-capture"))
                throw new ArgumentException("--parity-capture requires --parity-channel.");
            var launch = RuntimeLaunchRequest.Create(_options);
            if (!_options.ContainsKey("parity-channel") && !_options.ContainsKey("parity-capture"))
                Presentation.Speech.RuntimeVoiceStudio.Start(this);
            if (_options.TryGetValue("data-root", out var dataRoot))
            {
                _nativeInstallation = NativeGameInstallation.Detect(dataRoot);
                RuntimeLaunchValidator.ValidateInstallation(_options, _nativeInstallation);
                if (_nativeInstallation.Game is NativeGame.Fallout3 or NativeGame.FalloutNewVegas)
                    ConfigureSelectedContent(
                        dataRoot,
                        RequireOption(_options, "campaign"));
                else
                    RuntimeLiveContentSource.Clear();
            }
            else
            {
                _nativeInstallation = null;
                RuntimeLiveContentSource.Clear();
            }
            _settings = RuntimeSettingsState.Load(
                _options.TryGetValue("settings-path", out var settingsPath)
                    ? settingsPath
                    : null);
            DesktopInputMap.Configure(_configuration.Player.DesktopInput);
            if (_options.TryGetValue("live-harness", out var harnessDirectory))
            {
                var harness = new Diagnostics.Parity.RuntimeLiveHarness();
                harness.Configure(harnessDirectory, CaptureParityFrame, () => CaptureNativeDriveState(), () => _nativePluginStack,
                    () => CaptureNativeDriveState(false), () => (ParityStateKey, _parityObservations.Coverage().EventOrdinal),
                    CaptureNativePerformanceContext, CaptureNativePlayerDriveState);
                harness.ConfigureBot(ObserveNativeBot, FindNativeNavigationRoute,
                    () => (_nativePlayer ?? throw new InvalidOperationException("Bot look has no active native player.")).FlatMouseLookScale,
                    Enum.Parse<Key>(_configuration.Player.DesktopInput.MoveForward.PhysicalKey),
                    Enum.Parse<Key>(_configuration.Player.DesktopInput.Activate.PhysicalKey),
                    ApplyNativeBotSimulatorInput, () => _botSimulatorInput?.Pump(), AdvanceNativeReferenceApproachRoute, CancelNativeBotRoute,
                    NativeBotPlanningProgress);
                harness.ConfigureCheckpoints(CreateNativeCheckpoint, LoadNativeCheckpoint,
                    () => _nativeSessionTransitioning || _nativeManualSaves.Pending,
                    () => _restoredNativeCheckpoint,
                    id => RequestNativeManualSave(RuntimeManualSaveOrigin.DiagnosticCheckpoint, id),
                    id => _nativeManualSaves.History.SingleOrDefault(receipt => receipt.Slot == id));
                harness.ConfigureRig(ResolveNativeRigReference, ControlNativeRig);
                harness.ConfigureCampaign(ObserveNativeCampaign, _configuration.Player.DesktopInput.Save.Action,
                    _configuration.Player.DesktopInput.Cancel.Action, _configuration.Player.DesktopInput.PipBoy.Action);
                AddChild(harness);
                LiveHarness = harness;
            }
            RenderingServer.SetDefaultClearColor(_configuration.Renderer.BackgroundColorRgba.Color());
            Engine.PhysicsTicksPerSecond = _configuration.Simulation.PhysicsTicksPerSecond;
            // After one slow picture the clock may catch up by a few steps, not by so many that the next one is slow as well.
            Engine.MaxPhysicsStepsPerFrame = 5;
            var performanceReportPath = _options.TryGetValue(
                "perf-report",
                out var configuredPerformanceReportPath)
                ? ValidatePerformanceReportPath(configuredPerformanceReportPath)
                : null;
            var performanceObserver = new RuntimePerformanceObserver();
            performanceObserver.Configure(
                _configuration.Performance,
                RuntimeConfiguration.ExpectedSchema,
                _configuration.Sha256,
                performanceReportPath);
            AddChild(performanceObserver);
            if (launch.LoadingTitle is not null)
                _loadingScreen?.SetTitle(launch.LoadingTitle);
            RuntimeLaunchValidator.ValidatePreflight(_options);
            if (_options.ContainsKey("vr") && !_options.ContainsKey("launcher"))
                EnableOpenXr();
            if (_options.ContainsKey("launcher"))
            {
                LoadGodotLauncher();
                return;
            }
            if (_options.ContainsKey("xr-rig-proof"))
            {
                CompleteXrRigProof(_options);
                return;
            }
            RuntimeLaunchValidator.ValidateContent(_options, launch);

            if (TryDispatchLaunch(launch))
                return;

            throw new ArgumentException(
                "Use --launcher or select a live --data-root, --campaign and --save-path.");
        }
        catch (Exception exception)
        {
            if (_pendingSaveActivation is not null) RejectNativePendingLoad(exception);
            GD.PushError($"OPENNV_GODOT_RUNTIME_FAIL {exception}");
            GetTree().Quit(1);
        }
    }

    private void BeginLoadingScreen(string status)
    {
        if (_loadingPhase is null)
            _loadingStartedMilliseconds = _loadingPhaseStartedMilliseconds = Time.GetTicksMsec();
        if (_loadingScreen is null && DisplayServer.GetName() != "headless")
        {
            _loadingScreen = new LoadingScreen();
            _loadingScreen.Configure(status);
            AddChild(_loadingScreen);
        }
        SetLoadingStatus(status);
    }

    private void SetLoadingStatus(string status)
    {
        if (_loadingPhase == status) return;
        CompleteLoadingPhase();
        _loadingPhase = status;
        _loadingPhaseStartedMilliseconds = Time.GetTicksMsec();
        GD.Print($"OPENNV_LOAD_STATUS {status}");
        _loadingScreen?.SetStatus(status);
        _nativeLoadingProgress?.SetStatus(status);
    }

    private void CompleteLoadingPhase()
    {
        if (_loadingPhase is null) return;
        GD.Print($"OPENNV_LOAD_PHASE phase={_loadingPhase} elapsedMs={Time.GetTicksMsec() - _loadingPhaseStartedMilliseconds}");
    }

    private void DismissLoadingScreen()
    {
        var loading = _loadingScreen;
        _loadingScreen = null;
        if (_loadingPhase is not null)
        {
            CompleteLoadingPhase();
            GD.Print($"OPENNV_LOAD_COMPLETE elapsedMs={Time.GetTicksMsec() - _loadingStartedMilliseconds}");
            _loadingPhase = null;
        }
        if (loading is null)
            return;
        var remainingSeconds = _options.ContainsKey("fo1-gameplay-demo") ||
            _options.ContainsKey("fo1-new-game-demo")
            ? 1.0
            : 0.0;
        if (remainingSeconds <= 0.0 || _options.ContainsKey("capture-root"))
        {
            loading.QueueFree();
            return;
        }
        var timer = GetTree().CreateTimer(remainingSeconds);
        timer.Timeout += loading.QueueFree;
    }

    internal async Task WaitForLoadingScreenDismissal()
    {
        while (GetNodeOrNull<LoadingScreen>("LiveRetailLoadingScreen") is { } loading &&
               GodotObject.IsInstanceValid(loading) &&
               !loading.IsQueuedForDeletion())
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
    }

    private static string ResolveRuntimePath(string path) =>
        path.StartsWith("res://", StringComparison.Ordinal) ||
        path.StartsWith("user://", StringComparison.Ordinal)
            ? ProjectSettings.GlobalizePath(path)
            : Path.GetFullPath(path);

    private static string ValidatePerformanceReportPath(string path)
    {
        if (string.IsNullOrWhiteSpace(path) || path == "true")
            throw new ArgumentException("--perf-report requires an explicit JSON output path.");
        string resolved;
        try
        {
            resolved = ResolveRuntimePath(path);
        }
        catch (Exception exception) when (
            exception is ArgumentException or NotSupportedException or PathTooLongException)
        {
            throw new ArgumentException("--perf-report path syntax is invalid.", exception);
        }
        if (!string.Equals(Path.GetExtension(resolved), ".json", StringComparison.OrdinalIgnoreCase) ||
            string.IsNullOrWhiteSpace(Path.GetFileNameWithoutExtension(resolved)))
            throw new ArgumentException("--perf-report requires a .json output file.");
        return resolved;
    }

    private void WriteStartupReport(string reportPath)
    {
        WriteReport(reportPath, new
        {
            schema = "opennv-godot-startup/v1",
            status = "experimental",
            playable = false,
            playableSandbox = true,
            openXrLaunchable = true,
            openXrHardwareValidated = false,
            engine = Engine.GetVersionInfo()["string"].AsString(),
            renderer = "forward_plus",
            configurationSchema = RuntimeConfiguration.ExpectedSchema,
            configurationSha256 = _configuration.Sha256,
        });
    }

    internal static void WriteReport(string reportPath, object report)
    {
        var fullReportPath = Path.GetFullPath(reportPath);
        Directory.CreateDirectory(Path.GetDirectoryName(fullReportPath)!);
        File.WriteAllText(fullReportPath, JsonSerializer.Serialize(report, new JsonSerializerOptions
        {
            WriteIndented = true,
        }) + System.Environment.NewLine);
    }

    private static Dictionary<string, string> ParseOptions(string[] arguments)
    {
        var result = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        // Opening the installed executable from Explorer has no user arguments.
        // Explicit command lines still go through the normal preflight checks.
        if (arguments.Length == 0)
        {
            result.Add("launcher", "true");
            if (OperatingSystem.IsWindows())
                result.Add("profile-root", ProjectSettings.GlobalizePath("user://vanilla"));
        }
        for (var index = 0; index < arguments.Length; index++)
        {
            var argument = arguments[index];
            if (!argument.StartsWith("--", StringComparison.Ordinal))
                throw new ArgumentException($"Unexpected runtime argument: {argument}");
            var name = argument[2..];
            var value = index + 1 < arguments.Length && !arguments[index + 1].StartsWith("--", StringComparison.Ordinal)
                ? arguments[++index]
                : "true";
            result.Add(name, value);
        }
        return result;
    }

    internal static string RequireOption(IReadOnlyDictionary<string, string> options, string name) =>
        options.TryGetValue(name, out var value)
            ? value
            : throw new ArgumentException($"Missing required --{name} option.");

    private static float[] Vector(Vector3 value) => [value.X, value.Y, value.Z];

    private readonly record struct DoorTraversalProof(
        bool FloorHit,
        float FloorY,
        Vector3 FloorNormal,
        string FloorCollider,
        bool FloorOwnedCellCollision,
        bool FloorWithinProbe,
        bool FloorWalkable,
        bool ClosedHit,
        bool ClosedHitDoor,
        bool OpenHit,
        bool OpenBlockedByPortalDoor,
        bool ProjectilePortalClear,
        bool CapsuleWalkForward,
        bool CapsuleWalkBackward,
        bool CapsuleWalkThrough,
        int LinkedCells,
        float? MaximumPortalAlignmentErrorMeters,
        IReadOnlyList<PortalTraversalProof> Portals);

    private readonly record struct PortalTraversalProof(
        string FromDoorReferenceFormId,
        string? ToDoorReferenceFormId,
        string TraversalMode,
        bool ClosedHit,
        bool ClosedHitDoor,
        bool OpenBlockedByPortalDoor,
        bool OpenRayPortalClear,
        bool ProjectilePortalClear,
        bool FloorHit,
        bool FloorWalkable,
        float FloorY,
        bool FloorOwnedCellCollision,
        bool? CapsuleWalkForward,
        bool? CapsuleWalkBackward,
        bool? CapsuleWalkThrough)
    {
        internal bool Passed =>
            ClosedHit &&
            ClosedHitDoor &&
            !OpenBlockedByPortalDoor &&
            OpenRayPortalClear &&
            ProjectilePortalClear &&
            FloorHit &&
            FloorWalkable &&
            FloorOwnedCellCollision &&
            (TraversalMode == "xtel-activation"
                ? CapsuleWalkForward is null &&
                    CapsuleWalkBackward is null &&
                    CapsuleWalkThrough is null
                : TraversalMode == "continuous-aperture" &&
                    CapsuleWalkForward is true &&
                    CapsuleWalkBackward is true &&
                    CapsuleWalkThrough is true);
    }
}
