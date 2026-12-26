using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

/// <summary>
/// Weapons a script fires: a trap's muzzle, a marker in the sky, somebody ordered to shoot. The shot is the weapon's own, with its
/// projectile, blast, damage, sound and impact; only the hand on the trigger is missing.
/// </summary>
internal sealed partial class RuntimeNativeScriptShots(FalloutPluginStack records, FalloutReferenceWorld world, RuntimeLiveContentSource content,
    float units, uint mask, NativeActorCombatContext context) : Node3D
{
    private sealed record Armed(FalloutWeaponPresentation Weapon, FalloutWeaponShot Shot, RuntimeNativeShotEffects Effects, float Limbs);
    private sealed class Burst
    {
        internal required Armed Armed { get; init; }
        internal required FalloutFormKey Shooter { get; init; }
        internal required Func<(Vector3 From, Vector3 Way)> Aim { get; init; }
        internal required float Pause { get; init; }
        /// <summary>Whom or what every shot of it is sure to hit.</summary>
        internal FalloutFormKey? Sure { get; init; }
        internal bool Harmless { get; init; }
        internal int Left { get; set; }
        internal double Wait { get; set; }
    }

    // A burst longer than this is a script that means "keep firing"; it asks again anyway.
    private const int MostShots = 200;
    private readonly Dictionary<FalloutFormKey, Armed> _armed = [];
    private readonly List<Burst> _bursts = [];
    private readonly Random _spread = new();

    /// <param name="sure">Whom or what each shot hits, whatever is in between and however the weapon scatters.</param>
    /// <param name="harmless">The shots do no damage, yet whoever is hit is told so.</param>
    internal void Fire(FalloutFormKey weapon, FalloutFormKey shooter, int shots, Func<(Vector3 From, Vector3 Way)> aim, FalloutFormKey? sure = null, bool harmless = false)
    {
        if (shots <= 0) return;
        var armed = Arm(weapon);
        var rate = armed.Weapon.AttackShotsPerSecond > 0 ? armed.Weapon.AttackShotsPerSecond : 1;
        _bursts.RemoveAll(burst => burst.Shooter == shooter);
        var started = new Burst { Armed = armed, Shooter = shooter, Aim = aim, Pause = 1 / rate, Left = Math.Min(shots, MostShots), Sure = sure, Harmless = harmless };
        Shoot(started);
        if (started.Left > 0) _bursts.Add(started);
    }

    public override void _PhysicsProcess(double delta)
    {
        for (var index = _bursts.Count - 1; index >= 0; index--)
        {
            var burst = _bursts[index];
            if ((burst.Wait -= delta) > 0) continue;
            try { Shoot(burst); }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException)
            {
                GD.PushError($"OPENNV_SCRIPT_SHOT_UNBOUND shooter={burst.Shooter} weapon={burst.Armed.Weapon.Form} {error.Message}");
                burst.Left = 0;
            }
            if (burst.Left <= 0) _bursts.RemoveAt(index);
        }
    }

    private Armed Arm(FalloutFormKey form)
    {
        if (_armed.TryGetValue(form, out var known)) return known;
        var weapon = FalloutWeaponPresentation.Read(records, form, firstPerson: false, formLists: world.FormLists);
        var shot = FalloutWeaponShot.Read(records, form, Ammunition(form), weapon.HasAmmunitionSource);
        var effects = new RuntimeNativeShotEffects(records, content, units, null, mask);
        AddChild(effects);
        effects.PrepareProjectileModel(shot.Projectile);
        if (shot.ImpactDataSet is { } impacts)
            try { effects.PrepareImpactDataSet(impacts); }
            catch (NotSupportedException error) { GD.PushError($"OPENNV_SCRIPT_SHOT_IMPACTS weapon={form} {error.Message}"); }
        var armed = new Armed(weapon, shot, effects, LimbShare(form));
        _armed.Add(form, armed);
        return armed;
    }

    // A weapon nobody carries fires the first round its own ammunition list names.
    private FalloutFormKey? Ammunition(FalloutFormKey form)
    {
        var weapon = records.GetEffective(form);
        var field = weapon.ReadSubrecords().SingleOrDefault(field => field.Signature == "NAM0").Data;
        if (field.Length != 4 || weapon.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Span)) is not { } ammunition) return null;
        return records.GetEffective(ammunition).Signature == "FLST"
            ? FalloutFormList.Entries(records, ammunition, world.FormLists).OfType<FalloutFormKey>().First() : ammunition;
    }

    private float LimbShare(FalloutFormKey form)
    {
        var data = records.GetEffective(form).ReadSubrecords().Single(field => field.Signature == "DNAM").Data;
        return data.Length >= 120 ? FalloutProjectile.Number(data.Span, 116) : throw new NotSupportedException("Weapon limb share is unbound.");
    }

    private void Shoot(Burst burst)
    {
        burst.Left--;
        burst.Wait += burst.Pause;
        var (from, way) = burst.Aim();
        if (!from.IsFinite() || !way.IsFinite() || way.LengthSquared() < .0001f) throw new InvalidDataException("A script's shot has no direction.");
        var shot = burst.Armed.Shot;
        var each = new FalloutWeaponDamage((float)shot.BaseDamage / shot.Projectiles * FalloutAmmoEffect.DamageScale(shot.AmmoEffects), burst.Armed.Limbs, 100, 1, shot.AmmoEffects);
        for (var pellet = 0; pellet < shot.Projectiles; pellet++)
        {
            var direction = FalloutWeaponSpread.DeviateLaunch(way.Normalized(), burst.Sure is null ? Mathf.DegToRad(shot.MinimumSpread) : 0, () => _spread.NextSingle());
            if (shot.Projectile.IsInstantRayAttack) Ray(burst, from, direction, each);
            else
            {
                var flight = burst.Armed.Effects.PrepareProjectile(shot.Projectile, context.Gravity, from, direction, mask, []);
                flight.OnContact = contact =>
                {
                    if (shot.Projectile.ExplosionSource is null) Strike(burst, contact.Collider, contact.Collision, contact.Point, contact.Normal, contact.Direction, each);
                };
                if (shot.Projectile.ExplosionSource is { } blast) flight.OnDetonate = point => Explode(burst, blast, point);
                burst.Armed.Effects.LaunchProjectile(flight);
            }
        }
        if (burst.Armed.Weapon.Sounds.TryGetValue("shoot", out var sound)) burst.Armed.Effects.Sound(sound, from);
        var at = from / units;
        world.Noises.Make(burst.Shooter, at.X, -at.Z, at.Y, world.Loudness(burst.Armed.Weapon.Form), false);
    }

    private void Ray(Burst burst, Vector3 from, Vector3 direction, FalloutWeaponDamage damage)
    {
        var source = burst.Armed.Shot.Projectile;
        var query = NativeRays.Between(from, from + direction * Math.Min(source.Range * units, 2000), mask);
        query.CollideWithAreas = true;
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        if (burst.Sure is { } sure) hit = Through(query, hit, sure);
        var end = hit.Count == 0 ? NativeHold.Keep(query).To : hit["position"].AsVector3();
        if (source.Type == 4) burst.Armed.Effects.Beam(source, from, end);
        if (hit.Count == 0) return;
        if (source.ExplosionSource is { } blast) Explode(burst, blast, end);
        else Strike(burst, hit["collider"].AsGodotObject() as Node, hit, end, hit["normal"].AsVector3(), direction, damage);
    }

    // What a shot that cannot miss goes on to hit: the mark itself if it stands anywhere on the way, else whatever comes first.
    private Godot.Collections.Dictionary Through(PhysicsRayQueryParameters3D query, Godot.Collections.Dictionary first, FalloutFormKey mark)
    {
        var hit = first;
        var passed = NativeHold.Keep(new Godot.Collections.Array<Rid>(query.Exclude));
        for (var turn = 0; turn < 16 && hit.Count != 0; turn++)
        {
            if (Struck(hit["collider"].AsGodotObject() as Node) == mark) return hit;
            passed.Add(hit["rid"].AsRid());
            query.Exclude = passed;
            hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        }
        return first;
    }

    private FalloutFormKey? Struck(Node? collider) => collider is null ? null :
        context.Player() is { } player && (collider == player || player.IsAncestorOf(collider)) ? records.RuntimeFormKey(0x14) :
        RuntimeNativeActorCombat.Find(collider)?.Who ?? context.CollisionReference?.Invoke(collider.GetInstanceId());

    private void Explode(Burst burst, FalloutExplosion blast, Vector3 point)
    {
        world.Impact(burst.Armed.Shot.Projectile.Form, burst.Shooter, burst.Armed.Shot.Weapon, null, point);
        try { burst.Armed.Effects.Explosion(blast, point); }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
        { GD.PushError($"OPENNV_EXPLOSION_EFFECT_UNBOUND shooter={burst.Shooter} {error.Message}"); }
        if (burst.Harmless)
        {
            if (burst.Sure is { } mark) Touch(burst, mark);
            return;
        }
        _ = RuntimeNativeExplosionCombat.Detonate(this, this, records, blast, new(blast.Damage, burst.Armed.Limbs, 100, 1), point, mask, units,
            burst.Shooter, context.Level(), context.Globals, context.Player(), context.DamagePlayer, burst.Armed.Shot.OnHitBehavior, () => _spread.NextSingle());
    }

    // A shot that does no harm is felt all the same: scripts wait for it.
    private void Touch(Burst burst, FalloutFormKey struck)
    {
        if (struck == records.RuntimeFormKey(0x14)) return;
        world.RecordActorWeaponContact(struck, burst.Shooter, burst.Armed.Shot.Weapon, null);
        world.HitEvents.Mark(struck, burst.Shooter, burst.Armed.Shot.Weapon, FalloutReferenceHitKind.Projectile);
    }

    private void Strike(Burst burst, Node? collider, Godot.Collections.Dictionary collision, Vector3 point, Vector3 normal, Vector3 direction, FalloutWeaponDamage damage)
    {
        var shot = burst.Armed.Shot;
        var player = context.Player();
        FalloutActorHit? struck = null;
        var flesh = false;
        world.Impact(shot.Projectile.Form, burst.Shooter, shot.Weapon, collider is null ? null : context.CollisionReference?.Invoke(collider.GetInstanceId()), point);
        if (burst.Harmless)
        {
            if (Struck(collider) is { } touched)
            {
                flesh = touched == records.RuntimeFormKey(0x14) || FalloutReferenceHitEvents.IsActor(records, touched);
                Touch(burst, touched);
            }
        }
        else if (collider is not null && RuntimeNativeDestructible.Find(collider) is { } destructible) destructible.Hit(damage.Amount, burst.Shooter);
        if (burst.Harmless) { }
        else if (player is not null && collider is not null && (collider == player || player.IsAncestorOf(collider)))
        {
            flesh = true;
            context.DamagePlayer(damage with { By = burst.Shooter, With = shot.Weapon }, collider == player ? (byte)0 : player.CombatHitPart(collider));
            player.ReceiveWeaponTouchEffects(burst.Shooter, shot.Weapon);
        }
        else if (collider is not null && RuntimeNativeActorCombat.Find(collider) is { } combat)
            struck = combat.Hit(collider, damage, burst.Shooter, context.Level(), context.Globals, shot.OnHitBehavior, () => _spread.NextSingle(),
                hitWeapon: shot.Weapon, hitKind: FalloutReferenceHitKind.Projectile);
        else if (collider is not null && context.CollisionReference?.Invoke(collider.GetInstanceId()) is { } thing)
            world.HitEvents.Mark(thing, burst.Shooter, shot.Weapon, FalloutReferenceHitKind.Projectile);
        try
        {
            if (collider is not null && shot.ImpactDataSet is { } set && FalloutImpact.Resolve(records, set, struck is { } hit ? checked((int)hit.ImpactMaterial) :
                    flesh ? 6 : FalloutImpact.MaterialIndex(NativeNifCollisionBuilder.HitMaterial(collision))) is { } impact)
                burst.Armed.Effects.Impact(impact, point, normal, direction, collider as Node3D);
        }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
        { GD.PushError($"OPENNV_PROJECTILE_IMPACT_UNBOUND shooter={burst.Shooter} {error.Message}"); }
    }

    /// <summary>Where a placed thing stands and which way it points, as the game's own weapons see it: along its own front.</summary>
    internal static (Vector3 From, Vector3 Way) Along(FalloutReferencePlacement placement, float units, float lift)
    {
        var (pitch, turn) = (placement.RotationRadians[0], placement.RotationRadians[2]);
        return (GamebryoCoordinate.ConvertVector(new(placement.Position[0], placement.Position[1], placement.Position[2])) * units + Vector3.Up * lift,
            GamebryoCoordinate.ConvertVector(new(MathF.Sin(turn) * MathF.Cos(pitch), MathF.Cos(turn) * MathF.Cos(pitch), -MathF.Sin(pitch))));
    }
}
