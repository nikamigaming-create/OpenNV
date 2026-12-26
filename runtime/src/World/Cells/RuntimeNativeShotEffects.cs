using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Cells;

// Short-lived source effects in world space. Gameplay owns the shot and hit;
// these nodes cannot change ammunition, health, inventory or actor identity.
internal sealed partial class RuntimeNativeShotEffects : Node3D
{
    private readonly FalloutPluginStack _records;
    private readonly RuntimeLiveContentSource _content;
    private readonly float _units;
    private readonly uint _worldMask;
    private readonly PhysicsBody3D? _shooter;
    private readonly Random _random = new();
    private readonly List<Effect> _effects = [];
    private const int MaximumRetainedEffects = 8;
    private readonly List<Effect> _completedEffects = [];
    private readonly record struct EffectKey(bool Beam, FalloutFormKey Form);

    private sealed class Effect(Node3D root, double remaining, NativeNifEffectPlayback? playback, EffectKey? reusable = null)
    {
        internal Node3D Root { get; } = root;
        internal double Remaining { get; set; } = remaining;
        internal NativeNifEffectPlayback? Playback { get; } = playback;
        internal EffectKey? Reusable { get; } = reusable;
        internal Func<Transform3D>? Follow { get; set; }
        internal Action? Completed { get; init; }
        internal Action<string>? Failed { get; init; }
        internal bool WasPlayed { get; set; }
        internal bool Faulted { get; set; }
        internal string? Error { get; set; }
    }
    private readonly NativeOwnedAnimationSoundPlayer _sounds;
    private RuntimeNativeImpactDecals? _decals;
    private FalloutShellCasing? _shell;
    private string? _shellPath;
    private RuntimeNativeNifPrototype? _shellPrototype;
    private string? _projectilePath;
    private FalloutNifFile? _projectileSource;
    private Node3D? _preparedProjectileModel;
    private readonly HashSet<RuntimeNativeProjectileFlight> _projectiles = [];
    private long _projectileLaunches, _projectileHits, _projectileMisses, _projectileErrors;
    private long _casings, _impacts;
    private object? _lastCasing, _lastImpact, _lastProjectile;
    private string? _decalError;
    internal bool CaptureReady => CaptureReadyWithFiniteSoundWait(false);
    internal bool CaptureReadyWithFiniteSoundWait(bool allowFiniteSoundWait) =>
        _effects.Count == 0 && _projectiles.Count == 0 && _projectileErrors == 0 &&
        _decals?.Count is not > 0 && _decalError is null &&
        (_sounds.CanCaptureSilent || allowFiniteSoundWait && _sounds.CanAwaitFiniteCompletion);
    internal string? CaptureBlocker
    {
        get
        {
            if (CaptureReady) return null;
            var blockers = new List<string>();
            if (_effects.Count != 0)
                blockers.Add(FormattableString.Invariant(
                    $"effects={_effects.Count}; faultedEffects={_effects.Count(effect => effect.Faulted)}; maximumRemainingSeconds={_effects.Max(effect => effect.Remaining):R}; activePlaybacks={_effects.Count(effect => effect.Playback?.Active == true)}; firstEffectError={_effects.FirstOrDefault(effect => effect.Error is not null)?.Error ?? "none-recorded"}"));
            if (_projectiles.Count != 0) blockers.Add($"projectileFlights={_projectiles.Count}");
            if (_projectileErrors != 0) blockers.Add($"projectileErrors={_projectileErrors}");
            if (_decals?.Count is > 0) blockers.Add($"decals={_decals.Count}");
            if (!_sounds.CanCaptureSilent) blockers.Add("sourceSoundsNotSilent=true");
            if (_decalError is not null) blockers.Add("decalError=" + _decalError);
            return string.Join(" | ", blockers);
        }
    }
    internal object State => new
    {
        captureReady = CaptureReady,
        captureBlocker = CaptureBlocker,
        casings = _casings,
        impacts = _impacts,
        active = _effects.Count,
        retainedImpacts = _completedEffects.Count(effect => effect.Reusable is { Beam: false }),
        preparedImpacts = _completedEffects.Count(effect => effect.Reusable is { Beam: false } && !effect.WasPlayed),
        particles = _effects.Where(effect => effect.Playback is not null).SelectMany(effect => effect.Playback!.Particles)
            .Select(particle => new { particle.BirthCount, particle.ActiveCount, particle.EmissionEnabled, particle.SimulatedSeconds }).ToArray(),
        preparedProjectileModel = _preparedProjectileModel is not null,
        projectileLaunches = _projectileLaunches,
        projectileHits = _projectileHits,
        projectileMisses = _projectileMisses,
        projectileErrors = _projectileErrors,
        projectileFlights = _projectiles.Select(projectile => projectile.Observation).ToArray(),
        lastProjectile = _lastProjectile,
        lastExplosionEffect = _lastExplosionEffect,
        beams = _beams,
        lastBeam = _lastBeam,
        lastCasing = _lastCasing,
        lastImpact = _lastImpact,
        decals = _decals?.Observation,
        decalError = _decalError,
        sounds = _sounds.State,
        unbound = "explosion-IPDS-projection,refraction-kernel,particle-motion-and-random-parity,decal-projection-parity,casing-contact-audio,retail-physics-and-pixel-match"
    };

    internal RuntimeNativeShotEffects(FalloutPluginStack records, RuntimeLiveContentSource content, float units,
        PhysicsBody3D? shooter, uint worldMask, NativeOwnedAnimationSoundPlayer? sounds = null)
    {
        Name = "SourceShotEffects";
        TopLevel = true;
        _records = records;
        _content = content;
        _units = units;
        _shooter = shooter;
        _worldMask = worldMask;
        _sounds = sounds ?? new(records, content, this, units, new FalloutSoundRandomState(
            BitConverter.ToUInt64(System.Security.Cryptography.RandomNumberGenerator.GetBytes(sizeof(ulong)))));
        if (sounds is null) AddChild(_sounds);
    }

    internal void PrepareShell(FalloutWeaponPresentation weapon)
    {
        if (weapon.IsThrownWeapon || weapon.IsMine) return;
        if (_shellPath == weapon.ShellModel) return;
        _shell ??= FalloutShellCasing.Read(_records);
        var prototype = weapon.ShellModel is { } path ? new RuntimeNativeNifPrototype(ReadBytes(path), _units) : null;
        _shellPrototype?.Scene.Root.Free();
        _shellPrototype = prototype;
        _shellPath = weapon.ShellModel;
    }

    internal void EjectCasing(Transform3D socket, Vector3 camera)
    {
        if (_shellPrototype is null || _shell is null || socket.Origin.DistanceTo(camera) > _shell.CameraDistance * _units) return;
        var started = System.Diagnostics.Stopwatch.GetTimestamp();
        var root = _shellPrototype.Instantiate();
        try
        {
            var bodies = root.FindChildren("*", "", true, false).OfType<RuntimeNifRigidBody>().ToArray();
            if (bodies.Length != 1) throw new NotSupportedException("Casing model has no unique source dynamic body.");
            var body = bodies[0];
            // Source local +Z is Godot local +Y. The independent world-space
            // jitter is additive, and must not be normalized after addition.
            var velocity = (socket.Basis.Y.Normalized() + new Vector3(Signed(), Signed(), Signed()) * _shell.DirectionVariation) * (_shell.Speed * _units);
            var spin = socket.Basis.X.Normalized() * Mathf.DegToRad(_shell.RotationDegrees * (1 + Signed() * _shell.RotationVariation));
            body.CollisionLayer = 0;
            body.CollisionMask = _worldMask;
            body.ContinuousCd = true;
            if (_shooter is not null) body.AddCollisionExceptionWith(_shooter);
            root.Transform = socket;
            AddChild(root);
            body.LinearVelocity = velocity;
            body.AngularVelocity = spin;
            foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
                for (var i = 0; i < mesh.Mesh.GetSurfaceCount(); i++)
                    if (mesh.GetActiveMaterial(i) is ShaderMaterial { ResourceName: NativeNifLightingMaterial.ResourceIdentity } shader)
                        shader.SetShaderParameter("source_store_encoded", false);
            _effects.Add(new(root, _shell.Lifetime, null));
            _lastCasing = new
            {
                ordinal = ++_casings,
                path = _shellPath,
                origin = V(socket.Origin),
                velocity = V(velocity),
                spin = V(spin),
                sourceAxis = "+Z",
                lifetime = _shell.Lifetime,
                instantiateMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(started).TotalMilliseconds,
                owner = "source-havok-body"
            };
        }
        catch
        {
            root.Free();
            throw;
        }
    }

    internal void PrepareProjectileModel(FalloutProjectile? source)
    {
        var path = source is { IsInstantRayAttack: false }
            ? source.Model ?? throw new NotSupportedException($"Projectile {source.Form} has no source model.")
            : null;
        if (_projectilePath != path) ClearProjectileModel();
        if (path is null || _preparedProjectileModel is not null) return;

        var model = _projectileSource ?? ReadModel(path);
        // Detached nodes preserve their authored startup behavior on tree entry.
        // Equip does not start controllers, physics, emitters, or a flight.
        _preparedProjectileModel = BuildProjectileModel(model);
        _projectileSource = model;
        _projectilePath = path;
    }

    private Node3D BuildProjectileModel(FalloutNifFile model) =>
        RuntimeNativeNifMeshBuilder.Build(model, _units, contentSource: _content, shareImmutableGeometry: true).Root;

    private void ClearProjectileModel()
    {
        _preparedProjectileModel?.Free();
        _preparedProjectileModel = null;
        _projectileSource = null;
        _projectilePath = null;
    }

    internal RuntimeNativeProjectileFlight PrepareProjectile(FalloutProjectile source, float gravity,
        Vector3 origin, Vector3 direction, uint collisionMask, IEnumerable<Rid> exclusions)
    {
        var friction = source.Type == 2 ? FalloutGameSettingFloats.Read(_records, "fGrenadeFriction") : 0;
        var restitution = source.Type == 2 ? FalloutGameSettingFloats.Read(_records, "fGrenadeRestitution") : 0;
        if (friction < 0 || restitution < 0)
            throw new InvalidDataException("Source grenade contact settings are negative.");

        if (_projectilePath != source.Model) PrepareProjectileModel(source);
        var model = _preparedProjectileModel ?? BuildProjectileModel(_projectileSource ??
            throw new NotSupportedException($"Projectile {source.Form} has no flight model owner."));
        _preparedProjectileModel = null;
        try
        {
            var flight = new RuntimeNativeProjectileFlight(_records, source, model, _units, gravity, origin, direction, collisionMask, exclusions);
            if (source.Type == 2)
            {
                flight.ContactFriction = friction;
                flight.ContactRestitution = restitution;
            }
            return flight;
        }
        catch
        {
            model.Free();
            throw;
        }
    }

    /// <summary>A sound from a spot nothing stands on.</summary>
    internal void Sound(FalloutFormKey sound, Vector3 from)
    {
        var spot = new Node3D();
        AddChild(spot);
        spot.GlobalPosition = from;
        _sounds.DispatchSound(sound, spot, () =>
        {
            if (IsInstanceValid(spot)) spot.QueueFree();
        });
    }

    internal void LaunchProjectile(RuntimeNativeProjectileFlight projectile)
    {
        if (!IsInsideTree() || projectile.IsFinished || _projectiles.Contains(projectile))
            throw new InvalidOperationException("Source projectile cannot be launched by this effects owner.");
        AddChild(projectile);
        _projectiles.Add(projectile);
        projectile.OnFinished = ProjectileFinished;
        _projectileLaunches++;
        projectile.Start();
    }

    internal void Impact(FalloutImpact source, Vector3 point, Vector3 normal, Vector3 incoming, Node3D? target = null, bool decal = true,
        Func<Transform3D>? follow = null)
    {
        var started = System.Diagnostics.Stopwatch.GetTimestamp();
        var direction = source.Orientation switch { 0 => normal, 1 => incoming, 2 => incoming.Bounce(normal), _ => throw new InvalidDataException("Impact orientation is invalid.") };
        if (!direction.IsFinite() || direction.LengthSquared() < .0001f) throw new InvalidDataException("Impact frame is degenerate.");
        var key = new EffectKey(false, source.Form);
        var effect = TakeCompletedEffect(key);
        var prepared = effect is { WasPlayed: false };
        var reused = effect is { WasPlayed: true };
        effect ??= BuildImpactEffect(source, key);
        var root = effect.Root;
        var built = System.Diagnostics.Stopwatch.GetTimestamp();
        try
        {
            // Source impact effects emit along their local +Z (Godot +Y).
            var y = direction.Normalized();
            var helper = Mathf.Abs(y.Dot(Vector3.Up)) < .99f ? Vector3.Up : Vector3.Right;
            var x = helper.Cross(y).Normalized();
            root.Transform = follow?.Invoke() ?? new(new Basis(x, y, x.Cross(y)), point);
            if (root.GetParent() is null) AddChild(root);
            if (reused) effect.Playback!.RestartCompleted();
            else effect.Playback?.Start();
            effect.WasPlayed = true;
            effect.Remaining = source.Duration;
            effect.Follow = follow;
            var playing = System.Diagnostics.Stopwatch.GetTimestamp();
            foreach (var sound in source.Sounds) _sounds.DispatchSound(sound, root);
            var sounded = System.Diagnostics.Stopwatch.GetTimestamp();
            _effects.Add(effect);
            if (decal && source.Decal is not null) PlaceDecal(source, point, normal, target);
            _lastImpact = new
            {
                ordinal = ++_impacts,
                form = source.Form.ToString(),
                source.Model,
                point = V(point),
                normal = V(normal),
                orientation = source.Orientation,
                source.TextureSet,
                prepared,
                reused,
                buildMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(started, built).TotalMilliseconds,
                playbackMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(built, playing).TotalMilliseconds,
                soundMilliseconds = System.Diagnostics.Stopwatch.GetElapsedTime(playing, sounded).TotalMilliseconds,
                decal = !decal ? "separate-projection" : source.Decal is not null ? "source-projected" : "source-disabled"
            };
        }
        catch
        {
            root.Free();
            throw;
        }
    }

    internal void PrepareImpact(FalloutImpact source)
    {
        foreach (var sound in source.Sounds) _sounds.PrepareSound(sound);
        var key = new EffectKey(false, source.Form);
        if (source.Model is null || _completedEffects.Count >= MaximumRetainedEffects ||
            _completedEffects.Any(effect => effect.Reusable == key)) return;
        var effect = BuildImpactEffect(source, key);
        if (effect.Reusable is not null) RetainCompletedEffect(effect);
        else effect.Root.Free();
    }

    internal void PrepareImpactDataSet(FalloutFormKey set)
    {
        var impacts = new Dictionary<FalloutFormKey, FalloutImpact>();
        var failures = new List<string>();
        for (var material = 0; material < 12; material++)
        {
            try
            {
                if (FalloutImpact.Resolve(_records, set, material) is { } impact)
                    impacts.TryAdd(impact.Form, impact);
            }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException)
            { failures.Add($"material {material}: {error.Message}"); }
        }
        // The equipped data set can reclaim old impact slots while a prepared
        // beam keeps its slot. Live effects and their audio are never touched.
        for (var index = _completedEffects.Count - 1; index >= 0; index--)
        {
            var effect = _completedEffects[index];
            if (effect.Reusable is not { Beam: false } key || impacts.ContainsKey(key.Form)) continue;
            _completedEffects.RemoveAt(index);
            effect.Root.Free();
        }
        foreach (var impact in impacts.Values)
        {
            try { PrepareImpact(impact); }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException)
            { failures.Add($"impact {impact.Form}: {error.Message}"); }
        }
        if (failures.Count != 0) throw new NotSupportedException($"Impact data set {set} preparation: {string.Join("; ", failures)}");
    }

    private Effect BuildImpactEffect(FalloutImpact source, EffectKey key)
    {
        var root = new Node3D();
        try
        {
            if (source.Model is not { } path) return new(root, source.Duration, null);
            root.AddChild(RuntimeNativeNifMeshBuilder.Build(ReadModel(path), _units,
                contentSource: _content, shareImmutableGeometry: true).Root);
            var playback = new NativeNifEffectPlayback(root, source.Duration, encoded: false, _sounds);
            var recyclable = !root.FindChildren("*", "", true, false).Any(node => node is CollisionObject3D);
            return new(root, source.Duration, playback, recyclable ? key : null);
        }
        catch
        {
            root.Free();
            throw;
        }
    }

    internal void PlaceDecal(FalloutImpact source, Vector3 point, Vector3 normal, Node3D? target = null)
    {
        try
        {
            if (_decals is null)
            {
                _decals = new(_records, _units);
                AddChild(_decals);
            }
            _decals.Place(source, point, normal, target);
            _decalError = null;
        }
        catch (Exception error)
        {
            _decalError = error.Message;
            GD.PushError("OPENNV_IMPACT_DECAL_UNBOUND " + error.Message);
        }
    }

    public override void _Process(double delta)
    {
        for (var i = _effects.Count - 1; i >= 0; i--)
        {
            var effect = _effects[i];
            if (effect.Faulted) continue;
            if (effect.Follow is not null) effect.Root.Transform = effect.Follow();
            try
            {
                effect.Remaining -= delta;
                effect.Playback?.Advance(delta);
            }
            catch (Exception error) when (effect.Failed is not null)
            {
                effect.Faulted = true;
                effect.Error = error.Message;
                effect.Failed(error.Message);
                GD.PushError("OPENNV_TRANSIENT_EXPLOSION_FAILED " + error.Message);
                continue;
            }
            if (effect.Remaining > 0 || effect.Playback is { Active: true } ||
                effect.Root.FindChildren("*", "AudioStreamPlayer3D", true, false).OfType<AudioStreamPlayer3D>().Any(voice => voice.Playing) ||
                _sounds.HasPendingEmitterSounds(effect.Root) || _sounds.HasEmitterVoices(effect.Root) ||
                effect.Completed is not null && !_sounds.CanRetireEmitter(effect.Root)) continue;
            _effects.RemoveAt(i);
            // A voice may be owned by the shared sound host outside this
            // subtree. Its emitter must finish before a pooled root can move.
            if (effect.Reusable is not null && _sounds.CanRetireEmitter(effect.Root))
                RetainCompletedEffect(effect);
            else effect.Root.Free();
            effect.Completed?.Invoke();
        }
    }

    private Effect? TakeCompletedEffect(EffectKey key)
    {
        var index = _completedEffects.FindLastIndex(effect => effect.Reusable == key);
        if (index < 0) return null;
        var effect = _completedEffects[index];
        _completedEffects.RemoveAt(index);
        return effect;
    }

    private void RetainCompletedEffect(Effect effect)
    {
        effect.Follow = null;
        if (_completedEffects.Count == MaximumRetainedEffects)
        {
            _completedEffects[0].Root.Free();
            _completedEffects.RemoveAt(0);
        }
        _completedEffects.Add(effect);
    }

    public override void _ExitTree()
    {
        foreach (var effect in _completedEffects)
        {
            if (effect.Root.GetParent() is null) effect.Root.Free();
            else effect.Root.QueueFree();
        }
        _completedEffects.Clear();
        foreach (var effect in _effects) effect.Failed?.Invoke("Explosion effect retired before natural completion.");
        _shellPrototype?.Scene.Root.Free();
        _shellPrototype = null;
        ForgetPieces();
        ClearProjectileModel();
        _beamPrototype?.Scene.Root.Free();
        _beamPrototype = null;
        _beamPath = null;
    }

    private void ProjectileFinished(RuntimeNativeProjectileFlight projectile)
    {
        _lastProjectile = projectile.Observation;
        _projectiles.Remove(projectile);
        if (projectile.Error is not null || projectile.Status is not ("hit" or "range-ended" or "stopped" or "detonated"))
            _projectileErrors++;
        else if (projectile.Contacts != 0) _projectileHits++;
        else _projectileMisses++;
    }

    private FalloutNifFile ReadModel(string path) => NativeOwnedNifCache.Read(_content, path, out _);
    private byte[] ReadBytes(string path) => _content.TryRead(path, null, out var bytes, out _) ? bytes :
        throw new FileNotFoundException("Source shot effect model is missing.", path);
    private float Signed() => _random.NextSingle() * 2 - 1;
    private static float[] V(Vector3 vector) => [vector.X, vector.Y, vector.Z];
}
