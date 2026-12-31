using System.Reflection;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Missions;

/// <summary>Writes the conditions and actions of triggers. Their names and those of their values are the ones the running game has for them.</summary>
internal sealed class StepWriter(TacticsInstall install)
{
    private const string BookPath = "tools/OpenNV.SharedContent/Missions/steps.json";

    // These are said elsewhere: among what is unsupported, and by the book of steps.
    private static readonly HashSet<string> Silent = [nameof(TacticsCondition.NotUnderstood)];

    /// <summary>What we say about every step. It has to speak of just those that there are.</summary>
    internal static StepBook ReadBook(ExportJob job, SharedPart part)
    {
        var book = SharedDocument.Read<StepBook>(part.ReadRepository(job.Repository, BookPath));
        Compare(book.Conditions, typeof(TacticsCondition));
        Compare(book.Actions, typeof(TacticsAction));
        return book;
    }

    internal MissionTrigger Write(TacticsRule rule) => new(rule.Name, rule.Period, rule.Again, [.. rule.Conditions.Select(Step)], [.. rule.Actions.Select(Step)]);

    private MissionStep Step(object step)
    {
        var values = Values(step).ToArray();
        return new(Spell(step.GetType().Name), values.Length > 0 ? values : null);
    }

    private IEnumerable<StepValue> Values(object step)
    {
        foreach (var property in Properties(step.GetType()))
        {
            var value = property.GetValue(step);
            if (value is TacticsCondition.Counted counted)
                foreach (var inner in Values(counted)) yield return inner;
            else if (value is not null) yield return Value(property.Name, value);
        }
    }

    private StepValue Value(string name, object value) => value switch
    {
        string text => new(name, Text: text, Mission: MissionOf(text)),
        bool on => new(name, Switch: on),
        int number => new(name, Number: number),
        float number => new(name, Number: number),
        IReadOnlyList<string> texts => new(name, Texts: [.. texts]),
        TacticsSideOf side => new(name, Side: side),
        TacticsAmount amount => new(name, Amount: amount),
        TacticsTimeChange change => new(name, Time: change),
        TacticsQuantity quantity => new(name, Quantity: quantity),
        TacticsPriority priority => new(name, Text: Spell(priority.ToString())),
        _ => throw new NotSupportedException($"The export has no word for {value.GetType().Name}."),
    };

    private string? MissionOf(string text) => text.EndsWith(".mis", StringComparison.OrdinalIgnoreCase) && install.Has(text) ? SharedIdentity.Mission(TacticsSource.Game, text) : null;

    private static void Compare(StepWord[] words, Type family)
    {
        var known = family.GetNestedTypes(BindingFlags.NonPublic).Where(family.IsAssignableFrom).ToDictionary(type => Spell(type.Name), type => string.Join(' ', Names(type)));
        var said = words.ToDictionary(word => word.Name, word => string.Join(' ', word.With));
        var wrong = known.Except(said).Concat(said.Except(known)).Select(word => word.Key).Distinct().ToArray();
        if (wrong.Length > 0) throw new InvalidDataException($"The book of steps is wrong about {string.Join(", ", wrong)}.");
    }

    private static IEnumerable<string> Names(Type type) => Properties(type).SelectMany(property => property.PropertyType == typeof(TacticsCondition.Counted) ? Names(property.PropertyType) : [property.Name]);

    private static IEnumerable<PropertyInfo> Properties(Type type) => type.GetProperties(BindingFlags.Public | BindingFlags.Instance).Where(property => !Silent.Contains(property.Name));

    internal static string Spell(string name) => JsonNamingPolicy.CamelCase.ConvertName(name);
}
