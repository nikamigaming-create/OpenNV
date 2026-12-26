using OpenNV.Runtime.SceneGraph;
using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

/// <summary>Some shots somebody fires because their routine says so: with what, at whom or what, or straight ahead.</summary>
internal sealed record NativeActorVolley(FalloutFormKey Shooter, FalloutFormKey Weapon, FalloutFormKey? Mark, int Shots, bool AlwaysHits, bool NoDamage);

// Routines that use a weapon: target practice, a firing squad, a flamer turned on a nest, a sparring match.
internal sealed partial class RuntimeNativeActorCombat
{
    private sealed record Drill(FalloutUseWeaponPackage Use, FalloutVolleys Volleys, FalloutWeaponPresentation Weapon);

    private bool AdvanceDrill(FalloutPluginRecord package, double delta)
    {
        if (_context is not { } context) return false;
        if (_drill is null)
        {
            var use = FalloutUseWeaponPackage.Read(package);
            if (DrillWeapon(use) is not { } chosen)
            {
                FalloutPackageParts.Report(package.FormKey, "using a weapon nobody has");
                return !use.Repeats;
            }
            if (use.CrouchToReload) FalloutPackageParts.Report(package.FormKey, "crouching to reload");
            _drill = new(use, new(use, Random.Shared.NextDouble), chosen);
        }
        var drill = _drill;
        if (drill.Volleys.Over) return true;
        FalloutFormKey? mark = null;
        var ready = true;
        if (drill.Use.HasMark)
        {
            mark = DeedTarget(package, "PTD2");
            // With the mark gone there is nothing left to shoot at; who shoots for as long as the routine lasts waits for it.
            if (mark is not { } target || target == _state.Reference || DeedPoint(target) is not { } point) return !drill.Use.Repeats;
            var way = point - _actor.GlobalPosition;
            way.Y = 0;
            if (way.LengthSquared() > .01f)
            {
                FacePackageDirection(way.Normalized(), delta);
                ready = (-_actor.GlobalBasis.Z).Normalized().Dot(way.Normalized()) > .94f;
            }
            if (ready && drill.Use.HoldFireWhenBlocked) ready = NothingBetween(target, point);
        }
        var pace = drill.Weapon.AttackShotsPerSecond > 0 ? 1 / drill.Weapon.AttackShotsPerSecond : 1;
        var shots = drill.Volleys.Advance(delta, ready, pace);
        if (shots <= 0) return drill.Volleys.Over;
        try
        {
            if (drill.Weapon.IsMeleeWeapon) Swing(drill, mark, context);
            else (context.FireAt ?? throw new NotSupportedException("Using a weapon has no owner of its shots."))(new(_state.Reference, drill.Weapon.Form, mark, shots, drill.Use.AlwaysHits, drill.Use.NoDamage));
        }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException)
        { FalloutPackageParts.Report(package.FormKey, $"a shot with {drill.Weapon.Form}: {error.Message}"); }
        return false;
    }

    // The weapon the routine names, taken in hand where they carry it, or the best they carry of the kind it asks for.
    private FalloutWeaponPresentation? DrillWeapon(FalloutUseWeaponPackage use)
    {
        var owned = _world.Inventory(_state.Reference, _context!.Level(), _context.Globals).Contents;
        FalloutWeaponPresentation Look(FalloutFormKey form) => _world.WeaponPresentation(form, false, owned.Item(form) is null ? (byte)0 : owned.WeaponModMask(form));
        FalloutFormKey? chosen = use.Weapon;
        if (chosen is null)
        {
            var kinds = owned.Items.Where(item => item.RecordType == "WEAP").Select(item => (item.FormKey, Weapon: Look(item.FormKey)))
                .Where(row => !row.Weapon.IsMine && !row.Weapon.IsNonDischargeAction &&
                    FalloutUseWeaponPackage.Serves(use.WeaponKind, row.Weapon.WeaponAnimationType, row.Weapon.IsMeleeWeapon)).Select(row => row.FormKey).ToArray();
            chosen = SelectCombatWeapon()?.FormKey is { } best && kinds.Contains(best) ? best : kinds.OrderByDescending(WeaponDamage).Select(form => (FalloutFormKey?)form).FirstOrDefault();
        }
        // Whoever is to use their fists always has them.
        if (chosen is null && use.WeaponKind == 21) return Look(FalloutDefaultUnarmedWeapon.Require(_records));
        if (chosen is not { } weapon) return null;
        if (owned.Item(weapon) is { } carried && !owned.Equipped.Contains(carried.RuntimeFormId))
        {
            owned.Equip(_records, weapon);
            PrepareInventoryChange();
        }
        return Look(weapon);
    }

    private int WeaponDamage(FalloutFormKey weapon) =>
        BinaryPrimitives.ReadInt16LittleEndian(_records.GetEffective(weapon).ReadSubrecords().Single(field => field.Signature == "DATA").Data.Span[12..]);

    private bool NothingBetween(FalloutFormKey target, Vector3 point)
    {
        if (FirstInReach(point + Vector3.Up * .95f) is not { } struck) return true;
        return Find(struck)?.Who == target || _context!.CollisionReference?.Invoke(struck.GetInstanceId()) == target ||
            _records.RuntimeFormId(target) == 0x14 && _context.Player() is { } player && (struck == player || player.IsAncestorOf(struck));
    }

    private Node? FirstInReach(Vector3 to)
    {
        using var query = NativeRays.Between(BodyPoint, to, _mask);
        query.Exclude = CollisionRids;
        using var hit = _actor.GetWorld3D().DirectSpaceState.IntersectRay(query);
        return hit.Count == 0 ? null : hit["collider"].AsGodotObject() as Node;
    }

    // A blow lands on whoever stands within reach of the weapon; without a mark it is a swing at the air, as in a match that is only shown.
    private void Swing(Drill drill, FalloutFormKey? mark, NativeActorCombatContext context)
    {
        if (mark is not { } target || DeedPoint(target) is not { } point) return;
        var reach = drill.Weapon.Reach * FalloutGameSettingFloats.Read(_records, "fCombatDistance") * _skeleton.UnitsToMetres;
        if (!drill.Use.AlwaysHits && _actor.GlobalPosition.DistanceTo(point) > reach + MeleeSurfaceExtent) return;
        var player = _records.RuntimeFormId(target) == 0x14;
        var damage = new FalloutWeaponDamage(WeaponDamage(drill.Weapon.Form), 1, 100, 1) { By = _state.Reference, With = drill.Weapon.Form };
        var struck = FirstInReach(point + Vector3.Up * .95f);
        if (drill.Use.NoDamage)
        {
            if (!player) _world.HitEvents.Mark(target, _state.Reference, drill.Weapon.Form, FalloutReferenceHitKind.Melee);
        }
        else if (player) context.DamagePlayer(damage, 0);
        else if (struck is not null && Find(struck) is { } body && body.Who == target)
            _ = body.Hit(struck, damage, _state.Reference, context.Level(), context.Globals, hitWeapon: drill.Weapon.Form);
        else
        {
            if (struck is not null && RuntimeNativeDestructible.Find(struck) is { } thing) thing.Hit(damage.Amount, _state.Reference);
            _world.HitEvents.Mark(target, _state.Reference, drill.Weapon.Form, FalloutReferenceHitKind.Melee);
        }
    }
}
