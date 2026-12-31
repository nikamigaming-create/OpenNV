using System.Buffers.Binary;
using System.Text;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.Bots;
using OpenNV.Runtime.Gameplay.State;

/// <summary>Which carried armour the campaign player puts on, and which it leaves in the bag.</summary>
internal static class BotWardrobeContracts
{
    private const uint Jumpsuit = 0x10, Leather = 0x11, Metal = 0x12, Power = 0x13, Uniform = 0x14, Helmet = 0x15, Script = 0x20;
    private const string Plugin = "FalloutNV.esm";
    private const uint OnTheBody = 4, OnTheHead = 2;
    private const byte PowerArmor = 0x20;

    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-wardrobe-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            File.WriteAllBytes(Path.Combine(directory, Plugin), Fixture());
            using var records = FalloutPluginStack.Load(directory, [Plugin]);
            Exercise(records);
        }
        finally { Directory.Delete(directory, recursive: true); }
        Console.WriteLine("OPENNV_BOT_WARDROBE_CONTRACT_PASS strongest worn-already power-armor disguise head bare");
    }

    private static void Exercise(FalloutPluginStack records)
    {
        FalloutFormKey Key(uint id) => new(Plugin, id);
        var inventory = new FalloutPlayerInventory();
        void Pick(uint id) => inventory.Add(records, Key(id), 1, 1, silent: true);
        foreach (var id in new[] { Power, Uniform, Helmet }) Pick(id);
        Require(BotWardrobe.Better(records, inventory) is null, "Power armour, a disguise or a helmet was taken for a suit to put on.");
        Pick(Jumpsuit);
        Pick(Leather);
        inventory.Equip(records, Key(Jumpsuit));
        Require(BotWardrobe.Better(records, inventory) == Key(Leather), "A jumpsuit stayed on with armour in the bag.");
        Pick(Metal);
        Require(BotWardrobe.Better(records, inventory) == Key(Metal), "The weaker of two suits was chosen.");
        inventory.Equip(records, Key(Metal));
        Require(BotWardrobe.Better(records, inventory) is null, "The strongest suit was worn and still another was wanted.");
        var disguised = new FalloutPlayerInventory();
        disguised.Restore(inventory.Capture().Inventory, [records.RuntimeFormId(Key(Uniform))]);
        Require(BotWardrobe.Better(records, disguised) is null, "A disguise was taken off for a stronger suit.");
    }

    private static byte[] Fixture() => Join(
        Record("TES4", 0, Field("HEDR", [.. BitConverter.GetBytes(1.34f), .. new byte[8]])),
        Record("SCPT", Script, Field("EDID", Encoding.ASCII.GetBytes("Disguise\0")),
            Field("SCHR", new byte[20]), Field("SCDA", []), Field("SCTX", Encoding.ASCII.GetBytes("ScriptName Disguise"))),
        Armor(Jumpsuit, OnTheBody, 0), Armor(Leather, OnTheBody, 6), Armor(Metal, OnTheBody, 10),
        Armor(Power, OnTheBody, 20, PowerArmor), Armor(Uniform, OnTheBody, 8, script: Script), Armor(Helmet, OnTheHead, 12));

    private static byte[] Armor(uint id, uint slots, float threshold, byte general = 0, uint? script = null)
    {
        var worth = new byte[12];
        BinaryPrimitives.WriteInt32LittleEndian(worth.AsSpan(4), 100);
        var defense = new byte[12];
        BinaryPrimitives.WriteSingleLittleEndian(defense.AsSpan(4), threshold);
        var fields = new List<byte[]>
        {
            Field("EDID", Encoding.ASCII.GetBytes("Armor" + id + "\0")),
            Field("BMDT", [.. BitConverter.GetBytes(slots), general, 0, 0, 0]),
            Field("DATA", worth),
            Field("DNAM", defense)
        };
        if (script is { } own) fields.Insert(1, Field("SCRI", BitConverter.GetBytes(own)));
        return Record("ARMO", id, [.. fields]);
    }

    private static byte[] Join(params byte[][] parts) => [.. parts.SelectMany(part => part)];

    private static byte[] Field(string signature, byte[] data) =>
        [.. Encoding.ASCII.GetBytes(signature), .. BitConverter.GetBytes(checked((ushort)data.Length)), .. data];

    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        return [.. Encoding.ASCII.GetBytes(signature), .. BitConverter.GetBytes(data.Length), .. new byte[4], .. BitConverter.GetBytes(id), .. new byte[8], .. data];
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
}
