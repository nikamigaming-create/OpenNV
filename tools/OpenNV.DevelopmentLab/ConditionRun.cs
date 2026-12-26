using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

// Puts every condition of the loaded game, on whatever it stands, to the same owner that dialogue, packages, perks and idles ask, and
// lists what gets no answer. A fight is under way between two people, so that questions about the one who is fought have somebody to be about.
internal static class ConditionRun
{
    internal static void Run(FalloutPluginStack records, FalloutConditionRuntime owner, FalloutReferenceWorld world, FalloutFormKey somebody, FalloutFormKey other)
    {
        var refused = new Dictionary<string, (int Count, HashSet<string> Where)>();
        int asked = 0, faults = 0;
        var kinds = new HashSet<ushort>();
        var player = records.RuntimeFormKey(0x14);
        using var used = world.EnterUsedItem(records.EffectiveRecords("WEAP").First().FormKey, 1, false);
        foreach (var record in records.EffectiveRecords())
        {
            if (record.Signature is "REFR" or "ACHR" or "ACRE" or "CELL" or "LAND" or "NAVM" or "SCPT") continue;
            foreach (var field in record.ReadSubrecords().Where(field => field.Signature == "CTDA"))
            {
                asked++;
                ushort function = 0;
                try
                {
                    var condition = FalloutCondition.Read(record, field.Data.Span);
                    function = condition.Function;
                    kinds.Add(function);
                    _ = owner.Evaluate(condition, new(somebody, condition.SubjectRunOn == 1 ? player : other, _ => other));
                }
                catch (Exception error) when (error is not OutOfMemoryException)
                {
                    faults++;
                    var name = FalloutCompiledScriptCommands.TryGetCommand((ushort)(0x1000 + function), out var question) ? question.Name : "?";
                    var reason = $"{function} {name}: {error.GetType().Name} {Regex.Replace(Regex.Replace(error.Message, "\\w+\\.es[mp]:[0-9a-f]{6}|\\(placed\\):[0-9a-f]+", "#"), "\\d+", "n")}";
                    if (!refused.TryGetValue(reason, out var row)) refused.Add(reason, row = (0, []));
                    row.Where.Add(record.Signature + " " + record.FormKey);
                    refused[reason] = row with { Count = row.Count + 1 };
                }
            }
        }
        foreach (var (reason, row) in refused.OrderByDescending(row => row.Value.Count)) Console.WriteLine($"UNANSWERED\t{row.Count}\t{reason}\t{string.Join(" | ", row.Where.Take(3))}");
        Console.WriteLine($"CONDITIONS\tasked={asked}\tkinds={kinds.Count}\tunanswered={faults}\treasons={refused.Count}");
    }
}
