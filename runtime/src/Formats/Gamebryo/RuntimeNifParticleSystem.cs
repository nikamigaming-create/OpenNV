using Godot;
using System.Diagnostics;

namespace OpenNV.Runtime.Formats.Gamebryo;

// Source declarations and clocks are instance-owned. The source NIF supplies
// emission geometry, capacity, texture, curves and forces; the renderer supplies
// camera-facing particle quads, never an authored replacement effect.
internal sealed partial class RuntimeNifParticleSystem : Node3D
{
    private FalloutNifParticleSystem _source = null!;
    private FalloutNifParticleData _data = null!;
    private FalloutNifParticleModifier[] _modifiers = [];
    private FalloutNifParticleModifier[] _drawModifiers = [], _activeDrawModifiers = [];
    private readonly Dictionary<string, bool> _active = new(StringComparer.Ordinal);
    private readonly Dictionary<string, float> _rates = new(StringComparer.Ordinal);
    private readonly Dictionary<string, float> _speeds = new(StringComparer.Ordinal);
    private readonly Dictionary<string, float> _lifespans = new(StringComparer.Ordinal);
    private readonly Dictionary<string, float> _initialRadii = new(StringComparer.Ordinal);
    private readonly Dictionary<string, float> _gravityStrengths = new(StringComparer.Ordinal);
    private readonly Dictionary<string, double> _remainders = new(StringComparer.Ordinal);
    private readonly Dictionary<int, FalloutNifMeshData> _meshes = [];
    private readonly Dictionary<int, FalloutNifParticleSystem> _particleMeshSources = [];
    private string? _emissionError;
    private IReadOnlyDictionary<int, Node3D> _nodes = null!;
    private readonly Dictionary<int, Transform3D> _stepTransforms = [];
    private readonly Dictionary<int, NativeNifWorldAxes.Binding> _sources = [];
    private readonly Random _random = new();
    private ParticleTurbulence? _turbulence;
    private Particle[] _particles = [];
    private float[] _drawBuffer = [];
    private NativeParticleDrawOrder[] _drawOrder = [];
    private MultiMesh _draw = null!;
    private MultiMeshInstance3D _visual = null!;
    private Aabb _publishedBounds;
    private double _nextBoundsRefresh;
    private int _visibleCount;
    private static long _publicationCalls, _publishedParticles, _uploadedFloats, _sortTicks, _packTicks, _uploadTicks;
    internal static object PublicationTiming => new
    {
        scope = "process-cumulative-main-thread;upload-includes-native-call-not-GPU-execution",
        calls = _publicationCalls,
        particles = _publishedParticles,
        uploadedFloats = _uploadedFloats,
        sortMilliseconds = _sortTicks * (1000.0 / Stopwatch.Frequency),
        packMilliseconds = _packTicks * (1000.0 / Stopwatch.Frequency),
        uploadMilliseconds = _uploadTicks * (1000.0 / Stopwatch.Frequency)
    };
    private float _units;
    private Transform3D _previousParent, _parent, _parentInverse;
    private float _parentSeconds;
    private FalloutNifParticleParentVelocity? _parentVelocity;
    internal void ResetParentMotion()
    {
        _previousParent = GlobalTransform;
        _parentSeconds = 0;
    }
    internal void BeginParentMotion(double seconds)
    {
        NativeNifWorldAxes.RefreshAncestors(this);
        _parent = GlobalTransform;
        _parentInverse = _parent.AffineInverse();
        _parentSeconds = (float)seconds;
    }
    internal void EndParentMotion() => _previousParent = _parent;
    internal long BoundsPublications { get; private set; }
    internal int ActiveCount { get; private set; }
    internal long BirthCount { get; private set; }
    internal long DeathCount { get; private set; }
    internal double SimulatedSeconds { get; private set; }
    internal bool EmissionEnabled { get; set; } = true;
    internal void SetOutputEncoding(bool encoded)
    {
        RequireConfigured();
        ((ShaderMaterial)_draw.Mesh.SurfaceGetMaterial(0)).SetShaderParameter("source_store_encoded", encoded);
    }
    internal void ResetCompleted()
    {
        RequireConfigured();
        if (_advancing) throw new InvalidOperationException("Particle reset cannot reenter an advancing lifetime.");
        if (ActiveCount != 0) throw new InvalidOperationException("Live particles cannot be recycled.");
        foreach (var modifier in _modifiers)
        {
            _active[modifier.Name] = modifier.Active;
            if (modifier is FalloutNifParticleVolumeEmitter volume)
            {
                _speeds[modifier.Name] = volume.Emitter.Speed;
                _lifespans[modifier.Name] = volume.Emitter.Life;
                _initialRadii[modifier.Name] = volume.Emitter.Radius;
            }
            else if (modifier is FalloutNifParticleMeshEmitter mesh)
            {
                _speeds[modifier.Name] = mesh.Emitter.Speed;
                _lifespans[modifier.Name] = mesh.Emitter.Life;
                _initialRadii[modifier.Name] = mesh.Emitter.Radius;
            }
            else if (modifier is FalloutNifParticleGravity gravity) _gravityStrengths[modifier.Name] = gravity.Strength;
        }
        foreach (var name in _rates.Keys)
        {
            _rates[name] = 0;
            _remainders[name] = 0;
        }
        ResetLifecycle();
        BirthCount = DeathCount = CollisionCount = 0;
        SimulatedSeconds = 0;
        EmissionEnabled = false;
        _nextBoundsRefresh = 0;
        _publishedBounds = default;
    }
    internal IReadOnlyList<Vector3> Positions => _particles.Take(ActiveCount).Select(value => value.Position).ToArray();
    internal object Observation => new
    {
        block = _source.Block.Index,
        worldSpace = _source.WorldSpace,
        capacity = _particles.Length,
        emissionError = _emissionError,
        particleSources = _particleMeshSources.Values.Select(source => new
        {
            block = source.Block.Index,
            type = source.Block.TypeName,
            data = source.Geometry.Data
        }).ToArray(),
        active = ActiveCount,
        births = BirthCount,
        deaths = DeathCount,
        collisions = CollisionCount,
        seconds = SimulatedSeconds,
        modifiers = _modifiers.Select(modifier => new
        {
            block = modifier.Block.Index,
            modifier.Name,
            modifier.Order,
            active = _active[modifier.Name],
            rate = _rates.GetValueOrDefault(modifier.Name),
            speed = _speeds.GetValueOrDefault(modifier.Name),
            lifespan = _lifespans.GetValueOrDefault(modifier.Name),
            initialRadius = _initialRadii.GetValueOrDefault(modifier.Name),
            gravityStrength = modifier is FalloutNifParticleGravity ? (float?)_gravityStrengths[modifier.Name] : null,
            remainder = _remainders.GetValueOrDefault(modifier.Name)
        }).ToArray(),
        // Packed fields preserve float32 values, including signed zero; the
        // render trace stores these exact bytes alongside the MultiMesh buffer.
        lifecycle = LifecycleObservation,
        keyColorOwners = _keyColors.Select(pair => new
        {
            modifier = pair.Key,
            data = pair.Value.Source.Block.Index,
            keys = pair.Value.Source.Keys.Length,
            interpolation = pair.Value.Source.Interpolation,
            clock = "particle-age / birth-lifespan",
            nativeRetailParity = "unverified"
        }).ToArray(),
        encoding = "particle:position3,velocity3,age,life,radius,angle,spin,color4:f32-le;texture:i32-le",
        state = System.Convert.ToBase64String(ObservationBytes()),
        missing = new[] { "retail-particle-identity-and-random-sequence-join", "retail-modifier-motion-parity", "retail-plane-sidedness-and-moving-plane-response",
            "retail-sphere-initial-overlap-and-moving-collider-response", "retail-color-curve-clock-and-pixels", "retail-spawn-variation-equations",
            "retail-particle-birth-event-time-and-order", "complete-particle-lifecycle-event-sink" },
    };

    private byte[] ObservationBytes()
    {
        using var stream = new MemoryStream();
        using var writer = new BinaryWriter(stream);
        foreach (var particle in _particles.AsSpan(0, ActiveCount))
        {
            writer.Write(particle.Position.X);
            writer.Write(particle.Position.Y);
            writer.Write(particle.Position.Z);
            writer.Write(particle.Velocity.X);
            writer.Write(particle.Velocity.Y);
            writer.Write(particle.Velocity.Z);
            writer.Write(particle.Age);
            writer.Write(particle.Life);
            writer.Write(particle.Radius);
            writer.Write(particle.Angle);
            writer.Write(particle.Spin);
            writer.Write(particle.InitialColor.R);
            writer.Write(particle.InitialColor.G);
            writer.Write(particle.InitialColor.B);
            writer.Write(particle.InitialColor.A);
            writer.Write(particle.Texture);
        }
        return stream.ToArray();
    }

    private struct Particle
    {
        internal Vector3 Position, Velocity;
        internal float Age, Life, Radius, Angle, Spin, MotionSeconds;
        internal int Texture, SourceBirth;
        internal long Identity, ParentIdentity;
        internal ushort Generation;
        internal Color InitialColor;
        internal NativeParticleAngleCache DrawAngle;
    }

    private ShaderMaterial ConfigureSource(FalloutNifFile file, FalloutNifParticleSystem source,
        IReadOnlyDictionary<int, Node3D> nodes, Material material, float units)
    {
        _source = source;
        _nodes = nodes;
        _units = units;
        _data = file.ReadObject(source.Geometry.Data) as FalloutNifParticleData ??
            throw new InvalidDataException("Particle system has no particle data.");
        // The six source keep bits request CPU attribute retention, independently
        // of compression. This owner retains its source data and particle state;
        // requesting retention does not introduce another simulation mode.
        if (_data.Maximum == 0 || _data.Additional != -1 || _data.Active != 0 || _data.HasNormals || _data.HasRotations ||
            _data.HasAxes || (_data.Keep & ~0x3f) != 0 || _data.Compress != 0 || _data.Flags != 0 || _data.Consistency != 0 ||
            _data.HasTextureIndices != (_data.Subtextures.Length != 0))
            throw new NotSupportedException($"Particle data {_data.Block.Index} has unsupported runtime fields.");
        _modifiers = source.Modifiers.Select(index => file.ReadObject(index) as FalloutNifParticleModifier ??
            throw new InvalidDataException("Particle modifier reference is not a modifier.")).OrderBy(value => value.Order).ToArray();
        _parentVelocity = _modifiers.OfType<FalloutNifParticleParentVelocity>().SingleOrDefault();
        if (_parentVelocity?.Damping < 0) throw new InvalidDataException("Parent velocity damping is negative.");
        foreach (var modifier in _modifiers)
        {
            if (modifier.Target != source.Block.Index || !_active.TryAdd(modifier.Name, modifier.Active))
                throw new InvalidDataException("Particle modifier has a wrong target or duplicate name.");
            switch (modifier)
            {
                case FalloutNifParticleColorKeys colors:
                    ConfigureColorKeys(file, colors);
                    break;
                case FalloutNifParticleColliderManager manager:
                    ConfigureColliders(file, manager);
                    break;
                case FalloutNifParticleVolumeEmitter volume:
                    _speeds.Add(modifier.Name, volume.Emitter.Speed);
                    RequireNode(volume.Object);
                    ValidateEmitter(volume.Emitter);
                    if (volume switch
                    {
                        FalloutNifParticleBoxEmitter box => box.Dimensions.X < 0 || box.Dimensions.Y < 0 || box.Dimensions.Z < 0,
                        FalloutNifParticleCylinderEmitter cylinder => cylinder.CylinderRadius < 0 || cylinder.Height < 0,
                        FalloutNifParticleSphereEmitter sphere => sphere.SphereRadius < 0,
                        _ => true,
                    }) throw new InvalidDataException("Particle volume has invalid dimensions.");
                    break;
                case FalloutNifParticleMeshEmitter mesh:
                    _speeds.Add(modifier.Name, mesh.Emitter.Speed);
                    ValidateEmitter(mesh.Emitter);
                    if (mesh.Meshes.Length == 0 || mesh.VelocityType > 2 || mesh.EmissionType > 4)
                        throw new NotSupportedException("Particle mesh emission mode has no sampler.");
                    foreach (var index in mesh.Meshes)
                    {
                        RequireNode(index);
                        if (file.ReadObject(index) is FalloutNifParticleSystem particleSource)
                        {
                            if (file.ReadObject(particleSource.Geometry.Data) is not FalloutNifParticleData)
                                throw new InvalidDataException("Particle emitter source has no declared particle data.");
                            _particleMeshSources.TryAdd(index, particleSource);
                            continue;
                        }
                        var data = file.ReadMeshData(file.ReadGeometry(index).Data);
                        if (data.Vertices.Length == 0 || mesh.VelocityType == 0 && data.Normals.Length != data.Vertices.Length ||
                            mesh.EmissionType != 0 && data.Triangles.Length == 0)
                            throw new InvalidDataException("Particle emitter mesh is incomplete.");
                        _meshes.TryAdd(index, data);
                    }
                    break;
                case FalloutNifParticleSpawn spawn:
                    FalloutNifParticleSpawnRules.Validate(spawn);
                    break;
                case FalloutNifParticleGrowFade grow when grow.Grow < 0 || grow.Fade < 0 || grow.Scale < 0:
                    throw new InvalidDataException("Particle growth contains a negative duration or scale.");
                case FalloutNifParticleGravity gravity:
                    _gravityStrengths.Add(modifier.Name, gravity.Strength);
                    RequireNode(gravity.Object);
                    if (gravity.ForceType > 1 || gravity.Decay < 0 || gravity.Turbulence < 0 || gravity.TurbulenceScale < 0)
                        throw new NotSupportedException("Particle gravity has an invalid force, decay or turbulence declaration.");
                    if (gravity.Turbulence > 0) _turbulence ??= new(_random.Next());
                    break;
                case FalloutNifParticleDrag drag:
                    RequireNode(drag.Object);
                    if (drag.Percentage < 0 || drag.Range < 0 || drag.Falloff < 0 || Convert(drag.Axis).LengthSquared() == 0)
                        throw new InvalidDataException("Particle drag has invalid strength, extent or axis.");
                    break;
                case FalloutNifParticleBomb bomb:
                    RequireNode(bomb.Object);
                    if (bomb.DecayType > 2 || bomb.Symmetry > 2 || bomb.Decay < 0 || Convert(bomb.Axis).LengthSquared() == 0)
                        throw new NotSupportedException("Particle bomb force is outside the declared symmetry/decay contract.");
                    break;
            }
        }
        ConfigureSpawning(file);
        if (!_modifiers.OfType<FalloutNifParticleAgeDeath>().Any() ||
            !_modifiers.Any(value => value.Block.TypeName == "NiPSysPositionModifier") ||
            !_modifiers.OfType<FalloutNifParticleBounds>().Any())
            throw new NotSupportedException("Particle system lacks lifetime, position or bounds ownership.");
        _drawModifiers = _modifiers.Where(modifier => modifier is
            FalloutNifParticleGrowFade or FalloutNifParticleColor or FalloutNifParticleColorKeys).ToArray();
        _activeDrawModifiers = new FalloutNifParticleModifier[_drawModifiers.Length];
        _particles = new Particle[_data.Maximum];
        _drawOrder = new NativeParticleDrawOrder[_data.Maximum];
        _drawBuffer = new float[checked(_data.Maximum * NativeParticleDrawBuffer.Stride)];
        if (material is not ShaderMaterial shader || shader.ResourceName != NativeNifEffectMaterial.ResourceIdentity)
            throw new NotSupportedException("Particle material has no admitted source shader.");
        return shader;
    }

    private void ValidateEmitter(FalloutNifParticleEmitter emitter)
    {
        if (emitter.Radius < 0 || emitter.RadiusVariation < 0 || emitter.Life <= 0 || emitter.LifeVariation < 0 ||
            emitter.SpeedVariation < 0 || emitter.DeclinationVariation < 0 || emitter.PlanarVariation < 0)
            throw new InvalidDataException("Particle emitter has an invalid range.");
        _rates.Add(emitter.Name, 0);
        _remainders.Add(emitter.Name, 0);
        _lifespans.Add(emitter.Name, emitter.Life);
        _initialRadii.Add(emitter.Name, emitter.Radius);
    }

    private void RequireNode(int index)
    {
        if (!_nodes.ContainsKey(index)) throw new InvalidDataException($"Particle transform {index} is not reachable.");
    }

    internal RuntimeNifControllerChannel Bind(FalloutNifFile file, FalloutNifControllerLink link)
    {
        RequireConfigured();
        if (link.ControllerType == "NiPSysGravityStrengthCtlr")
        {
            if (!ReferenceEquals(file, _sourceFile) || link.PropertyType.Length != 0 || link.Variable2.Length != 0 ||
                link.Priority != 0 || !_gravityStrengths.ContainsKey(link.Variable1) ||
                file.ReadObject(link.Controller) is not FalloutNifParticleController controller ||
                controller.Block.TypeName != link.ControllerType || controller.Time.Target != _source.Block.Index ||
                controller.Modifier != link.Variable1 || (controller.Time.Flags & 0x40) == 0)
                throw new NotSupportedException("Particle gravity-strength channel has no declared gravity owner.");
            var sampler = new FalloutNifFloatAnimation(file, link.Interpolator);
            return new(time =>
            {
                RequireConfigured();
                var strength = sampler.Sample(time);
                if (!float.IsFinite(strength)) throw new InvalidDataException("Particle gravity strength is not finite.");
                _gravityStrengths[link.Variable1] = strength;
            });
        }
        if (link.ControllerType == "NiPSysEmitterInitialRadiusCtlr")
        {
            if (link.PropertyType.Length != 0 || link.Variable2.Length != 0 || link.Priority != 0 ||
                !_initialRadii.ContainsKey(link.Variable1))
                throw new NotSupportedException("Particle initial-radius channel has no declared emitter owner.");
            var sampler = new FalloutNifFloatAnimation(file, link.Interpolator);
            return new(time =>
            {
                RequireConfigured();
                var radius = sampler.Sample(time);
                if (!float.IsFinite(radius) || radius < 0)
                    throw new InvalidDataException("Particle initial radius is negative or not finite.");
                _initialRadii[link.Variable1] = radius;
            });
        }
        if (link.ControllerType == "NiPSysEmitterLifeSpanCtlr" && link.Variable2.Length == 0 && _lifespans.ContainsKey(link.Variable1))
        {
            var sampler = new FalloutNifFloatAnimation(file, link.Interpolator);
            return new(time =>
            {
                RequireConfigured();
                var value = sampler.Sample(time);
                if (!float.IsFinite(value) || value < 0) throw new InvalidDataException("Particle emitter lifespan is not finite/nonnegative.");
                _lifespans[link.Variable1] = value;
            });
        }
        if (link.ControllerType == "NiPSysEmitterSpeedCtlr" && link.Variable2.Length == 0 && _speeds.ContainsKey(link.Variable1))
        {
            var sampler = new FalloutNifFloatAnimation(file, link.Interpolator);
            return new(time =>
            {
                RequireConfigured();
                var speed = sampler.Sample(time);
                if (!float.IsFinite(speed)) throw new InvalidDataException("Particle emitter speed is not finite.");
                _speeds[link.Variable1] = speed;
            });
        }
        if (!_active.ContainsKey(link.Variable1)) throw new InvalidDataException("Particle controller targets a missing modifier.");
        if (link.ControllerType == "NiPSysEmitterCtlr" && link.Variable2 == "BirthRate" && _rates.ContainsKey(link.Variable1))
        {
            var sampler = new FalloutNifFloatAnimation(file, link.Interpolator);
            return new(time =>
            {
                RequireConfigured();
                var rate = sampler.Sample(time);
                if (!float.IsFinite(rate)) throw new InvalidDataException("Particle emitter birth rate is not finite.");
                _rates[link.Variable1] = Math.Max(0, rate);
            });
        }
        if (link.ControllerType == "NiPSysEmitterCtlr" && link.Variable2 == "EmitterActive" && _rates.ContainsKey(link.Variable1) ||
            link.ControllerType == "NiPSysModifierActiveCtlr" && link.Variable2.Length == 0)
        {
            var sampler = new FalloutNifBoolAnimation(file, link.Interpolator);
            return new(time =>
            {
                RequireConfigured();
                _active[link.Variable1] = sampler.Sample(time);
            }, sampler.BoundaryTimes);
        }
        throw new NotSupportedException($"Particle channel {link.Variable1}/{link.Variable2} is unsupported.");
    }

    public override void _EnterTree() => _sources.Clear();

    public override void _Ready()
    {
        RequireConfigured();
        if (_source.WorldSpace)
        {
            _visual.TopLevel = true;
            _visual.GlobalTransform = Transform3D.Identity;
        }
        ResetParentMotion();
    }

    public override void _Process(double delta)
    {
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.Particle);
        _owed += delta;
        var (seen, pace) = Attention();
        if (_owed < pace) return;
        var span = _owed;
        _owed = 0;
        BeginParentMotion(span);
        Advance((float)span, pace >= .05 ? 1f / 15f : pace > .02 ? 1f / 30f : 1f / 60f);
        EndParentMotion();
        if (seen) Publish();
    }

    // Time that has gone by in the world but not yet for smoke that nobody looks at.
    private double _owed;
    /// <summary>What is behind the eyes is not drawn and gets by with a coarse life until somebody turns round; what is far off moves a little less often.</summary>
    private (bool Seen, double Pace) Attention()
    {
        if (_publicationCalls == 0 || GetViewport().GetCamera3D() is not { } camera) return (true, 0);
        if (!IsVisibleInTree()) return (false, .1);
        var middle = _publishedBounds.GetCenter();
        var reach = _publishedBounds.Size.Length() * .5f;
        if (!_source.WorldSpace)
        {
            var pose = GlobalTransform;
            middle = pose * middle;
            reach *= pose.Basis.Scale.Abs()[(int)pose.Basis.Scale.Abs().MaxAxisIndex()];
        }
        var eyes = camera.GlobalTransform;
        var away = middle - eyes.Origin;
        // Both eyes of a headset look well within the half of the world before the face.
        if (away.Dot(-eyes.Basis.Z.Normalized()) < -(reach + 4)) return (false, .1);
        // Up close it moves with every picture, further off sixty, thirty and twenty times a second.
        var far = away.Length() - reach;
        return (true, far > 110 ? .05 : far > 50 ? 1 / 30.0 : far > 15 ? 1 / 60.0 : 0);
    }

    internal void Advance(float delta, float longest = 1f / 60f)
    {
        RequireConfigured();
        if (!float.IsFinite(delta) || delta < 0) throw new ArgumentOutOfRangeException(nameof(delta));
        if (_advancing) throw new InvalidOperationException("Particle lifetime cannot reenter an advance.");
        var end = SimulatedSeconds + delta;
        if (!double.IsFinite(end)) throw new InvalidDataException("Particle lifetime clock overflowed.");
        _advancing = true;
        try
        {
            double remaining = delta;
            while (remaining > 0)
            {
                var step = (float)Math.Min(remaining, longest);
                var next = remaining - step;
                if (step <= 0 || next >= remaining)
                    throw new InvalidDataException("Particle lifetime cannot represent advancing time.");
                _stepOrdinal = checked(_stepOrdinal + 1);
                Step(step);
                remaining = Math.Max(0, next);
                SimulatedSeconds += step;
            }
            SimulatedSeconds = end;
        }
        finally { _advancing = false; }
    }

    private void Step(float delta)
    {
        // Source node poses stay fixed during this synchronous modifier pass,
        // unless a lifecycle observer changes them. Never retain a pose across
        // simulation steps or reuse one while callbacks own that possibility.
        _stepTransforms.Clear();
        for (var i = 0; i < ActiveCount; i++) _particles[i].MotionSeconds = delta;
        foreach (var modifier in _modifiers)
        {
            if (!_active[modifier.Name]) continue;
            if (modifier is FalloutNifParticleVolumeEmitter or FalloutNifParticleMeshEmitter)
            {
                if (!EmissionEnabled) continue;
                EmitScheduled(modifier, delta);
            }
            else if (modifier is FalloutNifParticleAgeDeath age) AgeAndRetire(age, delta);
            else if (modifier is FalloutNifParticleColliderManager manager) Collide(manager);
            else if (modifier is FalloutNifParticleGravity gravity)
            {
                var transform = TransformOf(gravity.Object);
                var axis = Convert(gravity.Axis);
                if (!gravity.WorldAligned) axis = transform.Basis * axis;
                var axisDirection = gravity.ForceType == 1 ? default : axis.Normalized();
                var strength = _gravityStrengths[gravity.Name];
                if (gravity.ForceType != 1 && gravity.Decay == 0 && gravity.Turbulence == 0)
                {
                    // The source transform and force stay fixed for this
                    // modifier pass. Preserve the original operation order
                    // while sharing the identical acceleration across particles.
                    var acceleration = axisDirection * strength;
                    var change = acceleration * (_units * delta);
                    for (var i = 0; i < ActiveCount; i++) _particles[i].Velocity += change;
                    continue;
                }
                for (var i = 0; i < ActiveCount; i++)
                {
                    var offset = gravity.ForceType == 1 || gravity.Decay != 0
                        ? transform.Origin - _particles[i].Position : default;
                    var direction = gravity.ForceType == 1 ? offset.Normalized() : axisDirection;
                    var decay = gravity.Decay == 0 ? 1 : MathF.Exp(-gravity.Decay * offset.Length() / _units);
                    var acceleration = direction * strength;
                    if (gravity.Turbulence > 0)
                    {
                        var position = _particles[i].Position / _units;
                        var time = (float)SimulatedSeconds;
                        var noise = new Vector3(_turbulence!.At(position.X + time, position.Y, position.Z),
                            _turbulence.At(position.Y + time, position.Z + 137, position.X),
                            _turbulence.At(position.Z + time, position.X + 271, position.Y));
                        acceleration += noise * (strength * gravity.Turbulence * gravity.TurbulenceScale);
                    }
                    _particles[i].Velocity += acceleration * (decay * _units * delta);
                }
            }
            else if (modifier is FalloutNifParticleWind wind)
            {
                var velocity = OpenNV.Runtime.World.Cells.RuntimeNativeWind.SampleFor(this) * (wind.Strength * _units);
                if (!_source.WorldSpace) velocity = _parentInverse.Basis * velocity;
                for (var i = 0; i < ActiveCount; i++) _particles[i].Velocity += velocity * delta;
            }
            else if (modifier is FalloutNifParticleBomb bomb)
            {
                var transform = TransformOf(bomb.Object);
                var axis = (transform.Basis * Convert(bomb.Axis)).Normalized();
                for (var i = 0; i < ActiveCount; i++)
                {
                    var offset = _particles[i].Position - transform.Origin;
                    var direction = bomb.Symmetry switch
                    {
                        1 => offset - axis * offset.Dot(axis),
                        2 => axis * offset.Dot(axis),
                        _ => offset,
                    };
                    var distance = direction.Length() / _units;
                    var decay = bomb.DecayType switch
                    {
                        1 => bomb.Decay == 0 ? 0 : Math.Max(0, 1 - distance / bomb.Decay),
                        2 => bomb.Decay == 0 ? 0 : MathF.Exp(-distance / bomb.Decay),
                        _ => 1,
                    };
                    _particles[i].Velocity += direction.Normalized() * (bomb.DeltaVelocity * decay * _units * delta);
                }
            }
            else if (modifier is FalloutNifParticleDrag drag)
            {
                var transform = TransformOf(drag.Object);
                var axis = (transform.Basis * Convert(drag.Axis)).Normalized();
                for (var i = 0; i < ActiveCount; i++)
                {
                    var distance = _particles[i].Position.DistanceTo(transform.Origin) / _units;
                    var weight = distance <= drag.Range ? 1 : drag.Falloff == 0 ? 0 : Math.Clamp(1 - (distance - drag.Range) / drag.Falloff, 0, 1);
                    var reduction = Math.Clamp(drag.Percentage * weight * delta, 0, 1);
                    _particles[i].Velocity -= axis * (_particles[i].Velocity.Dot(axis) * reduction);
                }
            }
            else if (modifier.Block.TypeName == "NiPSysPositionModifier")
            {
                for (var i = 0; i < ActiveCount; i++)
                {
                    _particles[i].Position += _particles[i].Velocity * _particles[i].MotionSeconds;
                    _particles[i].MotionSeconds = 0;
                    _particles[i].Angle += _particles[i].Spin * delta;
                }
            }
        }
    }

    private bool Emit(FalloutNifParticleModifier modifier)
    {
        FalloutNifParticleEmitter emitter;
        Transform3D transform;
        Vector3 point, direction;
        if (modifier is FalloutNifParticleVolumeEmitter volume)
        {
            emitter = volume.Emitter;
            transform = TransformOf(volume.Object);
            point = VolumePoint(volume) * _units;
            direction = Convert(Direction(emitter));
        }
        else if (modifier is FalloutNifParticleMeshEmitter mesh)
        {
            emitter = mesh.Emitter;
            var index = mesh.Meshes[_random.Next(mesh.Meshes.Length)];
            if (_particleMeshSources.TryGetValue(index, out var particleSource))
            {
                // Sparks off sparks: one of the source system's living particles is the starting point. With none alive there is nothing to leave from.
                var parents = (RuntimeNifParticleSystem)_nodes[index];
                if (parents.ActiveCount == 0) return false;
                ref var origin = ref parents._particles[_random.Next(parents.ActiveCount)];
                var frame = particleSource.WorldSpace ? Transform3D.Identity : parents.GlobalTransform;
                transform = _source.WorldSpace ? frame : GlobalTransform.AffineInverse() * frame;
                point = origin.Position;
                direction = mesh.VelocityType == 0 && origin.Velocity.LengthSquared() > 1e-12f ? origin.Velocity.Normalized() :
                    mesh.VelocityType == 2 ? Convert(mesh.Axis) : RandomDirection();
                goto Born;
            }
            transform = TransformOf(index);
            var geometry = _meshes[index];
            var vertex = _random.Next(geometry.Vertices.Length);
            point = Convert(geometry.Vertices[vertex]);
            direction = mesh.VelocityType == 0 ? Convert(geometry.Normals[vertex]) :
                mesh.VelocityType == 2 ? Convert(mesh.Axis) : RandomDirection();
            if (mesh.EmissionType is 1 or 2 or 4)
            {
                // The middle of a face, the middle of an edge, or anywhere along an edge.
                var face = geometry.Triangles[_random.Next(geometry.Triangles.Length)];
                int[] corners = [face.A, face.B, face.C];
                var edge = _random.Next(3);
                var along = mesh.EmissionType == 2 ? .5f : (float)_random.NextDouble();
                Vector3 On(FalloutNifVector3[] values) => mesh.EmissionType == 1
                    ? (Convert(values[corners[0]]) + Convert(values[corners[1]]) + Convert(values[corners[2]])) / 3
                    : Convert(values[corners[edge]]).Lerp(Convert(values[corners[(edge + 1) % 3]]), along);
                point = On(geometry.Vertices);
                if (mesh.VelocityType == 0) direction = On(geometry.Normals);
            }
            if (mesh.EmissionType == 3)
            {
                var triangle = geometry.Triangles[_random.Next(geometry.Triangles.Length)];
                var a = (float)_random.NextDouble();
                var b = (float)_random.NextDouble();
                if (a + b > 1)
                {
                    a = 1 - a;
                    b = 1 - b;
                }
                point = Convert(geometry.Vertices[triangle.A]) * a + Convert(geometry.Vertices[triangle.B]) * b +
                    Convert(geometry.Vertices[triangle.C]) * (1 - a - b);
                if (mesh.VelocityType == 0)
                    direction = Convert(geometry.Normals[triangle.A]) * a + Convert(geometry.Normals[triangle.B]) * b +
                        Convert(geometry.Normals[triangle.C]) * (1 - a - b);
            }
            point *= _units;
        }
        else throw new InvalidOperationException("Particle source is not an emitter.");
    Born:
        var particle = new Particle
        {
            Position = transform * point,
            Velocity = (transform.Basis * direction).Normalized() * (Vary(_speeds[modifier.Name], emitter.SpeedVariation) * _units),
            Life = Math.Max(float.Epsilon, Vary(_lifespans[emitter.Name], emitter.LifeVariation)),
            Radius = Math.Max(0, Vary(_initialRadii[emitter.Name], emitter.RadiusVariation)) * _units * transform.Basis.Scale.Abs().X,
            InitialColor = ToColor(emitter.Color),
            SourceBirth = emitter.Block.Index,
            Texture = _data.Subtextures.Length == 0 ? 0 : _random.Next(_data.Subtextures.Length),
        };
        if (_source.WorldSpace && _parentSeconds > 0 && _parentVelocity is { } inherit && _active[inherit.Name])
            particle.Velocity += (particle.Position - _previousParent * (_parentInverse * particle.Position)) * (inherit.Damping / _parentSeconds);
        foreach (var rotation in _modifiers.OfType<FalloutNifParticleRotation>().Where(value => _active[value.Name]))
        {
            particle.Angle = rotation.Angle + rotation.AngleVariation * Centered() * 2;
            particle.Spin = rotation.Speed + rotation.SpeedVariation * Centered() * 2;
            if (rotation.RandomSign && _random.Next(2) == 0) particle.Spin = -particle.Spin;
        }
        AppendParticle(particle, false, modifier.Block.Index, "emitter");
        return true;
    }

    private FalloutNifVector3 Direction(FalloutNifParticleEmitter emitter)
    {
        var declination = Vary(emitter.Declination, emitter.DeclinationVariation);
        var angle = Vary(emitter.PlanarAngle, emitter.PlanarVariation);
        return new(MathF.Sin(declination) * MathF.Cos(angle), MathF.Sin(declination) * MathF.Sin(angle), MathF.Cos(declination));
    }

    private Vector3 VolumePoint(FalloutNifParticleVolumeEmitter volume)
    {
        if (volume is FalloutNifParticleBoxEmitter box)
            return Convert(new(box.Dimensions.X * Centered(), box.Dimensions.Y * Centered(), box.Dimensions.Z * Centered()));
        if (volume is FalloutNifParticleSphereEmitter sphere)
            return RandomDirection() * (MathF.Cbrt(_random.NextSingle()) * sphere.SphereRadius);
        if (volume is FalloutNifParticleCylinderEmitter cylinder)
        {
            var angle = _random.NextSingle() * MathF.Tau;
            var radius = MathF.Sqrt(_random.NextSingle()) * cylinder.CylinderRadius;
            return Convert(new(radius * MathF.Cos(angle), radius * MathF.Sin(angle), Centered() * cylinder.Height));
        }
        throw new NotSupportedException("Particle volume has no source sampler.");
    }

    private Transform3D TransformOf(int index)
    {
        var cacheable = _advancing && LifecycleEvent is null;
        if (cacheable && _stepTransforms.TryGetValue(index, out var retained)) return retained;
        if (!_sources.TryGetValue(index, out var binding)) _sources.Add(index, binding = new(_nodes[index]));
        var source = binding.Refresh();
        var transform = _source.WorldSpace ? source.GlobalTransform :
            GlobalTransform.AffineInverse() * source.GlobalTransform;
        if (cacheable) _stepTransforms.Add(index, transform);
        return transform;
    }
    private float Centered() => (float)_random.NextDouble() - .5f;
    private float Vary(float value, float variation) => value + variation * Centered();
    private Vector3 RandomDirection()
    {
        var z = Centered() * 2;
        var angle = (float)_random.NextDouble() * MathF.Tau;
        var radius = MathF.Sqrt(1 - z * z);
        return new(radius * MathF.Cos(angle), z, radius * MathF.Sin(angle));
    }

    internal void Publish()
    {
        RequireConfigured();
        if (_advancing) throw new InvalidOperationException("Particle publication cannot reenter an advancing lifetime.");
        if (_visibleCount != ActiveCount)
        {
            _draw.VisibleInstanceCount = ActiveCount;
            _visibleCount = ActiveCount;
        }
        if (ActiveCount == 0) return;
        var sortStarted = Stopwatch.GetTimestamp();
        var camera = GetViewport().GetCamera3D();
        var basis = camera?.GlobalBasis.Orthonormalized() ?? Basis.Identity;
        if (!_source.WorldSpace) basis = GlobalBasis.Inverse() * basis;
        // Alpha quads are sorted within this system; authored material depth
        // and blend state still determine their relationship to the world.
        if (camera is not null)
        {
            var origin = _source.WorldSpace ? camera.GlobalPosition : ToLocal(camera.GlobalPosition);
            // Rendering never reorders simulation storage or its identity map.
            // Compute each key once and sort reusable distance/index values.
            for (var index = 0; index < ActiveCount; index++)
            {
                _drawOrder[index] = new(_particles[index].Position.DistanceSquaredTo(origin), index);
            }
            if (_data.Strip is not null)
                // A ribbon runs through its particles in the order they were born, not by distance.
                for (var index = 0; index < ActiveCount; index++) _drawOrder[index] = new(_particles[index].Identity - _nextParticleIdentity, index);
            Array.Sort(_drawOrder, 0, ActiveCount);
        }
        var packStarted = Stopwatch.GetTimestamp();
        var minimum = new Vector3(float.PositiveInfinity, float.PositiveInfinity, float.PositiveInfinity);
        var maximum = -minimum;
        // Controller activity is stable during this synchronous publication.
        // Resolve only draw modifiers once, retaining their source order.
        var drawModifierCount = 0;
        foreach (var modifier in _drawModifiers)
            if (_active[modifier.Name]) _activeDrawModifiers[drawModifierCount++] = modifier;
        for (var i = 0; i < ActiveCount; i++)
        {
            ref var particle = ref _particles[camera is null ? i : _drawOrder[i].Index];
            var radius = particle.Radius;
            var color = particle.InitialColor;
            for (var modifierIndex = 0; modifierIndex < drawModifierCount; modifierIndex++)
            {
                var modifier = _activeDrawModifiers[modifierIndex];
                if (modifier is FalloutNifParticleGrowFade grow)
                {
                    radius *= GrowFadeScale(grow, particle.Age, particle.Life, particle.Generation);
                }
                else if (modifier is FalloutNifParticleColor colors) color = ParticleColor(colors, particle.Age / particle.Life);
                else if (modifier is FalloutNifParticleColorKeys keys)
                    color = ToColor(_keyColors[keys.Block.Index].Sample(particle.Age / particle.Life));
            }
            var (sin, cos) = particle.DrawAngle.Get(particle.Angle);
            var transform = NativeParticleDrawBuffer.Billboard(basis, sin, cos, radius, particle.Position);
            var ribbon = _data.Strip;
            if (ribbon is not null && camera is not null)
            {
                if (i + 1 < ActiveCount)
                {
                    var next = _particles[_drawOrder[i + 1].Index].Position;
                    var run = next - particle.Position;
                    var middle = (next + particle.Position) * .5f;
                    var across = run.Cross(camera.GlobalPosition - (_source.WorldSpace ? middle : ToGlobal(middle)));
                    transform = across.LengthSquared() < 1e-12f ? new(Basis.FromScale(Vector3.Zero), middle)
                        : new(new Basis(run * .5f, across.Normalized() * radius, run.Cross(across).Normalized() * radius), middle);
                }
                else transform = new(Basis.FromScale(Vector3.Zero), particle.Position);
            }
            var extent = transform.Basis.X.Abs() + transform.Basis.Y.Abs();
            minimum = minimum.Min(particle.Position - extent);
            maximum = maximum.Max(particle.Position + extent);
            var uv = _data.Subtextures.Length == 0 ? new FalloutNifVector4(0, 1, 0, 1) : _data.Subtextures[particle.Texture];
            if (ribbon is not null && ActiveCount > 1)
                uv = new((float)i / (ActiveCount - 1), Math.Min(1, (i + 1f) / (ActiveCount - 1)), uv.Z, uv.W);
            NativeParticleDrawBuffer.Write(_drawBuffer.AsSpan(i * NativeParticleDrawBuffer.Stride), transform, color, ToColor(uv));
        }
        var bounds = new Aabb(minimum, maximum - minimum);
        if (!_publishedBounds.Encloses(bounds) || SimulatedSeconds >= _nextBoundsRefresh)
        {
            // Conservative slack avoids a renderer bounds update for every
            // moving quad. Escaping particles expand it immediately; periodic
            // refits keep dead particles from leaving an ever-growing box.
            _publishedBounds = bounds.Grow(Math.Max(_units, bounds.Size.Length() * .125f));
            _draw.CustomAabb = _publishedBounds;
            _nextBoundsRefresh = SimulatedSeconds + 1;
            BoundsPublications++;
        }
        var uploadStarted = Stopwatch.GetTimestamp();
        _draw.Buffer = _drawBuffer;
        _sortTicks += packStarted - sortStarted;
        _packTicks += uploadStarted - packStarted;
        _uploadTicks += Stopwatch.GetTimestamp() - uploadStarted;
        ++_publicationCalls;
        _publishedParticles += ActiveCount;
        _uploadedFloats += _drawBuffer.Length;
    }

    internal static Color ParticleColor(FalloutNifParticleColor source, float fraction)
    {
        var first = ToColor(source.First);
        var second = ToColor(source.Second);
        var third = ToColor(source.Third);
        var color = fraction < source.FirstEnd ? first : fraction < source.FirstStart ?
            first.Lerp(second, (fraction - source.FirstEnd) / (source.FirstStart - source.FirstEnd)) :
            fraction <= source.SecondEnd || source.SecondStart == 0 ? second : fraction < source.SecondStart ?
            second.Lerp(third, (fraction - source.SecondEnd) / (source.SecondStart - source.SecondEnd)) : third;
        color.A = fraction < source.FadeIn ? Mathf.Lerp(first.A, second.A, fraction / source.FadeIn) :
            fraction > source.FadeOut ? Mathf.Lerp(second.A, third.A, (fraction - source.FadeOut) / (1 - source.FadeOut)) : second.A;
        return color;
    }

    internal static float GrowFadeScale(FalloutNifParticleGrowFade source, float age, float life, ushort generation = 0)
    {
        // Base Scale is the endpoint of the growth/shrink envelope, not a
        // multiplier on the entire particle. Overlapping envelopes use their
        // minimum. A zero endpoint therefore still permits full-sized blood,
        // smoke and other particles during their authored lifetime.
        var grow = source.GrowGeneration == generation && source.Grow > 0 ? Math.Min(1, age / source.Grow) : 1;
        var fade = source.FadeGeneration == generation && source.Fade > 0 ? Math.Min(1, (life - age) / source.Fade) : 1;
        var range = 1 - source.Scale;
        return Math.Max(.0001f, (float)((double)Math.Min(grow, fade) * range + source.Scale));
    }

    private static Vector3 Convert(FalloutNifVector3 value) => GamebryoCoordinate.ConvertVector(new Vector3(value.X, value.Y, value.Z));
    private static Color ToColor(FalloutNifVector4 value) => new(value.X, value.Y, value.Z, value.W);
}
