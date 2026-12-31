using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Cells;

internal static class FalloutScriptActorValues
{
    internal static FalloutScriptFunction? Function(string asked, Func<FalloutFormKey> subject,
        FalloutFormKey player, Func<FalloutReferenceWorld> world,
        Func<FalloutFormKey, string, FalloutActorValueRead, double> read,
        Action<FalloutFormKey, string, string, double>? referenceWrite = null,
        Action<string, string, double>? playerWrite = null)
    {
        if (FalloutActorValue.Query(asked) is { } kind && kind != FalloutActorValueRead.Current)
            return new([FalloutScriptArgumentKind.Identifier], arguments =>
                read(subject(), arguments[0].Identifier!, kind))
            { ReadOnly = true };
        if (FalloutActorValueCommands.Operation(asked) is not null)
            return new([FalloutScriptArgumentKind.Identifier, FalloutScriptArgumentKind.Number], arguments =>
            {
                var actor = subject();
                var name = arguments[0].Identifier!;
                var (operation, given) = FalloutActorValueCommands.Directed(asked, arguments[1].Number);
                // A thing has none of the values of a body, and the games change nothing of it.
                if (actor != player && !world().IsPerson(actor))
                {
                    Console.WriteLine($"OPENNV_SCRIPT_DIVERGES target={actor} command={asked} {name} is said to a thing and does nothing");
                    return 0;
                }
                var amount = FalloutActorValueCommands.Argument(operation, given);
                if (actor == player)
                {
                    if (playerWrite is not null) playerWrite(name, operation, amount);
                    else if (referenceWrite is not null) referenceWrite(actor, name, operation, amount);
                    else throw new NotSupportedException("Player actor-value command has no state owner.");
                }
                else if (FalloutActorValueCommands.Operation(operation) == FalloutActorValueOperation.Restore)
                    world().RestoreActorValue(actor, name, (float)amount);
                else if (referenceWrite is not null) referenceWrite(actor, name, operation, amount);
                else world().ChangeActorValue(actor, name, operation, amount);
                return 0;
            });
        return null;
    }
}
