using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicConversationProbe
{
    internal static int Run(ClassicMapCatalog catalog, ClassicCharacterDraft choice, string temporary, string[] paths)
    {
        if (!ClassicConversation.Eligible(-3, 3) || ClassicConversation.Eligible(-3, 4) ||
            !ClassicConversation.Eligible(5, 5) || ClassicConversation.Eligible(5, 4) || !ClassicConversation.Eligible(0, 0))
            throw new InvalidDataException("Dialogue intelligence threshold failed.");
        var suffix = choice.Campaign == "fallout-1" ? "fo1" : "fo2-1.02";
        using var data = JsonDocument.Parse(File.ReadAllBytes($"runtime/config/classic-retail-random-{suffix}-v1.json"));
        var contract = ClassicRetailRandomContract.Parse(data.RootElement);
        int menus = 0, speakers = 0, issues = 0, finished = 0, choices = 0, silent = 0;
        foreach (var key in paths.Length == 0 ? [catalog.StartingMap] : paths)
        {
            var parts = key.Split(':');
            var map = parts[0].Contains('/') ? parts[0] : "maps/" + parts[0] + ".map";
            var level = catalog.Load(map);
            var scripts = level.BoundScripts.ToLookup(s => (s.ScriptId, s.ObjectId));
            foreach (var actor in level.Objects.TopLevelObjects.Where(o => o.Prototype.ObjectType == 1 && (o.Flags & 1) == 0 &&
                scripts.Contains((o.ScriptId, o.ObjectId)) && (parts.Length < 2 || o.Serial == int.Parse(parts[1]))))
            {
                var label = $"{map}/{actor.Elevation}/{actor.Serial}";
                try
                {
                    var player = ClassicPlayerSession.Begin(catalog, choice, contract);
                    var navigation = new ClassicMapNavigation(level.Map, level.Objects, actor.Elevation);
                    var approach = ClassicHexGrid.Neighbors(actor.Tile).FirstOrDefault(navigation.Walkable.Contains, -1);
                    if (approach < 0) throw new InvalidOperationException("No adjacent floor.");
                    // Inspection fixtures only. No actor or prop is added or moved.
                    if (player.MapPath != level.Path || player.Elevation != actor.Elevation)
                        player.ChangeLevel(level.Path, actor.Elevation, approach, 0);
                    // Some MAP headers specify their own first arrival. A
                    // second, same-map inspection transition exercises the
                    // actual elevation after the map-enter effects committed.
                    if (player.Elevation != actor.Elevation)
                        player.ChangeLevel(level.Path, actor.Elevation, approach, 0);
                    var entry = player.Actors.Save().Entries.Single(e => e.Map == level.Path && e.Serial == actor.Serial);
                    label += " " + entry.Program;
                    var location = player.ActorMotion.Tile(level.Path, actor);
                    var near = ClassicHexGrid.Neighbors(location).Where(player.Walkable.Contains)
                        .Select(tile => (tile, path: ClassicHexGrid.Path(player.Tile, tile, player.Walkable)))
                        .Where(row => row.path.Length > 0 || row.tile == player.Tile).OrderBy(row => row.path.Length).ToArray();
                    if (near.Length == 0) throw new InvalidOperationException($"No live approach at player={player.Tile}/{player.Elevation} source={actor.Tile}/{location} origin={approach}.");
                    if (ClassicHexGrid.Distance(player.Tile, location) > 1)
                    {
                        if (!player.RequestMove(near[0].tile)) throw new InvalidOperationException(player.Status);
                        for (var step = 0; player.Moving && step < 40000; step++) player.Advance(1);
                    }
                    _ = player.Doors.TakeFloatingMessages();
                    _ = player.Doors.TakeMessages();
                    player.Actors.Talk(actor.Serial);
                    if (player.Doors.Conversation is null)
                    {
                        var floats = player.Doors.TakeFloatingMessages();
                        var messages = player.Doors.TakeMessages();
                        if (floats.Length == 0 && messages.Length == 0)
                        {
                            silent++;
                            continue;
                        }
                        speakers++;
                        Console.WriteLine($"TALK {label} floating={floats.Length} text={messages.Length}");
                        continue;
                    }
                    speakers++;
                    menus++;
                    var turnIndex = 0;
                    while (player.Doors.Conversation is { } turn && turnIndex < 12)
                    {
                        foreach (var r in turn.Replies) player.Meet(r.Line.Text);
                        var about = turn.Topics(choice.Campaign, player.Doors.Messages)?.Topics;
                        Console.WriteLine($"TURN {label} index={turnIndex} mood={turn.Mood} topics={about?.Topics.Count ?? 0} known={about?.Within(player.WordsMet()).Count() ?? 0} replies={string.Join(',', turn.Replies.Select(r => $"{r.List}/{r.Id}"))} " +
                            $"recordings={turn.Replies.Count(r => r.Line.VoiceCue is not null)} " +
                            $"answers={string.Join(',', turn.Options.Select(r => $"{r.Source.MessageId}:{r.Source.TargetProcedureIndex}"))}");
                        foreach (var r in turn.Replies)
                            _ = catalog.Speech.Decode(r.Line);
                        try
                        {
                            player.Actors.Respond(turn, turn.Options.Length);
                            throw new InvalidDataException("Invalid dialogue selection was accepted.");
                        }
                        catch (InvalidOperationException) { }
                        if (player.Doors.Conversation != turn) throw new InvalidDataException("Rejected response advanced the dialogue.");
                        int? index = turn.Options.Length == 0 ? null :
                            (parts.Length > turnIndex + 2 ? int.Parse(parts[turnIndex + 2]) : turn.Options.Length - 1);
                        player.Actors.Respond(turn, index);
                        if (index is not null) choices++;
                        try
                        {
                            player.Actors.Respond(turn, index);
                            throw new InvalidDataException("A stale dialogue turn executed.");
                        }
                        catch (InvalidOperationException) { }
                        turnIndex++;
                    }
                    if (player.Doors.Conversation is not null) throw new InvalidOperationException("Turn limit.");
                    var before = player.Actors.Save().Entries.Single(e => e.Serial == actor.Serial && e.Map == level.Path);
                    player.Save(temporary);
                    var loaded = ClassicPlayerSession.Restore(catalog, temporary, contract);
                    var after = loaded.Actors.Save().Entries.Single(e => e.Serial == actor.Serial && e.Map == level.Path);
                    if (JsonSerializer.Serialize(before) != JsonSerializer.Serialize(after) ||
                        loaded.Tile != player.Tile || loaded.Elevation != player.Elevation || loaded.MapPath != player.MapPath ||
                        JsonSerializer.Serialize(player.Doors.Save()) != JsonSerializer.Serialize(loaded.Doors.Save()))
                        throw new InvalidDataException("Dialogue or shared world state changed across a cold reload.");
                    finished++;
                    Console.WriteLine($"FINISHED {label} turns={turnIndex} restored=true");
                }
                catch (Exception error)
                {
                    issues++;
                    Console.WriteLine($"UNBOUND {label} {error.Message}");
                }
            }
        }
        Console.WriteLine($"CONVERSATIONS fixture=true silent={silent} speakers={speakers} menus={menus} choices={choices} complete={finished} issues={issues}");
        return issues == 0 && speakers > 0 ? 0 : 2;
    }
}
