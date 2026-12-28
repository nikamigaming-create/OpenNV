using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Everything a mission begins with.</summary>
internal sealed class TacticsStage
{
    internal required TacticsBoard Board { get; init; }
    internal required IReadOnlyList<TacticsSoldier> Soldiers { get; init; }
    internal required TacticsFeelings Feelings { get; init; }
    internal TacticsBrightness Brightness { get; init; } = TacticsBrightness.Daylight;
    internal IReadOnlyList<TacticsStore> Stores { get; init; } = [];
    internal IReadOnlyList<TacticsThing> Things { get; init; } = [];
    internal IReadOnlyList<TacticsDurability> Durability { get; init; } = [];
    internal IReadOnlyList<TacticsArea> Areas { get; init; } = [];
    internal IReadOnlyDictionary<string, SortedDictionary<int, TacticsPost>> Routes { get; init; } = new Dictionary<string, SortedDictionary<int, TacticsPost>>();
    internal Dictionary<int, TacticsCommand> Commands { get; init; } = [];
    internal IReadOnlyList<TacticsSpeech> Speeches { get; init; } = [];
    internal IReadOnlyList<TacticsRule> Rules { get; init; } = [];
}

/// <summary>
/// A mission while it is played: everybody and everything in it, and what they are doing. It knows nothing of pictures or keys. Whoever
/// shows it lets time go by, passes on what the player wants, and takes away what has happened.
/// </summary>
internal sealed class TacticsPlay
{
    internal const int Human = 1;
    internal const float Tick = .05f;

    private readonly TacticsStage _stage;
    private readonly Dictionary<int, TacticsSoldier> _soldiers;
    private readonly Dictionary<int, TacticsStore> _stores;
    private readonly Dictionary<int, TacticsThing> _things;
    private readonly ILookup<string, TacticsSoldier> _tagged;
    private readonly ILookup<string, TacticsDurability> _durable;
    private readonly List<TacticsHappening> _happened = [];
    private readonly TacticsMinds _minds;
    private readonly TacticsScript _script;
    // Things that came into the mission after it had begun, by their numbers. These count down from the lowest there was.
    private readonly SortedDictionary<int, TacticsGearKind> _brought = [];
    private double _owed;
    private int _lowest;

    internal TacticsPlay(TacticsStage stage, TacticsDice dice)
    {
        (_stage, Dice) = (stage, dice);
        (Ways, Sight) = (new(stage.Board), new(stage.Board));
        _soldiers = stage.Soldiers.ToDictionary(soldier => soldier.Slot);
        _stores = stage.Stores.ToDictionary(store => store.Slot);
        _things = stage.Things.ToDictionary(thing => thing.Slot);
        _tagged = stage.Soldiers.ToLookup(soldier => soldier.Sheet.Tag, StringComparer.OrdinalIgnoreCase);
        _durable = stage.Durability.ToLookup(fixture => fixture.Tag, StringComparer.OrdinalIgnoreCase);
        (Legs, Fight) = (new(this), new(this));
        Handwork = new(this, Legs);
        Command = new(this);
        Turns = new(this);
        Growth = new(this);
        Wounds = new(this);
        var patrols = new TacticsPatrols(this, Legs, stage.Routes);
        _minds = new(this, patrols);
        _script = new(this, stage.Rules);
        foreach (var soldier in stage.Soldiers) Ways.Know(soldier.Foothold);
        _lowest = stage.Soldiers.SelectMany(soldier => soldier.Carried).Concat(stage.Stores.SelectMany(store => store.Items)).Select(gear => gear.Slot).Append(0).Min();
        patrols.Prepare();
    }

    internal TacticsBoard Board => _stage.Board;
    internal TacticsBrightness Brightness => _stage.Brightness;
    internal TacticsFeelings Feelings => _stage.Feelings;
    internal TacticsStory Story { get; } = new();
    internal TacticsPathfinder Ways { get; }
    internal TacticsSight Sight { get; }
    internal TacticsDice Dice { get; }
    internal TacticsFight Fight { get; }
    internal TacticsLegs Legs { get; }
    internal TacticsHandwork Handwork { get; }
    internal TacticsSquad Command { get; }
    internal TacticsTurns Turns { get; }
    internal TacticsGrowth Growth { get; }
    internal TacticsWounds Wounds { get; }
    internal double Seconds { get; private set; }

    /// <summary>How much has gone by of the way from the last step to the next one, from nothing to one. Whoever shows people shows them that far between the two.</summary>
    internal float Between => (float)Math.Clamp(_owed / Tick, 0, 1);

    internal IReadOnlyCollection<TacticsSoldier> Soldiers => _soldiers.Values;
    internal IReadOnlyCollection<TacticsStore> Stores => _stores.Values;
    internal IReadOnlyCollection<TacticsThing> Things => _things.Values;
    internal IEnumerable<TacticsSoldier> Squad => _soldiers.Values.Where(soldier => soldier.Sheet.Player == Human);

    internal TacticsSoldier? Soldier(int slot) => _soldiers.GetValueOrDefault(slot);
    internal TacticsStore? Store(int slot) => _stores.GetValueOrDefault(slot);
    internal TacticsThing? Thing(int slot) => _things.GetValueOrDefault(slot);
    internal TacticsGate? Gate(int slot) => Board.Gates.FirstOrDefault(gate => gate.Slot == slot);
    internal IEnumerable<TacticsSoldier> Tagged(string tag) => _tagged[tag];
    internal IEnumerable<TacticsDurability> Durable(string tag) => _durable[tag];
    internal TacticsArea? Zone(string name) => _stage.Areas.FirstOrDefault(area => area.Name.Equals(name, StringComparison.OrdinalIgnoreCase));

    internal TacticsCommand CommandOf(int player)
    {
        if (!_stage.Commands.TryGetValue(player, out var command)) _stage.Commands[player] = command = new();
        return command;
    }

    internal void Tell(TacticsHappening happening) => _happened.Add(happening);

    /// <summary>What has happened since somebody last asked.</summary>
    internal IReadOnlyList<TacticsHappening> TakeHappenings()
    {
        var happened = _happened.ToArray();
        _happened.Clear();
        return happened;
    }

    internal bool AreEnemies(TacticsSoldier one, TacticsSoldier other)
    {
        if (one.Sheet.Player == other.Sheet.Player || one.Sheet.AlwaysFriendly || other.Sheet.AlwaysFriendly) return false;
        return Feelings.Hates(one.Sheet.Player, other.Sheet.Player) || Feelings.Hates(other.Sheet.Player, one.Sheet.Player) || CommandOf(one.Sheet.Player).Victim?.Is(other) == true;
    }

    /// <summary>Lets time go by. It stands still while a window waits to be closed, while it is up to the player to act in a fight by turns, and once the mission is over.</summary>
    internal void Advance(double seconds)
    {
        for (_owed += seconds; _owed >= Tick; _owed -= Tick)
        {
            if (Story.Windows.Count > 0 || Story.End is not null || Turns.Waits)
            {
                _owed = Tick;
                // Nobody walks on the spot while time stands still.
                foreach (var soldier in _soldiers.Values) soldier.Before = soldier.Spot;
                return;
            }
            Step();
        }
    }

    private void Step()
    {
        Seconds += Tick;
        foreach (var timer in Story.Timers.Values)
            if (timer.Runs) timer.Seconds = Math.Max(0, timer.Seconds + (timer.Down ? -Tick : Tick));
        foreach (var soldier in _soldiers.Values)
        {
            soldier.Before = soldier.Spot;
            if (!soldier.IsHere) continue;
            Wounds.Recover(soldier);
            if (Turns.MayAct(soldier)) Act(soldier);
            else if (soldier is { IsMoving: true, Task: TacticsWalk last }) Legs.Walk(soldier, last, Tick);
            if (soldier.IsAwake) _minds.Think(soldier);
        }
        Turns.Step();
        _script.Step();
        // Without anybody left to command there is nothing more to play.
        if (Story.End is null && !Squad.Any(soldier => !soldier.IsDead)) Story.End = "Death Screen";
    }

    private void Act(TacticsSoldier soldier)
    {
        var points = soldier.ActionPoints;
        if (!Turns.IsOn) TacticsFight.Rest(soldier, Tick);
        switch (soldier.Task)
        {
            case TacticsWalk walk: Legs.Walk(soldier, walk, Tick); break;
            case TacticsSteer steer: Legs.Steer(soldier, steer, Tick); break;
            case TacticsFollow follow: Legs.Follow(soldier, follow); break;
            case TacticsAttack attack: Fight.Pursue(soldier, attack); break;
            case { } work: Handwork.Do(soldier, work); break;
        }
        if (soldier.ActionPoints != points || soldier.Spot != soldier.Before) Turns.Progress(soldier);
    }

    /// <summary>Writes down how everything stands.</summary>
    /// <param name="mission">The file the mission was read from, and <paramref name="squad"/> those who came along, as they were at the beginning.</param>
    internal TacticsSave Save(string mission, IReadOnlyList<TacticsTraveller> squad) => new()
    {
        Mission = mission,
        Squad = squad,
        Chance = Dice.State,
        Seconds = Seconds,
        Owed = _owed,
        Soldiers = [.. _soldiers.Values.Select(TacticsKeeper.Write)],
        Stores = [.. _stores.Values.Select(TacticsKeeper.Write)],
        Gates = [.. Board.Gates.Select(gate => new TacticsSavedGate(gate.Slot, gate.IsOpen, gate.IsLocked))],
        ThingsOn = [.. _things.Values.Where(thing => thing.IsOn).Select(thing => thing.Slot)],
        DestroyedFixtures = [.. _stage.Durability.Where(fixture => fixture.Destroyed).Select(fixture => fixture.Slot)],
        Brought = _brought,
        Commands = [.. _stage.Commands.Select(command => command.Value.Save(command.Key))],
        Feelings = Feelings.Save(),
        Story = Story.Save(),
        Triggers = _script.Save(),
        Spotted = [.. _minds.Spotted],
        Choice = Command.Save(),
        Turns = Turns.Save(),
    };

    /// <summary>Goes on where a save was made. The mission has to have just been set up, with the same people.</summary>
    internal void Restore(TacticsSave save)
    {
        var destroyed = save.DestroyedFixtures.ToHashSet();
        if (destroyed.Count != save.DestroyedFixtures.Count || _stage.Durability.Count(fixture => destroyed.Contains(fixture.Slot)) != destroyed.Count)
            throw new InvalidDataException("The save names an unknown or duplicate destroyed fixture.");
        foreach (var fixture in _stage.Durability) fixture.Destroyed = destroyed.Contains(fixture.Slot);
        _brought.Clear();
        foreach (var (slot, kind) in save.Brought) _brought[slot] = kind;
        _lowest = _brought.Keys.Append(_lowest).Min();
        var keeper = TacticsKeeper.For(this, _brought);
        Dice.Restore(save.Chance);
        (Seconds, _owed) = (save.Seconds, save.Owed);
        foreach (var saved in save.Soldiers) keeper.Restore(_soldiers[saved.Slot], saved);
        _stores.Clear();
        foreach (var saved in save.Stores) _stores[saved.Slot] = keeper.Restore(saved);
        foreach (var saved in save.Gates)
            if (Gate(saved.Slot) is { } gate) (gate.IsOpen, gate.IsLocked) = (saved.IsOpen, saved.IsLocked);
        foreach (var thing in _things.Values) thing.IsOn = save.ThingsOn.Contains(thing.Slot);
        _stage.Commands.Clear();
        foreach (var saved in save.Commands) _stage.Commands[saved.Player] = TacticsCommand.Of(saved);
        Feelings.Restore(save.Feelings);
        Story.Restore(save.Story);
        _script.Restore(save.Triggers);
        _minds.Spotted.UnionWith(save.Spotted);
        Command.Restore(save.Choice);
        Turns.Restore(save.Turns);
    }

    /// <summary>The player has seen the window.</summary>
    internal void CloseWindow()
    {
        if (!Story.Windows.TryDequeue(out var window)) return;
        if (window.Kind is TacticsWindowKind.Text or TacticsWindowKind.Speech) Story.Said.Add(window);
        foreach (var name in window.Events) Story.Note(TacticsStory.SpeechEvent(name), Seconds);
    }

    /// <summary>Lets somebody say one of the lines of a speech. Gives the window it is said in, or nothing when it floats over their head.</summary>
    internal TacticsWindow? Speak(TacticsSoldier speaker, string name)
    {
        if (_stage.Speeches.FirstOrDefault(speech => speech.Name.Equals(name, StringComparison.OrdinalIgnoreCase)) is not { Lines.Count: > 0 } speech)
        {
            Story.Unsupported.Add($"the speech {name}, which has no lines");
            return null;
        }
        var line = speech.Lines[Dice.Roll(0, speech.Lines.Count - 1)];
        string[] events = [.. new[] { line.Event, speech.Event }.Where(event_ => event_.Length > 0)];
        if (speech.InWindow) return new(TacticsWindowKind.Speech, [line.Key], speaker.Slot, events);
        Tell(new TacticsSpoke(speaker.Slot, line.Key));
        foreach (var said in events) Story.Note(TacticsStory.SpeechEvent(said), Seconds);
        return null;
    }

    /// <summary>Whether something with this tag is open or on.</summary>
    internal bool IsOn(string tag) =>
        Board.Gates.Any(gate => gate.IsOpen && Is(gate.Tag, tag)) || _things.Values.Any(thing => thing.IsOn && Is(thing.Tag, tag)) || _stores.Values.Any(store => store.IsOpen && Is(store.Tag, tag));

    /// <summary>Opens and shuts, or switches on and off, everything with this tag. Says no when there is nothing.</summary>
    internal bool Set(string tag, bool on)
    {
        var found = false;
        foreach (var gate in Board.Gates.Where(gate => Is(gate.Tag, tag)))
        {
            found = true;
            if (gate.IsOpen == on) continue;
            gate.IsOpen = on;
            Tell(new TacticsGateMoved(gate.Slot, on));
        }
        foreach (var thing in _things.Values.Where(thing => Is(thing.Tag, tag)))
        {
            (found, thing.IsOn) = (true, on);
            Tell(new TacticsSwitched(thing.Slot, on));
        }
        foreach (var store in _stores.Values.Where(store => Is(store.Tag, tag))) (found, store.IsOpen) = (true, on);
        return found;
    }

    private static bool Is(string tag, string asked) => asked.Length > 0 && tag.Equals(asked, StringComparison.OrdinalIgnoreCase);

    /// <summary>Puts down what somebody drops, where they stand.</summary>
    internal void Drop(TacticsSoldier soldier, TacticsGear gear)
    {
        soldier.Pack.Remove(gear);
        _stores[gear.Slot] = new(gear.Slot, gear.Kind.Tag, soldier.Spot, lies: true) { Items = [gear] };
        Tell(new TacticsDropped(soldier.Slot, gear.Slot));
    }

    /// <summary>Unpacks a thing that was not in the mission when it began, such as goods that have just come in.</summary>
    internal TacticsGear Bring(TacticsLuggage luggage)
    {
        var gear = luggage.Unpack(--_lowest);
        _brought[gear.Slot] = gear.Kind;
        return gear;
    }

    /// <summary>Takes some off a heap, which stays where it is with the rest.</summary>
    internal TacticsGear Split(TacticsGear heap, int count)
    {
        heap.Count -= count;
        return Bring(TacticsLuggage.Of(heap) with { Count = count });
    }

    internal void Clear(TacticsStore store)
    {
        if (store.Lies && store.Items.Count == 0) _stores.Remove(store.Slot);
    }
}
