using System.Collections.Concurrent;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Diagnostics;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Everything that stands in a country — houses, lorries, pylons, rocks, trees — wherever the full world does not reach. All of it is put up
/// once, behind the loading screen, whole and out to the horizon, and stays: there is no distance at which anything appears, changes its shape
/// or goes. A country has hundreds of thousands of things but only a few thousand kinds of them, so the card holds each kind once.
/// </summary>
internal sealed partial class RuntimeNativeExteriorStandIns : Node3D
{
    // What was read of one square of the country.
    private readonly record struct Placed(string Kind, NativeFarModel Model, FalloutFormKey Reference, bool Ordinary, Transform3D Place, FalloutFormKey? Light);
    private sealed record Listed((int X, int Y) At, Placed[] Things, NativeFarLamps.Placed[] Lamps);

    // Nobody sees the shadow of anything smaller, in metres.
    private const float LeastShade = .4f;
    // A world within another one shows the horizon of that other world, from the shipped far things, beyond this.
    private const float OwnReach = 820, Everywhere = 1e6f;
    // Squares are drawn in blocks of so many on a side: small enough to leave out what lies behind the eye, large enough to need few draws.
    private const int BlockSide = 8;
    private const int SquaresToARead = 16, ThingsToACheck = 300;
    private static readonly HashSet<string> Kinds =
    [
        "STAT", "SCOL", "TREE", "ACTI", "FURN", "CONT", "DOOR", "TACT", "TERM", "LIGH", "MSTT",
        "MISC", "WEAP", "AMMO", "ARMO", "ALCH", "INGR", "BOOK", "NOTE", "KEYM", "IMOD", "CMNY", "CHIP", "CCRD"
    ];

    private FalloutPluginStack _records = null!;
    private RuntimeLiveContentSource _source = null!;
    private FalloutFormKey _world;
    private float _units;
    private Func<FalloutFormKey, bool, bool> _stands = null!;
    private Func<FalloutFormKey, Func<float[]>> _emittance = null!;
    private Lazy<ILookup<(int X, int Y), (FalloutPlacedReference Reference, FalloutBaseObjectDefinition Base)>> _persistent = null!;
    // A card takes only so many pictures in one stack, so those of unevenness have one of their own.
    private NativeFarPictures _pictures = null!, _reliefs = null!;
    private NativeFarMirrors _mirrors = null!;
    private ShaderMaterial _solid = null!, _leaves = null!, _film = null!, _veil = null!;
    private readonly Dictionary<string, NativeFarModel> _models = new(StringComparer.OrdinalIgnoreCase);
    private readonly List<NativeFarThing> _things = [];
    private readonly Dictionary<(int X, int Y), List<NativeFarThing>> _blocks = [];
    private readonly List<NativeFarCrowd> _crowds = [];
    private readonly HashSet<NativeFarCrowd> _changed = [];
    private Queue<(int X, int Y)> _toRead = new();
    private readonly Queue<NativeFarModel> _toMake = new();
    private readonly ConcurrentQueue<Listed> _listed = new();
    private readonly CancellationTokenSource _cancellation = new();
    private readonly SortedDictionary<string, string> _left = new(StringComparer.OrdinalIgnoreCase);
    private NativeRayWorld _rays = null!;
    private NativeFarLamps _lamps = null!;
    // How far the lamp of a model hangs from the point the model stands on.
    private readonly ConcurrentDictionary<string, Vector3> _hangs = new(StringComparer.OrdinalIgnoreCase);
    private bool _whole;
    private int _working, _checked, _faults;

    /// <summary>Whether what stands on the horizon belongs to this world, so that nothing shipped is needed.</summary>
    internal bool WholeHorizon { get; private set; }
    /// <summary>How far from the eye our own things stand; the shipped ones stand beyond.</summary>
    internal float Reach => WholeHorizon ? Everywhere : OwnReach;
    internal bool Busy => !_whole;
    private bool Uploading => _pictures.Stack is null || _pictures.Waiting || _reliefs.Stack is null || _reliefs.Waiting;
    /// <summary>Every kind of thing that stands somewhere in the country.</summary>
    internal IReadOnlyList<NativeFarThing> Everything => _things;
    internal IEnumerable<NativeFarModel> EveryKind => _models.Values.Where(model => model.Shape is not null);
    internal object State => new
    {
        squaresToRead = _toRead.Count,
        things = _things.Count,
        shown = _crowds.Sum(crowd => crowd.Count),
        kinds = _models.Count,
        crowds = _crowds.Count,
        pictures = _pictures.Count,
        reliefs = _reliefs.Count,
        lamps = _lamps.Count,
        waiting = _working + _listed.Count + _toMake.Count,
        faults = _faults,
        leftOut = _left.ToArray()
    };

    /// <param name="ownHorizon">Whether what stands on the horizon belongs to this world, and not to the one it is a part of.</param>
    /// <param name="stands">Whether a reference stands in the world now, given whether the records alone would have it stand.</param>
    /// <param name="light">Makes the light of a lamp at a place.</param>
    internal void Configure(FalloutPluginStack records, RuntimeLiveContentSource source, FalloutFormKey world, bool ownHorizon, FalloutFormKey persistentCell, float units,
        Func<FalloutFormKey, bool, bool> stands, Func<FalloutFormKey, Func<float[]>> emittance,
        Func<FalloutPlacedReference, FalloutBaseObjectDefinition, Transform3D, RuntimeNativePlacedLight> light, NativeRayWorld rays)
    {
        AddChild(_lamps = new(stands, light));
        Name = "ExteriorStandIns";
        _records = records;
        _source = source;
        _world = world;
        _units = units;
        _rays = rays;
        (_stands, _emittance) = (stands, emittance);
        WholeHorizon = ownHorizon;
        (_pictures, _reliefs, _mirrors) = (new(Bytes, first: 2048), new(Bytes, first: 2048), new(Bytes));
        _solid = Paint(_solidShader ??= NativeShare.Share(new Shader { Code = Lit("depth_draw_opaque", mixed: false) }), "Far things");
        _leaves = Paint(_leavesShader ??= NativeShare.Share(new Shader { Code = Lit("depth_draw_always", mixed: true) }), "Far leaves");
        _film = Paint(_filmShader ??= NativeShare.Share(new Shader { Code = Lit("depth_draw_never", mixed: true) }), "Far films");
        _veil = Paint(_veilShader ??= NativeShare.Share(new Shader { Code = Veil() }), "Far lights");
        _persistent = new(() =>
        {
            var scene = FalloutCellSceneReader.Read(records, persistentCell);
            return scene.References.ToLookup(reference => ((int)MathF.Floor(reference.Position[0] / 4096), (int)MathF.Floor(reference.Position[1] / 4096)),
                reference => (reference, scene.BaseObjects[reference.Base]));
        });
        _toRead = new(FalloutExteriorGrid.Extent(records, world));
    }

    private byte[]? Bytes(string path) => _source.TryRead(path, null, out var bytes, out _) ? bytes : null;

    private static ShaderMaterial Paint(Shader shader, string name) => NativeShare.Share(new ShaderMaterial { Shader = shader, ResourceName = name });

    private ShaderMaterial PaintFor(FarPaint paint) => paint switch { FarPaint.Solid => _solid, FarPaint.Leaves => _leaves, FarPaint.Film => _film, _ => _veil };

    /// <summary>Goes on with loading the country. Once all of it is there it is put up in one go.</summary>
    internal void Load()
    {
        if (_whole) return;
        while (_listed.TryDequeue(out var listed)) Settle(listed);
        Send();
        try
        {
            if ((_pictures.Waiting || _pictures.Stack is null) && _pictures.Advance(out _)) foreach (var paint in new[] { _solid, _leaves, _film, _veil }) paint.SetShaderParameter("pictures", _pictures.Stack!);
            if ((_reliefs.Waiting || _reliefs.Stack is null) && _reliefs.Advance(out _)) foreach (var paint in new[] { _solid, _leaves, _film }) paint.SetShaderParameter("reliefs", _reliefs.Stack!);
        }
        catch (Exception error) { Fault("publish", error); }
        if (Volatile.Read(ref _working) == 0 && _listed.IsEmpty && _toMake.Count == 0 && _toRead.Count == 0 && !Uploading) PutUp();
    }

    private void PutUp()
    {
        _mirrors.Finish();
        if (_mirrors.Stack is { } mirrors) foreach (var paint in new[] { _solid, _leaves, _film }) paint.SetShaderParameter("mirrors", mirrors);
        foreach (var block in _blocks.Values)
            foreach (var kind in block.Where(thing => thing.Model.Shape is not null).GroupBy(thing => thing.Model))
            {
                NativeFarThing[] things = [.. kind];
                var crowd = new NativeFarCrowd(this, things, LightNow);
                foreach (var thing in things) thing.Crowd = crowd;
                _crowds.Add(crowd);
            }
        foreach (var thing in _things) Shade(thing);
        _blocks.Clear();
        _whole = true;
    }

    /// <summary>Follows what the game does to things that nobody is near, and the light of the hour.</summary>
    internal void Follow()
    {
        if (!_whole) return;
        Recheck();
        Relight();
        _lamps.Follow();
        foreach (var crowd in _changed) crowd.Stand(LightNow);
        _changed.Clear();
    }

    // Things that glow in the colour of their region at this hour, or of some lamp. The first one is for all that keep their own.
    private static readonly Vector3 OwnLight = -Vector3.One;
    private readonly List<(Func<float[]>? Now, Vector3 Color)> _lights = [(null, OwnLight)];
    private readonly Dictionary<FalloutFormKey, int> _lightPlaces = [];
    private const float LightStep = .01f;

    private Vector3 LightNow(int light) => _lights[light].Color;

    private int LightOf(FalloutFormKey? source)
    {
        if (source is not { } light) return 0;
        if (_lightPlaces.TryGetValue(light, out var known)) return known;
        try
        {
            _lights.Add((_emittance(light), OwnLight));
            return _lightPlaces[light] = _lights.Count - 1;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException)
        {
            Fault(light.ToString(), error);
            return _lightPlaces[light] = 0;
        }
    }

    // They change so slowly that nobody sees the steps.
    private void Relight()
    {
        for (var at = 1; at < _lights.Count; at++)
        {
            var (now, color) = _lights[at];
            var rgb = now!();
            var next = new Vector3(rgb[0], rgb[1], rgb[2]);
            if ((next - color).Abs()[(int)(next - color).Abs().MaxAxisIndex()] < LightStep) continue;
            _lights[at] = (now, next);
            foreach (var thing in _things) if (thing.Light == at && thing.Crowd is { } crowd) _changed.Add(crowd);
        }
    }

    // Everything is sent for at once, with all hands.
    private void Send()
    {
        while (_working < FalloutContentWorkers.Concurrency * 2)
            if (_toMake.TryDequeue(out var model)) Work(model.Path, token => Make(model, token));
            else if (_toRead.TryPeek(out var next))
            {
                var squares = Enumerable.Range(0, Math.Min(SquaresToARead, _toRead.Count)).Select(_ => _toRead.Dequeue()).ToArray();
                Work($"square {next}", token =>
                {
                    foreach (var square in squares)
                    {
                        token.ThrowIfCancellationRequested();
                        _listed.Enqueue(Read(square));
                    }
                });
            }
            else return;
    }

    private void Work(string what, Action<CancellationToken> job)
    {
        Interlocked.Increment(ref _working);
        var token = _cancellation.Token;
        _ = FalloutContentWorkers.Run(() =>
        {
            job(token);
            return true;
        }, token).ContinueWith(task =>
        {
            if (task.IsFaulted) Fault(what, task.Exception!.GetBaseException());
            Interlocked.Decrement(ref _working);
        }, TaskScheduler.Default);
    }

    private Listed Read((int X, int Y) square)
    {
        var placed = _persistent.Value[square];
        if (FalloutExteriorGrid.CellAt(_records, _world, square) is { } cell)
        {
            try
            {
                var scene = FalloutCellSceneReader.Read(_records, cell);
                placed = placed.Concat(scene.References.Select(reference => (reference, scene.BaseObjects[reference.Base])));
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException) { Fault(cell.ToString(), error); }
        }
        List<Placed> things = [];
        List<NativeFarLamps.Placed> lamps = [];
        foreach (var (reference, known) in placed)
        {
            var place = new Transform3D(
                GamebryoCoordinate.ConvertReferenceEuler(new(reference.RotationRadians[0], reference.RotationRadians[1], reference.RotationRadians[2]), reference.Scale),
                GamebryoCoordinate.ConvertVector(new(reference.Position[0], reference.Position[1], reference.Position[2])) * _units);
            if (known.Light is not null) lamps.Add(new(reference, known, known.ModelPath is { } fitting ? place.TranslatedLocal(_hangs.GetOrAdd(fitting, Hangs)) : place));
            if (known.ModelPath is not { } model || !Kinds.Contains(known.Signature) || model.Contains("marker", StringComparison.OrdinalIgnoreCase)) continue;
            var tree = model.EndsWith(".spt", StringComparison.OrdinalIgnoreCase);
            var kind = tree ? $"{known.FormKey}#{RuntimeNativeSpeedTree.SeedOf(_records, known.FormKey, reference.FormKey)}" : model;
            things.Add(new(kind, new(model, tree, known.FormKey, reference.FormKey), reference.FormKey,
                FalloutCellSceneReader.StandsByItself(reference), place, reference.Emittance));
        }
        return new(square, [.. things], [.. lamps]);
    }

    private Vector3 Hangs(string model)
    {
        try
        {
            return _source.TryRead(model, null, out var bytes, out _) ? RuntimeNativePlacedLightBuilder.RestingAttachment(FalloutNifFile.Read(bytes), _units) : Vector3.Zero;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException)
        {
            Fault(model, error);
            return Vector3.Zero;
        }
    }

    /// <summary>A square of the country has been read. Whatever stands in it and has not been met before is made next.</summary>
    private void Settle(Listed listed)
    {
        foreach (var lamp in listed.Lamps)
            try { _lamps.Put(lamp); }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException) { Fault(lamp.Reference.FormKey.ToString(), error); }
        if (listed.Things.Length == 0) return;
        var at = ((int)MathF.Floor((float)listed.At.X / BlockSide), (int)MathF.Floor((float)listed.At.Y / BlockSide));
        if (!_blocks.TryGetValue(at, out var block)) _blocks.Add(at, block = []);
        foreach (var placed in listed.Things)
        {
            if (!_models.TryGetValue(placed.Kind, out var model))
            {
                _models.Add(placed.Kind, model = placed.Model);
                _toMake.Enqueue(model);
            }
            var thing = new NativeFarThing(model, placed.Reference, placed.Ordinary, placed.Place,
                NativeExteriorDetailBlend.Beside(listed.At, placed.Place.Origin, FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits * _units), LightOf(placed.Light))
            { Stands = _stands(placed.Reference, placed.Ordinary) };
            block.Add(thing);
            _things.Add(thing);
        }
    }

    private void Make(NativeFarModel model, CancellationToken cancellation)
    {
        if (model.Tree)
        {
            var (tree, shade) = RuntimeNativeSpeedTree.FarShape(_records, _source, model.Form, model.First, model.Path, _units);
            if (shade.Length != 0) NativeRayShape.Attach(tree, shade, [.. Enumerable.Range(0, shade.Length)]);
            Hand(tree);
            return;
        }
        if (!_source.TryRead(model.Path, null, out var bytes, out _)) throw new FileNotFoundException("The model is missing.");
        var parts = new List<NativeFarMesh.Part>();
        foreach (var surface in RuntimeNativeNifMeshBuilder.FarSurfaces(FalloutNifFile.Read(bytes), _units))
        {
            cancellation.ThrowIfCancellationRequested();
            if (surface.Look.Picture.Length == 0) parts.Add(new(surface, 0, 0, 0, 0, 0));
            else if (_pictures.Take(surface.Look.Picture, holes: surface.Look is { Bright: false } look && (look.Cut > 0 || look.Paint != FarPaint.Solid)) is > 0 and var picture) parts.Add(new(surface, picture, Place(_reliefs, surface.Look.Relief), Place(_pictures, surface.Look.Glow),
                surface.Look.Mirror is { } mirror ? _mirrors.Take(mirror.Surroundings) : 0, Place(_pictures, surface.Look.Mirror?.Mask)));
        }
        if (parts.Count == 0) return;
        var mesh = NativeFarMesh.Of(parts, PaintFor, grown: model.Path.Contains(@"\landscape\", StringComparison.OrdinalIgnoreCase));
        var (points, corners) = NativeFarMesh.Shade(parts);
        NativeRayShape.Attach(mesh, points, corners);
        Hand(mesh);

        void Hand(ArrayMesh made)
        {
            var bounds = made.GetAabb();
            (model.Solid, model.Extent, model.Shape) = (NativeRayShape.Of(made), Enumerable.Range(0, 8).Max(corner => bounds.GetEndpoint(corner).Length()), made);
        }
    }

    private static int Place(NativeFarPictures stack, string? picture) => picture is null ? 0 : Math.Max(0, stack.Take(picture));

    /// <summary>Has something keep the sun away for as long as it stands.</summary>
    private void Shade(NativeFarThing thing)
    {
        if (!NativeRayScene.Supported || thing.Model.Solid is not { } solid || thing.Extent < LeastShade || thing.Stands == thing.Shade is not null) return;
        if (thing.Shade is { } standing)
        {
            _rays.Leave(standing);
            thing.Shade = null;
        }
        else thing.Shade = _rays.Stand(solid, thing.Place, NativeRayScene.Standing);
    }

    // A quest may raise or clear a thing while nobody is near it. A few of them are looked over in each frame.
    private void Recheck()
    {
        for (var turn = Math.Min(ThingsToACheck, _things.Count); turn > 0; turn--)
        {
            var thing = _things[_checked++ % _things.Count];
            var stands = _stands(thing.Reference, thing.Ordinary);
            if (stands == thing.Stands) continue;
            thing.Stands = stands;
            if (thing.Crowd is { } crowd) _changed.Add(crowd);
            Shade(thing);
        }
    }

    private static Shader? _solidShader, _leavesShader, _filmShader, _veilShader;

    // What both kinds of surfaces share: where they stand, how they dissolve and what their mesh says about them.
    private static readonly string Common = $$"""
        uniform sampler2DArray pictures : filter_linear_mipmap_anisotropic, repeat_enable;
        {{NativeNifMaterialEnvironment.ShaderSource}}
        {{RetailVertexFog.ShaderSource}}
        {{NativeExteriorDetailBlend.NearDeclarations}}
        varying flat float picture; varying flat float relief; varying flat float glow; varying flat float cut; varying flat float both; varying flat float bright;
        varying flat vec4 shine; varying flat vec3 emitted;
        varying float source_fog_factor;
        float place_of(vec2 bytes, out float mark) {
            float high = floor(bytes.y * 255.0 + 0.5); mark = step(128.0, high);
            return floor(bytes.x * 255.0 + 0.5) + (high - mark * 128.0) * 256.0;
        }
        vec4 seen_at(vec2 uv, float place) { return place > 0.5 ? texture(pictures, vec3(uv, place)) : vec4(1.0); }
        {{NativeLeafGaps.ShaderSource}}
        bool is_hole(float alpha, vec2 uv, vec3 spot, bool mixes) {
            return cut > 0.0 && alpha < (picture > 0.5 ? leaf_least(cut, textureQueryLod(pictures, uv).x, textureSize(pictures, 0).xy, spot, mixes) : cut);
        }
        """;
    private const string CommonVertex = $$"""
        {{NativeExteriorDetailBlend.NearVertex}}
        float none, lying, always;
        picture = place_of(CUSTOM0.xy, none); relief = place_of(CUSTOM1.xy, lying); glow = place_of(CUSTOM1.zw, always); bright = always; cut = CUSTOM0.z; both = step(0.2, mod(CUSTOM0.w, 0.6));
        shine = CUSTOM2; emitted = (CUSTOM0.w > 0.5 && INSTANCE_CUSTOM.y >= 0.0 ? INSTANCE_CUSTOM.yzw : CUSTOM3.rgb) * CUSTOM3.a * CUSTOM3.a * STRONGEST;
        if (bright > 0.5 && emitted == vec3(0.0)) emitted = vec3(1.0);
        source_fog_factor = owned_vertex_fog(MODELVIEW_MATRIX * vec4(VERTEX, 1.0), PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units());
        // All its corners in one place leave nothing to draw.
        if (opennv_detail_far <= 0.0) VERTEX = vec3(0.0);
        // What lies on something else is drawn a little nearer to the eye, on the very same dots, so neither shows through the other.
        POSITION = PROJECTION_MATRIX * vec4((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz * (lying > 0.5 ? 0.997 : 1.0), 1.0);
        """;
    private static readonly string Strongest = $"const float STRONGEST = {NativeFarMesh.StrongestLight:F1};";

    // What light falls on. It is either there or not, or mixed with what lies behind it.
    private static string Lit(string depth, bool mixed)
    {
        var code = new System.Text.StringBuilder($$"""
            shader_type spatial;
            render_mode cull_disabled, {{depth}}, ambient_light_disabled;
            uniform sampler2DArray reliefs : filter_linear_mipmap_anisotropic, repeat_enable;
            uniform samplerCubeArray mirrors : filter_linear_mipmap;
            {{Strongest}}
            {{Common}}
            {{RetailLighting.ShineSource}}
            // Keep the two packed mesh channels flat across a triangle. Expanding them to
            // four varyings overflows the spatial shader's limit on detailed exteriors.
            varying float shines; varying flat vec2 mirror_data;
            void vertex() {
                {{CommonVertex}}
                mirror_data = UV2;
            }
            void fragment() {
                if (!FRONT_FACING && both < 0.5 || opennv_detail_hidden(FRAGCOORD.xy)) discard;
                vec4 seen = seen_at(UV, picture); float solid = seen.a * COLOR.a;
                if (is_hole(solid, UV, (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz, {{(mixed ? "true" : "false")}})) discard;
                shines = 1.0; vec3 mapped = vec3(0.0, 0.0, 1.0);
                if (relief > 0.0) {
                    vec4 uneven = texture(reliefs, vec3(UV, relief)); mapped = uneven.rgb * 2.0 - 1.0; vec3 bent = normalize(mapped);
                    NORMAL = normalize(TANGENT * bent.x + BINORMAL * bent.y + NORMAL * bent.z); shines = uneven.a;
                }
                owned_unevenness = owned_uneven(NORMAL, mapped);
                vec3 base = seen.rgb * COLOR.rgb;
                vec3 mirrored = vec3(0.0);
                float mirror = floor(abs(mirror_data.y) + 0.0005);
                float mirror_lit = step(mirror_data.y, 0.0);
                if (mirror > 0.5) {
                    float mirror_mask = floor(mirror_data.x + 0.5);
                    float mirror_strength = fract(abs(mirror_data.y) + 0.0005) * {{NativeFarMesh.StrongestMirror:F1}};
                    vec3 toward = normalize((INV_VIEW_MATRIX * vec4(reflect(-normalize(VIEW), NORMAL), 0.0)).xyz);
                    mirrored = texture(mirrors, vec4(toward, mirror - 1.0)).rgb * mirror_strength * (mirror_mask > 0.5 ? texture(pictures, vec3(UV, mirror_mask)).r : shines);
                }
                ALBEDO = (base + mirrored * mirror_lit) * (1.0 - bright); FOG = vec4(owned_environment_fog_color(), source_fog_factor);
                EMISSION = ALBEDO * owned_environment_ambient() * owned_sky_open(FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz) + base * emitted * seen_at(UV, glow).rgb + mirrored * (1.0 - mirror_lit);
                {{(mixed ? "ALPHA *= solid;" : "")}}
            }
            """);
        RetailLighting.AppendDiffuseLightFunction(code);
        RetailLighting.AddShine(code, "shine.rgb * shines", $"max(shine.a * {NativeNifFarLook.NarrowestShine:F1}, 1.0)");
        return code.ToString();
    }

    // What can be seen through either covers a part of what lies behind it or merely adds its light to that.
    private static string Veil() => $$"""
        shader_type spatial;
        render_mode unshaded, fog_disabled, cull_disabled, depth_draw_never, blend_premul_alpha;
        {{Strongest}}
        {{Common}}
        {{FalloutNifAngleFalloff.ShaderSource}}
        {{NativeNifBillboard.FacingSource}}
        varying float fullness;
        void vertex() {
            int way = int(CUSTOM1.z * 255.0 + 0.5) - 1;
            if (way >= 0) {
                mat4 middle = MODEL_MATRIX; middle[3] = MODEL_MATRIX * vec4(VERTEX, 1.0);
                mat4 facing = inverse(MODEL_MATRIX) * owned_billboard_facing(middle, INV_VIEW_MATRIX, way);
                VERTEX = (facing * vec4(UV2.x, 0.0, -UV2.y, 1.0)).xyz; NORMAL = normalize(facing[1].xyz);
            }
            {{CommonVertex}}
            vec3 toward = normalize((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz);
            fullness = COLOR.a * owned_angle_opacity(dot(toward, normalize(mat3(MODELVIEW_MATRIX) * NORMAL)), shine);
        }
        void fragment() {
            if (!FRONT_FACING && both < 0.5 || opennv_detail_hidden(FRAGCOORD.xy)) discard;
            vec4 seen = seen_at(UV, picture); float solid = seen.a * fullness;
            if (is_hole(solid, UV, vec3(0.0), true)) discard;
            bool adds = relief > 0.5 && relief < 1.5;
            vec3 color = seen.rgb * COLOR.rgb * emitted;
            if (relief > 1.5) { color = mix(color, vec3(1.0), clamp(source_fog_factor * 1.5, 0.0, 1.0)); solid = 1.0 - (color.r + color.g + color.b) / 3.0; color = vec3(0.0); }
            ALBEDO = (adds ? color * (1.0 - source_fog_factor) : mix(color, relief > 1.5 ? vec3(0.0) : owned_environment_fog_color(), source_fog_factor)) * solid;
            ALPHA = adds ? 0.0 : solid;
        }
        """;

    private void Fault(string what, Exception error)
    {
        Interlocked.Increment(ref _faults);
        lock (_left)
        {
            if (_left.ContainsKey(what)) return;
            _left[what] = error.Message;
        }
        GD.PushError($"OPENNV_STAND_IN_DIVERGENCE source={what}: {error.Message}");
    }

    internal void Stop() => _cancellation.Cancel();
    public override void _Notification(int what)
    {
        if (what == NotificationPredelete)
        {
            Stop();
            _pictures?.Dispose();
            _reliefs?.Dispose();
            _mirrors?.Dispose();
        }
    }
}
