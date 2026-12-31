using System.Buffers.Binary;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

internal static partial class IngestibleContracts
{
    private static byte[] InstantScriptFixture()
    {
        var weapon = new byte[15];
        UInt(weapon, 4, 200);
        var dnam = new byte[204];
        UInt(dnam, 0, 3);
        BitConverter.GetBytes(1f).CopyTo(dnam, 4);
        byte[] ScriptItem(uint item, uint magic, uint script, bool failure = false, bool update = false)
        {
            var effect = new byte[72];
            UInt(effect, 0, 0x2070);
            UInt(effect, 8, script);
            UInt(effect, 16, uint.MaxValue);
            UInt(effect, 64, 1);
            UInt(effect, 68, uint.MaxValue);
            var header = new byte[20];
            UInt(header, 4, 1);
            UInt(header, 8, 1);
            UInt(header, 12, 1);
            BinaryPrimitives.WriteUInt16LittleEndian(header.AsSpan(16), 0x100);
            var local = new byte[24];
            UInt(local, 0, 1);
            var source = "float result\nbegin ScriptEffectStart\nset result to player.GetWeaponHealthPerc\n" +
                "if player.GetAV Repair < 25\nset result to result + 10\nelse\nset result to result + 15\nendif\n" +
                "player.SetWeaponHealthPerc result\n" + (failure ? "player.UnownedInstantCommand 1\n" : "") + "end\n" +
                (update ? "begin ScriptEffectUpdate\nplayer.SetWeaponHealthPerc 10\nend\n" : "");
            return Join(Item(item, Effect(magic, 0, 0)), Record("MGEF", magic, Field("DATA", effect)),
                Record("SCPT", script, Field("EDID", Text("InstantSource" + script)), Field("SCHR", header),
                    Field("SCDA", [0]), Field("SLSD", local), Field("SCVR", Text("result")),
                    Field("SCRO", BitConverter.GetBytes(0x14u)), Field("SCTX", Text(source))));
        }
        return Join(Record("WEAP", 0x300, Field("EDID", Text("InstantWeapon")), Field("DATA", weapon),
                Field("ETYP", BitConverter.GetBytes(6)), Field("DNAM", dnam)),
            ScriptItem(0x301, 0x311, 0x321), ScriptItem(0x302, 0x312, 0x322, failure: true),
            ScriptItem(0x303, 0x313, 0x323, update: true));
    }

    private static void InstantScriptTransactions(FalloutPluginStack records, Func<FalloutPlayerVitals> vitals,
        FalloutBodyPartData bodyParts)
    {
        FalloutFormKey Key(uint id) => new("Test.esm", id);
        var inventory = new FalloutPlayerInventory(81);
        inventory.Add(records, Key(0x300), 1, 1, true, extra: new(1, Condition: .2f, Instance: Guid.NewGuid()));
        inventory.Equip(records, Key(0x300));
        foreach (var id in new[] { 0x301u, 0x302u, 0x303u }) inventory.Add(records, Key(id), 3, 1, true);
        var health = vitals();
        var said = new List<string>();
        var player = records.RuntimeFormKey(0x14);
        var scripts = new FalloutDeliveredEffects(records, (actor, script, program, locals) =>
        {
            Check(actor == player && locals.Script == script.FormKey, "An effect's script lost whom it works on, or its own values.");
            said.Add(script.FormKey.ObjectId.ToString("x") + ":" + locals.Elapsed);
        }, null);
        FalloutPlayerIngestibles Owner(FalloutPlayerInventory items, FalloutPlayerVitals hp, FalloutPlayerEffectHost? host) =>
            new(records, items, hp, bodyParts, _ => 15, _ => false, () => false, host: host);
        var host = new FalloutPlayerEffectHost(Scripts: (source, effects) => scripts.Prepare(player, player, source, effects));
        var owner = Owner(inventory, health, host);
        string Inventory() => JsonSerializer.Serialize(inventory.Capture());
        var before = Inventory();
        var revision = inventory.Revision;
        Reject(() => Owner(inventory, health, null).Prepare(Key(0x301)));
        Check(Inventory() == before && inventory.Revision == revision, "Without anybody to run its script an item was used up.");
        inventory.PrepareChange = (_, _) => new(() => throw new InvalidOperationException("fixture publication refusal"), () => { });
        Reject(() => owner.Prepare(Key(0x301)).Commit());
        Check(Inventory() == before && inventory.Revision == revision && said.Count == 0, "A refused item was used up or its script ran.");
        inventory.PrepareChange = null;
        var stale = owner.Prepare(Key(0x301));
        inventory.Add(records, Key(1), 1, 1, true);
        var afterAdd = Inventory();
        Reject(() => stale.Commit());
        Check(Inventory() == afterAdd && said.Count == 0, "A stale use of an item ran its script.");
        owner.Prepare(Key(0x301)).Commit();
        owner.Prepare(Key(0x301)).Commit();
        Check(inventory.Item(Key(0x301))!.Count == 1 && said.SequenceEqual(["321:0", "321:0"]), "An item was not used up once for each time that its script started.");
        said.Clear();
        owner.Prepare(Key(0x303)).Commit();
        Check(said.SequenceEqual(["323:0", "323:0"]) && scripts.Capture()!.Active.Count == 0, "An effect that takes no time did not do all of its script at once.");
        inventory.SetEquippedWeaponHealthPercentage(records, 500);
        Check(inventory.EquippedWeaponHealthPercentage(records) == 99.5f,
            "Weapon percentage repair lost the native maximum-health-minus-one ceiling.");
        inventory.SetEquippedWeaponHealthPercentage(records, 5);
        Check(Math.Abs(inventory.EquippedWeaponHealthPercentage(records) - 5) < .0001f, "A weapon worn down by a script kept its old condition.");
        Console.WriteLine("OPENNV_INGESTIBLE_SCRIPT_CONTRACT_PASS sourceStart=true atomic=true repeated=true update=true withoutHostRefused=true");
    }
}
