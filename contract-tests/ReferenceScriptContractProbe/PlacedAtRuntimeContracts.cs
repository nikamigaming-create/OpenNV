using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

// PlaceAtMe with things that stay: they are references like any other, for the scripts, the cell and the save.
internal static class PlacedAtRuntimeContracts
{
    internal static void Run()
    {
        var directory = Directory.CreateTempSubdirectory("opennv-placed-");
        try
        {
            var header = new byte[20];
            BitConverter.GetBytes(2).CopyTo(header, 12);
            var first = new byte[24];
            first[0] = 1;
            first[16] = 1;
            var second = new byte[24];
            second[0] = 2;
            var own = new byte[20];
            BitConverter.GetBytes(1).CopyTo(own, 12);
            var beats = new byte[24];
            beats[0] = 1;
            var pose = new byte[24];
            BitConverter.GetBytes(10f).CopyTo(pose, 0);
            BitConverter.GetBytes(20f).CopyTo(pose, 4);
            File.WriteAllBytes(Path.Combine(directory.FullName, "Placed.esm"), Join(Record("TES4", 0),
                Record("ACTI", 0x801, Field("SCRI", BitConverter.GetBytes(0x802u))), Record("STAT", 0x803), Record("NPC_", 0x806, Field("ACBS", new byte[24])), Record("ACTI", 0x804, Field("EDID", Text("Thing")), Field("SCRI", BitConverter.GetBytes(0x805u))),
                Record("SCPT", 0x802, Field("SCHR", header), Field("SLSD", first), Field("SCVR", Text("made")), Field("SLSD", second), Field("SCVR", Text("count")), Field("SCRO", BitConverter.GetBytes(0x804u)),
                    Field("SCTX", Text("ref made\nshort count\nbegin GameMode\nif count == 0\nset made to PlaceAtMe Thing 3 100 1\nmade.Disable\nset count to 1\nendif\nend\nbegin OnLoad\nset count to PlaceAtReticle Thing 1 0 500\nend"))),
                Record("SCPT", 0x805, Field("SCHR", own), Field("SLSD", beats), Field("SCVR", Text("beats")), Field("SCTX", Text("short beats\nbegin GameMode\nset beats to beats + 1\nend"))),
                Record("CELL", 0x810, Field("DATA", [1])),
                Group(0x810, Record("REFR", 0x900, Field("EDID", Text("Marker")), Field("NAME", BitConverter.GetBytes(0x801u)), Field("DATA", pose)))));
            IReadOnlyList<FalloutPlacedAtRuntime> kept;
            FalloutReferenceSnapshot[] states;
            uint made;
            using (var records = FalloutPluginStack.Load(directory.FullName, ["Placed.esm"]))
            {
                using var world = new FalloutReferenceWorld(records);
                var cell = FalloutCellSceneReader.Read(records, Key(0x810));
                world.LoadCell(cell);
                var scripts = new FalloutReferenceScripts(records, world, new(records), new((_, _) => false, _ => { }));
                var run = scripts.Dispatch(Key(0x900), "GameMode");
                made = (uint)world.Get(Key(0x900)).Read(1);
                kept = world.CapturePlacedAtRuntime();
                Check(run.Error is null && kept.Count == 3 && made >= FalloutPlacedAtRuntime.First && kept.Select(one => one.Id).Distinct().Count() == 3, "Three things were not placed: " + run.Error);
                var named = FalloutScriptValue.Form(made).FormKey(records);
                Check(records.RuntimeFormId(named) == made && !world.IsEnabled(named), "A script cannot name what it placed.");
                var arrival = world.CompareResidency(cell, .0142875f, null, null);
                var scene = arrival.Scene;
                var there = scene.References.Where(one => FalloutPluginStack.IsPlaced(one.FormKey)).ToArray();
                Check(there.Length == 3 && there.All(one => one.Base == Key(0x804) && one.Cell == Key(0x810) && scene.BaseObjects.ContainsKey(one.Base)), "The cell does not hold what was placed in it.");
                Check(there.Select(one => (one.Position[0], one.Position[1])).Distinct().Count() == 3 && there.Any(one => Math.Abs(one.Position[0] - 10) < .01f && Math.Abs(one.Position[1] + 80) < .01f), "Distance and direction were not kept.");
                world.FollowResidency(arrival);
                foreach (var one in there) if (world.IsEnabled(one.FormKey)) Check(scripts.Dispatch(one.FormKey, "GameMode").Error is null && world.Get(one.FormKey).Read(1) == 1, "What was placed does not run its own script.");
                states = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!;
                kept = JsonSerializer.Deserialize<FalloutPlacedAtRuntime[]>(JsonSerializer.Serialize(kept))!;
                // A place somebody points at: nothing there, too far, and there.
                float asked = 0;
                world.Reticle = reach =>
                {
                    asked = reach;
                    return null;
                };
                Check(scripts.Dispatch(Key(0x900), "OnLoad").Error is null && world.Get(Key(0x900)).Read(2) == 0 && asked == 500 && world.CapturePlacedAtRuntime().Count == 3, "Pointing at the sky put something there.");
                world.Reticle = _ => new(Key(0x810), [40, 50, 60], [0, 0, 0]);
                var pointed = scripts.Dispatch(Key(0x900), "OnLoad");
                Check(pointed.Error is null && world.Get(Key(0x900)).Read(2) == 1 && world.CapturePlacedAtRuntime().Single(one => kept.All(old => old.Id != one.Id)).Position.SequenceEqual([40f, 50f, 60f]), "Nothing was put where somebody pointed: " + pointed.Error);
            }
            using var cold = FalloutPluginStack.Load(directory.FullName, ["Placed.esm"]);
            using var later = new FalloutReferenceWorld(cold);
            Reject(() => FalloutScriptValue.Form(made).FormKey(cold));
            later.RestorePlacedAtRuntime(kept);
            later.Restore(states);
            later.ValidateValueHandles();
            var again = later.ComposeResidency(FalloutCellSceneReader.Read(cold, Key(0x810)), .0142875f);
            var stands = again.References.Where(one => FalloutPluginStack.IsPlaced(one.FormKey)).ToArray();
            Check(stands.Length == 3 && stands.Count(one => !later.IsEnabled(one.FormKey)) == 1 && stands.Count(one => later.Get(one.FormKey).Read(1) == 1) == 2 && later.CapturePlacedAtRuntime().Count == 3, "A save lost what was placed.");
            Reject(() => cold.AddPlaced(kept[0] with { Base = Key(0x803) }));
            Reject(() => later.Place(Key(0x804), new(Key(0x810), [float.NaN, 0, 0], [0, 0, 0])));
            Check(later.CapturePlacedAtRuntime().Count == 3, "A refused placement left something behind.");
            foreach (var (asked, kept4) in new[] { (2d, 2), (4d, 4), (7d, 4), (-1d, 4) })
            {
                var id = later.PlaceLeveledActor(Key(0x806), new(Key(0x810), [0, 0, 0], [0, 0, 0]), asked);
                Check(later.CapturePlacedAtRuntime().Single(one => one.Id == id).Difficulty == kept4, "A thrown difficulty was not taken as none.");
            }
            Reject(() => later.PlaceLeveledActor(Key(0x806), new(Key(0x810), [0, 0, 0], [0, 0, 0]), double.NaN));
            Console.WriteLine("PASS placed-at-runtime scripts cell pose save");
        }
        finally { directory.Delete(true); }
    }

    private static FalloutFormKey Key(uint id) => new("Placed.esm", id);
    private static void Check(bool holds, string message)
    {
        if (!holds) throw new InvalidOperationException(message);
    }
    private static void Reject(Action action)
    {
        try { action(); } catch (Exception error) when (error is not NullReferenceException) { return; }
        throw new InvalidOperationException("An invalid placement was accepted.");
    }
    private static byte[] Join(params byte[][] parts) => [.. parts.SelectMany(part => part)];
    private static byte[] Text(string value) => Encoding.ASCII.GetBytes(value + "\0");
    private static byte[] Field(string name, byte[] data) => Join(Encoding.ASCII.GetBytes(name), BitConverter.GetBytes((ushort)data.Length), data);
    private static byte[] Record(string name, uint id, params byte[][] fields)
    {
        var data = Join(fields);
        return Join(Encoding.ASCII.GetBytes(name), BitConverter.GetBytes(data.Length), new byte[4], BitConverter.GetBytes(id), new byte[8], data);
    }
    private static byte[] Group(uint cell, params byte[][] records)
    {
        var data = Join(records);
        return Join(Encoding.ASCII.GetBytes("GRUP"), BitConverter.GetBytes(data.Length + 24), BitConverter.GetBytes(cell), BitConverter.GetBytes(6), new byte[8], data);
    }
}
