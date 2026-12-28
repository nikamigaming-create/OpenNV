namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicDoorClockSave(string Map, ClassicIntTimerState Timers, double Elapsed, string? Failure);

internal sealed partial class ClassicDoorWorld
{
    // FO2's qualified native clock starts at 302400 deciseconds. A legacy
    // session without retained clock authority stays unknown, never zero time.
    internal ClassicIntTimerContract? TimerContract => player.HasCampaignClock ? new(10) : null;
    private ClassicIntTimerState _timers = ClassicIntTimerState.Initial with
    { CurrentTick = player.Choice.Campaign == "fallout-1" ? 264600 : player.HasCampaignClock ? 302400 : 0 };
    internal long? CurrentGameTime => TimerContract is null ? null : _timers.CurrentTick;
    private double _timerElapsed;
    // The latest timed event that could not finish. It is reported and dropped; the clock and everybody else go on.
    private string? _timerFailure;

    internal void RemoveActorTimers(int serial) => _timers = _timers with
    { Pending = _timers.Pending.Where(row => row.TargetHandle != serial + 1).ToArray() };

    internal void CompleteCombatRound()
    {
        // A fight in a session without a clock still has rounds; time just stands still.
        if (CurrentGameTime is null) return;
        // The source sequence boundary adds five seconds, not wall-clock animation time.
        _timers = _timers with { CurrentTick = checked(_timers.CurrentTick + 50) };
    }

    internal void Leave(string destination)
    {
        if (destination == player.MapPath) return;
        // Source transition cleanup removes script events. Changing elevation
        // within the same MAP does not leave that map.
        _timers = _timers with { Pending = [] };
        _nextMinute = null;
        SwitchExports(destination);
    }

    /// <summary>Time spent between maps, where nothing is waiting to happen.</summary>
    internal void Journey(int ticks)
    {
        if (ticks <= 0 || CurrentGameTime is not { } before) return;
        _timers = _timers with { CurrentTick = checked(_timers.CurrentTick + ticks) };
        player.Passed(before, _timers.CurrentTick);
    }

    private ClassicDoorClockSave SaveClock() => new(player.MapPath, _timers, _timerElapsed, _timerFailure);

    private void RestoreClock(ClassicDoorClockSave? saved)
    {
        // Old native saves could not admit scheduled events.
        if (saved is null) return;
        saved.Timers.Validate();
        if (saved.Map != player.MapPath || !double.IsFinite(saved.Elapsed) || saved.Elapsed < 0 || saved.Elapsed >= .1 ||
            TimerContract is null && (saved.Timers.CurrentTick != 0 || saved.Timers.Pending.Count != 0 ||
                saved.Timers.NextSequence != 0 || saved.Elapsed != 0 || saved.Failure is not null))
            throw new InvalidDataException("Saved script clock no longer matches its active campaign/map.");
        foreach (var timer in saved.Timers.Pending)
            if (!OwnsTimer(saved.Map, timer.TargetHandle))
                throw new InvalidDataException("Saved timer has no source-bound native event owner.");
        _timers = saved.Timers;
        _timerElapsed = saved.Elapsed;
        _timerFailure = saved.Failure;
    }

    private void AdvanceScriptTime(double delta)
    {
        if (TimerContract is null) return;
        _timerElapsed += delta;
        if (_timerElapsed < .1 - 1e-9) return;
        // The original ordinary update advances one tick after the elapsed-time
        // threshold and resets its wall-clock marker; it does not catch up a
        // stalled frame by advancing several seconds of game time.
        _timerElapsed = 0;
        if (player.Choice.Campaign == "fallout-2" && player.Combat.Active is null) return;
        AdvanceClock(player.Choice.Campaign == "fallout-2" && player.Combat.Active == true ? _timers.CurrentTick : checked(_timers.CurrentTick + 1), ClassicIntEvents.InstructionBudget);
        Minute();
    }

    // Every script on a map hears of each minute that goes by there, or once of a longer wait.
    private const int MinuteTicks = 600;
    private long? _nextMinute;
    private void Minute()
    {
        _nextMinute ??= _timers.CurrentTick + MinuteTicks;
        if (_timers.CurrentTick < _nextMinute || Conversation is not null || player.Combat.Active == true || player.PendingTravel is not null) return;
        _nextMinute = _timers.CurrentTick + MinuteTicks;
        player.CampaignEvents.PassedMinute();
    }

    /// <summary>Lets game time go by at once, as resting does. Whatever falls due on this map happens on the way.</summary>
    internal void PassTime(int ticks)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(ticks);
        player.Combat.RequireExploration();
        if (TimerContract is null) return;
        var until = checked(_timers.CurrentTick + ticks);
        // An event may end the wait: it can start a fight, a conversation or a journey.
        while (_timers.CurrentTick < until && Conversation is null && player.Combat.Active != true && player.PendingTravel is null)
            AdvanceClock(_timers.Pending.Count != 0 && _timers.Pending[0].DueTick < until ? Math.Max(_timers.Pending[0].DueTick, _timers.CurrentTick + 1) : until, ClassicIntEvents.InstructionBudget);
        Minute();
    }

    private void AdvanceClock(long through, int budget)
    {
        var before = _timers.CurrentTick;
        while (_timers.Pending.Count != 0 && _timers.Pending[0].DueTick <= (through = Math.Max(through, _timers.CurrentTick)))
        {
            // Everyone else waits while somebody talks. What is still due after an endless chain waits for the next tick.
            if (Conversation is not null || budget <= 0) return;
            var delivery = ClassicIntTimerOwner.TakeNextDue(_timers, through);
            var waiting = _timers.Pending.Count;
            try { budget -= Deliver(delivery); }
            catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or FileNotFoundException or OverflowException)
            {
                _timerFailure = $"Timed event stopped on {player.MapPath}: {error.Message}";
                _pendingMessages.Enqueue(_timerFailure);
                if (_timers.Pending.Count == waiting) _timers = delivery.State;
            }
        }
        _timers = ClassicIntTimerOwner.AdvanceIdle(_timers, Math.Max(through, _timers.CurrentTick));
        player.Passed(before, _timers.CurrentTick);
    }

    private int Deliver(ClassicIntTimerDelivery delivery)
    {
        var target = delivery.Event.TargetHandle;
        if (player.Actors.Contains(target - 1))
        {
            player.Actors.Dispatch(target - 1, 22, delivery.Event.FixedParameter, timers: delivery.State);
            return 1;
        }
        if (target == MapController || player.Animations.Contains(target - 1))
        {
            // An object without a timed procedure still consumes its event.
            if (!(target == MapController ? player.CampaignEvents.DispatchTimer(delivery) : player.Animations.DispatchTimer(delivery))) _timers = delivery.State;
            return 1;
        }
        if (player.Spatial.Owner(target) is { } tripwire)
        {
            if (!player.Spatial.DispatchTimer(tripwire, delivery)) _timers = delivery.State;
            return 1;
        }
        if (player.Inventory.Wake(delivery)) return 1;
        // Whoever has gone since asking to be woken is not there to answer.
        if (!_entries.TryGetValue(Key(player.MapPath, target - 1), out var entry))
        {
            _timers = delivery.State;
            return 1;
        }
        if (entry.Failure is not null) throw new NotSupportedException(entry.Failure);
        if (entry.State is null || entry.Definition.Program is null)
            throw new NotSupportedException("Scheduled source object has no admitted timed-event procedure.");
        return Math.Max(1, Run(entry, 22, delivery.State, delivery.Event.FixedParameter).ExecutedInstructions);
    }

    private sealed class UseTransaction(ClassicDoorWorld owner, string map, int? sceneryCaller = null) : IClassicIntObjectUseDispatcher
    {
        internal Dictionary<string, ClassicIntProcedureState> States { get; } = [];
        internal List<int> Later { get; } = [];
        private int _depth;

        public ClassicIntProcedureResult Use(int sourceObject, int targetObject,
            ClassicIntProcedureResult current, int remainingInstructionBudget)
        {
            if (remainingInstructionBudget <= 0 || _depth >= 128)
                throw new InvalidOperationException("Classic INT nested use exceeded its execution budget.");
            var sourceKey = Key(map, sourceObject - 1);
            var targetKey = Key(map, targetObject - 1);
            var fromScenery = _depth == 0 && sourceObject == sceneryCaller;
            if (!fromScenery && !owner._entries.ContainsKey(sourceKey)) throw new NotSupportedException("Script use source has no native interaction owner.");
            if (!owner._entries.TryGetValue(targetKey, out var target))
            {
                // Other scenery answers once this event is over. Characters and the player do nothing when used.
                Later.Add(targetObject);
                return current;
            }
            if (target.Failure is not null) throw new NotSupportedException(target.Failure);
            if (target.Pose.Direction != 0) return current; // A door that is already moving finishes first.
            if (!fromScenery) States[sourceKey] = current.State;
            var state = States.GetValueOrDefault(targetKey) ?? target.State;
            if (target.Definition.Program is not null && state is null)
                throw new NotSupportedException("Script use target has not completed source initialization.");
            state ??= current.State with { ProgramVariables = new Dictionary<int, int>(), ScriptLocalVariables = new Dictionary<int, int>() };
            state = state with
            {
                GlobalVariables = current.State.GlobalVariables,
                MapVariables = current.State.MapVariables,
                RandomState = current.State.RandomState,
                ValueStack = [],
                LocalVariables = new Dictionary<int, int>()
            };
            var world = current.WorldObjects with { ScriptOverrides = false };
            var result = new ClassicIntProcedureResult(state, 0, 0, [], [], world) { ExternalVariables = current.ExternalVariables, ExternalOwners = current.ExternalOwners };
            _depth++;
            try
            {
                if (target.Definition.Program is not null)
                    result = owner.Invoke(target with { State = state }, 6, world,
                        current.ExternalVariables, this, null, sourceObject, remainingInstructionBudget, current.ExternalOwners);
                if (!result.WorldObjects.ScriptOverrides)
                {
                    var door = result.WorldObjects.Doors[targetObject];
                    var canToggle = !door.Locked;
                    if (canToggle && door.Open)
                    {
                        try { owner.CheckClear(target.Definition.Object); }
                        catch (InvalidOperationException) { canToggle = false; }
                    }
                    if (canToggle)
                    {
                        var doors = new Dictionary<int, ClassicIntDoorObjectState>(result.WorldObjects.Doors)
                        { [targetObject] = door with { Open = !door.Open } };
                        result = result with { WorldObjects = result.WorldObjects with { Doors = doors } };
                    }
                }
                var caller = fromScenery ? current.State : States[sourceKey];
                return current with
                {
                    State = current.State with
                    {
                        ProgramVariables = caller.ProgramVariables,
                        ScriptLocalVariables = caller.ScriptLocalVariables,
                        GlobalVariables = result.State.GlobalVariables,
                        MapVariables = result.State.MapVariables,
                        RandomState = result.State.RandomState
                    },
                    ExecutedInstructions = checked(current.ExecutedInstructions + result.ExecutedInstructions),
                    WorldObjects = result.WorldObjects with { ScriptOverrides = current.WorldObjects.ScriptOverrides },
                    ExternalVariables = result.ExternalVariables,
                    ExternalOwners = result.ExternalOwners,
                    MessageEffects = current.MessageEffects.Concat(result.MessageEffects).ToArray(),
                    SoundEffects = current.SoundEffects.Concat(result.SoundEffects).ToArray()
                };
            }
            finally { _depth--; }
        }
    }
}
