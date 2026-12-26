using Godot;
using OpenNV.Runtime.InputSystem;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    internal Action<byte>? UseInventoryHotkey { get; set; }

    private bool InventoryHotkeyInput(InputEvent input)
    {
        if (_modalInput || _furniturePhase != 0 || _sourceCamera is not null ||
            !GetMeta("opennv_source_pipboy_enabled", false).AsBool()) return false;
        for (byte slot = 1; slot <= 8; slot++)
        {
            var pressed = _inputControls is not null
                ? input.IsActionPressed(RuntimeNativeInputControls.Action(16 + slot), allowEcho: false)
                : input is InputEventKey { Pressed: true, Echo: false } key && key.PhysicalKeycode == Key.Key1 + slot - 1;
            if (!pressed) continue;
            // The newer game keeps the second key for the kind of ammunition.
            try
            {
                if (slot == 2 && _presentationRecords is { IsStandaloneFallout3: false }) SwapAmmunition(); else UseInventoryHotkey?.Invoke(slot);
            }
            catch (Exception error) { GD.PushError($"OPENNV_INVENTORY_HOTKEY_FAILED slot={slot}: {error.Message}"); }
            return true;
        }
        return false;
    }
}
