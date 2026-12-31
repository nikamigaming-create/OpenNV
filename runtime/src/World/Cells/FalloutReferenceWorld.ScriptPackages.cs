using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    /// <summary>Starts the script of something somebody always has about them, and lets it go on.</summary>
    internal Action<FalloutFormKey, FalloutFormKey>? KeepAbility { get; set; }

    /// <summary>A script hands somebody a routine, or takes it back. Handing out the one they are busy with changes nothing.</summary>
    internal bool HandScriptPackage(FalloutFormKey actor, FalloutFormKey? package)
    {
        var state = Actor(actor);
        if (package is { } handed && records.GetEffective(handed).Signature != "PACK") throw new InvalidDataException("Script package is not PACK.");
        if (package is null ? state.ScriptPackage is null || state.ScriptPackageOver : state.ScriptPackage == package && !state.ScriptPackageOver) return false;
        if (package is { } next) (state.ScriptPackage, state.ScriptPackageOver) = (next, false);
        else state.ScriptPackageOver = true;
        return true;
    }

    /// <summary>What a script told somebody to do, as long as it is not done. Neither hours nor conditions hold it back.</summary>
    internal FalloutPluginRecord? HandedPackage(FalloutFormKey actor, FalloutFormKey? current, bool done, bool settle = true)
    {
        var state = Get(actor);
        if (state.ScriptPackage is not { } package || state.ScriptPackageOver) return null;
        if (!ScriptPackageDone(actor, current, done)) return records.GetEffective(package);
        if (settle) state.ScriptPackageOver = true;
        return null;
    }

    internal bool ScriptPackageDone(FalloutFormKey actor, FalloutFormKey? current, bool done) =>
        done && Get(actor) is { ScriptPackage: { } package, ScriptPackageOver: false } && current == package;

    private void RestoreScriptPackage(FalloutFormKey actor, FalloutFormKey package, bool over)
    {
        if (records.GetEffective(package).Signature != "PACK") throw new InvalidDataException("Saved script package is not PACK.");
        var state = Actor(actor);
        (state.ScriptPackage, state.ScriptPackageOver) = (package, over);
    }
}

internal sealed partial class FalloutReferenceInstance
{
    /// <summary>Whether a routine is one of somebody's own, or the one a script gave them.</summary>
    internal bool HasPackage(FalloutPluginRecord owner, FalloutFormKey package) => ScriptPackage == package ||
        owner.ReadSubrecords().Any(field => field.Signature == "PKID" && field.Data.Length == 4 &&
            owner.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) == package);
}
