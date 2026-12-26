using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>Breath, water, needs, travel, shops, and what people hold against the player.</summary>
internal static class WorldRulesContracts
{
    internal static void Run()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-world-rules-");
        try
        {
            File.WriteAllBytes(Path.Combine(directory.FullName, "Rules.esm"), Join(Record("TES4", 0, Field("HEDR", Join(BitConverter.GetBytes(1.34f), new byte[8]))),
                Setting(0x801, "fActorSwimBreathBase", 10), Setting(0x802, "fActorSwimBreathMult", .5f), Setting(0x803, "fActorSwimBreathDamage", .2f),
                Setting(0x804, "fSwimRadiationDamageMult", .1f), Setting(0x805, "fWadeRadiationDamageMult", .05f),
                Setting(0x806, "fHCDehydrationRate", 10), Setting(0x807, "fHCStarvationRate", 50), Setting(0x808, "fHCSleepDeprivationRate", 100), Setting(0x809, "fHCSleepRestorationMod", 60),
                Setting(0x8c0, "fAVDHealthEnduranceMult", 20), Setting(0x8c1, "fAVDHealthLevelMult", 5), Setting(0x8c2, "fAVDActionPointsBase", 65), Setting(0x8c3, "fAVDActionPointsMult", 3),
                Record("GMST", 0x8c4, Field("EDID", Text("iXPBase")), Field("DATA", U32(200))), Record("GMST", 0x8c5, Field("EDID", Text("iXPBumpBase")), Field("DATA", U32(150))),
                Record("DEHY", 0x80a, Field("DATA", Join(U32(1000), U32(0)))),
                Record("WRLD", 0x810, Field("DATA", [2])), Record("WRLD", 0x811, Field("DATA", [1])),
                Record("MGEF", 0x820, Field("DATA", Effect())), Record("SPEL", 0x821, Field("SPIT", new byte[16]), Field("EFID", U32(0x820)), Field("EFIT", Join(U32(6), U32(0), U32(1), U32(0), U32(54)))),
                Record("WATR", 0x822, Field("XNAM", U32(0x821))), Record("WATR", 0x823), Record("ACTI", 0x824, Field("WNAM", U32(0x822)), Field("VNAM", U32(0x826))), Record("ACTI", 0x825), Record("SOUN", 0x826),
                Faction(0x830, 0), Faction(0x831, 0x0100, (0x830, 1)), Faction(0x832, 0, (0x830, 3)), Faction(0x833, 0, (0x830, 2)), Faction(0x834, 2),
                Calling(0x840, 1), Calling(0x841, 0), Record("NPC_", 7, Field("EDID", Text("Player")), Field("ACBS", new byte[24]), Field("SNAM", Join(U32(0x830), new byte[4])), Field("AIDT", new byte[20]), Field("DATA", [100, 0, 0, 0, 5, 5, 5, 5, 5, 5, 5])),
                Actor("NPC_", 0x850, 0x10, 0x840, (0x831, 0)), Actor("NPC_", 0x851, 0, 0x840, (0x832, 0), (0x831, 0)), Actor("CREA", 0x852, 0, 0, (0x831, 0), (0x832, 0)),
                Actor("NPC_", 0x853, 0, 0x841, (0x831, 0), (0x833, 0)), Actor("NPC_", 0x854, 0, 0x841),
                Ware("MISC", 0x860, 1), Ware("MISC", 0x861, 5), Food(0x862, 2, 0), Food(0x863, 2, 0x820), Food(0x864, 0, 0x820), Food(0x865, 4, 0), Food(0x866, 0, 0),
                Box(0x870, (0x860, 20), (0x861, 4), (0x862, 2)), Box(0x871, (0x862, 3)), Box(0x872, (0x862, 9)),
                Record("CELL", 0x880, Field("DATA", [1]), Field("XOWN", U32(0x831))), Group(0x880, Placed("ACHR", 0x890, 0x850), Placed("ACHR", 0x891, 0x851), Placed("ACRE", 0x892, 0x852), Placed("ACHR", 0x893, 0x853),
                    Placed("REFR", 0x8a0, 0x870), Placed("REFR", 0x8a1, 0x871, 0x850), Placed("REFR", 0x8a2, 0x872, 0x851), Placed("REFR", 0x8a3, 0x862, 0x850), Placed("REFR", 0x8a4, 0x862), Placed("ACHR", 0x894, 0x854)),
                Record("CELL", 0x881, Field("DATA", [0x21]), Field("XOWN", U32(0x831))), Record("CELL", 0x882, Field("DATA", [1]), Field("XOWN", U32(0x830))), Record("CELL", 0x883, Field("DATA", [1]))));
            using var records = FalloutPluginStack.Load(directory.FullName, ["Rules.esm"]);
            Water(records);
            Needs(records);
            Trades(records);
            Shop(records);
            Standing(records);
            Homes(records);
            Require(!FalloutFastTravel.AllowedFrom(records, Key(0x810)) && FalloutFastTravel.AllowedFrom(records, Key(0x811)), "A land does not say whether one may travel from it.");
            var claim = new FalloutTheftClaim(Key(0x831));
            var (later, outcome) = claim.Advance(19, 8, 1.5f);
            Require(outcome == FalloutClaimOutcome.Follows && later.Advance(.5, 1, 1.5f).Outcome == FalloutClaimOutcome.Reaches && later.Advance(1, 8, 1.5f).Outcome == FalloutClaimOutcome.GivesUp,
                "Somebody robbed does not go after their things for as long as they should.");
            Console.WriteLine("OPENNV_WORLD_RULES_PASS breath=true radiation=true springs=true needs=true land-ban=true trade-kinds=true shop=true claim=true standing=true murder=true homes=true");
        }
        finally { directory.Delete(true); }
    }

    private static void Water(FalloutPluginStack records)
    {
        var settings = records.NumericSettings;
        foreach (var (endurance, lasts) in new[] { (1f, 10f), (5, 10), (6, 12.5f), (8, 12.5f), (9, 15), (10, 15) }) Require(Near(FalloutBreath.Lasts(settings, endurance), lasts), $"With {endurance} endurance a breath does not last {lasts} seconds.");
        var breath = new FalloutBreath();
        Require(breath.Advance(settings, 9, true, 5) == 0 && Near(breath.Left!.Value, .1f), "A held breath already hurts, or does not run out.");
        Require(Near(breath.Advance(settings, 2, true, 5), .2f) && breath.Left == 0 && Near(breath.Advance(settings, 1, true, 5), .2f), "Drowning does not take a fifth of the health a second.");
        Require(breath.Advance(settings, 1, false, 5) == 0 && breath.Left is null && breath.Advance(settings, 9, true, 5) == 0, "A breath was not whole again above the water.");
        Require(FalloutRadiationAround.Place(8, 25, 100) == 6 && FalloutRadiationAround.Place(8, 100, 100) == 0 && Near(FalloutRadiationAround.Water(settings, 6, true), .6f) && Near(FalloutRadiationAround.Water(settings, 6, false), .3f),
            "Radiation from a place or from water is wrong.");
        Require(FalloutWaterDrink.Of(records, Key(0x822)) is { Rads: 6 } dirty && dirty.Effect == Key(0x821) && FalloutWaterDrink.Of(records, Key(0x823)) is { Rads: 0, Effect: null }, "Water does not say what is in it.");
        Require(FalloutWaterDrink.From(records, Key(0x824)) == (Key(0x822), Key(0x826)) && FalloutWaterDrink.From(records, Key(0x825)) is null && FalloutWaterDrink.From(records, Key(0x823)) is null, "A spring was not found, or found where there is none.");
    }

    private static void Needs(FalloutPluginStack records)
    {
        var hard = true;
        var parts = new FalloutBodyPartData(Key(0x7ff), []);
        FalloutPlayerVitals Vitals() => new(records, Key(7), new(5, 5, 5, 5, 5, 5, 5), new(1, 100, 200, 50, 50, 0, 100));
        FalloutPlayerIngestibles Owner(FalloutPlayerVitals vitals) => new(records, new(), vitals, parts, _ => 50, _ => false, () => hard);
        var player = Owner(Vitals());
        player.Want(1, false, 30);
        Require(Near((float)player.Need(73), 12) && Near((float)player.Need(74), 2.4f) && Near((float)player.Need(75), 1.2f), "An hour makes one more or less thirsty, hungry or tired than it should.");
        player.Want(1, true, 60);
        Require(Near((float)player.Need(73), 18) && player.Need(75) == 0, "A faster clock does not halve the wants of an hour, or sleep does not help.");
        Require(player.Outlives(80, false, 30) && !player.Outlives(83, false, 30), "A deadly wait was allowed, or a harmless one refused.");
        hard = false;
        Require(player.Outlives(1000, false, 30), "Somebody without such needs was kept from waiting.");
    }

    private static void Trades(FalloutPluginStack records)
    {
        FalloutTradeKinds Of(uint who) => FalloutTrades.Of(records, records.GetEffective(Key(who)), records.GetEffective(Key(who)));
        Require(Of(0x850) == FalloutTradeKinds.Food && Of(0x851) == FalloutTradeKinds.Weapons && Of(0x852) == FalloutTradeKinds.All && Of(0x853) == FalloutTradeKinds.All, "A merchant trades in the wrong kinds.");
        bool Sold(uint thing, FalloutTradeKinds kinds) => (FalloutTrades.Kind(records, records.GetEffective(Key(thing))) & kinds) != 0;
        Require(Sold(0x862, FalloutTradeKinds.Food) && !Sold(0x862, FalloutTradeKinds.Alcohol) && Sold(0x863, FalloutTradeKinds.Alcohol) && !Sold(0x863, FalloutTradeKinds.Food) &&
            Sold(0x864, FalloutTradeKinds.Chems) && !Sold(0x864, FalloutTradeKinds.Alcohol) && Sold(0x865, FalloutTradeKinds.Stimpaks) && !Sold(0x865, FalloutTradeKinds.Food) &&
            Sold(0x866, FalloutTradeKinds.Alcohol) && !Sold(0x866, FalloutTradeKinds.Weapons) && Sold(0x861, FalloutTradeKinds.Miscellaneous) && !Sold(0x861, FalloutTradeKinds.Food), "A thing counts as the wrong kind of goods.");
    }

    private static void Shop(FalloutPluginStack records)
    {
        using var world = new FalloutReferenceWorld(records);
        world.LoadCell(FalloutCellSceneReader.Read(records, Key(0x880)));
        var shop = new FalloutShop(records, world, Key(0x890), Key(0x8a0), Key(0x860), 1);
        FalloutFormKey bread = Key(0x862), caps = Key(0x860);
        // Two on the counter, three in a box of their own and one on a shelf; not those of somebody else, nor what only their group owns.
        Require(shop.Money == 20 && shop.Items.Select(item => item.FormKey).SequenceEqual([bread]) && shop.Item(bread) is { Count: 6 } all && all.Variants!.Sum(stack => stack.Count) == 6, "A shop offers the wrong goods.");
        shop.Fetch([new(bread, 1, false)]);
        Require(shop.Counter.Item(bread)!.Count == 2, "What stands on the counter was fetched from elsewhere.");
        var player = new FalloutPlayerInventory();
        player.Add(records, caps, 50, 1, true);
        shop.Fetch([new(bread, 6, false)]);
        player.Exchange(shop.Counter, [new(bread, 6, false), new(caps, 12, true)]);
        Require(player.Item(bread) is { Count: 6 } bought && (bought.Variants ?? []).All(stack => stack.Owner is null) && shop.Item(bread) is null && shop.Money == 32 && world.Get(Key(0x8a3)).Taken && !world.Get(Key(0x8a4)).Taken,
            "What was bought is not the player's own, or is still in the shop.");
        Reject(() => shop.Fetch([new(bread, 1, false)]));
        var beast = new FalloutShop(records, world, Key(0x892), Key(0x8a0), Key(0x860), 1);
        Require(beast.Items.Any(item => item.FormKey == Key(0x861)), "A creature cannot keep a shop.");
        var pockets = new FalloutShop(records, world, Key(0x893), null, Key(0x860), 1);
        Require(pockets.Items.Count == 0 && pockets.Money == 0, "Somebody without a box sells what they do not have.");
    }

    private static void Standing(FalloutPluginStack records)
    {
        foreach (var (groups, stands) in new (uint[], uint)[] { ([], 0), ([0, 0], 0), ([0, 1, 3], 1), ([3, 1], 3), ([1, 3, 2], 2), ([2, 1], 2), ([0, 3], 3) })
            Require(FalloutActorThreat.Standing(groups) == stands, $"Groups {string.Join(',', groups)} do not come to {stands}.");
        Reject(() => FalloutActorThreat.Standing([4]));
        using var world = new FalloutReferenceWorld(records);
        var hour = 100d;
        world.HoursPassed = () => hour;
        var player = records.RuntimeFormKey(0x14);
        world.LoadCell(FalloutCellSceneReader.Read(records, Key(0x880)));
        uint Relation(uint who) => world.ActorRelation(Key(who), player);
        // Friend first, enemy first, and an enemy with an ally among their groups.
        Require(Relation(0x890) == 1 && Relation(0x891) == 3 && Relation(0x892) == 1 && Relation(0x893) == 2 && Relation(0x894) == 0, "The order of somebody's groups does not decide, or an ally does not win.");
        Require(!world.PlayerIsMurderer && !world.WickedFaction(Key(0x831)) && world.WickedFaction(Key(0x834)), "A clean name is not clean, or a wicked group is not wicked.");
        // The second person is a friend by their first group and an enemy by the one that counts crimes.
        world.SetFactionRelationship(Key(0x831), Key(0x830), true);
        Require(Relation(0x890) == 2, "The group did not become an ally.");
        world.RememberMurder(Key(0x890), seen: false);
        Require(Relation(0x890) == 1 && Relation(0x891) == 3 && world.PlayerIsMurderer, "A murder is not held against the player by the victim's group.");
        hour += .049;
        Require(Relation(0x890) == 1, "A hidden murder was forgotten too soon.");
        hour += .002;
        Require(Relation(0x890) == 2, "A hidden murder was never forgotten.");
        world.RememberMurder(Key(0x890), seen: true);
        hour += .1;
        using var cold = new FalloutReferenceWorld(records) { HoursPassed = () => hour };
        cold.RestoreFactionRelations(world.CaptureFactionRelations());
        cold.RestoreScriptFacts(JsonSerializer.Deserialize<FalloutScriptFact[]>(JsonSerializer.Serialize(world.CaptureScriptFacts())));
        Require(cold.ActorRelation(Key(0x890), player) == 1 && cold.PlayerIsMurderer, "A murder was forgotten on the way through a save.");
        hour += .09;
        Require(cold.ActorRelation(Key(0x890), player) == 2 && cold.PlayerIsMurderer, "A seen murder was never forgotten.");
        Reject(() => cold.RestoreScriptFacts([new(FalloutScriptFactKind.MurderGrudge, Key(0x860), null, 1, null)]));
        Reject(() => cold.RestoreScriptFacts([new(FalloutScriptFactKind.Murders, Key(0x890), null, 1, null)]));
    }

    private static void Homes(FalloutPluginStack records)
    {
        using var world = new FalloutReferenceWorld(records);
        world.LoadCell(FalloutCellSceneReader.Read(records, Key(0x880)));
        var home = world.ClosedToPlayer(Key(0x880)) ?? throw new InvalidOperationException("An owned home is open to everybody.");
        Require(home.Owner == Key(0x831) && world.MindsVisitor(Key(0x890), home) && !world.MindsVisitor(Key(0x891), home) && !world.MindsVisitor(Key(0x893), home) && !world.MindsVisitor(Key(0x894), home),
            "The wrong people send a stranger out of a home.");
        Require(world.ClosedToPlayer(Key(0x881)) is null && world.ClosedToPlayer(Key(0x882)) is null && world.ClosedToPlayer(Key(0x883)) is null, "A public place, one of the player's own or nobody's is closed to them.");
        world.SetScriptFact(FalloutScriptFactKind.CellPublic, Key(0x880), 1);
        world.SetScriptFact(FalloutScriptFactKind.CellPublic, Key(0x881), 0);
        Require(world.ClosedToPlayer(Key(0x880)) is null && world.ClosedToPlayer(Key(0x881)) is not null, "A script cannot open or close a place.");
        world.Get(Key(0x890)).PlayerTeammate = true;
        Require(!world.MindsVisitor(Key(0x890), home), "A companion sends the player away.");
    }

    private static FalloutFormKey Key(uint id) => new("Rules.esm", id);
    private static bool Near(float value, float wanted) => Math.Abs(value - wanted) < .001f;
    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
    private static void Reject(Action action)
    {
        try { action(); }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or KeyNotFoundException)
        {
            return;
        }
        throw new InvalidOperationException("What is not allowed was accepted.");
    }

    private static byte[] Setting(uint id, string name, float value) => Record("GMST", id, Field("EDID", Text(name)), Field("DATA", BitConverter.GetBytes(value)));
    private static byte[] Faction(uint id, ushort flags, params (uint To, uint Reaction)[] relations) => Record("FACT", id, [Field("EDID", Text($"Group{id:x}")), Field("DATA", Join(BitConverter.GetBytes(flags), new byte[2])),
        .. relations.Select(row => Field("XNAM", Join(U32(row.To), U32(0), U32(row.Reaction))))]);
    private static byte[] Calling(uint id, uint services) => Record("CLAS", id, Field("EDID", Text($"Class{id:x}")), Field("DATA", Join(new byte[20], U32(services), new byte[4])));
    private static byte[] Actor(string kind, uint id, uint services, uint calling, params (uint Faction, sbyte Rank)[] groups) => Record(kind, id, [Field("EDID", Text($"Actor{id:x}")), Field("ACBS", new byte[24]),
        .. groups.Select(row => Field("SNAM", Join(U32(row.Faction), [unchecked((byte)row.Rank), 0, 0, 0]))), Field("AIDT", Join(new byte[8], U32(services), new byte[8])), .. calling == 0 ? Array.Empty<byte[]>() : [Field("CNAM", U32(calling))]]);
    private static byte[] Ware(string kind, uint id, int value) => Record(kind, id, Field("EDID", Text($"Ware{id:x}")), Field("DATA", Join(BitConverter.GetBytes(value), new byte[4])));
    private static byte[] Food(uint id, byte flags, uint hooks) => Record("ALCH", id, Field("EDID", Text($"Food{id:x}")), Field("DATA", new byte[4]), Field("ENIT", Join(U32(2), [flags, 0, 0, 0], U32(hooks), new byte[8])));
    private static byte[] Box(uint id, params (uint Form, int Count)[] goods) => Record("CONT", id, [Field("EDID", Text($"Box{id:x}")), .. goods.Select(row => Field("CNTO", Join(U32(row.Form), BitConverter.GetBytes(row.Count)))), Field("DATA", new byte[5])]);
    private static byte[] Placed(string kind, uint id, uint what, uint owner = 0) => Record(kind, id, [Field("NAME", U32(what)), .. owner == 0 ? Array.Empty<byte[]>() : [Field("XOWN", U32(owner))], Field("DATA", new byte[24])]);
    private static byte[] Effect()
    {
        var data = new byte[72];
        U32(4).CopyTo(data, 0);
        U32(54).CopyTo(data, 68);
        return data;
    }
    private static byte[] Group(uint cell, params byte[][] records)
    {
        var data = Join(records);
        var bytes = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes("GRUP").CopyTo(bytes, 0);
        U32((uint)bytes.Length).CopyTo(bytes, 4);
        U32(cell).CopyTo(bytes, 8);
        U32(6).CopyTo(bytes, 12);
        data.CopyTo(bytes, 24);
        return bytes;
    }
    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        var record = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(record, 0);
        U32((uint)data.Length).CopyTo(record, 4);
        U32(id).CopyTo(record, 12);
        data.CopyTo(record, 24);
        return record;
    }
    private static byte[] Field(string signature, byte[] data)
    {
        var field = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(field, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(field.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(field, 6);
        return field;
    }
    private static byte[] Text(string value) => Encoding.ASCII.GetBytes(value + '\0');
    private static byte[] U32(uint value) => BitConverter.GetBytes(value);
    private static byte[] Join(params byte[][] values) => [.. values.SelectMany(value => value)];
}
