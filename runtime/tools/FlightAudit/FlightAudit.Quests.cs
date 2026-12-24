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
    private sealed record Way(uint Quest, string Kind, int Index, string Cause, uint Source, string When, string Text);
    private readonly Dictionary<uint, List<(int Index, int Flags)>> _steps = [];
    private readonly Dictionary<string, uint> _quests = new(StringComparer.OrdinalIgnoreCase);
    private readonly List<Way> _ways = [];
    private readonly Dictionary<uint, (uint Topic, (uint Reference, uint Thing)[] Bodies)> _where = [];
    private readonly Dictionary<uint, List<uint>> _leadsTo = [];

    private async Task PlayQuests(string asked)
    {
        var parts = asked.Split(';');
        foreach (var row in File.ReadLines(parts[0]).Select(line => line.Split('\t')))
            if (row[0] == "STAGE") { var quest = Hex(row[1]); if (!_steps.TryGetValue(quest, out var steps)) _steps.Add(quest, steps = []); steps.Add((int.Parse(row[3], CultureInfo.InvariantCulture), int.Parse(row[4], CultureInfo.InvariantCulture))); _quests[row[2]] = quest; }
            else if (row[0] == "WAY") _ways.Add(new(Hex(row[1]), row[2], int.Parse(row[3], CultureInfo.InvariantCulture), row[4], Hex(row[5]), row[6], row[7]));
            else if (row[0] == "WHERE") _where[Hex(row[1])] = (Hex(row[2]), [.. row[3].Split(' ', StringSplitOptions.RemoveEmptyEntries).Select(body => body.Split(':')).Select(body => (Hex(body[0]), Hex(body[1])))]);
            else if (row[0] == "LINK") { var to = Hex(row[2]); if (!_leadsTo.TryGetValue(to, out var from)) _leadsTo.Add(to, from = []); from.Add(Hex(row[1])); }
        _game.PlaySay(_game.PlayKey(0x14), "player.removescriptpackage"); _game.PlaySay(_game.PlayKey(0x14), "enableplayercontrols");
        var wanted = parts[1].Split(',', StringSplitOptions.RemoveEmptyEntries); var ended = 0;
        foreach (var name in wanted)
        {
            var began = Time.GetTicksMsec();
            try { if (await PlayQuest(name, _quests[name])) ended++; }
            catch (Exception error) when (error is TimeoutException or InvalidOperationException or KeyNotFoundException or NotSupportedException or InvalidDataException) { GD.Print($"OPENNV_QUEST_STOPPED {name} {error.GetType().Name} {error.Message}"); }
            GD.Print($"OPENNV_QUEST {name} {Standing(_quests.GetValueOrDefault(name))} seconds={(Time.GetTicksMsec() - began) / 1000}");
        }
        GD.Print($"OPENNV_FLIGHT_PASS quests={wanted.Length} ended={ended}"); GetTree().Quit();
        static uint Hex(string text) => uint.Parse(text, NumberStyles.HexNumber, CultureInfo.InvariantCulture);
    }

    private string Standing(uint quest)
    {
        if (quest == 0) return "unknown";
        var key = _game.PlayKey(quest); var state = _game.PlayQuests; var steps = _steps[quest].Select(step => step.Index).Distinct().Order().ToArray();
        return $"{(state.IsFailed(key) ? "FAILED" : state.IsCompleted(key) ? "ENDED" : state.IsRunning(key) ? "OPEN" : "NOT STARTED")} done={string.Join(',', steps.Where(step => state.StageDone(key, (short)step)))} missing={string.Join(',', steps.Where(step => !state.StageDone(key, (short)step)))}";
    }

    private async Task<bool> PlayQuest(string name, uint quest)
    {
        var state = _game.PlayQuests; var key = _game.PlayKey(quest); GD.Print($"OPENNV_QUEST_BEGIN {name} {Standing(quest)}");
        bool Ended() => state.IsCompleted(key) || state.IsFailed(key); string Mark() => string.Join(',', _steps[quest].Where(step => state.StageDone(key, (short)step.Index)).Select(step => step.Index)) + state.IsRunning(key) + Ended();
        var failing = _steps[quest].Where(step => (step.Flags & 2) != 0).Select(step => step.Index).ToHashSet(); var tried = new HashSet<(uint, string, string)>();
        for (var round = 0; round < 60 && !Ended(); round++)
        {
            // From the first step on; steps that spoil the quest and blows that end a life come last.
            var open = _ways.Where(way => way.Quest == quest && way.Cause != "QUST" && (way.Kind == "stage" && !state.StageDone(key, (short)way.Index) || way.Kind is "done" || way.Kind == "runs" && !state.IsRunning(key)))
                .OrderBy(way => way.Kind == "stage" && failing.Contains(way.Index) || way.Kind == "failed").ThenBy(way => way.When == "ondeath").ThenBy(way => way.Kind == "done").ThenBy(way => way.Kind == "runs").ThenBy(way => way.Index).ToArray();
            var before = Mark(); var moved = false;
            foreach (var way in open)
            {
                if (!tried.Add((way.Source, way.When, before))) continue;
                GD.Print($"OPENNV_QUEST_TRY {name} {way.Kind} {way.Index} {way.Cause} {way.Source:x8} {way.When} {way.Text}");
                string came; try { came = await Carry(way); } catch (Exception error) when (error is TimeoutException or InvalidOperationException or NotSupportedException or KeyNotFoundException) { came = "FAILED " + error.Message.Split(" says=")[0]; }
                for (var since = Time.GetTicksMsec(); Mark() == before && Time.GetTicksMsec() - since < 3000;) { Answer(); await Frames(1); }
                if (_game.PlayFault is { } fault) came += " FAULT " + fault;
                moved = Mark() != before; GD.Print($"OPENNV_QUEST_{(moved ? "MOVED" : "STILL")} {name} {way.Kind} {way.Index}: {came} -> {Standing(quest)}");
                if (moved) break;
            }
            if (!moved) break;
        }
        return Ended();
    }

    private async Task<string> Carry(Way way)
    {
        if (!_where.TryGetValue(way.Source, out var at) || at.Bodies.Length == 0) { await Wait(3); return "nobody in the world bears the cause"; }
        var said = new List<string>(); var mark = _game.PlayQuests.ProgressRevision;
        foreach (var (form, thing) in at.Bodies.Take(6))
        {
            if (!_game.PlayExists(form)) { said.Add($"{form:x8} not there"); continue; }
            var reference = _game.PlayKey(form); if (_game.PlayAbsent(reference) is { } absent) { said.Add($"{form:x8} {absent}"); continue; }
            var signature = _game.PlayKind(reference); var body = signature is "NPC_" or "CREA"; if (body && _game.PlayDead(reference) && way.Cause != "SCPT") { said.Add($"{form:x8} dead"); continue; }
            await Reach(reference); said.Add($"{form:x8} " + (way.Cause switch
            {
                "INFO" => await Talk(reference, at.Topic, _game.PlayKey(way.Source)),
                "TERM" => await ReadScreen(reference, way.When),
                "SCPT" when way.When == "ondeath" && body => $"killed={_game.PlayKill(reference)}",
                "SCPT" when way.When is "ontriggerenter" or "ontrigger" or "ontriggerleave" => await Tread(reference),
                "SCPT" when way.When is "onactivate" && thing == 0 => await Touch(reference),
                "SCPT" when way.When is "onadd" or "onequip" or "onactivate" or "ongrab" => await Take(reference, thing, body),
                _ => await Stay(8)
            }));
            await Wait(1); if (_game.PlayQuests.ProgressRevision != mark) break;
        }
        return string.Join("; ", said);
    }

    private async Task Reach(FalloutFormKey reference)
    {
        await EndTalk(); await Until(() => _game.FlightReady, 60, "The player is not free"); if (_game.PlayNear(reference)) return;
        _game.PlayGo(reference); await Frames(4); await Until(() => _game.FlightReady && !_game.Travelling && _game.GroundSettled, 120, "The place did not open");
        for (var since = Time.GetTicksMsec(); _game.PlayNode(reference) is null && Time.GetTicksMsec() - since < 15000;) { Answer(); await Frames(1); }
        await Wait(1.5);
    }

    private async Task<string> Touch(FalloutFormKey reference)
    {
        if (_game.PlayNode(reference) is null) return "not shown"; _game.PlayFace(reference, 1.2f); await Wait(.3); _game.PlaySay(reference, "unlock"); var done = _game.PlayTouch(reference); await Wait(3); return $"touched={done}";
    }

    private async Task<string> Tread(FalloutFormKey reference)
    { _game.PlayGo(reference); await Frames(4); await Until(() => _game.FlightReady, 60, "The way was not free"); await Wait(3); return "trodden"; }

    private async Task<string> Stay(double seconds) { await Wait(seconds); return "stayed there"; }

    private async Task<string> Take(FalloutFormKey reference, uint thing, bool body)
    {
        if (_game.PlayNode(reference) is null) return "not shown"; var killed = "";
        if (body && !_game.PlayDead(reference)) { killed = $"killed={_game.PlayKill(reference)} "; await Wait(3); }
        var touched = await Touch(reference); if (thing == 0) return "picked up " + touched; Press(Key.A); await Wait(.5); Press(Key.Escape); await Wait(.5);
        return $"{killed}{touched} now has {_game.PlayHas(_game.PlayKey(thing))}";
    }

    private async Task<string> ReadScreen(FalloutFormKey reference, string words)
    {
        var touched = await Touch(reference); if (!_game.PlayReading) return touched + " no screen"; var gone = new HashSet<string>(); var read = 0;
        BaseButton[] Rows(string kind) => [.. GetTree().Root.FindChildren("*", "BaseButton", true, false).OfType<BaseButton>().Where(row => row.IsVisibleInTree() && !row.Disabled && !row.IsQueuedForDeletion() && row.GetMeta("opennv_source_choice_kind", "").AsString() == kind)];
        static string Words(BaseButton row) => row.GetMeta("opennv_source_choice_menu", "").AsString() + "/" + row.GetMeta("opennv_source_choice_id", "").AsString();
        while (_game.PlayReading && read < 60)
        {
            var rows = Rows("terminal"); var next = rows.FirstOrDefault(row => row is OpenNV.Runtime.Presentation.Ui.NativeBitmapMenuButton named && named.Text == words && !gone.Contains(Words(row))) ?? rows.FirstOrDefault(row => !gone.Contains(Words(row)));
            read++; if (next is not null) { gone.Add(Words(next)); next.EmitSignal(BaseButton.SignalName.Pressed); } else Press(Key.Escape); await Frames(20);
        }
        while (_game.PlayReading && read++ < 80) { Press(Key.Escape); await Frames(10); }
        return $"read {gone.Count} entries";
    }

    private async Task<string> Talk(FalloutFormKey reference, uint topic, FalloutFormKey line)
    {
        if (_game.PlayNode(reference) is null) return "not shown"; var away = Distances(topic); var heard = new HashSet<FalloutFormKey>(); var asked = new List<string>(); var used = new Dictionary<FalloutFormKey, int>(); var offered = "";
        for (var visit = 0; visit < 2; visit++)
        {
            _game.PlayFace(reference, 1.2f); await Wait(.4); var touched = _game.PlayTouch(reference);
            for (var since = Time.GetTicksMsec(); _game.PlayTalk is not { Stands.Phase: not "closed" } && Time.GetTicksMsec() - since < 6000;) { Answer(); await Frames(1); }
            if (_game.PlayTalk is not { Stands.Phase: not "closed" }) return $"touched={touched} says nothing ({_game.PlayHello(reference)}) after {string.Join(" > ", asked)}";
            for (var turn = 0; turn < 4000 && _game.PlayTalk is { } talk && talk.Stands is { Phase: not "closed" } now; turn++)
            {
                if (now.Line is { } said) heard.Add(said);
                if (now.Phase == "speaking") talk.Hurry();
                else if (now.Choices.Count > 0)
                {
                    offered = string.Join(" / ", now.Choices.Select(choice => choice.Text));
                    if (heard.Contains(line)) { await EndTalk(); break; }
                    var next = now.Choices.OrderBy(choice => choice.Info == line ? 0 : 1).ThenBy(choice => used.GetValueOrDefault(choice.Topic) * 6 + away.GetValueOrDefault(Raw(choice.Topic), 40) + (talk.Leads(choice.Topic) ? 0 : 30)).First();
                    if (used.GetValueOrDefault(next.Topic) > 2) { await EndTalk(); break; }
                    used[next.Topic] = used.GetValueOrDefault(next.Topic) + 1; asked.Add(next.Text); talk.Pick(next);
                }
                Answer(); await Frames(1);
            }
            if (heard.Contains(line)) return "said after " + string.Join(" > ", asked.TakeLast(6));
        }
        return $"never said; asked {string.Join(" > ", asked.Take(14))}; offered {offered} {_game.PlayTalk?.Stands.Error}";
    }

    private readonly Dictionary<FalloutFormKey, uint> _raw = [];
    private uint Raw(FalloutFormKey key) => _raw.TryGetValue(key, out var raw) ? raw : 0;
    private Dictionary<uint, int> Distances(uint topic)
    {
        var away = new Dictionary<uint, int> { [topic] = 0 }; var next = new Queue<uint>([topic]); _raw[_game.PlayKey(topic)] = topic;
        while (next.TryDequeue(out var here)) foreach (var from in _leadsTo.GetValueOrDefault(here) ?? []) if (away.TryAdd(from, away[here] + 1)) { next.Enqueue(from); _raw[_game.PlayKey(from)] = from; }
        return away;
    }

    private async Task EndTalk()
    {
        for (var turn = 0; turn < 3000 && _game.PlayTalk is { } talk && talk.Stands is { Phase: not "closed" } now; turn++)
        {
            if (now.Phase == "speaking") talk.Hurry();
            else if (now.Choices.Count > 0) talk.Pick(now.Choices.FirstOrDefault(choice => !talk.Leads(choice.Topic)) ?? now.Choices[turn % now.Choices.Count]);
            Answer(); await Frames(1);
        }
    }

    // A player of the proof wins every fight. Here that means that no wound lasts.
    private async Task Wait(double seconds)
    { _game.PlaySay(_game.PlayKey(0x14), "player.restoreactorvalue health 1000"); for (var until = Time.GetTicksMsec() + (ulong)(1000 * seconds); Time.GetTicksMsec() < until;) { Answer(); await Frames(1); } }

    private static void Press(Key key) { foreach (var down in new[] { true, false }) Input.ParseInputEvent(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = down }); }
}
