using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

// The scripts of people out of sight: they hear when a routine began, ended or changed, and nothing else.
internal sealed partial class FalloutReferenceScripts
{
    internal void HearUnseen(FalloutFormKey actor)
    {
        // What a script does about one routine may begin the next.
        for (var turn = 0; turn < 4 && !world.IsResident(actor) && world.PackageEvents.HasPending(actor); turn++)
        {
            var heard = world.PackageEvents.SnapshotPending(actor);
            var instance = world.Get(actor);
            try
            {
                if (instance is not { Script: not null, ScriptError: null } || heard.Count == 0) continue;
                foreach (var result in DispatchFrameCore(instance, heard.Events, 0))
                    if (result.Error is { } error) Console.WriteLine($"OPENNV_UNSEEN_ACTOR_SCRIPT_DIVERGENCE reference={actor} event={result.Event} {error}");
            }
            finally { world.PackageEvents.Consume(heard); }
        }
    }

    /// <summary>Somebody out of sight has their hourly turn. What cannot be done from afar stops this turn only, never the script for good.</summary>
    internal void ThinkUnseen(FalloutFormKey actor, double seconds)
    {
        if (world.IsResident(actor) || world.Get(actor) is not { Script: not null, ScriptError: null } instance) return;
        if (DispatchFrameCore(instance, [new("GameMode")], seconds).FirstOrDefault(result => result.Error is not null)?.Error is not { } error) return;
        Console.WriteLine($"OPENNV_UNSEEN_THOUGHT_DIVERGENCE reference={actor} {error}");
        instance.ScriptError = null;
        instance.ScriptStoppedFrame = null;
    }

    /// <summary>Somebody out of sight uses a thing: its own script says what becomes of that. False when it could not be carried out.</summary>
    internal bool UseUnseen(FalloutFormKey actor, FalloutFormKey thing)
    {
        if (world.IsResident(thing) || records.RuntimeFormId(thing) == 0x14) return false;
        var instance = world.Get(thing);
        if (instance.Script is null || !world.CanActivate(thing)) return true;
        if (instance.ScriptError is not null) return false;
        var error = DispatchFrameCore(instance, [new("OnActivate", actor)], 0).Single().Error;
        // The thing itself is as good as before: whoever uses it in sight has it work.
        if (error is not null)
        {
            Console.WriteLine($"OPENNV_UNSEEN_USE_DIVERGENCE reference={thing} actor={actor} {error}");
            instance.ScriptError = null;
            instance.ScriptStoppedFrame = null;
        }
        return error is null;
    }
}
