using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

/// <summary>The words before a choice that rests on a skill, an attribute or a perk.</summary>
internal partial class RuntimeNativeOpeningStageDriver
{
    private Dictionary<FalloutFormKey, int>? _checkedValues;

    private int? CheckedValue(FalloutFormKey about)
    {
        if (_checkedValues is null)
        {
            _checkedValues = _skillCatalog.ToDictionary(skill => _pluginStack.RuntimeFormKey(skill.RuntimeFormId),
                skill => FalloutPlayerSkills.SkillActorValue(FalloutPlayerSkills.SkillName(_pluginStack, skill)));
            foreach (var (name, index) in FalloutNativeVigorResolver.AttributeNames.Select((name, index) => (name, index)))
                _checkedValues[FalloutDialogueTopic.Find(_pluginStack, "AVIF", "AV" + name).FormKey] = 5 + index;
        }
        return _checkedValues.TryGetValue(about, out var value) ? value : null;
    }

    private string? CheckTag(FalloutDialogueInfo info)
    {
        try
        {
            if (FalloutDialogueCheck.Read(info, CheckedValue) is not { } check) return null;
            var name = FalloutRecordDisplayName.ReadOrMissing(_pluginStack, _pluginStack.GetEffective(check.About));
            // The older game says what a choice rests on, and never how much of it is wanted.
            if (_pluginStack.IsStandaloneFallout3) check = check with { Needed = null };
            return check.Tag(name, CheckedValue(check.About) is { } value ? _playerSkills.Value(value) : 0);
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or KeyNotFoundException)
        {
            Unanswered("dialogue check", error);
            return null;
        }
    }
}
