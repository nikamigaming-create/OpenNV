extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Content;
using Function = Native::OpenNV.Runtime.Content.Definitions.FalloutConditionFunction;
using Native::OpenNV.Runtime.Formats.FaceGen;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using System.Text;
using System.Security.Cryptography;

// Match a reading to its INFO, winning speaker and placed reference(s). No audition or
// camera target initializes a quest, equips a character, or creates a new actor.
internal static class Casting
{
    internal static void Audit(FalloutPluginStack stack, string source, bool audition, ISet<uint> selection)
    {
        static FalloutFormKey? Form(FalloutPluginRecord r, string field)
        {
            var data = r.ReadSubrecords().FirstOrDefault(v => v.Signature == field).Data.Span;
            return data.Length == 4 ? r.Plugin.AdjustOptionalFormId(BitConverter.ToUInt32(data)) : null;
        }
        static string Name(FalloutPluginRecord r) =>
            Encoding.Latin1.GetString(r.ReadSubrecords().FirstOrDefault(f => f.Signature == "FULL").Data.Span).TrimEnd('\0');
        bool Included(FalloutPluginRecord r) => r.Plugin.Name.Equals(source, StringComparison.OrdinalIgnoreCase);
        var placements = stack.EffectiveRecords("ACHR").Where(Included).ToLookup(r => Form(r, "NAME"));
        object Locate(FalloutPluginRecord r)
        {
            string GroupName(int type)
            {
                foreach (var parent in r.Groups)
                {
                    if (parent.Type != type) continue;
                    var id = r.Plugin.AdjustFormId(parent.LabelAsUInt32);
                    if (stack.TryGetEffective(id, out var group))
                    {
                        var sub = group.ReadSubrecords().FirstOrDefault(s => s.Signature == "EDID");
                        return Encoding.Latin1.GetString(sub.Data.Span).TrimEnd('\0');
                    }
                    throw new InvalidDataException($"Missing group owner {id}");
                }
                return "";
            }
            var data = r.ReadSubrecords().FirstOrDefault(s => s.Signature == "DATA").Data.Span;
            if (data.Length != 24) throw new InvalidDataException($"Missing placement {r.FormKey}");
            return new
            {
                reference = r.FormKey.ToString(),
                world = GroupName(1),
                cell = GroupName(6),
                x = BitConverter.ToSingle(data) / 4096,
                y = BitConverter.ToSingle(data[4..]) / 4096,
                flags = r.Flags
            };
        }
        string Question(FalloutPluginRecord info)
        {
            foreach (var group in info.Groups)
            {
                if (group.Type != 7) continue;
                var key = info.Plugin.AdjustFormId(group.LabelAsUInt32);
                if (stack.TryGetEffective(key, out var topic) && topic.Signature == "DIAL") return Name(topic);
            }
            return "";
        }
        int matched = 0, missing = 0, candidate = 0, ambiguous = 0, unresolved = 0;
        var viaFaction = new Dictionary<FalloutFormKey, HashSet<FalloutFormKey>>();
        var placed = new HashSet<FalloutFormKey>();
        foreach (var group in placements)
        {
            if (group.Key is not { } id || !stack.TryGetEffective(id, out var npc) || npc.Signature != "NPC_") continue;
            placed.Add(id);
            try
            {
                foreach (var (faction, rank) in FalloutAiPackages.ReadFactions(stack, id))
                {
                    if (rank < 0) continue;
                    if (!viaFaction.TryGetValue(faction, out var members)) viaFaction[faction] = members = [];
                    members.Add(id);
                }
            }
            catch (Exception e) when (e is InvalidDataException or NotSupportedException or KeyNotFoundException)
            {
                GD.Print($"Unknown faction membership {id} {e.Message}");
                unresolved++;
            }
        }
        // Use only necessary positive actor filters. Never split an OR chain, infer
        // who was speaking from an English name, or satisfy other dialogue tests.
        HashSet<FalloutFormKey>? Candidates(FalloutPluginRecord line)
        {
            HashSet<FalloutFormKey>? accepted = null;
            HashSet<FalloutFormKey> alternatives = [];
            bool pure = true;
            foreach (var test in FalloutCondition.Read(line))
            {
                if ((test.Flags & ~1) != 0 || test.RunOn != 0 || test.Comparison != 1 || test.Argument2 != 0 ||
                    test.Kind is not (Function.GetIsID or Function.GetInFaction)) pure = false;
                if (pure)
                {
                    var key = test.FormArgument1;
                    if (test.Kind == Function.GetIsID)
                    {
                        if (placed.Contains(key)) alternatives.Add(key);
                    }
                    else if (viaFaction.TryGetValue(key, out var members)) alternatives.UnionWith(members);
                }
                if ((test.Flags & 1) != 0) continue;
                if (pure)
                {
                    if (accepted == null) accepted = alternatives;
                    else accepted.IntersectWith(alternatives);
                }
                alternatives = [];
                pure = true;
            }
            return accepted;
        }

        foreach (var line in stack.EffectiveRecords("INFO").Where(Included))
        {
            if (selection.Count != 0 && !selection.Contains(line.FormKey.ObjectId)) continue;
            var speaker = Form(line, "ANAM");
            bool direct = speaker.HasValue;
            if (!direct)
            {
                var eligible = Candidates(line);
                if (eligible is { Count: > 1 }) { ambiguous++; continue; }
                if (eligible is { Count: 1 }) speaker = eligible.Single();
            }
            if (speaker is not { } key || !placed.Contains(key))
            {
                missing++;
                continue;
            }
            var actor = stack.GetEffective(key);
            int number = 0;
            foreach (var segment in line.ReadSubrecords().Where(r => r.Signature == "NAM1"))
            {
                var digest = Convert.ToHexString(SHA256.HashData(segment.Data.Span.TrimEnd((byte)0)));
                GD.Print((direct ? "Reading " : "Candidate ") + System.Text.Json.JsonSerializer.Serialize(new
                {
                    info = line.FormKey.ObjectId,
                    segment = ++number,
                    speaker = Name(actor),
                    voice = key.ToString(),
                    hash = digest,
                    text = audition ? Encoding.Latin1.GetString(segment.Data.Span).TrimEnd('\0') : null,
                    prompt = audition ? Question(line) : null,
                    locations = audition ? placements[key].Select(Locate).ToArray() : null,
                    placements = placements[key].Select(a => a.FormKey.ToString()).ToArray()
                }));
                if (direct) matched++; else candidate++;
            }
        }
        GD.Print($"Cast readings {matched}, candidates {candidate}, ambiguous INFO {ambiguous}, INFO without a located speaker {missing}, unresolved memberships {unresolved}");
        if (matched + candidate == 0) throw new InvalidDataException("No placed speakers identified");
    }

    internal static void VerifyLine(FalloutPluginStack stack, FalloutFormKey reference, uint info, int number, string digest)
    {
        var line = stack.GetEffective(new FalloutFormKey(reference.OwnerPlugin, info));
        var actor = stack.GetEffective(reference);
        static FalloutFormKey? Link(FalloutPluginRecord record, string name)
        {
            var sub = record.ReadSubrecords().SingleOrDefault(s => s.Signature == name).Data.Span;
            if (sub.Length == 0) return null;
            if (sub.Length != 4) throw new InvalidDataException($"Bad {name} on {record.FormKey}");
            return record.Plugin.AdjustOptionalFormId(BitConverter.ToUInt32(sub));
        }
        if (line.Signature != "INFO" || actor.Signature != "ACHR" || number < 1 || Link(line, "ANAM") is not { } speaker ||
           Link(actor, "NAME") != speaker) throw new InvalidDataException($"No direct speaker match for {reference}/{line.FormKey}");
        var response = line.ReadSubrecords().Where(s => s.Signature == "NAM1").ElementAtOrDefault(number - 1).Data.Span.TrimEnd((byte)0);
        if (response.IsEmpty || !Convert.ToHexString(SHA256.HashData(response)).Equals(digest, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException($"Dialogue changed for {reference}/{line.FormKey} response {number}");
    }

    internal static void Morph(string path)
    {
        var source = RuntimeLiveContentSource.Current!;
        if (!source.TryRead(path, null, out var data, out var model) ||
           !source.TryRead(Path.ChangeExtension(path, ".egm"), null, out var egm, out var sourceEgm))
            throw new FileNotFoundException(path);
        var shape = FalloutNifFile.Read(data);
        var basis = FalloutEgmFile.Read(egm);
        GD.Print($"Model {model} morph {sourceEgm} basis {basis.VertexCount}");
        foreach (var b in shape.Blocks.Where(b => b.TypeName is "NiTriShape" or "NiTriStrips"))
        {
            var g = shape.ReadGeometry(b.Index);
            var mesh = shape.ReadMeshData(g.Data);
            GD.Print($"Shape {g.Name} vertices {mesh.Vertices.Length} distinct {mesh.Vertices.Distinct().Count()}");
        }
    }
}
