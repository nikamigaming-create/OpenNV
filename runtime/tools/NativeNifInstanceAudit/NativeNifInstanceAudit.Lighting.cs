using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering;

public partial class NativeNifInstanceAudit
{
    private void ExerciseControlledLights(string root, string campaign, string cellId, string[] references)
    {
        if (references.Length == 0) throw new ArgumentException("Select one or more placed light references.");
        const float units = .0142875f;
        using var content = RuntimeLiveContentSource.Open(root, campaign,
            activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(root), includeImplicitPlugins: false);
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var cell = FalloutCellSceneReader.Read(records, records.RuntimeFormKey(Convert.ToUInt32(cellId, 16)));
        foreach (var referenceId in references)
        {
            var key = records.RuntimeFormKey(Convert.ToUInt32(referenceId, 16));
            var reference = cell.References.Single(row => row.FormKey == key);
            var basis = cell.BaseObjects[reference.Base];
            if (basis.Light is null || basis.ModelPath is not { } model ||
                !content.TryRead(model, null, out var bytes, out _))
                throw new InvalidDataException($"Placed light {key} has no mounted model.");
            var nif = FalloutNifFile.Read(bytes);
            var prototype = new RuntimeNativeNifPrototype(nif, units, contentSource: content);
            Node3D? instance = null;
            try
            {
                instance = prototype.InstantiatePlaced(Transform3D.Identity, autoStartManagedLoops: false);
                instance.SetMeta("opennv_reference_form_key", key.ToString());
                instance.SetMeta("opennv_source_model", model);
                instance.SetMeta("opennv_source_form", basis.FormKey.ToString());
                AddChild(instance);
                var attachment = RuntimeNativePlacedLightBuilder.ModelAttachment(instance);
                if (attachment is not NativeNifLightSocket { HasChannel: true })
                    throw new InvalidDataException($"Light {key} did not bind its controlled point.");
                var light = RuntimeNativePlacedLightBuilder.Build(reference, basis, Transform3D.Identity, units, 1, 0,
                    records, sourceModel: instance);
                attachment.AddChild(light);
                var player = instance.FindChildren("*", "", true, false).OfType<RuntimeNifControllerPlayer>().Single();
                var samples = 0;
                var colours = new HashSet<Color>();
                var range = light.OmniRange;
                foreach (var sequence in nif.Blocks.Where(block => block.TypeName == "NiControllerSequence")
                    .Select(block => nif.ReadControllerSequence(block.Index)))
                {
                    foreach (var channel in sequence.ControlledBlocks.Where(link => link.ControllerType == "NiLightColorController"))
                    {
                        player.RequestSourceSequence(sequence.Name, 1);
                        var keys = (FalloutNifPositionData)nif.ReadObject(((FalloutNifPoint3Interpolator)nif.ReadObject(channel.Interpolator)).Data);
                        foreach (var sample in keys.Keys.Where(frame => frame.Time >= sequence.StartTime &&
                            (frame.Time < sequence.StopTime || sequence.CycleType == 2 && frame.Time == sequence.StopTime)))
                        {
                            player.SeekSourceTime(sample.Time);
                            var rgb = sample.Value;
                            var expected = RetailLighting.GodotLightColor(new(Math.Max(0, rgb.X), Math.Max(0, rgb.Y), Math.Max(0, rgb.Z)));
                            if (!light.LightColor.IsEqualApprox(expected) || light.OmniRange != range)
                                throw new InvalidDataException($"Placed light {key} diverged at {sequence.Name} {sample.Time}: {light.LightColor} vs {expected}.");
                            samples++;
                            colours.Add(light.LightColor);
                        }
                    }
                }
                if (colours.Count < 2) throw new InvalidDataException("The selected light did not exercise varying colour.");
                GD.Print($"OPENNV_OWNED_LIGHT_CHANNEL_PASS ref={key} samples={samples} colours={colours.Count} range={range} pixels=unverified");
            }
            finally
            {
                instance?.Free();
                prototype.Scene.Root.Free();
            }
        }
    }

    private static void ExercisePlacedLights()
    {
        var baseKey = new FalloutFormKey("Synthetic.esm", 0x801);
        var source = new FalloutBaseObjectDefinition(baseKey, "LIGH", "SyntheticLight", null,
            new FalloutLightDefinition(-1, 200, [80, 120, 160], 0, 0, 1, 90, 0, 0, 1.5f));
        var reference = new FalloutPlacedReference(new("Synthetic.esm", 0x802), "SyntheticReference",
            new("Synthetic.esm", 0x800), baseKey, 0, [256, 128, -64], [0, 0, 0], 1, null, null, null, false);
        var placement = new Transform3D(new Basis(Vector3.Up, 0.37f), new Vector3(4, 2, -1));
        foreach (var (adjustment, expected) in new (float? Adjustment, float Meters)[]
        {
            (null, 3.125f), (-40, 2.5f), (40, 3.75f),
        })
        {
            var light = RuntimeNativePlacedLightBuilder.Build(reference with { RadiusAdjustmentGameUnits = adjustment },
                source, placement, 1f / 64, 1, 0);
            try
            {
                if (light.OmniRange != expected || light.Transform != placement || light.LightEnergy != 1.5f ||
                    light.OmniAttenuation != 0)
                    throw new InvalidOperationException("Source light radius adjustment, units or native light binding changed.");
                // The shader's influence boundary must stay at the authored
                // world distance, independent of colour and reference rotation.
                var boundary = placement * (Vector3.Right * expected);
                if (MathF.Abs(boundary.DistanceTo(light.Position) - light.OmniRange) > 0.000001f)
                    throw new InvalidOperationException("Point light reach differs from its authored world boundary.");
            }
            finally { light.Free(); }
        }
        var fixture = placement.ScaledLocal(Vector3.One * 1.04f);
        var scaled = RuntimeNativePlacedLightBuilder.Build(reference with { Scale = 1.04f },
            source, fixture, 1f / 64, 1, 0);
        try
        {
            if (!scaled.IsScaleDisabled() || scaled.Position != placement.Origin ||
                scaled.OmniRange != 3.125f || scaled.LightEnergy != 1.5f)
                throw new InvalidOperationException("A scaled lamp changed its emitter's position, reach or intensity.");
        }
        finally { scaled.Free(); }
        ExercisePlacedLightModelAttachment(source, reference);
        ExerciseLightFlicker(source, reference);
        ExerciseLightPulse(source, reference);
        ExercisePointLightList();
        ExerciseIsolatedModelLifetime();
        GD.Print("OPENNV_PLACED_LIGHT_BINDING_PASS signedAdjustment=true sourceReach=true units=true pixels=unverified");
    }

    private static void ExerciseIsolatedModelLifetime()
    {
        var tree = Engine.GetMainLoop() as SceneTree ?? throw new InvalidOperationException("Lighting audit requires its real SceneTree.");
        var view = new SubViewport { OwnWorld3D = true };
        using var environment = new Godot.Environment();
        tree.Root.AddChild(view);
        try
        {
            var camera = new Camera3D();
            view.AddChild(camera);
            camera.GetWorld3D().Environment = environment;
            Node3D? model = new Node3D();
            view.AddChild(model);
            model.AddChild(new MeshInstance3D { Mesh = new BoxMesh() });
            var bridge = new NativeIsolatedViewLighting();
            bridge.Configure(camera, camera, () => model, 1, 1);
            view.AddChild(bridge);
            bridge._Process(0);
            // Free the actually bound model without an intervening lighting tick.
            var retired = model;
            model = null;
            retired.Free();
            view.AddChild(new MeshInstance3D { Mesh = new BoxMesh() });
            // Also cover a hidden/absent model observed before its later free.
            model = new Node3D();
            view.AddChild(model);
            model.AddChild(new MeshInstance3D { Mesh = new BoxMesh() });
            bridge._Process(0);
            retired = model;
            model = null;
            bridge._Process(0);
            retired.Free();
            view.AddChild(new MeshInstance3D { Mesh = new BoxMesh() });
            model = new Node3D();
            view.AddChild(model);
            model.AddChild(new MeshInstance3D { Mesh = new BoxMesh() });
            bridge._Process(0);
            if (bridge.HasMeta("opennv_isolated_lighting_error"))
                throw new InvalidOperationException("Isolated lighting failed to bind the actual replacement model.");
            view.RemoveChild(bridge);
            bridge.Free();
            retired = model;
            model = null;
            retired.Free();
            view.AddChild(new MeshInstance3D { Mesh = new BoxMesh() });
            GD.Print("OPENNV_ISOLATED_MODEL_LIFETIME_PASS retiredModel=true nullModel=true replacement=true ownerUnsubscribed=true pixels=unverified");
        }
        finally { view.Free(); }
    }

    private static void ExercisePointLightList()
    {
        using var shader = new Shader
        {
            Code = "shader_type spatial; render_mode unshaded;\n" + NativeNifPointLighting.ShaderSource +
                "\nvoid fragment() { ALBEDO = owned_point_irradiance(VERTEX, NORMAL, VIEW, false); }"
        };
        using var material = new ShaderMaterial { Shader = shader };
        var lights = Enumerable.Range(0, 9).Select(index =>
            new NativeNifPointLight(new(index, 2, 3), new(.25f, .5f, .75f), index + 1)).ToArray();
        var list = new NativeNifLightList();
        if (!list.Write(lights, [new(Vector3.Up, Vector3.One)]) || list.Write(lights, [new(Vector3.Up, Vector3.One)]))
            throw new InvalidOperationException("Materials are bound anew for every frame, or not for another number of lights.");
        NativeNifPointLighting.Bind(material, list, .02f, storeEncoded: true, isolatedWorld: true);
        using (var pixels = ((ImageTexture)material.GetShaderParameter("owned_lights").AsGodotObject()).GetImage())
        {
            if (material.GetShaderParameter("owned_point_count").AsInt32() != lights.Length ||
                pixels.GetWidth() != 2 || pixels.GetHeight() != lights.Length + 1 ||
                pixels.GetPixel(0, 8) != new Color(8, 2, 3, 9) ||
                pixels.GetPixel(1, 8) != new Color(.25f, .5f, .75f, 0) ||
                pixels.GetPixel(0, 9) != new Color(0, 1, 0, 0) ||
                material.GetShaderParameter("owned_directional_count").AsInt32() != 1 ||
                !material.GetShaderParameter("owned_isolated_world").AsBool())
                throw new InvalidOperationException("The lights of an isolated view are not what its materials read.");
        }
        NativeNifPointLighting.Bind(material, [], 1);
        if (material.GetShaderParameter("owned_point_count").AsInt32() != 0 ||
            material.GetShaderParameter("owned_directional_count").AsInt32() != 0 ||
            material.GetShaderParameter("owned_isolated_world").AsBool() ||
            material.GetShaderParameter("owned_lights").AsGodotObject() is not null)
            throw new InvalidOperationException("Rebinding without lights retained stale ones or view state.");
        GD.Print("OPENNV_POINT_LIGHT_LIST_PASS sourceCount=9 payload=true rebind=true pixels=unverified");
    }

    private static void ExerciseLightFlicker(FalloutBaseObjectDefinition source, FalloutPlacedReference reference)
    {
        foreach (var flags in new uint[] { 8, 0x40, 0x48 })
        {
            var resolved = FalloutPlacedLightResolver.Resolve(reference, source with { Light = source.Light! with { Flags = flags } });
            if (resolved.AnimationFlags != flags) throw new InvalidOperationException("Source point-light flags were lost.");
        }
        var draws = 0;
        uint Draw()
        {
            draws++;
            return 0;
        }
        var ordinary = new FalloutLightFlicker(8, 8, Draw);
        if (ordinary.PhaseX != 0 || ordinary.PhaseY != 1 || ordinary.PhaseZ != 0)
            throw new InvalidOperationException("New point-light phases differ from the source constructor.");
        var initial = ordinary.Advance(0);
        if (draws != 3 || initial.Intensity < .6f || initial.Intensity > 1 || initial.X == 0)
            throw new InvalidOperationException("Flicker lost zero-delta draws, positional offset or source dimmer bounds.");
        if (MathF.Abs(initial.X - .14566986f) > .000002f || MathF.Abs(initial.Y + .31790447f) > .000002f ||
            MathF.Abs(initial.Z + .40090057f) > .000002f || MathF.Abs(initial.Intensity - .8942034f) > .000002f)
            throw new InvalidOperationException("Initial source flicker vector/dimmer changed.");
        var fast = new FalloutLightFlicker(8, 8, static () => 0);
        var slow = new FalloutLightFlicker(0x40, 8, static () => 0);
        if (fast.Advance(.125) != slow.Advance(.25))
            throw new InvalidOperationException("Slow source flicker no longer halves its frame delta.");
        var noMovement = new FalloutLightFlicker(8, 0, static () => uint.MaxValue);
        var sample = noMovement.Advance(.125);
        if (sample.X != 0 || sample.Y != 0 || sample.Z != 0 || sample.Intensity < .6f || sample.Intensity > 1)
            throw new InvalidOperationException("Zero movement changed source dimmer modulation.");
        fast.Advance(20);
        if (fast.PhaseX <= MathF.Tau)
            throw new InvalidOperationException("Large source phase was reduced by modulo instead of one strict wrap.");
        GD.Print("OPENNV_LIGHT_FLICKER_CONTRACT_PASS sourceFlags=true phases=true slow=true draws=true geometry=unmodified pixels=unverified");
    }
}
