using System.Text;
using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Ui;

public partial class NativeNifInstanceAudit
{
    private static void ExerciseRenderedMenuMaterialOutput()
    {
        using var crtShader = new Shader { Code = NativePipBoyScreenEffect.ShaderSource };
        if (!crtShader.GetShaderUniformList().Any(row => row.AsGodotDictionary()["name"].AsString() == "source_scanlines"))
            throw new InvalidDataException("Pip-Boy interface shader has no compiled owned scanline input.");
        var menu = new Node3D();
        var world = new Node3D();
        string[] environmentNames = ["opennv_exterior_ambient", "opennv_exterior_fog_color", "opennv_exterior_fog_range"];
        var priorEnvironment = environmentNames.Select(name => RenderingServer.GlobalShaderParameterGet(name)).ToArray();
        try
        {
            var menuMaterials = new List<ShaderMaterial>();
            var worldMaterials = new List<ShaderMaterial>();
            foreach (var bytes in new[] { SurfaceFixture(0x80000100), NoLightingTextureFixture(3) })
            {
                foreach (var (owner, materials) in new[] { (menu, menuMaterials), (world, worldMaterials) })
                {
                    var built = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(bytes), 1);
                    owner.AddChild(built.Root);
                    var mesh = built.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Single();
                    materials.Add((ShaderMaterial)mesh.GetActiveMaterial(0));
                }
            }
            var litColor = menuMaterials[0].GetShaderParameter("base_factor").AsVector4();
            var effectColor = menuMaterials[1].GetShaderParameter("source_color_multiplier").AsVector4();
            NativeNifMaterialEnvironment.PublishExterior(new(.4f, .3f, .2f), new(.8f, .7f, .6f), new(10, 100, 1), .0142875f);
            NativeOwnedRenderedDevice.BindMenuEnvironment(menu, 1);
            NativeOwnedRenderedDevice.BindMenuMaterials(menu, [new(Vector3.One, Vector3.One, 100)], 1);
            foreach (var owner in new[] { menu, world })
                foreach (var mesh in owner.FindChildren("*", "", true, false).OfType<MeshInstance3D>())
                {
                    var shared = mesh.GetInstanceShaderParameter("source_exterior_environment");
                    var usesWorld = shared.VariantType == Variant.Type.Nil || shared.AsBool();
                    if (usesWorld != (owner == world) ||
                        (owner == menu && (mesh.GetInstanceShaderParameter("source_ambient").AsVector3() != Vector3.Zero ||
                            mesh.GetInstanceShaderParameter("source_fog_range").AsVector3() != Vector3.Zero ||
                            mesh.GetInstanceShaderParameter("source_fog_game_units_per_meter").AsSingle() != 1)))
                        throw new InvalidDataException("Rendered menu inherited world ambient/fog or changed independent world environment ownership.");
                }
            var configuredAmbient = new Vector3(.2f, .1f, .05f);
            var configuredMesh = menu.FindChildren("*", "", true, false).OfType<MeshInstance3D>().First();
            NativeNifMaterialEnvironment.Bind(configuredMesh, configuredAmbient, Vector3.Zero, Vector3.Zero, 1);
            NativeOwnedRenderedDevice.BindMenuMaterials(menu, [], 1);
            if (configuredMesh.GetInstanceShaderParameter("source_ambient").AsVector3() != configuredAmbient)
                throw new InvalidDataException("Repeated menu light binding overwrote its separately configured ambient environment.");
            if (!menuMaterials[0].GetShaderParameter("owned_store_encoded").AsBool() ||
                !menuMaterials[1].GetShaderParameter("source_store_encoded").AsBool() ||
                worldMaterials[0].GetShaderParameter("owned_store_encoded").AsBool() ||
                worldMaterials[1].GetShaderParameter("source_store_encoded").AsBool() ||
                menuMaterials[0].GetShaderParameter("base_factor").AsVector4() != litColor ||
                menuMaterials[1].GetShaderParameter("source_color_multiplier").AsVector4() != effectColor ||
                menuMaterials.Zip(worldMaterials).Any(pair => pair.First.GetInstanceId() == pair.Second.GetInstanceId()))
                throw new InvalidDataException("Rendered menu output lost a NIF shader owner, source color or independent world material.");
            GD.Print("OPENNV_RENDERED_MENU_MATERIAL_PASS lit=true effect=true localNoFog=true sourceColorsRetained=true worldMaterialsIndependent=true retailPixels=unverified");
        }
        finally
        {
            for (var index = 0; index < environmentNames.Length; index++)
                RenderingServer.GlobalShaderParameterSet(environmentNames[index], priorEnvironment[index]);
            menu.Free();
            world.Free();
        }
    }

    private static void ExerciseLightingShaderCache()
    {
        var scenes = new List<RuntimeNativeNifScene>();
        try
        {
            Shader Read(byte threshold)
            {
                var scene = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(SurfaceFixture(0x84000100, alphaThreshold: threshold)), .02f);
                scenes.Add(scene);
                var mesh = scene.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Single();
                return (mesh.Mesh.SurfaceGetMaterial(0) as ShaderMaterial)?.Shader ??
                    throw new InvalidDataException("Lighting fixture has no shader material.");
            }
            var first = Read(128);
            var repeat = Read(128);
            var different = Read(64);
            if (!ReferenceEquals(first, repeat) || first.Code == different.Code)
                throw new InvalidDataException("Lighting shader cache lost reuse or aliased distinct source alpha thresholds.");
            GD.Print("OPENNV_LIGHTING_SHADER_CACHE_PASS sameStateReuse=true alphaThresholdDistinct=true pixels=unverified");
        }
        finally
        {
            foreach (var scene in scenes) scene.Root.Free();
        }
    }

    private static void ExerciseAuthoredDecalSurfaces()
    {
        foreach (var decal in new[] { 1U << 26, 1U << 27, (1U << 26) | (1U << 27) })
        {
            var flags = 0x80000100 | decal;
            var scene = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(SurfaceFixture(flags)), .02f);
            try
            {
                var mesh = scene.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Single();
                if (scene.Surfaces != 1 || scene.Vertices != 3 || mesh.Mesh.SurfaceGetMaterial(0) is not ShaderMaterial material ||
                    material.GetMeta("opennv_nif_shader_flags").AsUInt32() != flags ||
                    material.GetMeta("opennv_nif_alpha_flags").AsUInt32() != 4845 ||
                    material.GetShaderParameter("decal_nearness").VariantType != Variant.Type.Float || material.NextPass is not null ||
                    !material.Shader.Code.Contains("depth_draw_always", StringComparison.Ordinal) ||
                    material.Shader.Code.Contains("depth_test_disabled", StringComparison.Ordinal))
                    throw new InvalidDataException("Authored decal lost geometry, alpha, depth or single-pass ownership.");
            }
            finally { scene.Root.Free(); }
        }
        try
        {
            var scene = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(SurfaceFixture(0x90000100)), .02f);
            scene.Root.Free();
            throw new InvalidOperationException("Parallax without its height picture was drawn as an ordinary decal.");
        }
        catch (InvalidDataException) { }
        GD.Print("OPENNV_AUTHORED_DECAL_SURFACE_PASS geometryRetained=true alphaDepthPreserved=true singlePass=true unrelatedFlagsRejected=true");
    }

    private static void ExerciseDormantEnvironmentMask()
    {
        string? shaderCode = null;
        foreach (var mask in new[] { "", "textures\\unused_mask.dds", "textures\\another_unused_mask.dds" })
        {
            var scene = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(SurfaceFixture(0x80000100, mask)), .02f);
            try
            {
                var mesh = scene.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Single();
                if (scene.Surfaces != 1 || scene.Vertices != 3 || mesh.Mesh.SurfaceGetMaterial(0) is not ShaderMaterial material ||
                    material.NextPass is not null || shaderCode is not null && material.Shader.Code != shaderCode)
                    throw new InvalidDataException("Dormant environment-mask metadata changed the ordinary source draw.");
                shaderCode = material.Shader.Code;
            }
            finally { scene.Root.Free(); }
        }
        // A shiny surface that names no reflection and no bump picture is still drawn, on its plain shape.
        var plain = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(SurfaceFixture(0x80000180)), .02f);
        try
        {
            if (plain.Surfaces != 1 || plain.Vertices != 3)
                throw new InvalidDataException("Active environment mapping without pictures lost its surface.");
        }
        finally { plain.Root.Free(); }
        GD.Print("OPENNV_DORMANT_ENVIRONMENT_MASK_PASS geometryRetained=true inactiveMaskNotRead=true activeWithoutPictures=true");
    }

    private static void ExerciseDormantBillboardEnvironmentFlag()
    {
        ExerciseAuthoredEmptyBillboard();
        string? shaderCode = null;
        foreach (var flags2 in new uint[] { 1, 0x2001, 0x4001, 0x6001, 0xa001, 0xe001 })
        {
            var scene = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(SurfaceFixture(0x82000101, flags2: flags2)), .02f);
            try
            {
                var mesh = scene.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Single();
                if (scene.Surfaces != 1 || scene.Vertices != 3 || mesh.Mesh.SurfaceGetMaterial(0) is not ShaderMaterial material ||
                    material.GetMeta("opennv_nif_shader_flags2").AsUInt32() != flags2 || material.NextPass is not null ||
                    material.GetShaderParameter("use_environment").AsBool() || shaderCode is not null && material.Shader.Code != shaderCode)
                    throw new InvalidDataException("Dormant shared shader flag changed the ordinary draw or lost its source bits.");
                shaderCode = material.Shader.Code;
            }
            finally { scene.Root.Free(); }
        }
        foreach (var flags in new uint[] { 0x82000181, 0x82200101, 0x82020101 })
        {
            Reject(flags, 0x2001);
            RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(SurfaceFixture(flags, flags2: 0xa001)), .02f).Root.Free();
        }
        Reject(0x82400101, 0xa001);
        Reject(0x82001101, 0x4001);
        Reject(0x82000101, 0x4003, expectedError: "diffuse/normal texture pair");
        Reject(0x82000101, 0x2001, "textures/active_environment.dds");
        Reject(0x82000101, 0x12001);
        GD.Print("OPENNV_DORMANT_BILLBOARD_ENVIRONMENT_FLAG_PASS sourceBitsRetained=true ordinaryDraw=true environmentFadeWithoutBump=true treeAndUnknownFlagsRejected=true");

        static void Reject(uint flags, uint flags2, string environment = "", string expectedError = "unsupported lighting semantics")
        {
            try
            {
                var scene = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(SurfaceFixture(flags, flags2: flags2,
                    environmentTexture: environment)), .02f);
                scene.Root.Free();
                throw new InvalidDataException("An unowned active or unrelated shader flag was admitted as dormant.");
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException && error.Message.Contains(expectedError, StringComparison.Ordinal)) { }
        }
    }

    private static void ExerciseAuthoredEmptyBillboard()
    {
        var scene = RuntimeNativeNifMeshBuilder.Build(
            FalloutNifFile.Read(SurfaceFixture(0x82000101, billboardMode: 1, billboardChildren: false)), .02f);
        try
        {
            var node = scene.Root.GetChild<Node3D>(0);
            var owner = node.GetChildren().OfType<NativeNifBillboard>().Single();
            if (scene.Surfaces != 0 || node.GetMeta("opennv_nif_geometry_block", -1).AsInt32() != -1 ||
                node.GetMeta("opennv_nif_source_name").AsString() != "surface" ||
                node.GetMeta("opennv_nif_billboard_mode").AsInt32() != 1 ||
                node.GetMeta("opennv_nif_billboard_disposition").AsString() != "authored-empty" || owner.IsProcessing())
                throw new InvalidDataException("Authored empty billboard lost its source node, mode or dormant disposition.");
        }
        finally { scene.Root.Free(); }

        Reject(7, children: false, expected: "NIF billboard mode 7 is unbound.");
        GD.Print("OPENNV_AUTHORED_EMPTY_BILLBOARD_PASS sourceNodeRetained=true modeRetained=true unsupportedModeRejected=true");

        static void Reject(ushort mode, bool children, string expected)
        {
            try
            {
                var rejected = RuntimeNativeNifMeshBuilder.Build(
                    FalloutNifFile.Read(SurfaceFixture(0x82000101, billboardMode: mode, billboardChildren: children)), .02f);
                rejected.Root.Free();
                throw new InvalidDataException("An unsupported billboard declaration was admitted.");
            }
            catch (NotSupportedException error) when (error.Message == expected) { }
        }
    }

    private static void ExerciseLocalMapHideSecret()
    {
        string? shaderCode = null;
        foreach (var hidden in new[] { false, true })
        {
            var flags = 0x82000101U | (hidden ? FalloutNifSurfaceInputs.LocalMapHideSecretFlag : 0);
            var scene = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(SurfaceFixture(flags)), .02f);
            try
            {
                var mesh = scene.Root.FindChildren("*", "", true, false).OfType<MeshInstance3D>().Single();
                if (scene.Surfaces != 1 || scene.Vertices != 3 || !mesh.Visible ||
                    mesh.Mesh.SurfaceGetMaterial(0) is not ShaderMaterial material ||
                    material.GetMeta("opennv_nif_shader_flags").AsUInt32() != flags ||
                    material.GetMeta("opennv_nif_local_map_hide_secret").AsBool() != hidden ||
                    shaderCode is not null && material.Shader.Code != shaderCode)
                    throw new InvalidDataException("Local-map visibility changed the ordinary source world draw or lost its selector.");
                shaderCode = material.Shader.Code;
            }
            finally { scene.Root.Free(); }
        }
        GD.Print("OPENNV_LOCAL_MAP_HIDE_SECRET_SURFACE_PASS sourceBitsRetained=true worldGeometryAndShader=true localMapSelector=true localMapPixels=unverified");
    }

    private static byte[] SurfaceFixture(uint flags, string environmentMask = "", uint flags2 = 1, string environmentTexture = "",
        ushort? refractionFlags = null, int refractionTarget = 3, byte alphaThreshold = 128,
        ushort? billboardMode = null, bool billboardChildren = true)
    {
        void Net(BinaryWriter w, int controller = -1)
        {
            w.Write(0);
            w.Write(0);
            w.Write(controller);
        }
        void Av(BinaryWriter w, params int[] properties)
        {
            Net(w);
            w.Write((ushort)14);
            w.Write((ushort)0);
            foreach (var value in new float[] { 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1 }) w.Write(value);
            w.Write(properties.Length);
            foreach (var property in properties) w.Write(property);
            w.Write(-1);
        }
        (string Type, byte[] Data)[] blocks =
        [
            (billboardMode is null ? "NiNode" : "NiBillboardNode", Bytes(w =>
            {
                Av(w);
                w.Write(billboardChildren ? 1 : 0);
                if (billboardChildren) w.Write(1);
                w.Write(0);
                if (billboardMode is { } mode) w.Write(mode);
            })),
            ("NiTriShape", Bytes(w =>
            {
                Av(w, 3, 5);
                w.Write(2);
                w.Write(-1);
                w.Write(0);
                w.Write(-1);
                w.Write(false);
            })),
            ("NiTriShapeData", Bytes(w =>
            {
                w.Write(0);
                w.Write((ushort)3);
                w.Write((byte)0);
                w.Write((byte)0);
                w.Write(true);
                foreach (var value in new float[] { 0, 0, 0, 1, 0, 0, 0, 1, 0 }) w.Write(value);
                w.Write((byte)1);
                w.Write((byte)16);
                w.Write(true);
                foreach (var axis in new[] { new Vector3(0, 0, 1), new Vector3(1, 0, 0), new Vector3(0, 1, 0) })
                    for (var i = 0; i < 3; i++)
                    {
                        w.Write(axis.X);
                        w.Write(axis.Y);
                        w.Write(axis.Z);
                    }
                w.Write(0f);
                w.Write(0f);
                w.Write(0f);
                w.Write(2f);
                w.Write(false);
                foreach (var value in new float[] { 0, 0, 1, 0, 0, 1 }) w.Write(value);
                w.Write((ushort)0);
                w.Write(-1);
                w.Write((ushort)1);
                w.Write(3U);
                w.Write(true);
                w.Write((ushort)0);
                w.Write((ushort)1);
                w.Write((ushort)2);
                w.Write((ushort)0);
            })),
            ("BSShaderPPLightingProperty", Bytes(w =>
            {
                Net(w, refractionFlags.HasValue ? 6 : -1);
                w.Write((ushort)1);
                w.Write(1U);
                w.Write(flags);
                w.Write(flags2);
                w.Write(1f);
                w.Write(3U);
                w.Write(4);
                w.Write(0f);
                w.Write(0);
                w.Write(0f);
                w.Write(0f);
            })),
            ("BSShaderTextureSet", Bytes(w =>
            {
                w.Write(6);
                for (var i = 0; i < 6; i++)
                {
                    var bytes = Encoding.ASCII.GetBytes(i == 5 ? environmentMask : i == 4 ? environmentTexture : string.Empty);
                    w.Write(bytes.Length);
                    w.Write(bytes);
                }
            })),
            ("NiAlphaProperty", Bytes(w =>
            {
                Net(w);
                w.Write((ushort)4845);
                w.Write(alphaThreshold);
            })),
        ];
        if (refractionFlags is { } clockFlags)
            blocks = blocks.Concat(new (string Type, byte[] Data)[]
            {
                ("BSRefractionStrengthController", Bytes(w =>
                {
                    w.Write(-1);
                    w.Write(clockFlags);
                    w.Write(2f);
                    w.Write(.25f);
                    w.Write(0f);
                    w.Write(1f);
                    w.Write(refractionTarget);
                    w.Write(7);
                })),
                ("NiFloatInterpolator", Bytes(w =>
                {
                    w.Write(float.MinValue);
                    w.Write(8);
                })),
                ("NiFloatData", Bytes(w =>
                {
                    w.Write(2);
                    w.Write(1U);
                    w.Write(0f);
                    w.Write(.1f);
                    w.Write(1f);
                    w.Write(.3f);
                })),
            }).ToArray();
        return Bytes(w =>
        {
            w.Write(Encoding.ASCII.GetBytes("Gamebryo File Format, Version 20.2.0.7\n"));
            w.Write(FalloutNifFile.Version);
            w.Write((byte)1);
            w.Write(FalloutNifFile.UserVersion);
            w.Write(blocks.Length);
            w.Write(34U);
            w.Write(new byte[] { 1, 0, 1, 0, 1, 0 });
            w.Write((ushort)blocks.Length);
            foreach (var block in blocks)
            {
                w.Write(block.Type.Length);
                w.Write(Encoding.ASCII.GetBytes(block.Type));
            }
            for (var i = 0; i < blocks.Length; i++) w.Write((ushort)i);
            foreach (var block in blocks) w.Write(block.Data.Length);
            w.Write(1);
            w.Write(7);
            w.Write(7);
            w.Write("surface"u8);
            w.Write(0);
            foreach (var block in blocks) w.Write(block.Data);
            w.Write(1);
            w.Write(0);
        });
    }
}
