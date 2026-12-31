using Godot;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    /// <summary>Loads the next kind of ammunition that the player carries for the weapon in hand. Says whether there was another one.</summary>
    internal bool SwapAmmunition()
    {
        if (_presentationRecords is not { IsStandaloneFallout3: false } || _firstPerson?.Weapon is not { } weapon || _weaponHandling is null ||
            FatigueKnockoutActive || VatsExecuting || !GetMeta("opennv_source_fighting_enabled", true).AsBool()) return false;
        if (!_weaponHandling.Drawn || _weaponAction is not null || _weaponHandling.NextAmmunition(weapon) is not { } next) return false;
        _weaponHandling.SwapAmmunition(weapon, next);
        GD.Print($"OPENNV_AMMUNITION_SWAPPED weapon={weapon.Form} ammunition={next}");
        if (weapon.ReloadAnimation == 255) _weaponHandling.CompleteReload(weapon); else RequestWeaponAction(weapon.ReloadGroup);
        return true;
    }

    private bool _xrSwapped;
    /// <summary>The button for loading swaps the kind of ammunition while the hand points.</summary>
    internal void XrReload(bool pressed, bool pointing)
    {
        if (WorkGun(pressed)) return;
        if (pressed && pointing && !_modalInput && _furniturePhase == 0 && SwapAmmunition())
        {
            _xrSwapped = true;
            return;
        }
        if (!pressed && _xrSwapped)
        {
            _xrSwapped = false;
            return;
        }
        XrReload(pressed);
    }
}
