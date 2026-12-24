using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>
/// The highest level a player can reach. Each of New Vegas' four story add-ons allows five levels more. None of their files says so,
/// it is a rule of the game itself; Fallout 3's Broken Steel brings a setting of its own instead.
/// </summary>
internal static class FalloutPlayerLevelCap
{
    private const int LevelsPerStory = 5;
    private static readonly string[] Stories = ["DeadMoney.esm", "HonestHearts.esm", "OldWorldBlues.esm", "LonesomeRoad.esm"];

    internal static int Read(FalloutPluginStack records) => checked((int)FalloutGameSettingIntegers.Read(records, "iMaxCharacterLevel") +
        (records.IsStandaloneFallout3 ? 0 : LevelsPerStory * Stories.Count(records.IsPluginLoaded)));
}
