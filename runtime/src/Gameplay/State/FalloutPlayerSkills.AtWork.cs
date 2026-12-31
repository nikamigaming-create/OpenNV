using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed partial class FalloutPlayerSkills
{
    /// <summary>All that has been taken and is not over yet, also what heals or harms little by little.</summary>
    internal Func<IEnumerable<(FalloutAbilityModifier Change, bool Steady)>>? Taken { get; set; }

    /// <summary>Everything that works on the player now, by what it comes from. What cannot be read is named and does not keep the rest away.</summary>
    internal IReadOnlyList<FalloutWorkingEffect> AtWork(Action<FalloutFormKey, Exception>? unread = null)
    {
        SynchronizeAbilityScripts();
        var owners = new Dictionary<FalloutFormKey, FalloutFormKey>();
        foreach (var perk in Perks) foreach (var spell in _abilities.Perk(perk, RankOf(perk)).Spells) owners.TryAdd(spell, perk);
        foreach (var worn in _inventory.Equipped.Select(_records.RuntimeFormKey).Where(form => _records.GetEffective(form).Signature == "ARMO"))
            foreach (var effect in Links(worn, "EITM")) owners.TryAdd(effect, worn);
        var result = new List<FalloutWorkingEffect>();
        foreach (var form in ConstantEffects().Distinct())
            try
            {
                Add(form, [.. OwnedModifiers(form).Where(change => Applies(change.Conditions)).Select(change => (change.ActorValue, change.Amount, false)),
                    .. _abilities.Steady(form).Where(change => Applies(change.Conditions)).Select(change => (change.ActorValue, change.Amount, true))]);
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException or KeyNotFoundException)
            {
                unread?.Invoke(form, error);
            }
        foreach (var taken in (Taken?.Invoke() ?? []).Where(row => Applies(row.Change.Conditions)).GroupBy(row => row.Change.Spell))
            Add(taken.Key, [.. taken.Select(row => (row.Change.ActorValue, row.Change.Amount, row.Steady))]);
        return result;

        void Add(FalloutFormKey form, IReadOnlyList<(int, float, bool)> works)
        {
            if (works.Count == 0) return;
            var name = Named(form);
            if (name.Length == 0 && owners.TryGetValue(form, out var owner)) name = Named(owner);
            if (name.Length != 0) result.Add(new(form, name, works));
        }
        string Named(FalloutFormKey form) => _records.GetEffective(form).ReadSubrecords().FirstOrDefault(field => field.Signature == "FULL").Data is { IsEmpty: false } text ? FalloutDialogueTopic.Text(text.Span) : "";
    }
}
