using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Content;

/// <summary>How far somebody can step to a side before something is in the way, and how far while still seeing the one aimed at, in game units.</summary>
internal readonly record struct FalloutCameraRoom(float Free, float Seen);

/// <summary>What the camera paths ask about one aimed attack.</summary>
internal sealed record FalloutCameraFacts(FalloutFormKey Weapon, FalloutFormKey TargetBase, int PartActorValue, uint Action, uint WeaponType, float Distance,
    bool Success, bool Fatal, bool Crippled, bool Severed, bool Burst, FalloutCameraRoom Right, FalloutCameraRoom Left, FalloutCameraRoom Back, FalloutCameraRoom Front)
{
    /// <summary>The answer to a condition of a path, or nothing when it is not about the attack.</summary>
    internal float? Answer(FalloutCondition condition, FalloutPluginStack records, IFalloutFormLists? lists, Func<float> chance)
    {
        bool Is(FalloutFormKey form) => condition.Argument2 != 0 && condition.Owner.Plugin.AdjustFormId(condition.Argument2) == form;
        bool Among(FalloutFormKey form) => condition.Argument2 != 0 && FalloutFormList.Entries(records, condition.Owner.Plugin.AdjustFormId(condition.Argument2), lists).Any(entry => entry == form);
        static float Say(bool yes) => yes ? 1 : 0;
        return condition.Function switch
        {
            77 => MathF.Floor(Math.Clamp(chance(), 0, .9999f) * 100),
            408 => condition.Argument1 switch
            {
                0 => Say(Is(Weapon)),
                1 => Say(Among(Weapon)),
                2 => Say(Is(TargetBase)),
                3 => Say(Among(TargetBase)),
                4 => Distance,
                5 => Say(unchecked((uint)PartActorValue) == condition.Argument2),
                6 => Say(Action == condition.Argument2),
                7 => Say(Success),
                // How badly a blow hurts beyond its damage shows only once it has landed.
                8 or 9 or 10 => 0,
                11 => Say(Fatal),
                12 => Say(Burst),
                13 => Say(Severed),
                14 => Say(Crippled),
                15 => Say(WeaponType == condition.Argument2),
                // Neither the stranger nor the paralysing palm is ever one of the player's own queued attacks.
                16 or 17 => 0,
                _ => throw new NotSupportedException($"A camera path asks for value {condition.Argument1} of an attack."),
            },
            518 => Right.Free,
            519 => Left.Free,
            520 => Back.Free,
            521 => Front.Free,
            525 => Right.Seen,
            526 => Left.Seen,
            527 => Back.Seen,
            528 => Front.Seen,
            _ => null,
        };
    }
}
