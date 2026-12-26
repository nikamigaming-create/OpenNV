using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    /// <summary>Hurts something that can be broken while nobody is there to see it break.</summary>
    internal void DamageObject(FalloutFormKey reference, float amount)
    {
        var instance = Get(reference);
        if (FalloutDestructible.Read(records, instance.Base) is not { } source) return;
        var (next, entered) = (instance.Destruction ?? FalloutDestructionState.Initial(source)).Damage(source, amount, null, false);
        instance.Destruction = next;
        instance.ObjectHealthPresent = true;
        instance.Destroyed |= next.Destroyed;
        if (next.Disabled) instance.Enabled = false;
        foreach (var stage in entered) instance.Happen("OnDestructionStageChange", stage: stage.Index + 1);
    }

    /// <summary>Makes something whole again.</summary>
    internal void ClearDestruction(FalloutFormKey reference)
    {
        var instance = Get(reference);
        if (FalloutDestructible.Read(records, instance.Base) is not { } source) return;
        instance.Destruction = FalloutDestructionState.Initial(source);
        instance.Destroyed = false;
    }

    internal int DestructionStage(FalloutFormKey? reference)
    {
        if (reference is not { } target) return -1;
        var instance = Get(target);
        var source = FalloutDestructible.Read(records, instance.Base);
        if (source is null) return -1;
        if (instance.ObjectHealthPresent == false) return -1;
        if (instance.ObjectHealthPresent is null)
            throw new NotSupportedException("Saved object-health presence is unknown.");
        if (records.GetEffective(target).Signature != "REFR")
            throw new NotSupportedException("Actor destruction queries require their actual maximum-health owner.");
        return (instance.Destruction ?? throw new InvalidDataException("Object health has no retained value."))
            .QueryStage(source);
    }
}
