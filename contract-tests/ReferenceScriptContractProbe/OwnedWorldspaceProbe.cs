using OpenNV.Runtime.Content;
using OpenNV.Runtime.Content.Definitions;

internal static class OwnedWorldspaceProbe
{
    internal static void Run(string dataRoot, string[] plugins)
    {
        using var records = FalloutPluginStack.Load(dataRoot, plugins);
        Check(records);
    }

    internal static void RunProfile(string gameRoot, string profileDirectory)
        => CheckProfile(gameRoot, profileDirectory, (records, _) => Check(records));

    internal static void CheckProfile(string gameRoot, string profileDirectory, Action<FalloutPluginStack, RuntimeLiveContentSource> audit)
    {
        var profile = FalloutMo2Profile.Read(profileDirectory);
        using var source = profile.Open(gameRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
        using var records = FalloutPluginStack.Load(source.PluginSources);
        Console.WriteLine($"OPENNV_PROFILE_INPUT mods={profile.Roots.Length - 1} plugins={source.PluginSources.Count} " +
            $"archives={source.ArchivePaths.Count} localSettings={source.LocalIniDirectory is not null} nativeExecution=false");
        audit(records, source);
    }

    private static void Check(FalloutPluginStack records)
    {
        var cells = records.EffectiveRecords("CELL");
        var exterior = cells.Where(cell => FalloutCellSceneReader.ParentWorldspace(cell) != null)
            .GroupBy(cell => FalloutCellSceneReader.ParentWorldspace(cell)!.Value)
            .ToDictionary(group => group.Key, group => group.First().FormKey);
        var interior = cells.First(cell =>
            (FalloutCellSceneReader.ReadDefinition(records, cell.FormKey).Flags & FalloutCellSceneReader.InteriorCellFlag) != 0).FormKey;
        var current = interior;
        var player = records.RuntimeFormKey(0x14);
        var expectedSubject = player;
        var runtime = new FalloutConditionRuntime(records, new(records))
        {
            Cell = (subject, _) => subject == expectedSubject ? current :
                throw new InvalidDataException($"Expected {expectedSubject}, got {subject}.")
        };
        var tested = 0;
        var nulls = 0;
        var explicitTargets = 0;
        var unresolved = 0;
        foreach (var record in records.EffectiveRecords())
        {
            foreach (var field in record.ReadSubrecords())
            {
                if (field.Signature != "CTDA") continue;
                var check = FalloutCondition.Read(record, field.Data.Span);
                if (check.Kind != FalloutConditionFunction.GetInWorldspace) continue;
                if (check.SubjectRunOn == 2 && check.Reference == 0 && check.Argument2 == 0)
                {
                    try { runtime.Evaluate(check, new(player, player)); }
                    catch (InvalidDataException error) when (error.Message.Contains("no explicit run-on reference", StringComparison.Ordinal))
                    {
                        if (++unresolved == 1) Console.WriteLine($"Unresolved reference at {record.FormKey} {record.Signature} size={field.Data.Length}");
                        continue;
                    }
                    throw new InvalidDataException("Missing reference borrowed the caller.");
                }
                expectedSubject = check.Argument2 != 0 ? record.Plugin.AdjustFormId(check.Argument2) :
                    check.SubjectRunOn == 2 ? record.Plugin.AdjustFormId(check.Reference) : player;
                if (check.Argument2 != 0 || check.SubjectRunOn == 2) ++explicitTargets;
                var scope = new FalloutConditionScope(player, player);
                if (check.Argument1 == 0)
                {
                    if (runtime.Evaluate(check, scope) != 0) throw new InvalidDataException("Null worldspace matched.");
                    ++nulls;
                    continue;
                }
                var requested = check.FormArgument1;
                foreach (var cell in new[] { exterior[requested], interior, exterior.First(pair => pair.Key != requested).Value })
                {
                    current = cell;
                    if (runtime.Evaluate(check, scope) != (cell == exterior[requested] ? 1 : 0))
                        throw new InvalidDataException($"Worldspace mismatch at {record.FormKey} for {cell}.");
                }
                ++tested;
            }
        }
        if (tested == 0) throw new InvalidDataException("No owned worldspace predicates exercised.");
        Console.WriteLine($"OPENNV_WORLDSPACE_PASS master={records.Plugins[0].Plugin.Name} tested={tested} nulls={nulls} explicitTargets={explicitTargets} unresolved={unresolved} campaign=false");
    }
}
