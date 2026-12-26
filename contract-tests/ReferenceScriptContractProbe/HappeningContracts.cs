using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>What befalls a thing or a person reaches its script: fights, openings, breakages, clothes put on and flames.</summary>
internal static class HappeningContracts
{
    internal static void Run()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-happenings-");
        try
        {
            const string source = "short trace\nref caller\nref action\n" +
                "begin OnStartCombat Player\nset trace to trace * 10 + 1\nend\n" +
                "begin OnStartCombat\nset trace to trace * 10 + 2\nend\n" +
                "begin OnDestructionStageChange 3\nset trace to trace * 10 + 3\nend\n" +
                "begin OnDestructionStageChange\nset trace to trace * 10 + 4\nend\n" +
                "begin OnActorEquip Collar\nset trace to trace * 10 + 5\nend\n" +
                "begin OnOpen\nset trace to trace * 10 + 6\nend\n" +
                "begin OnMagicEffectHit Flame\nset trace to trace * 10 + 7\nend";
            File.WriteAllBytes(Path.Combine(directory.FullName, "Hits.esm"), ReferenceHitContracts.Join(ReferenceHitContracts.Header(),
                ReferenceHitContracts.Actor(1, 0x50), ReferenceHitContracts.Actor(2, 0x50), ReferenceHitContracts.Script(0x50, source, 0x14, 0x60, 0x61), ReferenceHitContracts.Named("ARMO", 0x60, "Collar"), ReferenceHitContracts.Named("MGEF", 0x61, "Flame"),
                ReferenceHitContracts.Record("CELL", 0x80, ReferenceHitContracts.Field("DATA", [1])), ReferenceHitContracts.Group(0x80, ReferenceHitContracts.Reference("ACRE", 0x90, 1), ReferenceHitContracts.Reference("ACRE", 0x91, 2))));
            using var records = FalloutPluginStack.Load(directory.FullName, ["Hits.esm"]);
            using var world = new FalloutReferenceWorld(records);
            world.LoadCell(FalloutCellSceneReader.Read(records, ReferenceHitContracts.Key(0x80)));
            var scripts = new FalloutReferenceScripts(records, world, new(records), new((_, _) => false, _ => throw new InvalidDataException("Unexpected effect.")));
            var key = ReferenceHitContracts.Key(0x90);
            var one = world.Get(key);
            var player = records.RuntimeFormKey(0x14);

            double Told()
            {
                var results = scripts.DispatchFrame(key, [.. one.TakeHappenings(), new("GameMode")], 1d / 60);
                ReferenceHitContracts.Check(results.All(result => result.Error is null), "A happening stopped its script: " + results.FirstOrDefault(result => result.Error is not null)?.Error);
                var trace = one.Read(1);
                one.Write(1, 0);
                return trace;
            }

            one.Engagement = new(player);
            ReferenceHitContracts.Check(Told() == 12, "A fight with the player was not announced to both kinds of block.");
            one.Engagement = one.Engagement! with { Seconds = 4 };
            ReferenceHitContracts.Check(Told() == 0, "A fight that goes on was announced again.");
            one.Engagement = new(ReferenceHitContracts.Key(0x91));
            ReferenceHitContracts.Check(Told() == 2, "Turning on somebody else was not announced, or was taken for the player.");
            one.Engagement = null;
            one.RestoreEngagement(new(player));
            ReferenceHitContracts.Check(Told() == 0, "A fight brought back from a save was announced.");

            one.Happen("OnDestructionStageChange", stage: 2);
            one.Happen("OnDestructionStageChange", stage: 3);
            one.Happen("OnDestructionStageChange", stage: 3);
            ReferenceHitContracts.Check(Told() == 4 && Told() == 34 && Told() == 0, "Stages of breaking were lost, merged or repeated.");
            one.Happen("OnActorEquip", item: ReferenceHitContracts.Key(0x61));
            ReferenceHitContracts.Check(Told() == 0, "Something else put on was taken for the collar.");
            one.Happen("OnActorEquip", item: ReferenceHitContracts.Key(0x60));
            ReferenceHitContracts.Check(Told() == 5, "Putting on the collar went unnoticed.");
            one.Happen("OnOpen", player);
            ReferenceHitContracts.Check(Told() == 6, "Opening went unnoticed.");
            var burnt = scripts.DispatchFrame(key, [new("OnMagicEffectHit", MagicEffects: new HashSet<FalloutFormKey> { ReferenceHitContracts.Key(0x61) })], 0);
            ReferenceHitContracts.Check(burnt.Single().Error is null && one.Read(1) == 7, "A flame went unnoticed.");
        }
        finally { directory.Delete(true); }
    }
}
