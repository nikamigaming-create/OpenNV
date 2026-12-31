using System.Buffers.Binary;
using System.Text;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What sets one person apart from everybody drawn with the same picture.</summary>
/// <param name="HairColor">In six hexadecimal digits, where the game itself says it. Null for that of the face.</param>
internal sealed record ClassicLook(FalloutFormKey Face, bool Female, string Outfit, float Height, float Shoulders, float Waist, string? HairColor = null);

/// <summary>
/// The faces of everybody who lives in the owned game, by age, sex and descent. A town of the old games uses a handful of
/// pictures for all of its people; here each of them is somebody else, and stays that person for good.
/// </summary>
internal sealed class ClassicCast(FalloutPluginStack records, string stack)
{
    private const string Owner = "FalloutNV.esm";
    private readonly record struct Member(uint Id, bool Female, string Kind, string Descent);
    // Asked once for the whole program: every town has its own library of the same people.
    private static readonly System.Collections.Concurrent.ConcurrentDictionary<string, Lazy<Member[]>> Known = [];
    private Member[]? _members;
    private readonly Dictionary<(string Kind, string Descents, int Sex), uint[]> _groups = [];

    internal ClassicLook Look(ClassicHumanBinding binding, int identity, bool? sex = null, HashSet<uint>? taken = null)
    {
        var id = unchecked((uint)identity);
        var kind = binding.Cast ?? "adult";
        var either = kind == "child";
        var races = binding.Races ?? [];
        // Neighbours in the count are different people for as long as the group is large.
        var group = Group(kind, races, sex ?? (either ? null : binding.Female));
        if (group.Length == 0) throw new InvalidDataException($"Nobody in the owned game can stand for {binding.ArtBases[0]}.");
        // Two of one place who come out alike would be noticed: the later of them is the next in the group instead.
        var turn = id % (uint)group.Length;
        for (var tries = 0; taken is not null && tries < group.Length && taken.Contains(group[turn]); tries++) turn = (turn + 1) % (uint)group.Length;
        var face = group[turn];
        taken?.Add(face);
        var female = sex ?? (either ? _members!.First(row => row.Id == face).Female : binding.Female);
        float Share(uint salt)
        {
            var mix = unchecked((id + 1) * 2654435761u ^ salt * 2246822519u);
            mix ^= mix >> 15;
            mix = unchecked(mix * 3266489917u);
            mix ^= mix >> 13;
            return (mix & 0xffff) / 65535f;
        }
        var clothes = binding.Outfits is { Length: > 0 } wardrobe ? wardrobe[(int)(id % (uint)wardrobe.Length)] : binding.Outfit;
        return new(new(Owner, face), female, clothes, either ? Mathf.Lerp(.84f, 1.05f, Share(1)) : Mathf.Lerp(.945f, 1.045f, (Share(1) + Share(2)) / 2),
            Math.Clamp(binding.ShoulderWidth * Mathf.Lerp(.95f, 1.06f, Share(3)), .8f, 1.3f), Math.Clamp(binding.WaistWidth * Mathf.Lerp(.93f, 1.12f, Share(4)), .8f, 1.2f));
    }

    internal int Count(string kind, bool? female) => Group(kind, [], female).Length;

    private uint[] Group(string kind, string[] descents, bool? female)
    {
        lock (_groups)
        {
            var key = (kind, string.Join(",", descents), female is null ? 2 : female.Value ? 1 : 0);
            if (_groups.TryGetValue(key, out var group)) return group;
            _members ??= Known.GetOrAdd(stack, _ => new(Read)).Value;
            // In an order of their own, so that soldiers of one troop do not end up as one family of settlers.
            return _groups[key] = [.. _members.Where(row => (female is null || row.Female == female) && (row.Kind == kind || kind == "adult" && row.Kind == "old") && (descents.Length == 0 || descents.Contains(row.Descent)))
                .OrderBy(row => unchecked(row.Id * 2654435761u)).Select(row => row.Id)];
        }
    }

    private Member[] Read()
    {
        var races = records.EffectiveRecords("RACE").ToDictionary(row => row.FormKey, row => Text(row, "EDID"), FalloutFormKeyComparer.Instance);
        var seen = new HashSet<string>();
        var members = new List<Member>();
        // Nobody in the crowd has the face of somebody known by name.
        var known = ClassicPeople.Known.Select(row => row.Face).ToHashSet();
        var people = records.EffectiveRecordsInRegistrationOrder("NPC_").Where(row => row.FormKey.OwnerPlugin.Equals(Owner, StringComparison.OrdinalIgnoreCase)).ToArray();
        // A trooper or a settler is one of many with that name; Doc Mitchell and Caesar are not.
        var common = people.Select(row => (Name: Text(row, "FULL"), Face: Convert.ToHexString(row.ReadSubrecords().FirstOrDefault(field => field.Signature == "FGGS").Data.Span)))
            .Distinct().GroupBy(row => row.Name).Where(group => group.Count() > 1).Select(group => group.Key).ToHashSet();
        foreach (var record in people)
        {
            if (known.Contains(record.FormKey.ObjectId)) continue;
            var fields = record.ReadSubrecords().ToArray();
            var basis = fields.FirstOrDefault(row => row.Signature == "ACBS").Data;
            if (basis.Length != 24) continue;
            // Whoever borrows a face from somebody else is not another person.
            var flags = BinaryPrimitives.ReadUInt32LittleEndian(basis.Span);
            if ((flags & 0x22) != 0 || fields.Any(row => row.Signature == "TPLT") && (BinaryPrimitives.ReadUInt16LittleEndian(basis.Span[22..]) & 65) != 0) continue;
            // The well-known stay who they are: no name of their own, or they come back when they die.
            const uint respawns = 8;
            if ((flags & respawns) == 0 && !common.Contains(Text(record, "FULL"))) continue;
            var shape = fields.FirstOrDefault(row => row.Signature == "FGGS").Data;
            if (shape.Length == 0) continue;
            var race = races.GetValueOrDefault(FalloutDialogueTopic.RequiredForm(record, "RNAM")) ?? "";
            var kind = race.EndsWith("Child") ? "child" : race.EndsWith("Raider") ? "raider" : race.EndsWith("Old") || race.EndsWith("OldAged") ? "old" : race == "Ghoul" ? "ghoul" : race is "Caucasian" or "AfricanAmerican" or "Asian" or "Hispanic" ? "adult" : null;
            if (kind is null) continue;
            if (!seen.Add(Convert.ToHexString(shape.Span))) continue;
            try
            {
                if (!FalloutNpcAppearanceResolver.Resolve(records, record.FormKey, equippedArmor: []).CanConstruct) continue;
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
            {
                continue;
            }
            members.Add(new(record.FormKey.ObjectId, (flags & 1) != 0, kind, new[] { "Caucasian", "AfricanAmerican", "Asian", "Hispanic" }.FirstOrDefault(race.StartsWith) ?? race));
        }
        return [.. members];
    }

    private static string Text(FalloutPluginRecord record, string signature) => record.ReadSubrecords().FirstOrDefault(row => row.Signature == signature).Data is { Length: > 0 } data ? Encoding.ASCII.GetString(data.Span).TrimEnd('\0') : "";
}
