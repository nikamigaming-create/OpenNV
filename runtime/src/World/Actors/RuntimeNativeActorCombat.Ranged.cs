using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private FalloutWeaponShot? _enemyShot;
    private FalloutWeaponSpread? _enemyWeaponSpread;
    private RuntimeNativeShotEffects? _enemyShotEffects;
    private NativeOwnedAnimationSoundPlayer? _enemyShotSounds;
    private NativeActorMuzzle? _enemyMuzzle;
    private Godot.Collections.Array<Rid>? _enemyRayExclusions;
    private string? _muzzlePresentationError;
    private string? _casingPresentationError;
    private string? _beamPresentationError;
    private string? _impactMaterialError;

    private void ShootTarget(RuntimeNativePlayer? player)
    {
        var weapon = _enemyWeapon!;
        var handling = _enemyWeaponHandling ?? throw new InvalidOperationException("Actor weapon handling is absent.");
        var ammo = _enemyWeaponHandling!.Ammunition(weapon);
        if (_enemyShot is null || _enemyShot.Ammunition != ammo)
        {
            _enemyShot = null;
            var prepared = FalloutWeaponShot.Read(_records, weapon.Form, ammo, weapon.HasAmmunitionSource);
            prepared = FalloutWeaponModifications.Apply(_records, prepared,
                _world.Inventory(_state.Reference, _context!.Level(), _context.Globals).Contents.WeaponModMask(weapon.Form));
            prepared.RequireRuntimeAttackOwner();
            _enemyShot = prepared;
            try
            {
                if (_enemyShot.Projectile.HasMuzzleFlash || _enemyShot.Projectile.MuzzleLight is not null)
                {
                    _enemyMuzzle ??= new(_records, _content, MuzzleNode(), _skeleton.UnitsToMetres);
                    _enemyMuzzle.Prepare(_enemyShot.Projectile, encoded: false, _enemySounds);
                    _muzzlePresentationError = _enemyMuzzle.LightError;
                }
            }
            catch (Exception error)
            {
                _muzzlePresentationError = error.Message;
                GD.PushError($"OPENNV_MUZZLE_PRESENTATION_UNBOUND reference={_state.Reference} {error.Message}");
            }
        }
        if (_enemyShotEffects is null)
        {
            // Impact and explosion audio has an independent source random
            // stream, but shares this actor's retained event ledger and
            // finite-voice registry so streaming can observe actual completion.
            _enemyShotSounds = new(_records, _content, _actor, _skeleton.UnitsToMetres,
                new FalloutSoundRandomState(BitConverter.ToUInt64(System.Security.Cryptography.RandomNumberGenerator.GetBytes(sizeof(ulong)))),
                _state.AnimationSoundEvents);
            _actor.AddChild(_enemyShotSounds);
            _enemyShotEffects = new(_records, _content, _skeleton.UnitsToMetres, _mover, _mask, _enemyShotSounds);
        }
        if (!_enemyShotEffects.IsInsideTree()) _actor.AddChild(_enemyShotEffects);
        try { _enemyShotEffects.PrepareShell(weapon); _casingPresentationError = null; }
        catch (Exception error)
        {
            _casingPresentationError = error.Message;
            GD.PushError($"OPENNV_CASING_PRESENTATION_UNBOUND reference={_state.Reference} {error.Message}");
        }
        _enemyRayExclusions ??= new(_actor.FindChildren("*", "", true, false).OfType<CollisionObject3D>()
            .Select(body => body.GetRid()).Append(_mover!.GetRid()));
        var socketPose = MuzzlePose();
        var from = socketPose.Origin;
        var direction = (TargetPoint(player) - from).Normalized();
        using (var line = RuntimeNativeProjectileCollision.CastThroughSmallTransparent(_actor.GetWorld3D(),
            _enemyShot.Projectile, from, TargetPoint(player), _mask, _enemyRayExclusions,
            out _, out _, out _))
        {
            var obstruction = line.Count == 0 ? null : line["collider"].AsGodotObject() as Node;
            var isTarget = obstruction is not null && (_opponent is null
                ? player is not null && (obstruction == player || player.IsAncestorOf(obstruction))
                : Find(obstruction) == _opponent);
            if (obstruction is not null && !isTarget)
            {
                _lastAttack = new { kind = "held-muzzle-line", target = _state.Engagement!.Target.ToString(), blocker = obstruction.GetPath().ToString() };
                return;
            }
        }
        var resolvedDamage = _enemyDamage!.Resolve(_enemyShot);
        FalloutWeaponDamage? explosionDamage = _enemyShot.Projectile.IsInstantRayAttack && _enemyShot.Projectile.ExplosionSource is { } explosion
            ? _enemyDamage!.Resolve(_enemyShot, explosion.Damage)
            : null;
        var launchExtentRadians = ResolveNpcShotSpread(_enemyShot);
        if (FriendlyInsideSpread(player, from, TargetPoint(player), launchExtentRadians))
        {
            _lastAttack = new { kind = "held-friendly-spread", target = _state.Engagement!.Target.ToString(), blocker = _friendlySpreadBlocker, launchExtentRadians };
            return;
        }
        if (!_enemyShot.Projectile.IsInstantRayAttack)
        {
            ShootProjectileTarget(player, weapon, handling, from, direction, resolvedDamage, launchExtentRadians);
            return;
        }
        if (!handling.ConsumeShot(weapon, _enemyShot, _records)) return;
        MakeNoise(WeaponLoudness);
        _enemyMuzzle?.Flash();
        if (weapon.Sounds.TryGetValue("shoot", out var sound)) _enemySounds!.DispatchSound(sound);
        var before = TargetHealth(player);
        Node? lastCollider = null;
        byte? lastPart = null;
        var totalLimbDamage = 0.0f;
        var hits = 0;
        var pendingHits = 0;
        var pendingImpacts = 0;
        var pendingLimbDamage = 0.0f;
        var actorHits = 0;
        var pendingActorHits = 0;
        var actorLimbDamage = 0.0f;
        var pendingActorLimbDamage = 0.0f;
        var pellets = new List<object>(_enemyShot.Projectiles);
        var transparentLayerPassThroughs = 0;
        var transparentLayerUnresolvedContacts = 0;
        for (var pellet = 0; pellet < _enemyShot.Projectiles; pellet++)
        {
            var pelletDirection = FalloutWeaponSpread.DeviateLaunch(direction, launchExtentRadians, handling.NextShotRandomUnit);
            var exclusions = new Godot.Collections.Array<Rid>();
            foreach (var body in _enemyRayExclusions!) exclusions.Add(body);
            var end = from + pelletDirection * (_enemyShot.Projectile.Range * _skeleton.UnitsToMetres);
            var visualEnd = end;
            var start = from;
            var contacts = new List<object>();
            var contactIndex = 0;
            while (start.DistanceTo(end) > .001f)
            {
                if (contactIndex >= 128)
                    throw new NotSupportedException($"Projectile {_enemyShot.Projectile.Form} exceeded 128 actor contacts on one ray.");
                using var collision = RuntimeNativeProjectileCollision.CastThroughSmallTransparent(_actor.GetWorld3D(),
                    _enemyShot.Projectile, start, end, _mask, exclusions,
                    out var passedThrough, out var unresolvedLayers, out var terminalHavokLayer);
                transparentLayerPassThroughs += passedThrough;
                transparentLayerUnresolvedContacts += unresolvedLayers;
                if (collision.Count == 0)
                {
                    if (contacts.Count == 0)
                        contacts.Add(new
                        {
                            contact = contactIndex,
                            state = "miss",
                            transparentLayerPassThroughs = passedThrough,
                            transparentLayerUnresolvedContacts = unresolvedLayers
                        });
                    break;
                }

                var collider = collision.TryGetValue("collider", out var colliderValue)
                    ? colliderValue.AsGodotObject() as Node
                    : null;
                if (collider is null)
                {
                    contacts.Add(new { contact = contactIndex++, state = "collider-unbound", terminalHavokLayer });
                    break;
                }

                var point = collision.TryGetValue("position", out var pointValue) ? pointValue.AsVector3() : end;
                visualEnd = point;
                var normal = collision.TryGetValue("normal", out var normalValue) ? normalValue.AsVector3() : Vector3.Zero;
                byte? part = null;
                float? healthBefore = null;
                float? healthAfter = null;
                var playerHit = player is not null && (collider == player || player.IsAncestorOf(collider));
                var actorCombat = playerHit ? null : RuntimeNativeActorCombat.Find(collider);
                var actorTarget = actorCombat is not null && actorCombat != this;
                if (playerHit) part = collider == player ? (byte)0 : player!.CombatHitPart(collider);

                var delay = _enemyShot.Projectile.HitscanImpactDelaySeconds(from.DistanceTo(point), _skeleton.UnitsToMetres);
                var hasImpact = _enemyShot.ImpactDataSet is not null;
                int? impactMaterial = null;
                if (hasImpact)
                {
                    try { impactMaterial = playerHit || actorTarget ? 6 : FalloutImpact.MaterialIndex(NativeNifCollisionBuilder.HitMaterial(collision)); }
                    catch (Exception error) when (error is NotSupportedException or InvalidDataException)
                    {
                        if (_impactMaterialError != error.Message)
                            GD.PushError($"OPENNV_ACTOR_IMPACT_MATERIAL_UNBOUND reference={_state.Reference} collider={collider.GetPath()} {error.Message}");
                        _impactMaterialError = error.Message;
                    }
                }
                FalloutActorHit? actorHit = null;
                var contactHasOwner = playerHit || actorTarget || hasImpact || explosionDamage is not null;
                var impactPending = delay > 0 && contactHasOwner;
                if (impactPending)
                {
                    healthBefore = playerHit ? _context!.Vitals().ExactHitPoints : null;
                    ScheduleHitscanContact(player, _enemyShot, resolvedDamage, explosionDamage, collider, part, impactMaterial,
                        point, normal, pelletDirection, delay);
                    pendingImpacts++;
                    if (playerHit)
                    {
                        pendingHits++;
                        pendingLimbDamage += resolvedDamage.Amount * resolvedDamage.LimbMultiplier;
                    }
                    if (actorTarget)
                    {
                        pendingActorHits++;
                        pendingActorLimbDamage += resolvedDamage.Amount * resolvedDamage.LimbMultiplier;
                    }
                }
                else if (contactHasOwner)
                {
                    var result = CompleteHitscanContact(player, _enemyShot, resolvedDamage, explosionDamage, collider, part,
                        impactMaterial, point, normal, pelletDirection, delay);
                    healthBefore = result.HealthBefore;
                    healthAfter = result.HealthAfter;
                    actorHit = result.ActorHit;
                    if (result.PlayerHit)
                    {
                        totalLimbDamage += resolvedDamage.Amount * resolvedDamage.LimbMultiplier;
                        ++hits;
                    }
                    if (actorHit is { } targetHit)
                    {
                        actorLimbDamage += targetHit.LimbDamage;
                        ++actorHits;
                    }
                }

                contacts.Add(new
                {
                    contact = contactIndex++,
                    collider = collider.GetPath().ToString(),
                    part,
                    targetActor = actorHit?.Reference.ToString(),
                    actorPart = actorHit?.Part,
                    actorDamage = actorHit?.HealthDamage,
                    actorLimbDamage = actorHit?.LimbDamage,
                    state = impactPending ? "impact-pending" : part is not null ? "player-hit" : actorHit is not null ? "actor-hit" : "impact",
                    impactDelaySeconds = delay,
                    transparentLayerPassThroughs = passedThrough,
                    transparentLayerUnresolvedContacts = unresolvedLayers,
                    colliderHavokLayer = terminalHavokLayer,
                    point = new[] { point.X, point.Y, point.Z },
                    damage = part is null ? (float?)null : resolvedDamage.Amount,
                    limbDamage = part is null ? (float?)null : resolvedDamage.Amount * resolvedDamage.LimbMultiplier,
                    healthBefore,
                    healthAfter,
                    direction = new[] { pelletDirection.X, pelletDirection.Y, pelletDirection.Z }
                });
                lastCollider = collider;
                if (part is not null) lastPart = part;

                if (!_enemyShot.Projectile.PassesThroughActors || !(playerHit || actorTarget)) break;
                var actorBodies = playerHit ? player!.CombatCollisionRids : actorCombat!.CollisionRids;
                var added = 0;
                foreach (var body in actorBodies)
                {
                    if (exclusions.Contains(body)) continue;
                    exclusions.Add(body);
                    added++;
                }
                if (added == 0)
                    throw new InvalidDataException($"Flame projectile {_enemyShot.Projectile.Form} cannot advance past actor collision {collider.GetPath()}.");
                start = point + pelletDirection * .001f;
            }
            pellets.Add(new { index = pellet, contacts, direction = new[] { pelletDirection.X, pelletDirection.Y, pelletDirection.Z } });
            if (_enemyShot.Projectile.Type == 4)
            {
                try { _enemyShotEffects.Beam(_enemyShot.Projectile, from, visualEnd); _beamPresentationError = null; }
                catch (Exception error)
                {
                    _beamPresentationError = error.Message;
                    GD.PushError($"OPENNV_ACTOR_BEAM_UNBOUND reference={_state.Reference} {error.Message}");
                }
            }
        }
        if (!weapon.IsThrownWeapon && !weapon.IsMine && _enemyObject?.HasSocket("ShellCasingNode") == true && _casingPresentationError is null && weapon.ShellModel is not null && GetViewport().GetCamera3D() is { } camera)
        {
            try { _enemyShotEffects.EjectCasing((_enemyObject ?? throw new NotSupportedException("Embedded weapon casing socket is unbound.")).Socket(_skeleton, "ShellCasingNode"), camera.GlobalPosition); }
            catch (Exception error)
            {
                _casingPresentationError = error.Message;
                GD.PushError($"OPENNV_CASING_PRESENTATION_UNBOUND reference={_state.Reference} {error.Message}");
            }
        }
        var after = TargetHealth(player);
        _lastAttack = new
        {
            kind = "source-weapon-Hit",
            target = _state.Engagement!.Target.ToString(),
            weapon = weapon.Form.ToString(),
            loaded = _enemyWeaponHandling.Loaded(weapon.Form),
            collider = lastCollider?.GetPath().ToString(),
            part = lastPart,
            projectiles = _enemyShot.Projectiles,
            hits,
            pendingHits,
            pendingImpacts,
            actorHits,
            pendingActorHits,
            transparentLayerPassThroughs,
            transparentLayerUnresolvedContacts,
            damage = resolvedDamage.Amount,
            limbDamage = totalLimbDamage,
            pendingLimbDamage,
            actorLimbDamage,
            pendingActorLimbDamage,
            launchExtentRadians,
            healthBefore = before,
            healthAfter = after,
            pellets,
            boundary = "NPC skill,movement,arm injury,wobble and Hitscan source-speed timing applied;NPC perk conditions,cover,weapon-mod spread and retail cadence unmatched"
        };
        GD.Print($"OPENNV_ACTOR_ATTACK reference={_state.Reference} target={_state.Engagement!.Target} kind=ranged projectiles={_enemyShot.Projectiles} playerHits={hits} actorHits={actorHits} targetHealth={before:R}->{after:R}");
    }

    private void ScheduleHitscanContact(RuntimeNativePlayer? player, FalloutWeaponShot shot,
        FalloutWeaponDamage damage, FalloutWeaponDamage? explosionDamage, Node collider, byte? part, int? impactMaterial, Vector3 point,
        Vector3 normal, Vector3 direction, float delaySeconds)
    {
        var targetPath = collider.GetPath().ToString();
        var timer = _actor.GetTree().CreateTimer(delaySeconds, processAlways: false);
        _pendingHitscanImpacts++;
        timer.Timeout += () =>
        {
            if (!GodotObject.IsInstanceValid(this)) return;
            _pendingHitscanImpacts = Math.Max(0, _pendingHitscanImpacts - 1);
            if (player is null || !GodotObject.IsInstanceValid(player) || player.IsQueuedForDeletion() || !player.IsInsideTree())
            {
                if (part is not null)
                {
                    RecordUnboundHitscanImpact(shot, targetPath, part, delaySeconds,
                        "Player left the scene before NPC Hitscan impact time.");
                    return;
                }
            }
            if (!GodotObject.IsInstanceValid(collider) || collider.IsQueuedForDeletion() || !collider.IsInsideTree())
            {
                RecordUnboundHitscanImpact(shot, targetPath, part, delaySeconds,
                    "NPC Hitscan target left the scene before source impact time.");
                return;
            }

            var result = CompleteHitscanContact(player, shot, damage, explosionDamage, collider, part, impactMaterial,
                point, normal, direction, delaySeconds, targetPath);
            GD.Print($"OPENNV_NPC_HITSCAN_IMPACT reference={_state.Reference} projectile={shot.Projectile.Form} target={targetPath} delay={delaySeconds:R} playerHit={result.PlayerHit} actorHit={result.ActorHit?.Reference} error={result.DamageError ?? result.ImpactError}");
        };
    }

    private (float? HealthBefore, float? HealthAfter, bool PlayerHit, FalloutActorHit? ActorHit,
        string? DamageError, string? ImpactError)
        CompleteHitscanContact(RuntimeNativePlayer? player, FalloutWeaponShot shot, FalloutWeaponDamage damage,
            FalloutWeaponDamage? explosionDamage, Node? collider, byte? part, int? impactMaterial, Vector3 point, Vector3 normal, Vector3 direction,
            float delaySeconds, string? targetPath = null)
    {
        targetPath ??= collider is { } target && GodotObject.IsInstanceValid(target)
            ? target.GetPath().ToString()
            : null;
        float? healthBefore = null;
        float? healthAfter = null;
        string? damageError = null;
        FalloutActorHit? actorHit = null;
        var playerHit = part is not null;
        var hitReference = collider is null ? null : _context?.CollisionReference?.Invoke(collider.GetInstanceId());
        if (shot.Projectile.ExplosionSource is null) _world.Impact(shot.Projectile.Form, _state.Reference, shot.Weapon, hitReference, point);
        try { RuntimeNativeProjectileImpulse.Apply(_records, shot.Projectile, collider, point, direction, _skeleton.UnitsToMetres); }
        catch (Exception error)
        {
            damageError = error.Message;
            GD.PushError($"OPENNV_NPC_PROJECTILE_IMPULSE_UNBOUND reference={_state.Reference} projectile={shot.Projectile.Form} target={targetPath} {error.Message}");
        }
        if (playerHit)
        {
            try
            {
                healthBefore = _context!.Vitals().ExactHitPoints;
                _world.RecordActorWeaponContact(_records.RuntimeFormKey(0x14), _state.Reference, shot.Weapon, damage.WeaponScriptInstance);
                _context.DamagePlayer(damage with { By = _state.Reference, With = shot.Weapon }, part!.Value);
                player!.ReceiveWeaponTouchEffects(_state.Reference, shot.Weapon);
                healthAfter = _context.Vitals().ExactHitPoints;
                _hits++;
            }
            catch (Exception error)
            {
                damageError = error.Message;
                GD.PushError($"OPENNV_NPC_HITSCAN_DAMAGE_UNBOUND reference={_state.Reference} projectile={shot.Projectile.Form} target={targetPath} {error.Message}");
            }
        }
        else if (collider is not null && RuntimeNativeActorCombat.Find(collider) is { } combat && combat != this)
        {
            try
            {
                actorHit = combat.Hit(collider, damage, _state.Reference, _context!.Level(), _context.Globals,
                    shot.OnHitBehavior, _enemyWeaponHandling!.NextShotRandomUnit,
                    hitWeapon: shot.Weapon, hitKind: FalloutReferenceHitKind.Projectile);
                healthBefore = actorHit.HealthBefore;
                healthAfter = actorHit.HealthAfter;
                _hits++;
            }
            catch (Exception error)
            {
                damageError = error.Message;
                GD.PushError($"OPENNV_NPC_HITSCAN_ACTOR_DAMAGE_UNBOUND reference={_state.Reference} projectile={shot.Projectile.Form} target={targetPath} {error.Message}");
            }
        }

        if (collider is not null && RuntimeNativeDestructible.Find(collider) is { } destructible)
        {
            try { destructible.Hit(damage.Amount, _state.Reference); }
            catch (Exception error)
            {
                damageError = error.Message;
                GD.PushError($"OPENNV_NPC_OBJECT_DAMAGE_UNBOUND reference={_state.Reference} {error.Message}");
            }
        }
        if (!playerHit && actorHit is null && damageError is null && hitReference is { } reference)
            _world.HitEvents.Mark(reference, _state.Reference, shot.Weapon, FalloutReferenceHitKind.Projectile);

        string? impactError = null;
        if (collider is not null && impactMaterial is { } material && shot.ImpactDataSet is { } impactSet)
        {
            try
            {
                material = actorHit is { } hit ? checked((int)hit.ImpactMaterial) : material;
                if (FalloutImpact.Resolve(_records, impactSet, material) is { } impact)
                {
                    var effects = _enemyShotEffects;
                    if (effects is null || !GodotObject.IsInstanceValid(effects) || !effects.IsInsideTree())
                        throw new InvalidOperationException("NPC Hitscan impact effects owner left the scene before impact time.");
                    var liveTarget = GodotObject.IsInstanceValid(collider) && collider.IsInsideTree()
                        ? collider as Node3D
                        : null;
                    effects.Impact(impact, point, normal, direction, liveTarget, decal: liveTarget is not null);
                }
            }
            catch (Exception error)
            {
                impactError = error.Message;
                GD.PushError($"OPENNV_NPC_HITSCAN_IMPACT_UNBOUND reference={_state.Reference} projectile={shot.Projectile.Form} target={targetPath} {error.Message}");
            }
        }

        if (explosionDamage is { } blastDamage)
        {
            try { ApplyEnemyProjectileDetonation(player, shot, blastDamage, point); }
            catch (Exception error)
            {
                damageError = error.Message;
                GD.PushError($"OPENNV_NPC_HITSCAN_EXPLOSION_UNBOUND reference={_state.Reference} projectile={shot.Projectile.Form} {error.Message}");
            }
        }
        _lastHitscanImpact = new
        {
            shooter = _state.Reference.ToString(),
            weapon = shot.Weapon.ToString(),
            projectile = shot.Projectile.Form.ToString(),
            target = targetPath,
            part,
            actor = actorHit?.Reference.ToString(),
            actorPart = actorHit?.Part,
            delaySeconds,
            state = damageError is not null ? "damage-unbound" : actorHit is not null ? "actor-damaged" : playerHit ? "player-damaged" : "impact-resolved",
            healthBefore,
            healthAfter,
            damage = actorHit?.HealthDamage ?? (playerHit ? damage.Amount : (float?)null),
            limbDamage = actorHit?.LimbDamage ?? (playerHit ? damage.Amount * damage.LimbMultiplier : (float?)null),
            damageError,
            impactError
        };
        return (healthBefore, healthAfter, playerHit && damageError is null, actorHit, damageError, impactError);
    }

    private void RecordUnboundHitscanImpact(FalloutWeaponShot shot, string targetPath, byte? part,
        float delaySeconds, string error)
    {
        _lastHitscanImpact = new
        {
            shooter = _state.Reference.ToString(),
            weapon = shot.Weapon.ToString(),
            projectile = shot.Projectile.Form.ToString(),
            target = targetPath,
            part,
            delaySeconds,
            state = "target-unbound",
            error
        };
        GD.PushError($"OPENNV_NPC_HITSCAN_TARGET_UNBOUND reference={_state.Reference} projectile={shot.Projectile.Form} target={targetPath} {error}");
    }

    private void ShootProjectileTarget(RuntimeNativePlayer? player, FalloutWeaponPresentation weapon,
        FalloutWeaponHandling handling, Vector3 origin, Vector3 direction, FalloutWeaponDamage damage,
        float launchExtentRadians)
    {
        var shot = _enemyShot!;
        var effects = _enemyShotEffects!;
        FalloutWeaponDamage? explosionDamage = shot.Projectile.ExplosionSource is { } explosion
            ? (_enemyDamage ?? throw new InvalidOperationException("Actor damage owner is absent.")).Resolve(shot, explosion.Damage)
            : null;
        var flights = new List<RuntimeNativeProjectileFlight>(shot.Projectiles);
        try
        {
            for (var pellet = 0; pellet < shot.Projectiles; pellet++)
            {
                var projectileDirection = FalloutWeaponSpread.DeviateLaunch(
                    direction, launchExtentRadians, handling.NextShotRandomUnit);
                var flight = effects.PrepareProjectile(shot.Projectile, _context!.Gravity,
                    origin, projectileDirection, _mask, _enemyRayExclusions!);
                flight.OnContact = contact => ApplyProjectileTargetContact(player, shot, damage, contact);
                if (shot.Projectile.ExplosionSource is not null)
                    flight.OnDetonate = point => ApplyEnemyProjectileDetonation(player, shot, explosionDamage!.Value, point);
                flights.Add(flight);
            }
            if (!handling.ConsumeShot(weapon, shot, _records))
            {
                foreach (var flight in flights) flight.Free();
                return;
            }
            foreach (var flight in flights) effects.LaunchProjectile(flight);
            MakeNoise(WeaponLoudness);
            if (weapon.WeaponAnimationType is 9 or 10) Cry("FireExplosive", _state.Engagement?.Target, 2);
            _enemyMuzzle?.Flash();
            if (weapon.Sounds.TryGetValue("shoot", out var sound)) _enemySounds!.DispatchSound(sound);
            if (!weapon.IsThrownWeapon && !weapon.IsMine && _enemyObject?.HasSocket("ShellCasingNode") == true && weapon.ShellModel is not null && _casingPresentationError is null && GetViewport().GetCamera3D() is { } camera)
            {
                try { _enemyShotEffects!.EjectCasing(_enemyObject!.Socket(_skeleton, "ShellCasingNode"), camera.GlobalPosition); }
                catch (Exception error)
                {
                    _casingPresentationError = error.Message;
                    GD.PushError($"OPENNV_CASING_PRESENTATION_UNBOUND reference={_state.Reference} {error.Message}");
                }
            }
            _lastAttack = new
            {
                kind = "source-projectile-flight",
                weapon = weapon.Form.ToString(),
                weaponAnimationType = shot.WeaponAnimationType,
                attackAnimation = shot.AttackAnimation,
                projectile = shot.Projectile.Form.ToString(),
                loaded = handling.Loaded(weapon.Form),
                projectiles = shot.Projectiles,
                projectileFlights = flights.Count,
                launchExtentRadians,
                direction = new[] { direction.X, direction.Y, direction.Z },
                origin = new[] { origin.X, origin.Y, origin.Z },
                boundary = "missile-lobber-flight;source-speed,gravity,bounce-and-EXPL-radius-damage;distance-attenuation,force,radiation,visuals,ammo-effects,tracer,rotation-and-retail-cadence-unmatched"
            };
            GD.Print($"OPENNV_ACTOR_ATTACK reference={_state.Reference} kind=projectile-flight projectiles={flights.Count}");
        }
        catch
        {
            foreach (var flight in flights)
                if (GodotObject.IsInstanceValid(flight) && !flight.IsInsideTree()) flight.Free();
            throw;
        }
    }

    private float ResolveNpcShotSpread(FalloutWeaponShot shot)
    {
        if (_state.ProjectileLaunch is null)
        {
            _launchRefusal = new(_state.Reference, new(shot.Weapon, FalloutActorFurnitureContinuation.RecordHash(_records.GetEffective(shot.Weapon))),
                _enemyWeaponHandling!.Capture(), FalloutCorpseLaunchRefusal.UnknownProcess);
            throw new LaunchAdmissionException(_launchRefusal);
        }
        var skillValues = _enemySkillValues ?? throw new InvalidOperationException("NPC weapon skill source is absent.");
        if (shot.SkillActorValue is < 32 or > 45 || skillValues.Length != 28)
            throw new NotSupportedException("NPC weapon skill does not resolve to the source skill block.");

        var health = _world.Health(_state.Reference);
        var limbDamage = _state.Injury?.LimbDamage;
        var parts = _world.BodyParts(_state.Reference).Parts;
        bool Crippled(IEnumerable<FalloutBodyPart> arms) => arms.Any(part =>
        {
            var threshold = health.Base * part.HealthPercent / 100.0f;
            return threshold > 0 && (limbDamage?.GetValueOrDefault(part.Type) ?? 0) >= threshold;
        });
        var leftArms = parts.Where(part => part.Type is 3 or 4).ToArray();
        var rightArms = parts.Where(part => part.Type is 5 or 6).ToArray();
        if (_actor is RuntimeNativeNpc && (leftArms.Length == 0 || rightArms.Length == 0))
            throw new NotSupportedException("NPC weapon spread requires source left and right arm parts.");

        var running = Activity.Running;
        return (_enemyWeaponSpread ??= new(_records)).NpcLaunchExtentRadians(shot,
            _actor is RuntimeNativeNpc ? _world.ActorValue(_state.Reference, FalloutActorValue.SourceSlot(shot.SkillActorValue)) : skillValues[shot.SkillActorValue - 32],
            _world.ActorValue(_state.Reference, "strength"),
            moving: running, running: running, sneaking: Activity.Sneaking,
            leftArmCrippled: Crippled(leftArms), rightArmCrippled: Crippled(rightArms),
            _state.ProjectileLaunch, _world.PerkEntries(_state.Reference).ToArray(),
            _records.IsStandaloneFallout3 ? _enemyWeaponHandling!.ShotCondition(shot.Weapon) : 1);
    }

    private void ApplyProjectileTargetContact(RuntimeNativePlayer? player, FalloutWeaponShot shot,
        FalloutWeaponDamage damage, RuntimeNativeProjectileContact contact)
    {
        if (shot.Projectile.ExplosionSource is not null) return;
        var hitReference = contact.Collider is null ? null : _context?.CollisionReference?.Invoke(contact.Collider.GetInstanceId());
        _world.Impact(shot.Projectile.Form, _state.Reference, shot.Weapon, hitReference, contact.Point);
        if (contact.Collider is { } objectCollider && RuntimeNativeDestructible.Find(objectCollider) is { } destructible)
            destructible.Hit(damage.Amount, _state.Reference);
        byte? part = null;
        float? healthBefore = null;
        float? healthAfter = null;
        FalloutActorHit? actorHit = null;
        if (player is not null && (contact.Collider == player || contact.Collider is not null && player.IsAncestorOf(contact.Collider)))
        {
            part = contact.Collider == player ? (byte)0 : player.CombatHitPart(contact.Collider!);
            healthBefore = _context!.Vitals().ExactHitPoints;
            _world.RecordActorWeaponContact(_records.RuntimeFormKey(0x14), _state.Reference, shot.Weapon, damage.WeaponScriptInstance);
            _context.DamagePlayer(damage with { By = _state.Reference, With = shot.Weapon }, part.Value);
            player.ReceiveWeaponTouchEffects(_state.Reference, shot.Weapon);
            healthAfter = _context.Vitals().ExactHitPoints;
            _hits++;
        }
        else if (contact.Collider is { } collider && RuntimeNativeActorCombat.Find(collider) is { } combat && combat != this)
        {
            actorHit = combat.Hit(collider, damage, _state.Reference, _context!.Level(), _context.Globals,
                shot.OnHitBehavior, _enemyWeaponHandling!.NextShotRandomUnit,
                hitWeapon: shot.Weapon, hitKind: FalloutReferenceHitKind.Projectile);
            part = actorHit.Part;
            healthBefore = actorHit.HealthBefore;
            healthAfter = actorHit.HealthAfter;
            _hits++;
        }
        if (part is null && hitReference is { } reference)
            _world.HitEvents.Mark(reference, _state.Reference, shot.Weapon, FalloutReferenceHitKind.Projectile);
        string? impactError = null;
        try
        {
            if (contact.Collider is not null && shot.ImpactDataSet is { } set &&
                FalloutImpact.Resolve(_records, set, actorHit is { } hit ? checked((int)hit.ImpactMaterial) :
                    part is null ? FalloutImpact.MaterialIndex(NativeNifCollisionBuilder.HitMaterial(contact.Collision)) : 6) is { } impact)
                _enemyShotEffects!.Impact(impact, contact.Point, contact.Normal, contact.Direction, contact.Collider as Node3D);
        }
        catch (Exception error)
        {
            impactError = error.Message;
            GD.PushError($"OPENNV_PROJECTILE_IMPACT_UNBOUND reference={_state.Reference} {error.Message}");
        }
        _lastAttack = new
        {
            kind = "source-projectile-flight-contact",
            weapon = shot.Weapon.ToString(),
            projectile = shot.Projectile.Form.ToString(),
            collider = contact.Collider?.GetPath().ToString(),
            part,
            targetActor = actorHit?.Reference.ToString(),
            point = new[] { contact.Point.X, contact.Point.Y, contact.Point.Z },
            damage = actorHit?.HealthDamage ?? (part is null ? (float?)null : damage.Amount),
            limbDamage = actorHit?.LimbDamage ?? (part is null ? (float?)null : damage.Amount * damage.LimbMultiplier),
            impactError,
            healthBefore,
            healthAfter,
            direction = new[] { contact.Direction.X, contact.Direction.Y, contact.Direction.Z }
        };
    }

    private void ApplyEnemyProjectileDetonation(RuntimeNativePlayer? player, FalloutWeaponShot shot,
        FalloutWeaponDamage blastDamage, Vector3 point)
    {
        if (shot.Projectile.ExplosionSource is not { } explosion) return;
        _world.Impact(shot.Projectile.Form, _state.Reference, shot.Weapon, null, point);
        try { _enemyShotEffects!.Explosion(explosion, point); }
        catch (Exception error) { GD.PushError($"OPENNV_EXPLOSION_EFFECT_UNBOUND reference={_state.Reference} {error.Message}"); }
        _lastExplosion = RuntimeNativeExplosionCombat.Detonate(_actor, _actor, _records, explosion, blastDamage,
            point, _mask, _skeleton.UnitsToMetres, _state.Reference, _context!.Level(), _context.Globals,
            player, _context.DamagePlayer, shot.OnHitBehavior, _enemyWeaponHandling!.NextShotRandomUnit);
        GD.Print($"OPENNV_ACTOR_WEAPON_EXPLOSION reference={_state.Reference} weapon={shot.Weapon} explosion={explosion.Form} result={System.Text.Json.JsonSerializer.Serialize(_lastExplosion)}");
    }
}
