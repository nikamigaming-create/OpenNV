using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

internal static class OwnedInputProbe
{
    // Only expressions with an independent state owner are admitted. Never
    // invent a local value or infer an unreferenced global from an editor ID.
    internal static void Check(FalloutPluginStack records, RuntimeLiveContentSource source)
    {
        var globals = FalloutGlobalState.Read(records);
        var controls = FalloutScriptStorage.ReadControls(source);
        var globalQueries = 0;
        var controlQueries = 0;
        var sites = 0;
        var literals = 0;
        var scripts = 0;
        var enumerated = 0;
        var commands = new Regex(@"\b(IsKeyPressed|GetKeyPress|gkp|GetNumKeysPressed|gnkp)\b",
            RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
        var literal = new Regex(@"\A(?:\s+(?<code>[0-9]+))?(?:[ \t]+(?<flags>[0-9]+))?\s*(?=$|[)=!<>&|])");
        var dynamicKey = new Regex(@"\A\s+(?:(?<variable>[A-Za-z_]\w*)|\(\s*GetControl\s+(?<binding>\d+)\s*\))\s*(?=$|[)=!<>&|])",
            RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
        foreach (var record in records.EffectiveRecords("SCPT"))
        {
            var before = sites;
            FalloutScriptBindings? bindings = null;
            foreach (var field in record.ReadSubrecords().Where(field => field.Signature == "SCTX"))
                foreach (var raw in FalloutDialogueTopic.ScriptText(field.Data.Span).Split('\n'))
                {
                    var line = FalloutGameModeProgram.StripComment(raw);
                    if (line.Contains('"')) continue;
                    foreach (Match token in commands.Matches(line))
                    {
                        ++sites;
                        var tail = line[(token.Index + token.Length)..];
                        var args = literal.Match(tail);
                        var command = token.Value.ToLowerInvariant();
                        if (!args.Success && command == "iskeypressed")
                        {
                            var key = dynamicKey.Match(tail);
                            if (!key.Success) continue;
                            var variable = key.Groups["variable"].Value;
                            var dynamicTokens = FalloutGameModeProgram.Tokens(token.Value + key.Value.TrimEnd());
                            if (variable.Length != 0)
                            {
                                bindings ??= new FalloutScriptBindings(records, record, record, record.ReadSubrecords());
                                if (bindings.TryForm(variable) is not { Signature: "GLOB" } global) continue;
                                var value = globals.Get(global.FormKey);
                                if (value is < 1 or > 265 || value != MathF.Truncate(value)) continue;
                                CheckDynamic(dynamicTokens, (int)value, controls, name =>
                                    name.Equals(variable, StringComparison.OrdinalIgnoreCase) ? globals.Get(global.FormKey) :
                                    throw new InvalidDataException("Unbound input global."));
                                ++globalQueries;
                            }
                            else
                            {
                                var binding = uint.Parse(key.Groups["binding"].Value);
                                var scan = controls.Get(binding);
                                if (scan is < 1 or > 265) continue;
                                CheckDynamic(dynamicTokens, scan, controls, _ => throw new InvalidDataException("Unexpected control variable."));
                                ++controlQueries;
                            }
                            continue;
                        }
                        var count = command is "getnumkeyspressed" or "gnkp";
                        var lookup = command is "getkeypress" or "gkp";
                        if (!args.Success || !count && !args.Groups["code"].Success || count && args.Groups["flags"].Success) continue;
                        var index = args.Groups["code"].Success ? int.Parse(args.Groups["code"].Value) : 0;
                        var code = count || lookup ? 42 : index;
                        if (code is < 1 or > 265) continue;
                        var flags = count ? (uint)index : args.Groups["flags"].Success ? uint.Parse(args.Groups["flags"].Value) : 0U;
                        var tokens = FalloutGameModeProgram.Tokens(token.Value + args.Value.TrimEnd());
                        var events = new FalloutScriptEvents();
                        double Read() => FalloutNvseNumericExpression.Evaluate(tokens,
                            _ => throw new InvalidDataException("Unexpected input variable."),
                            (_, _) => throw new InvalidDataException("Unexpected input assignment."),
                            name => FalloutInputQueries.Resolve(name, events, controls));
                        var empty = lookup ? -1 : 0;
                        if (Read() != empty) throw new InvalidDataException("Unexpected cold input.");
                        events.Key(code, true, (_, _, _, _) => throw new InvalidDataException());
                        var active = lookup ? index == 0 ? code : -1 : 1;
                        if (Read() != (flags == 0 || (flags & 3) != 0 ? active : empty))
                            throw new InvalidDataException($"Input source mismatch in {record.FormKey}.");
                        events.Key(code, false, (_, _, _, _) => throw new InvalidDataException());
                        if (Read() != empty) throw new InvalidDataException("Released input remained pressed.");
                        if (lookup || count) ++enumerated;
                        ++literals;
                    }
                }
            if (sites != before) ++scripts;
        }
        if (literals == 0) throw new InvalidDataException("No literal key queries exercised.");
        Console.WriteLine($"OPENNV_OWNED_INPUT scripts={scripts} unquotedSites={sites} literalQueries={literals} " +
            $"enumeration={enumerated} globals={globalQueries} controls={controlQueries} " +
            $"unexamined={sites - literals - globalQueries - controlQueries} fullScripts=false hardware=false");
    }

    private static void CheckDynamic(string[] expression, int key, FalloutInputControls controls, Func<string, double> read)
    {
        var events = new FalloutScriptEvents();
        double Read() => FalloutNvseNumericExpression.Evaluate(expression, read,
            (_, _) => throw new InvalidDataException("Unexpected input assignment."),
            name => FalloutInputControlCommands.IsQuery(name.ToLowerInvariant())
                ? FalloutInputControlCommands.Query(name.ToLowerInvariant(), controls)
                : FalloutInputQueries.Resolve(name, events, controls));
        if (Read() != 0) throw new InvalidDataException("Dynamic key started pressed.");
        events.Key(key, true, (_, _, _, _) => throw new InvalidDataException());
        if (Read() != 1) throw new InvalidDataException("Dynamic key missed the press.");
        events.Key(key, false, (_, _, _, _) => throw new InvalidDataException());
        if (Read() != 0) throw new InvalidDataException("Dynamic key missed the release.");
    }
}
