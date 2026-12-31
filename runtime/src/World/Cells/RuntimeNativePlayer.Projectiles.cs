using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    private sealed class PlayerProjectileTrace(
        Vector3 direction,
        Godot.Collections.Dictionary collision,
        Node? collider,
        string? reference,
        FalloutFormKey? hitReference,
        Vector3 point,
        float damageDelaySeconds,
        int? terminalHavokLayer)
    {
        internal Vector3 Direction { get; } = direction;
        internal Godot.Collections.Dictionary Collision { get; } = collision;
        internal Node? Collider { get; } = collider;
        internal string? Reference { get; } = reference;
        internal FalloutFormKey? HitReference { get; } = hitReference;
        internal Vector3 Point { get; } = point;
        internal float DamageDelaySeconds { get; } = damageDelaySeconds;
        internal int? TerminalHavokLayer { get; } = terminalHavokLayer;
        internal FalloutActorHit? ActorHit { get; set; }
        internal bool ObjectDamageApplied { get; set; }
        internal bool HitEventMarked { get; set; }
        internal VatsShotOwner? VatsOwner { get; init; }
        internal FalloutVatsSession.Publication? VatsPublication { get; set; }
    }

    private readonly record struct PlayerProjectileDamageSummary(
        int HitCount,
        int ActorHitCount,
        int PendingActorHits,
        int PendingEvents,
        int ImpactRequests,
        FalloutActorHit? LastDamage);

    private sealed class PendingProjectileImpact
    {
        internal FalloutPluginStack Records { get; }
        internal FalloutWeaponShot Shot { get; }
        internal FalloutWeaponDamage? Damage { get; }
        internal FalloutWeaponDamage? ExplosionDamage { get; }
        internal RuntimeNativeActorCombat? Combat { get; }
        internal FalloutFormKey Attacker { get; }
        internal int? AttackerLevel { get; }
        internal FalloutGlobalState? Globals { get; }
        internal PlayerProjectileTrace Trace { get; }
        internal float RemainingSeconds { get; set; }

        internal PendingProjectileImpact(FalloutPluginStack records, FalloutWeaponShot shot,
            FalloutWeaponDamage? damage, FalloutWeaponDamage? explosionDamage, RuntimeNativeActorCombat? combat, FalloutFormKey attacker,
            int? attackerLevel, FalloutGlobalState? globals, PlayerProjectileTrace trace)
        {
            Records = records;
            Shot = shot;
            Damage = damage;
            ExplosionDamage = explosionDamage;
            Combat = combat;
            Attacker = attacker;
            AttackerLevel = attackerLevel;
            Globals = globals;
            Trace = trace;
            RemainingSeconds = trace.DamageDelaySeconds;
        }
    }

    private readonly List<PendingProjectileImpact> _pendingProjectileImpacts = [];
    private int _lastProjectileTransparentLayerPassThroughs;
    private int _lastProjectileTransparentLayerUnresolvedContacts;
    private object? _lastHitscanImpact;
    internal int PendingProjectileImpactCount => _pendingProjectileImpacts.Count;
    internal object? LastHitscanImpact => _lastHitscanImpact;
    internal object PendingProjectileImpactState => _pendingProjectileImpacts.Select(pending => new
    {
        weapon = pending.Shot.Weapon.ToString(),
        projectile = pending.Shot.Projectile.Form.ToString(),
        reference = pending.Trace.Reference,
        remainingSeconds = pending.RemainingSeconds,
        actorDamage = pending.Damage is not null && pending.Combat is not null,
        impact = pending.Shot.ImpactDataSet is not null
    }).ToArray();

    private IReadOnlyList<PlayerProjectileTrace> TraceProjectiles(Vector3 origin, Vector3 direction,
        float medianSpreadDegrees)
    {
        var shot = _shot ?? throw new InvalidOperationException("Projectile source is absent.");
        _lastProjectileTransparentLayerPassThroughs = 0;
        _lastProjectileTransparentLayerUnresolvedContacts = 0;
        var traces = new List<PlayerProjectileTrace>();
        for (var index = 0; index < shot.Projectiles; index++)
        {
            var pelletDirection = FalloutWeaponSpread.Deviate(
                direction,
                medianSpreadDegrees,
                _weaponHandling!.NextShotRandomUnit);
            pelletDirection = VatsMissDirection(origin, pelletDirection);
            var end = origin + pelletDirection * (shot.Projectile.Range * UnitsToMeters);
            if (!shot.Projectile.PassesThroughActors && !shot.Projectile.PassesThroughSmallTransparent)
            {
                AddTrace(origin, end, pelletDirection, SelfQueryBodies);
                continue;
            }

            var exclusions = NativeHold.Keep(new Godot.Collections.Array<Rid>());
            foreach (var body in SelfQueryBodies) exclusions.Add(body);
            var start = origin;
            int? terminalHavokLayer = null;
            while (start.DistanceTo(end) > .001f)
            {
                var collision = RuntimeNativeProjectileCollision.CastThroughSmallTransparent(GetWorld3D(),
                    shot.Projectile, start, end, CollisionMask | CollisionLayer, exclusions,
                out var passedThrough, out var unresolvedLayers, out var hitLayer);
                _lastProjectileTransparentLayerPassThroughs += passedThrough;
                _lastProjectileTransparentLayerUnresolvedContacts += unresolvedLayers;
                terminalHavokLayer = hitLayer;
                if (!collision.TryGetValue("collider", out var value) || value.AsGodotObject() is not Node collider)
                {
                    traces.Add(MakeTrace(pelletDirection, collision, null, end, terminalHavokLayer));
                    break;
                }

                var point = collision.TryGetValue("position", out var position) ? position.AsVector3() : end;
                if (shot.Projectile.PassesThroughActors && RuntimeNativeActorCombat.Find(collider) is { } combat)
                {
                    traces.Add(MakeTrace(pelletDirection, collision, collider, point, terminalHavokLayer));

                    var added = 0;
                    foreach (var body in combat.CollisionRids)
                    {
                        if (exclusions.Contains(body)) continue;
                        exclusions.Add(body);
                        added++;
                    }
                    if (added == 0)
                        throw new InvalidDataException($"Flame projectile {shot.Projectile.Form} cannot advance past actor collision {ShotReference(collider) ?? collider.Name}.");
                    start = point + pelletDirection * .001f;
                    continue;
                }

                traces.Add(MakeTrace(pelletDirection, collision, collider, point, terminalHavokLayer));
                break;
            }
        }
        return traces;

        void AddTrace(Vector3 from, Vector3 to, Vector3 pelletDirection, Godot.Collections.Array<Rid> exclusions)
        {
            var collision = CastShotRay(from, to, exclusions);
            var collider = collision.TryGetValue("collider", out var value) ? value.AsGodotObject() as Node : null;
            var point = collision.TryGetValue("position", out var position) ? position.AsVector3() : to;
            traces.Add(MakeTrace(pelletDirection, collision, collider, point));
        }

        PlayerProjectileTrace MakeTrace(Vector3 pelletDirection, Godot.Collections.Dictionary collision,
            Node? collider, Vector3 point, int? terminalHavokLayer = null)
        {
            var delay = shot.Projectile.HitscanImpactDelaySeconds(origin.DistanceTo(point), UnitsToMeters);
            return new(pelletDirection, collision, collider, ShotReference(collider), HitReference(collider), point, delay,
                terminalHavokLayer)
            { VatsOwner = CaptureVatsShotOwner() };
        }
    }

    private List<RuntimeNativeProjectileFlight> PrepareProjectileFlights(
        Vector3 origin, Vector3 direction, float medianSpreadDegrees, FalloutWeaponDamage damage)
    {
        var shot = _shot ?? throw new InvalidOperationException("Projectile source is absent.");
        var effects = _shotEffects ?? throw new InvalidOperationException("Projectile effects owner is absent.");
        var flights = new List<RuntimeNativeProjectileFlight>(shot.Projectiles);
        var vatsOwner = CaptureVatsShotOwner();
        FalloutWeaponDamage? explosionDamage = shot.Projectile.ExplosionSource is { } explosion
            ? (_damage ?? throw new InvalidOperationException("Player damage owner is absent.")).Resolve(shot, explosion.Damage)
            : null;
        var speed = shot.Projectile.Type == 2 ? PerkValue(FalloutPerkPoint.ThrowSpeed, shot.Projectile.Speed, shot.Weapon) : shot.Projectile.Speed;
        if (vatsOwner is null && _firstPerson?.Weapon is { IsThrownWeapon: true }) speed *= _throwSpeed;
        try
        {
            for (var index = 0; index < shot.Projectiles; index++)
            {
                var projectileDirection = FalloutWeaponSpread.Deviate(
                    direction, medianSpreadDegrees, _weaponHandling!.NextShotRandomUnit);
                projectileDirection = VatsMissDirection(origin, projectileDirection);
                var flight = effects.PrepareProjectile(shot.Projectile with { Speed = speed },
                    _configuration.Simulation.GravityMetersPerSecondSquared,
                    origin, projectileDirection, CollisionMask | CollisionLayer, SelfQueryBodies);
                flight.OnContact = contact =>
                {
                    ApplyProjectileFlightContact(shot, damage, contact, vatsOwner);
                    if (vatsOwner is not null && _damageError is { } error) throw new InvalidOperationException(error);
                };
                // What was well thrown goes off where it arrives.
                if (vatsOwner is { Attack: { Success: true, Target: var meant } } && shot.Projectile.Type == 2 && shot.Projectile.ExplosionSource is not null)
                {
                    var near = _presentationRecords!.NumericSettings.Float("fVATSGrenadeSuccessMaxDistance") * UnitsToMeters;
                    flight.Arrived = at => TryVatsAimPoint(meant.Reference, meant.Part, out var body) && at.DistanceTo(body) <= near;
                }
                if (shot.Projectile.ExplosionSource is not null)
                    flight.OnDetonate = point =>
                    {
                        ApplyProjectileFlightDetonation(shot, explosionDamage!.Value, point);
                    };
                flights.Add(flight);
            }
            return flights;
        }
        catch
        {
            foreach (var flight in flights) flight.Free();
            throw;
        }
    }

    private void ApplyProjectileFlightContact(FalloutWeaponShot shot, FalloutWeaponDamage damage,
        RuntimeNativeProjectileContact contact, VatsShotOwner? vatsOwner)
    {
        _damageError = null;
        if (shot.Projectile.ExplosionSource is not null) return;
        var hitReference = HitReference(contact.Collider);
        Impact(shot, hitReference, contact.Point);
        var destructible = contact.Collider is { } objectCollider ? RuntimeNativeDestructible.Find(objectCollider) : null;
        FalloutActorHit? actorHit = null;
        if (contact.Collider is { } collider && RuntimeNativeActorCombat.Find(collider) is { } combat)
        {
            try
            {
                actorHit = combat.Hit(collider, damage, _presentationRecords!.RuntimeFormKey(0x14),
                    _combatLevel!(), _combatGlobals!, shot.OnHitBehavior, _weaponHandling!.NextShotRandomUnit,
                    hitWeapon: shot.Weapon, hitKind: FalloutReferenceHitKind.Projectile);
                combat.NailLimbs(shot.Projectile, actorHit, contact.Direction);
                GD.Print($"OPENNV_WEAPON_PROJECTILE_ACTOR_HIT projectile={shot.Projectile.Form} reference={actorHit.Reference} part={actorHit.Part} damage={actorHit.HealthDamage:R}");
            }
            catch (Exception error)
            {
                _damageError = error.Message;
                GD.PushError($"OPENNV_ACTOR_DAMAGE_UNBOUND reference={ShotReference(collider)} {error.Message}");
            }
        }

        if (contact.Collider is not null && shot.ImpactDataSet is { } impactSet) TryShotEffect("flight-impact", () =>
        {
            var material = actorHit is { } hit
                ? checked((int)hit.ImpactMaterial)
                : ShotMaterial(contact.Collision);
            if (FalloutImpact.Resolve(_presentationRecords!, impactSet, material) is { } impact)
                _shotEffects!.Impact(impact, contact.Point, contact.Normal, contact.Direction, contact.Collider as Node3D);
        });
        // Replacing a destruction-stage model can free the contact collider.
        // Resolve the impact's source material before advancing that stage.
        if (destructible is not null)
        {
            try { destructible.Hit(damage.Amount, _presentationRecords!.RuntimeFormKey(0x14)); }
            catch (Exception error)
            {
                _damageError = error.Message;
                GD.PushError("OPENNV_OBJECT_DAMAGE_UNBOUND " + error.Message);
            }
        }
        if (actorHit is null && _damageError is null)
            if (!MarkWeaponHit(hitReference, _presentationRecords!.RuntimeFormKey(0x14), shot.Weapon, FalloutReferenceHitKind.Projectile) &&
                hitReference is not null) _damageError = _hitEventError;
        RecordVatsImpact(vatsOwner, actorHit);
    }

    private void ApplyProjectileFlightDetonation(FalloutWeaponShot shot, FalloutWeaponDamage blastDamage, Vector3 point)
    {
        if (shot.Projectile.ExplosionSource is not { } explosion) return;
        Impact(shot, null, point);
        TryShotEffect("explosion", () => _shotEffects!.Explosion(explosion, point));
        _lastExplosion = RuntimeNativeExplosionCombat.Detonate(this, this, _presentationRecords!, Widened(explosion),
            blastDamage, point, CollisionMask | CollisionLayer, _configuration.World.GameUnitsToMeters,
            _presentationRecords!.RuntimeFormKey(0x14), _combatLevel!(), _combatGlobals!, this,
            _damageSelf ?? throw new InvalidOperationException("Player self-damage owner is absent."),
            shot.OnHitBehavior, _weaponHandling!.NextShotRandomUnit);
        GD.Print($"OPENNV_WEAPON_EXPLOSION weapon={shot.Weapon} explosion={explosion.Form} result={System.Text.Json.JsonSerializer.Serialize(_lastExplosion)}");
    }

    private PlayerProjectileDamageSummary ApplyProjectileTraces(IReadOnlyList<PlayerProjectileTrace> traces, FalloutWeaponShot shot,
        FalloutWeaponDamage resolvedDamage, FalloutWeaponDamage? explosionDamage)
    {
        _damageError = null;
        var hitCount = 0;
        var actorHitCount = 0;
        var pendingActorHits = 0;
        var pendingEvents = 0;
        var impactRequests = 0;
        FalloutActorHit? lastDamage = null;
        var records = _presentationRecords ?? throw new InvalidOperationException("Projectile records are absent.");
        var attacker = records.RuntimeFormKey(0x14);
        var impactSet = shot.ImpactDataSet;
        foreach (var trace in traces)
        {
            if (trace.Collider is not { } collider) continue;
            hitCount++;
            var combat = RuntimeNativeActorCombat.Find(collider);
            var destructible = RuntimeNativeDestructible.Find(collider);
            var actorDamage = combat is not null;
            var objectDamage = destructible is not null;
            if (impactSet is not null) impactRequests++;
            if (!actorDamage && !objectDamage && explosionDamage is null && impactSet is null && trace.HitReference is null) continue;
            int? level = actorDamage || explosionDamage is not null ? _combatLevel!() : null;
            var globals = actorDamage || explosionDamage is not null ? _combatGlobals : null;
            if ((actorDamage || explosionDamage is not null) && globals is null)
            {
                _damageError = "Player global combat state is absent.";
                GD.PushError($"OPENNV_ACTOR_DAMAGE_UNBOUND reference={trace.Reference} {_damageError}");
                actorDamage = false;
            }

            if (trace.DamageDelaySeconds > 0)
            {
                if (trace.VatsOwner is { } owner) trace.VatsPublication = _vatsPublications.Begin(owner.Session);
                _pendingProjectileImpacts.Add(new(records, shot, actorDamage || objectDamage ? resolvedDamage : (FalloutWeaponDamage?)null,
                    explosionDamage, actorDamage ? combat : null, attacker, level, globals, trace));
                pendingEvents++;
                if (actorDamage) pendingActorHits++;
                continue;
            }

            var applied = CompleteProjectileImpact(trace, actorDamage ? combat : null,
                actorDamage || objectDamage ? resolvedDamage : (FalloutWeaponDamage?)null, explosionDamage, impactSet, records, shot, attacker, level, globals);
            if (applied is { } hit)
            {
                lastDamage = hit;
                actorHitCount++;
            }
        }
        return new(hitCount, actorHitCount, pendingActorHits, pendingEvents, impactRequests, lastDamage);
    }

    private FalloutActorHit? CompleteProjectileImpact(PlayerProjectileTrace trace, RuntimeNativeActorCombat? combat,
        FalloutWeaponDamage? damage, FalloutWeaponDamage? explosionDamage, FalloutFormKey? impactSet, FalloutPluginStack records, FalloutWeaponShot shot,
        FalloutFormKey attacker, int? level, FalloutGlobalState? globals)
    {
        FalloutActorHit? actorHit = null;
        if (shot.Projectile.ExplosionSource is null) Impact(shot, trace.HitReference, trace.Point);
        var destructible = trace.Collider is { } objectCollider ? RuntimeNativeDestructible.Find(objectCollider) : null;
        try { RuntimeNativeProjectileImpulse.Apply(records, shot.Projectile, trace.Collider, trace.Point, trace.Direction, UnitsToMeters); }
        catch (Exception error)
        {
            _damageError = error.Message;
            GD.PushError("OPENNV_PROJECTILE_IMPULSE_UNBOUND " + error.Message);
        }
        if (trace.Collider is { } collider && combat is not null && damage is { } resolvedDamage)
        {
            try
            {
                actorHit = combat.Hit(collider, resolvedDamage, attacker,
                    level ?? throw new InvalidOperationException("Projectile impact has no attacker level."),
                    globals ?? throw new InvalidOperationException("Projectile impact has no global state."),
                    shot.OnHitBehavior, _weaponHandling!.NextShotRandomUnit,
                    hitWeapon: shot.Weapon, hitKind: FalloutReferenceHitKind.Projectile);
                combat.NailLimbs(shot.Projectile, actorHit, trace.Direction);
                trace.ActorHit = actorHit;
                trace.HitEventMarked = true;
                GD.Print($"OPENNV_WEAPON_PROJECTILE_ACTOR_HIT projectile={shot.Projectile.Form} reference={actorHit.Reference} part={actorHit.Part} damage={actorHit.HealthDamage:R} delayed={trace.DamageDelaySeconds:R}");
            }
            catch (Exception error)
            {
                _damageError = error.Message;
                GD.PushError($"OPENNV_ACTOR_DAMAGE_UNBOUND reference={trace.Reference} {error.Message}");
            }
        }

        if (trace.Collider is { } hitCollider && impactSet is { } set)
        {
            TryShotEffect("impact", () =>
            {
                var material = actorHit is { } hit
                    ? checked((int)hit.ImpactMaterial)
                    : ShotMaterial(trace.Collision);
                if (FalloutImpact.Resolve(records, set, material) is { } impact)
                    _shotEffects!.Impact(impact, trace.Point, trace.Collision["normal"].AsVector3(),
                        trace.Direction, hitCollider as Node3D);
            });
        }
        if (destructible is not null && damage is { } objectDamage)
        {
            try
            {
                destructible.Hit(objectDamage.Amount, attacker);
                trace.ObjectDamageApplied = true;
            }
            catch (Exception error)
            {
                _damageError = error.Message;
                GD.PushError("OPENNV_OBJECT_DAMAGE_UNBOUND " + error.Message);
            }
        }
        if (actorHit is null && _damageError is null)
        {
            trace.HitEventMarked = MarkWeaponHit(trace.HitReference, attacker, shot.Weapon, FalloutReferenceHitKind.Projectile);
            if (!trace.HitEventMarked && trace.HitReference is not null) _damageError = _hitEventError;
        }
        if (explosionDamage is { } blastDamage)
        {
            try { ApplyProjectileFlightDetonation(shot, blastDamage, trace.Point); }
            catch (Exception error)
            {
                _damageError = error.Message;
                GD.PushError($"OPENNV_HITSCAN_EXPLOSION_UNBOUND projectile={shot.Projectile.Form} {error.Message}");
            }
        }
        RecordVatsImpact(trace.VatsOwner, actorHit);
        return actorHit;
    }

    private void AdvancePendingProjectileImpacts(float delta)
    {
        if (!float.IsFinite(delta) || delta <= 0) return;
        for (var index = _pendingProjectileImpacts.Count - 1; index >= 0; index--)
        {
            var pending = _pendingProjectileImpacts[index];
            pending.RemainingSeconds = Math.Max(0, pending.RemainingSeconds - delta);
            if (pending.RemainingSeconds > 0) continue;
            _pendingProjectileImpacts.RemoveAt(index);
            _damageError = null;
            if (pending.Trace.Collider is not { } collider || !IsInstanceValid(collider) || collider.IsQueuedForDeletion())
            {
                _damageError = "Hitscan target left the scene before source impact time.";
                _lastHitscanImpact = new
                {
                    weapon = pending.Shot.Weapon.ToString(),
                    projectile = pending.Shot.Projectile.Form.ToString(),
                    reference = pending.Trace.Reference,
                    state = "target-unbound",
                    error = _damageError
                };
                GD.PushError($"OPENNV_HITSCAN_TARGET_UNBOUND projectile={pending.Shot.Projectile.Form} reference={pending.Trace.Reference} {_damageError}");
                RetainVatsPublicationFailure(pending.Trace.VatsOwner, new InvalidOperationException(_damageError));
                if (pending.Trace.VatsPublication is { } missingTargetPublication) _vatsPublications.Finish(missingTargetPublication);
                continue;
            }
            var combat = pending.Combat is { } target && IsInstanceValid(target) && !target.IsQueuedForDeletion()
                ? target
                : null;
            if (pending.Damage is not null && combat is null && RuntimeNativeDestructible.Find(collider) is null)
            {
                _damageError = "Hitscan actor combat owner left the scene before source impact time.";
                GD.PushError($"OPENNV_HITSCAN_TARGET_UNBOUND projectile={pending.Shot.Projectile.Form} reference={pending.Trace.Reference} {_damageError}");
            }
            FalloutActorHit? hit = null;
            try
            {
                hit = CompleteProjectileImpact(pending.Trace, combat, pending.Damage, pending.ExplosionDamage, pending.Shot.ImpactDataSet,
                    pending.Records, pending.Shot, pending.Attacker, pending.AttackerLevel, pending.Globals);
            }
            catch (Exception error)
            {
                _damageError = error.Message;
                GD.PushError($"OPENNV_HITSCAN_IMPACT_UNBOUND projectile={pending.Shot.Projectile.Form} {error.Message}");
            }
            if (pending.Trace.VatsOwner is not null && _damageError is { } delayedError)
                RetainVatsPublicationFailure(pending.Trace.VatsOwner, new InvalidOperationException(delayedError));
            if (pending.Trace.VatsPublication is { } publication) _vatsPublications.Finish(publication);
            _lastHitscanImpact = new
            {
                weapon = pending.Shot.Weapon.ToString(),
                projectile = pending.Shot.Projectile.Form.ToString(),
                reference = pending.Trace.Reference,
                delaySeconds = pending.Trace.DamageDelaySeconds,
                state = hit is not null ? "actor-damaged" : pending.Trace.ObjectDamageApplied ? "object-damaged" :
                    pending.Damage is not null ? "damage-unbound" : "impact-resolved",
                hitEventMarked = pending.Trace.HitEventMarked,
                healthDamage = hit?.HealthDamage,
                healthBefore = hit?.HealthBefore,
                healthAfter = hit?.HealthAfter,
                part = hit?.Part,
                died = hit?.Died,
                error = _damageError
            };
            GD.Print($"OPENNV_HITSCAN_IMPACT projectile={pending.Shot.Projectile.Form} reference={pending.Trace.Reference} delay={pending.Trace.DamageDelaySeconds:R} healthDamage={hit?.HealthDamage}");
        }
    }
}
