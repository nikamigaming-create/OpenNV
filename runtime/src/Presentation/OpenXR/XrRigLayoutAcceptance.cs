using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Gameplay.Settings;

namespace OpenNV.Runtime.Presentation.OpenXR;

internal static class XrRigLayoutAcceptance
{
    private static void CheckMenuTracking(RuntimeCoordinator host)
    {
        var head = new Camera3D();
        host.AddChild(head);
        var canvas = new NativeXrCanvas(head);
        host.AddChild(canvas);
        try
        {
            var panel = canvas.GetNode<MeshInstance3D>("ReadableMenuSurface");
            canvas.Present(true, true, false);
            if (panel.Visible) throw new InvalidOperationException("Menu anchored before tracking.");
            foreach (var yaw in new[] { .7f, -1.2f })
            {
                head.GlobalTransform = new Transform3D(new Basis(Vector3.Up, yaw), new Vector3(yaw, 1.7f, 2));
                canvas.Present(true, true, true);
                var anchor = panel.GlobalTransform;
                if (!panel.Visible || !anchor.Origin.IsEqualApprox(head.GlobalPosition - head.GlobalBasis.Z))
                    throw new InvalidOperationException("Menu missed the tracked head pose.");
                canvas.Point(head, true, false);
                if (!canvas.PointerInside) throw new InvalidOperationException("Menu missed the forward ray.");
                head.GlobalPosition += Vector3.Right;
                canvas.Present(true, true, true);
                if (!panel.GlobalTransform.IsEqualApprox(anchor))
                    throw new InvalidOperationException("Reading moved the menu.");
                canvas.Present(true, true, false);
                if (panel.Visible || canvas.PointerInside)
                    throw new InvalidOperationException("Lost tracking retained a menu target.");
            }
        }
        finally
        {
            canvas.Free();
            head.Free();
        }
    }

    internal static void Run(
        RuntimeCoordinator host,
        IReadOnlyDictionary<string, string> options,
        RuntimeConfiguration configuration)
    {
        CheckMenuTracking(host);
        // Settings are written to a disposable folder, never to the player profile.
        var scratch = Directory.CreateTempSubdirectory("opennv-xr-rig-");
        try
        {
            var path = Path.Combine(scratch.FullName, "override.json");
            var installed = TtwVrValues.Parse(["[VR]", "UI Scale=65%", "Turning=Smooth", "Turn Speed=50"]);
            var settings = new TtwVrPreferences(installed, path);
            if (installed.SmoothDegrees(-1, .2f, .5) != -25 || installed.SmoothDegrees(.1f, .2f, 1) != 0)
                throw new InvalidOperationException("Smooth turn drifted or lost signed frame time.");
            settings.Save(installed with { UiScale = 80, Smooth = false });
            var cold = new TtwVrPreferences(installed, path);
            if (cold.Current.UiScale != 80 || cold.Current.SmoothDegrees(1, .2f, 1) != 0)
                throw new InvalidOperationException("VR settings were lost on reload.");
            cold.Save(installed);
            if (File.Exists(path)) throw new InvalidOperationException("Restoring VR settings masked the profile.");
            CheckRig(host, options, configuration);
        }
        finally
        {
            scratch.Delete(recursive: true);
        }
    }

    private static void CheckRig(RuntimeCoordinator host, IReadOnlyDictionary<string, string> options,
        RuntimeConfiguration configuration)
    {
        var contract = configuration.Xr.Contract;
        var actionMap = ResourceLoader.Load(contract.ActionMapResourcePath)
            ?? throw new InvalidOperationException("OpenNV OpenXR action map could not be loaded.");
        var actionSets = actionMap.Get("action_sets").AsGodotArray();
        if (actionSets.Count != contract.ExpectedActionSetCount)
            throw new InvalidOperationException(
                "OpenNV OpenXR action-map set count disagrees with configuration.");
        var actionSet = actionSets[0].AsGodotObject() as Resource
            ?? throw new InvalidOperationException("OpenNV OpenXR gameplay action set is invalid.");
        var actions = actionSet.Get("actions").AsGodotArray();
        if (actions.Count != contract.ActionNames.Count)
            throw new InvalidOperationException(
                "OpenNV OpenXR action count disagrees with configuration.");
        var actionNames = actions
            .Select(value => value.AsGodotObject() as Resource
                ?? throw new InvalidOperationException("OpenNV OpenXR action is invalid."))
            .Select(action => action.ResourceName)
            .OrderBy(value => value, StringComparer.Ordinal)
            .ToArray();
        var expectedActions = contract.ActionNames
            .OrderBy(value => value, StringComparer.Ordinal)
            .ToArray();
        if (!actionNames.SequenceEqual(expectedActions, StringComparer.Ordinal))
            throw new InvalidOperationException("OpenNV OpenXR action names are incomplete.");
        var interactionProfiles = NativeHold.Keep(actionMap).Get("interaction_profiles").AsGodotArray()
            .Select(value => value.AsGodotObject() as Resource
                ?? throw new InvalidOperationException(
                    "OpenNV OpenXR interaction profile is invalid."))
            .Select(profile => profile.Get("interaction_profile_path").AsString())
            .OrderBy(value => value, StringComparer.Ordinal)
            .ToArray();
        var expectedProfiles = contract.InteractionProfilePaths
            .OrderBy(value => value, StringComparer.Ordinal)
            .ToArray();
        if (!interactionProfiles.SequenceEqual(expectedProfiles, StringComparer.Ordinal))
            throw new InvalidOperationException(
                "OpenNV OpenXR interaction profile set is incomplete.");

        CheckLiveRig(host, options, configuration, actionNames, interactionProfiles, actionSets.Count);
    }

    // The same rig EnableOpenXr installs for play, without a headset or cell.
    private static void CheckLiveRig(RuntimeCoordinator host, IReadOnlyDictionary<string, string> options,
        RuntimeConfiguration configuration, string[] actionNames, string[] interactionProfiles, int actionSetCount)
    {
        var read = typeof(NativeXrActions)
            .GetFields(System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.NonPublic)
            .Where(field => field.Name is not nameof(NativeXrActions.Head) and not nameof(NativeXrActions.DefaultPose))
            .Select(field => ((StringName)field.GetValue(null)!).ToString()).ToArray();
        var unbound = read.Except(actionNames, StringComparer.Ordinal).ToArray();
        if (read.Length == 0 || unbound.Length != 0)
            throw new InvalidOperationException($"The live rig reads unbound XR actions: {string.Join(", ", unbound)}.");

        var rig = new NativeXrRig(configuration);
        host.AddChild(rig);
        try
        {
            if (!rig.Origin.Current || rig.Origin.GetParent() != rig || rig.Camera.GetParent() != rig.Origin ||
                !Mathf.IsEqualApprox(rig.Origin.WorldScale, configuration.Xr.WorldScale))
                throw new InvalidOperationException("The live XR origin, head or world scale is not owned by the rig.");
            foreach (var (controller, tracker, pose) in new[]
            {
                (rig.LeftGrip, "left_hand", "grip"), (rig.RightGrip, "right_hand", "grip"), (rig.RightAim, "right_hand", "aim"),
            })
                if (controller.GetParent() != rig.Origin || controller.Tracker != tracker || controller.Pose != pose ||
                    !actionNames.Contains(pose, StringComparer.Ordinal))
                    throw new InvalidOperationException($"The live XR {tracker} {pose} pose is not bound.");
            // Without tracked poses the rig must not feed the shared player any intent.
            for (var frame = 0; frame < configuration.Xr.EyeHeightCalibrationTrackedFrames + 1; frame++)
                rig._Process(1.0 / configuration.Simulation.PhysicsTicksPerSecond);
            if (rig.TrackedFrames != 0 || rig.Movement != Vector2.Zero || rig.JumpRequested || rig.Sprint || rig.WorldPointer || rig.SnapTurns != 0)
                throw new InvalidOperationException("An untracked XR rig supplied player input.");

            if (options.TryGetValue("report", out var reportPath))
                RuntimeCoordinator.WriteReport(reportPath, new
                {
                    schema = "opennv-openxr-rig/v4",
                    status = "pass",
                    evidenceLevel = "live-rig-layout-only",
                    hardwareHeadsetValidated = false,
                    configurationSha256 = configuration.Sha256,
                    actionMap = configuration.Xr.Contract.ActionMapResourcePath,
                    actionSets = actionSetCount,
                    actionNames,
                    actionsReadByRig = read,
                    interactionProfiles,
                    rig = rig.State,
                });
        }
        finally { rig.Free(); }
        GD.Print($"OPENNV_OPENXR_RIG_PASS menuTracking=acquire,hold,recover rig=live actionsRead={read.Length} " +
            $"untrackedInput=refused worldScale={configuration.Xr.WorldScale}");
    }
}
