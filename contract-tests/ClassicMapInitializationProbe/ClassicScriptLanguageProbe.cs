using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Source language rules and live item effects, on programs written here rather than owned files.</summary>
internal static class ClassicScriptLanguageProbe
{
    private const int Dude = 1000;
    private const int Actor = 50;
    private const int Crate = 60;
    private const int Coins = 0x40000041;
    private const int Stims = 0x40000042;
    private static readonly ClassicIntProcedureState State = new(new Dictionary<int, int>(), new Dictionary<int, int>(),
        new Dictionary<int, int>(), new Dictionary<int, int>(), new Dictionary<int, int>(), [], null);

    internal static void Run(ClassicIntExpressionContext context)
    {
        context = context with { DudeObject = Dude, SelfObject = Actor, InventoryContract = null, Equipment = new Pack(), Traits = new Dictionary<(int, int, int), int>() };
        Frames(context);
        Operators(context);
        Items(context);
        World(context);
        Rules(context);
        Geometry();
        Personalities();
        Calendar();
        Words(context);
        Console.WriteLine("OPENNV_CLASSIC_SCRIPT_LANGUAGE_PASS frames=true while=true items=true currency=true destroyed=true facing=true sight=true calendar=true rules=true placement=true personalities=true words=true reactions=true");
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }

    private static void Frames(ClassicIntExpressionContext context)
    {
        // caller: local 0 = 30, then add(4, 5) twice. The called procedure has
        // two arguments and an initialized local of its own.
        (ushort, int?)[] call = [(0xc001, 4), (0xc001, 5), (0xc001, -1), (0x800d, null), (0xc001, 2), (0xc001, 1), (0x8005, null)];
        var caller = new List<(ushort, int?)> { (0x802b, null), (0xc001, 30) };
        for (var time = 0; time < 2; time++)
        {
            caller.AddRange(call);
            caller[^5] = (0xc001, Size(caller));
        }
        caller.AddRange([(0x8039, null), (0xc001, 0), (0x8032, null), (0x8039, null), (0x801c, null)]);
        (ushort, int?)[] called = [(0x802b, null), (0xc001, 100), (0xc001, 2), (0x8032, null), (0xc001, 1), (0x8039, null), (0xc001, 2), (0x8031, null),
            (0xc001, 0), (0x8032, null), (0xc001, 1), (0x8032, null), (0x803a, null), (0xc001, 2), (0x8032, null), (0x8039, null),
            (0x800d, null), (0x8019, null), (0x802a, null), (0x8029, null), (0x800c, null), (0x801c, null)];
        // Each call answers 4 - 5 + 101, and the caller still reads its own 30.
        var result = Execute(Program((0, caller.ToArray()), (2, called)), context, World());
        Require(result.State.ValueStack[^1] == 100 + 100 + 30, "A called procedure shared or lost its caller's locals or arguments.");
        // Shipped programs call a procedure with fewer arguments than it declares. The caller's count is what counts.
        Require(Execute(Program((0, caller.ToArray()), (1, called)), context, World()).State.ValueStack[^1] == 100 + 100 + 30, "A procedure ran by its declared arguments instead of those it was called with.");
        Refuse(Program((0, [(0x802b, null), (0xc001, 20), (0x800d, null), (0xc001, 9), (0xc001, 1), (0x8005, null), (0x801c, null)]), (9, called)), context, World(), "call-arguments");
        Refuse(Program((0, [(0x802b, null), (0xc001, 3), (0x8032, null), (0x801c, null)])), context, World(), "procedure-local-index");
    }

    private static int Size(IEnumerable<(ushort Opcode, int? Operand)> rows) => rows.Sum(row => row.Operand is null ? 2 : 6);

    private static void Operators(ClassicIntExpressionContext context)
    {
        // while (local < 5) local += 2
        (ushort, int?)[] loop = [(0x802b, null), (0xc001, 0), (0xc001, 72), (0xc001, 0), (0x8032, null), (0xc001, 5), (0x8037, null), (0x8030, null),
            (0xc001, 0), (0x8032, null), (0xc001, 2), (0x8039, null), (0xc001, 0), (0x8031, null), (0xc001, 14), (0x8004, null), (0xc001, 0), (0x8032, null), (0x801c, null)];
        var exit = Size(loop[..16]);
        loop[2] = (0xc001, exit);
        Require(Execute(Program((0, loop)), context, World()).State.ValueStack.SequenceEqual([6, 6]), "A while loop left its exit address or ran the wrong number of times.");
        Require(Top(context, World(), (0xc001, 5), (0xc001, 10), (0x8041, null)) == 15, "Bitwise or changed.");
        Require(Top(context, World(), (0xc001, 20100), (0xc001, 20103), (0x80d2, null)) == ClassicHexGrid.Distance(20100, 20103), "Tile distance changed.");
        Require(Top(context, World(), (0xc001, -1), (0xc001, 20103), (0x80d2, null)) == 9999, "A missing tile has a distance.");
        Require(Top(context, World(), (0xc001, 1), (0xc001, Actor), (0xc001, 666), (0x80f3, null)) == 1, "A visible object reads as hidden.");
        Require(Top(context, World(), (0xc001, Crate), (0x80c8, null)) == 0 && Top(context, World(), (0xc001, Actor), (0x80c8, null)) == 1, "Object type changed.");
        // Columns 100 to 104, rows 100 to 102; its corners in source order.
        int Inside(int tile) => Top(context, World(), (0xc001, 20104), (0xc001, 20100), (0xc001, 20504), (0xc001, 20500), (0xc001, tile), (0x80cf, null));
        Require(Inside(20104) == 1 && Inside(20302) == 1 && Inside(20500) == 1 && Inside(20505) == 0 && Inside(20702) == 0 && Inside(-1) == 0, "The tile area test changed.");
        var hurt = Execute(Program((0, [(0xc001, Actor), (0xc001, 0x0c), (0x8127, null), (0xc001, Actor), (0xc001, 0x800004), (0x8127, null), (0x801c, null)])), context, World());
        Require(hurt.WorldObjects.TraitAssignments.Single() == new ClassicIntTraitAssignment(Actor, 1, ClassicIntInjury.Trait, 8), "Injuries did not add up or heal.");
        Refuse(Program((0, [(0xc001, Actor), (0xc001, 0x80), (0x8127, null), (0x801c, null)])), context, World(), "unsupported-injury-80");
        Require(Top(context, World(), (0xc001, 7), (0xc001, 0), (0x803d, null)) == 0, "A remainder by zero did not come out empty.");
        Refuse(Program((0, [(0xc001, 7), (0xc001, 0), (0x803c, null), (0x801c, null)])), context, World(), "division-by-zero");
        Require(Top(context with { DaysSinceVisited = -1 }, World(), (0x811b, null)) == -1, "A map without an earlier visit has a visit age.");
        Require(Execute(Program((0, [(0xc001, Crate), (0xc001, 1), (0xc001, 6), (0xc001, 38), (0x8102, null), (0x801c, null)])), context with { VoidCritterAddTrait = true }, World())
            .WorldObjects.TraitAssignments.Count == 0, "A container joined a team.");
    }

    private static void Items(ClassicIntExpressionContext context)
    {
        Require(Top(context, World(), (0xc001, Dude), (0xc001, 40), (0x80ba, null)) == 3, "Carried items were counted wrongly.");
        Require(Top(context, World(), (0xc001, Dude), (0xc001, 40), (0x810d, null)) == Stims, "Carried item lookup lost its handle.");
        // Take two of three and hand them over.
        var given = Execute(Program((0, [(0xc001, Dude), (0xc001, Stims), (0xc001, 2), (0x8117, null), (0x801a, null),
            (0xc001, Actor), (0xc001, Stims), (0xc001, 2), (0x8116, null), (0xc001, Actor), (0xc001, 40), (0x80ba, null), (0x801c, null)])), context, World());
        var held = given.WorldObjects.HeldItems[Stims];
        Require(given.State.ValueStack[^1] == 2 && held[Dude] == 1 && held[Actor] == 2 && held.GetValueOrDefault(0) == 0, "A partial transfer lost or copied items.");
        // More cannot arrive than left.
        var short1 = Execute(Program((0, [(0xc001, Dude), (0xc001, Stims), (0x80d9, null), (0xc001, Actor), (0xc001, Stims), (0xc001, 2), (0x8116, null), (0x801c, null)])),
            context, World()).WorldObjects.HeldItems[Stims];
        Require(short1[Dude] == 2 && short1[Actor] == 1 && short1.GetValueOrDefault(0) == 0, "Handing over more than was taken made new items.");
        // Removing then destroying takes only the removed one.
        var used = Execute(Program((0, [(0xc001, Dude), (0xc001, Stims), (0x80d9, null), (0xc001, Stims), (0x80f4, null), (0x801c, null)])), context, World());
        Require(used.WorldObjects.HeldItems[Stims] is var after && after[Dude] == 2 && after[0] == 1, "Using one item consumed its whole stack.");
        var spent = Execute(Program((0, [(0xc001, Dude), (0xc001, -30), (0x8139, null), (0x801a, null), (0xc001, Dude), (0xc001, 5), (0x8139, null), (0x801a, null),
            (0xc001, Dude), (0x8138, null), (0x801c, null)])), context, World());
        Require(spent.State.ValueStack[^1] == 75 && spent.WorldObjects.HeldItems[Coins][Dude] == 70 && spent.WorldObjects.CurrencyGrants[Dude] == 5, "Currency did not add up.");
        var poor = Execute(Program((0, [(0xc001, Dude), (0xc001, -101), (0x8139, null), (0x801c, null)])), context, World());
        Require(poor.State.ValueStack[^1] == -1 && poor.WorldObjects.HeldItems.Count == 0, "A purchase went through without the money.");
    }

    private static void World(ClassicIntExpressionContext context)
    {
        var timers = ClassicIntTimerState.Initial;
        foreach (var (target, parameter) in new[] { (Actor, 1), (Actor, 2), (Crate, 1) }) timers = ClassicIntTimerOwner.Schedule(timers, target, 10, parameter);
        var world = World() with { Timers = timers };
        var gone = Execute(Program((0, [(0xc001, Actor), (0x80f4, null), (0x801c, null)])), context, world).WorldObjects;
        Require(gone.Destroyed.SequenceEqual([Actor]) && !gone.Objects[Actor].Visible && gone.Timers.Pending.Single().TargetHandle == Crate, "A destroyed object stayed in the world.");
        Refuse(Program((0, [(0xc001, Dude), (0x80f4, null), (0x801c, null)])), context, world, "destroyed-object-effects-owner");
        var cleared = Execute(Program((0, [(0xc001, 100), (0xc001, Actor), (0xc001, 1), (0xc001, 0), (0x80e1, null), (0x801c, null)])), context, world).WorldObjects.Timers.Pending;
        Require(cleared.Count == 2 && !cleared.Any(row => row.TargetHandle == Actor && row.FixedParameter == 1), "Clearing one kind of event touched another.");
    }

    private static void Rules(ClassicIntExpressionContext context)
    {
        // Lookups that find nothing answer with nothing instead of stopping the script.
        Require(Top(context, World(), (0xc001, 20104), (0xc001, 0), (0xc001, 7), (0x80a7, null)) == Crate &&
            Top(context, World(), (0xc001, 20105), (0xc001, 0), (0xc001, 7), (0x80a7, null)) == 0, "Looking for an object on a hex changed.");
        Require(Top(context, World(), (0xc001, 0), (0x8100, null)) == -1, "No object has a prototype.");
        Require(Top(context, World(), (0xc001, 9), (0x80c3, null)) == 0, "An undeclared map variable is not zero.");
        Require(Top(context, World(), (0xc001, 40000), (0xc001, 1), (0xc001, 1), (0x80d5, null)) == -1, "A hex outside the map has a neighbour.");

        // Known facts come before the campaign's answer, and an unknown rule stays an error.
        var asked = context with { MetaruleValues = new Dictionary<(int, int), int> { [(14, 0)] = 1 }, Metarule = (rule, argument) => rule == 17 ? argument + 1 : null, WorldRule = (rule, first, _) => rule == 110 ? first : null };
        Require(Top(asked, World(), (0xc001, 14), (0xc001, 0), (0x810b, null)) == 1 && Top(asked, World(), (0xc001, 17), (0xc001, 4), (0x810b, null)) == 5, "A campaign fact was answered by the wrong owner.");
        Refuse(Program((0, [(0xc001, 99), (0xc001, 0), (0x810b, null), (0x801c, null)])), asked, World(), "metarule");
        Require(Top(asked, World(), (0xc001, 110), (0xc001, 1), (0xc001, 0), (0xc001, 0), (0x80e1, null)) == 1, "A world fact was lost.");
        Refuse(Program((0, [(0xc001, 199), (0xc001, 0), (0xc001, 0), (0xc001, 0), (0x80e1, null), (0x801c, null)])), asked, World(), "unsupported-metarule3-199");

        // Requests are recorded for their owner, never applied by the interpreter.
        var requests = Execute(Program((0, [(0xc001, 31), (0xc001, 0), (0x810b, null), (0xc001, 42), (0xc001, Actor), (0x810b, null), (0xc001, 43), (0xc001, Actor), (0x810b, null),
            (0xc001, 52), (0xc001, 7), (0x810b, null), (0xc001, 53), (0xc001, 0), (0x810b, null), (0x801c, null)])), context, World());
        var effects = requests.WorldObjects.Effects;
        Require(effects.CarGiven && effects.CarCargo == 7 && effects.Drops.SequenceEqual([Actor]) && effects.Wields[Actor] == 0 && requests.State.ValueStack[^1] == 7, "A campaign request was lost.");

        // Everyone on one hex, one after the other.
        var crowd = World();
        crowd = crowd with { Objects = new Dictionary<int, ClassicIntWorldObject>(crowd.Objects) { [51] = new(51, 0x01000006, 20102, 0, true), [52] = new(52, 0x01000006, 20102, 0, false) } };
        int Next(int after) => Top(context, crowd, (0xc001, 106), (0xc001, 20102), (0xc001, 0), (0xc001, after), (0x80e1, null));
        Require(Next(0) == Actor && Next(Actor) == 51 && Next(51) == 0, "Characters on a hex were skipped or repeated.");

        // Someone standing on the wanted hex sends the newcomer to one beside it.
        ClassicIntMovement[] Placed(Func<int, int, int, bool> free) => [.. Execute(Program((0, [(0xc001, Actor), (0xc001, 20100), (0xc001, 0), (0x80ff, null), (0x801a, null), (0x801c, null)])),
            context with { CanPlaceActor = free }, World()).WorldObjects.Movements];
        Require(Placed((_, tile, _) => tile != 20100) is [{ DestinationElevation: 0 } moved] && ClassicHexGrid.Distance(moved.DestinationTile, 20100) == 1, "An occupied hex took a second character.");
        Require(Placed((_, _, _) => false).Length == 0, "A character was placed where there is no room.");
    }

    private static void Personalities()
    {
        var packets = ClassicAiPacket.Read(System.Text.Encoding.Latin1.GetBytes("[Guard]\npacket_num=3\naggression=60 ; loud\nhurt_too_much=blind, crippled_legs\nchem_use=Clean\n[Broken]\naggression=1\n[Rat]\npacket_num=9\n"));
        Require(packets.Count == 2 && packets[3].Number("aggression") == 60 && packets[3].Text("chem_use") == "clean" && packets[9].Number("aggression", 5) == 5 &&
            packets[3].Unbearable == (ClassicHitFlags.Blind | ClassicHitFlags.LeftLeg | ClassicHitFlags.RightLeg), "A combat personality was misread.");
    }

    private static void Geometry()
    {
        const int center = 100 * 200 + 100;
        for (var rotation = 0; rotation < 6; rotation++)
            Require(ClassicMapProjection.RotationToward(center, ClassicHexGrid.Neighbor(center, rotation)) == rotation, $"Facing {rotation} disagrees with the hex grid.");
        Require(ClassicMapProjection.InPlayfield(center, center + 5) && !ClassicMapProjection.InPlayfield(center, center + 40), "The authored view changed size.");
        Require(ClassicSight.Range(6, true, false) == 30 && ClassicSight.Range(6, false, false) == 6 && ClassicSight.Range(6, false, true) == 12, "Perception range changed.");
        Require(ClassicSight.InFront(0, 5) && ClassicSight.InFront(5, 0) && !ClassicSight.InFront(0, 3) && !ClassicSight.InFront(1, 3), "The visible arc changed.");
        foreach (var target in new[] { center + 7, center - 1400, center + 2611, center - 3390 })
        {
            var line = ClassicSight.Line(center, target);
            Require(line[0] == center && line[^1] == target && line.Count > ClassicHexGrid.Distance(center, target) && line.Count <= 2 * ClassicHexGrid.Distance(center, target) + 1 &&
                line.Zip(line.Skip(1)).All(pair => ClassicHexGrid.Distance(pair.First, pair.Second) == 1), $"The sight line to {target} is broken.");
        }
    }

    private static void Calendar()
    {
        var clock = new ClassicIntTimerContract(10);
        const int day = 864000;
        Require(ClassicIntCalendar.Date("fallout-1", clock, 0) == (2161, 12, 5) && ClassicIntCalendar.Date("fallout-1", clock, 27 * day) == (2162, 1, 1) &&
            ClassicIntCalendar.Date("fallout-2", clock, day - 1) == (2241, 7, 25) && ClassicIntCalendar.Date("fallout-2", clock, 7 * day) == (2241, 8, 1), "The campaign calendar changed.");
    }

    private static ClassicIntWorldObjectState World() => ClassicIntWorldObjectState.Empty with
    {
        Objects = new Dictionary<int, ClassicIntWorldObject>
        {
            [Dude] = new(Dude, 0x01000000, 20100, 0, true),
            [Actor] = new(Actor, 0x01000005, 20102, 0, true),
            [Crate] = new(Crate, 7, 20104, 0, true)
        }
    };

    /// <summary>Words a script joins keep the recordings of the lines they came from, and what is said moves the speaker's mood.</summary>
    private static void Words(ClassicIntExpressionContext context)
    {
        var messages = new ClassicNativeScriptMessages(path => System.Text.Encoding.Latin1.GetBytes(path == "scripts/scripts.lst"
            ? "speaker.int" : "{100}{first}{Good}\r\n{101}{second}{morning}\r\n{102}{}{friend}"));
        var world = World() with { DialogueSystemEntered = true, DialogueStart = new(1, Actor, (int)ClassicMood.Neutral, -1, -1) };
        (ushort, int?)[] line(int id) => [(0xc001, 1), (0xc001, id), (0x8105, null)];
        (ushort, int?)[] rows = [(0xc001, 1), .. line(100), (0x9001, 4), (0x8039, null), .. line(101), (0x8039, null), (0x811e, null),
            (0xc001, -1), (0x80e0, null), (0x801c, null)];
        var program = Program((0, rows)) with { StringReferences = new Dictionary<int, string> { [4] = " " } };
        var said = Execute(program, context with { MessageSource = messages }, world).WorldObjects;
        var reply = said.DialogueReplies.Single();
        var heard = messages.Spoken(reply.MessageList, reply.MessageId, reply.Composed);
        Require(heard.Text == "Good morning", "A script's own words between two lines were lost.");
        Require(heard.VoiceCue == "first" && heard.LaterCues.SequenceEqual(["second"]), "Joined lines lost their recordings.");
        Require(said.DialogueStart!.Mood == (int)ClassicMood.Good, "A reaction did not move the mood.");
    }

    private static int Top(ClassicIntExpressionContext context, ClassicIntWorldObjectState world, params (ushort, int?)[] rows) =>
        Execute(Program((0, [.. rows, (0x801c, null)])), context, world).State.ValueStack[^1];

    private static ClassicIntProcedureResult Execute(ClassicIntProgram program, ClassicIntExpressionContext context, ClassicIntWorldObjectState world) =>
        ClassicIntProcedureVm.Execute(program, "p0", State, context, world, null, 500);

    private static void Refuse(ClassicIntProgram program, ClassicIntExpressionContext context, ClassicIntWorldObjectState world, string reason)
    {
        try { _ = Execute(program, context, world); }
        catch (InvalidOperationException error) when (error.Message.Contains(reason, StringComparison.Ordinal)) { return; }
        throw new InvalidOperationException($"A script passed without {reason}.");
    }

    private static ClassicIntProgram Program(params (int Arguments, (ushort Opcode, int? Operand)[] Rows)[] source)
    {
        var offset = 0;
        var procedures = source.Select((entry, index) =>
        {
            var start = offset;
            var instructions = entry.Rows.Select(row =>
            {
                var result = new ClassicIntInstruction(offset, row.Opcode, row.Operand);
                offset += row.Operand is null ? 2 : 6;
                return result;
            }).ToArray();
            return new ClassicIntProcedure("p" + index, start, null, instructions) { ArgumentCount = entry.Arguments };
        }).ToArray();
        return new("synthetic-language", procedures, procedures.ToDictionary(row => row.Name), procedures.SelectMany(row => row.Instructions).ToDictionary(row => row.Offset),
            new Dictionary<int, string>(), new Dictionary<int, string>());
    }

    private sealed class Pack : IClassicIntEquipment
    {
        private static readonly Dictionary<int, (int Pid, int Quantity)> Items = new() { [Coins] = (41, 100), [Stims] = (40, 3) };
        public int ReadSlot(int owner, int slot) => 0;
        public int ItemSubtype(int pid) => 5;
        public IReadOnlyList<ClassicIntInventoryEntry> Carried(int owner, int pid) => owner != Dude ? [] :
            Items.Where(row => row.Value.Pid == pid).Select(row => new ClassicIntInventoryEntry(Dude, row.Key, row.Value.Quantity)).ToArray();
        public ClassicIntWorldObject? Find(int handle) => Items.TryGetValue(handle, out var item) ? new(handle, item.Pid, -1, 0, false) : null;
        public ClassicIntHeldItem? Held(int handle) => Items.TryGetValue(handle, out var item) ? new(Dude, item.Quantity) : null;
    }
}
