using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;

internal static class OwnedInputProbe
{
    // Exercise literal queries only. Dynamic operands require their surrounding
    // program and are reported separately, never treated as evaluated sites.
    internal static void Check(FalloutPluginStack records)
    {
        var sites = 0;
        var literals = 0;
        var scripts = 0;
        var enumerated = 0;
        var commands = new Regex(@"\b(IsKeyPressed|GetKeyPress|gkp|GetNumKeysPressed|gnkp)\b",
            RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
        var literal = new Regex(@"\A(?:\s+(?<code>[0-9]+))?(?:[ \t]+(?<flags>[0-9]+))?\s*(?=$|[)=!<>&|])");
        foreach (var record in records.EffectiveRecords("SCPT"))
        {
            var before = sites;
            foreach (var field in record.ReadSubrecords().Where(field => field.Signature == "SCTX"))
            foreach (var raw in FalloutDialogueTopic.ScriptText(field.Data.Span).Split('\n'))
            {
                var line = FalloutGameModeProgram.StripComment(raw);
                if (line.Contains('"')) continue;
                foreach (Match token in commands.Matches(line))
                {
                    ++sites;
                    var args = literal.Match(line[(token.Index + token.Length)..]);
                    var command = token.Value.ToLowerInvariant();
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
                        name => FalloutInputQueries.Resolve(name, events));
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
            $"enumeration={enumerated} unexamined={sites - literals} fullScripts=false hardware=false");
    }
}
