using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat : Node
{
    private Node3D _actor = null!;
    private RuntimeNativeNifSkeleton _skeleton = null!;
    private FalloutReferenceWorld _world = null!;
    private FalloutReferenceInstance _state = null!;
    private FalloutPluginStack _records = null!;
    private RuntimeLiveContentSource _content = null!;
    private string _skeletonPath = "";
    private bool _headless;
    private bool _newLaunchProcess;
    private uint _layer, _mask;
    private RuntimeNativeActorRagdoll? _ragdoll;
    private bool _deathPresentationAttempted;
    private readonly Dictionary<string, byte> _parts = new(StringComparer.Ordinal);
    private object? _lastLimbEffect;
    internal bool EffectiveEnabled => _world.IsEnabled(_state.Reference);
    internal bool Dead => _state.Injury?.Dead == true;
    internal bool EngagedWith(FalloutFormKey target) =>
        _world.HasSelectedCombatTarget(_state.Reference, target);
    internal bool IsInCombat(FalloutFormKey reference) => _world.IsInCombat(reference,
        _world.PlayerInCombat);
    internal bool CanReceiveExplosionDamage => EffectiveEnabled && !Dead;
    internal IEnumerable<Vector3> CorpseAimPoints => _ragdoll?.Active == true ? _ragdoll.AimPoints : [];
    internal string? Error { get; private set; }
    internal object Observation => new
    {
        enabled = EffectiveEnabled,
        localEnabled = _state.Enabled,
        dead = Dead,
        health = _state.ActorValues.GetValueOrDefault("health")?.Current,
        conversationSuppressionSeconds = _state.ConversationSuppressionSeconds,
        conversationHistory = _state.ConversationHistory,
        bodyTarget = ObserveBodyTarget(),
        injury = _state.Injury,
        ragdoll = _ragdoll?.Observation,
        corpseEquipment = _state.CorpseEquipment,
        corpseEquipmentError = _state.CorpseEquipmentCaptureBlocker,
        corpseRouteRetirement = _deathRouteRetirement,
        gore = _goreEffects?.State,
        lastSeverEffect = _lastSeverEffect,
        goreError = _goreError,
        lastLimbEffect = _lastLimbEffect,
        weaponTouchError = _weaponTouchError,
        error = Error,
        projectileLaunch = _state.ProjectileLaunch,
        muzzle = _enemyMuzzle?.State,
        shotEffects = _enemyShotEffects?.State,
        muzzlePresentationError = _muzzlePresentationError,
        casingPresentationError = _casingPresentationError,
        beamPresentationError = _beamPresentationError,
        engagement = EngagementObservation,
        packageAnimation = PackageAnimationSelection,
        packageAnimationHandoff = PackageAnimationHandoff,
        hitReaction = HitReactionObservation,
        unbound = "forced-hit-reactions,combat-AI-tactics,confidence-threat-ratios,target-priority,hit-script-events,dynamic-equipment"
    };

    internal static RuntimeNativeActorCombat Attach(Node3D actor, RuntimeNativeNifSkeleton skeleton, string skeletonPath,
        FalloutReferenceWorld world, FalloutReferenceInstance state, FalloutPluginStack records, RuntimeLiveContentSource content,
        uint layer, uint mask, NativeActorCombatContext? context = null, bool newLaunchProcess = false,
        bool newIdleProcess = false)
    {
        world.InitializeSourceCorpse(state.Reference);
        var owner = new RuntimeNativeActorCombat
        {
            Name = "ActorCombat",
            _actor = actor,
            _skeleton = skeleton,
            _skeletonPath = skeletonPath,
            _headless = DisplayServer.GetName() == "headless",
            _world = world,
            _state = state,
            _records = records,
            _content = content,
            _layer = layer,
            _mask = mask,
            _newLaunchProcess = newLaunchProcess,
            _context = context
        };
        state.InitializeIdleRequestHistory(newIdleProcess);
        state.ConversationSuppressionSeconds ??= FalloutConversationSuppression.Sample(records.NumericSettings, state.SoundRandom.NextUnitFloat);
        state.ConversationHistory ??= FalloutConversationHistory.Create(records.NumericSettings);
        owner.PrepareHitReactionResources();
        actor.AddChild(owner);
        return owner;
    }

    private FalloutReferencePlacement CaptureSpatialPlacement()
    {
        if (!_actor.IsInsideTree())
            throw new InvalidOperationException("Detached actor cannot publish a live spatial placement.");
        var position = _actor.GlobalPosition / _skeleton.UnitsToMetres;
        var rotation = GamebryoCoordinate.ReferenceEuler(_actor.GlobalBasis);
        return new(_world.Placement(_state.Reference).Cell, [position.X, -position.Z, position.Y],
            [rotation.X, rotation.Y, rotation.Z]);
    }

    public override void _Ready()
    {
        _state.QuerySpatialPlacement = CaptureSpatialPlacement;
        // Publish only after this actual process entered the live scene. A cold
        // or previously materialized actor without the field stays unknown.
        if (_newLaunchProcess && _state.ProjectileLaunch is null)
            _state.ProjectileLaunch = FalloutActorProjectileLaunch.NewProcess();
        _state.StopCombat = StopCombat;
        _state.StopLooking = StopLooking;
        _hitReactionError = _state.CurrentHitReactionError;
        _state.CaptureEngagement = CaptureEngagement;
        _state.CanCaptureCorpseEquipment = CorpseEquipmentCaptureReady;
        _state.CaptureCorpseEquipment = CaptureCorpseEquipment;
        _state.CaptureCorpseEquipmentForFiniteWait = CaptureCorpseEquipmentForFiniteWait;
        _state.PrepareNativeInventoryRemoval = PrepareNativeInventoryRemoval;
        RefreshProcessEquipment(initializing: true);
        RestorePackageMotion();
        RestoreEngagementPose();
        // A cold cell enters the tree with this owner already attached. Its
        // parent is still visiting children during Ready, so adding the death
        // rig there would be rejected by Godot.
        if (Dead || _state.KnockedDown && _state.Ragdoll is not null) Callable.From(RestoreDeath).CallDeferred();
    }

    private void RestoreDeath()
    {
        if (!IsInsideTree() || IsQueuedForDeletion()) return;
        if (Dead && _deathPresentationAttempted) return;
        if (Dead) _deathPresentationAttempted = true;
        try
        {
            PrepareDeath();
            if (Dead)
            {
                RestoreCorpseEquipment();
                BeginDeath();
            }
            else BeginKnockdown();
        }
        catch (Exception error)
        {
            Error = error.Message;
            GD.PushError($"OPENNV_ACTOR_DEATH_UNBOUND reference={_state.Reference} {Error}");
        }
    }

    internal byte HitPart(Node collider)
    {
        var nodeWithBone = collider.HasMeta("opennv_nif_collision_bone")
            ? collider
            : (collider.GetParent()?.HasMeta("opennv_nif_collision_bone") == true ? collider.GetParent() : null);
        if (nodeWithBone is null) throw new NotSupportedException("Actor hit lacks a source collision bone.");
        var name = nodeWithBone.GetMeta("opennv_nif_collision_bone").AsString();
        if (_parts.TryGetValue(name, out var cached)) return cached;
        var parts = _world.BodyParts(_state.Reference).Parts;
        for (var bone = _skeleton.BoneIndex(name); bone >= 0; bone = _skeleton.Node.GetBoneParent(bone))
        {
            var current = _skeleton.Node.GetBoneName(bone).ToString();
            var part = parts.SingleOrDefault(part => part.Node == current);
            if (part is not null)
            {
                _parts.Add(name, part.Type);
                return part.Type;
            }
        }
        // The source torso is the residual body region; named limb roots carve
        // their descendants out of it. No synthetic capsule selects anatomy.
        var torso = parts.Single(part => part.Type == 0);
        _parts.Add(name, torso.Type);
        return torso.Type;
    }

    internal FalloutActorHit Hit(Node collider, FalloutWeaponDamage damage, FalloutFormKey attacker,
        int level, FalloutGlobalState globals, uint? weaponOnHitBehavior = null,
        Func<float>? nextWeaponRandomUnit = null, bool explosionDamage = false, FalloutFormKey? hitWeapon = null,
        FalloutReferenceHitKind hitKind = FalloutReferenceHitKind.Melee)
    {
        try
        {
            // A blast that went off at no part of the body takes it as a whole; the nearest part is still the one that may be lost.
            var nearest = HitPart(collider);
            var part = damage.Whole ? (byte)0 : nearest;
            _hitConditionLocation = explosionDamage ? -1 : part;
            _world.NoteBlow(_state.Reference, attacker, hitWeapon, damage.Blast);
            _world.BeforeActorHit(_state.Reference);
            if (!explosionDamage) _world.RecordActorWeaponContact(_state.Reference, attacker, hitWeapon, damage.WeaponScriptInstance);
            var strike = _world.Strike(damage, attacker, _state.Reference, hitWeapon, explosionDamage, Unaware(attacker));
            var defense = _world.Against(_world.Defense(_state.Reference, level, globals), strike, _state.Reference, attacker, hitWeapon);
            var amount = defense.Absorb(_records, strike.Amount, damage.AmmoEffects);
            amount = _world.Arrives(amount, attacker, _state.Reference, hitWeapon, explosionDamage, level, globals);
            if (attacker == _records.RuntimeFormKey(0x14))
                _world.LastArmorStruck = (_state.Reference, defense.Shown(_records, strike.Amount, damage.AmmoEffects), _world.LastArmorStruck.Blow + 1);
            var health = _world.Health(_state.Reference);
            var body = _world.BodyParts(_state.Reference);
            var bodyPart = body.Parts.Single(value => value.Type == part);
            var unprovoked = !Dead && !EngagedWith(attacker) && _world.ActorRelation(_state.Reference, attacker) != 1;
            bool Crippled(FalloutBodyPart limb) => limb.ActorValue is >= 25 and <= 31 && limb.HealthPercent > 0 &&
                _world.LimbCondition(_state.Reference, limb.ActorValue) <= 0;
            var useless = body.Parts.Where(Crippled).Select(limb => limb.Type).ToHashSet();
            bool Cripples() => body.Parts.Any(limb => !useless.Contains(limb.Type) && Crippled(limb));
            var losable = body.Parts.Single(value => value.Type == nearest);
            var mess = attacker == _records.RuntimeFormKey(0x14) ? FalloutBloodyMess.Read(_records, _world.PlayerValue?.Invoke((int)Content.Definitions.FalloutActorValueId.BloodyMess) ?? 0,
                useless.Contains(losable.Type), useless.Contains(0)) : null;
            var alive = !Dead;
            if (!Dead && amount * bodyPart.DamageMultiplier >= health.Current) PrepareDeath();
            var hit = _world.DamageActor(_state.Reference, attacker, part, amount, strike.LimbMultiplier, level, globals, wholeBody: damage.Whole);
            if (alive && !explosionDamage) WearArmor(part, strike.Amount, level, globals);
            if (!explosionDamage) _world.HitEvents.Mark(_state.Reference, attacker, hitWeapon, hitKind);
            if (hit.Died)
            {
                BeginDeath();
                ApplyLethalWeaponLimbEffect(losable, weaponOnHitBehavior, nextWeaponRandomUnit, mess, explosionDamage);
            }
            else if (hit.HealthDamage > 0)
            {
                Provoke(attacker);
                RequestHitReaction(hit, explosionDamage ? -1 : hit.Part);
            }
            if (!hit.Dead && bodyPart.ActorValue == FalloutHitRules.WeaponArm && Cripples()) DropWeapon(level, globals);
            foreach (var (spell, onlyWhenKilled) in strike.Effects)
                if (hit.Died || !onlyWhenKilled && !hit.Dead) _world.ReceiveSpell?.Invoke(_state.Reference, attacker, spell);
            if (strike.KnocksDown && !hit.Dead) FallDown();
            if (hit.Died) _world.KeepCause(_state.Reference, hitWeapon, explosionDamage);
            if (hit.Died && !explosionDamage)
                try { _world.Killed(attacker, _state.Reference, hitWeapon); }
                catch (NotSupportedException error) { GD.PushError($"OPENNV_BURST_UNBOUND reference={_state.Reference} {error.Message}"); }
            if (!explosionDamage && hitWeapon is { } weapon && !hit.Dead)
            {
                ReceiveWeaponTouchEffects(attacker, weapon, level, globals);
                var finalHealth = _world.Health(_state.Reference).Current;
                hit = hit with
                {
                    HealthAfter = finalHealth,
                    HealthDamage = hit.HealthDamage + hit.HealthAfter - finalHealth,
                    Died = hit.Died || !hit.Dead && Dead,
                    Dead = Dead
                };
            }
            _world.Struck?.Invoke(new(_state.Reference, attacker, hitWeapon, bodyPart.ActorValue is >= 25 and <= 30 ? bodyPart.ActorValue - 24 : 0,
                Math.Max(0, hit.HealthBefore - Math.Max(0, hit.HealthAfter)), strike.Critical, strike.KnocksDown, Cripples(), hit.Died, explosionDamage, unprovoked));
            if (hit.HealthBefore > 0) CryOut(attacker, hit.Died, Cripples(), strike.KnocksDown);
            Error = null;
            GD.Print($"OPENNV_ACTOR_HIT reference={hit.Reference} part={hit.Part} health={hit.HealthBefore:R}->{hit.HealthAfter:R} died={hit.Died}");
            return hit;
        }
        catch (Exception error)
        {
            Error = error.Message;
            throw;
        }
        finally { _hitConditionLocation = -1; }
    }

    private void PrepareDeath()
    {
        if (_ragdoll is not null) return;
        var authored = Dead && FalloutActorHealthSource.StartsDead(_records, _state.Base, _state.Templates)
            ? FalloutAuthoredRagdoll.Read(_records.GetEffective(_state.Reference)) : null;
        _ragdoll = RuntimeNativeActorRagdoll.Prepare(_actor, _skeleton, _state, _content, _skeletonPath, _layer, _mask,
            _world.BodyParts(_state.Reference).Parts, authored);
    }

    private void ApplyLethalWeaponLimbEffect(FalloutBodyPart part, uint? behavior, Func<float>? nextRandomUnit, FalloutBloodyMess? mess, bool blast)
    {
        if (behavior is not { } onHit) return;
        int Chance(string name) => checked((int)FalloutGameSettingIntegers.Read(_records, name));
        var fate = FalloutWeaponOnHitRules.Fate(onHit, _world.BodyParts(_state.Reference), part, Chance("iCombatExplodePartChance"), Chance("iCombatDismemberPartChance"),
            mess, blast, nextRandomUnit ?? (() => throw new NotSupportedException("Losing a limb has no persistent random owner.")));
        if (fate == FalloutLimbFate.Bursts)
        {
            BurstLimb(part);
            return;
        }
        if (fate == FalloutLimbFate.Stays)
        {
            _lastLimbEffect = new { part = part.Type, behavior = onHit, state = "stays" };
            return;
        }
        try
        {
            SeverLimb(part.Type);
            _lastLimbEffect = new { part = part.Type, behavior = onHit, state = "severed" };
        }
        catch (Exception error)
        {
            _lastLimbEffect = new { part = part.Type, behavior = onHit, state = "sever-unbound", error = error.Message };
            GD.PushError($"OPENNV_ACTOR_LIMB_SEVER_UNBOUND reference={_state.Reference} part={part.Type} {error.Message}");
        }
    }

    /// <summary>Blows a part of a dead body to pieces. When it is the trunk, everything that can comes off it.</summary>
    internal void BurstLimb(FalloutBodyPart part)
    {
        if (!Dead) throw new InvalidOperationException("Only the dead burst.");
        if (_state.Injury!.BurstParts?.Contains(part.Type) == true) return;
        try
        {
            PrepareDeath();
            foreach (var limb in part.Type == 0 ? _world.BodyParts(_state.Reference).Parts.Where(other => other.Type != 0 && (other.Flags & 1) != 0) : (part.Flags & 1) != 0 ? [part] : [])
                try { SeverLimb(limb.Type); }
                catch (NotSupportedException error)
                {
                    GD.Print($"OPENNV_ACTOR_LIMB_STAYS reference={_state.Reference} part={limb.Type} {error.Message}");
                }
            _world.BurstLimb(_state.Reference, part.Type);
            _ragdoll!.Burst(part.Type);
            EmitBurstEffect(part);
            _lastLimbEffect = new { part = part.Type, state = "burst" };
            GD.Print($"OPENNV_ACTOR_LIMB_BURST reference={_state.Reference} part={part.Type}");
        }
        catch (Exception error)
        {
            _lastLimbEffect = new { part = part.Type, state = "burst-unbound", error = error.Message };
            GD.PushError($"OPENNV_ACTOR_LIMB_BURST_UNBOUND reference={_state.Reference} part={part.Type} {error.Message}");
        }
    }

    internal void SeverLimb(byte type)
    {
        if (!Dead) throw new InvalidOperationException("Source limb separation requires a dead actor.");
        if (_state.Injury!.SeveredParts?.Contains(type) == true) return;
        PrepareDeath();
        // Whoever has only just been killed is still standing in the pose they died in. A limb needs a body that falls.
        if (!_ragdoll!.Active) BeginDeath();
        _ragdoll.RequireSeverable(type);
        _ragdoll.Sever(type);
        _world.SeverLimb(_state.Reference, type);
        _ragdoll.AddSeparationVelocity(type, FalloutGameSettingFloats.Read(_records, "fCombatDismemberedLimbVelocity"));
        if (_state.Injury!.Killer == _records.RuntimeFormKey(0x14)) _world.Tally?.Invoke("Dismembered Limbs", 1);
        EmitSeverEffect(_world.BodyParts(_state.Reference).Parts.Single(part => part.Type == type));
    }

    /// <summary>What a nail or a railway spike has just shot off goes with it to the next wall.</summary>
    internal void NailLimbs(FalloutProjectile projectile, FalloutActorHit hit, Vector3 way)
    {
        if (!projectile.PinsLimbs || !hit.Died || _ragdoll is not { Active: true }) return;
        foreach (var part in _state.Injury!.SeveredParts ?? []) _ragdoll.Nail(part, way, projectile.Range * _skeleton.UnitsToMetres);
    }

    private void BeginDeath()
    {
        _state.HitKnockback = null;
        _state.AggroWarning = null;
        _state.Investigation = null;
        _deathPresentationAttempted = true;
        RetireDeathPursuit();
        _state.KnockedDown = false;
        _state.FatigueKnockout = null;
        _state.HitReaction = null;
        _hitReactionClip = null;
        foreach (var area in _actor.FindChildren("*", "Area3D", true, false).OfType<Area3D>())
            if (area.HasMeta("opennv_nif_collision_bone")) GamebryoReferenceEnableRuntime.SetCollisionFilter(area, 0, 0);
        _ragdoll!.Activate();
        _corpseEquipmentRestored = true;
    }

    internal static RuntimeNativeActorCombat? Find(Node? collider)
    {
        for (var node = collider; node is not null; node = node.GetParent())
        {
            if (node is RuntimeNativeNpc npc) return npc.Combat;
            if (node is RuntimeNativeCreature creature) return creature.Combat;
        }
        return null;
    }
}
