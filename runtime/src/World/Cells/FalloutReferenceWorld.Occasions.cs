using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

/// <summary>The last blow somebody or something took: who dealt it, with what, and the shot or blast it came by.</summary>
internal sealed record FalloutBlowTaken(FalloutFormKey Attacker, FalloutFormKey? Weapon, FalloutFormKey? Projectile);
/// <summary>One shot at the moment it strikes something: what flew, who sent it, and what it struck.</summary>
internal sealed record FalloutImpactInHand(FalloutFormKey Projectile, FalloutFormKey Shooter, FalloutFormKey? Weapon, FalloutFormKey? Struck, FalloutFormKey? Marker = null);

// What happens in play is told here to the functions that scripts have asked to be called. The running game says what happened
// in one line where it happens; as long as nobody asked, that costs nothing and changes nothing.
internal sealed partial class FalloutReferenceWorld
{
    // The first menu's number. Smaller numbers name whole kinds of menu.
    private const uint FirstMenu = 1000;
    private readonly Dictionary<FalloutFormKey, FalloutBlowTaken> _lastBlows = [];
    private HashSet<uint> _openMenus = [];
    private (long Revision, Dictionary<FalloutFormKey, int> Counts, HashSet<uint> Worn)? _playerThings;
    private FalloutImpactInHand? _lastImpact;

    internal FalloutScriptHandlers? Handlers { get; private set; }
    /// <summary>The shot that the functions running now were told of.</summary>
    internal FalloutImpactInHand? ImpactInHand { get; private set; }
    /// <summary>Who was hit with a hand weapon by the blow that the functions running now were told of.</summary>
    internal FalloutFormKey? BlowInHand { get; private set; }
    internal FalloutBlowTaken? LastBlow(FalloutFormKey victim) => _lastBlows.GetValueOrDefault(victim);

    /// <summary>Takes over the functions that were asked for. What was still to be told of another world is forgotten.</summary>
    internal void BindHandlers(FalloutScriptHandlers? handlers)
    {
        if (handlers is null || ReferenceEquals(Handlers, handlers) && handlers.Watch == WatchPlayer) return;
        Handlers = handlers;
        handlers.ForgetRow();
        handlers.Watch = WatchPlayer;
        _playerThings = null;
    }

    private bool Wanted(FalloutScriptOccasion occasion) => Handlers?.Wants(occasion) == true;
    private void Raise(FalloutScriptHappening what) => Handlers?.Raise(what, Fits);

    // A filter is the thing itself, what it is made from, or a list that holds either.
    private bool Fits(FalloutFormKey filter, FalloutFormKey? thing)
    {
        if (thing is not { } form) return false;
        var basis = form == records.RuntimeFormKey(0x14) ? records.RuntimeFormKey(7) :
            records.GetEffective(form).Signature is "REFR" or "ACHR" or "ACRE" or "PGRE" or "PMIS" ? Get(form).Base : form;
        return filter == form || filter == basis || filter != records.RuntimeFormKey(0x14) && records.GetEffective(filter).Signature == "FLST" &&
            FalloutFormList.Entries(records, filter, FormLists).Any(entry => entry is { } member && (member == form || member == basis));
    }

    private double Id(FalloutFormKey? form) => form is { } key ? records.RuntimeFormId(key) : 0;

    /// <summary>Remembers a blow while it lands, before anything is told of it.</summary>
    internal void NoteBlow(FalloutFormKey victim, FalloutFormKey attacker, FalloutFormKey? weapon, FalloutFormKey? blast) => _lastBlows[victim] = new(attacker, weapon,
        blast ?? (_lastImpact is { } shot && shot.Shooter == attacker && shot.Weapon == weapon ? shot.Projectile : weapon is { } used ? WeaponProjectile(used) : null));

    /// <summary>What a weapon fires by itself, or nothing.</summary>
    internal FalloutFormKey? WeaponProjectile(FalloutFormKey weapon)
    {
        var source = records.GetEffective(weapon);
        if (source.Signature != "WEAP") return null;
        var data = source.ReadSubrecords().FirstOrDefault(field => field.Signature == "DNAM").Data;
        return data.Length < 40 ? null : source.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data.Span[36..]));
    }

    // People were noted as struck before they felt it; a thing is noted here.
    private void HitMarked(FalloutFormKey victim, FalloutReferenceHit hit)
    {
        if (!FalloutReferenceHitEvents.IsActor(records, victim)) NoteBlow(victim, hit.Attacker, hit.Weapon, null);
        BlowLanded(victim, hit.Attacker, hit.Weapon, hit.Kind == FalloutReferenceHitKind.Melee);
    }

    /// <summary>A blow has landed on somebody or something.</summary>
    internal void BlowLanded(FalloutFormKey victim, FalloutFormKey attacker, FalloutFormKey? weapon, bool byHand)
    {
        IDisposable Now()
        {
            BlowInHand = byHand ? victim : null;
            return new Until(() => BlowInHand = null);
        }
        if (Wanted(FalloutScriptOccasion.Hit)) Raise(new(FalloutScriptOccasion.Hit, victim, victim, attacker, [Id(victim), Id(attacker)]) { While = Now });
        if (weapon is not null && Wanted(FalloutScriptOccasion.HitWith)) Raise(new(FalloutScriptOccasion.HitWith, victim, victim, weapon, [Id(victim), Id(weapon)]) { While = Now });
    }

    /// <summary>The player takes a blow or a blast; one from nobody is told to nobody.</summary>
    internal void PlayerStruck(FalloutWeaponDamage damage)
    {
        if (damage.By is not { } attacker) return;
        var player = records.RuntimeFormKey(0x14);
        NoteBlow(player, attacker, damage.With, damage.Blast);
        BlowLanded(player, attacker, damage.With, byHand: false);
    }

    /// <summary>A shot has reached the end of its way.</summary>
    internal void Impact(FalloutFormKey projectile, FalloutFormKey shooter, FalloutFormKey? weapon, FalloutFormKey? struck, Vector3 point)
    {
        var shot = _lastImpact = new(projectile, shooter, weapon, struck);
        if (!Wanted(FalloutScriptOccasion.ProjectileImpact) || LivePlayer?.Invoke() is not { } here || LiveUnitsToMetres?.Invoke() is not (> 0 and var units)) return;
        var at = new FalloutReferencePlacement(here.Cell, [point.X / units, -point.Z / units, point.Y / units], [0, 0, 0]);
        Raise(new(FalloutScriptOccasion.ProjectileImpact, null, projectile, null, [])
        {
            // The shot itself is gone, so a marker stands in its place while the functions run, and goes with them.
            Stand = () => (ImpactInHand = shot with { Marker = records.RuntimeFormKey(Place(records.RuntimeFormKey(ImpactMarker), at)) }).Marker,
            While = () => new Until(() =>
            {
                if (ImpactInHand?.Marker is { } marker) Get(marker).DeletePending = true;
                ImpactInHand = null;
            }),
        });
    }

    // The marker without a shape of its own that both games keep under this number.
    private const uint ImpactMarker = 0x3b;

    internal void Crafted(FalloutRecipe recipe, int quantity)
    {
        if (!Wanted(FalloutScriptOccasion.Craft)) return;
        foreach (var made in recipe.Outputs)
            Raise(new(FalloutScriptOccasion.Craft, records.RuntimeFormKey(0x14), made.Form, null, [Id(made.Form), (double)quantity * made.Count]));
    }

    internal void LocationDiscovered(FalloutFormKey marker)
    {
        if (Wanted(FalloutScriptOccasion.LocationDiscovered)) Raise(new(FalloutScriptOccasion.LocationDiscovered, records.RuntimeFormKey(0x14), marker, null, [Id(marker)]));
    }

    internal void AidTaken(FalloutFormKey who, FalloutFormKey item)
    {
        if (Wanted(FalloutScriptOccasion.AidUsed)) Raise(new(FalloutScriptOccasion.AidUsed, who, item, null, [Id(item)]));
    }

    private void Worn(FalloutFormKey who, FalloutFormKey item)
    {
        if (Wanted(FalloutScriptOccasion.ActorEquip)) Raise(new(FalloutScriptOccasion.ActorEquip, who, who, item, [Id(who), Id(item)]));
    }

    // The player's things and the menus are changed in many places, and show here by comparing one frame with the last.
    private void WatchPlayer()
    {
        if (_disposed)
        {
            Handlers!.Watch = null;
            return;
        }
        var player = records.RuntimeFormKey(0x14);
        var open = Menus.Open.Where(code => code > FirstMenu).ToHashSet();
        foreach (var menu in open.Except(_openMenus)) Raise(new(FalloutScriptOccasion.MenuOpen, player, null, null, [menu], menu));
        foreach (var menu in _openMenus.Except(open)) Raise(new(FalloutScriptOccasion.MenuClose, player, null, null, [menu], menu));
        _openMenus = open;
        if (_playerInventory?.Contents is not { } things || !Wanted(FalloutScriptOccasion.Add) && !Wanted(FalloutScriptOccasion.ActorEquip))
        {
            _playerThings = null;
            return;
        }
        if (_playerThings?.Revision == things.Revision) return;
        var before = _playerThings;
        var counts = things.Items.ToDictionary(item => item.FormKey, item => item.Count);
        var worn = things.Equipped.ToHashSet();
        _playerThings = (things.Revision, counts, worn);
        if (before is null) return;
        foreach (var (item, count) in counts)
            if (count > before.Value.Counts.GetValueOrDefault(item)) Raise(new(FalloutScriptOccasion.Add, player, item, player, [Id(item), Id(player)]));
        foreach (var item in worn.Except(before.Value.Worn)) Worn(player, records.RuntimeFormKey(item));
    }

    private sealed class Until(Action end) : IDisposable
    {
        private Action? _end = end;
        public void Dispose()
        {
            var end = _end;
            _end = null;
            end?.Invoke();
        }
    }
}
