using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Gamebryo;

if (args.Length >= 3 && args[0] == "runtime-knowledge-graph") return RuntimeKnowledgeGraph.Run(args[1], args[2], args[3..]);
if (args is ["runtime-knowledge-query", var knowledgeDirectory, var knowledgeTerm]) return RuntimeKnowledgeGraph.Query(knowledgeDirectory, knowledgeTerm);
if (args is ["quest-graph", var selectedInstall, var selectedOutput, "--plugins", var selectedPlugins])
{
    var selection = JsonSerializer.Deserialize<string[]>(File.ReadAllText(selectedPlugins))
        ?? throw new InvalidDataException("The explicit plugin selection must be a filename list.");
    using var selectedContent = RuntimeLiveContentSource.Open(selectedInstall, DevelopmentLabSource.Campaign(selectedInstall),
        activePlugins: selection, includeImplicitPlugins: false);
    using var selectedRecords = FalloutPluginStack.Load(selectedContent.PluginSources);
    return QuestGraphAudit.Run(selectedRecords, selectedContent, selectedOutput);
}
if (args is ["classic-combat-contract", var combatInstall]) return ClassicCombatProbe.Contract(combatInstall);
if (args is ["classic-combat-source", var combatSource]) return ClassicCombatProbe.Run(combatSource);
if (args is ["classic-map-space", var spaceInstall, var spaceCampaign, var spaceOutput]) return ClassicCombatProbe.MapSpace(spaceInstall, spaceCampaign, spaceOutput);
if (args is ["classic-quests", var questInstall, var questCampaign, var questContract, var questSeconds, .. var questOptions])
    return ClassicQuestRun.Run(questInstall, questCampaign, questContract, double.Parse(questSeconds, System.Globalization.CultureInfo.InvariantCulture), questOptions);
if (args is ["classic-return", var backInstall, var backCampaign, var backContract, var backSave, var backOutput]) return ClassicReturn.Run(backInstall, backCampaign, backContract, backSave, backOutput);
if (args is ["classic-road", var roadInstall, var roadCampaign, var roadContract, var roadTrips]) return ClassicRoad.Run(roadInstall, roadCampaign, roadContract, int.Parse(roadTrips));
if (args is ["classic-reach", var reachInstall, var reachCampaign, var reachContract, .. var reachTold]) return ClassicReach.Run(reachInstall, reachCampaign, reachContract, reachTold);
if (args is ["classic-films", var filmInstall, var filmCampaign]) return ClassicFilmSurvey.Run(filmInstall, filmCampaign);
if (args is ["classic-films", var printInstall, var printCampaign, var printedFilm, var printOutput]) return ClassicFilmSurvey.Fingerprint(printInstall, printCampaign, printedFilm, printOutput);
if (args is ["classic-film-days", var daysInstall, var daysCampaign, var daysContract]) return ClassicFilmDays.Run(daysInstall, daysCampaign, daysContract);
if (args is ["classic-stairs", var stairInstall, var stairCampaign]) return ClassicStairways.Run(stairInstall, stairCampaign);
if (args is ["classic-elevators", var liftInstall, var liftCampaign]) return ClassicElevatorSites.Run(liftInstall, liftCampaign);
if (args is ["classic-item-scripts", var itemInstall, var itemCampaign]) return ClassicItemScripts.Run(itemInstall, itemCampaign);
if (args is ["classic-play", var playInstall, var playCampaign, var playContract, var playSeconds, .. var playMaps])
    return ClassicPlaySurvey.Run(playInstall, playCampaign, playContract, double.Parse(playSeconds, System.Globalization.CultureInfo.InvariantCulture), playMaps);
if (args is ["classic-fo1-start", var fo1StartInstall]) return ClassicFo1StartProbe.Run(fo1StartInstall);
if (args.Length >= 5 && args[0] == "classic-script-survey") return ClassicScriptSurvey.Run(args[1], args[2], args[3], int.Parse(args[4]), args[5..]);
if (args.Length >= 4 && args[0] == "classic-fights") return ClassicFightSurvey.Run(args[1], args[2], args[3], args[4..]);
if (args is ["classic-opcodes", var listInstall, var listCampaign]) return ClassicOpcodeUse.List(listInstall, listCampaign);
if (args is ["classic-opcode", var opcodeInstall, var opcodeCampaign, var opcodeText, var opcodeShown]) return ClassicOpcodeUse.Run(opcodeInstall, opcodeCampaign, Convert.ToUInt16(opcodeText, 16), int.Parse(opcodeShown));
if (args.Length >= 3 && args[0] == "classic-interactions") return ClassicInteractionProbe.Run(args[1], args[2], args[3..]);
if (args.Length >= 3 && args[0] == "classic-audio") return ClassicAudioProbe.Run(args[1], args[2], args[3..]);
if (args is ["classic-speech", var speechInstall, var speechCampaign]) return ClassicSpeechProbe.Run(speechInstall, speechCampaign);
if (args.Length >= 3 && args[0] == "classic-modules") return ClassicModuleProbe.Run(args[1], args[2], args[3..]);
if (args is ["script-capability-map", var scriptAudit]) return ScriptCapabilityMap.Run(scriptAudit, Directory.GetCurrentDirectory());
if (args is ["script-capability-map", var scriptAuditPath, var scriptRepository]) return ScriptCapabilityMap.Run(scriptAuditPath, scriptRepository);
if (args.Length >= 2 && args[0] == "actor-package-graph")
{
    var actorGraphOptions = new Dictionary<string, string>(StringComparer.Ordinal);
    for (var index = 2; index < args.Length; index++) DevelopmentLabSource.ReadOption(args, ref index, actorGraphOptions);
    using var actorGraphContent = DevelopmentLabSource.Open(args[1], DevelopmentLabSource.ReadSelection(actorGraphOptions));
    using var actorRecords = FalloutPluginStack.Load(actorGraphContent.PluginSources);
    return ActorPackageGraph.Run(actorRecords);
}
if (args is ["cell-review", var reviewSource, var reviewSnapshot]) return CellReview.Run(reviewSource, reviewSnapshot);
if (args.Length >= 5 && args[0] == "weapon-loadout") return WeaponLoadout.Run(args[1], args[2], args[3], args[4..]);
if (args.Length >= 1 && args[0] == "cell-graph") return CellGraphAudit.RunCommand(args[1..]);
if (args.Length >= 1 && args[0] == "play-watch") return PlayWatch.Run(args[1..]);
if (args is ["save-check", var checkedSave]) return SaveCheck.Run(checkedSave);
if (args is ["save-restore", var savedGame, var savedFile]) return SaveCheck.Restore(savedGame, savedFile);
if (args.Length >= 1 && args[0] == "corpus") return CorpusInventory.RunCommand(args[1..]);

if (args.Length < 2 || args.Length < 3 && args[0] is not ("classic-movement" or "caravan-source" or "creature-sound-graph" or "find-target-graph" or "sandbox-capability-graph" or "light-graph" or "effect-run" or "item-run" or "place-run" or "weapon-moves" or "hand-run" or "fight-run" or "quest-proof" or "item-events" or "menu-audit" or "menu-graph") || args[0] is not ("route" or "country-grid" or "classic-items" or "classic-campaign-start" or "classic-script" or "classic-item-systems" or "classic-inventory" or "classic-resource" or "classic-text" or "classic-frm" or "classic-assets" or "classic-scenery" or "classic-movement" or "classic-player" or "cells" or "exterior" or "actors" or "script" or "script-coverage" or "script-run" or "record" or "record-find" or "record-layout" or "caravan-source" or "creature-sound-graph" or "find-target-graph" or "sandbox-capability-graph" or "light-graph" or "effect-run" or "item-run" or "place-run" or "weapon-moves" or "hand-run" or "fight-run" or "quest-proof" or "item-events" or "menu-audit" or "menu-graph" or "menu-source-events" or "settings" or "dialogue" or "dialogue-voice-topic" or "replay" or "lifecycle" or "corpus" or "quest-graph" or "resources" or "resource" or "nif" or "menu"))
{
    Console.Error.WriteLine("Development only; reads owned files in place.\n" +
        "runtime-knowledge-graph <private-reference-checkout> <fresh-local-output> [quest-audit-directory ...]\n" +
        "runtime-knowledge-query <graph-directory> <name-or-path-fragment>\n" +
        "script-coverage <installation-or-source-stack> <repository root>\n" +
        "script-run <installation> <repository root> [part/parts]\n" +
        "cells <installation-or-source-stack> <CELL editor ID or name fragment> [...]\n" +
        "route <installation-or-source-stack> <request.json: world runtime hex, start/end game units>\n" +
        "cell-review <installation-or-source-stack> <native detailed state.json>\n" +
        "cell-graph <installation-or-source-stack> <fresh-output-directory> --runtime-config <path> [--scope all|component] [--seed <plugin:hex-object>] [--metadata <EDID substring>] [--checkpoint <path>] [--snapshot <path>] [--sample-native <x> <y> <z>] [--mod-stack <launcher-mod-list.json> [--mod-order automatic|manual] | --mod <id> <root> <dependency-root> ... last]\n" +
        "weapon-loadout <installation-or-source-stack> <checkpoint> <new-private-output> <WEAP runtime hex> [...]\n" +
        "exterior <installation-or-source-stack> <CELL runtime hex ID> [grid diameter]\n" +
        "actors <installation-or-source-stack> <NPC name fragment> [...]\n" +
        "classic-player <Fallout 1 installation> <owned appearance Data root>\n" +
        "classic-frm <Fallout 1 installation> <logical FRM path> [...]\n" +
        "classic-films <Fallout 1/2 installation> <fallout-1|fallout-2> [<film> <fresh fingerprint file>]\n" +
        "classic-film-days <Fallout 1/2 installation> <fallout-1|fallout-2> <random contract.json>\n" +
        "classic-resource <Fallout 1/2 installation> <logical resource path> [...]\n" +
        "classic-text <Fallout 1/2 installation> <logical text path> [...]\n" +
        "classic-script <Fallout 1/2 installation> <logical INT path> [procedure]\n" +
        "classic-campaign-start <Fallout 2 installation> <random contract.json>\n" +
        "classic-fo1-start <Fallout 1 installation>\n" +
        "classic-inventory <Fallout 1/2 installation> <fallout-1|fallout-2>\n" +
        "classic-item-systems <Fallout 1/2 installation> <fallout-1|fallout-2>\n" +
        "classic-interactions <Fallout 1/2 installation> <fallout-1|fallout-2> [MAP paths | --all | --controls]\n" +
        "classic-audio <Fallout 1/2 installation> <fallout-1|fallout-2> [ACM paths; defaults to all owned audio]\n" +
        "classic-speech <Fallout 1/2 installation> <fallout-1|fallout-2>\n" +
        "classic-fights <Fallout 1/2 installation> <fallout-1|fallout-2> <random contract.json> [map names]\n" +
        "classic-modules <Fallout 1/2 installation> <fallout-1|fallout-2> [INT paths; defaults to scripts.lst]\n" +
        "classic-items <Fallout 1/2 installation> <fallout-1|fallout-2>\n" +
        "classic-scenery <Fallout 1 installation> <authored-scenery recipe.json>\n" +
        "classic-assets <Fallout 1 installation> <Fallout 2 installation> <FNV Data> <FO3 Data> <runtime directory> <private output directory>\n" +
        "classic-movement <Fallout 1 installation>\n" +
        "script <installation-or-source-stack> <SCPT editor ID> (or --contains <source text>)\n" +
        "record <installation-or-source-stack> <signature> <editor ID or runtime hex ID> [...] (or --contains <EDID text>)\n" +
        "settings <installation-or-source-stack> <setting name fragment> [...]\n" +
        "dialogue <installation-or-source-stack> <quest editor ID>\n" +
        "dialogue-voice-topic <installation-or-source-stack> <topic runtime hex ID> <actor base runtime hex ID>\n" +
        "replay <installation-or-source-stack> <scenario.json>\n" +
        "lifecycle <installation-or-source-stack> <CELL editor ID> [...] (or --all)\n" +
        "corpus <installation-or-source-stack> <fresh-output-directory> [--selection-variants] [source options]\n" +
        "quest-graph <installation-or-source-stack> <fresh-output-directory> [source options | --plugins <explicit-filename-list.json>]\n" +
        "item-events <installation-or-source-stack> [source options]\n" +
        "menu-audit <installation-or-source-stack> [source options]\n" +
        "menu-graph <installation-or-source-stack> [source options]\n" +
        "menu-source-events <installation-or-source-stack> <logical-path> [source options]\n" +
        "resources <installation-or-source-stack> <logical-directory>\n" +
        "resource <installation-or-source-stack> <logical-path> [private-output-file]\n" +
        "nif <installation-or-source-stack> <logical-path>\n" +
        "menu <installation-or-source-stack> <logical-path> [tile-name]\n" +
        "Owned-data commands also accept --mod-stack <launcher-mod-list.json> [--mod-order automatic|manual] or --mod <id> <root> <dependency-root> ... last. Standalone sources retain their detected game.");
    return 2;
}

if (args[0] == "classic-campaign-start") return ClassicCampaignStartProbe.Run(args[1], args[2]);
if (args[0] == "classic-items")
{
    using IFalloutClassicOwnedSource classic = args[2] == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(args[1])
        : OpenNV.Runtime.Campaigns.Fallout2.Native.Fo2NativeOwnedSource.LoadInstall(args[1]);
    using var catalog = new ClassicMapCatalog(classic, args[2]);
    var definitions = new ClassicItemDefinitions(catalog);
    var count = Fallout1NativeLists.Read(catalog.Read("proto/items/items.lst", out _)).Count;
    for (var pid = 1; pid <= count; pid++)
    {
        var item = definitions.Read(pid);
        var prototype = Fallout1NativeObjectGraphReader.ResolvePrototype(catalog, pid);
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            pid,
            item.Name,
            item.Icon,
            item.Subtype,
            magazine = item.Weapon is { Capacity: > 0 } gun ? new { gun.Capacity, gun.AmmoPid, gun.Caliber } : null,
            art = Fallout1NativePrototypeReader.ResolveArt(catalog, prototype.Fid!.Value)
        }));
    }
    return 0;
}
if (args[0] == "classic-script")
{
    using IFalloutClassicOwnedSource classic = System.IO.Path.GetFileName(args[1]).Contains("2", StringComparison.Ordinal)
        ? OpenNV.Runtime.Campaigns.Fallout2.Native.Fo2NativeOwnedSource.LoadInstall(args[1]) : Fallout1OwnedContentSource.LoadInstall(args[1]);
    var sourceBytes = classic.Read(args[2], out _);
    var program = ClassicNativeIntReader.Read(sourceBytes, args[2]);
    foreach (var procedure in program.ProcedureOrder.Where(row => args.Length < 4 || args[3] == "*" || row.Name == args[3]))
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            procedure.Name,
            procedure.BodyOffset,
            procedure.ArgumentCount,
            procedure.CanonicalEpilogueOffset,
            count = procedure.Instructions.Count,
            instructions = args.Length < 4 ? null : procedure.Instructions
        }));
    return 0;
}
if (args[0] is "classic-resource" or "classic-text")
{
    IFalloutClassicOwnedSource classic = System.IO.Path.GetFileName(args[1]).Contains("2", StringComparison.Ordinal)
        ? OpenNV.Runtime.Campaigns.Fallout2.Native.Fo2NativeOwnedSource.LoadInstall(args[1]) : Fallout1OwnedContentSource.LoadInstall(args[1]);
    foreach (var path in args[2..])
    {
        var bytes = classic.Read(path, out _);
        if (args[0] == "classic-text")
        {
            Console.WriteLine(System.Text.Encoding.Latin1.GetString(bytes));
            continue;
        }
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            path,
            length = bytes.Length,
            words = Enumerable.Range(0, Math.Min(20, bytes.Length / 4))
            .Select(i => System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(i * 4))).ToArray()
        }));
        if (path.EndsWith(".msg", StringComparison.OrdinalIgnoreCase)) Console.WriteLine(System.Text.Encoding.Latin1.GetString(bytes));
    }
    return 0;
}
if (args[0] == "classic-inventory") return ClassicInventoryProbe.Run(args[1], args[2]);
if (args[0] == "classic-item-systems") return ClassicItemSystemsProbe.Run(args[1], args[2]);
if (args[0] == "classic-player") return ClassicPlayerInventory.Run(args[1], args[2]);
if (args[0] == "classic-frm")
{
    var classic = Fallout1OwnedContentSource.LoadInstall(args[1]);
    var classicFrameFailures = 0;
    foreach (var path in args[2..])
    {
        var bytes = classic.Read(path).Bytes;
        Console.WriteLine(JsonSerializer.Serialize(new { path, length = bytes.Length, header = Convert.ToHexString(bytes.AsSpan(0, Math.Min(62, bytes.Length))) }));
        var sequential = 62;
        for (var direction = 0; direction < 6 && sequential < bytes.Length; direction++)
        {
            var start = sequential;
            var frames = System.Buffers.Binary.BinaryPrimitives.ReadUInt16BigEndian(bytes.AsSpan(8));
            for (var frame = 0; frame < frames && sequential <= bytes.Length - 12; frame++)
            {
                var size = System.Buffers.Binary.BinaryPrimitives.ReadUInt32BigEndian(bytes.AsSpan(sequential + 4));
                if (size > bytes.Length - sequential - 12) break;
                sequential += 12 + (int)size;
            }
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                path,
                direction,
                sequentialStart = start - 62,
                sequentialEnd = sequential - 62,
                declaredStart = System.Buffers.Binary.BinaryPrimitives.ReadUInt32BigEndian(bytes.AsSpan(34 + direction * 4))
            }));
        }
        for (var direction = 0; direction < 6; direction++)
        {
            try
            {
                var first = Fallout1NativeFrmReader.ReadFirstFrame(bytes, direction);
                for (var frame = 0; frame < first.FramesPerDirection; frame++) _ = Fallout1NativeFrmReader.ReadFrame(bytes, direction, frame);
                Console.WriteLine(JsonSerializer.Serialize(new { path, direction, first.Width, first.Height, first.FramesPerDirection, allFrames = true }));
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or OverflowException)
            {
                classicFrameFailures++;
                Console.WriteLine(JsonSerializer.Serialize(new { path, direction, error = error.Message }));
            }
        }
    }
    return classicFrameFailures == 0 ? 0 : 1;
}
if (args[0] == "classic-scenery") return ClassicSceneryInventory.Run(args[1], args[2]);
if (args[0] == "classic-assets") return ClassicAssetInventory.Run(args[1..]);
if (args[0] == "classic-movement") return ClassicMovementProbe.Run(args[1]);
var sourceCommand = DevelopmentLabSource.ParseCommand(args);
args = sourceCommand.Arguments;
if (args[0] == "quest-graph")
{
    using var auditContent = DevelopmentLabSource.Open(args[1], sourceCommand.Selection);
    using var auditRecords = FalloutPluginStack.Load(auditContent.PluginSources);
    return QuestGraphAudit.Run(auditRecords, auditContent, args[2]);
}
DevelopmentLabSource.Configure(args[1], sourceCommand.Selection);
using var content = RuntimeLiveContentSource.Current!;
using var records = FalloutPluginStack.Load(content.PluginSources);
var json = new JsonSerializerOptions { WriteIndented = true };
if (args[0] == "dialogue-voice-topic")
{
    if (args.Length != 4) throw new ArgumentException("Dialogue voice topic audit requires topic and actor base IDs.");
    return DialogueVoiceTopicAudit.Run(records, content, args[2], args[3]);
}
if (args[0] == "menu-audit") return MenuSourceAudit.Run(content);
if (args[0] == "menu-graph") return MenuIncludeGraph.Run(content);
if (args[0] == "menu-source-events")
{
    var events = FalloutMenuSourceProgram.Read(args[2], path => content.TryRead(path, null, out var bytes, out _)
        ? bytes : throw new FileNotFoundException("Included menu resource is missing.", path));
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        schema = "opennv-menu-source-events/v1",
        root = args[2],
        sourceEntries = events.Count(value => value.Kind == FalloutMenuSourceEventKind.EnterSource),
        tokens = events.Count(value => value.Kind == FalloutMenuSourceEventKind.Token),
        sources = events.Where(value => value.Kind == FalloutMenuSourceEventKind.EnterSource)
            .GroupBy(value => value.Source, StringComparer.OrdinalIgnoreCase).Select(group => new { path = group.Key, entries = group.Count() }),
        boundary = "Candidate source-qualified include sequence only; retail timing and tile construction are unverified."
    }));
    return 0;
}
if (args[0] is "resource" or "nif")
{
    if (!content.TryRead(args[2], null, out var bytes, out var identity)) throw new FileNotFoundException(args[2]);
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        identity,
        length = bytes.Length,
        sha256 = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(bytes)).ToLowerInvariant()
    }, json));
    if (args[0] == "resource")
    {
        if (args.Length == 4)
        {
            using var output = new FileStream(args[3], FileMode.CreateNew, FileAccess.Write);
            output.Write(bytes);
        }
        else Console.WriteLine(Convert.ToHexString(bytes.AsSpan(0, Math.Min(256, bytes.Length))));
    }
    else
    {
        var nif = FalloutNifFile.Read(bytes);
        var nifJson = new JsonSerializerOptions(json) { NumberHandling = System.Text.Json.Serialization.JsonNumberHandling.AllowNamedFloatingPointLiterals };
        foreach (var block in nif.Blocks)
        {
            try { Console.WriteLine(JsonSerializer.Serialize(nif.ReadObject(block.Index), nif.ReadObject(block.Index).GetType(), nifJson)); }
            catch (NotSupportedException error) { Console.WriteLine(JsonSerializer.Serialize(new { block, unsupported = error.Message }, json)); }
        }
    }
    return 0;
}
if (args[0] == "resources")
{
    foreach (var path in content.ResourcePathsUnder(args[2])) Console.WriteLine(path);
    return 0;
}
if (args[0] == "menu")
{
    if (args.Length == 4 && args[3] == "--raw")
    {
        if (!content.TryRead(args[2], null, out var bytes, out _)) throw new FileNotFoundException(args[2]);
        Console.WriteLine(System.Text.Encoding.UTF8.GetString(bytes));
        return 0;
    }
    var source = FalloutMenuXml.Expand(FalloutMenuXml.Read(args[2]));
    if (args.Length == 4) Console.WriteLine(source.DescendantsAndSelf().Single(tile => (string?)tile.Attribute("name") == args[3]));
    else Console.WriteLine(JsonSerializer.Serialize(source.DescendantsAndSelf().Where(tile => tile.Attribute("name") is not null)
        .Select(tile => new
        {
            kind = tile.Name.LocalName,
            name = (string?)tile.Attribute("name"),
            parent = (string?)tile.Parent?.Attribute("name"),
            traits = tile.Elements().Where(value => !value.HasAttributes).Select(value => value.Name.LocalName).ToArray()
        }), json));
    return 0;
}
if (args[0] == "dialogue")
{
    var quest = FalloutDialogueTopic.Find(records, "QUST", args[2]);
    var infos = records.EffectiveRecords("INFO").Where(info => FalloutDialogueTopic.RequiredForm(info, "QSTI") == quest.FormKey);
    Console.WriteLine(JsonSerializer.Serialize(infos.Select(info => new
    {
        info = info.FormKey.ToString(),
        topic = info.Groups.Where(group => group.Type == 7).Select(group => records.GetEffective(info.Plugin.AdjustFormId(group.LabelAsUInt32)))
            .Select(topic => new { form = topic.FormKey.ToString(), id = FalloutDialogueTopic.Text(topic.ReadSubrecords().Single(field => field.Signature == "EDID").Data.Span) }).Single(),
        conditions = FalloutCondition.Read(info).Select(condition => new { condition.Function, condition.RunOn, condition.Argument1, condition.Argument2, condition.Comparison, condition.Flags }),
        fields = info.ReadSubrecords().Where(field => field.Signature is "DATA" or "TCLT" or "TCLF" or "NAME" or "SCTX" or "RNAM")
            .Select(field => new { field.Signature, text = field.Signature == "SCTX" ? FalloutDialogueTopic.ScriptText(field.Data.Span) : field.Signature == "RNAM" ? FalloutDialogueTopic.Text(field.Data.Span) : Convert.ToHexString(field.Data.Span) }),
    }), json));
    return 0;
}
if (args[0] == "settings")
{
    var program = Path.Combine(Path.GetDirectoryName(content.ContentRoot)!, content.Game == RuntimeLiveContentSource.FalloutNewVegasGame ? "FalloutNV.exe" : "Fallout3.exe");
    var strings = FalloutExecutableStringTable.Read(program);
    var defaults = FalloutExecutableStringTable.ReadFloatDefaults(program);
    var integers = FalloutExecutableStringTable.ReadIntegerDefaults(program);
    var names = defaults.Keys.Concat(integers.Keys).Concat(strings.Keys).Concat(records.EffectiveRecords("GMST").SelectMany(record => record.ReadSubrecords()
        .Where(field => field.Signature == "EDID").Select(field => FalloutDialogueTopic.Text(field.Data.Span))))
        .Where(name => (name.StartsWith('f') || name.StartsWith('i') || name.StartsWith('s')) && args[2..].Any(part => name.Contains(part, StringComparison.OrdinalIgnoreCase)))
        .Distinct(StringComparer.OrdinalIgnoreCase).Order(StringComparer.OrdinalIgnoreCase);
    var settingFailures = 0;
    foreach (var name in names)
    {
        try
        {
            object value = name.StartsWith('s') ? FalloutGameSettingStrings.Read(records, name) :
                name.StartsWith('i') ? (double)FalloutGameSettingIntegers.Read(records, name) : FalloutGameSettingFloats.Read(records, name);
            Console.WriteLine(JsonSerializer.Serialize(new { name, value, error = (string?)null }, json));
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException)
        {
            ++settingFailures;
            Console.WriteLine(JsonSerializer.Serialize(new { name, value = (object?)null, error = error.Message }, json));
        }
    }
    return settingFailures == 0 ? 0 : 1;
}
if (args[0] == "caravan-source") return CaravanSourceAudit.Run(records);
if (args[0] == "script-coverage") return ScriptCoverage.Run(records, args[2]);
if (args[0] == "script-run")
    return ScriptRun.Run(records, args[2], Directory.GetFiles(args[1], "Fallout*.exe").First(file => Path.GetFileName(file) is "FalloutNV.exe" or "Fallout3.exe"),
        args.Length > 3 ? int.Parse(args[3].Split('/')[0]) : 0, args.Length > 3 ? int.Parse(args[3].Split('/')[1]) : 1);
if (args[0] == "creature-sound-graph") return CreatureSoundGraph.Run(records);
if (args[0] == "find-target-graph") return FindTargetGraph.Run(records);
if (args[0] == "sandbox-capability-graph") return SandboxCapabilityGraph.Run(records);
if (args[0] == "light-graph") return LightSourceGraph.Run(records);
if (args[0] == "effect-run") return EffectRun.Run(records);
if (args[0] == "item-run") return ItemRun.Run(records, Directory.GetFiles(args[1], "Fallout*.exe").First(file => Path.GetFileName(file).ToLowerInvariant() is "falloutnv.exe" or "fallout3.exe"));
if (args[0] == "place-run") return PlaceRun.Run(records, path => content.TryRead(path, null, out var bytes, out _) ? bytes : null);
if (args[0] == "country-grid")
    return CountryGrid.Run(records, path => content.TryRead(path, null, out var bytes, out _) ? bytes : null, path => content.TryResolve(path, null, out _), args[2]);
if (args[0] == "hand-run") return HandRun.Run(records, content);
if (args[0] == "fight-run") return FightRun.Run(records, content);
if (args[0] == "quest-proof") return QuestProof.Run(records, args[2..]);
if (args[0] == "item-events") return ItemEventAudit.Run(records);
if (args[0] == "record-layout")
{
    var layouts = new Dictionary<string, (int Count, FalloutFormKey First)>();
    var selected = records.EffectiveRecords(args[2]);
    foreach (var record in selected)
    {
        var key = string.Join(" ", record.ReadSubrecords().Select(field => field.Signature + ":" + field.Data.Length));
        layouts[key] = layouts.TryGetValue(key, out var prior) ? (prior.Count + 1, prior.First) : (1, record.FormKey);
    }
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        signature = args[2],
        records = selected.Count,
        layouts = layouts.OrderByDescending(pair => pair.Value.Count).Select(pair => new { fields = pair.Key, pair.Value.Count, pair.Value.First }),
        boundary = "source-layout-only; no semantic or runtime acceptance"
    }));
    return 0;
}
if (args[0] == "weapon-moves") return WeaponMoves.Run(records, args.ElementAtOrDefault(2) ?? "");
if (args[0] == "record-find")
{
    foreach (var record in records.EffectiveRecords())
    {
        var id = record.ReadSubrecords().Where(field => field.Signature == "EDID").ToArray();
        if (id.Length != 1) continue;
        var name = FalloutDialogueTopic.Text(id[0].Data.Span);
        if (!name.Contains(args[2], StringComparison.OrdinalIgnoreCase)) continue;
        Console.WriteLine(JsonSerializer.Serialize(new { record.FormKey, record.Signature, editorId = name }));
    }
    return 0;
}
if (args[0] == "record")
{
    if (args.Length < 4) throw new ArgumentException("record requires a signature and an identity.");
    var selectedRecords = args[3] == "--contains" && args.Length == 5
        ? records.EffectiveRecords(args[2]).Where(record => record.ReadSubrecords().Any(field => field.Signature == "EDID" &&
            FalloutDialogueTopic.Text(field.Data.Span).Contains(args[4], StringComparison.OrdinalIgnoreCase)))
        : args[3..].Select(selector => uint.TryParse(selector, System.Globalization.NumberStyles.HexNumber, null, out var id)
            ? records.GetEffective(records.RuntimeFormKey(id)) : FalloutDialogueTopic.Find(records, args[2], selector));
    foreach (var record in selectedRecords)
    {
        if (record.Signature != args[2]) throw new InvalidDataException("Selected record has a different signature.");
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            record.FormKey,
            record.Signature,
            effectShader = record.Signature == "EFSH" ? FalloutEffectShader.Read(records, record.FormKey) : null,
            groups = record.Groups.Select(group => new { group.Type, group.LabelAsUInt32 }).ToArray(),
            fields = record.ReadSubrecords().Select(field => new
            {
                field.Signature,
                length = field.Data.Length,
                text = field.Signature is "EDID" or "FULL" or "MODL" or "SCVR" ||
                    record.Signature == "INFO" && field.Signature is "NAM1" or "RNAM"
                    ? FalloutDialogueTopic.Text(field.Data.Span) : field.Signature == "SCTX"
                        ? FalloutDialogueTopic.ScriptText(field.Data.Span) : null,
                hex = field.Signature is "SCDA" or "SCTX" ? null : Convert.ToHexString(field.Data.Span),
            }),
        }, json));
    }
    return 0;
}
if (args[0] == "actors") return ActorInventory.Run(records, args[2..]);
if (args[0] == "route") return WorldRoute.Run(records, args[2]);
if (args[0] == "replay") return ReferenceReplay.Run(records, args[2]);
if (args[0] == "lifecycle") return ReferenceReplay.Lifecycle(records, args[2..]);
if (args[0] == "script")
{
    if (args[2] == "--contains" && args.Length == 4)
    {
        foreach (var record in records.EffectiveRecords("SCPT"))
            foreach (var field in record.ReadSubrecords().Where(field => field.Signature == "SCTX"))
            {
                var source = FalloutDialogueTopic.ScriptText(field.Data.Span);
                if (source.Contains(args[3], StringComparison.OrdinalIgnoreCase))
                    Console.WriteLine(JsonSerializer.Serialize(new { record.FormKey, source }, json));
            }
        return 0;
    }
    var script = uint.TryParse(args[2], System.Globalization.NumberStyles.HexNumber, null, out var scriptId) ?
        records.GetEffective(records.RuntimeFormKey(scriptId)) : FalloutDialogueTopic.Find(records, "SCPT", args[2]);
    foreach (var field in script.ReadSubrecords().Where(field => field.Signature is "SLSD" or "SCVR"))
        Console.Error.WriteLine(field.Signature == "SCVR" ? "name=" + FalloutDialogueTopic.Text(field.Data.Span) :
            "slot=" + System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span));
    Console.WriteLine(FalloutOpeningPlayerControlResolver.ReadSource(script,
        script.ReadSubrecords().Single(field => field.Signature == "SCTX").Data.Span));
    return 0;
}

if (args[0] == "exterior")
{
    var center = FalloutCellSceneReader.Read(records, records.RuntimeFormKey(Convert.ToUInt32(args[2], 16))).Cell;
    if (center.Worldspace is not { } world || center.Coordinates is not { } coordinates)
        throw new InvalidDataException("Exterior inventory requires a worldspace grid cell.");
    var grid = new FalloutExteriorGrid(records);
    var selected = grid.Resolve(world, grid.PersistentCell(world), (coordinates.X + 0.5f) * 4096,
        (coordinates.Y + 0.5f) * 4096, args.Length == 4 ? int.Parse(args[3], System.Globalization.CultureInfo.InvariantCulture) : 5);
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        schema = "opennv-development-exterior-inventory/v1",
        cells = selected.Cells.Select(cell => new
        {
            key = cell.FormKey.ToString(),
            cell.EditorId,
            x = cell.Coordinates?.X,
            y = cell.Coordinates?.Y
        }),
        scene = DescribeScene(selected.Scene),
        landscapes = selected.Cells.Select(cell =>
        {
            var land = FalloutLandscapeTransportResolver.ResolveCell(records, cell, selected.PersistentCell);
            return new
            {
                cell = cell.FormKey.ToString(),
                land = land?.Landscape.ToString() ?? records.EffectiveCellChildren(cell.FormKey, new HashSet<string> { "LAND" }).Single().FormKey.ToString(),
                geometry = land is not null,
                textures = land?.Textures.Select(pair => new { key = pair.Key.ToString(), pair.Value.DiffusePath, pair.Value.NormalPath }),
                bases = land?.BaseLayers,
                alpha = land?.AlphaLayers
            };
        }),
        limitation = "Source inventory only; runtime presence and visual parity are unverified."
    }, json));
    return 0;
}

object DescribeScene(FalloutCellScene scene) => new
{
    scene.Cell,
    references = scene.References.Select(reference =>
    {
        var baseObject = scene.BaseObjects[reference.Base];
        var baseRecord = records.TryGetEffective(reference.Base, out var found) ? found : null;
        var script = baseRecord?.ReadSubrecords().Any(field => field.Signature == "SCRI") == true ?
            FalloutDialogueTopic.RequiredForm(baseRecord, "SCRI") : (FalloutFormKey?)null;
        return new
        {
            reference.FormKey,
            reference.EditorId,
            reference.Base,
            baseObject.Signature,
            baseEditorId = baseObject.EditorId,
            model = baseObject.ModelPath,
            reference.Position,
            reference.RotationRadians,
            reference.Scale,
            reference.EnableParent,
            reference.Flags,
            destination = reference.Teleport?.Door,
            script,
            scriptEditorId = script is { } key ?
                FalloutDialogueTopic.Text(records.GetEffective(key).ReadSubrecords().Single(field => field.Signature == "EDID").Data.Span) : null,
        };
    }).ToArray(),
};

var failures = new List<object>();
var cells = new List<object>();
foreach (var record in records.EffectiveRecords("CELL"))
{
    var id = record.ReadSubrecords().SingleOrDefault(field => field.Signature == "EDID");
    var name = id.Data.IsEmpty ? "" : FalloutDialogueTopic.Text(id.Data.Span);
    if (!args[2..].Any(selector => name.Contains(selector, StringComparison.OrdinalIgnoreCase) ||
        selector.Equals(records.RuntimeFormId(record.FormKey).ToString("x8"), StringComparison.OrdinalIgnoreCase))) continue;
    try
    {
        var scene = FalloutCellSceneReader.Read(records, record.FormKey);
        cells.Add(DescribeScene(scene));
    }
    catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException)
    {
        failures.Add(new { record.FormKey, name, error = error.Message });
    }
}
Console.WriteLine(JsonSerializer.Serialize(new
{
    schema = "opennv-development-cell-inventory/v1",
    cells,
    failures,
    limitation = "Source inventory only; runtime and ordinary gameplay acceptance are unverified."
}, json));
return failures.Count == 0 && cells.Count != 0 ? 0 : 1;
