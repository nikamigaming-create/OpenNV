using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.Bots;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private const float BotWoundedShare = .65f;
    private const int PipBoyWeapons = 0, PipBoyApparel = 1, PipBoyAid = 2, HealthActorValue = 16;

    /// <summary>What the player carries and ought to use now: medicine for a serious wound, a gun with rounds when the one in hand has none, or a stronger suit of armour.</summary>
    private BotPocketNeed? NativeBotPocketNeed(RuntimeNativePlayer player)
    {
        if (_nativeOpeningStageDriver?.Vitals is not { HitPoints: > 0 } vitals || !player.SourceControls.PipBoy) return null;
        if (vitals.ExactHitPoints < vitals.MaximumHitPoints * BotWoundedShare && NativeBotMedicine() is { } medicine)
            return new(medicine.ToString(), PipBoyAid);
        var held = _nativeInventory.Equipped.Select(_nativePluginStack!.RuntimeFormKey)
            .Where(form => _nativePluginStack.GetEffective(form).Signature == "WEAP").Select(form => (FalloutFormKey?)form).FirstOrDefault();
        var loaded = held is { } inHand && NativeBotGun(inHand) is not null;
        if (!loaded && NativeBotCarriedGun(held) is { } gun)
            return new(gun.ToString(), PipBoyWeapons);
        return BotWardrobe.Better(_nativePluginStack!, _nativeInventory) is { } armor ? new(armor.ToString(), PipBoyApparel) : null;
    }

    private FalloutFormKey? NativeBotCarriedGun(FalloutFormKey? held) =>
        _nativeInventory.Items.Where(item => item.RecordType == "WEAP" && item.FormKey != held)
            .Select(item => (item.FormKey, Shot: NativeBotGun(item.FormKey))).Where(candidate => candidate.Shot is not null)
            .OrderByDescending(candidate => candidate.Shot!.BaseDamage).ThenBy(candidate => candidate.FormKey.ToString(), StringComparer.Ordinal)
            .Select(candidate => (FalloutFormKey?)candidate.FormKey).FirstOrDefault();

    /// <summary>What mends the most without anybody getting hooked on it. Food takes too long in a fight.</summary>
    private FalloutFormKey? NativeBotMedicine() => _nativeInventory.Items.Where(item => item.RecordType == "ALCH")
        .Select(item => FalloutIngestible.Read(_nativePluginStack!, item.FormKey)).Where(source => (source.Flags & 4) != 0 && source.Withdrawal is null)
        .Select(source => (source.Form, Mends: HealthMended(source))).Where(medicine => medicine.Mends > 0)
        .OrderByDescending(medicine => medicine.Mends).ThenBy(medicine => medicine.Form.ToString(), StringComparer.Ordinal)
        .Select(medicine => (FalloutFormKey?)medicine.Form).FirstOrDefault();

    private static float HealthMended(FalloutIngestible source) => source.Effects
        .Where(effect => effect.Archetype == 0 && effect.Value == HealthActorValue && (effect.Flags & 4) == 0)
        .Sum(effect => effect.Magnitude * Math.Max(1, effect.EffectiveDuration));

    /// <summary>The shot this gun fires with carried rounds, or nothing if it has none or is not one the bot can aim.</summary>
    private FalloutWeaponShot? NativeBotGun(FalloutFormKey weapon)
    {
        var source = _nativeReferences!.WeaponPresentation(weapon);
        if (NativeBotGunLimit(source) is not null) return null;
        foreach (var ammunition in source.Ammunition.Where(form => _nativeInventory.Item(form) is { Count: > 0 }))
        {
            var shot = FalloutWeaponShot.Read(_nativePluginStack!, weapon, ammunition);
            if (NativeBotShotLimit(shot) is null) return shot;
        }
        return null;
    }

    private static string? NativeBotGunLimit(FalloutWeaponPresentation source) =>
        source.Automatic || source.AmmoUse != 1 || source.ClipSize == 0 || !source.HasAmmunitionSource ||
            source.IsMeleeWeapon || source.IsThrownWeapon || source.IsMine
            ? "Bot skill scope is nonautomatic, one-round magazine-fed instant rays; other original weapon owners remain independent." : null;

    private static string? NativeBotShotLimit(FalloutWeaponShot shot)
    {
        if (shot.Projectiles != 1 || !shot.Projectile.IsInstantRayAttack || shot.Projectile.ExplosionSource is not null)
            return "Bot skill scope requires exactly one nonexplosive instant-ray projectile.";
        try { shot.RequireInstantRay(); }
        catch (NotSupportedException refusal) { return refusal.Message; }
        return null;
    }
}
