namespace OpenNV.Runtime.Gameplay.State;

internal enum FalloutVatsAction : uint { Unarmed = 0, OneHand = 1, TwoHand = 2, Pistol = 3, Rifle = 4, Handle = 5, Launcher = 6, Grenade = 7, SpecialWeapon = 16, SpecialUnarmed = 17, Thrown = 19 }

internal static class FalloutVatsActions
{
    // Special blows bring their action with them; see FalloutVatsMoves.
    internal static FalloutVatsAction Of(uint weaponType) => weaponType switch
    {
        0 => FalloutVatsAction.Unarmed,
        1 => FalloutVatsAction.OneHand,
        2 => FalloutVatsAction.TwoHand,
        3 or 4 => FalloutVatsAction.Pistol,
        5 or 6 or 7 => FalloutVatsAction.Rifle,
        8 => FalloutVatsAction.Handle,
        9 => FalloutVatsAction.Launcher,
        10 => FalloutVatsAction.Grenade,
        13 => FalloutVatsAction.Thrown,
        _ => throw new NotSupportedException($"Nothing of weapon type {weaponType} is aimed in VATS.")
    };
}
