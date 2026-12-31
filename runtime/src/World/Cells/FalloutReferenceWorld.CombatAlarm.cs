using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    private const byte Frenzied = 3;

    private bool SparesFriend(FalloutFormKey reference, FalloutFormKey target)
    {
        try { return ActorRelation(reference, target) >= 2 && ActorThreat(reference).Aggression != Frenzied; }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException)
        {
            // Whose side somebody is on may not be readable yet. The order stands then, and the script goes on.
            Console.Error.WriteLine($"OPENNV_COMBAT_SIDES_UNREADABLE reference={reference} target={target} {error.Message}");
            return false;
        }
    }

    /// <summary>
    /// Sets somebody on somebody else. Friends and allies do not take such an order unless they are frenzied, and nobody fights whoever lies knocked out.
    /// Who was ordered to a fight does not give it up for want of seeing the other.
    /// </summary>
    internal void StartCombat(FalloutFormKey reference, FalloutFormKey target, bool ordered = true)
    {
        if (records.RuntimeFormId(reference) == 0x14)
            throw new NotSupportedException("Scripted player combat has no player engagement owner.");
        var actor = Actor(reference);
        if (target == reference) throw new InvalidDataException("An actor cannot start combat against itself.");
        if (records.RuntimeFormId(target) != 0x14) _ = Actor(target);
        if (!IsEnabled(reference) || actor.Injury?.Dead == true || actor.Unconscious || ScriptFact(FalloutScriptFactKind.CombatDisabled, reference) is { Number: not 0 })
            return; // Nobody who is gone, dead or out cold takes up a fight.
        if (records.RuntimeFormId(target) != 0x14 && Actor(target).EssentialKnockout is not null || actor.EssentialKnockout is not null) return;
        if (ordered && SparesFriend(reference, target)) return;
        if (actor.Engagement is { } current)
        {
            if (current.Target == target)
            {
                if (ordered && current.Search is not { Ordered: true }) actor.Engagement = current with { Search = (current.Search ?? new()) with { Ordered = true } };
                return;
            }
            // Told to turn on somebody else: the old fight ends and the new one starts.
            actor.Engagement = null;
            actor.StopCombat?.Invoke();
        }
        actor.AggroWarning = null;
        actor.Investigation = null;
        if (!IsResident(reference)) LeaveSight(reference);
        actor.Engagement = new(target, Search: ordered ? new(Ordered: true) : null);
    }

    internal void StopCombatAlarmOnActor(FalloutFormKey target)
    {
        if (records.RuntimeFormId(target) != 0x14) _ = Actor(target);
        foreach (var instance in _actorInstances.Where(instance => instance.Investigation?.Maker == target).ToArray()) instance.EndInvestigation();
        foreach (var instance in _actorInstances.Where(instance => instance.Engagement?.Target == target ||
            instance.AggroWarning?.Target == target).ToArray())
        {
            if (instance.Engagement?.Target != target && instance.AggroWarning?.Target != target) continue;
            // The shared fighting flag is authoritative. A resident owner also
            // retires its current motion and publishes its actual combat-end event.
            instance.Engagement = null;
            instance.AggroWarning = null;
            instance.StopCombat?.Invoke();
        }
    }
}
