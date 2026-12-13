using System.Text;

namespace OpenNV.Runtime.Content;

// One game-restart event per owned source. The selected extensions supply
// capabilities only. No native code is loaded by the script runner.
internal sealed record FalloutStartupScripts(int Files, int Writes, int MissingSettings,
    IReadOnlyDictionary<string, int> ExtraMiscStats)
{
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<RuntimeLiveContentSource,
        Lazy<FalloutStartupScripts>> Instances = new();

    internal static FalloutStartupScripts Start(FalloutPluginStack records)
    {
        var source = records.OwnedSource ?? throw new InvalidOperationException("Startup requires an owned source.");
        return Instances.GetValue(source, owner => new(() => Run(records,
            owner.Game == RuntimeLiveContentSource.FalloutNewVegasGame ? owner.LooseFiles : null))).Value;
    }

    internal static FalloutStartupScripts Run(FalloutPluginStack records, FalloutContentLayers? layers)
    {
        const string directory = @"nvse\plugins\scripts";
        var stats = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        if (layers?.ResolveFile(@"nvse\plugins\jip_nvse.dll") is null)
            return new(0, 0, 0, stats);
        var johnny = layers.ResolveFile(@"nvse\plugins\johnnyguitar.dll") is not null;
        var files = 0;
        var writes = 0;
        var missing = 0;
        var values = new FalloutScriptValueContext(
            name => throw new NotSupportedException($"Startup variable has no owner: {name}."),
            (name, _) => throw new NotSupportedException($"Startup assignment has no owner: {name}."));
        FalloutScriptFunction? Function(string name)
        {
            var operation = name.ToLowerInvariant();
            if (operation == "initextramiscstat" && johnny)
                return new([FalloutScriptArgumentKind.SourceString], args =>
                {
                    if (string.IsNullOrWhiteSpace(args[0].Text)) throw new InvalidDataException("Empty custom statistic.");
                    stats.TryAdd(args[0].Text, 0);
                    return 0;
                });
            return FalloutNumericIniSettingCommands.Function(records, operation);
        }

        foreach (var logical in layers.ResourcePathsUnder(directory))
        {
            var name = logical[(directory.Length + 1)..];
            if (name.Contains('\\') || !name.StartsWith("gr_", StringComparison.OrdinalIgnoreCase) ||
                !name.EndsWith(".txt", StringComparison.OrdinalIgnoreCase)) continue;
            var path = layers.ResolveFile(logical) ?? throw new FileNotFoundException($"Missing startup script: {logical}.");
            using var stream = File.OpenRead(path);
            if (stream.Length > 16384) throw new InvalidDataException($"JIP startup script exceeds 16 KiB: {logical}.");
            using var reader = new StreamReader(stream, new UTF8Encoding(false, true));
            files++;
            var line = 0;
            while (reader.ReadLine() is { } source)
            {
                line++;
                try
                {
                    var tokens = FalloutGameModeProgram.Tokens(FalloutGameModeProgram.StripComment(source));
                    if (tokens.Length == 0) continue;
                    if (Function(tokens[0]) is null)
                        throw new NotSupportedException($"Unbound startup command: {tokens[0]}.");
                    var result = FalloutNvseNumericExpression.EvaluateValue(tokens, values, Function);
                    if (!tokens[0].Equals("setnumericinisetting", StringComparison.OrdinalIgnoreCase)) continue;
                    if (result.Number == 1) writes++;
                    else missing++;
                }
                catch (Exception error) when (error is InvalidDataException or NotSupportedException or OverflowException)
                {
                    throw new InvalidDataException($"Startup script {logical} line {line}: {error.Message}", error);
                }
            }
        }
        return new(files, writes, missing, stats);
    }
}
