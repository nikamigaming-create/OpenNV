using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    /// <summary>
    /// Opens or shuts something nobody is there to see move: a gate in another place, or one that is switched off.
    /// It stands that way when somebody comes. False when it is being drawn, whose moving parts then do it.
    /// </summary>
    internal bool SwingUnseen(FalloutFormKey reference, bool open)
    {
        var instance = Get(reference);
        if (instance.CaptureObjectAnimations is not null) return false;
        if (instance.DoorMotion is { } motion)
        {
            var others = instance.ObjectAnimations?.Where(clock => clock.Controller != motion.Controller || !clock.Sha256.Equals(motion.Sha256, StringComparison.OrdinalIgnoreCase)).ToArray();
            instance.ObjectAnimations = others is { Length: > 0 } ? others : null;
            instance.DoorMotion = null;
        }
        instance.DoorOpen = open;
        return true;
    }

    // Called only after the presentation owner establishes that no Open/Close
    // sequence is declared. Other object clips keep their actual source clock.
    internal void DefaultActivateUnanimatedActivator(FalloutFormKey reference)
    {
        var instance = Get(reference);
        var source = records.GetEffective(instance.Base);
        if (source.Signature != "ACTI")
            throw new InvalidOperationException($"Logical activator action requires an ACTI, not {source.Signature}.");
        if (instance.DoorMotion is not null)
            throw new NotSupportedException($"ACTI {reference} retains an Open/Close motion that needs its actual owner.");
        foreach (var field in source.ReadSubrecords().Where(field => field.Signature == "VNAM"))
        {
            if (field.Data.Length != 4)
                throw new InvalidDataException($"ACTI {source.FormKey} {field.Signature} must contain a FormID.");
            if (source.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) is { } sound && Sounds.Bound) Sounds.PlayAtReference(reference, sound);
        }
        // A radio is switched on and off by the same bit that opens a door.
        // A plain activator's open/close callbacks are empty. Missing sequences
        // toggle this persistent logical bit without starting or resetting a clip.
        instance.DoorOpen = !instance.DoorOpen;
    }

    internal int? LogicalActivatorOpenState(FalloutFormKey reference)
    {
        var instance = Get(reference);
        if (records.GetEffective(instance.Base).Signature != "ACTI") return null;
        if (instance.DoorMotion is not null)
            throw new NotSupportedException($"ACTI {reference} retains an Open/Close motion that needs its actual owner.");
        return instance.DoorOpen ? 1 : 3;
    }
}
