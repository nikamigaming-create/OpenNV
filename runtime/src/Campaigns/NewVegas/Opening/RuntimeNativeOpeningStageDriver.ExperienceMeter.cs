using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

/// <summary>The meter for experience, whose clock runs here so that the menu for a new level can wait for it.</summary>
internal partial class RuntimeNativeOpeningStageDriver
{
    private FalloutExperienceMeter? _experienceMeter;
    internal FalloutExperienceShown? ExperienceShown => _experienceMeter?.Shown;
    /// <summary>Whether the display with the meter can be seen now. Without an answer this view has no such display, and nothing waits for it.</summary>
    internal Func<bool?>? ExperienceSeen { get; set; }

    private void BindExperienceMeter()
    {
        _experienceMeter = new(_vitals.ExperienceThreshold, () => checked((int)FalloutGameSettingIntegers.Read(_pluginStack, "iMaxCharacterLevel")));
        _experience.ExperienceChanged += _experienceMeter.Earned;
    }

    private bool AwaitsExperienceMeter(double seconds)
    {
        if (_experienceMeter is not { Busy: true } meter) return false;
        switch (ExperienceSeen?.Invoke())
        {
            case null:
                meter.Clear();
                return false;
            case true:
                meter.Advance((float)seconds);
                break;
        }
        return meter.Busy;
    }
}
