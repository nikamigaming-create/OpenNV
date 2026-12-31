using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

// Finishes every challenge of the loaded game, and only with something that the game really has: a weapon of the right kind and skill, a creature of
// the right kind, a thing off the right list. One deed less than it asks for must not finish it.
internal static class ChallengeRun
{
    internal static void Run(FalloutPluginStack records, Action<string, FalloutPluginRecord, Action> attempt)
    {
        var weapons = records.EffectiveRecords("WEAP").Where(record => Has(record, "DNAM")).Select(record => (Form: record.FormKey,
            Kind: BinaryPrimitives.ReadUInt32LittleEndian(Data(record, "DNAM")) + 1, Skill: BinaryPrimitives.ReadInt32LittleEndian(Data(record, "DNAM")[104..]))).ToArray();
        var creatures = records.EffectiveRecords("CREA").Where(record => Has(record, "DATA")).Select(record => Data(record, "DATA")[0] + 1).ToHashSet();
        foreach (var record in records.EffectiveRecordsInRegistrationOrder("CHAL"))
            attempt("challenge", record, () =>
            {
                var rewarded = 0;
                var owner = new FalloutChallenges(records, new()) { Reward = (challenge, _) => rewarded += challenge.Record.FormKey == record.FormKey ? 1 : 0, CountCompleted = () => true };
                var source = owner.Definition(record.FormKey);
                var kind = (FalloutDeedKind)source.Type;
                owner.Unlock(record.FormKey);
                bool Done() => owner.Completed(record.FormKey);
                void Counted(int amount)
                {
                    if (kind == FalloutDeedKind.Scripted)
                    {
                        for (var time = 0; time < amount; time++) owner.IncrementScripted(record.FormKey);
                        return;
                    }
                    if (kind == FalloutDeedKind.Statistic)
                    {
                        owner.IncrementStatistic(source.Value1, amount);
                        return;
                    }
                    var what = Members(records, source.About).FirstOrDefault() ?? (kind == FalloutDeedKind.Discover ? Members(records, source.With).FirstOrDefault() : null);
                    var deed = new FalloutDeed(kind, amount, what) { Skill = kind == FalloutDeedKind.UseSkill ? source.Value1 : 0 };
                    if (kind is FalloutDeedKind.Kill or FalloutDeedKind.KillKind or FalloutDeedKind.Hit or FalloutDeedKind.Damage)
                    {
                        if (kind == FalloutDeedKind.KillKind && !creatures.Contains(source.Value2)) throw new InvalidOperationException("No creature is of this kind.");
                        var able = weapons.Where(weapon => owner.Counts(source, With(weapon))).ToArray();
                        if (able.Length == 0) throw new InvalidOperationException("No weapon will do.");
                        deed = With(able[0]);
                    }
                    if (!owner.Counts(source, deed)) throw new InvalidOperationException("Nothing in the game counts.");
                    owner.Report(deed);

                    FalloutDeed With((FalloutFormKey Form, uint Kind, int Skill) weapon) => new(kind, amount, what, weapon.Form)
                    {
                        WeaponKind = weapon.Kind,
                        Skill = weapon.Skill,
                        Part = source.Value1,
                        Creature = kind == FalloutDeedKind.KillKind ? source.Value2 : 0,
                        Critical = source.Value2 == 1,
                        KnockedDown = source.Value2 == 2,
                        Crippled = source.Value2 == 3
                    };
                }
                if (source.Needed > 1)
                {
                    Counted(source.Needed - 1);
                    if (Done()) throw new InvalidOperationException("It was finished too soon.");
                }
                Counted(1);
                if (!Done() || rewarded != (source.Script is null ? 0 : 1)) throw new InvalidOperationException($"It was not finished once and rewarded once ({owner.State(record.FormKey)}, {rewarded}).");
                var cold = new FalloutChallenges(records, new());
                cold.Restore(owner.Capture());
                if (!cold.Completed(record.FormKey)) throw new InvalidOperationException("It was lost in the save.");
            });
    }

    // A single thing, or everything on a list and on the lists on it.
    private static IEnumerable<FalloutFormKey?> Members(FalloutPluginStack records, FalloutFormKey? form, int depth = 0)
    {
        if (form is not { } one || depth > 4 || !records.TryGetEffective(one, out var record)) yield break;
        if (record.Signature != "FLST")
        {
            yield return one;
            yield break;
        }
        foreach (var field in record.ReadSubrecords().Where(field => field.Signature == "LNAM"))
            foreach (var member in Members(records, record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)), depth + 1)) yield return member;
    }

    private static bool Has(FalloutPluginRecord record, string name) => record.ReadSubrecords().Any(field => field.Signature == name);
    private static ReadOnlySpan<byte> Data(FalloutPluginRecord record, string name) => record.ReadSubrecords().First(field => field.Signature == name).Data.Span;
}
