using System.Numerics;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

if (args is ["--oblivion", var meshes, .. var members])
{
    Environment.ExitCode = OblivionNifContracts.Audit(meshes, members);
    return;
}

Bc1AlphaContracts.Run();
LeafPictureContracts.Verify();
DistantCellContracts.Run();
MultiReferenceContracts.Run();
string[] expected = ["true", "a < 0.0", "a == 0.0", "a <= 0.0", "a > 0.0", "a != 0.0", "a >= 0.0", "false"];
for (byte function = 0; function < 8; function++)
{
    var test = FalloutNifAlphaState.Read((ushort)(0x200 | function << 10), 0);
    Require(test.TestEnabled && test.ShaderTest("a") == expected[function] &&
        (test with { Threshold = 255 }).ShaderTest("a") == expected[function].Replace("0.0", "1.0"),
        $"NIF alpha comparison {function} or shader literal type changed.");
}
byte[] packedCorners = [1, 20, 2, 21, 3, 22, 1, 20, 2, 21, 3, 22, 3, 23];
int[] repeatedCorners = [0, 1, 2, 4, 5, 3, 3, 5, 4, 0, 1, 6];
Require(FalloutPackedTriangles.DistinctOpaque(packedCorners, 2, repeatedCorners)
    .SequenceEqual([0, 1, 2, 3, 5, 4, 0, 1, 6]) && repeatedCorners[3] == 4,
    "An opposite winding or different vertex channel was merged, or the source indices changed.");
ExpectException<InvalidDataException>(() => FalloutPackedTriangles.DistinctOpaque(packedCorners, 2, [0, 1, 7]));
ExpectException<InvalidDataException>(() => FalloutPackedTriangles.DistinctOpaque(packedCorners, 0, [0, 1, 2]));
byte[] sourceMask = [229, 0, 255, 127, 249, 255, 253, 31];
Fallout4Material.ApplyPalette(sourceMask, [2, 8, 16, 0, 48, 64, 80, 0], 2, 1, .5f);
Require(sourceMask.AsSpan().SequenceEqual(new byte[] { 2, 8, 16, 127, 48, 64, 80, 31 }), "Gradient lookup changed mask alpha.");
ExpectException<InvalidDataException>(() => Fallout4Material.ApplyPalette(sourceMask, new byte[7], 2, 1, .5f));
ExteriorNifContracts.Run();
SurfaceInputsContracts.Run();
LegacyNifLayoutContracts.Run();

// A source XY triangle points toward +Z. The handedness-preserving (x,z,-y)
// mapping puts that normal at +Y. Godot's clockwise front must face +Y too.
Vector3[] sourceVertices = [new(0, 0, 0), new(2, 0, 0), new(0, 3, 0), new(1, 1, 1)];
FalloutNifTriangle[] sourceTriangles = [new(0, 1, 2), new(2, 2, 3), new(3, 1, 0)];
var originalTriangles = sourceTriangles.ToArray();
var indices = FalloutNifTriangleWinding.ToGodotIndices(sourceTriangles);
Require(indices.SequenceEqual([0, 2, 1, 3, 0, 1]), "Source order or degenerate removal differs.");
Require(sourceTriangles.SequenceEqual(originalTriangles), "Source triangle bytes were mutated.");
var colored = FalloutNifVertexColorState.Resolve(0x8001, 3, 3);
Require(colored.Enabled && colored.SourceFlags2 == 0x8001 && colored.EffectiveFlags2 == 0x8021,
    "Complete geometry colours did not enable the runtime shader flag or changed unrelated flags.");
var uncolored = FalloutNifVertexColorState.Resolve(0x8021, 3, 0);
Require(!uncolored.Enabled && uncolored.SourceFlags2 == 0x8021 && uncolored.EffectiveFlags2 == 0x8001,
    "A serialized colour flag invented a missing geometry colour buffer.");
ExpectException<InvalidDataException>(() => FalloutNifVertexColorState.Resolve(1, 3, 2));
ExpectException<InvalidDataException>(() => FalloutNifVertexColorState.Resolve(1, 3, 4));
ExpectException<InvalidDataException>(() => FalloutNifVertexColorState.Resolve(1, -1, 0));
var unusedAlpha = new FalloutNifColor(.2f, .4f, .6f, BitConverter.Int32BitsToSingle(0x7fc00042));
Require(FalloutNifVertexColorState.Project(unusedAlpha, false) == new FalloutNifColor(.2f, .4f, .6f, 1) &&
    BitConverter.SingleToInt32Bits(unusedAlpha.A) == 0x7fc00042,
    "Unused vertex alpha altered the source bytes or leaked into renderer attributes.");
Require(FalloutNifVertexColorState.Project(unusedAlpha, true).A == 1, "A corner whose alpha is no number is unpainted.");
Require(FalloutNifVertexColorState.Project(unusedAlpha with { R = float.NaN }, false) == new FalloutNifColor(1, .4f, .6f, 1), "A corner whose red is no number is unpainted.");
Console.WriteLine("OPENNV_NIF_VERTEX_COLOR_BINDING_PASS geometryOwned=true sourceFlagsPreserved=true incompleteRejected=true");
var godotVertices = sourceVertices.Select(value => new Vector3(value.X, value.Z, -value.Y)).ToArray();
var clockwiseNormal = Vector3.Cross(
    godotVertices[indices[2]] - godotVertices[indices[0]],
    godotVertices[indices[1]] - godotVertices[indices[0]]);
Require(clockwiseNormal == new Vector3(0, 6, 0), "Godot front face opposes the source normal.");
Require(!FalloutNifTextureAddressing.RepeatForGodot(0), "CLAMP_S_CLAMP_T repeats.");
Require(FalloutNifTextureAddressing.RepeatForGodot(3), "WRAP_S_WRAP_T clamps.");
foreach (var mode in new uint[] { 1, 2 })
    ExpectException<NotSupportedException>(() => FalloutNifTextureAddressing.RepeatForGodot(mode));
ExpectException<InvalidDataException>(() => FalloutNifTextureAddressing.RepeatForGodot(4));
for (uint mode = 0; mode < 4; mode++)
{
    Require(FalloutNifTextureAddressing.WrapAxes(mode) == ((mode & 2) != 0, (mode & 1) != 0),
        "Independent S/T clamp modes differ.");
    Require(FalloutNifTextureAddressing.LegacyTrilinearClampMode((ushort)((mode << 12) | 0x0200)) == mode,
        "Legacy descriptor lost its independent sampler axes.");
}
ExpectException<InvalidDataException>(() => FalloutNifTextureAddressing.WrapAxes(4));
ExpectException<InvalidDataException>(() => FalloutNifTextureAddressing.LegacyTrilinearClampMode(0x6200));
ExpectException<NotSupportedException>(() => FalloutNifTextureAddressing.LegacyTrilinearClampMode(0x3100));
Require(FalloutNifTextureAddressing.ClampAtMip(-2, 8) == .0625f &&
    FalloutNifTextureAddressing.ClampAtMip(2, 8) == .9375f &&
    FalloutNifTextureAddressing.ClampAtMip(-2, 2) == .25f &&
    FalloutNifTextureAddressing.ClampAtMip(2, 2) == .75f &&
    FalloutNifTextureAddressing.ClampAtMip(.5f, 1) == .5f,
    "Clamped mip samples can wrap to the opposite edge.");
Console.WriteLine("OPENNV_NIF_RENDERING_CONTRACT_OK sourceFrontFace=true sourceSamplerAddressing=true");
Require(FalloutNifAlphaState.Read(0x100d, 0).Blend == FalloutNifBlendMode.Add, "Source-alpha/one blend was reduced to ordinary transparency.");
Require(FalloutNifAlphaState.Read(1, 0).Blend == FalloutNifBlendMode.AddOne, "ONE/ONE blend lost its source factors.");
Require(FalloutNifAlphaState.Read(0x21, 0).Blend == FalloutNifBlendMode.Replace, "ONE/ZERO blend must replace the destination independent of source opacity.");
Require(FalloutNifAlphaState.Read(0x0043, 0).Blend == FalloutNifBlendMode.Multiply, "Zero/source-colour blend was reduced to ordinary transparency.");
var mixed = FalloutNifAlphaState.Read(0x12ed, 73);
Require(mixed.Blend == FalloutNifBlendMode.SourceAlpha && mixed.TestEnabled && mixed.TestFunction == 4 && mixed.Threshold == 73,
    "Independent alpha blend/test fields were lost.");
Require(FalloutNifAlphaState.Read(0x0005, 0).Blend == FalloutNifBlendMode.Add, "A pair that keeps the whole destination does not add to it.");
var dynamicAlpha = new FalloutNifShaderProperty(new(0, "BSShaderPPLightingProperty", 0, 0),
    "", [], -1, 1, 1, 1U << 19, 1, 1, 3, -1, 0, 0, 0, 0);
Require(FalloutNifAlphaState.ForLighting(dynamicAlpha, null).Blend == FalloutNifBlendMode.SourceAlpha &&
    FalloutNifAlphaState.ForLighting(dynamicAlpha with { ShaderFlags = 0 }, null).Blend == FalloutNifBlendMode.Opaque,
    "Lighting dynamic alpha did not select its material-opacity pass independently of NiAlphaProperty.");
var dynamicCutout = new FalloutNifAlphaProperty(new(1, "NiAlphaProperty", 0, 0), "", [], -1, 0x12ec, 73);
Require(FalloutNifAlphaState.ForLighting(dynamicAlpha, dynamicCutout) == mixed,
    "Dynamic material opacity discarded the independent source alpha test.");
Require(FalloutNifAlphaState.ForLighting(dynamicAlpha, dynamicCutout with { Flags = 0x100d }).Blend == FalloutNifBlendMode.Add,
    "Dynamic material opacity replaced explicit source blend factors.");
var angle = new FalloutNifAngleFalloff(0.8f, 0.2f, 0.75f, 0.15f);
Require(Math.Abs(angle.Sample(0.5f) - 0.45f) < 0.00001f && angle.Sample(1) == 0.75f && angle.Sample(0) == 0.15f,
    "Source cosine falloff does not preserve authored endpoints and interpolation.");
var eased = new FalloutNifAngleFalloff(1, 0, 1, 0);
Require(eased.Sample(0.25f) == 0.15625f && eased.Sample(0.75f) == 0.84375f &&
    eased.Sample(-0.25f) == eased.Sample(0.25f), "Angle opacity lost its smooth curve or two-sided cosine.");
var ascending = new FalloutNifAngleFalloff(0, 1, 0.2f, 0.8f);
Require(Math.Abs(ascending.Sample(0.25f) - 0.29375f) < 0.000001f,
    "Reversed cosine endpoints changed opacity interpolation.");
Console.WriteLine("OPENNV_NIF_ALPHA_CONTRACT_OK independentBlendAndTest=true cosineFalloff=true");
Require(FalloutNifFogBlend.Read(null) == new FalloutNifFogBlend(false, false), "Missing alpha property invented a fog blend toggle.");
Require(FalloutNifFogBlend.Read(0x100d) == new FalloutNifFogBlend(true, false), "Additive fog did not select black.");
Require(FalloutNifFogBlend.Read(0x0043) == new FalloutNifFogBlend(false, true), "Destination-colour fog did not select white.");
Require(FalloutNifFogBlend.Read(0x0029) == new FalloutNifFogBlend(false, false), "Source-colour multiplication was confused with the destination factor.");
Require(FalloutNifFogBlend.Read(0) == new FalloutNifFogBlend(true, false), "Blend enable incorrectly gated the source fog constants.");
Console.WriteLine("OPENNV_NIF_FOG_BLEND_CONTRACT_PASS destinationFactor=true sourceFactorIndependent=true blendEnableIndependent=true");

var unlitFalloff = new FalloutNifNoLightingProperty(new FalloutNifBlock(0, "BSShaderNoLightingProperty", 0, 0),
    "", [], -1, 1, 33, (1U << 6) | (1U << 3) | (1U << 26), 1, 1, 3, "", 1, 0, 1, 0);
Require(FalloutNifAlphaState.ForNoLighting(unlitFalloff, null).Blend == FalloutNifBlendMode.SourceAlpha,
    "No-lighting falloff lost its pass-owned opacity when no alpha property was exported.");
var defaultAlpha = new FalloutNifAlphaProperty(new FalloutNifBlock(1, "NiAlphaProperty", 0, 0), "", [], -1, 0xec, 0);
Require(FalloutNifAlphaState.ForNoLighting(unlitFalloff, defaultAlpha).Blend == FalloutNifBlendMode.SourceAlpha,
    "Default alpha state suppressed the no-lighting falloff pass.");
Require(FalloutNifAlphaState.ForNoLighting(unlitFalloff with { ShaderFlags = 0 }, null).Blend == FalloutNifBlendMode.Opaque,
    "An ordinary opaque no-lighting surface was promoted to transparency.");
var cutoutFalloff = FalloutNifAlphaState.ForNoLighting(unlitFalloff, defaultAlpha with { Flags = 0x12ec, Threshold = 173 });
Require(cutoutFalloff.Blend == FalloutNifBlendMode.SourceAlpha && cutoutFalloff.TestEnabled &&
    cutoutFalloff.TestFunction == 4 && cutoutFalloff.Threshold == 173,
    "The falloff pass discarded the independent source alpha test.");
Require(FalloutNifAlphaState.ForNoLighting(unlitFalloff, defaultAlpha with { Flags = 0x100d }).Blend == FalloutNifBlendMode.Add &&
    FalloutNifAlphaState.ForNoLighting(unlitFalloff, defaultAlpha with { Flags = 0x0043 }).Blend == FalloutNifBlendMode.Multiply,
    "The falloff pass replaced authored additive or multiplicative blending.");
Console.WriteLine("OPENNV_NIF_FALLOFF_ALPHA_CONTRACT_OK passOwnedOpacity=true explicitBlendPreserved=true independentTestPreserved=true");

var hairDiffuse = new Vector3(0.2f, 0.4f, 0.6f);
var hairLayer = new Vector4(0.8f, 0.2f, 0.4f, 0.25f);
var hairTint = new Vector3(0.4f, 0.3f, 0.2f);
Require(Vector3.Distance(FalloutNifHairShading.BaseColor(hairDiffuse, hairLayer, hairTint, 1),
    new Vector3(0.28f, 0.21f, 0.22f)) < 0.000001f, "Hair layer alpha or tint scale was lost.");
Require(FalloutNifHairShading.BaseColor(hairDiffuse, new Vector4(9, 8, 7, 0), hairTint, 0) == hairDiffuse,
    "Zero layer alpha and zero tint mask must preserve diffuse bytes.");
Require(Vector3.Distance(FalloutNifHairShading.BaseColor(hairDiffuse, hairLayer, new Vector3(0.5f), 0.73f),
    new Vector3(0.35f, 0.35f, 0.55f)) < 0.000001f, "Neutral hair tint altered the source layer.");
Console.WriteLine("OPENNV_HAIR_BASE_CONTRACT_OK layerAlpha=true scalarTintMask=true neutralTint=true noRgbVertexMultiply=true");

// Optional owned audit takes a plain list of logical NIF paths. Nothing is
// extracted or persisted, and no Bethesda data is a public test fixture.
if (args.Length == 2)
{
    var archives = Directory.EnumerateFiles(Path.GetFullPath(args[0]), "*.bsa")
        .Select(path => new FalloutBsaArchive(path)).ToArray();
    try
    {
        var modelCount = 0;
        var surfaceCount = 0;
        var counterclockwise = 0;
        var authoredOpposingNormals = 0;
        foreach (var path in File.ReadLines(args[1]).Where(line => !string.IsNullOrWhiteSpace(line)))
        {
            var archive = archives.Single(value => value.Contains(path));
            var nif = FalloutNifFile.Read(archive.Read(path));
            foreach (var block in nif.Blocks.Where(block => block.TypeName is "NiTriShape" or "NiTriStrips"))
            {
                var geometry = nif.ReadGeometry(block.Index);
                var mesh = nif.ReadMeshData(geometry.Data);
                var properties = geometry.Properties.Where(reference => reference >= 0).Select(nif.ReadObject).ToArray();
                if (properties.OfType<FalloutNifNoLightingProperty>().SingleOrDefault() is { } noLighting)
                {
                    var alpha = properties.OfType<FalloutNifAlphaProperty>().SingleOrDefault();
                    var state = FalloutNifAlphaState.ForNoLighting(noLighting, alpha);
                    var fog = FalloutNifFogBlend.Read(alpha?.Flags);
                    var opacityCount = mesh.Colors.Select(color => color.A).Distinct().Count();
                    Console.WriteLine($"OPENNV_OWNED_NOLIGHT_PASS model={path} shape={block.Index} shader={noLighting.Block.Index} " +
                        $"flags=0x{noLighting.ShaderFlags:x8} alphaProperty={alpha is not null} " +
                        $"blend={state.Blend} test={state.TestEnabled} vertexOpacityValues={opacityCount}");
                    Console.WriteLine(JsonSerializer.Serialize(new
                    {
                        schema = "opennv-owned-no-lighting-fog/v1",
                        model = path,
                        geometry = geometry.Name,
                        alphaFlags = alpha?.Flags,
                        fog.Additive,
                        fog.DestinationColor,
                    }));
                }
                var converted = FalloutNifTriangleWinding.ToGodotIndices(mesh.Triangles);
                Require(converted.Length == mesh.Triangles.Count(value =>
                    value.A != value.B && value.A != value.C && value.B != value.C) * 3,
                    $"Converted topology differs: {path}:{block.Index}");
                if (mesh.Normals.Length == mesh.Vertices.Length)
                    foreach (var triangle in mesh.Triangles)
                    {
                        var normal = Vector3.Cross(
                            Vector(mesh.Vertices[triangle.B]) - Vector(mesh.Vertices[triangle.A]),
                            Vector(mesh.Vertices[triangle.C]) - Vector(mesh.Vertices[triangle.A]));
                        var alignment = Vector3.Dot(normal, Vector(mesh.Normals[triangle.A]) +
                            Vector(mesh.Normals[triangle.B]) + Vector(mesh.Normals[triangle.C]));
                        if (alignment > 0.00001f)
                            counterclockwise++;
                        else if (alignment < -0.00001f)
                            authoredOpposingNormals++;
                    }
                foreach (var property in geometry.Properties.Where(reference => reference >= 0)
                    .Select(nif.ReadObject))
                    if (property is FalloutNifShaderProperty lighting)
                    {
                        _ = FalloutNifTextureAddressing.RepeatForGodot(lighting.TextureClampMode);
                        var colors = FalloutNifVertexColorState.Resolve(lighting.ShaderFlags2,
                            mesh.Vertices.Length, mesh.Colors.Length);
                        Console.WriteLine($"OPENNV_OWNED_VERTEX_COLOR_BINDING model={path} shape={block.Index} " +
                            $"sourceFlags2=0x{colors.SourceFlags2:x8} effectiveFlags2=0x{colors.EffectiveFlags2:x8} " +
                            $"vertices={mesh.Vertices.Length} colors={mesh.Colors.Length} enabled={colors.Enabled}");
                    }
                    else if (property is FalloutNifNoLightingProperty unlit)
                    {
                        _ = FalloutNifTextureAddressing.RepeatForGodot(unlit.TextureClampMode);
                        if ((unlit.ShaderFlags & 0x40) != 0)
                        {
                            var falloff = FalloutNifAngleFalloff.Read(unlit);
                            Require(falloff.Sample(falloff.StartCosine) == falloff.StartOpacity &&
                                falloff.Sample(falloff.StopCosine) == falloff.StopOpacity, "Owned effect lost its opacity endpoints.");
                            Console.WriteLine($"OPENNV_OWNED_EFFECT_FALLOFF model={path} block={unlit.Block.Index} start={falloff.StartCosine}/{falloff.StartOpacity} stop={falloff.StopCosine}/{falloff.StopOpacity}");
                        }
                    }
                    else if (property is FalloutNifAlphaProperty alpha)
                        Console.WriteLine($"OPENNV_OWNED_ALPHA model={path} block={alpha.Block.Index} flags=0x{alpha.Flags:x4} state={FalloutNifAlphaState.Read(alpha.Flags, alpha.Threshold)}");
                surfaceCount++;
            }
            modelCount++;
        }
        Require(modelCount > 0 && counterclockwise > authoredOpposingNormals,
            "Owned audit did not establish the source front-face convention.");
        Console.WriteLine($"OPENNV_NIF_RENDERING_OWNED_AUDIT models={modelCount} surfaces={surfaceCount} " +
            $"counterclockwise={counterclockwise} authoredOpposingNormals={authoredOpposingNormals} parity=unverified");
    }
    finally
    {
        foreach (var archive in archives)
            archive.Dispose();
    }
}

static Vector3 Vector(FalloutNifVector3 value) => new(value.X, value.Y, value.Z);

static void Require(bool condition, string message)
{
    if (!condition)
        throw new InvalidOperationException(message);
}

static void ExpectException<T>(Action operation) where T : Exception
{
    try
    {
        operation();
    }
    catch (T)
    {
        return;
    }
    throw new InvalidOperationException($"Expected {typeof(T).Name}.");
}
