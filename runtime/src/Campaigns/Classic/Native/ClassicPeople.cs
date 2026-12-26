using System.Buffers.Binary;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The owned model a creature with a name of its own stands in, with the pieces that go onto it.</summary>
internal sealed record ClassicPersonBody(string Model, string[]? Parts = null, ClassicOwnOutfit? Ours = null, string[]? Without = null, string? Hide = null, ClassicCreatureSpeech? Speech = null);

/// <summary>
/// How somebody sounds where the original has no recording, in our own words. Like names the authored voice that comes nearest
/// and Depth is a word of <see cref="ClassicVoices"/>. The rest is for whoever designs them a voice of their own.
/// </summary>
internal sealed record ClassicPersonVoice(string Like, string Depth, string Age, string Pace, string Accent, string Manner);

/// <summary>
/// Somebody of the old games, described by hand. Face is the owned person whose head they start from and Years how old it looks;
/// Features then moves that head by the words of <see cref="ClassicFaceShape"/>. No Hair means a bald head.
/// Wears lists the clothes first, then what goes with them. Glows is the colour in which the skin of some ghouls shines,
/// and Paint a picture of our own that is painted on the face. Creatures have a Body, or keep the one of their picture.
/// Sculpted names a model of ours for somebody nobody in the owned games resembles. It is clothed and takes the place of all they look like.
/// Head names a model of ours for their head alone, with the hair and whatever belongs to their picture.
/// Stance names a body pose they never quite leave, and Lamps are those of their portrait.
/// Where several people share a script, each has a description: for one Map only, or wherever the script is met. An Id of our
/// own then tells them apart, and stays theirs for good.
/// </summary>
internal sealed record ClassicPerson(string Campaign, string Script, string Who, string? Map = null, bool Female = false, string Age = "adult",
    uint? Face = null, int? Years = null, Dictionary<string, float>? Features = null, string? Hair = null, string? HairColor = null,
    string? Eyes = null, string[]? Beard = null, string[]? Wears = null, ClassicPropPalette[]? Palette = null,
    float Height = 1, float Shoulders = 1, float Waist = 1, ClassicPersonBody? Body = null, ClassicPersonVoice? Voice = null, string? Glows = null, string? Paint = null,
    string? Sculpted = null, string? Head = null, string? Stance = null, string? Id = null, ClassicLamp[]? Lamps = null,
    ClassicFraming? Framing = null, bool Rooted = false)
{
    /// <summary>What names them within their campaign, wherever they go.</summary>
    internal string Key => Id is null ? Script : $"{Script}.{Id}";

    /// <summary>What names them in the shared content.</summary>
    internal string Identity => SharedIdentity.Person(Campaign, Key);
}

internal sealed record ClassicPeopleList(string Schema, ClassicPerson[] People);

/// <summary>What a critter is, in the order in which the original numbers them.</summary>
internal enum ClassicKind { Man, Woman, Child, SuperMutant, Ghoul, Brahmin, Radscorpion, Rat, Floater, Centaur, Robot, Dog, Mantis, Deathclaw, Plant, Gecko, Alien, GiantAnt, Boss }

/// <summary>
/// Who one critter is. Key names them wherever they go, and Number is what a member of the crowd is told apart by.
/// Person is set for those whom the game knows by name.
/// </summary>
internal sealed record ClassicIdentity(string Key, int Number, bool Female, ClassicKind Kind, bool Old, ClassicPerson? Person);

/// <summary>
/// Knows everybody in a campaign. A person is their script, whatever map they are met on; those who share a script with others there
/// are told apart by their number in the map.
/// </summary>
internal sealed class ClassicPeople(ClassicMapCatalog catalog)
{
    internal const string CastPath = "config/classic-cast-v1.json";

    private const int SexStat = 34, KillTypeOffset = 408, FirstName = 101;
    private const string OldManPicture = "nmoldd";
    private static readonly Lazy<ClassicPerson[]> List = new(ReadList);
    private readonly ILookup<string, ClassicPerson> _known = List.Value.Where(row => row.Campaign == catalog.Campaign).ToLookup(row => row.Script);
    private readonly Lazy<Dictionary<int, string>> _names = new(() => ClassicItemDefinitions.Messages(catalog.Read("text/english/game/scrname.msg", out _)));

    internal static IReadOnlyList<ClassicPerson> Known => List.Value;

    internal ClassicIdentity Who(ClassicMapLevel level, Fallout1NativeMapObject critter)
    {
        // A companion is the person they were on the map they came from.
        if (level.Residents.FirstOrDefault(row => row.Object.Serial == critter.Serial)?.Origin is { } origin) return origin;
        var (female, kind) = Prototype(critter);
        var script = Script(level, critter);
        var person = script is null ? null : KnownHolder(level, critter, script);
        var number = critter.ObjectId < 0 ? critter.Serial : critter.ObjectId;
        var key = person is not null ? person.Key : script is not null && IsOnlyHolder(level, critter) ? script : null;
        return new(key ?? $"{script ?? level.Path}/{number}", key is null ? number : Number(key), female, kind,
            person is null ? Picture(critter).Equals(OldManPicture, StringComparison.OrdinalIgnoreCase) : person.Age == "old", person);
    }

    /// <summary>The script that speaks and acts for a critter. Null when it has none.</summary>
    internal string? Script(ClassicMapLevel level, Fallout1NativeMapObject critter) =>
        ScriptIndex(level, critter) is { } index ? Path.GetFileNameWithoutExtension(catalog.ScriptPath(index)) : null;

    /// <summary>
    /// The name the original shows: the one kept for the critter's script, or else the one of its kind. Null when it has neither.
    /// </summary>
    internal string? Name(ClassicMapLevel level, Fallout1NativeMapObject critter)
    {
        if (ScriptIndex(level, critter) is { } script && _names.Value.TryGetValue(FirstName + script, out var name) && name.Length > 0) return name;
        return ClassicItemDefinitions.Messages(catalog.Read("text/english/game/pro_crit.msg", out _)).GetValueOrDefault(critter.Prototype.MessageNumber ?? -1);
    }

    private static ClassicPerson[] ReadList()
    {
        using var stream = typeof(ClassicPeople).Assembly.GetManifestResourceStream("OpenNV.ClassicCast")
            ?? throw new InvalidDataException("The classic cast is absent.");
        var list = JsonSerializer.Deserialize<ClassicPeopleList>(stream) ?? throw new InvalidDataException("The classic cast is empty.");
        if (list.Schema != "opennv-classic-cast/v1") throw new InvalidDataException("Unsupported classic cast.");
        RequireIdentities(list.People);
        return list.People;
    }

    private static void RequireIdentities(ClassicPerson[] people)
    {
        foreach (var sharing in people.GroupBy(person => (person.Campaign, person.Script)).Where(group => group.Count() > 1))
            if (sharing.FirstOrDefault(person => person.Id is null) is { } nameless)
                throw new InvalidDataException($"{nameless.Who} shares the script {nameless.Script} and needs an Id.");
        if (people.CountBy(person => person.Identity).FirstOrDefault(row => row.Value > 1) is { Key: { } twice })
            throw new InvalidDataException($"{twice} is two people.");
    }

    private ClassicPerson? KnownHolder(ClassicMapLevel level, Fallout1NativeMapObject critter, string script)
    {
        var here = _known[script].Where(row => row.Map is null || row.Map == Path.GetFileNameWithoutExtension(level.Path)).ToArray();
        if (here.Length < 2) return here.FirstOrDefault();
        // Those who share a script are described in the order of their numbers in the map.
        var index = ScriptIndex(level, critter);
        var place = level.Map.LiveScripts.Where(row => row.ScriptProgramIndex == index).Select(row => row.ObjectId).Order().ToList().IndexOf(critter.ObjectId);
        return place >= 0 && place < here.Length ? here[place] : null;
    }

    private static int? ScriptIndex(ClassicMapLevel level, Fallout1NativeMapObject critter) => level.BoundScripts
        .Where(row => row.ScriptId == critter.ScriptId && row.ObjectId == critter.ObjectId).Select(row => (int?)row.ScriptProgramIndex).FirstOrDefault();

    // Newcomers are only ever added behind those who were there, so nobody turns into somebody else when one arrives.
    private static bool IsOnlyHolder(ClassicMapLevel level, Fallout1NativeMapObject critter)
    {
        var index = ScriptIndex(level, critter);
        var natives = level.Map.LiveScripts.Count(row => row.ScriptProgramIndex == index);
        var newcomer = level.Residents.FirstOrDefault(row => row.ScriptIndex == index);
        return newcomer?.Object.Serial == critter.Serial ? natives == 0 : natives == 1 && level.Residents.All(row => row.Object.Serial != critter.Serial);
    }

    private (bool Female, ClassicKind Kind) Prototype(Fallout1NativeMapObject critter)
    {
        var bytes = catalog.Read(critter.Prototype.LogicalPath ?? throw new InvalidDataException($"Critter {critter.Pid:x8} has no prototype."), out _);
        if (bytes.Length is not (412 or 416)) throw new InvalidDataException("Unknown critter prototype layout.");
        int Word(int offset) => BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(offset));
        var sex = checked(Word(48 + SexStat * 4) + Word(188 + SexStat * 4));
        var kind = (ClassicKind)Word(KillTypeOffset);
        if (sex is not (0 or 1)) throw new InvalidDataException($"Critter {critter.Pid:x8} has an unknown sex.");
        if (!Enum.IsDefined(kind)) throw new InvalidDataException($"Critter {critter.Pid:x8} is of an unknown kind.");
        return (sex == 1, kind);
    }

    private string Picture(Fallout1NativeMapObject critter)
    {
        var pictures = Fallout1NativeLists.Read(catalog.Read("art/critters/critters.lst", out _));
        var index = (int)(critter.Fid & 0xfff);
        return index < pictures.Count ? pictures[index].Split(',')[0].Trim() : throw new InvalidDataException($"Critter {critter.Pid:x8} has no picture.");
    }

    private static int Number(string key)
    {
        var hash = 2166136261u;
        foreach (var letter in key) hash = unchecked((hash ^ letter) * 16777619u);
        return (int)(hash & int.MaxValue);
    }
}
