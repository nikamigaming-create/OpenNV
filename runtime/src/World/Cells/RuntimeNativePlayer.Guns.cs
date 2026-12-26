using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Guns;

namespace OpenNV.Runtime.World.Cells;

// Loading and working the held gun with tracked hands.
internal partial class RuntimeNativePlayer
{
    private sealed record HandGun(RuntimeNativePlayerActor Arms, FalloutWeaponPresentation Weapon, SourceGunPlan Plan, SourceGunBody Body, GunInHands Hands);
    private HandGun? _gun;
    private (RuntimeNativePlayerActor Arms, Task<SourceGunPlan?> Plan)? _gunPlan;
    private bool _gunButton, _gunPressed;
    private double _gunHeld = -1, _gunShot = -1;
    internal GunInHands? GunInHands => _gun?.Hands;
    internal Task? GunPlanning => _gunPlan?.Plan;
    private bool GunActive => _gun is { } gun && gun.Arms == _firstPerson && gun.Hands.Visible;

    private void ForgetGun()
    {
        _gun?.Hands.QueueFree();
        _gun = null;
        _gunPlan = null;
        _gunButton = _gunPressed = false;
        _gunHeld = _gunShot = -1;
    }

    // The gun that the hands can work just now, or nothing while it is away, is being pointed with, or moves by itself.
    private HandGun? WorkedGunNow(bool held)
    {
        if (_firstPerson is not { Weapon: { } weapon } arms)
        {
            ForgetGun();
            return null;
        }
        if (_gunPlan?.Arms != arms)
        {
            ForgetGun();
            var content = RuntimeLiveContentSource.Current!;
            _gunPlan = (arms, Task.Run(() => SourceGunPlan.For(weapon, content, UnitsToMeters)));
        }
        if (_gun is null && held && _gunPlan is { Plan: { IsCompleted: true } plan })
        {
            if (plan.Exception is { } failure)
            {
                _gunPlan = (arms, Task.FromResult<SourceGunPlan?>(null));
                GD.PushError("OPENNV_HAND_LOADING_UNBOUND " + weapon.Form + " " + failure.GetBaseException().Message);
                return null;
            }
            if (plan.Result is not { } known || arms.AnimationWeapon is not { } model) return null;
            var hands = new GunInHands();
            AddChild(hands);
            var began = System.Diagnostics.Stopwatch.GetTimestamp();
            try
            {
                var body = new SourceGunBody(model, arms.Skeleton, known.Motion, known.Movement);
                hands.Configure(body, known.Movement.How, new SourceGunSupply(_presentationInventory!, _weaponHandling!, weapon, AmmunitionName), arms.XrLeftArm);
                hands.Visible = false;
                hands.Floor = place => GlobalPosition.Y;
                _gun = new(arms, weapon, known, body, hands);
                GD.Print($"OPENNV_HAND_LOADING_BOUND weapon={weapon.Form} feed={known.Movement.How.Feed.Piece} work={known.Movement.How.Work?.Piece} milliseconds={System.Diagnostics.Stopwatch.GetElapsedTime(began).TotalMilliseconds:0}");
            }
            catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or KeyNotFoundException)
            {
                // The original's own way of loading it still works.
                hands.QueueFree();
                _gunPlan = (arms, Task.FromResult<SourceGunPlan?>(null));
                GD.PushError("OPENNV_HAND_LOADING_UNBOUND " + weapon.Form + " " + error.Message);
            }
        }
        if (_gun is not { } gun) return null;
        try
        {
            if (!gun.Hands.Fitted) return null;
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or KeyNotFoundException)
        {
            gun.Hands.QueueFree();
            _gun = null;
            _gunPlan = (arms, Task.FromResult<SourceGunPlan?>(null));
            GD.PushError("OPENNV_HAND_LOADING_UNBOUND " + weapon.Form + " " + error.Message);
            return null;
        }
        var moving = _weaponAction is { } action && (action.StartsWith("reload", StringComparison.Ordinal) || action is "equip" or "unequip");
        var active = held && !moving && !VatsExecuting && !_modalInput;
        if (active == gun.Hands.Visible) return active ? gun : null;
        gun.Hands.Visible = active;
        gun.Body.Busy = !active;
        gun.Body.Show(gun.Hands.Gun, 0, 0);
        if (active) gun.Hands.Gun.Settle();
        return active ? gun : null;
    }

    private string AmmunitionName(FalloutFormKey form) => _presentationRecords!.GetEffective(form).ReadSubrecords().FirstOrDefault(part => part.Signature == "FULL").Data is { Length: > 1 } name ? FalloutDialogueTopic.Text(name.Span) : "other ammunition";

    /// <summary>The button for loading works the gun in tracked hands. Held down, it has the gun loaded as the original does, and puts away one that is ready.</summary>
    private bool WorkGun(bool pressed)
    {
        if (!pressed)
        {
            if (!_gunPressed) return false;
            _gunPressed = false;
            _gunButton |= _gunHeld >= 0;
            _gunHeld = -1;
            return true;
        }
        if (!GunActive) return false;
        _gunPressed = true;
        _gunHeld = 0;
        return true;
    }

    /// <summary>Three quick taps of the menu button show or hide the guide beside the gun. One tap, after a moment, is still the menu.</summary>
    internal bool TapGunMenu(Action open)
    {
        if (!GunActive || _modalInput) return false;
        if (_gun!.Hands.TapMenu(open) is { } said) _gun.Hands.Tell(said);
        return true;
    }

    // A gun in tracked hands that is not loaded or not worked does not fire. It says what is missing.
    private bool GunRefuses()
    {
        if (!GunActive || _gun is not { Hands.Gun: { Ready: false } worked } gun) return false;
        gun.Hands.Tell(Guns.GunInHands.Say(worked.Step, worked.How));
        EnsureWeaponSounds();
        if (gun.Weapon.Sounds.TryGetValue("empty", out var dry)) _weaponSounds!.DispatchSound(dry);
        return true;
    }

    private void AdvanceGun(HandGun gun, NativeXrRig rig, double delta)
    {
        var (left, right) = (rig.LeftGrip, rig.RightGrip);
        var worked = gun.Hands.Gun;
        if (_gunHeld >= 0 && (_gunHeld += delta) >= .8)
        {
            _gunHeld = -1;
            if (worked.Ready || worked.Step == GunStep.NoAmmunition) RequestWeaponAction("unequip"); else if (_weaponHandling!.CanReload(gun.Weapon)) RequestWeaponAction(gun.Weapon.ReloadGroup); else worked.Settle();
            return;
        }
        gun.Hands.Advance(delta, rig.Camera.GlobalTransform, left.GlobalTransform, right.GlobalTransform, left.GetHasTrackingData(), left.GetFloat(NativeXrActions.PipBoy) >= .5f && _xrSupport?.Engaged != true,
            _gunButton, right.GetFloat(NativeXrActions.Fire), left.GetFloat(NativeXrActions.FingerTrigger) >= .5f);
        _gunButton = false;
        if (worked.Chosen is { } kind) gun.Hands.Tell("Next: " + kind);
        if (worked.Refusal is { } why) gun.Hands.Tell(why);
        foreach (var what in worked.Events)
        {
            var strong = what is GunEvent.Insert or GunEvent.Chamber or GunEvent.Close;
            left.TriggerHapticPulse("haptic", 0, strong ? .7 : .35, strong ? .06 : .03, 0);
            if (what is not (GunEvent.Draw or GunEvent.PutBack)) right.TriggerHapticPulse("haptic", 0, strong ? .5 : .25, .04, 0);
            foreach (var sound in gun.Plan.SoundsOf(what))
            {
                EnsureWeaponSounds();
                _weaponSounds!.Dispatch(sound);
            }
        }
        // The original's firing movement goes on to work the bolt, the lever or the pump. Here that is for the hands to do.
        if (_weaponAction?.StartsWith("attack", StringComparison.Ordinal) != true || worked.How.Work is not { Chambers: true, Springs: false } || worked.Chambered)
        {
            _gunShot = -1;
            return;
        }
        if (_gunShot < 0) _gunShot = _weaponActionSeconds;
        else if (_weaponActionSeconds > _gunShot + .1)
        {
            _gunShot = -1;
            CancelWeaponAction();
        }
    }
}
