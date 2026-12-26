using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceScripts
{
    private double _effectElapsed;

    internal void ExecuteActiveEffect(FalloutFormKey target, FalloutPluginRecord script,
        FalloutGameModeProgram program, FalloutScriptEffectLocals locals)
    {
        if (records.RuntimeFormId(target) != 0x14 && records.TryGetEffective(target, out var placed) &&
            placed.Signature is not ("ACHR" or "ACRE"))
            throw new InvalidDataException("Active-effect script target has no actual actor identity.");
        if (script.Signature != "SCPT" || locals.Script != script.FormKey)
            throw new InvalidDataException("Active-effect local cells do not belong to the invoked source script.");
        // SCPT supplies the genuine SCRO names; the actual target supplies the
        // calling reference. Local storage is the active effect, not world.Get.
        var bindings = Bindings(script, script, script.ReadSubrecords());
        // One effect's script may bring on another, which has a time of its own.
        var outer = _effectElapsed;
        _effectElapsed = locals.Elapsed;
        try
        {
            foreach (var _ in Steps(target, bindings, program, null, 0, effectLocals: locals)) { }
        }
        finally { _effectElapsed = outer; }
    }
}
