using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Diagnostics.Performance;


using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.Campaigns.NewVegas.Opening;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.OpenXR;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{

    private void EnableOpenXr()
    {
        _openXr = XRServer.FindInterface("OpenXR");
        if (_openXr is null || !_openXr.IsInitialized())
            throw new InvalidOperationException(
                "OpenXR was requested but no initialized runtime is available. " +
                "Launch with --xr-mode on before --, connect the headset, and verify the active OpenXR runtime.");
        // Godot stereo viewports cannot run native physics object picking.
        // XR controls use their explicit ray/input adapter and GUI projection.
        GetViewport().PhysicsObjectPicking = false;
        GetViewport().UseXR = true;
        // The edges of the desktop picture are smoothed after it is drawn, which smears what a headset shows close to the eye.
        GetViewport().ScreenSpaceAA = Viewport.ScreenSpaceAAEnum.Disabled;
        _nativeXr = new(_configuration)
        {
            BoardRequested = _options.GetValueOrDefault("presentation") == "openxr-hex"
        };
        _nativeXr.Preferences = Gameplay.Settings.TtwVrPreferences.Load(Content.RuntimeLiveContentSource.Current, _settings.Path);
        _nativeXr.MenuRequested = () =>
        {
            if (_nativePlayer?.TapGunMenu(ToggleNativeSessionMenu) != true) ToggleNativeSessionMenu();
        };
        AddChild(_nativeXr);
        Engine.PhysicsTicksPerSecond = _configuration.Simulation.PhysicsTicksPerSecond;
        DisplayServer.WindowSetVsyncMode(DisplayServer.VSyncMode.Disabled);
        GD.Print(
            $"OPENNV_OPENXR_READY interface=OpenXR worldScale={_configuration.Xr.WorldScale} " +
            $"physicsHz={_configuration.Simulation.PhysicsTicksPerSecond}");
    }

    private void QuitOpenXr(int exitCode)
    {
        PrepareNativeOpenXrExit();
        GetTree().Quit(exitCode);
    }

    private void CompleteXrRigProof(IReadOnlyDictionary<string, string> options)
    {
        XrRigLayoutAcceptance.Run(this, options, _configuration);
        GetTree().Quit(0);
    }

}
