using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator : IFalloutScriptEngine
{
    private RuntimeNativeScriptShots? _nativeScriptShots;
    // Chest height, where somebody holds the weapon they are told to fire.
    private const float ShoulderMetres = 1.35f;

    private FalloutFormKey NativePlayerReference => _nativePluginStack!.RuntimeFormKey(0x14);
    private RuntimeNativeActorCombat? NativeScriptActor(FalloutFormKey reference) =>
        RuntimeNativeActorCombat.Find(_nativeReferencePresentation?.Nodes.GetValueOrDefault(reference));

    double? IFalloutScriptEngine.Ask(string question, FalloutFormKey target, FalloutFormKey? form, double number)
    {
        var player = target == NativePlayerReference;
        return question switch
        {
            "getscale" => 1,
            "isplayermovingintonewspace" => _nativeDoorLoading ? 1 : 0,
            "isplayergrabbedref" => _nativePlayer?.GrabbedNode is { } held && _nativeReferenceEvents?.CollisionReference(held.GetInstanceId()) == target ? 1 : 0,
            "getanimaction" => player ? _nativePlayer?.ScriptAnimationAction ?? -1 : NativeScriptActor(target)?.ScriptAnimationAction ?? -1,
            "isidleplaying" => NativeScriptActor(target)?.IdlePlaying == true ? 1 : 0,
            "getplayercontrolsdisabled" => _nativePlayer?.ControlsDisabled((int)number) == true ? 1 : 0,
            "isincriticalstage" => (_nativeReferences!.ScriptFact(FalloutScriptFactKind.CriticalStage, target)?.Number ?? 0) == number ? 1 : 0,
            "ispc1stperson" => _nativePlayer?.ThirdPersonActive == true ? 0 : 1,
            "getlineofsight" => form is { } seen && NativeSees(target, seen) ? 1 : 0,
            "isplayeractionactive" => number switch { 3 or 1 => _nativePlayer?.ScriptAnimationAction == 2 ? 1 : 0, 6 => _nativePlayer?.IsOnFloor() == false ? 1 : 0, _ => 0 },
            "getfriendhit" => _nativeReferences!.FriendlyHits.Count(target, form),
            "getislockbroken" => _nativeReferences!.LockBroken(target) ? 1 : 0,
            "haseffectshader" => form is { } shader && NativeScriptNode(target) is { } shown && RuntimeNativeEffectShader.Shows(shown, shader) ? 1 : 0,
            "isanimplayingex" => NativeMovementShown(target, (int)number),
            "getkillingblowlimb" => _nativeReferences?.Get(target).Injury is { Dead: true, LastPart: { } limb } ? limb : -1,
            "ispcsleeping" => NativeSleeping ? 1 : 0,
            "getpcsleephours" => NativeSleepHours,
            "getlastplayeraction" => _nativePlayer?.ScriptAnimationAction == 2 ? 3 : 0,
            "getcasinowinningslevel" or "getcasinowinningstage" => form is { } casino ? _nativeOpeningStageDriver!.CasinoWinningsLevel(casino) : 0,
            "getradiationlevel" => player && _nativePlayer is { } exposed ? _nativeOpeningStageDriver!.RadiationFelt(exposed.RadiationLevel) : 0,
            "istimepassing" => NativeSleeping ? 1 : 0,
            "whichservicemenu" => _nativeOpeningStageDriver?.LastService ?? 0,
            "getvatsrightareafree" or "getvatsrighttargetvisible" => NativeRoomBeside(target, Vector3.Right),
            "getvatsleftareafree" or "getvatslefttargetvisible" => NativeRoomBeside(target, Vector3.Left),
            "getvatsfrontareafree" or "getvatsfronttargetvisible" => NativeRoomBeside(target, Vector3.Forward),
            "getvatsbackareafree" or "getvatsbacktargetvisible" => NativeRoomBeside(target, Vector3.Back),
            _ => _nativeOpeningStageDriver!.AskScriptQuestion(question, target, form, number),
        };
    }

    // How far one can go from somebody to one side before something stands in the way, in the games' own measure.
    private double NativeRoomBeside(FalloutFormKey who, Vector3 side)
    {
        const float Furthest = 512;
        var units = _configuration.World.GameUnitsToMeters;
        if ((who == NativePlayerReference ? _nativePlayer : _nativeReferencePresentation?.Nodes.GetValueOrDefault(who)) is not { } body) return 0;
        var from = body.GlobalPosition + Vector3.Up * ShoulderMetres;
        var to = from + body.GlobalBasis.Orthonormalized() * side * Furthest * units;
        var query = NativeRays.Between(from, to);
        if (body is CollisionObject3D own) query.Exclude = [own.GetRid()];
        var hit = body.GetWorld3D().DirectSpaceState.IntersectRay(NativeHold.Keep(query));
        return hit.Count == 0 ? Furthest : from.DistanceTo((Vector3)hit["position"]) / units;
    }

    bool IFalloutScriptEngine.Do(string operation, FalloutFormKey target, IReadOnlyList<FalloutFormKey> forms, IReadOnlyList<double> numbers)
    {
        var world = _nativeReferences ?? throw new InvalidOperationException("A script command has no world.");
        var units = _configuration.World.GameUnitsToMeters;
        var player = target == NativePlayerReference;
        switch (operation)
        {
            case "setpcsleephours":
                SleepNativeByScript((int)numbers[0]);
                return true;
            case "wakeuppc":
                WakeNativePlayer();
                return true;
            case "forceterminalback":
                _nativeTerminalMenu?.ForceBack();
                return true;
            case "openteammatecontainer":
                OpenNativeInventory(target);
                return true;
            case "fireweapon":
                if (!NativeScriptSceneHolds(target)) return true;
                NativeScriptShots.Fire(forms[0], target, 1, () => NativeScriptAim(target));
                return true;
            case "useweapon":
                if (!NativeScriptSceneHolds(target)) return true;
                NativeScriptShots.Fire(forms[0], target, Math.Max(1, (int)numbers[0]), () =>
                {
                    var from = NativeScriptAim(target).From;
                    return (from, NativeScriptPoint(forms[2]) - from);
                });
                return true;
            case "pushactoraway":
                var from = NativeScriptPoint(target);
                if (forms[0] == NativePlayerReference) _nativePlayer?.ShoveAway(from, (float)numbers[0]);
                else NativeScriptActor(forms[0])?.ShoveAway(from, (float)numbers[0]);
                return true;
            case "setrumble":
                foreach (var pad in Input.GetConnectedJoypads())
                    Input.StartJoyVibration(pad, (float)Math.Clamp(numbers[0], 0, 1), (float)Math.Clamp(numbers[1], 0, 1), (float)Math.Clamp(numbers[2], 0, 60));
                return true;
            case "setcriticalstage":
                world.SetScriptFact(FalloutScriptFactKind.CriticalStage, target, numbers[0]);
                NativeScriptActor(target)?.ShowCriticalStage();
                return true;
            // Between frames, when no script of theirs is still running on the body that goes.
            case "resurrectactor" or "redraw":
                Callable.From(() => _nativeReferencePresentation?.Redraw(target)).CallDeferred();
                return true;
            case "setsecuritronexpression":
                if (NativeScriptNode(forms[0]) is { } securitron) _nativeReferencePresentation!.ShowSecuritronFace(forms[0], securitron);
                return true;
            case "setscale":
                if (NativeScriptNode(target) is { } sized) RuntimeNativeReferencePresentation.Resize(sized, numbers[0]);
                return true;
            case "damageobject":
                if (NativeScriptNode(target)?.GetChildren().OfType<RuntimeNativeDestructible>().FirstOrDefault() is not { } broken) return false;
                broken.Hit((float)numbers[0], null);
                return true;
            case "playmagicshadervisuals":
                if (NativeScriptNode(target) is { } lit) RuntimeNativeEffectShader.Play(lit, FalloutEffectShader.Read(_nativePluginStack!, forms[0]), numbers.Count == 0 ? -1 : numbers[0]);
                return true;
            case "stopmagicshadervisuals":
                if (NativeScriptNode(target) is { } dimmed) RuntimeNativeEffectShader.Stop(dimmed, forms[0]);
                return true;
            case "setactoralpha":
                if (NativeScriptNode(target) is { } faded)
                    foreach (var part in faded.FindChildren("*", "", true, false).OfType<GeometryInstance3D>()) part.Transparency = 1 - (float)Math.Clamp(numbers[0], 0, 1);
                return true;
            case "fadesfx":
                NativeSoundHush.Begin(this, (float)numbers[0]);
                return true;
            case "remapwatertype":
                Presentation.Rendering.NativeWaterMaterial.Refresh(_nativePluginStack!, RuntimeLiveContentSource.Current!);
                return true;
            case "setglobaltimemultiplier":
                Engine.TimeScale = Math.Clamp(numbers[0], .05, 10);
                return true;
            case "exitgame":
                CallDeferred(Node.MethodName.SetProcess, false);
                GetTree().CallDeferred(SceneTree.MethodName.Quit);
                return true;
            case "attachashpile":
                AttachNativeAshPile(target, numbers.Count == 0 ? 1 : numbers[0]);
                return true;
            case "attachashpileex":
                AttachNativeAshPile(target, 1, forms.Count == 0 ? null : forms[0]);
                return true;
            case "pushobject":
                PushNativeObject(target, forms.Count == 0 ? null : forms[0], numbers);
                return true;
            case "showsleepwaitmenu":
                OpenNativeRest(null, rough: numbers[0] != 0);
                return true;
            case "stopidle":
                NativeScriptActor(target)?.StopIdle();
                return true;
            case "togglepipboylight":
                _nativePlayer?.SetPipBoyLight(numbers.Count == 0 ? null : numbers[0] != 0);
                return true;
            case "drop" or "dropme": return DropByScript(operation, target, forms, numbers);
            default: return _nativeOpeningStageDriver!.DoScriptCommand(operation, target, forms, numbers);
        }
    }

    private Node3D? NativeScriptNode(FalloutFormKey reference) => reference == NativePlayerReference ? _nativePlayer :
        _nativeReferencePresentation?.Nodes.GetValueOrDefault(reference);

    // Eye to body with nothing solid between them.
    private bool NativeSees(FalloutFormKey from, FalloutFormKey to)
    {
        if (!NativeScriptSceneHolds(from) || !NativeScriptSceneHolds(to)) return false;
        var ray = NativeRays.Between(NativeScriptPoint(from) + Vector3.Up * .5f, NativeScriptPoint(to), _configuration.Player.CollisionMask);
        ray.Exclude = [.. new[] { NativeScriptNode(from), NativeScriptNode(to) }.OfType<Node3D>().SelectMany(node =>
            node.FindChildren("*", "", true, false).Prepend(node)).OfType<CollisionObject3D>().Select(body => body.GetRid())];
        using var hit = GetViewport().World3D.DirectSpaceState.IntersectRay(NativeHold.Keep(ray));
        return hit.Count == 0;
    }

    private RuntimeNativeScriptShots NativeScriptShots
    {
        get
        {
            if (IsInstanceValid(_nativeScriptShots) && _nativeScriptShots is { } ready) return ready;
            _nativeScriptShots = new(_nativePluginStack!, _nativeReferences!, RuntimeLiveContentSource.Current!, _configuration.World.GameUnitsToMeters,
                _configuration.Player.CollisionMask | _configuration.Player.CollisionLayer, NativeCombatContext)
            { Name = "NativeScriptShots" };
            AddChild(_nativeScriptShots);
            return _nativeScriptShots;
        }
    }

    // A weapon goes off only where the player could see or hear it, as everything else out of reach stands still.
    private bool NativeScriptSceneHolds(FalloutFormKey reference) => !_nativeDoorLoading && _nativeCurrentCellRoot is not null &&
        (reference == NativePlayerReference || _nativeReferences!.IsEnabled(reference) && NativeCollisionResident(NativeScriptPoint(reference)));

    private Vector3 NativeScriptPoint(FalloutFormKey reference)
    {
        if (reference == NativePlayerReference) return _nativePlayer!.GlobalPosition + Vector3.Up;
        if (NativeScriptActor(reference) is { } actor) return actor.BodyPoint;
        var at = _nativeReferences!.PlacementNow(reference).Position;
        return new Vector3(at[0], at[2], -at[1]) * _configuration.World.GameUnitsToMeters;
    }

    private (Vector3 From, Vector3 Way) NativeScriptAim(FalloutFormKey reference)
    {
        if (reference == NativePlayerReference) return (_nativePlayer!.GlobalPosition + Vector3.Up * ShoulderMetres, -_nativePlayer.GlobalBasis.Z);
        var actor = NativeScriptActor(reference);
        var aim = RuntimeNativeScriptShots.Along(_nativeReferences!.PlacementNow(reference), _configuration.World.GameUnitsToMeters, 0);
        // From in front of the body, so that nobody shoots themself.
        return actor is null ? aim : (actor.BodyPoint + aim.Way * .6f, aim.Way);
    }

    // What is left of somebody burnt away: the pile stands where they fell, and searching it searches them.
    private void AttachNativeAshPile(FalloutFormKey actor, double kind, FalloutFormKey? asked = null)
    {
        var world = _nativeReferences!;
        var records = _nativePluginStack!;
        var pile = asked is { } named ? records.GetEffective(named) : records.EffectiveRecords("ACTI").FirstOrDefault(record => record.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID").Data is { IsEmpty: false } id &&
            FalloutDialogueTopic.Text(id.Span).Equals(kind == 2 ? "DefaultAshPile2" : "DefaultAshPile1", StringComparison.OrdinalIgnoreCase)) ??
            throw new NotSupportedException("This game has no pile of ash.");
        var placed = records.RuntimeFormKey(world.Place(pile.FormKey, world.PlacementNow(actor)));
        world.SetScriptFact(FalloutScriptFactKind.AshPile, placed, 0, actor);
    }

    private FalloutImageSpace? NativeScriptedImageSpace(FalloutFormKey cell) =>
        _nativeReferences?.ScriptFact(FalloutScriptFactKind.CellImageSpace, cell)?.Form is { } form ? FalloutImageSpaceReader.Read(_nativePluginStack!.GetEffective(form)) : null;

    private bool DropByScript(string operation, FalloutFormKey target, IReadOnlyList<FalloutFormKey> forms, IReadOnlyList<double> numbers)
    {
        // Only what the player carries has a body to fall with. Somebody else's things stay with them, and the script is told so.
        if (target != NativePlayerReference || forms.Count != 1) return false;
        if (_nativeInventory.Item(forms[0]) is not { } held || held.Count <= 0) return true;
        DropNativeInventoryItem(forms[0], 0, Math.Clamp(numbers.Count == 0 ? 1 : (int)numbers[0], 1, _nativeInventory.Instances(forms[0])[0].Extra.Count), _nativeInventory.Revision);
        return true;
    }
}
