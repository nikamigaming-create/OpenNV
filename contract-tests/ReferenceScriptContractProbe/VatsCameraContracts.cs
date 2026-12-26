using System.Buffers.Binary;
using System.Text;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

/// <summary>Which view an aimed attack gets, how long it stays and how slow time goes, and which special blows are offered.</summary>
internal static class VatsCameraContracts
{
    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-vats-camera-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            uint next = 0x700;
            byte[] Setting(string name, float value) => Record("GMST", next++, Field("EDID", Text(name)), Field("DATA", BitConverter.GetBytes(value)));
            byte[] Words(string name, string value) => Record("GMST", next++, Field("EDID", Text(name)), Field("DATA", Text(value)));
            byte[] Shot(uint id, uint moment, uint location, uint target, uint flags, float[] numbers) => Record("CAMS", id, Field("MODL", Text($"Cameras\\{id:x}.nif")),
                Field("DATA", [.. new[] { moment, location, target, flags }.SelectMany(BitConverter.GetBytes), .. numbers.SelectMany(BitConverter.GetBytes)]));
            byte[] Way(uint id, uint parent, uint previous, byte[][] conditions, params uint[] shots) => Record("CPTH", id,
                [.. conditions.Select(condition => Field("CTDA", condition)), Field("ANAM", [.. BitConverter.GetBytes(parent), .. BitConverter.GetBytes(previous)]), Field("DATA", [0]), .. shots.Select(shot => Field("SNAM", BitConverter.GetBytes(shot)))]);
            static byte[] Condition(ushort function, uint first, uint second, float value)
            {
                var result = new byte[28];
                BinaryPrimitives.WriteSingleLittleEndian(result.AsSpan(4), value);
                BinaryPrimitives.WriteUInt16LittleEndian(result.AsSpan(8), function);
                BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(12), first);
                BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(16), second);
                return result;
            }
            var special = new byte[20];
            BinaryPrimitives.WriteSingleLittleEndian(special.AsSpan(4), 50);
            BinaryPrimitives.WriteSingleLittleEndian(special.AsSpan(8), 1.25f);
            BinaryPrimitives.WriteSingleLittleEndian(special.AsSpan(12), 30);
            var blade = new byte[204];
            blade[164] = 98;
            File.WriteAllBytes(Path.Combine(directory, "Views.esm"), [.. Record("TES4", 0, Field("HEDR", [.. BitConverter.GetBytes(1.34f), .. new byte[8]])),
                .. Setting("fGroundAttackVatsMultiplier", 2), .. Setting("fUpperCutThreshold", 50), .. Setting("fUpperCutAPCost", 20), .. Setting("fUpperCutVatsMultiplier", 1.15f), .. Setting("fCrossThreshold", 75),
                .. Setting("fCrossAPCost", 21), .. Setting("fCrossVatsMultiplier", 1.1f), .. Setting("fActionPointsPowerAttackMult", 1.5f),
                .. Words("sVatsUnarmedAttack1", "Up"), .. Words("sVatsUnarmedAttack2", "Across"), .. Words("sVatsUnarmedAttackGround", "Down"),
                .. Shot(0x800, 0, 0, 2, 2, [1, 1, .25f, 2, .5f, 0]), .. Shot(0x801, 1, 1, 2, 3, [1, 1, .1f, 0, 0, 0]), .. Shot(0x802, 2, 2, 2, 2, [2, .5f, .4f, 1.5f, 1]), .. Shot(0x803, 0, 0, 2, 8, [0, 0, 0, 0, 0, 0]),
                .. Way(0x810, 0, 0, [Condition(408, 7, 0, 1)]),
                .. Way(0x812, 0x810, 0x811, [], 0x800, 0x801, 0x802), .. Way(0x811, 0x810, 0, [Condition(408, 11, 0, 1)], 0x802),
                .. Way(0x813, 0, 0x814, [], 0x803), .. Way(0x814, 0, 0x810, [Condition(9999, 0, 0, 1)], 0x800),
                .. Record("WEAP", 0x820, Field("EDID", Text("Fists")), Field("DNAM", new byte[204])),
                .. Record("WEAP", 0x821, Field("EDID", Text("Blade")), Field("DNAM", blade), Field("VATS", special), Field("VANM", Text("Long Cut"))),
                .. Record("PERK", 0x822, Field("EDID", Text("Trick")), Field("FULL", Text("Charge")), Field("DATA", [0, 1, 1, 1, 0]), Field("PRKE", [2, 0, 0]), Field("DATA", [(byte)FalloutPerkPoint.ForwardMove, 0, 1]))]);
            using var records = FalloutPluginStack.Load(directory, ["Views.esm"]);
            FalloutFormKey Key(uint id) => new("Views.esm", id);
            var paths = FalloutCameraPaths.Of(records);
            Require(paths.Roots.Select(path => path.Record.FormKey.ObjectId).SequenceEqual([0x810u, 0x814u, 0x813u]), "The paths at the root are out of order.");
            var facts = new FalloutCameraFacts(Key(0x821), Key(0x822), 26, 1, 1, 300, true, false, false, false, false, new(320, 128), new(0, 0), new(64, 64), new(0, 0));
            (FalloutCameraPaths.Path Path, IReadOnlyList<FalloutCameraShot> Shots)? Choose(FalloutCameraFacts about, Func<FalloutCameraShot, bool> fits) =>
                paths.Choose(condition => about.Answer(condition, records, null, () => .5f) ?? throw new NotSupportedException("nobody knows"), fits);
            Require(Choose(facts, _ => true) is { } common && common.Path.Record.FormKey == Key(0x812) && common.Shots.Count == 3, "An ordinary hit does not get its path.");
            Require(Choose(facts with { Fatal = true }, _ => true) is { } kill && kill.Path.Record.FormKey == Key(0x811), "A killing hit does not get the view of a kill.");
            Require(Choose(facts with { Success = false }, _ => true) is { } miss && miss.Path.Record.FormKey == Key(0x813), "A question that nobody can answer closed more than its own path.");
            Require(Choose(facts, shot => shot.Form != Key(0x800)) is { } narrow && narrow.Shots.Select(shot => shot.Form.ObjectId).SequenceEqual([0x801u, 0x802u]), "A view without room was not left out.");
            Require(Choose(facts, _ => false) is null, "A view was taken where none has room.");
            FalloutCondition Ask(ushort function, uint first = 0, uint second = 0) => new(records.GetEffective(Key(0x810)), 0, 1, function, first, second, 0, 0);
            float? Answer(ushort function, uint first = 0, uint second = 0) => facts.Answer(Ask(function, first, second), records, null, () => .5f);
            Require(Answer(518) == 320 && Answer(525) == 128 && Answer(520) == 64 && Answer(77) == 50 && Answer(408, 4) == 300 && Answer(408, 5, 26) == 1 && Answer(408, 15, 2) == 0 && Answer(300) is null, "The facts of an attack are told wrongly.");

            var shots = Choose(facts, _ => true)!.Value.Shots;
            var hit = shots[2];
            Require(hit is { BetweenPercent: 0, MaximumSeconds: 1.5f, Model: "meshes/cameras/802.nif" } && MathF.Abs(hit.Pace - .2f) < 1e-5f && MathF.Abs(hit.PlayerShare - 4) < 1e-4f, "The slowed time of a hit is wrong.");
            var play = new FalloutCameraPlayback(shots, 20);
            Require(!play.Advance(.3f, FalloutCameraMoment.Fly, false) && play.Index == 0 && play.Pace == .25f, "A view gave way before its shortest time.");
            Require(play.Advance(.3f, FalloutCameraMoment.Fly, false) && play.Index == 1, "The projectile did not get its view.");
            Require(!play.Advance(1, FalloutCameraMoment.Fly, false) && play.Advance(.1f, FalloutCameraMoment.Hit, false) && play.Index == 2, "The hit did not get its view.");
            Require(!play.Advance(.9f, FalloutCameraMoment.Hit, true) && play.Advance(.2f, FalloutCameraMoment.Hit, true) && play.Current is null && play.Pace == 1, "The last view does not end.");
            var held = new FalloutCameraPlayback(shots, 20);
            Require(!held.Advance(2.5f, FalloutCameraMoment.Shoot, false) && held.Waits && held.Pace == 1, "Waiting for a slow shot stays slow.");
            var endless = new FalloutCameraPlayback(shots, 3);
            Require(!endless.Advance(2, FalloutCameraMoment.Shoot, false) && endless.Advance(2, FalloutCameraMoment.Shoot, false) && endless.Current is null, "A view outlives its limit.");

            IReadOnlyList<FalloutVatsMove> Moves(uint weapon, bool fists, float skill, bool lying = false, params FalloutVatsMoves.Taught[] taught) => FalloutVatsMoves.Of(records, Key(weapon), fists, skill, 22, false, lying, taught);
            Require(Moves(0x820, true, 40).Count == 0 && Moves(0x820, true, 60).Single() is { Name: "Up", Cost: 20 } && Moves(0x820, true, 80, lying: true).Select(move => move.Name).SequenceEqual(["Down", "Up", "Across"]), "Bare fists do not have the blows that their skill brings.");
            Require(Moves(0x820, true, 0, false, new FalloutVatsMoves.Taught(FalloutPerkPoint.ForwardMove, "attackcustom1power", 3, false, 0)).Single() is { Name: "Charge", Cost: 33, Share: 3, Action: FalloutVatsAction.SpecialUnarmed }, "A taught move lost its name or its cost.");
            Require(Moves(0x821, false, 49).Count == 0 && Moves(0x821, false, 50).Single() is { Name: "Long Cut", Cost: 30, Share: 1.25f, Group: "attackcustom2power", Action: FalloutVatsAction.SpecialWeapon, Effect: null }, "A weapon's own blow does not follow its record.");
        }
        finally { Directory.Delete(directory, recursive: true); }
        Console.WriteLine("OPENNV_VATS_CAMERA_CONTRACT_PASS order choice kill no-room unanswerable facts pace playback limit special-blows");
    }

    private static byte[] Text(string value) => Encoding.ASCII.GetBytes(value + '\0');

    private static byte[] Field(string signature, byte[] data)
    {
        var result = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(signature, result);
        BinaryPrimitives.WriteUInt16LittleEndian(result.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(result, 6);
        return result;
    }

    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        byte[] data = [.. fields.SelectMany(field => field)];
        var result = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature, result);
        BinaryPrimitives.WriteInt32LittleEndian(result.AsSpan(4), data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(12), id);
        data.CopyTo(result, 24);
        return result;
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }
}
