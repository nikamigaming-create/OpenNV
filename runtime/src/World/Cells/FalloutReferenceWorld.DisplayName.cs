using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    internal string ActorDisplayName(FalloutFormKey reference)
    {
        if (LentName(FalloutScriptFactKind.ActorName, reference) is { Length: > 0 } lent) return lent;
        // An intercom or a computer's voice talks too, and goes by the name on it.
        if (reference != records.RuntimeFormKey(0x14) && !IsPerson(reference)) return FalloutRecordDisplayName.ReadOrMissing(records, records.GetEffective(Get(reference).Base));
        var source = records.GetEffective(ActorBase(reference));
        var selection = reference == records.RuntimeFormKey(0x14) ? null : Actor(reference).Templates;
        return FalloutRecordDisplayName.ReadActor(records, source, selection);
    }
}
