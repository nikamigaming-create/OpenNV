using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

/// <summary>
/// The views of a queue at work. Each attack takes a path from the game's own tree, whose shots stand by the shooter, the target or
/// the projectile and slow the world down. Only a flat picture flies: whoever wears a headset keeps their own eyes and time.
/// </summary>
internal partial class RuntimeNativePlayer
{
    private sealed record CameraModel(FalloutNifNode Root, FalloutNifAnimationSampler? Track, FalloutNifTimeController? Time);
    private readonly Dictionary<string, CameraModel?> _vatsCameraModels = new(StringComparer.OrdinalIgnoreCase);
    private FalloutCameraPlayback? _vatsPlayback;
    private FalloutVatsSession.Attack? _vatsPlayed;
    private Camera3D? _vatsCamera;
    private RuntimeNativeProjectileFlight? _vatsFlight;
    private FalloutCameraMoment _vatsMoment;
    private FalloutCameraShot? _vatsShot;
    private Vector3 _vatsAnchor, _vatsSubject, _vatsForward;
    private float _vatsShotTime;
    private bool _vatsKillShown;
    private double? _timeBeforeVats;
    private int _ticksBeforeVats;
    private string? _vatsPath;

    /// <summary>Whether the player is seen from outside while an aimed attack runs.</summary>
    internal bool VatsCameraActive => _vatsCamera is not null;
    private float VatsPlayerShare => _vatsPlayback?.PlayerShare ?? 1;
    internal string VatsCameraState => $"path={_vatsPath} shot={_vatsShot?.Form} index={_vatsPlayback?.Index} moment={_vatsMoment} outside={VatsCameraActive} pace={Engine.TimeScale:f2}";

    private void BeginVatsPlayback(FalloutVatsSession.Attack attack)
    {
        _vatsMoment = FalloutCameraMoment.Shoot;
        _vatsFlight = null;
        _vatsKillShown = false;
        _vatsPlayed = attack;
        ChooseVatsPath(attack, landed: false);
    }

    /// <summary>Takes the path that fits what is about to happen, or what has just happened. Without one the present view stays.</summary>
    private void ChooseVatsPath(FalloutVatsSession.Attack attack, bool landed)
    {
        if (_xr is not null || _presentationRecords is not { } records || _hitReferences is not { } world) return;
        try
        {
            var facts = VatsCameraFacts(attack, landed);
            _vatsKillShown = facts.Fatal;
            float Ask(FalloutCondition condition) => facts.Answer(condition, records, world.FormLists, Random.Shared.NextSingle) ??
                (_combatCondition ?? throw new NotSupportedException("Camera paths have nobody to ask."))(condition);
            var chosen = FalloutCameraPaths.Of(records).Choose(Ask, shot => (!landed || shot.Moment == FalloutCameraMoment.Hit) && shot.Moment != FalloutCameraMoment.Zoom && HasRoom(shot, attack));
            if (chosen is not { } found)
            {
                if (!landed) EndVatsPlayback();
                return;
            }
            var limit = records.NumericSettings.Float("fVATSCameraMaxTime");
            _vatsPlayback = new(found.Shots, limit > 0 ? limit : 20);
            _vatsPath = found.Path.Record.FormKey.ToString();
            _vatsShot = null;
            BeginVatsShot(attack);
            GD.Print($"OPENNV_VATS_CAMERA path={_vatsPath} shots={found.Shots.Count} fatal={facts.Fatal} landed={landed}");
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException or KeyNotFoundException)
        {
            EndVatsPlayback();
            GD.PushWarning("OPENNV_VATS_CAMERA_UNBOUND " + error.Message);
        }
    }

    private FalloutCameraFacts VatsCameraFacts(FalloutVatsSession.Attack attack, bool landed)
    {
        var records = _presentationRecords!;
        var world = _hitReferences!;
        var target = attack.Target.Reference;
        var space = GetWorld3D().DirectSpaceState;
        var (fatal, crippled) = landed ? (IsDeadNow(target), false) : ForeseeVats(attack);
        var injury = landed && _vatsActors.ContainsKey(target) ? world.Get(target).Injury : null;
        var to = VatsBody(target) ?? GlobalPosition - GlobalBasis.Z;
        var toward = to - GlobalPosition;
        toward.Y = 0;
        toward = toward.IsZeroApprox() ? -GlobalBasis.Z : toward.Normalized();
        var step = records.NumericSettings.Float("fVATSSmartCameraCheckStepDistance");
        var steps = Math.Max(1, (int)records.NumericSettings.Float("fVATSSmartCameraCheckStepCount"));
        var eye = GlobalPosition + Vector3.Up * records.NumericSettings.Float("fVATSSmartCameraCheckHeight") * UnitsToMeters;
        var ignored = VatsBodies();
        bool Clear(Vector3 from, Vector3 goal)
        {
            using var query = NativeRays.Between(from, goal, CollisionMask, ignored);
            using var hit = space.IntersectRay(query);
            return hit.Count == 0;
        }
        FalloutCameraRoom Room(Vector3 side)
        {
            float free = 0, seen = 0;
            var at = eye;
            for (var number = 1; number <= steps; number++)
            {
                var next = eye + side * step * number * UnitsToMeters;
                if (!Clear(at, next)) break;
                at = next;
                free = step * number;
                if (seen == step * (number - 1) && Clear(next, to)) seen = free;
            }
            return new(free, seen);
        }
        var right = toward.Cross(Vector3.Up).Normalized();
        return new(attack.Weapon, attack.Target.Base, attack.Target.PartActorValue, (uint)attack.Action, _firstPerson?.Weapon?.WeaponAnimationType ?? 0, GlobalPosition.DistanceTo(to) / UnitsToMeters,
            attack.Success, fatal, crippled, injury?.SeveredParts?.Contains(attack.Target.Part) == true, injury?.BurstParts?.Contains(attack.Target.Part) == true,
            Room(right), Room(-right), Room(-toward), Room(toward));
    }

    // Whether the coming attack will most likely kill or cripple. What really happens is asked again once it has landed.
    private (bool Fatal, bool Crippled) ForeseeVats(FalloutVatsSession.Attack attack)
    {
        if (!attack.Success || _firstPerson?.Weapon is not { } weapon || _damage is null || _hitReferences is not { } world || !_vatsActors.ContainsKey(attack.Target.Reference)) return (false, false);
        var records = _presentationRecords!;
        float amount, limb;
        IReadOnlyList<FalloutAmmoEffect>? effects = null;
        if (IsMeleeWeapon(weapon))
        {
            var data = records.GetEffective(weapon.Form).ReadSubrecords().Single(field => field.Signature == "DATA").Data.Span;
            var blow = _damage.Resolve(weapon.Form, System.Buffers.Binary.BinaryPrimitives.ReadInt16LittleEndian(data[12..]));
            amount = blow.Amount;
            limb = blow.LimbMultiplier;
        }
        else
        {
            var shot = FalloutWeaponModifications.Apply(records, FalloutWeaponShot.Read(records, weapon.Form, _weaponHandling!.Ammunition(weapon), weapon.HasAmmunitionSource), _presentationInventory!.WeaponModMask(weapon.Form));
            var bullet = _damage.Resolve(shot);
            amount = bullet.Amount * Math.Max(1, shot.Projectiles);
            limb = bullet.LimbMultiplier;
            effects = bullet.AmmoEffects;
            if (shot.Projectile.ExplosionSource is { } blast) amount += _damage.Resolve(shot, blast.Damage).Amount;
        }
        if (attack.Move is { } move) amount *= move.Share;
        var health = world.Health(attack.Target.Reference);
        var body = world.BodyParts(attack.Target.Reference);
        var part = body.Parts.Single(value => value.Type == attack.Target.Part);
        amount = world.Defense(attack.Target.Reference, _combatLevel!(), _combatGlobals!).Absorb(records, amount, effects);
        var most = Math.Max(1, health.Base + health.Permanent + health.Temporary);
        var injured = world.Get(attack.Target.Reference).Injury?.LimbDamage;
        var limbed = part.ActorValue is >= 25 and <= 31;
        var whole = limbed ? world.LimbValue(attack.Target.Reference, part.ActorValue) : null;
        var after = new Dictionary<byte, float>(injured ?? new Dictionary<byte, float>());
        after[part.Type] = after.GetValueOrDefault(part.Type) + amount * limb;
        return (amount * part.DamageMultiplier >= health.Current, limbed && body.LimbCondition(part.ActorValue, most, injured, whole) > 0 && body.LimbCondition(part.ActorValue, most, after, whole) <= 0);
    }

    private bool IsDeadNow(FalloutFormKey reference) => _vatsActors.TryGetValue(reference, out var actor) && IsInstanceValid(actor.Node) && actor.Combat.Dead;

    /// <summary>The middle of whoever is aimed at, dead or alive.</summary>
    private Vector3? VatsBody(FalloutFormKey reference)
    {
        if (_vatsThings.TryGetValue(reference, out var thing)) return IsInstanceValid(thing.Node) ? thing.Node.GlobalPosition : null;
        return _vatsActors.TryGetValue(reference, out var actor) && IsInstanceValid(actor.Node) && actor.Node.IsInsideTree() ? VatsBone(actor, 0) ?? actor.Node.GlobalPosition + Vector3.Up : null;
    }

    private Vector3? VatsBone(VatsActor actor, byte type)
    {
        if (_hitReferences!.BodyParts(actor.Reference).Parts.FirstOrDefault(part => part.Type == type) is not { } part) return null;
        if (!actor.Skeleton.TryBoneIndex(string.IsNullOrEmpty(part.Target) ? part.Node : part.Target, out var bone)) return null;
        var point = (actor.Skeleton.Node.GlobalTransform * actor.Skeleton.Node.GetBoneGlobalPose(bone)).Origin;
        return point.IsFinite() ? point : null;
    }

    // Bodies do not stand in the way of a view; walls and furniture do.
    private Godot.Collections.Array<Rid> VatsBodies()
    {
        var bodies = NativeHold.Keep(new Godot.Collections.Array<Rid>(SelfQueryBodies));
        foreach (var actor in _vatsActors.Values) if (IsInstanceValid(actor.Node)) foreach (var body in actor.Combat.CollisionRids) bodies.Add(body);
        return bodies;
    }

    private Vector3 VatsSubject(FalloutCameraSubject subject, FalloutVatsSession.Attack attack, bool whole)
    {
        var self = GlobalPosition + Vector3.Up * _configuration.Player.SpawnCenterHeightMeters;
        var other = VatsBody(attack.Target.Reference) ?? _vatsSubject;
        return subject switch
        {
            FalloutCameraSubject.Projectile => _vatsFlight is { } flight && IsInstanceValid(flight) && flight.IsInsideTree() ? flight.GlobalPosition :
                _vatsMoment == FalloutCameraMoment.Hit ? other : VatsMuzzle(self),
            FalloutCameraSubject.Target or FalloutCameraSubject.Lead => whole || !_vatsActors.TryGetValue(attack.Target.Reference, out var actor) || !IsInstanceValid(actor.Node) || attack.Target.Part == 14 ? other :
                VatsBone(actor, attack.Target.Part) ?? other,
            _ => self,
        };
    }

    private Vector3 VatsMuzzle(Vector3 otherwise) => _sourceAudioFramePublished ? _sourceFirstPersonAudioFrame.Origin : otherwise;

    /// <summary>Where a shot stands and looks. The model moves in units before, beside and above its subject, ahead being the way to the target.</summary>
    private Transform3D? VatsPose(FalloutCameraShot shot, Vector3 anchor, Vector3 subject, Vector3 forward, float time)
    {
        if (CameraOf(shot.Model) is not { } model) return null;
        var move = model.Root.Transform.Translation;
        var turn = model.Root.Transform.RotationRowMajor;
        var basis = new Basis(new Vector3(turn[0], turn[3], turn[6]), new Vector3(turn[1], turn[4], turn[7]), new Vector3(turn[2], turn[5], turn[8]));
        if (model is { Track: { } track, Time: { } clock })
        {
            var at = clock.Phase + time * clock.Frequency;
            var length = clock.StopTime - clock.StartTime;
            // Those that go round and round begin again; the others stay where they end.
            at = length <= 0 ? clock.StartTime : ((clock.Flags >> 1) & 3) == 0 ? clock.StartTime + Mathf.PosMod(at, length) : Math.Clamp(clock.StartTime + at, clock.StartTime, clock.StopTime);
            var sample = track.Sample(at);
            move = sample.Translation ?? move;
            if (sample.Rotation is { } spin) basis = new(new Quaternion(spin.X, spin.Y, spin.Z, spin.W).Normalized());
        }
        var flat = new Vector3(forward.X, 0, forward.Z);
        var ahead = shot.Location == FalloutCameraSubject.Projectile && MathF.Abs(forward.Y) < .95f ? forward : flat.LengthSquared() > .0001f ? flat.Normalized() : -GlobalBasis.Z;
        var right = ahead.Cross(Vector3.Up).Normalized();
        var frame = new Basis(right, ahead, right.Cross(ahead).Normalized());
        var place = anchor + frame * new Vector3(move.X, move.Y, move.Z) * UnitsToMeters;
        Basis view;
        if (shot.LooksAtTarget)
        {
            var away = subject - place;
            if (away.LengthSquared() < .0001f) return null;
            view = Basis.LookingAt(away, MathF.Abs(away.Normalized().Y) < .999f ? Vector3.Up : ahead);
            // A model that lies along the ground has no turn of its own to add to that.
            if (basis.Y.Z < .7f) view *= basis.Orthonormalized();
        }
        else view = frame * basis.Orthonormalized();
        return place.IsFinite() && view.IsFinite() ? new(view.Orthonormalized(), place) : null;
    }

    private CameraModel? CameraOf(string path)
    {
        if (_vatsCameraModels.TryGetValue(path, out var known)) return known;
        CameraModel? model = null;
        try
        {
            if (path.Length > 0 && RuntimeLiveContentSource.Current is { } content && content.TryRead(path, null, out var bytes, out _))
            {
                var file = FalloutNifFile.Read(bytes);
                var root = file.ReadNode(file.Roots[0]);
                FalloutNifTransformController? moving = null;
                for (var at = root.Controller; at >= 0 && moving is null;)
                {
                    if (file.Blocks[at].TypeName != "NiTransformController") break;
                    moving = (FalloutNifTransformController)file.ReadObject(at);
                }
                model = new(root, moving is { Interpolator: >= 0 } ? new(file, moving.Interpolator) : null, moving?.Time);
            }
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or IOException)
        {
            GD.PushWarning($"OPENNV_VATS_CAMERA_MODEL_UNREAD model={path} {error.Message}");
        }
        return _vatsCameraModels[path] = model;
    }

    private (Vector3 Anchor, Vector3 Subject, Vector3 Forward) VatsStand(FalloutCameraShot shot, FalloutVatsSession.Attack attack)
    {
        var anchor = VatsSubject(shot.Location, attack, shot.WholeBody);
        var self = VatsSubject(FalloutCameraSubject.Attacker, attack, true);
        var target = VatsSubject(FalloutCameraSubject.Target, attack, shot.WholeBody);
        var subject = VatsSubject(shot.Target, attack, shot.WholeBody);
        if (shot.BetweenPercent > 0) subject = self.Lerp(target, Math.Clamp(shot.BetweenPercent / 100, 0, 1));
        var forward = shot.Location == FalloutCameraSubject.Projectile && _vatsFlight is { } flight && IsInstanceValid(flight) && !flight.Velocity.IsZeroApprox() ? flight.Velocity.Normalized() : target - self;
        return (anchor, subject, forward.IsZeroApprox() ? -GlobalBasis.Z : forward.Normalized());
    }

    /// <summary>A shot stands neither in a wall nor behind one. What looks through the eyes always has room.</summary>
    private bool HasRoom(FalloutCameraShot shot, FalloutVatsSession.Attack attack)
    {
        if (shot.ThroughTheEyes || shot.Model.Length == 0) return true;
        var (anchor, subject, forward) = VatsStand(shot, attack);
        if (VatsPose(shot, anchor, subject, forward, 0) is not { } pose) return false;
        using var ball = new SphereShape3D { Radius = .1f };
        var ignored = VatsBodies();
        var space = GetWorld3D().DirectSpaceState;
        using var inside = new PhysicsShapeQueryParameters3D { Shape = ball, Transform = new(Basis.Identity, pose.Origin), CollisionMask = CollisionMask, Exclude = ignored };
        if (space.IntersectShape(inside, 1).Count > 0) return false;
        using var line = NativeRays.Between(shot.LooksAtTarget ? subject : anchor, pose.Origin, CollisionMask, ignored);
        using var hit = space.IntersectRay(line);
        return hit.Count == 0;
    }

    private void BeginVatsShot(FalloutVatsSession.Attack attack)
    {
        // The path was found when the attack began. By now somebody may have moved, or a wall may have come between.
        while (_vatsPlayback?.Current is { } next && !HasRoom(next, attack)) if (!_vatsPlayback.Skip()) break;
        if (_vatsPlayback?.Current is not { } shot)
        {
            EndVatsPlayback();
            return;
        }
        if (_vatsShot is null || shot.FromTheStart || shot.Model != _vatsShot.Model) _vatsShotTime = 0;
        _vatsShot = shot;
        (_vatsAnchor, _vatsSubject, _vatsForward) = VatsStand(shot, attack);
        if (shot.ThroughTheEyes || shot.Model.Length == 0)
        {
            StandInOwnEyes();
            PublishVatsTime();
            return;
        }
        if (_vatsCamera is null)
        {
            _vatsCamera = new Camera3D
            {
                Name = "VatsCamera",
                TopLevel = true,
                Fov = FalloutCameraProjection.FromReferenceFov(75, _camera.Near / UnitsToMeters).VerticalFovDegrees,
                Near = _camera.Near,
                Far = _camera.Far,
                KeepAspect = _camera.KeepAspect,
                CullMask = FalloutNpcAppearanceSelfView.CameraMask(_selfCameraSourceMask, false),
                Environment = _camera.Environment,
                Attributes = _camera.Attributes,
                Compositor = _camera.Compositor,
            };
            AddChild(_vatsCamera);
            _vatsCamera.MakeCurrent();
            _thirdPerson?.SetViewPolicy(true, true);
            if (_firstPersonPixels is not null) _firstPersonPixels.Visible = false;
            VatsSound("UIVATSCameraIn");
        }
        PlaceVatsCamera(shot);
        PublishVatsTime();
    }

    private void PlaceVatsCamera(FalloutCameraShot shot)
    {
        if (_vatsCamera is { } camera && VatsPose(shot, _vatsAnchor, _vatsSubject, _vatsForward, _vatsShotTime) is { } pose) camera.GlobalTransform = pose;
    }

    /// <summary>Goes on with the present shot. True while it still has to be seen before the next attack may begin.</summary>
    private bool AdvanceVatsPlayback(double worldSeconds, bool over)
    {
        if (_vatsPlayback is not { } playback || _vatsPlayed is not { } attack) return false;
        var seconds = (float)Math.Min(.1, worldSeconds / Math.Max(.01, Engine.TimeScale));
        _vatsShotTime += seconds;
        if (over) _vatsMoment = FalloutCameraMoment.Hit;
        // Somebody who dies of what was not expected to kill gets the view of a kill after all.
        if (!_vatsKillShown && _vatsMoment == FalloutCameraMoment.Hit && IsDeadNow(attack.Target.Reference))
        {
            ChooseVatsPath(attack, landed: true);
            _vatsKillShown = true;
            playback = _vatsPlayback!;
            if (playback is null) return false;
        }
        if (playback.Advance(seconds, _vatsMoment, over))
        {
            if (playback.Current is null)
            {
                EndVatsPlayback();
                return false;
            }
            BeginVatsShot(attack);
            return _vatsPlayback is not null;
        }
        if (_vatsShot is { } shot)
        {
            var (anchor, subject, forward) = VatsStand(shot, attack);
            if (shot.FollowsLocation) (_vatsAnchor, _vatsForward) = (anchor, shot.Location == FalloutCameraSubject.Projectile ? forward : _vatsForward);
            if (shot.LooksAtTarget) _vatsSubject = subject;
            PlaceVatsCamera(shot);
        }
        PublishVatsTime();
        return true;
    }

    // More and smaller steps keep what flies and falls smooth, however slow the world goes.
    private void PublishVatsTime()
    {
        var pace = _vatsPlayback?.Pace ?? 1;
        if (_timeBeforeVats is null)
        {
            if (pace >= 1) return;
            (_timeBeforeVats, _ticksBeforeVats) = (Engine.TimeScale, Engine.PhysicsTicksPerSecond);
        }
        Engine.TimeScale = _timeBeforeVats.Value * pace;
        Engine.PhysicsTicksPerSecond = (int)Math.Min(_ticksBeforeVats / pace, 1200);
    }

    private void StandInOwnEyes()
    {
        if (_vatsCamera is not { } camera) return;
        _vatsCamera = null;
        if (IsInstanceValid(camera)) camera.QueueFree();
        if (IsInstanceValid(_camera) && _camera.IsInsideTree()) _camera.MakeCurrent();
        VatsSound("UIVATSCameraOut");
    }

    private void EndVatsPlayback()
    {
        _vatsPlayback = null;
        _vatsShot = null;
        _vatsPath = null;
        StandInOwnEyes();
        if (_timeBeforeVats is { } before)
        {
            Engine.TimeScale = before;
            Engine.PhysicsTicksPerSecond = _ticksBeforeVats;
            _timeBeforeVats = null;
        }
    }
}
