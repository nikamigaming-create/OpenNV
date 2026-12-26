using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

internal static class CombatAlarmContracts
{
    internal static void Run(FalloutPluginStack records)
    {
        using var world = new FalloutReferenceWorld(records);
        static FalloutFormKey Key(uint id) => new("Actors.esm", id);
        var first = world.Get(Key(0x900));
        var second = world.Get(Key(0x901));
        var unrelated = world.Get(Key(0x902));
        var target = world.Get(Key(0x906));
        var player = records.RuntimeFormKey(0x14);
        first.AttackRandom.Restore(17);
        _ = first.AttackRandom.NextUInt32();
        var consumedAttackRandom = first.AttackRandom.State;
        first.Engagement = new(player, AttackRandomState: consumedAttackRandom);
        second.Engagement = new(player);
        unrelated.Engagement = new(target.Reference);
        target.Engagement = new(first.Reference);
        var stopped = new List<FalloutFormKey>();
        first.StopCombat = () => stopped.Add(first.Reference);
        second.StopCombat = () => stopped.Add(second.Reference);
        var scripts = new FalloutReferenceScripts(records, world, new(records), new((_, _) => false,
            _ => throw new InvalidDataException("Combat-alarm command invented a presentation effect.")));
        void Execute(FalloutFormKey caller, uint script, string command) => scripts.ExecuteProgram(
            records.GetEffective(caller), records.GetEffective(Key(script)),
            FalloutGameModeProgram.Read($"begin GameMode\n{command}\nend"), 0);
        Execute(first.Reference, 0x891, "player.scaonactor");
        if (first.Engagement is not null || second.Engagement is not null || stopped.Count != 2 ||
            unrelated.Engagement?.Target != target.Reference || target.Engagement?.Target != first.Reference)
            throw new InvalidDataException("Combat alarm crossed target ownership or did not retire each current owner.");
        Execute(first.Reference, 0x891, "player.StopCombatAlarmOnActor");
        if (stopped.Count != 2) throw new InvalidDataException("A settled combat alarm repeated its retirement callback.");
        Execute(target.Reference, 0x891, "scaonactor");
        if (unrelated.Engagement is not null || target.Engagement is null)
            throw new InvalidDataException("Implicit combat alarm cleared the target's own unrelated fight.");
        second.Engagement = new(first.Reference);
        Execute(target.Reference, 0x892, "BoundCreature.StopCombatAlarmOnActor");
        if (second.Engagement is not null || target.Engagement is not null)
            throw new InvalidDataException("Explicit combat alarm lost its compiled actor reference.");
        using var cold = new FalloutReferenceWorld(records);
        cold.Restore(JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!);
        if (cold.Get(first.Reference).Engagement is not null || cold.Get(second.Reference).Engagement is not null ||
            cold.Get(target.Reference).Engagement is not null)
            throw new InvalidDataException("Cold state restored a retired fighting flag.");
        if (first.Capture().AttackRandomState != consumedAttackRandom || cold.Get(first.Reference).Capture().AttackRandomState != consumedAttackRandom ||
            first.AttackRandom.NextUInt32() != cold.Get(first.Reference).AttackRandom.NextUInt32())
            throw new InvalidDataException("Combat retirement or cold restoration reset the consumed actor attack stream.");
        var mismatched = first.Capture() with { Engagement = new(player, AttackRandomState: consumedAttackRandom) };
        try
        {
            FalloutReferenceSnapshot.Validate([mismatched]);
            throw new InvalidOperationException("Mismatched attack randomness was accepted.");
        }
        catch (InvalidDataException) { }
        using var invalidRandom = new FalloutReferenceWorld(records);
        try
        {
            invalidRandom.Restore([world.Get(Key(0x903)).Capture() with { AttackRandomState = 1 }]);
            throw new InvalidOperationException("Nonactor reference acquired attack randomness.");
        }
        catch (InvalidDataException) { }
        second.Engagement = new(player);
        foreach (var invalid in new[] { Key(0x903), Key(0x840), Key(0x9030) })
        {
            try
            {
                world.StopCombatAlarmOnActor(invalid);
                throw new InvalidOperationException("Invalid combat-alarm subject was accepted.");
            }
            catch (Exception error) when (error is InvalidDataException or KeyNotFoundException) { }
        }
        if (second.Engagement is null) throw new InvalidDataException("An invalid combat alarm changed a fighting flag.");
        first.Engagement = new(player);
        first.StopCombat = () =>
        {
            if (first.Engagement is not null) throw new InvalidDataException("Combat-end observer saw an active retired fighting flag.");
            first.Engagement = new(target.Reference);
            second.Engagement = new(target.Reference);
        };
        world.StopCombatAlarmOnActor(player);
        if (first.Engagement?.Target != target.Reference || second.Engagement?.Target != target.Reference)
            throw new InvalidDataException("Combat alarm erased a new engagement created by its completion event.");
        using var initiated = new FalloutReferenceWorld(records);
        var initiatingScripts = new FalloutReferenceScripts(records, initiated, new(records), new((_, _) => false,
            _ => throw new InvalidDataException("Script combat invented a presentation effect.")));
        void Start(string command) => initiatingScripts.ExecuteProgram(records.GetEffective(Key(0x906)), records.GetEffective(Key(0x892)),
            FalloutGameModeProgram.Read($"begin GameMode\n{command}\nend"), 0);
        Start("BoundCreature.StartCombat player");
        var started = initiated.Get(first.Reference).Engagement;
        if (started?.Target != player) throw new InvalidDataException("Explicit script combat lost its actor or target.");
        Start("BoundCreature.StartCombat player");
        if (!ReferenceEquals(started, initiated.Get(first.Reference).Engagement))
            throw new InvalidDataException("Repeated combat initiation restarted an existing engagement.");
        var ended = 0;
        initiated.Get(first.Reference).StopCombat = () => ended++;
        initiated.StartCombat(first.Reference, target.Reference);
        if (ended != 1 || initiated.Get(first.Reference).Engagement?.Target != target.Reference)
            throw new InvalidDataException("Turning on somebody else did not end the old fight once and start the new one.");
        initiated.Get(first.Reference).StopCombat = null;
        initiated.StartCombat(first.Reference, player);
        started = initiated.Get(first.Reference).Engagement;
        try
        {
            initiated.StartCombat(second.Reference, second.Reference);
            throw new InvalidOperationException("Self combat was accepted.");
        }
        catch (InvalidDataException) { }
        if (!ReferenceEquals(started, initiated.Get(first.Reference).Engagement) || initiated.Get(second.Reference).Engagement is not null)
            throw new InvalidDataException("Refused combat initiation changed an engagement.");
        using var initiatedCold = new FalloutReferenceWorld(records);
        initiatedCold.Restore(JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(initiated.Capture()))!);
        if (initiatedCold.Get(first.Reference).Engagement?.Target != player)
            throw new InvalidDataException("Scripted combat target did not survive cold restoration.");
        var selfEngagement = initiated.Get(first.Reference).Capture() with { Engagement = new(first.Reference) };
        using var invalidCold = new FalloutReferenceWorld(records);
        try
        {
            invalidCold.Restore([selfEngagement]);
            throw new InvalidOperationException("Restored self combat was accepted.");
        }
        catch (InvalidDataException) { }
        invalidCold.Restore(JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(initiated.Capture()))!);
        if (invalidCold.Get(first.Reference).Engagement?.Target != player)
            throw new InvalidDataException("Refused self combat prevented fresh valid restoration.");
        Console.WriteLine("OPENNV_COMBAT_ALARM_CONTRACT_PASS player=true implicit=true compiledActor=true aliases=true distinctTargets=true onceOnlyRetirement=true cold=true invalidActorAtomic=true completionRetarget=true attackRandomRetiredCold=true invalidAttackRandom=true");
    }
}
