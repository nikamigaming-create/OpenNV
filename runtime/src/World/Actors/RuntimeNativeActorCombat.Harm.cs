using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Actors;

/// <summary>What a blow does besides hurting: armour wears, and a useless arm lets go of its weapon.</summary>
internal sealed partial class RuntimeNativeActorCombat
{
    private void WearArmor(byte part, float faced, int level, FalloutGlobalState globals)
    {
        try { _world.WearArmor(_state.Reference, part, faced, level, globals); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
        { GD.PushError($"OPENNV_ARMOR_WEAR_UNBOUND reference={_state.Reference} {error.Message}"); }
    }

    // It falls from where the hand is; whoever dropped it takes up something else, or fights on with bare hands.
    private void DropWeapon(int level, FalloutGlobalState globals)
    {
        if (new[] { _enemyObject, _packageWeapon }.FirstOrDefault(held => held is not null && held.Attachment.Visible && held.Root.Visible) is not { } weapon) return;
        try
        {
            var place = weapon.Root.GlobalTransform;
            var position = place.Origin / _skeleton.UnitsToMetres;
            var rotation = GamebryoCoordinate.ReferenceEuler(place.Basis.Orthonormalized());
            if (!_world.LetGo(_state.Reference, weapon.Weapon.Form, new(_world.Placement(_state.Reference).Cell, [position.X, -position.Z, position.Y],
                [rotation.X, rotation.Y, rotation.Z]), level, globals)) return;
            weapon.Attachment.Visible = false;
            PrepareInventoryChange();
            GD.Print($"OPENNV_ACTOR_WEAPON_DROPPED reference={_state.Reference} weapon={weapon.Weapon.Form}");
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
        { GD.PushError($"OPENNV_ACTOR_WEAPON_DROP_UNBOUND reference={_state.Reference} weapon={weapon.Weapon.Form} {error.Message}"); }
    }
}
