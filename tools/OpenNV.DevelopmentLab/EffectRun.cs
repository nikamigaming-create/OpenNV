using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;

// Has a player take every chem, food and drink, receive every spell, carry every ability and learn every perk of the loaded game,
// with and without the hard way, and lists what is refused and why.
internal static class EffectRun
{
    internal static int Run(FalloutPluginStack records)
    {
        var refused = new SortedDictionary<string, List<string>>(StringComparer.Ordinal);
        int tried = 0, faults = 0;
        void Try(string kind, FalloutPluginRecord record, Action action)
        {
            tried++;
            try { action(); }
            catch (Exception error)
            {
                faults++;
                var reason = kind + ": " + System.Text.RegularExpressions.Regex.Replace(error.GetType().Name + " " + error.Message, @"\S+\.es[mp]:[0-9a-fA-F]+", "*");
                if (!refused.TryGetValue(reason, out var list))
                {
                    refused.Add(reason, list = []);
                    if (Environment.GetEnvironmentVariable("OPENNV_RUN_STACK") is not null) list.Add(string.Join(" < ", (error.StackTrace ?? "").Split('\n').Take(6).Select(line => line.Trim()[3..].Split('(')[0].Split('.')[^1])));
                }
                list.Add(Name(record));
            }
        }
        static string Name(FalloutPluginRecord record) => record.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID").Data is { IsEmpty: false } text ? FalloutDialogueTopic.Text(text.Span) : record.FormKey.ToString();
        var player = records.RuntimeFormKey(7);
        var body = FalloutBodyPartData.Read(records.GetEffective(records.RuntimeFormKey(0x1d)));
        foreach (var hard in records.EffectiveRecords("DEHY").Any() ? new[] { false, true } : [false])
        {
            Action steady = () => { };
            (FalloutPlayerIngestibles Owner, FalloutPlayerInventory Bag, FalloutPlayerVitals Vitals) Fresh()
            {
                var values = new FalloutPlayerActorValues(records);
                var bag = new FalloutPlayerInventory();
                var globals = FalloutGlobalState.Read(records);
                var skills = new FalloutPlayerSkills(records, () => values.BaseSpecial, _ => false, () => [], globals, bag, player, () => FalloutNpcRace(records, player), () => hard, null, values);
                values.BindConstantModifiers(skills.Modifiers);
                var vitals = FalloutPlayerVitals.FromActorValues(records, values);
                vitals.Damage(60);
                values.BindFatigueLevel(() => vitals.State.Level);
                // The scripts themselves are run line by line by the other check; here their blocks are only read and called in order.
                var scripts = new FalloutDeliveredEffects(records, (_, _, _, _) => { }, null);
                var self = records.RuntimeFormKey(0x14);
                var weapon = records.EffectiveRecords("WEAP").First(record => record.ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span[0] == 1).FormKey;
                var owner = new FalloutPlayerIngestibles(records, bag, vitals, body, skills.Value, skills.HasPerk, () => hard, values,
                    new(_ => 1, (source, effects) => scripts.Prepare(self, self, source, effects), () => 0, (_, value) => value, _ => { }, () => weapon));
                skills.Timed = owner.Modifiers;
                skills.States = owner.States;
                skills.Needs = value => (float)owner.Need(value);
                skills.World = _ => 1;
                vitals.Extra = skills.Extra;
                steady = () =>
                {
                    owner.Steady(skills.SteadyChanges(), 5);
                    _ = vitals.State;
                    foreach (var value in Enumerable.Range(0, 77).Where(value => value is not (0 or 1 or 2 or 3 or 4 or 23 or 24 or (>= 25 and <= 31) or 33 or 44 or 54 or 46))) _ = skills.Value(value);
                    scripts.Advance(5);
                    scripts.Advance(100000);
                };
                return (owner, bag, vitals);
            }
            foreach (var record in new[] { "ALCH", "INGR" }.SelectMany(records.EffectiveRecords))
                Try((hard ? "hard " : "") + "take", record, () =>
                {
                    var (owner, bag, _) = Fresh();
                    bag.Add(records, record.FormKey, 1, 1, true);
                    owner.Prepare(record.FormKey).Commit();
                    owner.Advance(5);
                    steady();
                    owner.Advance(100000);
                    owner.Want(5, false, 30);
                    owner.Want(5, true, 30);
                    steady();
                    if (owner.Capture().Effects.Count != 0) throw new InvalidOperationException("Something never ends.");
                });
            foreach (var record in records.EffectiveRecords("SPEL"))
            {
                var type = BinaryPrimitives.ReadUInt32LittleEndian(record.ReadSubrecords().Single(field => field.Signature == "SPIT").Data.Span);
                if (type is 4 or 1 or 10)
                {
                    if (!hard) Try("ability " + type, record, () => new FalloutAbilityModifiers(records).ConstantModifiers(record.FormKey));
                }
                else Try((hard ? "hard " : "") + "spell " + type, record, () =>
                {
                    var (owner, _, _) = Fresh();
                    owner.PrepareActorEffect(record.FormKey).Commit();
                    owner.Advance(5);
                    steady();
                    owner.Advance(100000);
                });
            }
        }
        foreach (var kind in new[] { "RADS", "DEHY", "HUNG", "SLPD" })
            foreach (var stage in FalloutBodilyStage.Read(records, kind))
                Try("stage " + kind, records.GetEffective(stage.Form), () =>
                {
                    if (stage.Spell is { } spell) _ = new FalloutAbilityModifiers(records).ConstantModifiers(spell);
                });
        PerkRun.Run(records, Try);
        ChallengeRun.Run(records, Try);
        DialogueRun.Run(records);
        foreach (var record in records.EffectiveRecords("ENCH"))
            if (BinaryPrimitives.ReadUInt32LittleEndian(record.ReadSubrecords().Single(field => field.Signature == "ENIT").Data.Span) == 3) Try("worn", record, () => new FalloutAbilityModifiers(records).ConstantModifiers(record.FormKey));
        foreach (var (reason, names) in refused.OrderByDescending(row => row.Value.Count)) Console.WriteLine($"{names.Count,5} {reason} | {string.Join(' ', names.Take(6))}");
        // Which kinds of effect and which values the game uses at all.
        var used = new Dictionary<string, int>();
        foreach (var record in new[] { "ALCH", "INGR", "SPEL", "ENCH" }.SelectMany(records.EffectiveRecords))
        {
            var fields = record.ReadSubrecords().ToArray();
            for (var index = 0; index < fields.Length; index++)
            {
                if (fields[index].Signature != "EFID" || !records.TryGetEffective(record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(fields[index].Data.Span)), out var effect)) continue;
                var data = effect.ReadSubrecords().Single(field => field.Signature == "DATA").Data.Span;
                var use = fields.Skip(index).First(field => field.Signature == "EFIT").Data.Span;
                var flags = BinaryPrimitives.ReadUInt32LittleEndian(data);
                var key = $"{record.Signature} kind={BinaryPrimitives.ReadUInt32LittleEndian(data[64..])} value={BinaryPrimitives.ReadInt32LittleEndian((flags & 0x180000) != 0 ? use[16..] : data[68..])} recover={(flags & 2) != 0} detrimental={(flags & 4) != 0} hostile={(flags & 1) != 0} timed={BinaryPrimitives.ReadUInt32LittleEndian(use[8..]) != 0}";
                used[key] = used.GetValueOrDefault(key) + 1;
            }
        }
        foreach (var (key, count) in used.OrderBy(row => row.Key, StringComparer.Ordinal)) Console.WriteLine($"USED {count,4} {key}");
        Console.WriteLine($"OPENNV_EFFECT_RUN tried={tried} refused={faults} reasons={refused.Count}");
        return 0;
    }

    private static FalloutFormKey FalloutNpcRace(FalloutPluginStack records, FalloutFormKey player)
    {
        var record = records.GetEffective(player);
        return record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(record.ReadSubrecords().Single(field => field.Signature == "RNAM").Data.Span));
    }
}
