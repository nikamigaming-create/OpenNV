using System.Collections.Concurrent;
using System.Runtime.CompilerServices;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Guns;

/// <summary>What a Fallout 3 or New Vegas weapon's own loading movement says about loading it by hand, and the sounds that belong to each part of it.</summary>
internal sealed record SourceGunPlan(GunMotion Motion, GunMovement Movement, IReadOnlyDictionary<GunEvent, string[]> Sounds)
{
    private static readonly ConditionalWeakTable<RuntimeLiveContentSource, ConcurrentDictionary<(FalloutFormKey Weapon, string Model), Lazy<SourceGunPlan?>>> Known = new();

    /// <summary>Slow the first time for each weapon, so it is asked for away from the game's own thread. Nothing for a weapon the hands cannot load.</summary>
    internal static SourceGunPlan? For(FalloutWeaponPresentation weapon, RuntimeLiveContentSource content, float units)
    {
        if (weapon is not { ClipSize: > 0, HasAmmunitionSource: true, AmmoUse: > 0, AmmoRegenerationSeconds: <= 0, IsThrownWeapon: false, IsMine: false } || weapon.Model?.ModelPath is not { } model) return null;
        return Known.GetOrCreateValue(content).GetOrAdd((weapon.Form, model), _ => new(() => Read(weapon, content, units))).Value;
    }

    private static SourceGunPlan? Read(FalloutWeaponPresentation weapon, RuntimeLiveContentSource content, float units)
    {
        if (GunMovement.For(weapon, content, units) is not { Movement: { } movement } read) return null;
        var path = weapon.FindReload(content.ActorAnimations, GunMovement.FirstPerson, weapon.ReloadGroup)!;
        var file = content.TryRead(path, null, out var bytes, out _) ? FalloutNifFile.Read(bytes) : throw new FileNotFoundException(path);
        var sequence = file.ReadControllerSequence(file.Roots[0]);
        var keys = sequence.TextKeys < 0 ? [] : (file.ReadObject(sequence.TextKeys) as FalloutNifTextKeyExtraData ?? throw new InvalidDataException("A loading movement's text keys have no owner.")).Keys
            .SelectMany(key => key.Value.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries).Select(text => (key.Time, Text: text.Trim()))).Where(key => key.Text.StartsWith("Sound:", StringComparison.OrdinalIgnoreCase)).ToArray();
        return new(read.Motion, movement, Parts(movement, keys));
    }

    /// <summary>Each sound goes with the part of the movement it is nearest to. A single one for the whole movement is heard when the gun is loaded.</summary>
    internal static IReadOnlyDictionary<GunEvent, string[]> Parts(GunMovement movement, IReadOnlyList<(float Time, string Text)> keys)
    {
        var parts = new List<(GunEvent What, float Time)> { (GunEvent.Insert, movement.Near) };
        if (movement.Out is { } gone) parts.Add((GunEvent.Eject, gone));
        if (movement.Work is not null)
        {
            parts.Add((GunEvent.Pull, movement.From));
            parts.Add((GunEvent.Close, movement.Back));
        }
        return keys.GroupBy(key => keys.Count == 1 ? GunEvent.Insert : parts.MinBy(part => MathF.Abs(part.Time - key.Time)).What).ToDictionary(group => group.Key, group => group.Select(key => key.Text).ToArray());
    }

    internal IEnumerable<string> SoundsOf(GunEvent what) => Sounds.GetValueOrDefault(what switch { GunEvent.Chamber => GunEvent.Close, GunEvent.Click => GunEvent.Pull, _ => what }) ?? [];
}

/// <summary>The bag as a gun of Fallout 3 or New Vegas sees it. What is in a magazine is still counted in the bag, as the original does.</summary>
internal sealed class SourceGunSupply(FalloutPlayerInventory bag, FalloutWeaponHandling handling, FalloutWeaponPresentation weapon, Func<FalloutFormKey, string> name) : IGunSupply
{
    private FalloutFormKey? _wanted;
    private FalloutFormKey? Loaded => handling.Ammunition(weapon);
    private FalloutFormKey? Kind => _wanted is { } wanted && Free(wanted) > 0 ? wanted : Loaded;
    private Guid Instance => bag.EnsureWeaponInstance(weapon.Form).Extra.Instance!.Value;
    private int Free(FalloutFormKey kind) => Math.Max(0, (bag.Item(kind)?.Count ?? 0) - bag.LoadedInventoryRounds(kind, Instance) - (kind == Loaded ? Rounds : 0));
    private bool Held => bag.Item(weapon.Form) is not null;
    public int Rounds => handling.Loaded(weapon.Form);
    public int Capacity => weapon.ClipSize;
    public int Use => Math.Clamp(weapon.AmmoUse, 1, weapon.ClipSize);
    public bool Spare => Held && Kind is { } kind && Free(kind) > 0;
    public bool Switching => Held && _wanted is { } wanted && wanted != Loaded && Free(wanted) > 0;
    public bool Pay() => true;
    public void Return(int keep)
    {
        if (Held && Rounds > keep && Loaded is { } kind) bag.SetWeaponMagazine(weapon.Form, Instance, new(kind, keep));
    }

    public int Load(int most)
    {
        if (!Spare || Kind is not { } kind || Rounds > 0 && kind != Loaded) return 0;
        var more = Math.Min(most, Math.Min(Capacity - Rounds, Free(kind)));
        if (more <= 0) return 0;
        bag.SetWeaponMagazine(weapon.Form, Instance, new(kind, Rounds + more));
        if (kind == _wanted) _wanted = null;
        return more;
    }

    public string? Next()
    {
        if (!Held) return null;
        var kinds = weapon.Ammunition.Distinct().ToArray();
        var now = Array.IndexOf(kinds, Kind ?? default);
        for (var step = 1; step < kinds.Length; step++)
            if (kinds[(now + step + kinds.Length) % kinds.Length] is var kind && kind != Kind && (kind == Loaded || Free(kind) > 0))
            {
                _wanted = kind == Loaded ? null : kind;
                return name(kind);
            }
        return null;
    }
}
