namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>One condition or one action of a trigger: its name in the editor and what was filled in there.</summary>
internal sealed record TacticsStep(string Name, TacticsFields Fields)
{
    internal static TacticsStep Read(TacticsReader reader) => new(reader.Text(), TacticsFields.Read(reader));
}

/// <summary>When all conditions hold, all actions happen one after another.</summary>
/// <param name="Period">How many seconds pass between two looks at the conditions.</param>
/// <param name="Again">It can go off more than once.</param>
internal sealed record TacticsTrigger(string Name, float Period, bool Again, IReadOnlyList<TacticsStep> Conditions, IReadOnlyList<TacticsStep> Actions)
{
    internal static TacticsTrigger[] ReadAll(TacticsReader reader)
    {
        if (reader.Part("<TriggerManager>") != 1) throw reader.Wrong("the triggers have an unknown version");
        return reader.List(14, () => Read(reader));
    }

    private static TacticsTrigger Read(TacticsReader reader)
    {
        if (reader.Part("<Trigger>") != 4) throw reader.Wrong("the trigger has an unknown version");
        var name = reader.Text();
        var period = reader.Float();
        reader.Nothing(5);
        var again = reader.Switch();
        var actions = reader.List(8, () => TacticsStep.Read(reader));
        var conditions = reader.List(8, () => TacticsStep.Read(reader));
        return new(name, period, again, conditions, actions);
    }
}
