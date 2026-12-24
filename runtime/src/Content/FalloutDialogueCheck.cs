namespace OpenNV.Runtime.Content;

/// <summary>
/// What a choice asks of the player. A line names the skill, attribute or perk it is about in KNAM; how much of it is wanted stands in the condition that
/// picks the line, and the line for whoever has too little asks the same condition the other way round.
/// </summary>
internal sealed record FalloutDialogueCheck(FalloutFormKey About, int? Needed, bool Falls)
{
    internal static FalloutDialogueCheck? Read(FalloutDialogueInfo info, Func<FalloutFormKey, int?> actorValue)
    {
        if (info.About is not { } about) return null;
        if (actorValue(about) is { } value)
            foreach (var condition in info.Asked)
                if (condition.Kind == Definitions.FalloutConditionFunction.GetActorValue && condition.Argument1 == value && (condition.Flags & 4) == 0)
                    switch (condition.Flags >> 5)
                    {
                        case 2: return new(about, Whole(condition.Comparison) + 1, false);
                        case 3: return new(about, (int)MathF.Ceiling(condition.Comparison), false);
                        case 4: return new(about, (int)MathF.Ceiling(condition.Comparison), true);
                        case 5: return new(about, Whole(condition.Comparison) + 1, true);
                    }
        return new(about, null, false);
    }

    private static int Whole(float value) => (int)MathF.Floor(value);

    /// <summary>The words before the choice: the name alone, the name and what is wanted, or also what the player has when that is too little.</summary>
    internal string Tag(string name, float has) => Needed is not { } needed ? $"[{name}]" : Falls ? $"[{name} {Whole(has)}/{needed}]" : $"[{name} {needed}]";
}
