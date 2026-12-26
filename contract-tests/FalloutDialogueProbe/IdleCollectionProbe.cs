using OpenNV.Runtime.Content;

internal static class IdleCollectionProbe
{
    internal static void Run()
    {
        var first = new FalloutFormKey("Synthetic.esm", 0x100);
        var second = new FalloutFormKey("Synthetic.esm", 0x101);
        var source = new FalloutScriptPackage(new("Synthetic.esm", 0x200), "Sequence", 1, 0.75f, [first, second], new Dictionary<string, FalloutFormKey?>());
        var replay = new FalloutIdleReplayState();
        var queue = new FalloutIdleCollectionPlayback(source, replay, _ => true);
        Require(queue.Select() == first, "The first source idle was skipped.");
        queue.Finish();
        Require(queue.WaitSeconds == 0 && queue.Select() == second, "A timer split an ordered idle sequence.");
        queue.Finish();
        Require(queue.Select() is null, "The sequence ignored its source timer.");
        Require(queue.AdvanceWait(0.25) == 0 && queue.WaitSeconds == 0.5, "An idle timer consumed the wrong interval.");
        Require(queue.AdvanceWait(0.75) == 0.25 && queue.Select() == first, "Idle wait dropped residual frame time.");
        var once = new FalloutIdleCollectionPlayback(source with { IdleFlags = 5 }, replay, _ => true);
        Require(once.Select() == first, "A once-only sequence lost its first idle.");
        once.Finish();
        Require(once.Select() == second, "A once-only sequence finished before its last idle.");
        once.Finish();
        Require(once.Complete && once.Select() is null, "A once-only sequence replayed.");
        var single = new FalloutIdleCollectionPlayback(source with { IdleFlags = 0, Idles = [first] }, replay, _ => true);
        Require(single.Select() == first, "A one-item random collection required an RNG.");
        single.Finish();
        single.AdvanceWait(1);
        Require(single.Select() == first, "A one-item random collection did not repeat.");
        var rejected = false;
        try { _ = new FalloutIdleCollectionPlayback(source with { IdleFlags = 0 }, replay, _ => true).Select(); }
        catch (NotSupportedException) { rejected = true; }
        Require(rejected, "An unowned random collection silently chose an idle.");

        // A random collection can finish or start waiting at any source
        // index. A reload must not redraw the selected idle or its timer.
        foreach (byte flags in new byte[] { 0, 4 })
        {
            var randomSource = source with { IdleFlags = flags };
            int draws = 0;
            var random = new FalloutIdleCollectionPlayback(randomSource, replay, _ => true, bound =>
            {
                Require(bound == 2, "A random collection lost eligible idles.");
                draws++;
                return 0;
            });
            Require(random.Select() == first && draws == 1, "A random selection lost its actor-owned draw.");
            FalloutIdleCollectionPlayback Reload() => new(randomSource, replay,
                _ => throw new InvalidOperationException("Restore evaluated idle conditions."),
                _ => throw new InvalidOperationException("Restore consumed an idle draw."));
            var current = Reload();
            current.ResumeSelection(first, random.Capture());
            rejected = false;
            try { Reload().ResumeSelection(second, random.Capture()); }
            catch (InvalidDataException) { rejected = true; }
            Require(rejected, "The selected random pose did not match its retained cursor.");
            current.Finish();
            var settled = Reload();
            settled.Restore(current.Capture());
            Require(settled.Cursor == 1 && settled.Complete == (flags == 4) &&
                settled.WaitSeconds == (flags == 4 ? 0 : source.IdleTimer) && settled.Select() is null,
                "An early random selection lost its wait or once-only completion.");
            rejected = false;
            try { new FalloutIdleCollectionPlayback(source with { IdleFlags = 5 }, replay, _ => true).Restore(current.Capture()); }
            catch (InvalidDataException) { rejected = true; }
            Require(rejected, "An ordered collection accepted a premature wait or completion.");
        }

        var resumed = new FalloutIdleCollectionPlayback(source with { Idles = [first] }, replay,
            _ => throw new InvalidOperationException("Re-admitted a saved idle."));
        resumed.ResumeSelection(first, null);
        resumed.Finish();
        Require(resumed.WaitSeconds == source.IdleTimer && single.WaitSeconds == 0 && !single.Complete,
            "Completion of a resumed pose affected another collection.");
        var savedOrder = new FalloutIdleCollectionPlayback(source, replay, _ => true);
        savedOrder.ResumeSelection(first, queue.Capture());
        savedOrder.Finish();
        Require(savedOrder.Select() == second, "Restoring a live idle lost the next ordered selection.");
        rejected = false;
        try { new FalloutIdleCollectionPlayback(source, replay, _ => true).ResumeSelection(second, null); }
        catch (InvalidDataException) { rejected = true; }
        Require(rejected, "An ambiguous old collection guessed an idle cursor.");

        replay.Started(first, 12);
        replay.Advance(2);
        // A response may interrupt the pose, or an AI transition may replace
        // the collection. Neither permits restarting the actor's recent idle.
        var replacement = new FalloutIdleCollectionPlayback(source with { IdleTimer = 0, Idles = [first] }, replay, _ => true);
        Require(single.Select() is null && replacement.Select() is null && replacement.Cursor == 0,
            "Package playback restarted an interrupted idle during its source cooldown.");
        Require(replay.Remaining[first] == 10 && replay.CanSelect(second),
            "A refused package selection restarted the delay or blocked another idle.");
        replay.Advance(9.75f);
        Require(replacement.Select() is null, "A package restarted its idle before the delay expired.");
        replay.Advance(0.25f);
        Require(replacement.Select() == first, "A package failed to resume when its actor cooldown expired.");
        replacement.Finish();
        var filtered = new FalloutIdleCollectionPlayback(source with { IdleFlags = 5 }, replay, idle => idle == second);
        Require(filtered.Select() == second, "An ineligible first entry starved the next source animation.");
        filtered.Finish();
        Require(filtered.Complete, "A once-only filtered sequence waited for rejected entries.");
        replay.Started(first, 1);
        var cooling = new FalloutIdleCollectionPlayback(source, replay, _ => true);
        Require(cooling.Select() == second, "A cooling entry starved another eligible animation.");
    }

    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
    }
}
