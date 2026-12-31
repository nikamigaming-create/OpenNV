using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>The commands that script extensions brought: what records say, counters and switches, carried things, changed records, and functions told of what happens.</summary>
internal static class HelperCommandContracts
{
    private const uint Gun = 0x10, Scope = 0x11, List = 0x12, Flame = 0x13, Trait = 0x16, Blast = 0x17, Name = 0x18, Hat = 0x19, Bang = 0x1a, Marks = 0x1b, One = 0x90, Two = 0x91, Mine = 0x92, Told = 0x60, Follow = 0x61, Stroll = 0x62, Dirty = 0x63, Clean = 0x64, First = 0x400;
    private static readonly uint[] Forms = [Gun, Scope, List, Flame, Trait, Blast, Name, Hat, Bang, Marks, One, Two, Mine, Told, Follow, Stroll, Dirty, Clean, 0x14];

    private static FalloutFormKey Key(uint id) => ReferenceHitContracts.Key(id);
    private static byte[] Record(string kind, uint id, params byte[][] fields) => ReferenceHitContracts.Record(kind, id, fields);
    private static byte[] Field(string name, byte[] data) => ReferenceHitContracts.Field(name, data);
    private static byte[] Named(string kind, uint id, string name) => ReferenceHitContracts.Named(kind, id, name);
    private static byte[] Orders(uint id, string name, byte procedure) => Record("PACK", id, Field("EDID", Text(name)), Field("PKDT", [0, 0, 0, 0, procedure, 0, 0, 0, 0, 0, 0, 0]));
    private static byte[] Script(uint id, string source, params uint[] forms) => Record("SCPT", id, Field("EDID", Text(source[4..source.IndexOf('\n')])), Field("SCHR", new byte[20]), ReferenceHitContracts.Local(1, "trace"),
        ReferenceHitContracts.Local(2, "caller", true), ReferenceHitContracts.Local(3, "action", true), Field("SCTX", Text(source)), Join([.. forms.Select(form => Field("SCRO", U32(form)))]));
    private static byte[] Group(uint cell, params byte[][] references) => ReferenceHitContracts.Group(cell, references);
    private static byte[] Join(params byte[][] parts) => ReferenceHitContracts.Join(parts);
    private static byte[] Text(string value) => ReferenceHitContracts.Text(value);
    private static byte[] U32(uint value) => BitConverter.GetBytes(value);
    private static void Check(bool valid, string error) => ReferenceHitContracts.Check(valid, error);

    // What is done first, what is asked, and what it has to answer.
    private static readonly (string Before, string Asked, double Answer)[] Questions =
    [
        ("", "GetHealth Gun", 200), ("", "GetType Gun", 40), ("", "GetType Blast", 81), ("", "GetType Trait", 86), ("", "One.GetType", 43), ("", "GetWeaponType Gun", 3),
        ("set caller to Gun", "caller.GetBaseObject == Gun", 1), ("set caller to One", "caller.GetBaseForm == caller", 0), ("", "IsFormValid caller", 0), ("set caller to Gun", "IsFormValid caller", 1),
        ("set caller to Gun", "IsReference caller", 0), ("set caller to One", "IsReference caller", 1), ("", "GetFormFromMod \"Hits.esm\" \"10\" == Gun", 1), ("", "GetFormFromMod \"Away.esm\" \"10\"", 0),
        ("", "ListGetFormIndex List Gun", 0), ("", "ListGetFormIndex List Blast", -1), ("ListAddForm List Blast", "ListGetCount List", 2), ("", "LogicalAnd 6 3", 2), ("", "LogicalOr 6 3", 7),
        ("", "GetPerkFlag Trait 0", 1), ("", "GetPerkFlag Trait 1", 0), ("", "GetPerkFlag Trait 2", 1),
        ("", "GetWeaponItemMod 1 Gun == Scope", 1), ("", "GetWeaponItemMod 2 Gun", 0), ("", "GetWeaponItemModEffect 1 Gun", 2), ("", "GetWeaponItemModValue1 1 Gun", 5),
        ("ModExtraMiscStat \"Heads\" 2\nModExtraMiscStat \"heads\" 3", "GetExtraMiscStat \"Heads\"", 5), ("SetOptionalPatch \"bRepair\" 1", "GetOptionalPatch bRepair", 1), ("", "GetOptionalPatch \"other\"", 0),
        ("ToggleCraftingMessages 1", "ToggleCraftingMessages", 1), ("", "IsPluginInstalled ttw_nvse", 1), ("", "IsDLLLoaded \"client\"", 0), ("", "GetPluginVersion \"JIP NVSE Plugin\" > 57.2", 1),
        ("", "(GetNVSEVersion * 100 + GetNVSERevision * 10 + GetNVSEBeta) >= 635", 1), ("", "\"000010\".GetType", 40), ("", "One.GetCreatureType", 4), ("", "One.ActorHasBaseFlag 5", 1), ("", "One.ActorHasBaseFlag 4", 0),
        ("One.Wait Follow\nTwo.Wait Stroll\nTriggerLODApocalypse\nRemapWaterType Dirty Clean", "1", 1),
        ("SetObjectEffect Gun Flame", "GetHealth Gun", 200), ("One.SetName \"Rex\"", "1", 1),
        ("SetExplosionTraitForm Blast 1 Bang\nSetExplosionTraitForm Blast 2 Bang\nSetExplosionTraitForm Blast 2\nSetExplosionTraitForm Blast 3 Marks\nSetExplosionTraitForm Blast 3 caller\n" +
            "SetExplosionTraitForm Blast 5 Flame\nSetExplosionTraitForm Blast 5 Bang\nSetExplosionTraitForm Blast 0 Bang", "1", 1),
        ("Player.AddItemAlt Gun 1 50 1", "Player.GetEquippedCurrentHealth 5", 100), ("", "Player.IsEquipped Gun", 1), ("set caller to Player.GetEquippedItemRef 5", "caller.IsEquipped", 1),
        ("set caller to Player.GetFirstRefForItem Gun", "caller.GetItemRefCurrentHealth * 100 / GetHealth Gun", 50), ("", "Player.GetEquippedWeaponModFlags", 0),
        ("Player.UnequipItemAlt Gun 0 1", "Player.IsEquipped Gun", 0), ("set caller to Player.GetFirstRefForItem Gun\ncaller.RemoveMeIRAlt 1", "Player.GetFirstRefForItem Gun", 0),
        ("One.SetInteractionDisabled 1\nOne.SetCombatDisabled 1", "One.GetCombatDisabled", 1), ("One.DonnerReedKuruParty 1", "One.HasBeenEaten", 1),
        ("print \"Gun \" + $Gun\nPrintC \"%n has %.1f of %i\" One 2.5 3\nScriptWait 6", "1", 1), ("", "One.GetDistance3D Two", 5), ("", "One.GetDistance2D Two", 4), ("", "One.IsInWater", 0),
        ("set caller to List", "ListGetCount caller", 2), ("set caller to Trait\nplayer.RemovePerk caller", "1", 1), ("", "GetHealth Gun < 300 GetHealth Gun == 0", 0), ("", "(GetHealth Gun > 100 GetHealth Gun == 200)", 1),
        ("", "Mine.HasLoaded3D", 1), ("set caller to Mine", "caller.GetBaseObject == Blast", 1), ("", "Player.GetActionRef", 0),
        ("SetEventHandler \"OnHitWith\" Told \"second\"::List\nSetEventHandler \"OnNothing\" Told", "1", 1),
    ];

    internal static void Run()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-helpers-");
        try
        {
            var weapon = new byte[196];
            weapon[0] = 3;
            U32(2).CopyTo(weapon, 140);
            BitConverter.GetBytes(5f).CopyTo(weapon, 152);
            var worth = new byte[15];
            U32(200).CopyTo(worth, 4);
            worth[12] = 10;
            var creature = new byte[17];
            creature[0] = 4;
            var flags = new byte[24];
            flags[0] = 0x20;
            flags[8] = 1;
            var header = new byte[12];
            BitConverter.GetBytes(1.34f).CopyTo(header, 0);
            byte[] Beast(uint id) => Record("CREA", id, Field("FULL", Text("Dog")), Field("ACBS", flags), Field("DATA", creature));
            byte[] Stands(uint id, float x, float z)
            {
                var at = new byte[24];
                BitConverter.GetBytes(x).CopyTo(at, 0);
                BitConverter.GetBytes(z).CopyTo(at, 8);
                return Record("ACRE", id, Field("EDID", Text(id == One ? "One" : "Two")), Field("NAME", U32(id - One + 1)), Field("DATA", at));
            }
            var asked = Questions.Select((question, index) => Script(First + (uint)index, $"scn Asked{index}\nref caller\nref action\nshort trace\nBegin Function {{ }}\n{question.Before}\nSetFunctionValue ({question.Asked})\nend", Forms)).ToArray();
            const string told = "scn Told\nref caller\nref action\nshort trace\nBegin Function { caller, action }\nif caller == One && action == Gun\nOne.DamageObject 50\nModExtraMiscStat \"told\" 1\nendif\nend";
            File.WriteAllBytes(Path.Combine(directory.FullName, "Hits.esm"), Join([Record("TES4", 0, Field("HEDR", header)), Record("NPC_", 7, Field("ACBS", new byte[24])), Beast(1), Beast(2),
                Record("WEAP", Gun, Field("EDID", Text("Gun")), Field("ETYP", U32(2)), Field("DATA", worth), Field("DNAM", weapon), Field("WMI1", U32(Scope))), Named("IMOD", Scope, "Scope"),
                Record("FLST", List, Field("EDID", Text("List")), Field("LNAM", U32(Gun))), Named("ENCH", Flame, "Flame"), Record("PERK", Trait, Field("EDID", Text("Trait")), Field("DATA", [1, 1, 1, 0, 1])),
                Record("EXPL", Blast, Field("EDID", Text("Blast")), Field("DATA", new byte[52])), Named("SOUN", Bang, "Bang"), Named("IPDS", Marks, "Marks"), Named("MESG", Name, "Name"), Named("MISC", Hat, "Hat"), Orders(Follow, "Follow", 1), Orders(Stroll, "Stroll", 5), Named("WATR", Dirty, "Dirty"), Named("WATR", Clean, "Clean"), Script(Told, told, One, Gun), .. asked,
                Record("CELL", 0x80, Field("DATA", [1])), Group(0x80, Stands(One, 0, 0), Stands(Two, 4, 3), Record("PGRE", Mine, Field("EDID", Text("Mine")), Field("NAME", U32(Blast)), Field("DATA", new byte[24])))]));
            using var records = FalloutPluginStack.Load(directory.FullName, ["Hits.esm"]);
            using var world = new FalloutReferenceWorld(records);
            world.LoadCell(FalloutCellSceneReader.Read(records, Key(0x80)));
            var player = records.RuntimeFormKey(0x14);
            var things = new FalloutPlayerInventory(7);
            world.BindPlayerInventory(things);
            var events = new FalloutScriptEvents();
            world.BindHandlers(events.Handlers);
            var scripts = new FalloutReferenceScripts(records, world, new(records), new((_, _) => false, _ => throw new InvalidDataException("Unexpected effect."), Events: events, PlayerLevel: () => 1,
                CurrentPackage: who => Key(who == Key(One) ? Follow : Stroll), Inventory: new(records, world, things, () => 1)));
            var wrong = new List<string>();
            for (var index = 0; index < Questions.Length; index++)
            {
                var (before, question, wanted) = Questions[index];
                string got;
                try
                {
                    got = scripts.InvokeFunction(Key(First + (uint)index), Key(One), [], 0) is var answer && answer == wanted ? "" : answer.ToString(System.Globalization.CultureInfo.InvariantCulture);
                }
                catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or InvalidOperationException)
                {
                    got = error.Message;
                }
                if (got.Length != 0) wrong.Add($"{before.Replace('\n', ';')} / {question} is {wanted} and not {got}");
            }
            Check(wrong.Count == 0, string.Join('\n', wrong));

            // A changed record is changed for everybody, and the file is not.
            Check(records.GetEffective(Key(Gun)).ReadSubrecords().Single(field => field.Signature == "EITM").Data.Span.SequenceEqual(U32(Flame)), "The weapon has no effect.");
            Check(FalloutRecordDisplayName.Read(records.GetEffective(Key(1))) == "Rex" && FalloutRecordDisplayName.Read(records.GetEffective(Key(2))) == "Dog", "A name was lost or given to somebody else.");
            records.ChangeField(Key(Gun), "EITM", null);
            Check(records.GetEffective(Key(Gun)).ReadSubrecords().All(field => field.Signature != "EITM"), "An effect could not be taken off.");
            using (var untouched = FalloutPluginStack.Load(directory.FullName, ["Hits.esm"])) Check(FalloutRecordDisplayName.Read(untouched.GetEffective(Key(1))) == "Dog", "The file itself was changed.");

            var blast = FalloutExplosion.Read(records, Key(Blast));
            Check(blast.FirstSound == Key(Bang) && blast.ImpactDataSet == Key(Marks) && blast is { SecondSound: null, ObjectEffect: null, Light: null },
                $"An explosion did not take, keep or lose what a script said: {blast}");

            // Whoever may not be used or fought with stays so in a saved game.
            Check(!world.CanActivate(Key(One)) && world.CanActivate(Key(Two)), "Somebody can be used against the script's word, or nobody can.");
            world.StartCombat(Key(One), Key(Two));
            Check(world.Get(Key(One)).Engagement is null, "Somebody fights who was told never to.");
            Check(world.ToldToWait(Key(One), Key(Follow)) && !world.ToldToWait(Key(One), Key(Stroll)) && !world.ToldToWait(Key(Two), Key(Stroll)), "A follower does not wait when told to, or somebody else does.");
            Check(world.DistantLandInRuins && records.WaterNow(Key(Dirty)) == Key(Clean) && records.WaterNow(Key(Clean)) == Key(Clean), "The bomb left no ruins, or the water is still dirty.");
            var facts = JsonSerializer.Deserialize<FalloutScriptFact[]>(JsonSerializer.Serialize(world.CaptureScriptFacts()))!;
            using (var cold = new FalloutReferenceWorld(records))
            {
                cold.LoadCell(FalloutCellSceneReader.Read(records, Key(0x80)));
                cold.RestoreScriptFacts([]);
                cold.RestoreScriptFacts(facts);
                Check(!cold.CanActivate(Key(One)), "A saved game forgot who may not be used.");
                Check(cold.ToldToWait(Key(One), Key(Follow)) && cold.DistantLandInRuins && records.WaterNow(Key(Dirty)) == Key(Clean), "A saved game forgot who waits, the ruins or the clean water.");
                cold.ForgetScriptFact(FalloutScriptFactKind.WaterChanged, Key(Dirty));
                Check(records.WaterNow(Key(Dirty)) == Key(Dirty), "A water does not become itself again.");
            }

            // The function is told of the listed weapon and of no other, once for each blow, at the start of the next frame.
            double Times() => world.Auxiliary.GetFloat(player, "Hits.esm", "_counter:told");
            world.NoteBlow(Key(One), player, Key(Gun), null);
            world.BlowLanded(Key(One), player, Key(Gun), byHand: true);
            world.BlowLanded(Key(One), player, Key(Hat), byHand: false);
            Check(Times() == 0 && events.Handlers.Pending == 1, "A function was told before its turn, or of another weapon.");
            events.Advance(.1, true, (script, caller, arguments, seconds) => scripts.InvokeFunction(script, caller, arguments, seconds));
            Check(events.Handlers.State.Single() is { Error: null, Executions: 1 } && Times() == 1, "A function was not told of a blow, or could not carry on with it: " + events.Handlers.State.Single().Error);
            Check(world.LastBlow(Key(One)) is { } blow && blow.Attacker == player && blow.Weapon == Key(Gun) && world.BlowInHand is null, "The last blow was forgotten, or never ended.");
            events.Handlers.Set(records, FalloutScriptOccasion.HitWith, Key(Told), add: false);
            Check(events.Handlers.State.Count == 0, "A function is still told.");
        }
        finally { directory.Delete(true); }
        Names();
        Words();
    }

    // One slot with two names is one variable.
    private static void Names()
    {
        var slot = new byte[24];
        slot[0] = 1;
        var bytes = Join(Record("TES4", 0, Field("HEDR", new byte[12])), Record("SCPT", 0x50, Field("SCTX", Text("short one\nshort two")),
            Field("SLSD", slot), Field("SCVR", Text("one")), Field("SLSD", slot), Field("SCVR", Text("two"))));
        var directory = Directory.CreateTempSubdirectory("opennv-slots-");
        try
        {
            File.WriteAllBytes(Path.Combine(directory.FullName, "Hits.esm"), bytes);
            using var records = FalloutPluginStack.Load(directory.FullName, ["Hits.esm"]);
            var names = FalloutScriptLocals.Read(records.GetEffective(Key(0x50)));
            Check(names["one"] == 1 && names["two"] == 1, "Two names for one variable were refused or parted.");
        }
        finally { directory.Delete(true); }
    }

    // An empty statement, a filter with two colons and a form named by its number.
    private static void Words()
    {
        Check(FalloutGameModeProgram.Tokens("").Length == 0 && FalloutGameModeProgram.Tokens("\"second\"::List").SequenceEqual(["\"second\"", "::", "List"]) &&
            FalloutGameModeProgram.Tokens("ShowMessage Told:").SequenceEqual(["ShowMessage", "Told"]) && FalloutGameModeProgram.Tokens("\"1Keith\".Disable 1").SequenceEqual(["1Keith.Disable", "1"]) &&
            FalloutGameModeProgram.Tokens("\"10F57E\".Activate player").SequenceEqual(["0010F57E.Activate", "player"]), "A script line fell apart: " + string.Join('|', FalloutGameModeProgram.Tokens("\"10F57E\".Activate player")));
    }
}
