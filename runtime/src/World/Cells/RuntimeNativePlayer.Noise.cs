using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class RuntimeNativePlayer
{
    /// <summary>Lets be heard what the player does with a weapon: as loud as it is with what is fitted to it, and next to nothing for a blow.</summary>
    private void MakeNoise(FalloutFormKey? weapon)
    {
        if (_hitReferences is not { } world || _presentationRecords is not { } records) return;
        var held = weapon is not null && _presentationInventory?.Items.Any(item => item.FormKey == weapon) == true;
        var at = GlobalPosition / UnitsToMeters;
        world.Noises.Make(records.RuntimeFormKey(0x14), at.X, -at.Z, at.Y, world.Loudness(weapon, held ? _presentationInventory!.WeaponModMask(weapon!.Value) : (byte)0), true);
    }

    /// <summary>A blast is heard where it goes off, whoever set it.</summary>
    internal void HearBlast(FalloutExplosion explosion, FalloutFormKey by, Vector3 point)
    {
        if (_hitReferences is not { } world || _presentationRecords is not { } records) return;
        var at = point / UnitsToMeters;
        world.Noises.Make(by, at.X, -at.Z, at.Y, FalloutNoises.Loudness(records, explosion.SoundLevel), false);
    }
}
