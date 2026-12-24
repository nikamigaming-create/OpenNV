using Godot;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

// Loading and working the held gun with tracked hands.
internal sealed partial class ClassicPlayerController
{
    private sealed class GunSupply(ClassicPlayerController owner, string weapon) : IClassicGunSupply
    {
        private ClassicInventoryEntry Entry => owner.Player.Inventory.Carried.Single(row => row.Id == weapon);
        public int Rounds => owner.Player.Inventory.Carried.FirstOrDefault(row => row.Id == weapon)?.Object.InstanceValues.FirstOrDefault() ?? 0;
        public int Capacity => Entry.Definition.Weapon!.Capacity;
        public bool Spare
        {
            get
            {
                if (owner.Player.Inventory.Carried.FirstOrDefault(row => row.Id == weapon) is not { Definition.Weapon: { } kind } gun) return false;
                return Fitting.Any(row => (Rounds == 0 || row.Object.Pid == gun.Object.InstanceValues[1] || Switching) && (_wanted is not { } wanted || row.Object.Pid == wanted));
            }
        }
        public void Return(int keep) => owner.Player.Inventory.Unload(weapon, keep);
        private int? _wanted;
        private IEnumerable<ClassicInventoryEntry> Fitting => owner.Player.Inventory.Carried.Where(row => row.Definition.Ammo is { } kind && kind.Caliber == Entry.Definition.Weapon!.Caliber);
        public bool Switching => _wanted is { } wanted && Entry.Object.InstanceValues[1] != wanted && Fitting.Any(row => row.Object.Pid == wanted);
        public string? Next()
        {
            var kinds = Fitting.Select(row => row.Object.Pid).Distinct().Order().ToArray(); var now = _wanted ?? Entry.Object.InstanceValues[1];
            var next = kinds.Where(pid => pid != now).OrderBy(pid => pid > now ? 0 : 1).ThenBy(pid => pid).Cast<int?>().FirstOrDefault(); if (next is null) return null;
            _wanted = next; return Fitting.First(row => row.Object.Pid == next).Definition.Name;
        }
        public int Load(int most)
        {
            if (!Spare) return 0;
            // What was chosen may have run out since.
            if (!Fitting.Any(row => row.Object.Pid == _wanted)) _wanted = null;
            var loaded = 0; var rows = _wanted is { } wanted ? Fitting.Where(row => row.Object.Pid == wanted).Select(row => row.Id).ToArray() : [null!];
            foreach (var row in rows) { if (loaded >= most || Rounds >= Capacity) break; loaded += owner.Player.Inventory.Reload(weapon, row, most - loaded); }
            return loaded;
        }
        public bool Pay() => owner.Player.Combat.Pay(2);
    }

    private ClassicGunInHands? _gun;
    private bool _gunButton;
    private double _gunButtonSeconds, _menuWait;
    private int _menuTaps;
    private bool _gunGuide = true;
    private Action? _menuOpen;
    internal ClassicGunInHands? GunInHands => _gun;
    internal RuntimeNativePlayerActor? TrackedArms => _trackedArms;

    private void BindGun(Node3D model, ClassicHeldItem item, NativeXrArm? otherArm)
    {
        if (ClassicGunHandling.For(item.Model) is not { } how || Player.Inventory.Held is not { Definition.Weapon.Capacity: > 0, Amount: 1 } held) return;
        var gun = new ClassicGunInHands(); AddChild(gun);
        try { gun.Configure(model, how, new GunSupply(this, held.Id), otherArm); gun.Guide = _gunGuide; gun.Floor = place => _world.Relief.Foot(place).Y; _gun = gun; }
        catch { gun.Free(); throw; }
    }

    private void ForgetGun()
    {
        _gun?.QueueFree(); _gun = null; _gunButton = false; _gunButtonSeconds = 0;
    }

    /// <summary>The magazine button works the gun in tracked hands. Held down, it loads the gun as the original does.</summary>
    internal bool WorkGun()
    {
        if (_gun is null || _world.BoardObserver is not null) return false;
        _gunButton = true; return true;
    }

    /// <summary>Three quick taps of the menu button show or hide the guide beside the gun. One tap, after a moment, is still the menu.</summary>
    internal bool TapMenu(Action open)
    {
        if (_gun is not { Visible: true } gun) return false;
        _menuOpen = open; _menuWait = .35;
        if (++_menuTaps < 3) return true;
        _menuTaps = 0; _menuOpen = null; _gunGuide = gun.Guide = !_gunGuide; Hud.Message(_gunGuide ? "Reloading guide on." : "Reloading guide off."); return true;
    }

    /// <summary>Whether a gun in tracked hands cannot be fired as it is. Says why.</summary>
    private bool GunRefuses()
    {
        if (_gun is not { } gun || _world.BoardObserver is not null || gun.Gun.Ready) return false;
        Hud.Message(ClassicGunInHands.Say(gun.Gun.Step, gun.Gun.How) + "."); GunSound('o'); return true;
    }

    private void GunSound(char what)
    {
        if (Player.Inventory.Held?.Definition.Weapon is not { Sound: > 32 and < 127 } weapon) return;
        try { Player.Sounds.Commit(Player.Sounds.Prepare([$"W{char.ToUpperInvariant(what)}{(char)weapon.Sound}1XXX1"])); }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException) { GD.PushWarning("Gun sound: " + error.Message); }
    }

    private void AdvanceGun(NativeXrRig rig, double delta)
    {
        if (_menuOpen is { } open && (_menuWait -= delta) <= 0) { _menuOpen = null; _menuTaps = 0; open(); return; }
        if (_gun is not { } gun) return;
        gun.Visible = _world.BoardObserver is null; if (!gun.Visible) return;
        var left = rig.LeftGrip; var right = rig.RightGrip;
        // A long press is the way out for anyone who would rather not, or cannot, do it with two hands.
        _gunButtonSeconds = right.IsButtonPressed(NativeXrActions.Reload) ? _gunButtonSeconds + delta : 0;
        if (_gunButtonSeconds >= .8 && _gunButtonSeconds - delta < .8) { Command(Key.R); gun.Gun.Settle(); }
        gun.Advance(delta, rig.Camera.GlobalTransform, left.GlobalTransform, right.GlobalTransform, left.GetHasTrackingData(), left.GetFloat(NativeXrActions.PipBoy) >= .5f, _gunButton,
            right.GetFloat(NativeXrActions.Fire), left.GetFloat(NativeXrActions.FingerTrigger) >= .5f);
        _gunButton = false;
        if (gun.Gun.Chosen is { } kind) Hud.Message("Next at the belt: " + kind + ".");
        if (gun.Gun.Refusal is { } why) Hud.Message(why);
        foreach (var what in gun.Gun.Events)
        {
            var strong = what is ClassicGunEvent.Insert or ClassicGunEvent.Chamber or ClassicGunEvent.Close;
            left.TriggerHapticPulse("haptic", 0, strong ? .7 : .35, strong ? .06 : .03, 0);
            if (what is not (ClassicGunEvent.Draw or ClassicGunEvent.PutBack)) right.TriggerHapticPulse("haptic", 0, strong ? .5 : .25, .04, 0);
            if (what is ClassicGunEvent.Insert) GunSound('r');
        }
    }
}
