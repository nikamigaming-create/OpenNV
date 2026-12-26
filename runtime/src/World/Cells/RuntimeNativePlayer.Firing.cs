using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    internal RuntimeNativePlayerActor? WeaponActor => (_xr is null && _thirdPersonMode || _xr is { BoardActive: true }) ? _thirdPerson : _firstPerson;

    private FalloutWeaponShot? _shot;
    private int _pendingShotCount;
    private long _shotsFired, _emptyTriggers;
    private object? _lastShot;
    private string? _firePreparationError;
    private string? _muzzleError;
    private ulong _muzzleOwner;
    private FalloutFormKey? _muzzleProjectile;
    private RuntimeNativeShotEffects? _shotEffects;
    private FalloutWeaponDamageResolver? _damage;
    private FalloutWeaponSpread? _weaponSpread;
    private Func<int, float>? _combatActorValue;
    private Func<IReadOnlyList<FalloutPerkEntry>>? _combatPerks;
    private Func<FalloutCondition, float>? _combatCondition;
    private Action<FalloutWeaponDamage, byte>? _damageSelf;
    private FalloutGlobalState? _combatGlobals;
    private Func<int>? _combatLevel;
    private string? _damageError;
    private object? _lastExplosion;
    private double _firePreparationMilliseconds;
    private object? _firePreparationTiming;
    private object? _weaponResourcePreparation;
    internal void ConfigureCombat(FalloutPluginStack records, FalloutGlobalState globals, Func<int> level,
        Func<int, float> actorValue, Func<IReadOnlyList<FalloutPerkEntry>> perks,
        Func<FalloutCondition, float> evaluateCondition, Action<FalloutWeaponDamage, byte> damageSelf)
    {
        // Whoever does not feel a crippled limb strikes as hard with it as ever.
        _damage = new(records, _presentationInventory!, value => value == FalloutHitRules.WeaponArm && actorValue(72) > 0 ? 100 : actorValue(value), perks, evaluateCondition);
        _combatActorValue = actorValue;
        _combatPerks = perks;
        _combatCondition = evaluateCondition;
        _damageSelf = damageSelf;
        _combatGlobals = globals;
        _combatLevel = level;
        _movementSpeed = new(records, _presentationInventory!);
    }
    private readonly Dictionary<string, string> _shotEffectErrors = new(StringComparer.Ordinal);
    internal object FiringState => new
    {
        shots = _shotsFired,
        meleeAttacks = _meleeAttacks,
        emptyTriggers = _emptyTriggers,
        prepared = _shot,
        last = _lastShot,
        error = _firePreparationError,
        muzzleError = _muzzleError,
        muzzle = _firstPerson?.MuzzleState,
        effects = _shotEffects?.State,
        effectErrors = _shotEffectErrors,
        pendingHitscanImpacts = PendingProjectileImpactCount,
        pendingHitscan = PendingProjectileImpactState,
        lastHitscanImpact = LastHitscanImpact,
        damageError = _damageError,
        hitEventError = _hitEventError,
        lastExplosion = _lastExplosion,
        preparationMilliseconds = _firePreparationMilliseconds,
        preparationTiming = _firePreparationTiming,
        resourcePreparation = _weaponResourcePreparation,
        autoAimShapeCreations = _autoAimShapeCreations,
        unbound = "auto-aim-screen-percentage-target-ranking-and-retail-correction,encounter-leveled-NPC-health,conditional-resistance,crouch-and-aiming-move-speed-perks,weapon-mod-spread,weapon-wear,missile-lobber-timing-and-retail-parity,flame-audio,supersonic-projectile-audio-and-retail-parity,continuous-beam,tracers,beam-visuals-and-retail-parity,explosion-distance-attenuation,force,radiation-and-retail-parity"
    };

    private float ResolvePlayerShotSpread(FalloutWeaponShot shot)
    {
        var vitals = _limbVitals?.Invoke() ?? throw new InvalidOperationException("Player limb state is absent from weapon spread.");
        var arms = CrippledArms(vitals);
        var aiming = _xr is { BoardActive: false } ? _xr.RightAim.GetHasTrackingData() : WeaponAiming;
        var moving = new Vector2(Velocity.X, Velocity.Z).LengthSquared() > .0001f;
        var actorValue = _combatActorValue ?? throw new InvalidOperationException("Player actor-value owner is absent.");
        return (_weaponSpread ??= new(_presentationRecords ?? throw new InvalidOperationException("Weapon source records are absent.")))
            .PlayerMedianDeviationDegrees(shot, actorValue(shot.SkillActorValue), actorValue(5), aiming,
                moving, Running, sneaking: Activity.Sneaking, leftArmCrippled: arms.Left, rightArmCrippled: arms.Right,
                (_combatPerks ?? throw new InvalidOperationException("Player perk owner is absent."))(),
                _combatCondition ?? throw new InvalidOperationException("Player condition owner is absent."),
                _presentationRecords!.IsStandaloneFallout3 ? _weaponHandling!.ShotCondition(shot.Weapon) : 1);
    }

    private void RequestWeaponFire()
    {
        if (FatigueKnockoutActive) return;
        if (IsDefeated?.Invoke() == true) return;
        if (_firstPerson?.Weapon is not { } weapon) return;
        var started = System.Diagnostics.Stopwatch.GetTimestamp();
        try
        {
            var attackGroup = weapon.AttackGroup;
            var replacingAttack = _weaponAction is not null;
            if (replacingAttack)
            {
                if (VatsExecuting || weapon.Automatic || weapon.IsThrownWeapon || weapon.IsMine || IsMeleeWeapon(weapon) ||
                    _weaponAction is not ("attackleft" or "attackright" or "attack3" or "attack4" or "attack5" or "attack6" or "attack7" or "attack8") ||
                    _pendingShotCount != 0 || _shotsFired == _weaponActionShotsAtStart ||
                    _weaponActionKeys is not { Discharges: 1 } timeline ||
                    !timeline.TryRefire(_weaponActionSeconds, out var nextGroup)) return;
                attackGroup = nextGroup ?? attackGroup;
            }
            if (!weapon.IsMine && (!IsMeleeWeapon(weapon) || weapon.WeaponAnimationType is not (0 or 1 or 2)) && !_firstPerson!.CanAct(attackGroup)) return; // binoculars are looked through, nothing else
            if (weapon.IsNonDischargeAction)
            {
                if (VatsExecuting) throw new NotSupportedException("Non-discharge weapon action has no source VATS action owner.");
                if (!_weaponHandling!.Drawn || !_weaponHandling.CanUse(weapon)) return;
                if (!_weaponHandling.CanFire(weapon))
                {
                    _emptyTriggers++;
                    EnsureWeaponSounds();
                    if (weapon.Sounds.TryGetValue("empty", out var dry)) _weaponSounds!.DispatchSound(dry);
                    return;
                }
                _ = PrepareAttackVariants(weapon, attackGroup);
                _shot = null;
                _firePreparationError = null;
                RequestWeaponAction(attackGroup);
                return;
            }
            if (weapon.IsMine)
            {
                RequestMineWeaponFire(weapon);
                return;
            }
            if (IsMeleeWeapon(weapon))
            {
                RequestMeleeWeaponFire(weapon);
                return;
            }
            if (weapon.HasAmmunitionSource && weapon.AmmoUse > 0 && weapon.ClipSize == 0)
                throw new NotSupportedException("This consuming weapon has no source magazine capacity.");
            if (weapon.Automatic && (!float.IsFinite(weapon.AttackShotsPerSecond) || weapon.AttackShotsPerSecond <= 0))
                throw new NotSupportedException("Automatic weapon has no valid source attack-shot rate.");
            if (!_weaponHandling!.CanFire(weapon))
            {
                _emptyTriggers++;
                EnsureWeaponSounds();
                if (weapon.Sounds.TryGetValue("empty", out var sound)) _weaponSounds!.DispatchSound(sound);
                return;
            }
            var ammunition = _weaponHandling.Ammunition(weapon);
            if (_shot?.Weapon != weapon.Form || _shot.Ammunition != ammunition)
            {
                _shot = null;
                var prepared = FalloutWeaponShot.Read(_presentationRecords!, weapon.Form, ammunition, weapon.HasAmmunitionSource);
                prepared = FalloutWeaponModifications.Apply(_presentationRecords!, prepared, _presentationInventory!.WeaponModMask(weapon.Form));
                prepared.RequireRuntimeAttackOwner();
                _shot = prepared;
            }
            _shot.RequireRuntimeAttackOwner();
            var definitionDone = System.Diagnostics.Stopwatch.GetTimestamp();
            EnsureWeaponSounds();
            _shotEffects ??= new(_presentationRecords!, RuntimeLiveContentSource.Current!, UnitsToMeters, this, CollisionMask, _weaponSounds);
            if (!_shotEffects.IsInsideTree()) AddChild(_shotEffects);
            TryShotEffect("casing-prepare", () => _shotEffects.PrepareShell(weapon));
            var casingDone = System.Diagnostics.Stopwatch.GetTimestamp();
            if (!float.IsFinite(weapon.AttackMultiplier) || weapon.AttackMultiplier <= 0)
                throw new InvalidDataException("WEAP attack multiplier is invalid.");
            _ = PrepareAttackVariants(weapon, attackGroup);
            var clipDone = System.Diagnostics.Stopwatch.GetTimestamp();
            PrepareWeaponMuzzle(_shot.Projectile);
            var muzzleDone = System.Diagnostics.Stopwatch.GetTimestamp();
            _firePreparationError = null;
            // Replacement retires only the remaining pose/events. Already crossed
            // discharge events and their ammunition/projectiles remain committed.
            if (replacingAttack) CancelWeaponAction();
            RequestWeaponAction(attackGroup);
            var actionDone = System.Diagnostics.Stopwatch.GetTimestamp();
            _firePreparationTiming = new
            {
                definitionMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(started, definitionDone).TotalMilliseconds,
                casingMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(definitionDone, casingDone).TotalMilliseconds,
                clipMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(casingDone, clipDone).TotalMilliseconds,
                muzzleMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(clipDone, muzzleDone).TotalMilliseconds,
                actionMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(muzzleDone, actionDone).TotalMilliseconds
            };
        }
        catch (Exception error)
        {
            _firePreparationError = error.Message;
            _weaponActionError = error.Message;
            GD.PushError("OPENNV_WEAPON_FIRE_UNBOUND " + error.Message);
        }
        finally { _firePreparationMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(started).TotalMilliseconds; }
    }

    // Called after publishing the source arm/weapon pose. A hit event never
    // samples a previous BoneAttachment transform or a screen-centre VR ray.
    private void PublishPendingShot()
    {
        var pending = _pendingShotCount;
        _pendingShotCount = 0;
        if (pending == 0) return;
        if (_firstPerson?.Weapon is not { } weapon || _modalInput ||
            _xr is { BoardActive: false } xr && (!xr.RightGrip.GetHasTrackingData() || !xr.RightAim.GetHasTrackingData() || xr.PointAtPipBoy is not null ||
                xr.WorldPointer || _xrRightContact?.Valid != true || !_firstPerson.XrRightContactReached)) return;
        if (weapon.IsNonDischargeAction)
        {
            try
            {
                for (var action = 0; action < pending; action++)
                {
                    if (weapon.HasAmmunitionSource)
                    {
                        var used = FalloutWeaponShot.Read(_presentationRecords!, weapon.Form, _weaponHandling!.Ammunition(weapon), true, nothingLeaves: true);
                        if (!_weaponHandling.ConsumeShot(weapon, used, _presentationRecords!, PerkValue(FalloutPerkPoint.ItemWear, 1, weapon.Form), PerkValue(FalloutPerkPoint.AmmunitionReturned, 1, weapon.Form))) return;
                        EnsureWeaponSounds();
                        if (weapon.Sounds.TryGetValue("shoot", out var click)) _weaponSounds!.DispatchSound(click);
                    }
                    _presentationInventory!.AdmitInventoryWeaponFire(_presentationRecords!, weapon.Form, _presentationRecords!.RuntimeFormKey(0x14));
                    _shotsFired++;
                    _lastShot = new { ordinal = _shotsFired, weapon = weapon.Form.ToString(), owner = "source-OnFire;non-discharge-action" };
                }
            }
            catch (Exception error)
            {
                _weaponActionError = _firePreparationError = error.Message;
                GD.PushError("OPENNV_WEAPON_ONFIRE_UNBOUND " + error.Message);
            }
            return;
        }
        if (weapon.IsMine)
        {
            try { PublishMineRelease(weapon, pending); }
            catch (Exception error)
            {
                _weaponActionError = _firePreparationError = error.Message;
                GD.PushError("OPENNV_MINE_DEPLOYMENT_UNBOUND " + error.Message);
            }
            return;
        }
        if (_shot is null || _shot.Weapon != weapon.Form)
        {
            if (!IsMeleeWeapon(weapon)) return;
            for (var strike = 0; strike < pending; strike++)
            {
                try { PublishPendingMeleeStrike(weapon); }
                catch (Exception error)
                {
                    _weaponActionError = error.Message;
                    _damageError = error.Message;
                    GD.PushError("OPENNV_MELEE_STRIKE_UNBOUND " + error.Message);
                }
            }
            return;
        }
        for (var pendingIndex = 0; pendingIndex < pending; pendingIndex++)
        {
            if (weapon.Automatic && _automaticFireStopped) return;
            try
            {
                var shot = _shot ?? throw new InvalidOperationException("Discharge source is absent.");
                var started = System.Diagnostics.Stopwatch.GetTimestamp();
                var actor = WeaponActor ?? throw new InvalidOperationException("Actual held source weapon presentation is absent.");
                var muzzle = actor.ProjectileTransform();
                if (_xr is null && !_thirdPersonMode)
                    muzzle = _camera.GlobalTransform * _firstPerson.SourceCamera.AffineInverse() * muzzle;
                var from = muzzle.Origin;
                var direction = -muzzle.Basis.Z.Normalized();
                var shotRange = shot.Projectile.Range * UnitsToMeters;
                var sourceRecords = _presentationRecords ?? throw new InvalidOperationException("Shot settings have no source owner.");
                var autoAimMaxDist = FalloutGameSettingFloats.Read(sourceRecords, "fAutoAimMaxDistance") * UnitsToMeters;
                var autoAimMaxDeg = FalloutGameSettingFloats.Read(sourceRecords,
                    (_xr is null && _thirdPersonMode || _xr is { BoardActive: true }) ? "fAutoAimMaxDegrees3rdPerson" : "fAutoAimMaxDegrees");
                if (!float.IsFinite(autoAimMaxDist) || autoAimMaxDist < 0 || !float.IsFinite(autoAimMaxDeg) || autoAimMaxDeg < 0 || autoAimMaxDeg >= 90)
                    throw new InvalidDataException("Shot auto-aim settings are invalid.");
                var autoAimRange = MathF.Min(shotRange, autoAimMaxDist);

                var trackedWeapon = _xr is { BoardActive: false };
                var eye = _xr is { BoardActive: true } ? AvatarEye : _camera.GlobalTransform;
                var aimOrigin = trackedWeapon ? from : eye.Origin;
                var aimDirection = trackedWeapon ? direction : -eye.Basis.Z.Normalized();
                var aimPoint = VatsAimPoint() ?? ResolveShotAimPoint(aimOrigin, aimDirection, shotRange, autoAimRange, autoAimMaxDeg);
                var lobbed = VatsBurstActive && weapon.IsThrownWeapon;
                if (aimPoint is { } target)
                    direction = lobbed ? ThrowDirection(from, target, PerkValue(FalloutPerkPoint.ThrowSpeed, shot.Projectile.Speed, weapon.Form) * UnitsToMeters,
                        shot.Projectile.Gravity * _configuration.Simulation.GravityMetersPerSecondSquared) : (target - from).Normalized();
                else if (!trackedWeapon)
                    direction = (aimOrigin + aimDirection * shotRange - from).Normalized();
                var medianSpreadDegrees = lobbed && _vats?.CurrentAttack?.Success == true ? 0 : ResolvePlayerShotSpread(shot);
                if (!from.IsFinite() || !direction.IsFinite() || direction.LengthSquared() < .99f)
                    throw new InvalidDataException("Source projectile transform is invalid.");
                // Collision resolution is independent of later damage/effect lanes.
                // Unsupported impact behavior remains identified in the observation.
                var isInstantRay = shot.Projectile.IsInstantRayAttack;
                _lastProjectileTransparentLayerPassThroughs = 0;
                _lastProjectileTransparentLayerUnresolvedContacts = 0;
                IReadOnlyList<PlayerProjectileTrace> traces = isInstantRay ? TraceProjectiles(from, direction, medianSpreadDegrees) : [];
                var damageOwner = _damage ?? throw new InvalidOperationException("Player damage owner is absent.");
                // Discharge captures source item, condition and event-list before
                // ammunition/condition publication can replace the selection.
                var directDamage = damageOwner.Resolve(shot) with { Aimed = VatsBurstActive };
                FalloutWeaponDamage? blastDamage = isInstantRay && shot.Projectile.ExplosionSource is { } sourceExplosion
                    ? damageOwner.Resolve(shot, sourceExplosion.Damage) : null;
                List<RuntimeNativeProjectileFlight> preparedFlights = isInstantRay
                    ? []
                    : PrepareProjectileFlights(from, direction, medianSpreadDegrees, directDamage);
                var loadedBeforeDischarge = _weaponHandling!.Loaded(weapon.Form);
                if (!_weaponHandling!.ConsumeShot(weapon, shot, _presentationRecords!, PerkValue(FalloutPerkPoint.ItemWear, 1, weapon.Form),
                    PerkValue(FalloutPerkPoint.AmmunitionReturned, 1, weapon.Form)))
                {
                    foreach (var flight in preparedFlights) flight.Free();
                    if (weapon.Automatic)
                    {
                        _automaticFireStopped = true;
                        _pendingShotCount = 0;
                        EnsureWeaponSounds();
                        if (weapon.Sounds.TryGetValue("empty", out var empty)) _weaponSounds!.DispatchSound(empty);
                    }
                    return;
                }
                if (weapon.Automatic && !_weaponHandling.CanFire(weapon)) _automaticFireStopped = true;
                MakeNoise(weapon.Form);
                _shotsFired++;
                if (!VatsExecuting && _weaponHandling.NeedsAutomaticReload(weapon, loadedBeforeDischarge))
                    _automaticReloadAfterDischarge = (weapon.Form, _presentationInventory!.SelectedWeapon(weapon.Form).Extra.Instance ??
                        throw new InvalidOperationException("Discharged weapon has no source instance."), loadedBeforeDischarge);
                var collisionDone = System.Diagnostics.Stopwatch.GetTimestamp();
                EnsureWeaponSounds();
                if (weapon.Sounds.TryGetValue("shoot", out var sound)) _weaponSounds!.DispatchSound(sound);
                else _weaponUnboundEvents.Add("weapon-shoot-sound");
                actor.FlashMuzzle();
                var audioDone = System.Diagnostics.Stopwatch.GetTimestamp();
                var damage = isInstantRay ? ApplyProjectileTraces(traces, shot, directDamage, blastDamage) : new PlayerProjectileDamageSummary(0, 0, 0, 0, 0, null);
                if (isInstantRay) PublishVatsShot();
                // A source discharge already consumed ammunition and owns AP.
                // Unsupported damage must fault that action, not report success.
                if (isInstantRay && VatsBurstActive && _damageError is { } vatsDamageError)
                    throw new InvalidOperationException(vatsDamageError);
                var damageDone = System.Diagnostics.Stopwatch.GetTimestamp();
                if (shot.Projectile.Type == 4)
                    foreach (var trace in traces)
                        TryShotEffect("beam", () => _shotEffects!.Beam(shot.Projectile, from, trace.Point));
                var beamDone = System.Diagnostics.Stopwatch.GetTimestamp();
                if (!weapon.IsThrownWeapon && !weapon.IsMine && weapon.ShellModel is not null && actor.HasShellSocket && !_shotEffectErrors.ContainsKey("casing-prepare"))
                    TryShotEffect("casing", () =>
                    {
                        var shell = actor.ShellTransform();
                        if (_xr is null && !_thirdPersonMode) shell = _camera.GlobalTransform * _firstPerson.SourceCamera.AffineInverse() * shell;
                        _shotEffects!.EjectCasing(shell, _camera.GlobalPosition);
                    });
                var casingDone = System.Diagnostics.Stopwatch.GetTimestamp();
                var impactCount = damage.ImpactRequests;
                foreach (var flight in preparedFlights)
                {
                    LaunchVatsProjectile(flight);
                    PublishVatsShot();
                }
                var impactDone = System.Diagnostics.Stopwatch.GetTimestamp();
                var lastTrace = traces.LastOrDefault(trace => trace.Collider is not null) ?? traces.LastOrDefault();
                _lastShot = new
                {
                    ordinal = _shotsFired,
                    weapon = weapon.Form.ToString(),
                    weaponAnimationType = shot.WeaponAnimationType,
                    attackAnimation = shot.AttackAnimation,
                    ammunition = shot.Ammunition?.ToString(),
                    projectile = shot.Projectile.Form.ToString(),
                    projectiles = shot.Projectiles,
                    projectileHits = damage.HitCount,
                    projectileActorHits = damage.ActorHitCount,
                    projectileActorHitsPending = damage.PendingActorHits,
                    projectileDamageEventsPending = damage.PendingEvents,
                    projectileImpactRequests = impactCount,
                    origin = new[] { from.X, from.Y, from.Z },
                    cameraOrigin = new[] { _camera.GlobalPosition.X, _camera.GlobalPosition.Y, _camera.GlobalPosition.Z },
                    cameraForward = new[] { -_camera.GlobalBasis.Z.X, -_camera.GlobalBasis.Z.Y, -_camera.GlobalBasis.Z.Z },
                    aiming = WeaponAiming,
                    worldVerticalFov = _camera.Fov,
                    centerDirection = new[] { direction.X, direction.Y, direction.Z },
                    direction = lastTrace is null
                        ? new[] { direction.X, direction.Y, direction.Z }
                        : new[] { lastTrace.Direction.X, lastTrace.Direction.Y, lastTrace.Direction.Z },
                    point = lastTrace is null ? (float[]?)null : new[] { lastTrace.Point.X, lastTrace.Point.Y, lastTrace.Point.Z },
                    distanceMeters = lastTrace is null ? 0 : from.DistanceTo(lastTrace.Point),
                    collider = lastTrace?.Collider?.GetPath().ToString(),
                    reference = lastTrace?.Reference,
                    transparentLayerPassThroughs = _lastProjectileTransparentLayerPassThroughs,
                    transparentLayerUnresolvedContacts = _lastProjectileTransparentLayerUnresolvedContacts,
                    colliderHavokLayer = lastTrace?.TerminalHavokLayer,
                    hit = damage.HitCount != 0,
                    projectileFlights = preparedFlights.Count,
                    flightState = !isInstantRay ? "in-flight" : damage.PendingEvents != 0 ? "hitscan-impact-pending" : "instant-ray-complete",
                    loaded = _weaponHandling.Loaded(weapon.Form),
                    casingSocket = actor.HasShellSocket ? "source-socket" : "absent-in-source-model",
                    damage = damage.LastDamage,
                    damageError = _damageError,
                    timing = new
                    {
                        collisionMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(started, collisionDone).TotalMilliseconds,
                        audioMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(collisionDone, audioDone).TotalMilliseconds,
                        damageScheduleMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(audioDone, damageDone).TotalMilliseconds,
                        beamMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(damageDone, beamDone).TotalMilliseconds,
                        casingMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(beamDone, casingDone).TotalMilliseconds,
                        impactMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(casingDone, impactDone).TotalMilliseconds,
                        totalMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(started, impactDone).TotalMilliseconds
                    },
                    spread = new
                    {
                        medianDeviationDegrees = medianSpreadDegrees,
                        source = "FNV aim and minimum weapon spread; skill, movement, arm injuries, requirements and CGS perks; AMEF"
                    },
                    tracer = shot.Projectile.TracerChance == 0 ? "source-disabled" : "unbound-source-tracer"
                };
                GD.Print($"OPENNV_WEAPON_SHOT weapon={weapon.Form} projectile={shot.Projectile.Form} reference={lastTrace?.Reference} pellets={shot.Projectiles} hits={damage.HitCount} loaded={_weaponHandling.Loaded(weapon.Form)} damage={damage.LastDamage?.HealthDamage} damageError={_damageError}");
            }
            catch (Exception error)
            {
                _weaponActionError = error.Message;
                _firePreparationError = error.Message;
                FailVatsFiring(error);
                GD.PushError("OPENNV_WEAPON_SHOT_UNBOUND " + error.Message);
                return;
            }
        }
    }

    /// <summary>Something a blast leaves standing where it struck.</summary>
    internal void LeaveBehind(FalloutFormKey what, Vector3 point)
    {
        if (_hitReferences is not { } world || _exposureCell?.Invoke() is not { } cell)
        {
            GD.Print($"OPENNV_BLAST_LEFT_NOTHING form={what}");
            return;
        }
        var at = point / UnitsToMeters;
        var id = world.Place(what, new(cell, [at.X, -at.Z, at.Y], [0, 0, 0]));
        GD.Print($"OPENNV_BLAST_LEAVES form={what} reference={id:x8}");
    }

    /// <summary>Where the crosshair touches something solid within so many metres.</summary>
    internal Vector3? AimedSpot(float metres)
    {
        Node3D eye = _xr is { BoardActive: false } xr ? xr.RightAim : Camera;
        var from = eye.GlobalPosition;
        using var query = NativeRays.Between(from, from - eye.GlobalBasis.Orthonormalized().Z * metres, CollisionMask, SelfQueryBodies);
        using var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        return hit.Count == 0 ? null : (Vector3)hit["position"];
    }

    private Godot.Collections.Dictionary CastShotRay(Vector3 from, Vector3 to, Godot.Collections.Array<Rid>? exclusions = null)
    {
        using var query = NativeRays.Between(from, to, CollisionMask | CollisionLayer);
        query.CollideWithAreas = true;
        query.Exclude = exclusions ?? SelfQueryBodies;
        return GetWorld3D().DirectSpaceState.IntersectRay(query);
    }

    private void TryShotEffect(string lane, Action action)
    {
        try
        {
            action();
            _shotEffectErrors.Remove(lane);
        }
        catch (Exception error)
        {
            if (!_shotEffectErrors.TryGetValue(lane, out var previous) || previous != error.Message)
                GD.PushError($"OPENNV_SHOT_EFFECT_UNBOUND lane={lane} {error.Message}");
            _shotEffectErrors[lane] = error.Message;
        }
    }

    private static int ShotMaterial(Godot.Collections.Dictionary collision)
    {
        return FalloutImpact.MaterialIndex(NativeNifCollisionBuilder.HitMaterial(collision));
    }

    private static string? ShotReference(Node? collider)
    {
        for (var node = collider; node is not null; node = node.GetParent())
        {
            if (node is RuntimeNativeNpc { Appearance.Reference: { } actor }) return actor.ToString();
            if (node.HasMeta("opennv_reference_form_key")) return node.GetMeta("opennv_reference_form_key").AsString();
        }
        return null;
    }

    private Vector3? ResolveAutoAimTarget(Vector3 origin, Vector3 direction, float maxRange, float maxDegrees)
    {
        if (maxDegrees <= 0f || maxRange <= 0f) return null;
        var halfAngleRad = Mathf.DegToRad(maxDegrees);
        var startRadius = 0.2f;
        var tanHalf = MathF.Tan(halfAngleRad);
        var shape = AutoAimShape(maxRange, maxDegrees);
        var up = MathF.Abs(direction.Dot(Vector3.Up)) < .99f ? Vector3.Up : Vector3.Right;
        using var query = new PhysicsShapeQueryParameters3D
        {
            Shape = shape,
            Transform = new(Basis.LookingAt(direction, up), origin),
            CollisionMask = CollisionLayer,
            CollideWithAreas = true,
            Exclude = SelfQueryBodies
        };
        var contacts = GetWorld3D().DirectSpaceState.IntersectShape(query, 64);
        Vector3? bestTarget = null;
        var bestScore = float.NegativeInfinity;
        foreach (var hitDict in contacts)
        {
            if (!hitDict.TryGetValue("collider", out var hitObj) || hitObj.AsGodotObject() is not Node candidateCollider)
                continue;
            var combat = RuntimeNativeActorCombat.Find(candidateCollider);
            if (combat is null || combat.Dead) continue;
            var candidatePos = candidateCollider switch
            {
                CollisionShape3D colShape => colShape.GlobalPosition,
                Node3D n3d when n3d.GetChildren().OfType<CollisionShape3D>().FirstOrDefault() is { } childShape => childShape.GlobalPosition,
                Node3D n3d => n3d.GlobalPosition,
                _ => origin
            };
            var toCandidate = candidatePos - origin;
            var candidateDist = toCandidate.Length();
            if (candidateDist <= 0.001f || candidateDist > maxRange) continue;
            var candidateDir = toCandidate / candidateDist;
            var dot = direction.Dot(candidateDir);
            if (dot < MathF.Cos(halfAngleRad)) continue;
            var forwardDist = candidateDist * dot;
            if (forwardDist <= 0f) continue;
            var lateralDist = MathF.Sqrt(MathF.Max(0f, candidateDist * candidateDist - forwardDist * forwardDist));
            if (lateralDist > startRadius + forwardDist * tanHalf) continue;

            var sightCheck = CastShotRay(origin, candidatePos);
            if (sightCheck.TryGetValue("collider", out var sightObj) && sightObj.AsGodotObject() is Node sightCollider)
            {
                var sightCombat = RuntimeNativeActorCombat.Find(sightCollider);
                if (sightCombat != combat)
                {
                    if (sightCheck.TryGetValue("position", out var sightPos) && origin.DistanceTo(sightPos.AsVector3()) < candidateDist - 0.05f)
                        continue;
                }
            }
            var score = dot * 10f - candidateDist * 0.1f;
            if (score > bestScore)
            {
                bestScore = score;
                bestTarget = candidatePos;
            }
        }
        return bestTarget;
    }
}
