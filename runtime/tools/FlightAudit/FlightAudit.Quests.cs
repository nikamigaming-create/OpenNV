using System.Globalization;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Plays quests in the running game. OPENNV_QUESTS names a file of ways, as the development lab's quest-proof writes it, and the quests to
/// play, one after another in the same game. For each step it goes where the cause is, then talks, takes, reads, opens, treads or kills there
/// as a player would, and sees whether the quest moves on. No step is ever set by hand; what does not move is named with what was tried.
/// </summary>
public sealed partial class FlightAudit
{
    private sealed record Way(uint Quest, string Kind, int Index, string Cause, uint Source, string When, string Text, string Value, Need[] Needs);
    /// <summary>Something that has to be so first. With <c>Either</c> it is one of several that would do.</summary>
    private sealed record Need(string Kind, uint Form, int Index, string Sign, double Value, bool Either);
    private readonly Dictionary<uint, List<(int Index, int Flags)>> _steps = [];
    private readonly Dictionary<string, uint> _quests = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<(string Kind, uint Form, int Index), List<Way>> _ways = [];
    private readonly Dictionary<uint, (uint Topic, (uint Reference, uint Thing)[] Bodies)> _where = [];
    private readonly Dictionary<uint, (uint Reference, uint Thing)[]> _placed = [];
    private readonly Dictionary<uint, List<uint>> _leadsTo = [];
    private readonly Dictionary<uint, List<(uint Info, uint[] Who, Need[] Needs, uint[] Leads)>> _lines = [];
    private readonly Dictionary<uint, (uint Reference, bool Opposite)> _parents = [];
    private readonly Dictionary<uint, string[]> _bearers = [];
    private readonly Dictionary<uint, uint> _marks = [];
    private readonly HashSet<uint> _told = [];
    private readonly Dictionary<FalloutFormKey, Need[]> _hears = [];

    // Patience is counted in the game's own time, so a game that runs as fast as the processor can plays just as it would at its usual pace.
    // What is read from the disk meanwhile takes its own time, and that is waited for by the clock on the wall.
    private double _now;
    private ulong _wall;
    private ulong Now => (ulong)_now;
    private bool Late => Now > _until || Now > _stepUntil || Time.GetTicksMsec() > _sitting;
    private void Pass(double delta)
    {
        var wall = Time.GetTicksMsec();
        var passed = (double)(wall - _wall);
        _wall = wall;
        var played = delta * 1000;
        _now += _game.FlightReady && !_game.Travelling && _game.GroundSettled ? played : Math.Min(played, passed);
    }

    private bool _going;
    // A playthrough may take many sittings: it stops in time, is saved, and goes on from there.
    private readonly ulong _sitting = double.TryParse(OS.GetEnvironment("OPENNV_QUEST_SITTING"), CultureInfo.InvariantCulture, out var sitting) ? (ulong)(1000 * sitting) : ulong.MaxValue;
    private async Task Save()
    {
        await EndTalk();
        _game.PlaySaved(true);
        var since = Time.GetTicksMsec();
        while (!_game.PlaySaved(false) && Time.GetTicksMsec() - since < 40000)
        {
            Answer();
            await Wait(.5);
        }
        Report($"OPENNV_QUEST_{(_game.PlaySaved(false) ? "SAVED" : "UNSAVED held by " + _game.PlaySaveHeld)} after {(Time.GetTicksMsec() - since) / 1000f:f1} s");
    }

    private async Task PlayQuests(string asked)
    {
        OpenNV.Runtime.World.Cells.NativeNavigationWorkSchedule.BudgetMilliseconds = 10; // Finding the way sooner changes nothing about the way.
        var parts = asked.Split(';');
        foreach (var row in File.ReadLines(parts[0]).Select(line => line.Split('\t')))
            if (row[0] == "STAGE")
            {
                var quest = Hex(row[1]);
                if (!_steps.TryGetValue(quest, out var steps)) _steps.Add(quest, steps = []);
                steps.Add((int.Parse(row[3], CultureInfo.InvariantCulture), int.Parse(row[4], CultureInfo.InvariantCulture)));
                _quests[row[2]] = quest;
            }
            else if (row[0] == "WAY")
            {
                var way = new Way(Hex(row[1]), row[2], Whole(row[3]), row[4], Hex(row[5]), row[6], row[7], row[8], Needs(row[9]));
                var key = (way.Kind, way.Quest, way.Index);
                if (!_ways.TryGetValue(key, out var ways)) _ways.Add(key, ways = []);
                ways.Add(way);
            }
            else if (row[0] == "WHERE") _where[Hex(row[1])] = (Hex(row[2]), Bodies(row[3]));
            else if (row[0] == "HEARS") _hears[_game.PlayKey(Hex(row[1]))] = Needs(row[2]);
            else if (row[0] == "IN") _marks[Hex(row[1])] = Hex(row[2]);
            else if (row[0] == "PLACED") _placed[Hex(row[1])] = Bodies(row[2]);
            else if (row[0] == "PARENT") _parents[Hex(row[1])] = (Hex(row[2]), row[3] == "1");
            else if (row[0] == "BEARER") _bearers[Hex(row[1])] = row[2].Split(' ', StringSplitOptions.RemoveEmptyEntries);
            else if (row[0] == "ASK")
            {
                var topic = Hex(row[2]);
                if (!_lines.TryGetValue(topic, out var lines)) _lines.Add(topic, lines = []);
                lines.Add((Hex(row[1]), [.. row[3].Split(' ', StringSplitOptions.RemoveEmptyEntries).Select(Hex)], Needs(row[4]), [.. row[5].Split(' ', StringSplitOptions.RemoveEmptyEntries).Select(Hex)]));
            }
            else if (row[0] == "LINK")
            {
                var to = Hex(row[2]);
                if (!_leadsTo.TryGetValue(to, out var from)) _leadsTo.Add(to, from = []);
                from.Add(Hex(row[1]));
            }
        // What only ever holds the time of day is a question of when to come, and for that a player waits.
        var clocks = _ways.Where(pair => pair.Key.Kind == "var" && (pair.Key.Form == 0x38 || pair.Value.All(way => way.Text.TrimEnd(' ', ')').EndsWith("to getcurrenttime", StringComparison.OrdinalIgnoreCase)))).Select(pair => (pair.Key.Form, pair.Key.Index)).ToHashSet();
        Need Timed(Need need) => need.Kind == "var" && clocks.Contains((need.Form, need.Index)) ? need with { Kind = "hour", Form = 0x38, Index = 0 } : need;
        foreach (var ways in _ways.Values) for (var index = 0; index < ways.Count; index++) if (ways[index].Needs.Any(need => Timed(need) != need)) ways[index] = ways[index] with { Needs = [.. ways[index].Needs.Select(Timed)] };
        OpenNotes();
        _game.PlaySay(_game.PlayKey(0x14), "player.removescriptpackage");
        _game.PlaySay(_game.PlayKey(0x14), "enableplayercontrols");
        // A traveller has a pistol by the time these quests are met.
        // And they know their trades: what only a skilled hand can do is what is tried here, too.
        if (!_going) foreach (var skill in new[] { "Barter", "BigGuns", "EnergyWeapons", "Explosives", "Lockpick", "Medicine", "MeleeWeapons", "Repair", "Science", "SmallGuns", "Sneak", "Speech", "Throwing", "Unarmed" }) _game.PlaySay(_game.PlayKey(0x14), $"player.setav {skill} 100");
        _game.PlayUnfelled();
        if (!_going)
        {
            _game.PlaySay(_game.PlayKey(0x14), "player.additem 0000434F 1");
            _game.PlaySay(_game.PlayKey(0x14), "player.additem 00004241 200");
        }
        var wanted = parts[1].Split(',', StringSplitOptions.RemoveEmptyEntries);
        var ended = 0;
        var open = wanted.ToList();
        var moved = true;
        _open.UnionWith(wanted.Where(_quests.ContainsKey).Select(name => _quests[name]));
        // Somebody may want one thing finished before they talk about another: whatever is left is gone back to for as long as anything moves.
        for (var round = 0; open.Count > 0 && moved && round < 6 && Time.GetTicksMsec() < _sitting; round++)
        {
            moved = false;
            foreach (var name in open.ToArray())
            {
                // Some have goals to show but no step and no end of their own.
                if (!_quests.ContainsKey(name))
                {
                    GD.Print($"OPENNV_QUEST {name} no steps");
                    open.Remove(name);
                    continue;
                }
                if (Time.GetTicksMsec() > _sitting) break;
                var began = Now;
                var stood = Standing(_quests.GetValueOrDefault(name));
                var over = false;
                try { over = await PlayQuest(name, _quests[name]); }
                catch (Exception error) when (error is TimeoutException or InvalidOperationException or KeyNotFoundException or NotSupportedException or InvalidDataException)
                {
                    Report($"OPENNV_QUEST_STOPPED {name} {error.GetType().Name} {error.Message}");
                }
                GD.Print($"OPENNV_QUEST {name} {Standing(_quests.GetValueOrDefault(name))} seconds={(Now - began) / 1000} round={round}");
                if (over)
                {
                    ended++;
                    open.Remove(name);
                    _open.Remove(_quests[name]);
                }
                if (over || Standing(_quests.GetValueOrDefault(name)) != stood)
                {
                    moved = true;
                    await Save();
                }
            }
        }
        await Save();
        GD.Print($"OPENNV_FLIGHT_PASS quests={wanted.Length} ended={ended}");
        GetTree().Quit();
        static uint Hex(string text) => uint.Parse(text, NumberStyles.HexNumber, CultureInfo.InvariantCulture);
        static int Whole(string text) => int.Parse(text, CultureInfo.InvariantCulture);
        static (uint, uint)[] Bodies(string text) => [.. text.Split(' ', StringSplitOptions.RemoveEmptyEntries).Select(body => body.Split(':')).Select(body => (Hex(body[0]), Hex(body[1])))];
        static Need[] Needs(string text) => [.. text.Split(' ', StringSplitOptions.RemoveEmptyEntries).Select(need => need.Split(',')).Select(need => new Need(need[0], Hex(need[1]), Whole(need[2]), need[3], double.Parse(need[4], CultureInfo.InvariantCulture), need[5] == "or"))];
    }

    private string Standing(uint quest)
    {
        if (quest == 0) return "unknown";
        if (!_steps.ContainsKey(quest) && _game.PlayQuestless(quest)) return "no quest";
        var key = _game.PlayKey(quest);
        var state = _game.PlayQuests;
        var steps = (_steps.GetValueOrDefault(quest) ?? []).Select(step => step.Index).Distinct().Order().ToArray();
        return $"{(state.IsFailed(key) ? "FAILED" : state.IsCompleted(key) ? "ENDED" : state.IsRunning(key) ? "OPEN" : "NOT STARTED")} done={string.Join(',', steps.Where(step => state.StageDone(key, (short)step)))} missing={string.Join(',', steps.Where(step => !state.StageDone(key, (short)step)))}";
    }

    private int _depth, _cut, _reach;
    private ulong _until, _stepUntil = ulong.MaxValue, _patience;
    private readonly Dictionary<string, long> _vain = [];
    // Everything brought about so far, each counted once, so that doing the same thing over and over is not taken for getting on.
    private readonly HashSet<string> _gained = [];
    // Whoever gets on with a quest stays with it.
    private void Gain(string name)
    {
        if (!_gained.Add(name)) return;
        _until = Now + _patience;
        if (_stepUntil != ulong.MaxValue) _stepUntil = Math.Max(_stepUntil, Now + 60000);
    }
    private async Task<bool> PlayQuest(string name, uint quest)
    {
        var state = _game.PlayQuests;
        var key = _game.PlayKey(quest);
        _questInHand = name;
        _questForm = quest;
        Report($"OPENNV_QUEST_BEGIN {name} {Standing(quest)}");
        _patience = 1000 * ulong.Parse(OS.GetEnvironment("OPENNV_QUEST_SECONDS") is { Length: > 0 } given ? given : "420", CultureInfo.InvariantCulture);
        _until = Now + _patience;
        bool Ended() => state.IsCompleted(key) || state.IsFailed(key);
        var tried = new HashSet<string>();
        // From the first step on; steps that spoil the quest come last.
        // What can be done straight away comes before what takes a long chain of errands.
        for (_reach = 1; _reach <= 13 && !Ended() && !Late;)
        {
            var again = false;
            var stood = Standing(quest);
            // The nearest open steps are thought through first; what lies further on only once those give nothing.
            foreach (var step in _steps[quest].Where(step => (step.Flags & 2) == 0).OrderBy(step => step.Index).Select(step => step.Index).Distinct().Where(step => !state.StageDone(key, (short)step) && (_reach >= 7 || step > Furthest(quest))).OrderBy(step => step < Furthest(quest)).Take(_reach + 1).ToArray())
            {
                if (Ended()) break;
                if (state.StageDone(key, (short)step)) continue;
                // No single step may use up all the time.
                _stepUntil = Now + (ulong)(60 + 30 * _reach) * 1000;
                try
                {
                    if (await Achieve(new("stage", quest, step, "==", 1, false), [], tried)) again = true;
                }
                finally
                {
                    _stepUntil = ulong.MaxValue;
                }
                // Once the quest has moved on by itself, the first open step is looked at anew.
                if (Standing(quest) != stood)
                {
                    again = true;
                    break;
                }
            }
            if (!Ended() && Standing(quest) == stood && (_reach >= 7 || _steps[quest].All(step => (step.Flags & 2) != 0 || step.Index < Furthest(quest) || state.StageDone(key, (short)step.Index))) && await Achieve(new("done", quest, 0, "==", 1, false), [], tried)) again = true;
            if (Standing(quest) != stood) _until = Now + _patience;
            _reach = again ? 1 : _reach + 3;
        }
        return Ended();
    }

    // How far a quest has come. An open step behind that was most likely another way in, and comes last.
    private int Furthest(uint quest) => _steps[quest].Where(step => _game.PlayQuests.StageDone(_game.PlayKey(quest), (short)step.Index)).Select(step => step.Index).DefaultIfEmpty(-1).Max();
    private static bool Fits(string sign, double value, double wanted) => sign switch { "==" => value == wanted, "!=" => value != wanted, ">" => value > wanted, ">=" => value >= wanted, "<" => value < wanted, _ => value <= wanted };

    /// <summary>Whether it is so in the running game now. Nothing when the game cannot say.</summary>
    private bool? So(Need need)
    {
        var state = _game.PlayQuests;
        try
        {
            switch (need.Kind)
            {
                case "at": return Fits(need.Sign, state.Stage(_game.PlayKey(need.Form)), need.Value);
                case "stage": return state.StageDone(_game.PlayKey(need.Form), (short)need.Index);
                case "runs": return state.IsRunning(_game.PlayKey(need.Form));
                case "done": return state.IsCompleted(_game.PlayKey(need.Form));
                case "failed": return state.IsFailed(_game.PlayKey(need.Form));
                case "shown": return state.ObjectiveDisplayed(_game.PlayKey(need.Form), (uint)need.Index);
                case "met": return state.ObjectiveCompleted(_game.PlayKey(need.Form), (uint)need.Index);
                case "on": return _game.PlayAbsent(_game.PlayKey(need.Form)) is null;
                case "off": return _game.PlayAbsent(_game.PlayKey(need.Form)) is not null;
                case "place": return _game.PlayWithin(_game.PlayKey(need.Form));
                case "near": return _game.PlayAway(_game.PlayKey(need.Form)) < need.Index * _game.PlayMetres;
                case "topic": return _game.PlayTopic(need.Form);
                case "dead": return _game.PlayDead(_game.PlayKey(need.Form));
                case "thing": return Fits(need.Sign, _game.PlayHas(_game.PlayKey(need.Form)), need.Value);
                case "laid": return Fits(need.Sign, _game.PlayLaid(_game.PlayKey((uint)need.Index), _game.PlayKey(need.Form)), need.Value);
                case "fallen": return Fits(need.Sign, _placed.GetValueOrDefault(need.Form)?.Count(body => _game.PlayExists(body.Reference) && _game.PlayDead(_game.PlayKey(body.Reference))) ?? 0, need.Value);
                case "hour": return Fits(need.Sign, _game.PlayHour, need.Value);
                case "var" when _bearers.GetValueOrDefault(need.Form) is { Length: > 0 } bearers:
                    return bearers[0] == "GLOB" ? Fits(need.Sign, _game.PlayGlobal(need.Form), need.Value) : bearers.Any(bearer => Fits(need.Sign, _game.PlayVariable(uint.Parse(bearer, NumberStyles.HexNumber, CultureInfo.InvariantCulture), (uint)need.Index), need.Value));
                default: return null;
            }
        }
        catch (Exception error) when (error is InvalidOperationException or KeyNotFoundException or InvalidDataException or NotSupportedException or ArgumentException)
        {
            return null;
        }
    }
    private static string Deed(string need, Way way) => $"{need} <- {way.Source:x8} {way.When}";
    private static string Told(Need need) => $"{need.Kind} {need.Form:x8} {need.Index} {need.Sign} {need.Value}";

    /// <summary>Makes something come about in the running game: what it asks for first, then the deed itself.</summary>
    private async Task<bool> Achieve(Need need, HashSet<string> trail, HashSet<string> tried)
    {
        if (So(need) == true) return true;
        var name = Told(need);
        // Any step that brings the quest far enough will do, and the first of them is the nearest.
        if (need.Kind == "at")
        {
            foreach (var step in (_steps.GetValueOrDefault(need.Form) ?? []).Select(step => step.Index).Distinct().Order().Where(step => Fits(need.Sign, step, need.Value) && _ways.ContainsKey(("stage", need.Form, step))).ToArray())
                if (Late) return false; else if (await Achieve(new("stage", need.Form, step, "==", 1, false), trail, tried) && So(need) == true) return true;
            return So(need) == true;
        }
        // Picking something up is no errand of its own, so it is never put off for being too far down the chain.
        if (_depth >= _reach && need.Kind == "thing" && !Late && _vain.GetValueOrDefault(name, -1) != _game.PlayQuests.ProgressRevision && await Fetch(need)) return true;
        if (_depth >= _reach || trail.Contains(name))
        {
            _cut++;
            return false;
        }
        if (Late || _vain.GetValueOrDefault(name, -1) == _game.PlayQuests.ProgressRevision || !trail.Add(name)) return false;
        _depth++;
        var pad = new string(' ', _depth);
        var cut = _cut;
        try
        {
            if (need.Kind is "dead" or "fallen" or "thing" && await Fetch(need)) return true;
            if (need.Kind == "laid") return await Lay(need, trail, tried);
            if (need.Kind == "hour")
            {
                // Noon suits most of what is asked of a time, and midnight the rest.
                var aim = new[] { 12, 0, 6, 18, 21, 3, (int)need.Value, (int)need.Value - 1, (int)need.Value + 1 }.FirstOrDefault(hour => hour is >= 0 and < 24 && Fits(need.Sign, hour + .5, need.Value), -1);
                if (aim < 0) return false;
                await EndTalk();
                for (var hours = 0; hours < 30 && (int)_game.PlayHour != aim && !Late; hours++)
                {
                    if (!_game.PlayWaitHour()) break;
                    await Frames(5);
                }
                Report($"OPENNV_QUEST_WAITED {pad}{name}: it is {_game.PlayHour:f1}");
                return So(need) == true;
            }
            if (need.Kind is "place" or "near")
            {
                var mark = need.Kind == "near" ? need.Form : _marks.GetValueOrDefault(need.Form);
                if (mark == 0 || !_game.PlayExists(mark))
                {
                    Report($"OPENNV_QUEST_NOWAY {pad}{name}");
                    return false;
                }
                await Reach(_game.PlayKey(mark), need.Kind == "near" ? Math.Max(1.6f, need.Index * _game.PlayMetres * .6f) : 1.6f);
                await Wait(1);
                var there = So(need) == true;
                Report($"OPENNV_QUEST_{(there ? "MOVED" : "STILL")} {pad}{name}: {_game.PlayPlace}");
                return there;
            }
            var ways = (_ways.GetValueOrDefault((need.Kind, need.Form, need.Index)) ?? []).Where(way => need.Kind != "var" || way.Value == "?" || way.Value.Split(',').Any(value => Fits(need.Sign, double.Parse(value, CultureInfo.InvariantCulture), need.Value)))
                .OrderBy(way => way.When == "ondeath" || way.Needs.Any(first => !first.Either && first.Kind is "dead" or "fallen")).ThenBy(way => Known("deed", Deed(name, way)) switch { { Worked: > 0 } => 0, { Failed: > 1 } => 2, _ => 1 }).ThenBy(way => way.Needs.Count(first => !first.Either && So(first) == false)).ThenBy(way => way.Cause is "PACK" or "QUST").ThenBy(way => way.Value == "?").ToArray();
            if (need.Kind == "on" && _parents.TryGetValue(need.Form, out var parent) && await Achieve(new(parent.Opposite ? "off" : "on", parent.Reference, 0, "==", 1, false), trail, tried))
            {
                await Wait(1);
                if (So(need) == true) return true;
            }
            // A script that counts up over several things in one go has to find all of them at once.
            if (need is { Kind: "var", Value: > 1 } && ways.Where(way => way.Cause == "SCPT" && way.Value == "?" && way.Text.EndsWith("+ 1", StringComparison.Ordinal)).GroupBy(way => (way.Source, way.When)).FirstOrDefault(group => group.Count() >= need.Value) is { } counted)
                ways = [counted.First() with { Needs = [.. counted.SelectMany(way => way.Needs).Distinct()] }, .. ways];
            if (ways.Length == 0) Report($"OPENNV_QUEST_NOWAY {pad}{name}");
            // What counts up by itself has to be set going first: a ceremony, a countdown. Then it is watched for as long as it moves.
            if (need is { Kind: "var", Value: > 1 } && ways.Any(way => way.Value == "?" && way.Text.EndsWith("+ 1)", StringComparison.Ordinal) | way.Text.EndsWith("+ 1", StringComparison.Ordinal) | way.Text.EndsWith("+ 1 )", StringComparison.Ordinal)))
            {
                var steps = (_ways.GetValueOrDefault((need.Kind, need.Form, need.Index)) ?? []).SelectMany(way => way.Value == "?" ? [] : way.Value.Split(',')).Select(value => double.Parse(value, CultureInfo.InvariantCulture)).Where(value => value > 0 && value < need.Value).Distinct().Order().ToArray();
                bool Past(double value) => So(need with { Sign = ">=", Value = value }) == true;
                foreach (var step in steps)
                {
                    if (!Past(step) && !await Achieve(new("var", need.Form, need.Index, ">=", step, false), trail, tried)) break;
                    var reached = step;
                    for (var still = Now; So(need) != true && Now - still < 40000 && !Late;)
                    {
                        Answer();
                        await Wait(.5);
                        while (reached < need.Value && Past(reached + 1))
                        {
                            reached++;
                            still = Now;
                        }
                    }
                    Report($"OPENNV_QUEST_COUNT {pad}{name} from {step} reached {reached}");
                    if (So(need) == true) return true;
                }
            }
            foreach (var way in ways)
            {
                if (So(need) == true) return true;
                if (Late || Skipped()) return false;
                // What is asked for outright comes first. One of several that would do is only looked for where nobody has to die for it.
                foreach (var first in way.Needs.OrderBy(first => first.Kind is "place" or "near" ? 2 : first.Kind is "dead" or "fallen" ? 1 : 0)) if (So(need) == true) return true;
                else if (So(first) == false && !(Pressing(way, first) && Button(first) is null) && !(first.Either && first.Kind is "dead" or "fallen" or "off"))
                {
                    if (!await Achieve(first, trail, tried) && !first.Either) break;
                }
                if (way.Needs.FirstOrDefault(first => !first.Either && So(first) == false && !Pressing(way, first)) is { } lacking)
                {
                    Report($"OPENNV_QUEST_LACKS {pad}{name} <- {way.Text}: {Told(lacking)}");
                    continue;
                }
                // Where one of several would do and none of them is so, the deed is known to come to nothing.
                if (way.Needs.Where(first => first.Either).ToArray() is { Length: > 0 } any && any.All(first => So(first) == false && !Pressing(way, first)))
                {
                    Report($"OPENNV_QUEST_LACKS {pad}{name} <- {way.Text}: any of {string.Join(" or ", any.Select(Told))}");
                    continue;
                }
                if (So(need) == true) return true;
                if (way.Cause == "QUST")
                {
                    await Wait(1);
                    continue;
                }
                if (!tried.Add($"{way.Source:x8} {way.When} {name} {string.Join(',', way.Needs.Select(So))} {_game.PlayQuests.ProgressRevision}")) continue;
                Report($"OPENNV_QUEST_TRY {pad}{name} <- {way.Cause} {way.When} {way.Text}");
                string came;
                try
                {
                    came = Asks(way) ? await Choose(way, need, trail, tried) : Asked(way) is { } answer ? await Choose(way, answer, trail, tried) : await Carry(way, need, trail, tried);
                }
                catch (Exception error) when (error is TimeoutException or InvalidOperationException or NotSupportedException or KeyNotFoundException)
                {
                    came = "FAILED " + error.Message.Split(" says=")[0];
                }
                for (var since = Now; So(need) != true && Now - since < 3000;)
                {
                    Answer();
                    await Frames(1);
                }
                if (_game.PlayFault is { } fault) came += " FAULT " + fault;
                var so = So(need);
                if (so == true) Gain(name);
                Report($"OPENNV_QUEST_{(so == true ? "MOVED" : so is null ? "UNSEEN" : "STILL")} {pad}{name}: {came}");
                Note("deed", Deed(name, way), so == true, so == true ? "" : came.Length > 160 ? came[..160] : came);
                if (so != false) return true;
            }
            if (So(need) == true) return true;
            if (cut == _cut) _vain[name] = _game.PlayQuests.ProgressRevision;
            return false;
        }
        finally
        {
            _depth--;
            trail.Remove(name);
        }
    }

    // A thing that asks what to do with it: it is touched, and the answer that leads on is given. What its script keeps in mind between
    // the question and the answer is gone the moment the answer is there, so nobody can wait for that.
    private bool Asks(Way way) => way.Cause == "SCPT" && way.When == "gamemode" && way.Kind == "var" && way.Value == "?" && way.Text.Contains("getbuttonpressed", StringComparison.OrdinalIgnoreCase);
    private bool Pressing(Way way, Need need) => way.Cause == "SCPT" && need.Kind == "var" && need.Form == way.Source && (Asks(way) || way.Needs.Any(other => other.Kind == "var" && other.Form == way.Source && Button(other) is not null));
    private Way? Button(Need need) => (_ways.GetValueOrDefault((need.Kind, need.Form, need.Index)) ?? []).FirstOrDefault(Asks);
    // A script that goes on once a certain button is pressed. Before anybody has asked, "the first button" already looks pressed.
    private Need? Asked(Way way) => way.Cause != "SCPT" || way.When != "gamemode" ? null :
        way.Needs.Where(other => other is { Kind: "var", Sign: "==", Value: >= 0 } && other.Form == way.Source && Button(other) is not null).Cast<Need?>().FirstOrDefault();
    private async Task<string> Choose(Way way, Need need, HashSet<string> trail, HashSet<string> tried)
    {
        if (!_where.TryGetValue(way.Source, out var at)) return "nobody in the world bears the question";
        var said = new List<string>();
        foreach (var (form, _) in at.Bodies.Take(4))
        {
            if (!_game.PlayExists(form)) continue;
            var reference = _game.PlayKey(form);
            if (_game.PlayAbsent(reference) is not null) await Bring(form, trail, tried);
            if (_game.PlayAbsent(reference) is { } absent)
            {
                said.Add($"{form:x8} {absent}");
                continue;
            }
            await Reach(reference);
            _choice = (int)need.Value;
            _chosen = false;
            try
            {
                said.Add($"{form:x8} answered {need.Value}: {await Touch(reference)} given={_chosen}");
            }
            finally
            {
                _choice = null;
            }
        }
        return string.Join("; ", said);
    }

    // Whoever a deed is done with has to be about. That is part of the deed itself, so it may take some steps more.
    private async Task Bring(uint form, HashSet<string> trail, HashSet<string> tried)
    {
        var reach = _reach;
        _reach = Math.Max(reach, _depth + 4);
        try { await Achieve(new("on", form, 0, "==", 1, false), trail, tried); } finally { _reach = reach; }
    }

    // Somebody has to fall, or something has to be in the player's pack.
    private async Task<bool> Fetch(Need need)
    {
        var bodies = need.Kind == "dead" ? [(need.Form, 0u)] : _placed.GetValueOrDefault(need.Form) ?? [];
        foreach (var (form, thing) in bodies.OrderByDescending(body => need.Kind == "thing" && _game.PlayExists(body.Item1) && _game.PlaySamePlace(_game.PlayKey(body.Item1))).Where(body => !Empty(need, body)).Take(need.Kind == "thing" ? 8 : 24))
        {
            if (So(need) == true) return true;
            if (!_game.PlayExists(form)) continue;
            var reference = _game.PlayKey(form);
            if (_game.PlayAbsent(reference) is not null) continue;
            var body = _game.PlayKind(reference) is "NPC_" or "CREA";
            if (need.Kind == "thing" && body && !_game.PlayDead(reference)) continue;
            // Whoever still has something to say to a quest at hand is not killed for the sake of a count.
            if (need.Kind != "thing" && !_game.PlayDead(reference) && _open.Any(quest => _reach < 13 && Speaks(quest, form) || Cherished(quest, form)))
            {
                _cut++;
                Report($"OPENNV_QUEST_FETCH {Told(need)} {form:x8} is spared");
                continue;
            }
            try
            {
                await Reach(reference);
                Report($"OPENNV_QUEST_FETCH {Told(need)} {form:x8} " + (need.Kind == "thing" ? await Take(reference, thing == 0 ? need.Form : thing, body) : $"killed={_game.PlayKill(reference)}"));
                await Wait(1);
            }
            catch (Exception error) when (error is TimeoutException or InvalidOperationException)
            {
                Report($"OPENNV_QUEST_FETCH {Told(need)} {form:x8} FAILED {error.Message.Split(" says=")[0]}");
            }
        }
        return So(need) == true;
    }

    // What chance left out of a chest is not looked for there.
    private bool Empty(Need need, (uint Reference, uint Thing) body)
    {
        if (need.Kind != "thing" || body.Thing == 0) return false;
        if (!_game.PlayExists(body.Reference)) return true;
        var key = _game.PlayKey(body.Reference);
        try
        {
            return _game.PlayKind(key) == "CONT" && !(_game.PlayLaid(key, _game.PlayKey(need.Form)) > 0);
        }
        catch (Exception error) when (error is InvalidOperationException or NotSupportedException or InvalidDataException or KeyNotFoundException)
        {
            return true;
        }
    }

    // Something from the pack goes into a chest, by the row that a player clicks.
    private async Task<bool> Lay(Need need, HashSet<string> trail, HashSet<string> tried)
    {
        var item = _game.PlayKey(need.Form);
        var chest = _game.PlayKey((uint)need.Index);
        if (!_game.PlayExists((uint)need.Index)) return false;
        var lacking = Enumerable.Range(1, 32).FirstOrDefault(count => Fits(need.Sign, count, need.Value)) - _game.PlayLaid(chest, item);
        if (_game.PlayHas(item) < lacking && !await Achieve(new("thing", need.Form, 0, ">=", lacking, false), trail, tried)) return false;
        await Reach(chest);
        var touched = await Touch(chest);
        var row = $"0 {item}";
        for (var turn = 0; turn < 40 && So(need) != true; turn++)
        {
            var rows = GetTree().Root.FindChildren("*", "BaseButton", true, false).OfType<BaseButton>().Where(button => button.IsVisibleInTree() && !button.IsQueuedForDeletion() && button.GetMeta("opennv_container_row", "").AsString().StartsWith("0 ", StringComparison.Ordinal)).ToArray();
            if (rows.FirstOrDefault(button => button.GetMeta("opennv_container_row").AsString() == row) is { } button) button.EmitSignal(BaseButton.SignalName.Pressed);
            else
            {
                rows.FirstOrDefault()?.EmitSignal(Control.SignalName.FocusEntered);
                Press(Key.Pagedown);
            }
            await Frames(10);
        }
        var laid = So(need) == true;
        Report($"OPENNV_QUEST_LAID {Told(need)} in {need.Index:x8}: {touched} {laid}");
        Press(Key.Escape);
        await Wait(.5);
        return laid;
    }

    private async Task<string> Carry(Way way, Need need, HashSet<string> trail, HashSet<string> tried)
    {
        if (!_where.TryGetValue(way.Source, out var at) || at.Bodies.Length == 0)
        {
            await Wait(3);
            return "nobody in the world bears the cause";
        }
        var said = new List<string>();
        var mark = _game.PlayQuests.ProgressRevision;
        foreach (var (form, thing) in at.Bodies.Take(6))
        {
            if (!_game.PlayExists(form))
            {
                said.Add($"{form:x8} not there");
                continue;
            }
            var reference = _game.PlayKey(form);
            if (_game.PlayAbsent(reference) is not null) await Bring(form, trail, tried);
            if (_game.PlayAbsent(reference) is { } absent)
            {
                said.Add($"{form:x8} {absent}");
                continue;
            }
            var signature = _game.PlayKind(reference);
            var body = signature is "NPC_" or "CREA";
            if (body && _game.PlayDead(reference) && way.Cause != "SCPT")
            {
                said.Add($"{form:x8} dead");
                continue;
            }
            if (body && !_game.PlayDead(reference) && thing != 0 && way.When is "onadd" or "onequip" or "ongrab" && _open.Append(way.Quest).Append(need.Form).Any(quest => Cherished(quest, form)))
            {
                said.Add($"{form:x8} is spared: a quest fails with them");
                continue;
            }
            if (way.When == "ondeath" && body && _reach < 13 && !Tally(way, need) && _open.Append(way.Quest).Any(quest => Speaks(quest, form)))
            {
                _cut++;
                said.Add($"{form:x8} is spared: this quest needs them to talk");
                continue;
            }
            var stood = Standing(way.Quest);
            bool Come() => Standing(way.Quest) != stood || So(need) == true;
            // What is to be shot is shot from where the player stands, if it can be seen from there.
            var shot = way.Cause == "SCPT" && way.When is "onhitwith" or "onhit" && !body;
            if (!shot || _game.PlayAway(reference) > 6 || !_game.PlaySees(reference)) await Reach(reference, shot ? 5 : 1.6f);
            said.Add($"{form:x8} " + (way.Cause switch
            {
                "INFO" => await Hear(reference, at.Topic, way.Source, trail, tried, Come),
                "TERM" => await ReadScreen(reference, way.When),
                _ when shot => await Shoot(reference, way),
                "SCPT" when way.When == "ondeath" && body => $"killed={_game.PlayKill(reference)}",
                "PACK" => await Follow(reference, 360, Come),
                "SCPT" when way.When is "ontriggerenter" or "ontrigger" or "ontriggerleave" => await Tread(reference, Come),
                "SCPT" when way.When is "onactivate" && thing == 0 => await Touch(reference),
                "SCPT" when way.When is "onadd" or "onequip" or "onactivate" or "ongrab" => await Take(reference, thing, body),
                _ => await Stay(8)
            }));
            await Wait(1);
            if (way.Kind == "var" ? So(need) == true : _game.PlayQuests.ProgressRevision != mark || So(need) == true) break;
        }
        return string.Join("; ", said);
    }

    private async Task Reach(FalloutFormKey reference, float near = 1.6f)
    {
        await EndTalk();
        Unbind();
        // A menu that a deed left open is closed as a player closes it.
        for (var since = Now; (!_game.FlightReady || _game.PlayModal) && Now - since < 12000;)
        {
            await Wait(1);
            if (_game.PlayModal && !_game.Travelling) Press(Key.Escape);
        }
        await Until(() => _game.FlightReady, 60, "The player is not free");
        if (_game.PlayAway(reference) <= near + .9f) return;
        await GoTo(reference, near);
        await Wait(1);
    }

    private async Task<string> Touch(FalloutFormKey reference)
    {
        if (_game.PlayNode(reference) is null) return "not shown";
        _game.PlayFace(reference, 1.2f);
        await Wait(.3);
        _game.PlaySay(reference, "unlock");
        var done = _game.PlayTouch(reference);
        await Wait(3);
        return $"touched={done}";
    }

    // A place that waits for somebody else is reached in the company of whoever was talked to last.
    private FalloutFormKey? _company;
    private async Task<string> Tread(FalloutFormKey reference, Func<bool> come)
    {
        _game.PlayGo(reference);
        await Frames(4);
        await Until(() => _game.FlightReady, 60, "The way was not free");
        await Wait(3);
        if (come() || _company is not { } company || _game.PlayAbsent(company) is not null || _game.PlayDead(company)) return "trodden";
        await Reach(company);
        return "trodden, then " + await Follow(company, 360, come);
    }

    // Some lines are only said on the way, or once somebody has got where they are going: then the player keeps them company.
    private static string Spoken(Way way) => System.Text.RegularExpressions.Regex.Match(way.Text, @"\b(?:(?:sayto|startconversation)\s+\w+[\s,]+(\w+)|say\s+(\w+))", System.Text.RegularExpressions.RegexOptions.IgnoreCase) is { Success: true } said ? said.Groups[1].Value + said.Groups[2].Value : "";
    // What sets a talk going that scripts carry on among themselves: the way back from this line to where it began.
    private Way[] Openings(uint topic)
    {
        var seen = new HashSet<uint> { topic };
        var open = new Queue<uint>();
        open.Enqueue(topic);
        var found = new List<Way>();
        var alone = true;
        while (open.TryDequeue(out var next))
            foreach (var way in _ways.GetValueOrDefault(("said", next, 0)) ?? [])
                if (way.Cause == "INFO" && _where.TryGetValue(way.Source, out var at) && _ways.ContainsKey(("said", at.Topic, 0)))
                {
                    if (seen.Add(at.Topic)) open.Enqueue(at.Topic);
                }
                else if (way.When == "saytodone") alone = false; else found.Add(way);
        if (found.Count > 0 || alone) return [.. found];
        // One line follows on another; the first of them is named alike.
        var name = _ways[("said", topic, 0)].Select(Spoken).FirstOrDefault(said => said.Length > 4) ?? "";
        if (name.Length == 0) return [];
        return [.. _ways.Where(pair => pair.Key.Kind == "said").SelectMany(pair => pair.Value).Where(way => way.Cause != "INFO" && way.When != "saytodone" && Alike(Spoken(way), name) >= name.Length * 2 / 3).OrderByDescending(way => Alike(Spoken(way), name))];
    }
    private static int Alike(string one, string other)
    {
        var same = 0;
        while (same < one.Length && same < other.Length && char.ToLowerInvariant(one[same]) == char.ToLowerInvariant(other[same])) same++;
        return same;
    }
    private async Task<string> Prompt(uint topic, HashSet<string> trail, HashSet<string> tried, Func<bool> come)
    {
        var came = new List<string>();
        var reach = _reach;
        _reach = Math.Max(reach, _depth + 4);
        try
        {
            foreach (var way in Openings(topic).Take(4))
            {
                foreach (var first in way.Needs.Where(first => !first.Either && So(first) == false).ToArray()) if (!await Achieve(first, trail, tried)) break;
                if (come()) return "said on the way";
                if (way.Needs.FirstOrDefault(first => !first.Either && So(first) == false) is { } lacking)
                {
                    came.Add($"{Spoken(way)} waits for {Told(lacking)}");
                    continue;
                }
                came.Add($"{Spoken(way)} set going: {await Carry(way, new("said", topic, 0, "==", 1, false), trail, tried)}");
                for (var since = Now; !come() && Now - since < 90000 && !Late;)
                {
                    Answer();
                    await Wait(1);
                }
                if (come()) return "said; " + string.Join("; ", came);
            }
        }
        finally { _reach = reach; }
        return string.Join("; ", came);
    }

    private async Task<string> Hear(FalloutFormKey reference, uint topic, uint line, HashSet<string> trail, HashSet<string> tried, Func<bool> come)
    {
        // Nobody can bring up what only a script lets somebody say.
        if (_ways.ContainsKey(("said", topic, 0)) && !_leadsTo.ContainsKey(topic) && !tried.Contains($"prompt {line}"))
        {
            tried.Add($"prompt {line}");
            var prompted = await Prompt(topic, trail, tried, come);
            if (come()) return prompted;
            if (_game.PlayAbsent(reference) is not null) return prompted;
            await Reach(reference);
            return prompted + "; " + await Follow(reference, 60, come);
        }
        var came = await TalkTo(reference, topic, line, trail, tried);
        _company = reference;
        if (come() || came.StartsWith("said", StringComparison.Ordinal)) return came;
        // Whoever sits behind a locked door asks to be let out before anything else.
        if (_game.PlayBars(reference, 7) is { Length: > 0 } bars)
        {
            await EndTalk();
            foreach (var door in bars)
            {
                await Reach(door);
                came += $"; {door} opened: {await Touch(door)}";
            }
            await Reach(reference);
            came += "; " + await TalkTo(reference, topic, line, trail, tried);
            if (come() || came.Contains("; said", StringComparison.Ordinal)) return came;
        }
        await EndTalk();
        return came + "; " + await Follow(reference, 360, come);
    }

    /// <summary>Walks beside somebody until it comes about, or until they have stood still for long enough to say that nothing will.</summary>
    private async Task<string> Follow(FalloutFormKey reference, double seconds, Func<bool> come)
    {
        _company = reference;
        if (_game.PlayNode(reference) is not { } first) return "not shown";
        var legs = _game.LiveHarness;
        var last = first.GlobalPosition;
        var walked = 0f;
        var still = Now;
        var began = still;
        while (!come() && !Late && !Skipped() && Now - began < seconds * 1000 && Now - still < 30000)
        {
            await Wait(2);
            Unbind();
            if (_game.PlayModal)
            {
                Press(Key.Escape);
                continue;
            }
            if (_game.PlayNode(reference) is not { } node)
            {
                legs?.Halt();
                if (_game.PlayAbsent(reference) is not null) return "went away";
                await Reach(reference);
                continue;
            }
            var step = node.GlobalPosition.DistanceTo(last);
            last = node.GlobalPosition;
            if (step > .4f)
            {
                walked += step;
                still = Now;
            }
            // On foot behind them; whoever falls far behind catches up at once.
            if (legs?.Walking is not { Active: true }) legs?.Walk(reference.ToString(), "follow", 2.5f);
            if (_game.PlayAway(reference) > 25)
            {
                legs?.Halt();
                _game.PlayFace(reference, -2.2f);
            }
        }
        legs?.Halt();
        return $"kept company for {walked:f0} m";
    }

    private readonly Dictionary<uint, HashSet<uint>> _speakers = [];
    private readonly Dictionary<uint, HashSet<uint>> _cherished = [];
    private readonly HashSet<uint> _open = [];
    // A count that many deaths add to is a count of the dead: then killing them is what the quest is about.
    private bool Tally(Way way, Need need) => need is { Kind: "var", Sign: ">" or ">=" or "==", Value: > 2 } && _ways.GetValueOrDefault((way.Kind, way.Quest, way.Index))?.Count(other => other.When == "ondeath") >= need.Value;
    // Whose death a quest at hand fails by. They are never killed for what they carry or to make up a count.
    private bool Cherished(uint quest, uint form)
    {
        if (!_cherished.TryGetValue(quest, out var all)) _cherished.Add(quest, all = [.. _ways.Where(row => row.Key.Form == quest && row.Key.Kind == "stage").SelectMany(row => row.Value)
            .Where(way => way.When == "ondeath" && _steps.GetValueOrDefault(quest)?.Any(step => step.Index == way.Index && (step.Flags & 2) != 0) == true).SelectMany(way => _where.GetValueOrDefault(way.Source).Bodies ?? []).Select(body => body.Reference)]);
        return all.Contains(form);
    }

    private bool Speaks(uint quest, uint form)
    {
        if (!_speakers.TryGetValue(quest, out var all)) _speakers.Add(quest, all = [.. _ways.Where(row => row.Key.Form == quest).SelectMany(row => row.Value).Where(way => way.Cause == "INFO").SelectMany(way => _where.GetValueOrDefault(way.Source).Bodies ?? []).Select(body => body.Reference)]);
        return all.Contains(form);
    }

    // Takes the gun that the script asks about, or any at hand, and fires at it until something happens.
    private async Task<string> Shoot(FalloutFormKey reference, Way way)
    {
        if (_game.PlayNode(reference) is not { } node) return "not shown";
        var gun = await TakeGun();
        var mark = Marks();
        if (!_game.PlaySees(reference))
        {
            _game.PlayFace(reference, 4);
            await Wait(1.5);
        }
        var from = _game.PlayAway(reference);
        var shots = 0;
        var full = _game.PlayRounds;
        for (; shots < 18 && Marks() == mark && (shots < 4 || _game.PlayRounds != full); shots++)
        {
            if (_game.PlayRounds is { Loaded: 0, Reserve: > 0 })
            {
                await Tap(_game.ReloadAction);
                await Wait(3.5);
            }
            _game.PlayAim(reference);
            await Frames(2);
            await Tap(_game.FireAction);
            await Wait(1.2);
        }
        return $"fired {gun} {shots} times from {from:0} m, {_game.PlayRounds.Loaded}+{_game.PlayRounds.Reserve} left {_game.HandState}";
        string Marks() => string.Join(',', way.Needs.Select(So)) + So(new(way.Kind, way.Quest, way.Index, "!=", 0, false)) + _game.PlayQuests.ProgressRevision;
    }

    private async Task Tap(string action)
    {
        foreach (var down in new[] { true, false })
        {
            Input.ParseInputEvent(new InputEventAction { Action = action, Pressed = down, Strength = down ? 1 : 0 });
            await Frames(6);
        }
    }

    // The gun in hand, or else the newest one there are rounds for, drawn.
    private async Task<string> TakeGun()
    {
        var taken = "nothing";
        foreach (var gun in _game.PlayGuns)
        {
            if (_game.PlayGuns[0] != gun)
            {
                _game.PlaySay(_game.PlayKey(0x14), "player.equipitem " + gun);
                await Wait(1.2);
            }
            if (_game.PlayRounds is { Loaded: 0, Reserve: 0 }) continue;
            taken = gun;
            if (!_game.PlayRounds.Drawn)
            {
                await Tap(_game.ReloadAction);
                await Wait(1.5);
            }
            break;
        }
        return taken;
    }

    private async Task<string> Stay(double seconds)
    {
        await Wait(seconds);
        return "stayed there";
    }

    private async Task<string> Take(FalloutFormKey reference, uint thing, bool body)
    {
        if (_game.PlayNode(reference) is null) return "not shown";
        var killed = "";
        if (body && !_game.PlayDead(reference))
        {
            killed = $"killed={_game.PlayKill(reference)} ";
            await Wait(3);
        }
        var touched = await Touch(reference);
        if (thing == 0) return "picked up " + touched;
        Press(Key.A);
        await Wait(.5);
        Press(Key.Escape);
        await Wait(.5);
        return $"{killed}{touched} now has {_game.PlayHas(_game.PlayKey(thing))}";
    }

    private async Task<string> ReadScreen(FalloutFormKey reference, string words)
    {
        var touched = await Touch(reference);
        if (!_game.PlayReading) return touched + " no screen";
        var gone = new HashSet<string>();
        var read = 0;
        BaseButton[] Rows(string kind) => [.. GetTree().Root.FindChildren("*", "BaseButton", true, false).OfType<BaseButton>().Where(row => row.IsVisibleInTree() && !row.Disabled && !row.IsQueuedForDeletion() && row.GetMeta("opennv_source_choice_kind", "").AsString() == kind)];
        static string Words(BaseButton row) => row.GetMeta("opennv_source_choice_menu", "").AsString() + "/" + row.GetMeta("opennv_source_choice_id", "").AsString();
        while (_game.PlayReading && read < 60)
        {
            var rows = Rows("terminal");
            var next = rows.FirstOrDefault(row => row is OpenNV.Runtime.Presentation.Ui.NativeBitmapMenuButton named && named.Text == words && !gone.Contains(Words(row))) ?? rows.FirstOrDefault(row => !gone.Contains(Words(row)));
            read++;
            if (next is not null)
            {
                gone.Add(Words(next));
                next.EmitSignal(BaseButton.SignalName.Pressed);
            }
            else Press(Key.Escape);
            await Frames(20);
        }
        while (_game.PlayReading && read++ < 80)
        {
            Press(Key.Escape);
            await Frames(10);
        }
        return $"read {gone.Count} entries";
    }

    // When a line does not come up, what the lines before it wait for has to come about.
    private async Task<string> TalkTo(FalloutFormKey reference, uint topic, uint line, HashSet<string> trail, HashSet<string> tried)
    {
        // A tree answers only somebody who stands where it can see them.
        if (_hears.TryGetValue(reference, out var hears))
        {
            var reach = _reach;
            _reach = Math.Max(reach, _depth + 4);
            try
            {
                foreach (var need in hears.Where(need => So(need) == false)) if (await Achieve(need, trail, tried) && need.Either) break;
            }
            finally
            {
                _reach = reach;
            }
        }
        var came = await Talk(reference, topic, _game.PlayKey(line));
        if (came.StartsWith("said", StringComparison.Ordinal) || came.StartsWith("not", StringComparison.Ordinal)) return came;
        var basis = _game.PlayBase(reference);
        var away = Distances(topic);
        // Only a line that itself offers the way on is worth waiting for, and first those of the same quest that lack the least.
        var owner = _lines.GetValueOrDefault(topic)?.FirstOrDefault(own => own.Info == line).Needs?.FirstOrDefault()?.Form ?? 0;
        var near = away.Where(pair => pair.Value is > 0 and < 5).OrderBy(pair => pair.Value).SelectMany(pair => (_lines.GetValueOrDefault(pair.Key) ?? []).Where(other => other.Leads.Any(next => away.GetValueOrDefault(next, 99) < pair.Value))).OrderBy(other => other.Needs.FirstOrDefault()?.Form == owner ? 0 : 1).ThenBy(other => other.Needs.Count(need => !need.Either && So(need) == false)).Where(other => other.Who.Length == 0 ? false : other.Who.Any(who => _game.PlayKey(who) == basis)).Take(24).ToArray();
        var moved = false;
        foreach (var other in near)
        {
            var lacking = other.Needs.Where(need => !need.Either && So(need) == false).ToArray();
            if (lacking.Length is 0 or > 3) continue;
            var all = true;
            // What a line waits for is part of the same deed, so it may take some steps more.
            var reach = _reach;
            _reach = Math.Max(reach, _depth + 4);
            try
            {
                foreach (var need in lacking) if (!await Achieve(need, trail, tried))
                {
                    all = false;
                    break;
                }
            }
            finally { _reach = reach; }
            if (all)
            {
                moved = true;
                break;
            }
        }
        if (!moved) return came;
        await Reach(reference);
        return came.Split(';')[0] + "; again: " + await Talk(reference, topic, _game.PlayKey(line));
    }

    private async Task<string> Talk(FalloutFormKey reference, uint topic, FalloutFormKey line)
    {
        if (_game.PlayNode(reference) is null) return "not shown";
        var away = Distances(topic);
        var heard = new HashSet<FalloutFormKey>();
        var asked = new List<string>();
        var topics = new List<string>();
        var path = Known("words", line.ToString()) is { Worked: > 0 } known ? known.Detail.Split(' ') : [];
        var used = new Dictionary<FalloutFormKey, int>();
        var offered = "";
        for (var visit = 0; visit < 2; visit++)
        {
            // Whoever is in the middle of saying something to somebody else is let finish.
            for (var since = Now; _game.PlayTalk is not { Stands.Phase: not "closed" } && _game.PlayBusy(reference) && Now - since < 60000;)
            {
                Answer();
                await Wait(.5);
            }
            if (_game.PlayAway(reference) > 3) await Reach(reference);
            _game.PlayFace(reference, 1.2f);
            await Wait(.4);
            var touched = _game.PlayTouch(reference);
            for (var since = Now; _game.PlayTalk is not { Stands.Phase: not "closed" } && Now - since < 6000;)
            {
                Answer();
                await Frames(1);
            }
            if (_game.PlayTalk is not { Stands.Phase: not "closed" }) return $"touched={touched} says nothing ({_game.PlayHello(reference)}) after {string.Join(" > ", asked)}";
            for (var turn = 0; turn < 4000 && _game.PlayTalk is { } talk && talk.Stands is { Phase: not "closed" } now; turn++)
            {
                if (now.Line is { } said) heard.Add(said);
                if (now.Phase == "speaking") talk.Hurry();
                else if (now.Choices.Count > 0)
                {
                    offered = string.Join(" / ", now.Choices.Select(choice => choice.Text));
                    if (heard.Contains(line))
                    {
                        await EndTalk();
                        break;
                    }
                    var next = now.Choices.OrderBy(choice => choice.Info == line ? 0 : 1).ThenBy(choice => path.Contains(choice.Topic.ToString()) ? used.GetValueOrDefault(choice.Topic) : 1).ThenBy(choice => used.GetValueOrDefault(choice.Topic) * 6 + away.GetValueOrDefault(Raw(choice.Topic), 40) + (talk.Leads(choice.Topic) ? 0 : 30)).First();
                    if (used.GetValueOrDefault(next.Topic) > 2)
                    {
                        await EndTalk();
                        break;
                    }
                    used[next.Topic] = used.GetValueOrDefault(next.Topic) + 1;
                    asked.Add(next.Text);
                    topics.Add(next.Topic.ToString());
                    talk.Pick(next);
                }
                Answer();
                await Frames(1);
            }
            if (heard.Contains(line))
            {
                Note("words", line.ToString(), true, string.Join(' ', topics.Distinct()));
                return "said after " + string.Join(" > ", asked.TakeLast(6));
            }
        }
        return $"never said; asked {string.Join(" > ", asked.Take(14))}; offered {offered} {_game.PlayTalk?.Stands.Error}";
    }

    private readonly Dictionary<FalloutFormKey, uint> _raw = [];
    private uint Raw(FalloutFormKey key) => _raw.TryGetValue(key, out var raw) ? raw : 0;
    private Dictionary<uint, int> Distances(uint topic)
    {
        var away = new Dictionary<uint, int> { [topic] = 0 };
        var next = new Queue<uint>([topic]);
        _raw[_game.PlayKey(topic)] = topic;
        while (next.TryDequeue(out var here)) foreach (var from in _leadsTo.GetValueOrDefault(here) ?? []) if (away.TryAdd(from, away[here] + 1))
        {
            next.Enqueue(from);
            _raw[_game.PlayKey(from)] = from;
        }
        return away;
    }

    private async Task EndTalk()
    {
        // What has been said least comes next, or somebody whose answers lead back to one another would never be left.
        var used = new Dictionary<FalloutFormKey, int>();
        for (var turn = 0; turn < 3000 && _game.PlayTalk is { } talk && talk.Stands is { Phase: not "closed" } now; turn++)
        {
            if (now.Phase == "speaking") talk.Hurry();
            else if (now.Choices.Count > 0)
            {
                var next = now.Choices.OrderBy(choice => talk.Leads(choice.Topic) ? 1 : 0).ThenBy(choice => used.GetValueOrDefault(choice.Topic)).First();
                used[next.Topic] = used.GetValueOrDefault(next.Topic) + 1;
                talk.Pick(next);
            }
            Answer();
            await Frames(1);
        }
    }

    // A player of the proof wins every fight. Here that means that no wound lasts.
    private async Task Wait(double seconds)
    {
        _game.PlaySay(_game.PlayKey(0x14), "player.restoreactorvalue health 1000");
        for (var until = Now + (ulong)(1000 * seconds); Now < until;)
        {
            Answer();
            await Frames(1);
        }
    }

    private static void Press(Key key)
    {
        foreach (var down in new[] { true, false }) Input.ParseInputEvent(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = down });
    }
}
