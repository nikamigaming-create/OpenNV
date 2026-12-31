using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

/// <summary>People who look after what is theirs: they fetch back what was taken and send strangers out of their homes.</summary>
internal sealed partial class RuntimeNativeActorCombat
{
    private FalloutTheftClaim? _claim;
    private FalloutAggroRadiusWarning? _trespass;
    private double _nextPropertyLook, _propertySeconds;
    private string? _claimWalk, _propertyError;
    private double _propertyRest;

    internal bool MindsProperty => _claim is not null || _trespass is not null;

    /// <summary>Sends somebody after the player to get their things back. False when they are in no state to go.</summary>
    internal static bool SendAfterThief(FalloutFormKey who, FalloutFormKey owner)
    {
        if (PresentAs(who) is not { } sent ||
            sent.Dead || sent.HeldStill || sent.Lifeless || sent._context is null || sent._propertyRest > 0 || sent._state.Engagement is not null) return false;
        sent._claim ??= new(owner);
        return true;
    }

    // True while going after a thief or sending a stranger out is all they do.
    private bool AdvanceProperty(RuntimeNativePlayer? player, double delta)
    {
        if (_state.Engagement is not null || player is not { CollisionResident: true } || (_propertyRest -= delta) > 0)
        {
            LeaveBe();
            return false;
        }
        try
        {
            if (_claim is null) LookForStrangers(player, delta);
            if (!MindsProperty) return false;
            _state.EndInvestigation();
            if (_context!.DialogueBusy?.Invoke(_state.Reference) == true) return true;
            var away = _actor.GlobalPosition.DistanceTo(player.GlobalPosition);
            if (_claim is { } claim)
            {
                PrepareMovement();
                var reach = Math.Max(1.5f, _radius * 2 + .5f);
                var (next, outcome) = claim.Advance(delta, away, reach);
                _claim = next;
                if (outcome == FalloutClaimOutcome.Follows)
                {
                    GoAfter(player.GlobalPosition, reach, delta);
                    return true;
                }
                LeaveBe();
                _world.ClaimEnded?.Invoke(_state.Reference, claim.Owner, outcome == FalloutClaimOutcome.Reaches);
                return _state.Engagement is null;
            }
            var (warning, attack) = _trespass!.Advance(delta, _records.NumericSettings.Float("fWarningTimer"), (int)_records.NumericSettings.Read("iGuardWarnings"));
            if (attack)
            {
                TurnOnStranger();
                return false;
            }
            if (warning.Warnings > _trespass.Warnings) WarnStranger(warning.Warnings);
            _trespass = warning;
            PrepareMovement();
            StopPackageMotion();
            Activity.SetAlerted(true);
            Activity.SetMovement(false, false);
            TurnToward(player.GlobalPosition, delta);
            MoveActor(Vector3.Zero, delta);
            Stand(PropertyClip("locomotion/mtidle", "mtidle"), delta);
            return true;
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException or KeyNotFoundException)
        {
            // What cannot be told just now may be plain a little later.
            _propertyRest = 10;
            LeaveBe();
            if (_propertyError != error.Message) GD.PushWarning($"OPENNV_PROPERTY_UNBOUND reference={_state.Reference} {error.Message}");
            _propertyError = error.Message;
            return false;
        }
    }

    private void LookForStrangers(RuntimeNativePlayer player, double delta)
    {
        if ((_nextPropertyLook -= delta) > 0) return;
        _nextPropertyLook = .5;
        var held = PackagePlayerCell is { } cell && cell == _world.Placement(_state.Reference).Cell ? _world.ClosedToPlayer(cell, form => _context!.Globals.Get(form)) : null;
        if (held is not { } place || !_world.MindsVisitor(_state.Reference, place) ||
            CombatActors.Any(other => other != this && other._trespass is not null) ||
            // Where somebody keeps shop everybody may come in.
            CombatActors.Any(other => !other.Dead && _world.KeepsShop(other._state.Reference, place)))
        {
            if (_trespass is not null) LeaveBe();
            if (_world.ScriptFact(FalloutScriptFactKind.TrespassWarnings, _state.Reference) is not null) _world.ForgetScriptFact(FalloutScriptFactKind.TrespassWarnings, _state.Reference);
            return;
        }
        if (_trespass is not null || player.ModalInput || !Notices(_records.RuntimeFormKey(0x14))) return;
        _trespass = new(_records.RuntimeFormKey(0x14), RemainingSeconds: _records.NumericSettings.Float("fWarningTimer"));
        _propertySeconds = 0;
        WarnStranger(1);
    }

    private void WarnStranger(int warnings)
    {
        // The game counts the first warning as none yet; whoever warns nobody is at less than that.
        _world.SetScriptFact(FalloutScriptFactKind.TrespassWarnings, _state.Reference, warnings - 1);
        if (!Cry("GuardTrespass", _records.RuntimeFormKey(0x14), 3)) Cry("TrespassNoCrime", _records.RuntimeFormKey(0x14), 3);
        GD.Print($"OPENNV_TRESPASS_WARNING reference={_state.Reference} times={warnings}");
    }

    // Whoever has asked often enough does not ask again, and the others whose place it is stand by them.
    private void TurnOnStranger()
    {
        var player = _records.RuntimeFormKey(0x14);
        LeaveBe();
        var held = PackagePlayerCell is { } cell ? _world.ClosedToPlayer(cell, form => _context!.Globals.Get(form)) : null;
        _world.RaiseAlarm(_state.Reference, player, null, false);
        if (held is not { } place) return;
        foreach (var other in CombatActors.Where(other => other != this && other._state.Engagement is null && _world.MindsVisitor(other._state.Reference, place)).ToArray())
            _world.StartCombat(other._state.Reference, player);
    }

    private void LeaveBe()
    {
        if (!MindsProperty) return;
        _claim = null;
        _trespass = null;
        _propertySeconds = 0;
        RetireUnusedPursuitSearch();
        if (_routeDoor is null)
        {
            _pursuitPath = [];
            _pursuitCursor = 0;
        }
        if (_state.Engagement is null)
        {
            Activity.SetAlerted(false);
            Activity.SetMovement(false, false);
        }
    }

    private void GoAfter(Vector3 goal, float reach, double delta)
    {
        StopPackageMotion();
        Activity.SetAlerted(true);
        var gender = _actor is RuntimeNativeNpc npc && npc.Appearance.Female ? "female/" : "";
        _claimWalk ??= SelectPath(_skeletonPath[.._skeletonPath.LastIndexOf('/')], $"locomotion/{gender}mtfastforward", $"locomotion/{gender}mtforward",
            "locomotion/mtfastforward", "locomotion/mtforward", "mtforward", "locomotion/mtidle", "mtidle");
        var destination = PursuitTarget(goal, delta, reach);
        var clip = destination is null ? PropertyClip("locomotion/mtidle", "mtidle") : Clip(_claimWalk, true);
        TurnToward(destination ?? goal, delta, stationary: destination is null);
        Activity.SetMovement(running: destination is not null, sneaking: false);
        MoveActor(destination is null ? Vector3.Zero : clip.RootDisplacement(_propertySeconds, _propertySeconds + delta), delta, destination);
        Stand(clip, delta);
    }

    private NativeActorCombatAnimation PropertyClip(params string[] names) => Clip(SelectPath(_skeletonPath[.._skeletonPath.LastIndexOf('/')], names), true);

    private void Stand(NativeActorCombatAnimation clip, double delta)
    {
        var next = _propertySeconds + delta;
        _skeleton.ResetSourceBonePoses();
        _skeleton.Node.SetBonePose(_skeleton.BoneIndex(clip.Animation.Sequence.TargetName), Transform3D.Identity);
        RuntimeNativeNifAnimation.ApplyLayers([(clip.Animation, clip.Time(next))]);
        _warningSounds ??= new(_records, _content, _actor, _skeleton.UnitsToMetres, _state.SoundRandom, _state.AnimationSoundEvents);
        if (!_warningSounds.IsInsideTree()) _actor.AddChild(_warningSounds);
        foreach (var key in clip.Events.Crossed(_propertySeconds, next, _propertySeconds == 0)) _warningSounds.Dispatch(key);
        _propertySeconds = next;
    }
}
