using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

public partial class NativeNifInstanceAudit
{
    private static void ExerciseParticleBuffer()
    {
        ExerciseParticleDrawOrdering();
        var cache = new NativeParticleAngleCache();
        float[] angles = [0f, 0f, -0f, -0f, 1f, 1f, -2f, float.PositiveInfinity,
            float.NaN, BitConverter.Int32BitsToSingle(unchecked((int)0xffc00001)), 0f];
        foreach (var angle in angles)
        {
            var expectedAngle = MathF.SinCos(angle);
            var actualAngle = cache.Get(angle);
            if (BitConverter.SingleToInt32Bits(expectedAngle.Sin) != BitConverter.SingleToInt32Bits(actualAngle.Sin) ||
                BitConverter.SingleToInt32Bits(expectedAngle.Cos) != BitConverter.SingleToInt32Bits(actualAngle.Cos))
                throw new InvalidOperationException("Particle angle cache changed sine or cosine bits.");
        }
        var random = new Random(73);
        for (var index = 0; index < 1000; index++)
        {
            // Local-space systems can inherit a nonuniform parent basis.
            var camera = Basis.FromEuler(new((float)random.NextDouble() * 6,
                (float)random.NextDouble() * 6, (float)random.NextDouble() * 6))
                .Scaled(new((float)random.NextDouble() + .2f, (float)random.NextDouble() + .2f,
                    (float)random.NextDouble() + .2f));
            var angle = (float)random.NextDouble() * 80 - 40;
            var radius = (float)random.NextDouble() * 12;
            var position = new Vector3(-index, 2, 4);
            var expectedPose = new Transform3D(camera * new Basis(Vector3.Back, angle) *
                Basis.FromScale(Vector3.One * radius), position);
            var pose = NativeParticleDrawBuffer.Billboard(camera, angle, radius, position);
            var (sin, cos) = cache.Get(angle);
            var cachedPose = NativeParticleDrawBuffer.Billboard(camera, sin, cos, radius, position);
            if (cachedPose != pose || pose != expectedPose)
                throw new InvalidOperationException("Expanded billboard columns differ from the source matrix composition.");
        }
        using var quad = new QuadMesh();
        using var scalar = new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
            UseColors = true,
            UseCustomData = true,
            Mesh = quad,
            InstanceCount = 3
        };
        using var bulk = new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
            UseColors = true,
            UseCustomData = true,
            Mesh = quad,
            InstanceCount = 3
        };
        var buffer = new float[3 * NativeParticleDrawBuffer.Stride];
        for (var index = 0; index < 3; index++)
        {
            var transform = new Transform3D(new Basis(new Quaternion(Vector3.Up, index * .37f)) *
                Basis.FromScale(new Vector3(1 + index, .25f, 2)), new Vector3(-index, 2, 4));
            var color = new Color(.25f, .5f, 1, .75f);
            var atlas = new Color(.25f, .75f, 0, 1);
            scalar.SetInstanceTransform(index, transform);
            scalar.SetInstanceColor(index, color);
            scalar.SetInstanceCustomData(index, atlas);
            NativeParticleDrawBuffer.Write(buffer.AsSpan(index * NativeParticleDrawBuffer.Stride), transform, color, atlas);
        }
        bulk.Buffer = buffer;
        scalar.VisibleInstanceCount = bulk.VisibleInstanceCount = 1;
        var expected = System.Runtime.InteropServices.MemoryMarshal.AsBytes(scalar.Buffer.AsSpan());
        var observed = System.Runtime.InteropServices.MemoryMarshal.AsBytes(bulk.Buffer.AsSpan());
        if (bulk.InstanceCount != 3 || bulk.VisibleInstanceCount != 1 ||
            expected.Length != buffer.Length * sizeof(float) || !expected.SequenceEqual(observed))
            throw new InvalidOperationException("Batched particle bytes differ from Godot's scalar transform/color/atlas setters.");
        GD.Print("OPENNV_PARTICLE_BUFFER_PASS nativeScalarBytes=exact transforms=3 visible=1 capacityRetained=true billboardPoses=1000 nonuniformScale=true rotation=true colors=true atlas=true");
    }

    private static void ExerciseParticleDrawOrdering()
    {
        var random = new Random(917);
        foreach (var count in new[] { 0, 1, 2, 3, 15, 16, 17, 32, 65, 256, 1024 })
        {
            var distances = Enumerable.Range(0, count).Select(_ => (float)random.Next(-4, 17)).ToArray();
            float[] special = [float.NaN, float.PositiveInfinity, float.NegativeInfinity, 0f, -0f, float.Epsilon, float.MaxValue, float.NaN];
            special.AsSpan(0, Math.Min(count, special.Length)).CopyTo(distances);
            var expected = Enumerable.Range(0, count).ToArray();
            Array.Sort(expected, (a, b) =>
            {
                var distance = distances[b].CompareTo(distances[a]);
                return distance != 0 ? distance : a.CompareTo(b);
            });
            var observed = new NativeParticleDrawOrder[count + 3];
            Array.Fill(observed, new(float.PositiveInfinity, -1));
            for (var index = 0; index < count; ++index) observed[index] = new(distances[index], index);
            Array.Sort(observed, 0, count);
            if (!observed.Take(count).Select(key => key.Index).SequenceEqual(expected) || observed.Skip(count).Any(key => key.Index != -1))
                throw new InvalidDataException("Particle distance/index sort changed the reference order or touched unused capacity.");
        }
        var reuse = new NativeParticleDrawOrder[256];
        void SortAgain()
        {
            for (var index = 0; index < reuse.Length; ++index) reuse[index] = new((index * 17) % 43, index);
            Array.Sort(reuse);
        }
        for (var iteration = 0; iteration < 128; ++iteration) SortAgain();
        var before = GC.GetAllocatedBytesForCurrentThread();
        for (var iteration = 0; iteration < 128; ++iteration) SortAgain();
        var allocated = GC.GetAllocatedBytesForCurrentThread() - before;
        if (allocated != 0) throw new InvalidDataException($"Reusable particle draw sorting allocated {allocated} bytes.");
        GD.Print("OPENNV_PARTICLE_DRAW_ORDER_PASS referenceOrder=exact ties=true specialFloats=true capacityUntouched=true reusableSortAllocatedBytes=0 samples=128");
    }

    private async Task ExerciseParticles(string root, string model, bool checkBounds = false)
    {
        RuntimeLiveContentSource.Configure(root, RuntimeLiveContentSource.FalloutNewVegasGame);
        using var content = RuntimeLiveContentSource.Current!;
        if (!content.TryRead(model, null, out var bytes, out _)) throw new FileNotFoundException(model);
        var prototype = new RuntimeNativeNifPrototype(bytes, .0142875f);
        var first = prototype.InstantiatePlaced(new(Basis.Identity, new Vector3(4, 2, 7)));
        var second = prototype.InstantiatePlaced(new(Basis.Identity, new Vector3(-20, 3, 0)));
        Camera3D? camera = checkBounds ? new() { Current = true, Position = new(3, 7, 10) } : null;
        try
        {
            if (camera is not null) AddChild(camera);
            AddChild(first);
            AddChild(second);
            first.ProcessMode = ProcessModeEnum.Disabled;
            second.ProcessMode = ProcessModeEnum.Disabled;
            var particles = first.FindChildren("*", "", true, false).OfType<RuntimeNifParticleSystem>().ToArray();
            var clocks = first.FindChildren("*", "", true, false).OfType<RuntimeNifControllerPlayer>().ToArray();
            var draws = first.FindChildren("*", "", true, false).OfType<MultiMeshInstance3D>().ToArray();
            var checkedQuads = 0;
            if (particles.Length == 0 || clocks.Length == 0) throw new InvalidDataException("Owned particle graph did not create simulation and clock owners.");
            if (first.FindChildren("*", "", true, false).Any(node =>
                node.GetMeta("opennv_nif_source_name", "").AsString().StartsWith("EditorMarker", StringComparison.Ordinal)))
                throw new InvalidDataException("Inherited editor-marker policy left a helper subtree in a live effect.");
            for (var frame = 0; frame < 240; frame++)
            {
                foreach (var clock in clocks) clock.SeekSourceTime(frame / 60f);
                foreach (var particle in particles) particle.Advance(1f / 60);
                if (camera is not null)
                {
                    camera.Quaternion = Quaternion.FromEuler(new(frame * .013f, frame * .037f, frame * .021f));
                    foreach (var particle in particles)
                    {
                        var simulationOrder = particle.Positions;
                        particle.Publish();
                        if (!simulationOrder.SequenceEqual(particle.Positions))
                            throw new InvalidDataException("Camera publication reordered particle simulation storage.");
                    }
                    foreach (var draw in draws)
                    {
                        checkedQuads += CheckParticleBounds(draw.Multimesh);
                        var buffer = draw.Multimesh.Buffer;
                        var origin = draw.ToLocal(camera.GlobalPosition);
                        var previous = float.PositiveInfinity;
                        for (var index = 0; index < draw.Multimesh.VisibleInstanceCount; index++)
                        {
                            var row = index * NativeParticleDrawBuffer.Stride;
                            var position = new Vector3(buffer[row + 3], buffer[row + 7], buffer[row + 11]);
                            var distance = position.DistanceSquaredTo(origin);
                            if (distance > previous) throw new InvalidDataException("Particle draw order is not back-to-front.");
                            previous = distance;
                        }
                    }
                }
            }
            var before = particles.SelectMany(value => value.Positions).ToArray();
            foreach (var particle in particles) particle.Advance(.1f);
            foreach (var particle in particles) particle._Process(0);
            if (particles.Any(value => value.BirthCount == 0 || value.ActiveCount == 0) ||
                before.SequenceEqual(particles.SelectMany(value => value.Positions)) ||
                particles.SelectMany(value => value.Positions).Any(value => !value.IsFinite()) ||
                second.FindChildren("*", "", true, false).OfType<RuntimeNifParticleSystem>().Any(value => value.BirthCount != 0) ||
                prototype.Scene.Root.FindChildren("*", "", true, false).OfType<RuntimeNifParticleSystem>().Any(value => value.BirthCount != 0))
                throw new InvalidDataException("Particles did not emit/move independently with finite source state.");
            GD.Print($"OPENNV_PARTICLE_SIMULATION_PASS model={model} systems={particles.Length} births={particles.Sum(value => value.BirthCount)} alive={particles.Sum(value => value.ActiveCount)} instanceIsolation=true finiteMotion=true pixels=unverified");
            if (checkBounds)
            {
                if (checkedQuads == 0 || particles.Sum(particle => particle.BoundsPublications) >= 240 * particles.Length)
                    throw new InvalidDataException("Particle bounds were not exercised or still republish every frame.");
                GD.Print($"OPENNV_PARTICLE_BOUNDS_PASS quads={checkedQuads} boundsPublications={particles.Sum(particle => particle.BoundsPublications)} sourceFrames=240 cameraAxes=3 conservative=true");
            }
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        finally
        {
            camera?.Free();
            first.Free();
            second.Free();
            prototype.Scene.Root.Free();
        }
    }

    private static int CheckParticleBounds(MultiMesh draw)
    {
        var count = draw.VisibleInstanceCount;
        if (count == 0) return 0;
        var buffer = draw.Buffer;
        if (buffer.Length != draw.InstanceCount * NativeParticleDrawBuffer.Stride)
            throw new InvalidDataException("Particle bounds validation requires native renderer buffer readback.");
        var bounds = draw.CustomAabb;
        for (var index = 0; index < count; index++)
        {
            var row = buffer.AsSpan(index * NativeParticleDrawBuffer.Stride);
            var position = new Vector3(row[3], row[7], row[11]);
            var extent = new Vector3(MathF.Abs(row[0]) + MathF.Abs(row[1]),
                MathF.Abs(row[4]) + MathF.Abs(row[5]), MathF.Abs(row[8]) + MathF.Abs(row[9]));
            if (!bounds.HasPoint(position - extent) || !bounds.HasPoint(position + extent))
                throw new InvalidDataException("Culling bounds clipped a live source particle quad.");
        }
        return count;
    }
}
