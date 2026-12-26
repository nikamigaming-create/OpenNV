using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

// Takes every perk of the loaded game rank by rank, asks every one of its questions with each kind of weapon in hand, and hits somebody with
// every weapon there is: the sums are compared with the rules, worked out here a second time from the records alone.
internal static class PerkRun
{
    internal static void Run(FalloutPluginStack records, Action<string, FalloutPluginRecord, Action> attempt)
    {
        var player = records.RuntimeFormKey(0x14);
        var notDone = new SortedDictionary<byte, SortedSet<string>>();
        var weapons = records.EffectiveRecords("WEAP").Where(record => record.ReadSubrecords().Any(field => field.Signature == "DNAM")).ToArray();
        var kinds = weapons.GroupBy(record => (Data(record, "DNAM")[0], BinaryPrimitives.ReadInt32LittleEndian(Data(record, "DNAM")[104..]))).Select(group => group.First().FormKey).ToArray();
        var victim = records.EffectiveRecords("ACHR").First(record => records.GetEffective(FalloutDialogueTopic.RequiredForm(record, "NAME")).ReadSubrecords().All(field => field.Signature is not ("TPLT" or "PRKR"))).FormKey;
        int ranks = 0, entries = 0, questions = 0;
        foreach (var record in records.EffectiveRecords("PERK"))
            attempt("perk", record, () =>
            {
                using var world = new FalloutReferenceWorld(records)
                {
                    ActorEffectCondition = (_, _) =>
                {
                    questions++;
                    return 1;
                },
                    HitRoll = () => 1
                };
                var source = FalloutLevelUpPerkSource.Read(records, record.FormKey);
                var most = Math.Max(1, (int)source.MaximumRank);
                var told = new HashSet<int>();
                for (var rank = 1; rank <= most; rank++)
                {
                    if (world.ChangePerk(player, record.FormKey, true) != rank || world.AcquiredPerkRank(player, record.FormKey) != rank) throw new InvalidOperationException("The rank was not kept.");
                    ranks++;
                    var holds = world.PerkEntries(player).ToArray();
                    foreach (var entry in holds) told.Add(entry.SourceIndex);
                    foreach (var entry in holds)
                    {
                        entries++;
                        var point = (FalloutPerkPoint)entry.Entry;
                        if (!Enum.IsDefined(point))
                        {
                            if (!notDone.TryGetValue(entry.Entry, out var who)) notDone.Add(entry.Entry, who = []);
                            who.Add((source.Playable && !source.Hidden ? "*" : "") + source.EditorId);
                        }
                        foreach (var weapon in kinds)
                            if (!float.IsFinite(world.Perks.Apply(point, 100, player, weapon, victim))) throw new InvalidOperationException("No number.");
                    }
                    foreach (var spell in new FalloutAbilityModifiers(records).Perk(record.FormKey, rank).Spells) _ = new FalloutAbilityModifiers(records).ConstantModifiers(spell);
                }
                if (world.ChangePerk(player, record.FormKey, true) != most) throw new InvalidOperationException("A rank beyond the last was given.");
                foreach (var effect in source.Effects.Where(effect => effect.Type == 2 && effect.EntryPoint is not (21 or 27) && effect.Rank < most))
                    if (!told.Contains(effect.SourceIndex)) throw new InvalidOperationException($"Entry {effect.SourceIndex} never holds.");
                var saved = world.CaptureActorOverrides();
                using var again = new FalloutReferenceWorld(records);
                again.RestoreActorOverrides(saved);
                if (again.AcquiredPerkRank(player, record.FormKey) != most) throw new InvalidOperationException("The rank was lost in the save.");
                if (world.ChangePerk(player, record.FormKey, false) != 0 || world.PerkEntries(player).Any()) throw new InvalidOperationException("The perk stayed when it was taken.");
            });
        foreach (var record in weapons)
            attempt("strike", record, () =>
            {
                const float luck = 7, base_ = 40;
                var roll = 0f;
                var said = 0;
                using var world = new FalloutReferenceWorld(records) { ActorEffectCondition = (_, _) => 1, HitRoll = () => roll, PlayerPerkEntries = () => [], PlayerValue = value => value == 14 ? luck : 0, PlayerSneaking = () => true, SayOfHit = _ => said++ };
                var critical = Data(record, "CRDT");
                var data = Data(record, "DNAM");
                var melee = BinaryPrimitives.ReadUInt32LittleEndian(data) <= 2;
                float more = critical.IsEmpty ? 0 : BinaryPrimitives.ReadUInt16LittleEndian(critical), often = critical.IsEmpty ? 0 : BinaryPrimitives.ReadSingleLittleEndian(critical[4..]);
                var rate = BinaryPrimitives.ReadSingleLittleEndian(data[64..]) * BinaryPrimitives.ReadSingleLittleEndian(data[60..]);
                if ((data[12] & 2) != 0 && rate > 1) often /= rate;
                var chance = luck * often;
                var hidden = records.NumericSettings.Float(melee ? "fCombatDamageBonusMeleeSneakingMult" : "fCombatDamageBonusSneakingMult");
                var damage = new FalloutWeaponDamage(base_, 1, 50, 1);
                void Is(float wanted, bool aimed, bool unaware, string what)
                {
                    var strike = world.Strike(damage with { Aimed = aimed }, player, victim, record.FormKey, false, unaware);
                    if (MathF.Abs(strike.Amount - wanted) > .001f * Math.Max(1, wanted)) throw new InvalidOperationException($"{what}: {strike.Amount} and not {wanted}.");
                }
                roll = .999999f;
                if (chance < 99) Is(base_, false, false, "plain");
                if (!critical.IsEmpty)
                {
                    var ever = BinaryPrimitives.ReadSingleLittleEndian(critical[4..]) > 0;
                    if (chance > .02f)
                    {
                        roll = Math.Max(0, chance / 100 - .0001f);
                        Is(base_ + more, false, false, "critical");
                    }
                    if (chance < 99)
                    {
                        roll = chance / 100 + .0001f;
                        Is(base_, false, false, "just missed");
                        Is(ever ? base_ + more : base_, true, false, "aimed");
                    }
                    roll = .999999f;
                    Is((ever ? base_ + more : base_) * hidden, false, true, "unseen");
                    if (ever && said == 0) throw new InvalidOperationException("Nothing was said of it.");
                }
            });
        Console.WriteLine($"perks ranks={ranks} entries={entries} questions={questions} weapons={weapons.Length} not_carried_out={string.Join(" | ", notDone.Select(row => $"E{row.Key}: {string.Join(' ', row.Value)}"))}");
        foreach (var name in new[] { "fSneakMaxDistance", "fSneakExteriorDistanceMult", "fSneakDistanceAttenuationExponent", "fDetectionViewCone", "fSneakPerceptionSkillMin", "fSneakPerceptionSkillMax", "fSneakBaseValue", "fSneakSkillMult",
            "fSneakAlertMod", "fSneakLightMult", "fSneakLightRunMult", "fSneakSoundLosMult", "fSneakSoundsMult", "fSneakBootWeightBase", "fSneakRunningMult", "fSneakSeenMin", "fVATSCriticalChanceBonus", "fVATSParalyzePalmChance", "fVATSStrangerOdds",
            "fVATSStrangerDistance" })
            attempt("setting " + name, records.EffectiveRecords("DOBJ").First(), () => Console.Write($"{name}={records.NumericSettings.Float(name)} "));
        foreach (var name in new[] { "iVATSStrangerMaxHP", "iVATSConcentratedFireBonus" }) attempt("setting " + name, records.EffectiveRecords("DOBJ").First(), () => Console.Write($"{name}={FalloutGameSettingIntegers.Read(records, name)} "));
        foreach (var name in new[] { "sCriticalStrike", "sSneakAttackCriticalStrike", "sSkillIncreasedNum", "sCanNotReadBook" }) attempt("setting " + name, records.EffectiveRecords("DOBJ").First(), () => Console.Write($"{name}={FalloutGameSettingStrings.Read(records, name)} "));
        Console.WriteLine();
        foreach (var record in records.EffectiveRecords("BOOK"))
            attempt("book", record, () =>
            {
                if (FalloutSkillBook.Skill(records, record.FormKey) is { } skill && FalloutSkillBook.Points(records) < 1) throw new InvalidOperationException($"Skill {skill} is not taught.");
            });
    }

    private static ReadOnlySpan<byte> Data(FalloutPluginRecord record, string field) => record.ReadSubrecords().FirstOrDefault(value => value.Signature == field).Data.Span;
}
