using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

/// <summary>
/// A tiny made-up game in the file formats of Fallout 2: one bare floor, and the items and creatures a check puts there.
/// Nothing in it comes from an installed game, so the rules of play both games share can be checked anywhere.
/// </summary>
internal sealed class ClassicInventedGame : IFalloutClassicOwnedSource
{
    internal const int Weapon = 3, Ammunition = 4;
    private const int Creature = 0x01000000, LocalStats = 35, FloorTiles = 10000;
    private static readonly string[] CreatureArt = ["aa", "ab", "an", "ao", "aq", "ar", "as", "at", "ba", "bb", "bo", "bp", "ra", "rb", "ro", "rp", "ch", "cj"];
    private readonly Dictionary<string, byte[]> _files = new(StringComparer.Ordinal);
    private readonly List<string> _items = [], _creatures = [];
    private readonly List<byte[]> _placed = [];
    private readonly StringBuilder _minds = new();

    internal ClassicInventedGame()
    {
        foreach (var id in new[] { "combat", "stealth", "diplomat" })
        {
            _files[$"premade/{id}.gcd"] = Character();
            _files[$"premade/{id}.bio"] = Text("Made up for a check.");
            _files[$"art/intrface/{id}.frm"] = Picture();
        }
        foreach (var suffix in CreatureArt) _files[$"art/critters/beast{suffix}.frm"] = Picture();
        _files["art/critters/critters.lst"] = Text("beast,0,0\r\n");
        _files["art/inven/inven.lst"] = _files["art/items/items.lst"] = Text("thing.frm\r\n");
        _files["text/english/game/pro_item.msg"] = _files["text/english/game/pro_crit.msg"] = _files["text/english/game/pro_scen.msg"] = Text("{100}{}{A thing}\r\n{101}{}{Made up.}\r\n");
        _files["data/vault13.gam"] = Text("GAME_GLOBAL_VARS:\r\nGVAR_NOTHING := 0;\r\n");
        _files["scripts/scripts.lst"] = Text("quiet.int\r\n");
        _files["scripts/quiet.int"] = QuietProgram();
        _files["data/maps.txt"] = Text($"[Map 000]\r\nlookup_name=Floor\r\nmap_name={Path.GetFileNameWithoutExtension(MapName)}\r\n");
        _files["data/city.txt"] = Text("[Area 0]\r\narea_name=Floor\r\nstart_state=On\r\nworld_pos=8,12\r\nentrance_0=On,1,1,Floor,-1,-1,0\r\n");
    }

    private const string Campaign = "fallout-2", MapName = "artemple.map";
    public string ProfileId => "invented";

    public byte[] Read(string logicalPath, out int sourceIndex)
    {
        sourceIndex = 0;
        return _files.TryGetValue(logicalPath.Replace('\\', '/').ToLowerInvariant(), out var bytes) ? bytes : throw new FileNotFoundException("The invented game has no " + logicalPath);
    }

    public IReadOnlyList<string> EffectiveLogicalPaths(string prefix, string extension) =>
        [.. _files.Keys.Where(path => path.StartsWith(prefix, StringComparison.Ordinal) && path.EndsWith(extension, StringComparison.Ordinal))];

    public void Dispose() { }

    /// <summary>A single-shot gun. A negative <paramref name="ammunition"/> makes it run on charges of its own.</summary>
    internal int AddGun(int caliber, int ammunition, int capacity, int damage, int range = 20) =>
        AddItem(Weapon, 0x6, [0, damage, damage, 0, range, 0, -1, 0, 4, 0, 0, -1, 0, caliber, ammunition, capacity], extra: 1);

    internal int AddAmmunition(int caliber, int pack) => AddItem(Ammunition, 0, [caliber, pack, 0, 0, 1, 1]);

    /// <summary>A creature that fights to the death. <paramref name="skill"/> is what it adds to every skill.</summary>
    internal int AddCreature(int hitPoints, int skill, string mind = "aggression=100")
    {
        var pid = Creature + _creatures.Count + 1;
        var stats = new int[LocalStats];
        Array.Fill(stats, 5, 0, 7);
        (stats[7], stats[8], stats[13]) = (hitPoints, 8, 20);
        _creatures.Add($"{_creatures.Count + 1:00000000}.pro");
        _files["proto/critters/" + _creatures[^1]] = Words([pid, 100, Creature, 0, 0, 0, 0, -1, -1, _creatures.Count, 1, 0, .. stats, .. new int[LocalStats],
            .. Enumerable.Repeat(skill, 18), 0, 50, 0, 0]);
        _files["proto/critters/critters.lst"] = Text(string.Join("\r\n", _creatures) + "\r\n");
        _minds.Append($"[mind{_creatures.Count}]\r\npacket_num={_creatures.Count}\r\nmin_to_hit=0\r\n{mind}\r\n");
        _files["data/ai.txt"] = Text(_minds.ToString());
        return pid;
    }

    /// <summary>Puts a creature on the floor with a loaded weapon in its hand.</summary>
    internal void Place(int creature, int tile, int team, int hitPoints, int? gun = null, int rounds = 0, int loaded = -1)
    {
        var body = Placed(creature, tile, Creature, 0, gun is null ? 0 : 1).Concat(Words([0, 0, 0, 8, 0, creature - Creature, team, -1, hitPoints, 0, 0]));
        if (gun is { } held) body = body.Concat(Words([1])).Concat(Placed(held, -1, 0, 0x02000000, 0)).Concat(Words([0, rounds, loaded]));
        _placed.Add([.. body]);
    }

    /// <summary>Starts a new game with everything placed so far.</summary>
    internal ClassicPlayerSession Begin(int tile, out Func<string, ClassicPlayerSession> restore)
    {
        // Scripts are kept in five lists, all empty here.
        const int withoutUpperFloors = 0xc;
        _files["maps/" + MapName] = [.. Words([20]), .. Encoding.ASCII.GetBytes(MapName.PadRight(16, '\0')),
            .. Words([tile, 0, 0, 0, 1, withoutUpperFloors, 0, 0, 0, 0]), .. new byte[0xec - 60], .. new byte[FloorTiles * 4], .. Words(new int[5]),
            .. Words([_placed.Count, _placed.Count]), .. _placed.SelectMany(row => row), .. Words([0, 0])];
        var catalog = new ClassicMapCatalog(this, Campaign);
        var premade = ClassicPremadeReader.Load(Campaign, path => catalog.Read(path, out var _))[0];
        var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, Campaign, ProfileId, premade.Id, premade.GcdSha256,
            premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
        var random = ClassicRetailRandomContract.Parse(Rules("classic-retail-random-fo2-1.02-v1.json"));
        var combat = new ClassicCombatContracts(ClassicSkillContract.Parse(Rules("classic-skill-fo2-1.02-v1.json")));
        restore = path => ClassicPlayerSession.Restore(catalog, path, random, combatContracts: combat);
        return ClassicPlayerSession.Begin(catalog, choice, random, combatContracts: combat);
    }

    private static JsonElement Rules(string name)
    {
        var folder = new DirectoryInfo(AppContext.BaseDirectory);
        while (folder is not null && !File.Exists(Path.Combine(folder.FullName, "runtime", "config", name))) folder = folder.Parent;
        return JsonDocument.Parse(File.ReadAllBytes(Path.Combine(folder?.FullName ?? throw new DirectoryNotFoundException("The rules folder is absent."), "runtime", "config", name))).RootElement;
    }

    private int AddItem(int subtype, int attacks, int[] fields, int extra = 0)
    {
        var pid = _items.Count + 1;
        _items.Add($"{pid:00000000}.pro");
        byte[] bytes = [.. Words([pid, 100, 0, 0, 0, 0, attacks, -1, subtype, 0, 1, 1, 0, -1]), 0, .. Words(fields), .. new byte[extra]];
        _files["proto/items/" + _items[^1]] = bytes;
        _files["proto/items/items.lst"] = Text(string.Join("\r\n", _items) + "\r\n");
        return pid;
    }

    private byte[] Placed(int pid, int tile, int fid, int flags, int carried) =>
        Words([_placed.Count + 1, tile, 0, 0, 0, 0, 0, 0, fid, flags, 0, pid, 0, 0, 0, 0, -1, -1, carried, carried, 0]);

    private static byte[] Character()
    {
        var words = new int[108];
        Array.Fill(words, 6, 1, 7);
        (words[1], words[2], words[34]) = (5, 5, 25);
        var bytes = Words(words);
        Encoding.ASCII.GetBytes("Tester").CopyTo(bytes, 372);
        Words([0, 1, 2, -1, -1, -1, 0]).CopyTo(bytes, 404);
        return bytes;
    }

    // One pixel, one frame, all six ways. Whoever walks with it covers half a hex each time it shows.
    private static byte[] Picture()
    {
        var bytes = new byte[0x3e + 13];
        BinaryPrimitives.WriteInt32BigEndian(bytes, 4);
        BinaryPrimitives.WriteInt16BigEndian(bytes.AsSpan(4), 10);
        BinaryPrimitives.WriteInt16BigEndian(bytes.AsSpan(8), 1);
        BinaryPrimitives.WriteInt32BigEndian(bytes.AsSpan(0x3a), 13);
        BinaryPrimitives.WriteInt16BigEndian(bytes.AsSpan(0x3e), 1);
        BinaryPrimitives.WriteInt16BigEndian(bytes.AsSpan(0x40), 1);
        BinaryPrimitives.WriteInt32BigEndian(bytes.AsSpan(0x42), 1);
        BinaryPrimitives.WriteInt16BigEndian(bytes.AsSpan(0x46), 8);
        return bytes;
    }

    // A program whose procedures all return at once.
    private static byte[] QuietProgram()
    {
        const ushort frame = 0x802c, push = 0xc001, jump = 0x8004, leave = 0x801c;
        const int header = 46, entry = 24, startup = 2 + 6 + 6 + 2;
        string[] procedures = ["..............", "start", "map_enter_p_proc"];
        var names = Encoding.ASCII.GetBytes(string.Concat(procedures.Select(name => name + "\0")));
        var body = header + procedures.Length * entry + 4 + names.Length + 8 + startup;
        using var stream = new MemoryStream();
        void Op(ushort code, params int[] operand)
        {
            stream.Write([(byte)(code >> 8), (byte)code]);
            stream.Write(Words(operand));
        }
        stream.Write(new byte[header - 4]);
        stream.Write(Words([procedures.Length]));
        var name = 4;
        foreach (var procedure in procedures)
        {
            stream.Write(Words([name, 0, 0, 0, body, 0]));
            name += procedure.Length + 1;
        }
        stream.Write(Words([names.Length]));
        stream.Write(names);
        stream.Write(Words([-1, -1]));
        Op(frame);
        Op(push, 0);
        Op(push, body);
        Op(jump);
        Op(leave);
        return stream.ToArray();
    }

    private static byte[] Text(string text) => Encoding.Latin1.GetBytes(text);

    private static byte[] Words(int[] values)
    {
        var bytes = new byte[values.Length * 4];
        for (var index = 0; index < values.Length; index++) BinaryPrimitives.WriteInt32BigEndian(bytes.AsSpan(index * 4), values[index]);
        return bytes;
    }
}
