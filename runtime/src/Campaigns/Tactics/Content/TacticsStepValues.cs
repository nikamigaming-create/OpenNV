using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

internal enum TacticsWhose
{
    Everybody = 0,
    Player = 1,
    Allies = 2,
    Enemies = 3,
    Neutral = 4,
}

/// <summary>One side as a trigger names it: a player, or all who are friends or enemies of theirs.</summary>
internal readonly record struct TacticsSideOf(TacticsWhose Whose, int Player);

internal enum TacticsComparison
{
    LessThan = 0,
    MoreThan = 1,
    Exactly = 2,
}

/// <summary>A number to compare with. Where the two ends differ, any number between them is drawn.</summary>
internal readonly record struct TacticsAmount(TacticsComparison Comparison, int Least, int Most);

internal enum TacticsReckoning
{
    SetTo = 0,
    Add = 1,
    Subtract = 2,
}

/// <summary>What happens to a timer, in seconds.</summary>
internal readonly record struct TacticsTimeChange(TacticsReckoning Reckoning, int Least, int Most);

/// <summary>What is counted of a side or of somebody.</summary>
/// <param name="Kind">Alive, Deaths, Attribute, ItemsTagged and so on.</param>
/// <param name="Which">The attribute or the tag, if the kind asks for one.</param>
internal readonly record struct TacticsQuantity(string Kind, string Which)
{
    private static readonly HashSet<string> Asking = new(StringComparer.Ordinal) { "Attribute", "Stat", "DerivedStat", "Trait", "OptionalTrait", "Skill", "Perk", "ItemsTagged", "ItemsTaggedEquipped" };

    /// <summary>The editor leaves its last choice standing where none is needed.</summary>
    internal static TacticsQuantity Of(string kind, string which) => new(kind, Asking.Contains(kind) ? which : "");
}

/// <summary>Reads the values that only triggers have.</summary>
internal static class TacticsStepValues
{
    internal static TacticsSideOf? Side(this TacticsForm form, string name)
    {
        if (form.Reader(name, TacticsFieldKind.Side) is not { } reader) return null;
        var whose = Known((TacticsWhose)reader.Byte(), reader);
        return new(whose, reader.Byte());
    }

    internal static TacticsAmount? Amount(this TacticsForm form, string name)
    {
        if (form.Reader(name, TacticsFieldKind.Amount) is not { } reader) return null;
        var comparison = Known((TacticsComparison)reader.Byte(), reader);
        return new(comparison, (short)reader.Short(), (short)reader.Short());
    }

    internal static TacticsTimeChange? TimeChange(this TacticsForm form, string name)
    {
        if (form.Reader(name, TacticsFieldKind.Change) is not { } reader) return null;
        var reckoning = Known((TacticsReckoning)reader.Byte(), reader);
        return new(reckoning, (short)reader.Short(), (short)reader.Short());
    }

    internal static TacticsQuantity? Quantity(this TacticsForm form, string name) =>
        form.Reader(name, TacticsFieldKind.Quality) is { } reader ? TacticsQuantity.Of(reader.Text(), reader.Text()) : null;

    private static T Known<T>(T value, TacticsReader reader)
        where T : struct, Enum => Enum.IsDefined(value) ? value : throw reader.Wrong($"{value} is no {typeof(T).Name}");
}
