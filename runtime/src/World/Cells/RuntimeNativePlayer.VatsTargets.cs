using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    private sealed record VatsActor(Node3D Node, FalloutFormKey Reference,
        RuntimeNativeNifSkeleton Skeleton, RuntimeNativeActorCombat Combat);
    private readonly Dictionary<FalloutFormKey, VatsActor> _vatsActors = [];
    private FalloutFormKey? _vatsConditionTarget;

    private void DiscoverVatsActors()
    {
        _vatsActors.Clear();
        foreach (var combat in RuntimeNativeActorCombat.Present)
        {
            VatsActor? actor = combat.Body switch
            {
                RuntimeNativeNpc { Appearance.Reference: { } reference } npc => new(npc, reference, npc.Skeleton, combat),
                RuntimeNativeCreature { Appearance.Reference: { } reference } creature => new(creature, reference, creature.Skeleton, combat),
                _ => null
            };
            if (actor is not null && actor.Node.IsInsideTree() && !actor.Node.IsQueuedForDeletion() && actor.Combat.EffectiveEnabled && !actor.Combat.Dead &&
                _vatsAllowed.GetValueOrDefault(actor.Reference, true))
                _vatsActors.Add(actor.Reference, actor);
        }
        var maximum = FalloutGameSettingFloats.Read(_presentationRecords!, "fVATSMaxEngageDistance");
        if (!float.IsFinite(maximum) || maximum < 0) throw new InvalidDataException("VATS maximum engage distance is invalid.");
        _vatsActorChoices = _vatsActors.Values.Where(ActorAvailable)
            .Select(actor => (actor.Reference, Away: GlobalPosition.DistanceTo(actor.Node.GlobalPosition)))
            // Things are offered after people, and only while something of them is in sight.
            .Concat(NearbyVatsThings(maximum)).Where(entry => entry.Away / UnitsToMeters <= maximum)
            .OrderBy(entry => _vatsThings.ContainsKey(entry.Reference)).ThenBy(entry => entry.Away)
            .Select(entry => entry.Reference).ToArray();
    }

    private (FalloutFormKey Reference, float Away)[] NearbyVatsThings(float maximum)
    {
        DiscoverVatsThings();
        var camera = _xr?.Camera ?? _camera;
        return [.. _vatsThings.Values.Select(thing => (Thing: thing, Away: GlobalPosition.DistanceTo(thing.Node.GlobalPosition)))
            .Where(entry => entry.Away / UnitsToMeters <= maximum && ThingSeen(entry.Thing, camera) > 0).Select(entry => (entry.Thing.Reference, entry.Away))];
    }

    private IReadOnlyList<FalloutVatsSession.Target> VatsTargets() => Steadied(_vatsTargets ?? []);

    private async Task PrepareVatsTargets(FalloutVatsSession session, long generation)
    {
        NativeVatsVisibilitySamples? samples = null;
        try
        {
            samples = new(this, _xr?.Camera ?? _camera);
            _vatsVisibility = samples;
            var targets = await MeasureVatsTargets(samples, session, generation);
            if (generation != _vatsGeneration || !ReferenceEquals(session, _vats) || !VatsMenuActive) return;
            _vatsTargets = targets;
            _vatsPreparing = false;
            _vatsMenu!.Refresh();
        }
        catch (Exception error)
        {
            if (generation != _vatsGeneration || !ReferenceEquals(session, _vats) || !VatsMenuActive) return;
            _vatsError = error.Message;
            _vatsPreparing = false;
            RetireVats("visibility-failed");
            GD.PushError("OPENNV_NATIVE_VATS_VISIBILITY_DIVERGENCE: " + error.Message);
        }
        finally
        {
            samples?.Dispose();
            if (ReferenceEquals(_vatsVisibility, samples)) _vatsVisibility = null;
            if (generation == _vatsGeneration && ReferenceEquals(_vats, session))
            {
                _vatsPreparationElapsed = System.Diagnostics.Stopwatch.GetElapsedTime(_vatsPreparationStarted).TotalMilliseconds;
                _vatsPreparationLastSamples = samples?.State;
            }
        }
    }

    private async Task<IReadOnlyList<FalloutVatsSession.Target>> MeasureVatsTargets(NativeVatsVisibilitySamples samples,
        FalloutVatsSession session, long generation)
    {
        var weapon = RequireVatsWeapon();
        var instance = VatsInstance(weapon.Form);
        var selectedActor = _vatsSelectedActor ?? throw new InvalidOperationException("VATS has no selected-view actor.");
        void RequireCurrent()
        {
            if (generation != _vatsGeneration || !ReferenceEquals(session, _vats) || !VatsMenuActive ||
                session.CurrentPhase != FalloutVatsSession.Phase.Selecting || _vatsSelectedActor != selectedActor || RequireVatsWeapon().Form != weapon.Form ||
                VatsInstance(weapon.Form) != instance)
                throw new InvalidOperationException("VATS visibility preparation lost its selected session/weapon instance.");
        }
        RequireCurrent();
        var records = _presentationRecords!;
        var world = _hitReferences!;
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("VATS owned content source is absent.");
        // A handful of pellets is aimed like one bullet: the spread of the gun is that of the whole handful.
        FalloutWeaponShot? shot = null;
        var whole = AimsAtAll(weapon);
        if (!IsMeleeWeapon(weapon))
        {
            var ammunition = _weaponHandling!.Ammunition(weapon);
            if (weapon.HasAmmunitionSource && ammunition is null) throw new InvalidOperationException("The equipped VATS weapon has no available ammunition.");
            shot = FalloutWeaponShot.Read(records, weapon.Form, ammunition, weapon.HasAmmunitionSource);
            shot = FalloutWeaponModifications.Apply(records, shot, _presentationInventory!.WeaponModMask(weapon.Form));
            shot.RequireRuntimeAttackOwner();
        }
        var cost = FalloutVatsWeaponCost.Read(records, weapon.Form).ApplyPerks(_combatPerks?.Invoke() ?? [], VatsPerkCondition);
        var actorValue = _combatActorValue ?? throw new InvalidOperationException("VATS actor values are absent.");
        var arms = CrippledArms(_vatsVitals!.State);
        var spread = whole ? 0 : (_weaponSpread ??= new(records)).PlayerVatsWobbleDegrees(shot!, actorValue(shot!.SkillActorValue), actorValue(5),
            arms.Left, arms.Right, _combatPerks?.Invoke() ?? [], _combatCondition!,
            records.IsStandaloneFallout3 ? _weaponHandling!.ShotCondition(shot.Weapon) : 1);
        var maximumDistance = FalloutGameSettingFloats.Read(records, "fVATSMaxEngageDistance");
        if (!float.IsFinite(maximumDistance) || maximumDistance < 0) throw new InvalidDataException("VATS maximum engage distance is invalid.");
        var chanceOwner = new FalloutVatsRangedChance(records);
        if (_vatsThings.TryGetValue(selectedActor, out var thing))
            return whole || !ThingAvailable(thing) ? [] : [MeasureThing(thing, cost, (distance, diameter, seen) =>
                chanceOwner.Calculate(shot!.ResolvedMinimumSpread, spread + _playerProjectileLaunch!.AimChaseRadians, distance, diameter, seen, 100))];
        var targets = new List<FalloutVatsSession.Target>();
        var candidates = _vatsActors.Values.Where(actor => actor.Reference == selectedActor).Where(ActorAvailable)
            .Where(actor => GlobalPosition.DistanceTo(actor.Node.GlobalPosition) / UnitsToMeters <= maximumDistance)
            .OrderBy(actor => GlobalPosition.DistanceSquaredTo(actor.Node.GlobalPosition))
            .Select(actor => (Actor: actor, Parts: (IReadOnlyList<FalloutBodyPart>)[.. world.BodyParts(actor.Reference).Parts.Where(part => !whole || part.Type == 0)])).ToArray();
        _vatsPreparationCandidates = candidates.Sum(candidate => candidate.Parts.Count);
        foreach (var candidate in candidates)
        {
            var actor = candidate.Actor;
            if (!ActorAvailable(actor))
            {
                _vatsPreparationSkipped += candidate.Parts.Count;
                continue;
            }
            var distance = GlobalPosition.DistanceTo(actor.Node.GlobalPosition) / UnitsToMeters;
            if (distance > maximumDistance)
            {
                _vatsPreparationSkipped += candidate.Parts.Count;
                continue;
            }
            var bound = actor.Node switch
            {
                RuntimeNativeNpc npc => npc.CurrentWorldBound(content),
                RuntimeNativeCreature creature => creature.CurrentWorldBound(content),
                _ => throw new InvalidOperationException("VATS source actor presentation was replaced.")
            };
            var diameter = bound.Radius * 2 / UnitsToMeters;
            var source = records.GetEffective(world.Get(actor.Reference).Base);
            var name = world.ActorDisplayName(actor.Reference);
            foreach (var part in candidate.Parts)
            {
                RequireCurrent();
                // Whoever holds nothing has nothing to be shot out of the hands.
                if (part.Type == 14 && actor.Combat.AnimationWeapon is null)
                {
                    ++_vatsPreparationSkipped;
                    continue;
                }
                if (!TryVatsPoint(actor.Reference, part.Type, out _, out var visible))
                {
                    ++_vatsPreparationSkipped;
                    continue;
                }
                var fraction = await samples.MeasureAsync(actor.Node, part.Type);
                // An awaited old sampler may finish after cancel/reopen. Check
                // its actual owner before writing the replacement's telemetry.
                RequireCurrent();
                _vatsTargetMeasurements.Add(new
                {
                    reference = actor.Reference.ToString(),
                    part = part.Type,
                    projected = visible,
                    fraction,
                    samples = samples.State
                });
                RequireCurrent();
                if (!ActorAvailable(actor)) throw new InvalidOperationException("VATS visibility target retired during source sampling.");
                ++_vatsPreparationMeasured;
                var chance = whole ? CloseChance(weapon, shot?.Projectile, distance, shot is null ? 0 : actorValue(shot.SkillActorValue)) : chanceOwner.Calculate(shot!.ResolvedMinimumSpread, spread + _playerProjectileLaunch!.AimChaseRadians,
                    distance, diameter, fraction, part.HitChance);
                _vatsConditionTarget = actor.Reference;
                try
                {
                    using var context = world.VatsConditions.BeginPreview(new(weapon.Form, actor.Reference, source.FormKey, part.ActorValue));
                    chance = Math.Max(chance, FalloutPlayerPerkNumericEffects.ApplyContext(8, chance / 100,
                        _combatPerks?.Invoke() ?? [], VatsPerkCondition) * 100);
                }
                finally { _vatsConditionTarget = null; }
                targets.Add(new(actor.Reference, part.Type, name, whole ? name : part.Name.Length == 0 ? name : part.Name,
                    Math.Clamp(chance, 0, 100), cost, fraction > 0 && (!whole || chance > 0), source.FormKey, part.ActorValue));
            }
        }
        return targets;
    }

    private bool ActorAvailable(VatsActor actor) => IsInstanceValid(actor.Node) && actor.Node.IsInsideTree() &&
        !actor.Node.IsQueuedForDeletion() && actor.Combat.EffectiveEnabled && !actor.Combat.Dead &&
        _hitReferences!.IsResident(actor.Reference) && !_hitReferences.Get(actor.Reference).Deleted;

    private FalloutNifSphereBound? VatsMissBound(FalloutFormKey reference, byte partType)
    {
        if (!_vatsActors.TryGetValue(reference, out var actor) || !ActorAvailable(actor)) return null;
        var part = _hitReferences!.BodyParts(reference).Parts.Single(value => value.Type == partType);
        if (!actor.Skeleton.TryBoneIndex(string.IsNullOrEmpty(part.Target) ? part.Node : part.Target, out var bone)) return null;
        var content = RuntimeLiveContentSource.Current!;
        return actor.Node switch
        {
            RuntimeNativeNpc npc => npc.CurrentBoneWorldBound(content, bone),
            RuntimeNativeCreature creature => creature.CurrentBoneWorldBound(content, bone),
            _ => throw new InvalidOperationException("VATS miss actor presentation changed.")
        };
    }

    // Presentation projects the actual source target node; visibility/chance
    // remains the prepared gameplay sample. No raycasts or actor scans per draw.
    private Vector2? ProjectVatsTarget(FalloutVatsSession.Target target)
    {
        if (!TryVatsAimPoint(target.Reference, target.Part, out var point)) return null;
        var camera = _xr?.Camera ?? _camera;
        if (camera.IsPositionBehind(point)) return null;
        var pixel = camera.UnprojectPosition(point);
        var rect = camera.GetViewport().GetVisibleRect();
        return pixel.X >= rect.Position.X && pixel.Y >= rect.Position.Y && pixel.X <= rect.End.X && pixel.Y <= rect.End.Y ? pixel : null;
    }

    private bool TryVatsAimPoint(FalloutFormKey reference, byte partType, out Vector3 point)
    {
        point = Vector3.Zero;
        if (_vatsThings.TryGetValue(reference, out var thing))
        {
            if (!ThingAvailable(thing)) return false;
            point = ThingBounds(thing.Node).GetCenter();
            return point.IsFinite();
        }
        if (!_vatsActors.TryGetValue(reference, out var actor) || !ActorAvailable(actor)) return false;
        var part = _hitReferences!.BodyParts(reference).Parts.SingleOrDefault(part => part.Type == partType);
        if (part is null) return false;
        // A part whose bone this body does not have, such as a weapon that is not carried, is not there to be aimed at.
        if (!actor.Skeleton.TryBoneIndex(string.IsNullOrEmpty(part.Target) ? part.Node : part.Target, out var bone)) return false;
        point = (actor.Skeleton.Node.GlobalTransform * actor.Skeleton.Node.GetBoneGlobalPose(bone)).Origin;
        if (!point.IsFinite()) throw new InvalidDataException("VATS source aim point is non-finite.");
        return true;
    }

    private bool VatsActorLineOfSight(FalloutFormKey reference)
    {
        if (_vatsThings.TryGetValue(reference, out var thing)) return ThingAvailable(thing) && ThingSeen(thing, _xr?.Camera ?? _camera) > 0;
        if (!_vatsActors.TryGetValue(reference, out var actor) || !ActorAvailable(actor))
            throw new InvalidOperationException("Queued VATS actor retired before its sight outcome.");
        var offset = actor.Node.GlobalPosition - GlobalPosition;
        // The native query's near-root admission precedes its view cone/rays.
        if (offset.Length() < 2 * UnitsToMeters) return true;
        var cone = FalloutGameSettingFloats.Read(_presentationRecords!, "fDetectionViewCone");
        if (!FalloutActorSight.InCone(new(offset.X, offset.Y, offset.Z),
            new(-GlobalBasis.Z.X, -GlobalBasis.Z.Y, -GlobalBasis.Z.Z), cone)) return false;
        var exclusions = NativeHold.Keep(new Godot.Collections.Array<Rid>(CombatCollisionRids));
        var points = actor.Combat.DetectionSightPoints;
        return FalloutActorSight.AnyClear(points, point =>
        {
            using var query = NativeRays.Between(DetectionOrigin, new(point.X, point.Y, point.Z),
                CollisionMask | CollisionLayer, exclusions);
            using var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
            return hit.Count == 0 || hit["collider"].AsGodotObject() is Node collider &&
                RuntimeNativeActorCombat.Find(collider) == actor.Combat;
        });
    }

    private bool TryVatsPoint(FalloutFormKey reference, byte partType, out Vector3 point, out bool visible)
    {
        visible = false;
        if (!TryVatsAimPoint(reference, partType, out point) || !_vatsActors.ContainsKey(reference)) return false;
        var actor = _vatsActors[reference];
        var camera = _xr?.Camera ?? _camera;
        var screen = camera.UnprojectPosition(point);
        if (camera.IsPositionBehind(point) || !camera.GetViewport().GetVisibleRect().HasPoint(screen)) return true;
        var from = camera.GlobalPosition;
        using var hit = CastShotRay(from, point + (point - from).Normalized() * .01f);
        var collider = hit.TryGetValue("collider", out var value) ? value.AsGodotObject() as Node : null;
        visible = collider is null || collider == actor.Node || actor.Node.IsAncestorOf(collider);
        return true;
    }
}
