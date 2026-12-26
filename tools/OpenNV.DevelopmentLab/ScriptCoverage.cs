using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;

/// <summary>
/// Every command and question that any compiled script of the owned game uses, against the names their owner in a running game knows. A name that
/// it does not know is a script that stops there. A known name may still refuse an argument; that this list cannot tell.
/// </summary>
internal static class ScriptCoverage
{
    internal static int Run(FalloutPluginStack records, string root)
    {
        HashSet<string> Known(params string[] patterns) => [.. patterns.SelectMany(pattern => Directory.GetFiles(Path.Combine(root, "runtime", "src"), pattern, SearchOption.AllDirectories))
            .Where(file => Path.GetFileName(file) != "FalloutCompiledScriptCommands.cs").SelectMany(file => Regex.Matches(File.ReadAllText(file), "\"([A-Za-z_0-9]+)\"").Select(match => match.Groups[1].Value.ToLowerInvariant()))];
        var shared = Known("*Commands.cs", "FalloutScript*.cs", "FalloutConditionRuntime*.cs", "FalloutGameTime*.cs");
        var reference = Known("FalloutReferenceScripts*.cs", "RuntimeNativeOpeningStageDriver.Commands*.cs");
        reference.UnionWith(shared);
        var missing = new Dictionary<(string Name, bool Asked, bool Quest), (int Uses, HashSet<FalloutFormKey> Where)>();
        int programs = 0, broken = 0, uses = 0;
        var names = new HashSet<string>();
        var lines = new Dictionary<string, HashSet<string>>();
        var quests = records.EffectiveRecords("QUST").SelectMany(row => row.ReadSubrecords().Where(field => field.Signature == "SCRI" && field.Data.Length == 4).Select(field => row.Plugin.AdjustFormId(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)))).ToHashSet();
        foreach (var record in records.EffectiveRecords())
        {
            if (record.Signature is "CELL" or "LAND" or "NAVM") continue;
            IReadOnlyList<FalloutPluginSubrecord> fields;
            try { fields = [.. record.ReadSubrecords()]; } catch (InvalidDataException) { continue; }
            foreach (var field in fields.Where(field => field.Signature == "SCTX"))
                foreach (var line in FalloutDialogueTopic.ScriptText(field.Data.Span).Split('\n'))
                {
                    var code = Regex.Replace(line.Split(';')[0].Trim(), "\\s+", " ");
                    if (code.Length == 0) continue;
                    foreach (var word in Regex.Matches(code, "[A-Za-z_][A-Za-z_0-9]*").Select(match => match.Value.ToLowerInvariant()).Distinct())
                        (lines.TryGetValue(word, out var shown) ? shown : lines[word] = []).Add(code.Length > 150 ? code[..150] : code);
                }
            foreach (var field in fields.Where(field => field.Signature == "SCDA" && field.Data.Length > 0))
            {
                IReadOnlyList<FalloutCompiledStatement> statements;
                try
                {
                    statements = FalloutCompiledScript.Decode(field.Data.Span);
                    programs++;
                }
                catch (Exception error) when (error is InvalidDataException or NotSupportedException)
                {
                    broken++;
                    Console.WriteLine($"UNREAD {record.Signature} {record.FormKey} {error.Message}");
                    continue;
                }
                var ofQuest = record.Signature == "SCPT" && quests.Contains(record.FormKey);
                var known = reference;
                void Use(FalloutCompiledFunctionCall call, bool asked)
                {
                    uses++;
                    names.Add(call.Name);
                    if (known.Contains(call.Name.ToLowerInvariant()) || call.ShortName.Length > 0 && known.Contains(call.ShortName.ToLowerInvariant())) return;
                    if (!missing.TryGetValue((call.Name, asked, ofQuest), out var row)) missing.Add((call.Name, asked, ofQuest), row = (0, []));
                    row.Where.Add(record.FormKey);
                    missing[(call.Name, asked, ofQuest)] = (row.Uses + 1, row.Where);
                }
                foreach (var statement in statements)
                {
                    if (statement.Command is { } command) Use(command, false);
                    foreach (var token in statement.Expression ?? []) if (token.Call is { } call) Use(call, true);
                }
            }
        }
        foreach (var ((name, asked, ofQuest), row) in missing.OrderByDescending(row => row.Value.Where.Count))
            Console.WriteLine($"MISSING {(ofQuest ? "quest" : "other"),-5} {(asked ? "asks" : "does")} {name,-34} uses={row.Uses,-5} scripts={row.Where.Count,-5} e.g. {string.Join(' ', row.Where.Take(3))}");
        foreach (var name in missing.Keys.Select(row => row.Name).Distinct().Order())
        {
            var shown = lines.GetValueOrDefault(name.ToLowerInvariant()) ?? [];
            var step = Math.Max(1, shown.Count / 6);
            Console.WriteLine($"USED {name} ({shown.Count})");
            foreach (var line in shown.Where((_, index) => index % step == 0).Take(6)) Console.WriteLine("    " + line);
        }
        Console.WriteLine($"SCRIPTS programs={programs} unread={broken} uses={uses} names={names.Count} missingNames={missing.Keys.Select(row => row.Name).Distinct().Count()} missingUses={missing.Values.Sum(row => row.Uses)} scriptsTouched={missing.Values.SelectMany(row => row.Where).Distinct().Count()}");
        return 0;
    }
}
