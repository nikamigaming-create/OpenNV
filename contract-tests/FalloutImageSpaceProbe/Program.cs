using System.Buffers.Binary;
using System.Numerics;
using OpenNV.Runtime.Content;

GameTimeProbe.Run();
ImageEffectsDeclarationsProbe.Run();
DirectionalLightProbe.Run();
if (args is ["--cell-fog", var fogRoot, var fogCell])
{
    VertexFogProbe.Owned(fogRoot, Convert.ToUInt32(fogCell, 16));
    return;
}
if (args is ["--directional-light", var directionalRoot, var directionalCell])
{
    DirectionalLightProbe.Owned(directionalRoot, Convert.ToUInt32(directionalCell, 16));
    return;
}
if (args is ["--menu-backgrounds", var menuRoot])
{
    RuntimeLiveContentSource.Configure(menuRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var source = RuntimeLiveContentSource.Current!;
    using var records = FalloutPluginStack.Load(source.PluginSources);
    var declarations = FalloutExecutableStringTable.ReadMenuBackgroundDeclarations(Path.Combine(Path.GetDirectoryName(source.ContentRoot)!, "FalloutNV.exe"));
    foreach (var kind in Enum.GetValues<FalloutMenuBackgroundKind>())
    {
        var modifier = FalloutImageSpaceModifierReader.Read(records.GetEffective(records.RuntimeFormKey(declarations.Form(kind))));
        Console.WriteLine($"OPENNV_OWNED_MENU_BACKGROUND kind={kind} source={modifier.Form} editor={modifier.EditorId} animated={modifier.Animated} " +
            $"blur={FalloutImageSpaceModifier.Sample(modifier.Effects.GetValueOrDefault("BNAM") ?? [], 0, 0):R} sourceSha256={modifier.SourceSha256}");
    }
    Console.WriteLine($"OPENNV_OWNED_MENU_BACKGROUND_PASS selectorSha256={declarations.SourceSha256} interfaceMenu={declarations.InterfaceMenu} excludedTile={declarations.ExcludedMenuTileName} pixels=unverified");
    return;
}
if (args is ["--globals", var globalRoot])
{
    GameTimeProbe.Owned(globalRoot);
    return;
}

if (args is ["--kernels", var executable])
{
    var kernels = FalloutImageSpaceKernels.Read(executable);
    foreach (var radius in new[] { 0.5f, 1f, 1.5f, 3f, 7f })
        Console.WriteLine($"OPENNV_OWNED_BLUR_KERNEL radius={radius:R} weights={string.Join(',', kernels.AtRadius(radius).Select(value => value.Z.ToString("R", System.Globalization.CultureInfo.InvariantCulture)))}");
    Console.WriteLine($"OPENNV_OWNED_BLUR_KERNELS_PASS rows={kernels.Blur.Length} prefilter={kernels.Prefilter.Length} sha256={kernels.SourceSha256} pixels=unverified");
    return;
}

if (args is ["--programs", var ownedRoot])
{
    RuntimeLiveContentSource.Configure(ownedRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var source = RuntimeLiveContentSource.Current!;
    var programs = FalloutImageSpacePrograms.Read(source);
    foreach (var radius in new[] { 0.5f, 1f, 1.5f, 3f, 7f })
    {
        var extent = (int)MathF.Ceiling(radius);
        var weights = programs.Kernels.AtRadius(radius);
        var constants = new Dictionary<int, Vector4> { [0] = new(0, 1f / 180, 0, 0) };
        for (var tap = 0; tap < 2 * extent + 1; tap++) constants.Add(tap + 1, weights[7 - extent + tap]);
        var samples = new List<Vector2>();
        var input = new Vector4(0.3f, 0.4f, 0.7f, 1);
        var output = programs.Blur[extent - 1].Evaluate(new(0.5f, 0.5f), constants,
            (_, coordinate) =>
            {
                samples.Add(coordinate);
                return input;
            });
        Require(Vector4.Distance(output, input) < 0.000001f && samples.Count == 2 * extent + 1,
            "Source blur program lost normalization or its selected tap count.");
        Require(samples.All(sample => sample.X == 0.5f) &&
            MathF.Abs(samples.Min(sample => sample.Y) - (0.5f - extent / 180f)) < 0.000001f,
            "Source blur offsets no longer use the pass target texels.");
    }
    var visionSamples = new List<(int Sampler, Vector2 Coordinate)>();
    var vision = programs.DoubleVision.Evaluate(new(0.95f, 0.5f), new Dictionary<int, Vector4>
    {
        [0] = Vector4.Zero,
        [1] = new(0.1f, 0.2f, 1, 1),
    }, (sampler, coordinate) =>
    {
        visionSamples.Add((sampler, coordinate));
        return sampler == 0 ? new Vector4(coordinate.X, coordinate.Y, 0, 1) : new Vector4(9, 8, 7, 1);
    });
    Require(visionSamples.Count == 3 && visionSamples[0].Sampler == 0 && visionSamples[1].Sampler == 0 &&
        Vector2.Distance(visionSamples[0].Coordinate, new(0.85f, 0.3f)) < 0.000001f &&
        visionSamples[1].Coordinate == new Vector2(1, 0.7f) &&
        Vector4.Distance(vision, new(0.925f, 0.5f, 0, 1)) < 0.000001f,
        "Owned double vision lost opposing samples, edge bounds or its neutral peripheral controller.");
    var compute = programs.ComputeFunctions();
    Require(compute.Contains("textureLod(", StringComparison.Ordinal) && !compute.Contains("uniform ", StringComparison.Ordinal),
        "Original programs could not be bound as compute functions.");
    Console.WriteLine($"OPENNV_OWNED_IMAGE_EFFECT_PROGRAMS_PASS kernels={programs.Blur.Count} source={programs.SourceIdentity} kernelSha256={programs.Kernels.SourceSha256} pixels=unverified");
    return;
}

var form = new FalloutFormKey("Synthetic.esm", 0x881);
var kernelFixture = new byte[7 * 15 * 16 + 64];
for (var radius = 1; radius <= 7; radius++)
    for (var tap = 0; tap < 15; tap++)
    {
        var offset = tap - 7;
        var at = ((radius - 1) * 15 + tap) * 16;
        Floats(offset, offset, Math.Abs(offset) <= radius ? 1f / (2 * radius + 1) : 0, 0).CopyTo(kernelFixture, at);
    }
Floats(-1, -1, 0.25f, 0, 1, -1, 0.25f, 0, 1, 1, 0.25f, 0, -1, 1, 0.25f, 0).CopyTo(kernelFixture, 7 * 15 * 16);
var decodedKernels = FalloutImageSpaceKernels.Decode(kernelFixture) ?? throw new Exception("Synthetic source filter declarations were lost.");
var syntheticKernels = new FalloutImageSpaceKernels(decodedKernels.Blur, decodedKernels.Prefilter, "synthetic");
Require(MathF.Abs(syntheticKernels.AtRadius(1.5f)[7].Z - (1f / 3 + 1f / 5) * 0.5f) < 0.000001f,
    "Fractional blur invented a new kernel instead of interpolating the source declarations.");
Expect<NotSupportedException>(() => syntheticKernels.AtRadius(7.01f));
Expect<InvalidDataException>(() => FalloutImageSpaceKernels.Decode(kernelFixture.Concat(kernelFixture).ToArray()));
kernelFixture[0] ^= 1;
Require(FalloutImageSpaceKernels.Decode(kernelFixture) is null, "Unrecognized kernel coordinates were silently accepted.");
Require(FalloutRendererConfiguration.Read("Device: synthetic\r\n\tShader Package  \t: 31\r\n").ShaderPackage == 31,
    "Renderer package was substituted for the configured selection.");
Expect<InvalidDataException>(() => FalloutRendererConfiguration.Read("Shader Package: 2\nShader Package: 3"));
Expect<InvalidDataException>(() => FalloutRendererConfiguration.Read("Shader Package: ../3"));
Expect<InvalidDataException>(() => FalloutRendererConfiguration.Read("Shader Package: 0"));
var classicBytes = new byte[132];
var modernBytes = new byte[152];
for (var index = 0; index < 32; index++)
{
    var value = (index + 1) / 40f;
    BinaryPrimitives.WriteSingleLittleEndian(classicBytes.AsSpan(index * 4), value);
    BinaryPrimitives.WriteSingleLittleEndian(modernBytes.AsSpan((index < 14 ? index : index + 1) * 4), value);
}
BinaryPrimitives.WriteSingleLittleEndian(modernBytes.AsSpan(56), 2.75f);
// Reserved bytes are not floats, even if they encode NaN.
classicBytes.AsSpan(128).Fill(0xff);
modernBytes.AsSpan(132).Fill(0xff);
var classic = FalloutImageSpaceReader.Decode(form, 1, classicBytes);
var modern = FalloutImageSpaceReader.Decode(form, 15, modernBytes);
Require(classic.Cinematic == modern.Cinematic && classic.Tint == modern.Tint, "Versioned cinematic channels shifted.");
Require(classic.SkinDimmer is null && modern.SkinDimmer == 2.75f, "Versioned Skin Dimmer lost its presence semantics.");
Require(classic.RawTraits.Length == 32 && modern.RawTraits.Length == 33, "Reserved DNAM bytes became traits.");
Require(classic.GrassDimmer == 13 / 40f && modern.GrassDimmer == classic.GrassDimmer &&
    classic.GrassDimmer != classic.RawTraits[11], "Grass directional intensity used Sunlight Dimmer instead of its independent source trait.");
var legacyExtended = new byte[148];
classicBytes.CopyTo(legacyExtended, 0);
legacyExtended.AsSpan(128).Fill(0xff);
foreach (var version in new ushort[] { 1, 9, 11, 13, 15 })
{
    var extended = FalloutImageSpaceReader.Decode(form, version, legacyExtended);
    Require(extended.SkinDimmer is null && extended.Cinematic == classic.Cinematic && extended.Tint == classic.Tint,
        "Record version shifted the 148-byte legacy layout and desaturated its image.");
    Require(extended.ReservedData.Length == 20 && extended.ReservedData.All(value => value == 0xff),
        "Opaque trailer became color traits or an invented cinematic enable mask.");
    Require(extended.GrassDimmer == classic.GrassDimmer, "Legacy DNAM extent moved the independent Grass Dimmer channel.");
    Require(FalloutImageSpaceReader.Decode(form, version, modernBytes).Cinematic == modern.Cinematic,
        "The 152-byte layout was not selected by its DNAM extent.");
}
Expect<InvalidDataException>(() => FalloutImageSpaceReader.Decode(form, 15, new byte[131]));
Expect<InvalidDataException>(() => FalloutImageSpaceReader.Decode(form, 15, new byte[153]));
BinaryPrimitives.WriteSingleLittleEndian(classicBytes, float.NaN);
Expect<InvalidDataException>(() => FalloutImageSpaceReader.Decode(form, 1, classicBytes));
Console.WriteLine("OPENNV_IMAGE_SPACE_CONTRACT_OK extentLayouts=true versionIndependent=true reservedBytesPreserved=true");

var projection = FalloutCameraProjection.FromReferenceFov(90, 3);
Require(MathF.Abs(MathF.Tan(projection.VerticalFovDegrees * MathF.PI / 360) - 0.75f) < 0.000001f,
    "Horizontal reference FOV became vertical FOV.");
Expect<InvalidDataException>(() => FalloutCameraProjection.FromReferenceFov(float.NaN, 3));
Expect<InvalidDataException>(() => FalloutCameraProjection.FromReferenceFov(90, 0));
Require(FalloutRenderedMenuProjection.RenderTargetSize(1920, 1080) == (1280, 720) &&
    FalloutRenderedMenuProjection.RenderTargetSize(1024, 768) == (1280, 960) &&
    FalloutRenderedMenuProjection.RenderTargetSize(1366, 768) == (1280, 719),
    "Rendered-menu texture slots must retain their fixed width and truncated back-buffer aspect.");
Expect<ArgumentOutOfRangeException>(() => FalloutRenderedMenuProjection.RenderTargetSize(0, 720));
Expect<InvalidDataException>(() => FalloutRenderedMenuProjection.RenderTargetSize(65536, 1));
var curveBytes = Floats(0, 1, 0.5f, 3, 1, 1);
var curve = FalloutImageSpaceModifierReader.FloatCurve(curveBytes);
Require(FalloutImageSpaceModifier.Sample(curve, 0.25f, 0) == 2, "IMAD keys did not interpolate normalized time.");
Require(FalloutImageSpaceModifier.Sample(FalloutImageSpaceModifierReader.FloatCurve(Floats(0, 2, 2, 6)), 1, 0) == 4,
    "A legal knot beyond playback duration was rejected or clipped.");
Expect<InvalidDataException>(() => FalloutImageSpaceModifierReader.FloatCurve(curveBytes[..^1]));
Expect<InvalidDataException>(() => FalloutImageSpaceModifierReader.FloatCurve(Floats(0.6f, 1, 0.5f, 2)));
Expect<InvalidDataException>(() => FalloutImageSpaceModifierReader.ColorCurve(Floats(0, 1, float.NaN, 0, 1)));
var directory = Path.Combine(Path.GetTempPath(), "OpenNV-image-space-" + Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(directory);
try
{
    var header = new byte[244];
    BinaryPrimitives.WriteUInt32LittleEndian(header, 1);
    BinaryPrimitives.WriteSingleLittleEndian(header.AsSpan(4), 2);
    BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(152), 3); // average-luminance multiplier key count
    BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(236), 2); // fade color key count
    var fade = Floats(0, 0.2f, 0.4f, 0.6f, 1, 1, 0.2f, 0.4f, 0.6f, 0);
    var path = Path.Combine(directory, "Synthetic.esm");
    void WriteFixture()
    {
        File.WriteAllBytes(path, Record("TES4", 0, Field("HEDR", Floats(1.34f, 0, 0))).Concat(
            Record("IMAD", 0x981, Field("DNAM", header).Concat(Field("EDID", "ArbitraryModifier\0"u8.ToArray()))
                .Concat(Field("18IAD", curveBytes)).Concat(Field("NAM3", fade)).ToArray())).ToArray());
    }
    WriteFixture();
    FalloutImageSpaceModifier modifier;
    using (var plugin = FalloutPlugin.Open(path)) modifier = FalloutImageSpaceModifierReader.Read(plugin.Records.Single(record => record.Signature == "IMAD"));
    var sunlightModifier = modifier with
    {
        Animated = true,
        Duration = 2,
        Multiply = Enumerable.Range(0, 21).Select(index => index == 11
            ? new FalloutImageFloatKey[] { new(0, 2), new(1, 4) } : []).ToArray(),
        Add = Enumerable.Range(0, 21).Select(_ => Array.Empty<FalloutImageFloatKey>()).ToArray(),
        Effects = new Dictionary<string, FalloutImageFloatKey[]>(),
        Tint = [],
        Fade = []
    };
    var sunlightState = new FalloutImageSpaceState();
    sunlightState.Apply(sunlightModifier);
    sunlightState.Advance(1);
    var sunlightFrame = sunlightState.Compose(classic, sunlightOwned: true);
    Require(MathF.Abs(sunlightFrame.SunlightDimmer - classic.RawTraits[11] * 3) < .000001f &&
        !sunlightFrame.UnboundChannels.Any(value => value.EndsWith("/11IAD", StringComparison.Ordinal)) &&
        sunlightState.Compose(classic).UnboundChannels.Any(value => value.EndsWith("/11IAD", StringComparison.Ordinal)),
        "Sunlight composition lost its modifier clock or hid the absence of an actual light consumer.");
    Require(sunlightState.Advance(1).Count == 1 && sunlightState.Compose(classic).SunlightDimmer == classic.RawTraits[11],
        "Expired sunlight modifier did not restore the base light value.");
    var sunlightWeather = new[] { new FalloutWeatherImageModifier(0, sunlightModifier with { Animated = false }, .25f),
        new FalloutWeatherImageModifier(1, null, .75f) };
    Require(MathF.Abs(sunlightState.Compose(classic, weather: sunlightWeather, sunlightOwned: true).SunlightDimmer -
        classic.RawTraits[11] * 1.25f) < .000001f,
        "Source weather strengths did not reach the independently composed sunlight channel.");
    var skyModifier = sunlightModifier with
    {
        Animated = false,
        Multiply = Enumerable.Range(0, 21).Select(index => index == 8
            ? new FalloutImageFloatKey[] { new(0, .93f), new(1, .8f) } : []).ToArray(),
    };
    var skyState = new FalloutImageSpaceState();
    var skyWeather = new[] { new FalloutWeatherImageModifier(4, skyModifier, .3f),
        new FalloutWeatherImageModifier(1, skyModifier, .7f) };
    var skyFrame = skyState.Compose(classic, weather: skyWeather, skyOwned: true);
    Require(MathF.Abs(skyFrame.SkyScale - classic.RawTraits[8] * .93f) < .000001f &&
        !skyFrame.UnboundChannels.Any(value => value.EndsWith("/8IAD", StringComparison.Ordinal)) &&
        skyState.Compose(classic, weather: skyWeather).UnboundChannels.Any(value => value.EndsWith("/8IAD", StringComparison.Ordinal)),
        "Weather sky scale was duplicated across slots or hid a missing sky consumer.");
    skyState.Apply(skyModifier with { Animated = true });
    skyState.Advance(1);
    Require(MathF.Abs(skyState.Compose(classic, skyOwned: true).SkyScale - classic.RawTraits[8] * .865f) < .000001f,
        "Sky scale lost the independent animated modifier clock.");
    var bright = classic with { RawTraits = [.5f, 3, .. classic.RawTraits[2..5], .9f, 1.5f, .25f, .. classic.RawTraits[8..]] };
    var hazy = skyModifier with { Multiply = Enumerable.Range(0, 21).Select(index => index is 6 or 7 ? new FalloutImageFloatKey[] { new(0, 2) } : []).ToArray() };
    var eyeFrame = new FalloutImageSpaceState().Compose(bright, weather: [new(0, hazy, .5f), new(1, null, .5f)]);
    Require(eyeFrame.Eye == new FalloutEyeResponse(.5f, 3, .9f, 2.25f, .375f) && eyeFrame.UnboundChannels.Count == 0 &&
        eyeFrame.Eye.Kept(0) == 1 && MathF.Abs(eyeFrame.Eye.Kept(2) - .25f) < .000001f,
        "A place's own glow and eye adaptation, or what the weather makes of them, did not reach the picture.");
    var gradingBase = classic with { Cinematic = new Vector4(1, .25f, 2, 1) };
    var gradingModifier = modifier with
    {
        Animated = false,
        Multiply = Enumerable.Range(0, 21).Select(index => index switch
        {
            18 => new FalloutImageFloatKey[] { new(0, 3) },
            19 => new FalloutImageFloatKey[] { new(0, .5f) },
            _ => [],
        }).ToArray(),
        Add = Enumerable.Range(0, 21).Select(index => index switch
        {
            18 => new FalloutImageFloatKey[] { new(0, .125f) },
            19 => new FalloutImageFloatKey[] { new(0, .25f) },
            _ => [],
        }).ToArray(),
        Effects = new Dictionary<string, FalloutImageFloatKey[]>(),
        Tint = [],
        Fade = [],
    };
    var gradingState = new FalloutImageSpaceState();
    var gradingWeather = new[] { new FalloutWeatherImageModifier(4, gradingModifier, .3f),
        new FalloutWeatherImageModifier(1, gradingModifier, .7f) };
    var weatherGrading = gradingState.Compose(gradingBase, weather: gradingWeather);
    gradingState.Apply(gradingModifier);
    var activeGrading = gradingState.Compose(gradingBase);
    Require(MathF.Abs(weatherGrading.Cinematic.Y - .875f) < .000001f &&
        MathF.Abs(weatherGrading.Cinematic.Z - 1.25f) < .000001f &&
        activeGrading.Cinematic == weatherGrading.Cinematic,
        "Distinct IMAD18/19 multiply/add channels did not reach average luminance/contrast for both weather and active modifiers.");
    var state = new FalloutImageSpaceState();
    state.Apply(modifier);
    var blurModifier = modifier with
    {
        Form = new("Synthetic.esm", 0x882),
        Effects = new Dictionary<string, FalloutImageFloatKey[]> { ["BNAM"] = [new(0, 4), new(1, 0)] },
    };
    state.Apply(blurModifier);
    var capture = state.Compose(classic, presentationModifier: blurModifier with
    {
        Form = new("Synthetic.esm", 0x888),
        Effects = new Dictionary<string, FalloutImageFloatKey[]> { ["BNAM"] = [new(0, 6)] },
    });
    Require(capture.BlurRadius == 6 && capture.Active.Count == 3 && state.Active.Count == 2 && state.Compose(classic).BlurRadius == 4,
        "Temporary menu composition mutated the saved gameplay modifier owner.");
    state.Apply(blurModifier with
    {
        Form = new("Synthetic.esm", 0x883),
        Effects = new Dictionary<string, FalloutImageFloatKey[]> { ["BNAM"] = [new(0, 3)] }
    });
    Require(state.Compose(classic).BlurRadius == 4 && !state.Compose(classic).UnboundChannels.Any(value => value.EndsWith("/BNAM", StringComparison.Ordinal)),
        "Active blur modifiers summed instead of selecting the strongest source request.");
    state.Advance(1);
    Require(state.Compose(classic).BlurRadius == 3, "Animated blur did not yield to the stronger current modifier.");
    state.Remove(new("Synthetic.esm", 0x882));
    state.Remove(new("Synthetic.esm", 0x883));
    state.Apply(blurModifier with { Effects = new Dictionary<string, FalloutImageFloatKey[]> { ["VNAM"] = [new(0, 0.2f)] } });
    Require(state.Compose(classic).UnboundChannels.Any(value => value.EndsWith("/VNAM", StringComparison.Ordinal)),
        "Missing authoritative game time silently invented a double-vision phase.");
    var phase = new FalloutDoubleVisionPhase(3600, Math.Tau, "synthetic");
    var east = state.Compose(classic, 0, phase);
    var north = state.Compose(classic, 0.25f, phase);
    Require(east.DoubleVisionOffset == new Vector2(0.2f, 0) &&
        Vector2.Distance(north.DoubleVisionOffset, new(0, 0.2f)) < 0.000001f &&
        !north.UnboundChannels.Any(value => value.EndsWith("/VNAM", StringComparison.Ordinal)),
        "Double-vision rotation no longer follows the source global game hour.");
    state.Remove(blurModifier.Form);
    state.Apply(modifier);
    state.Advance(1);
    var frame = state.Compose(classic);
    Require(MathF.Abs(frame.Cinematic.Y - classic.Cinematic.Y * 3) < 0.000001f && frame.Cinematic.Z == classic.Cinematic.Z,
        "IMAD average luminance bound to a different cinematic channel in a legacy IMGS.");
    Require(frame.Fade == new Vector4(0.2f, 0.4f, 0.6f, 0.5f), "Fade did not use the modifier duration.");
    Require(state.Advance(1).Single().Form == modifier.Form && state.Compose(classic).Fade == Vector4.Zero,
        "Expired animated modifier retained a final color.");
    state.Apply(modifier with { Animated = false, Duration = 0.25f });
    state.Advance(25);
    Require(state.Active.Count == 1 && state.Compose(classic).Fade.W == 1, "Non-animated modifier used its ignored duration.");
    state.Remove(modifier.Form);
    Require(state.Active.Count == 0, "Remove left an active modifier.");
    BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(152), 2);
    WriteFixture();
    using var malformed = FalloutPlugin.Open(path);
    Expect<InvalidDataException>(() => FalloutImageSpaceModifierReader.Read(malformed.Records.Single(record => record.Signature == "IMAD")));
}
finally { Directory.Delete(directory, true); }
Console.WriteLine("OPENNV_IMAGE_MODIFIER_CONTRACT_OK extentCounts=true normalizedTime=true lifetime=true legacyCinematic=true fade=true projectionReference=true");

if (args is [var dataRoot, var cellHex, .. var modifierIds])
{
    RuntimeLiveContentSource.Configure(dataRoot, RuntimeLiveContentSource.FalloutNewVegasGame);
    using var source = RuntimeLiveContentSource.Current!;
    using var stack = FalloutPluginStack.Load(source.PluginSources);
    var selected = FalloutImageSpaceReader.ForCell(stack, stack.RuntimeFormKey(Convert.ToUInt32(cellHex, 16)))
        ?? throw new InvalidDataException("Selected owned CELL has no source image space.");
    Console.WriteLine($"OPENNV_OWNED_IMAGE_SPACE_SELECTED source={selected.Form} version={selected.FormVersion} " +
        $"cinematic={selected.Cinematic} tint={selected.Tint} sha256={selected.DnamSha256} pixelParity=unverified");
    var images = new List<FalloutImageSpace>();
    var unsupported = new List<string>();
    foreach (var record in stack.EffectiveRecords("IMGS"))
    {
        try { images.Add(FalloutImageSpaceReader.Read(record)); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException)
        {
            unsupported.Add($"{record.FormKey}: {error.Message}");
            Console.WriteLine($"OPENNV_OWNED_IMAGE_SPACE_DIVERGENCE {unsupported[^1]}");
        }
    }
    foreach (var group in images.GroupBy(value => (value.FormVersion, value.RawTraits.Length)))
        Console.WriteLine($"OPENNV_OWNED_IMAGE_SPACE_LAYOUT version={group.Key.FormVersion} traits={group.Key.Length} records={group.Count()}");
    Console.WriteLine($"OPENNV_OWNED_IMAGE_SPACE_AUDIT supported={images.Count} unsupported={unsupported.Count} selected={selected.Form} pixelParity=unverified");
    foreach (var id in modifierIds)
    {
        var modifier = FalloutImageSpaceModifierReader.Read(stack.GetEffective(stack.RuntimeFormKey(Convert.ToUInt32(id, 16))));
        Console.WriteLine($"OPENNV_OWNED_IMAD_SELECTED source={modifier.Form} animated={modifier.Animated} duration={modifier.Duration:R} " +
            $"editor={modifier.EditorId} scalarChannels={modifier.Multiply.Count + modifier.Add.Count + modifier.Effects.Count} tintKeys={modifier.Tint.Length} fadeKeys={modifier.Fade.Length} sha256={modifier.SourceSha256}");
        foreach (var (channel, keys) in modifier.Effects.Where(pair => pair.Value.Any(key => key.Value != 0)))
            Console.WriteLine($"OPENNV_OWNED_IMAD_EFFECT source={modifier.Form} channel={channel} keys={string.Join(';', keys.Select(key => $"{key.Time:R}:{key.Value:R}"))}");
    }
    var admitted = 0;
    var unknown = 0;
    foreach (var record in stack.EffectiveRecords("IMAD"))
    {
        try
        {
            _ = FalloutImageSpaceModifierReader.Read(record);
            admitted++;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException)
        {
            unknown++;
            Console.WriteLine($"OPENNV_OWNED_IMAD_DIVERGENCE source={record.FormKey} error={error.Message}");
        }
    }
    Console.WriteLine($"OPENNV_OWNED_IMAD_AUDIT decoded={admitted} unsupported={unknown} visualParity=unverified");
}

static void Require(bool value, string message)
{
    if (!value) throw new InvalidOperationException(message);
}
static void Expect<T>(Action action) where T : Exception
{
    try { action(); } catch (T) { return; }
    throw new InvalidOperationException($"Expected {typeof(T).Name}.");
}

static byte[] Floats(params float[] values) => values.SelectMany(BitConverter.GetBytes).ToArray();
static byte[] Field(string signature, byte[] data)
{
    var bytes = new byte[data.Length + 6];
    if (signature.EndsWith("IAD", StringComparison.Ordinal))
    {
        bytes[0] = byte.Parse(signature[..^3]);
        "IAD"u8.CopyTo(bytes.AsSpan(1));
    }
    else System.Text.Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
    BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(4), checked((ushort)data.Length));
    data.CopyTo(bytes, 6);
    return bytes;
}
static byte[] Record(string signature, uint form, byte[] data)
{
    var bytes = new byte[data.Length + 24];
    System.Text.Encoding.ASCII.GetBytes(signature).CopyTo(bytes, 0);
    BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(4), (uint)data.Length);
    BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(12), form);
    data.CopyTo(bytes, 24);
    return bytes;
}
