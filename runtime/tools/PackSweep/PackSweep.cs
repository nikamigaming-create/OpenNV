using System.Buffers.Binary;
using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Reads every daily routine in Fallout 3 or New Vegas the way the person or creature that has it would, and says which could not be
/// taken up and why. OPENNV_SWEEP holds: game folder; campaign.
/// </summary>
public sealed partial class PackSweep : Node
{
    public override void _Ready()
    {
        try
        {
            var plan = OS.GetEnvironment("OPENNV_SWEEP").Split(';', StringSplitOptions.TrimEntries);
            RuntimeLiveContentSource.Configure(plan[0], plan[1], activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(plan[0]), includeImplicitPlugins: false);
            using var records = FalloutPluginStack.Load(RuntimeLiveContentSource.Current!.PluginSources);
            var users = new Dictionary<FalloutFormKey, HashSet<bool>>();
            var bases = new Dictionary<FalloutFormKey, List<FalloutPluginRecord>>();
            foreach (var kind in new[] { "NPC_", "CREA" }) foreach (var actor in records.EffectiveRecords(kind)) foreach (var field in actor.ReadSubrecords().Where(field => field.Signature == "PKID" && field.Data.Length == 4))
            {
                var package = actor.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span));
                if (!users.TryGetValue(package, out var set)) users[package] = set = [];
                set.Add(kind == "CREA");
                if (!bases.TryGetValue(package, out var list)) bases[package] = list = [];
                list.Add(actor);
            }
            var placed = records.EffectiveRecords("ACHR").Concat(records.EffectiveRecords("ACRE")).Where(record => !record.IsDeleted)
                .GroupBy(record => FalloutDialogueTopic.RequiredForm(record, "NAME")).ToDictionary(group => group.Key, group => group.ToArray());
            var faults = new Dictionary<string, List<string>>();
            var parts = new Dictionary<string, List<string>>();
            var tried = 0;
            var good = 0;
            string who = "";
            void Note(Dictionary<string, List<string>> into, string what, string where)
            {
                what = Regex.Replace(what, @"[0-9A-Za-z]+\.esm:[0-9a-f]+", "#");
                if (!into.TryGetValue(what, out var list)) into[what] = list = [];
                list.Add(where);
            }
            FalloutPackageParts.Observer = (form, what) => Note(parts, what, form.ToString());
            foreach (var package in records.EffectiveRecords("PACK").Where(record => !record.IsDeleted))
            {
                var creatures = users.GetValueOrDefault(package.FormKey) ?? [false]; // a script gives these out, nearly always to a person
                foreach (var creature in creatures)
                {
                    tried++;
                    var procedure = -1;
                    try
                    {
                        procedure = FalloutPackageData.Read(package).Procedure;
                        who = (creature ? "creature " : "person ") + (Procedures.GetValueOrDefault(procedure) ?? procedure.ToString());
                        var actors = (bases.GetValueOrDefault(package.FormKey) ?? []).SelectMany(actor => placed.GetValueOrDefault(actor.FormKey) ?? []).Take(4).ToArray();
                        FalloutPackageAdmission.Read(records, package, creature, actors.Select(actor => actor.FormKey).ToArray());
                        good++;
                    }
                    catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException)
                    {
                        Note(faults, who + ": " + error.Message.Split('\n')[0], package.FormKey.ToString());
                    }
                }
            }
            foreach (var (reason, where) in faults.OrderByDescending(row => row.Value.Count)) GD.Print($"OPENNV_PACK_FAULT {where.Count}\t{reason}\t{string.Join(' ', where.Take(4))}");
            foreach (var (reason, where) in parts.OrderByDescending(row => row.Value.Count)) GD.Print($"OPENNV_PACK_PART {where.Count}\t{reason}\t{string.Join(' ', where.Take(4))}");
            GD.Print($"OPENNV_PACK_END tried={tried} taken={good}");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
    }

    private static readonly Dictionary<int, string> Procedures = new()
    {
        [0] = "find",
        [1] = "follow",
        [2] = "escort",
        [3] = "eat",
        [4] = "sleep",
        [5] = "wander",
        [6] = "travel",
        [7] = "accompany",
        [8] = "use item at",
        [9] = "ambush",
        [10] = "flee",
        [12] = "sandbox",
        [13] = "patrol",
        [14] = "guard",
        [15] = "dialogue",
        [16] = "use weapon"
    };
}
