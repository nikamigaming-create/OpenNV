using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>The figure of the body, which is shown for a while whenever a limb gives out or is mended.</summary>
internal sealed class FalloutLimbFigure
{
    internal const float Stays = 5;
    private HashSet<int>? _before;
    private float _left;

    /// <summary>Whether the figure is shown. What was broken before the first look, as after loading, is no change.</summary>
    internal bool Look(IReadOnlySet<int> crippled, float seconds)
    {
        if (_before is null || !_before.SetEquals(crippled))
        {
            _left = _before is null ? 0 : Stays;
            _before = [.. crippled];
        }
        else _left = Math.Max(0, _left - seconds);
        return _left > 0;
    }
}

internal static class FalloutDisplayRules
{
    /// <summary>How bad it is on the scale of a body's own stages, from nothing at the first that does harm to one at the worst, or nothing below them all.</summary>
    internal static float? Severity(FalloutPluginStack records, string kind, float level)
    {
        var stages = FalloutBodilyStage.Read(records, kind).Where(stage => stage.Spell is not null).ToArray();
        var at = Array.FindIndex(stages, stage => level >= stage.Threshold);
        return at < 0 || FalloutBodilyStage.At(records, kind, level)?.Spell is null ? null : stages.Length < 2 ? 1 : 1 - at / (float)(stages.Length - 1);
    }

    /// <summary>How much of somebody's health is left, or nothing while they are not hurt.</summary>
    internal static float? Hurt(float current, float whole) => whole > 0 && current < whole * .9999f ? Math.Clamp(current / whole, 0, 1) : null;
}
