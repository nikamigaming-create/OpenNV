using System.Buffers.Binary;
using System.Collections.Concurrent;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Everything of some size — houses, lorries, pylons, rocks, trees — standing where the full world does not reach yet. Each one is made from
/// the thing itself, dissolves in at a distance that suits its size and hands over to the full thing dot for dot, so nothing appears from
/// nowhere. A country has hundreds of thousands of things but only a few thousand kinds of them, so every kind is put on the card once, all of
/// them stay there, and what is in view is no more than a list of places. Until the whole country is there, the shipped far things stand
/// farther out.
/// </summary>
internal sealed partial class RuntimeNativeExteriorStandIns : Node3D
{
    // What was read of one square of the country.
    private readonly record struct Placed(string Kind, NativeFarModel Model, FalloutFormKey Reference, bool Ordinary, Transform3D Place, float Radius, bool Landmark);
    private sealed record Listed((int X, int Y) At, Placed[] Things);

    private struct Thing
    {
        internal NativeFarModel Model;
        internal FalloutFormKey Reference;
        /// <summary>Nothing in the records themselves ever takes it away. Whether it stands is up to the game all the same.</summary>
        internal bool Ordinary;
        internal bool Stands;
        internal Transform3D Place;
        internal float Scale, Reach, ShadeReach;
        /// <summary>What it keeps the sun away with, while it is near enough for that.</summary>
        internal NativeRayScene.Piece? Shade;
    }

    /// <param name="Things">Those that are seen from farthest away come first.</param>
    private sealed record Square((int X, int Y) At, Thing[] Things)
    {
        internal float Reach { get; } = Things[0].Reach;
    }

    // A thing is worth drawing until it is about nine dots of the picture across, and its shadow until about twenty.
    private const float ReachPerRadius = 200, ShadePerRadius = 90;
    // How far our own things reach before the whole country is there, and how fast they take over the rest of it.
    private const float FirstReach = 820, TakeOverMetresPerSecond = 2500;
    private const float ArriveSeconds = .8f;
    // How far the eye moves before it is asked again what is around it, and how much farther than that is loaded before anybody sets off.
    private const float Step = 16, Ahead = 180;
    // What is in view is chosen with something to spare, and again once the eye has used up a part of that.
    private const float SpareMetres = 8, SpareAngle = .26f, Moved = 4, Turned = .09f;
    private const int SquaresToARead = 16, SquaresToACheck = 8;
    private static readonly HashSet<string> Kinds = ["STAT", "SCOL", "TREE", "ACTI", "FURN", "CONT", "DOOR", "TACT", "TERM", "LIGH"];

    private FalloutPluginStack _records = null!;
    private RuntimeLiveContentSource _source = null!;
    private FalloutFormKey _world;
    private float _units, _nearest, _span;
    private bool _ownHorizon;
    private Func<FalloutFormKey, bool, bool> _stands = null!;
    private Lazy<ILookup<(int X, int Y), (FalloutPlacedReference Reference, FalloutBaseObjectDefinition Base)>> _persistent = null!;
    private readonly ConcurrentDictionary<FalloutFormKey, float> _radii = new();
    private NativeFarPictures _pictures = null!;
    private ShaderMaterial _look = null!;
    private readonly Dictionary<string, NativeFarModel> _models = new(StringComparer.OrdinalIgnoreCase);
    private readonly List<NativeFarModel> _standing = [], _arriving = [];
    private readonly List<Square> _country = [];
    private List<Square> _around = [];
    // What nobody has begun with yet, nearest first.
    private Queue<(int X, int Y)> _toRead = new();
    private readonly Queue<NativeFarModel> _toMake = new();
    private readonly ConcurrentQueue<Listed> _listed = new();
    private readonly ConcurrentQueue<NativeFarModel> _made = new();
    private readonly CancellationTokenSource _cancellation = new();
    private readonly SortedDictionary<string, string> _left = new(StringComparer.OrdinalIgnoreCase);
    private Vector3 _lookedFrom = new(float.PositiveInfinity, 0, 0);
    private NativeViewCone _chosenFor;
    private Vector4 _chosenEdges;
    private NativeRayScene? _rays;
    private bool _chooseAnew = true, _shadeAnew = true;
    private int _working, _checked, _faults, _things, _shown;

    /// <summary>How far from the eye our own things stand; the shipped ones stand beyond.</summary>
    internal float Reach { get; private set; } = FirstReach;
    /// <summary>Nothing shipped is needed any more.</summary>
    internal bool WholeHorizon => Reach >= _span;
    internal bool Busy => _working != 0 || !_listed.IsEmpty || _toMake.Count != 0 || Uploading;
    internal bool Uploading => !_made.IsEmpty || _pictures.Waiting;
    internal object State => new
    {
        squares = _country.Count,
        squaresToRead = _toRead.Count,
        reach = Reach,
        things = _things,
        shown = _shown,
        kinds = _models.Count,
        kindsStanding = _standing.Count,
        pictures = _pictures.Count,
        waiting = _working + _listed.Count + _toMake.Count + _made.Count,
        faults = _faults,
        leftOut = _left.ToArray()
    };

    /// <param name="ownHorizon">Whether what stands on the horizon belongs to this world, and not to the one it is a part of.</param>
    /// <param name="stands">Whether a reference stands in the world now, given whether the records alone would have it stand.</param>
    internal void Configure(FalloutPluginStack records, RuntimeLiveContentSource source, FalloutFormKey world, bool ownHorizon, FalloutFormKey persistentCell, float units, int radius,
        Func<FalloutFormKey, bool, bool> stands)
    {
        Name = "ExteriorStandIns"; _records = records; _source = source; _world = world; _units = units; _stands = stands;
        _nearest = NativeExteriorDetailBlend.Reach.Width(radius, FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits * units);
        _pictures = new(path => source.TryRead(path, null, out var bytes, out _) ? bytes : null, first: 2048);
        _look = NativeHold.Keep(new ShaderMaterial { Shader = _shader ??= NativeHold.Keep(new Shader { Code = Look() }), ResourceName = "Far things in one stack" });
        _persistent = new(() =>
        {
            var scene = FalloutCellSceneReader.Read(records, persistentCell);
            return scene.References.ToLookup(reference => ((int)MathF.Floor(reference.Position[0] / 4096), (int)MathF.Floor(reference.Position[1] / 4096)),
                reference => (reference, scene.BaseObjects[reference.Base]));
        });
        _toRead = new(FalloutExteriorGrid.Extent(records, world)); _ownHorizon = ownHorizon;
        var (west, east) = (_toRead.Min(square => square.X), _toRead.Max(square => square.X)); var (south, north) = (_toRead.Min(square => square.Y), _toRead.Max(square => square.Y));
        _span = new Vector2(east - west + 1, north - south + 1).Length() * FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits * units;
    }

    // The land goes along from place to place, and each has rays of its own.
    public override void _EnterTree() => (_rays, _shadeAnew) = (NativeRayScene.PlaceOf(this), true);

    public override void _ExitTree()
    {
        foreach (var square in _around) Unshade(square);
        _rays = null;
    }

    /// <summary>Goes on with loading the country, as far as this frame has time for it.</summary>
    internal void Load(Vector3 eye, bool loading)
    {
        if (Flat(eye - _lookedFrom) >= Step) LookAround(eye);
        while (_listed.TryDequeue(out var listed)) Settle(listed);
        while (Uploading && NativePublicationBudget.TryBegin(true, out var started))
        {
            try
            {
                if (_pictures.Waiting || _pictures.Stack is null) { if (_pictures.Advance(out _)) _look.SetShaderParameter("pictures", _pictures.Stack!); }
                else if (_made.TryDequeue(out var model)) Stand(model, loading);
            }
            catch (Exception error) { Fault("publish", error); }
            finally { NativePublicationBudget.Complete(started); }
        }
        Send(loading);
        Recheck();
    }

    // The shipped far things give way from near to far, dot for dot, once everything of our own is there to take their place.
    private void TakeOver(Vector3 eye, float seconds)
    {
        if (!_ownHorizon || WholeHorizon || _toRead.Count != 0 || Busy) return;
        Reach = Math.Min(_span, Reach + TakeOverMetresPerSecond * seconds);
        LookAround(eye);
    }

    /// <summary>Shows what is in view of an eye, or everything around a place while there is no eye.</summary>
    internal void Show(Vector3 eye, Camera3D? camera, float delta)
    {
        TakeOver(eye, delta);
        if (_arriving.RemoveAll(model => model.Arrive(delta / ArriveSeconds)) != 0 || _shadeAnew && _arriving.Count == 0) ShadeAround();
        var view = camera is null ? new NativeViewCone(eye, Vector3.Forward, MathF.PI) : NativeViewCone.Of(camera, SpareAngle);
        var edges = NativeExteriorDetailBlend.LoadedLand;
        if (!_chooseAnew && view.Eye.DistanceTo(_chosenFor.Eye) < Moved && view.Toward.AngleTo(_chosenFor.Toward) < Turned &&
            Mathf.IsEqualApprox(view.HalfAngle, _chosenFor.HalfAngle) && (edges - _chosenEdges).Abs()[(int)(edges - _chosenEdges).Abs().MaxAxisIndex()] < Moved) return;
        (_chosenFor, _chosenEdges, _chooseAnew) = (view, edges, false);
        Choose(view, camera is null ? NativeFarShape.DotsPerRadian : DotsPerRadian(camera));
    }

    private static float DotsPerRadian(Camera3D camera) => camera.GetViewport().UseXR || camera.Projection != Camera3D.ProjectionType.Perspective ? NativeFarShape.DotsPerRadian :
        camera.GetViewport().GetVisibleRect().Size.Y / 2 / MathF.Tan(Mathf.DegToRad(camera.Fov) / 2);

    private void Choose(in NativeViewCone view, float dotsPerRadian)
    {
        foreach (var square in _around)
        {
            var nearest = Away(square.At, view.Eye) - SpareMetres;
            if (nearest > Reach) continue;
            for (var at = 0; at < square.Things.Length; at++)
            {
                ref readonly var thing = ref square.Things[at];
                if (thing.Reach < nearest) break;
                if (!thing.Stands || !thing.Model.Ready) continue;
                var (stands, extent) = (thing.Place.Origin, thing.Model.Extent * thing.Scale);
                if (Flat(stands - view.Eye) > Math.Min(Reach, thing.Reach) + SpareMetres || !view.Meets(stands, extent) ||
                    NativeExteriorDetailBlend.Covered(new(stands.X, stands.Z), extent + SpareMetres)) continue;
                // As soon as nobody can tell the next simpler shape from this one it takes over.
                var stray = (stands.DistanceTo(view.Eye) - extent) / (dotsPerRadian * thing.Scale); var step = 0;
                while (step + 1 < NativeFarShape.Strays.Length && stray > NativeFarShape.Strays[step + 1]) step++;
                thing.Model.Add(thing.Place, thing.Reach, step);
            }
        }
        _shown = 0;
        foreach (var model in _standing) _shown += model.Show();
    }

    private static float Flat(Vector3 away) => MathF.Sqrt(away.X * away.X + away.Z * away.Z);

    private float Away((int X, int Y) square) => Away(square, _lookedFrom);

    private float Away((int X, int Y) square, Vector3 eye)
    {
        var side = FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits * _units;
        float left = square.X * side, top = -(square.Y + 1) * side;
        return Flat(new(Math.Max(Math.Max(left - eye.X, eye.X - left - side), 0), 0, Math.Max(Math.Max(top - eye.Z, eye.Z - top - side), 0)));
    }

    private bool IsAround(Square square) => Away(square.At) <= Math.Min(Reach, square.Reach) + Step + SpareMetres;

    private void LookAround(Vector3 eye)
    {
        var travelled = Flat(eye - _lookedFrom);
        _lookedFrom = eye; _shadeAnew = _chooseAnew = true;
        // Whoever turns up somewhere else wants that part of the country next.
        if (travelled > Ahead) _toRead = new(_toRead.OrderBy(Away));
        var before = _around; _around = _country.FindAll(IsAround);
        foreach (var square in before) if (!IsAround(square)) Unshade(square);
    }

    // Behind the loading screen everything that can be seen on the first stretch of the way is sent for, with all hands. The rest of the
    // country follows during play.
    private void Send(bool loading)
    {
        var hands = loading ? FalloutContentWorkers.Concurrency * 2 : Math.Max(1, FalloutContentWorkers.Concurrency / 2);
        while (_working < hands)
            if (_toMake.TryDequeue(out var model)) Work(model.Path, token => { Make(model, token); _made.Enqueue(model); });
            else if (_toRead.TryPeek(out var next) && (!loading || Away(next) <= FirstReach + Ahead))
            {
                var squares = Enumerable.Range(0, Math.Min(SquaresToARead, _toRead.Count)).Select(_ => _toRead.Dequeue()).ToArray();
                Work($"square {next}", token => { foreach (var square in squares) { token.ThrowIfCancellationRequested(); _listed.Enqueue(new(square, [.. Read(square)])); } });
            }
            else return;
    }

    private void Work(string what, Action<CancellationToken> job)
    {
        Interlocked.Increment(ref _working); var token = _cancellation.Token;
        _ = FalloutContentWorkers.Run(() => { job(token); return true; }, token).ContinueWith(task =>
        {
            if (task.IsFaulted) Fault(what, task.Exception!.GetBaseException());
            Interlocked.Decrement(ref _working);
        }, TaskScheduler.Default);
    }

    private IEnumerable<Placed> Read((int X, int Y) square)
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
        foreach (var (reference, known) in placed)
        {
            if (known.ModelPath is not { } model || !Kinds.Contains(known.Signature) || model.Contains("marker", StringComparison.OrdinalIgnoreCase)) continue;
            var tree = model.EndsWith(".spt", StringComparison.OrdinalIgnoreCase);
            // What is marked as seen from afar is seen from everywhere.
            var landmark = !tree && (reference.Flags & 0x8000) != 0;
            var radius = Radius(known.FormKey) * reference.Scale * _units;
            if (!landmark && radius * ReachPerRadius < _nearest) continue;
            var kind = tree ? $"{known.FormKey}#{RuntimeNativeSpeedTree.SeedOf(_records, known.FormKey, reference.FormKey)}" : model;
            yield return new(kind, new(model, tree, known.FormKey, reference.FormKey), reference.FormKey,
                reference.EnableParent is null && !FalloutCellSceneReader.IsInitiallyDisabled(reference), new Transform3D(
                    GamebryoCoordinate.ConvertReferenceEuler(new(reference.RotationRadians[0], reference.RotationRadians[1], reference.RotationRadians[2]), reference.Scale),
                    GamebryoCoordinate.ConvertVector(new(reference.Position[0], reference.Position[1], reference.Position[2])) * _units), radius, landmark);
        }
    }

    private float Radius(FalloutFormKey form) => _radii.GetOrAdd(form, key =>
    {
        var bounds = _records.GetEffective(key).ReadSubrecords().FirstOrDefault(field => field.Signature == "OBND").Data;
        if (bounds.Length != 12) return 0;
        float Side(int axis) => BinaryPrimitives.ReadInt16LittleEndian(bounds.Span[(6 + axis * 2)..]) - (float)BinaryPrimitives.ReadInt16LittleEndian(bounds.Span[(axis * 2)..]);
        return new Vector3(Side(0), Side(1), Side(2)).Length() / 2;
    });

    /// <summary>A square of the country has been read. Whatever stands in it and has not been met before is made next.</summary>
    private void Settle(Listed listed)
    {
        if (listed.Things.Length == 0) return;
        var things = Array.ConvertAll(listed.Things, placed =>
        {
            if (!_models.TryGetValue(placed.Kind, out var model)) { _models.Add(placed.Kind, model = placed.Model); _toMake.Enqueue(model); }
            return new Thing
            {
                Model = model,
                Reference = placed.Reference,
                Ordinary = placed.Ordinary,
                Stands = _stands(placed.Reference, placed.Ordinary),
                Place = placed.Place,
                Scale = placed.Place.Basis.X.Length(),
                Reach = placed.Landmark ? _span * 2 : placed.Radius * ReachPerRadius,
                ShadeReach = placed.Radius * ShadePerRadius
            };
        });
        Array.Sort(things, (one, other) => other.Reach.CompareTo(one.Reach));
        var square = new Square(listed.At, things);
        _country.Add(square); _things += things.Length;
        if (!IsAround(square)) return;
        _around.Add(square); _chooseAnew = _shadeAnew = true;
    }

    private void Make(NativeFarModel model, CancellationToken cancellation)
    {
        if (model.Tree)
        {
            var (mesh, shade) = RuntimeNativeSpeedTree.FarShape(_records, _source, model.Form, model.First, model.Path, _units);
            if (shade.Length != 0) NativeRayShape.Attach(mesh, shade, [.. Enumerable.Range(0, shade.Length)]);
            (model.Shapes, model.Solid) = ([mesh], NativeRayShape.Of(mesh));
            model.Extent = Enumerable.Range(0, 8).Max(corner => mesh.GetAabb().GetEndpoint(corner).Length());
            return;
        }
        if (!_source.TryRead(model.Path, null, out var bytes, out _)) throw new FileNotFoundException("The model is missing.");
        var parts = new List<NativeFarMesh.Part>();
        foreach (var shape in NativeFarShape.Of(FalloutNifFile.Read(bytes), _units, _nearest, cancellation))
            if (_pictures.Take(shape.Picture) is > 0 and var picture)
                parts.Add(new(shape, picture, shape.Relief is { } relief ? Math.Max(0, _pictures.Take(relief)) : 0));
        if (parts.Count == 0) return;
        model.Shapes = Steps(parts);
        model.Extent = parts.Max(part => part.Shape.Corners.Max(corner => corner.Point.Length()));
        var (points, corners) = NativeFarMesh.Shade(parts);
        NativeRayShape.Attach(model.Shapes[0], points, corners); model.Solid = NativeRayShape.Of(model.Shapes[0]);
    }

    private static ArrayMesh[] Steps(List<NativeFarMesh.Part> parts)
    {
        var steps = new ArrayMesh[NativeFarShape.Strays.Length]; var least = float.PositiveInfinity;
        for (var step = 0; step < steps.Length; step++)
        {
            var simpler = parts.Select(part => part with { Shape = part.Shape.At(step) }).Where(part => part.Shape.Faces[0].Length != 0).ToArray();
            var faces = simpler.Sum(part => part.Shape.Faces[0].Length);
            // Another shape is only worth its room if it saves a good part of the one before.
            if (step != 0 && (faces == 0 || faces > least * .7f)) { steps[step] = steps[step - 1]; continue; }
            (steps[step], least) = (NativeFarMesh.Of(simpler), faces);
        }
        return steps;
    }

    private void Stand(NativeFarModel model, bool loading)
    {
        // Some models have nothing in them that could be seen from afar.
        if (model.Shapes.Length == 0) return;
        model.Stand(this, _look, arrived: loading);
        _standing.Add(model); _chooseAnew = _shadeAnew = true;
        if (!loading) _arriving.Add(model);
    }

    private void ShadeAround()
    {
        _shadeAnew = false;
        foreach (var (_, things) in _around)
            for (var at = 0; at < things.Length; at++)
                Shade(ref things[at], Flat(things[at].Place.Origin - _lookedFrom) <= Math.Min(Reach, things[at].ShadeReach) + Step);
    }

    private void Unshade(Square square)
    {
        for (var at = 0; at < square.Things.Length; at++) Shade(ref square.Things[at], false);
    }

    /// <summary>Has something keep the sun away, or no longer.</summary>
    private void Shade(ref Thing thing, bool near)
    {
        var solid = near && thing.Stands && thing.Model.Ready ? thing.Model.Solid : null;
        if (_rays is null || solid is null == thing.Shade is null) return;
        if (thing.Shade is { } standing) { _rays.Leave(standing); thing.Shade = null; }
        else if (NativeRayScene.Supported) thing.Shade = _rays.Stand(solid!, thing.Place, NativeRayScene.Far);
    }

    // A quest may raise or clear a thing while nobody is near it. A few squares are looked over in each frame.
    private void Recheck()
    {
        for (var turn = Math.Min(SquaresToACheck, _around.Count); turn > 0; turn--)
        {
            var things = _around[_checked++ % _around.Count].Things;
            for (var at = 0; at < things.Length; at++)
            {
                var stands = _stands(things[at].Reference, things[at].Ordinary);
                if (stands == things[at].Stands) continue;
                things[at].Stands = stands; _chooseAnew = _shadeAnew = true;
            }
        }
    }

    private static Shader? _shader;
    private static string Look()
    {
        var code = new System.Text.StringBuilder($$"""
            shader_type spatial;
            render_mode cull_disabled, depth_draw_opaque, ambient_light_disabled;
            uniform sampler2DArray pictures : filter_linear_mipmap_anisotropic, repeat_enable;
            {{NativeNifMaterialEnvironment.ShaderSource}}
            {{RetailVertexFog.ShaderSource}}
            {{NativeExteriorDetailBlend.NearDeclarations}}
            varying flat float picture; varying flat float relief; varying flat float cut; varying flat float both; varying flat vec4 shine;
            varying float shines;
            varying float source_fog_factor;
            void vertex() {
                {{NativeExteriorDetailBlend.NearVertex}}
                picture = floor(CUSTOM0.x * 255.0 + 0.5) + floor(CUSTOM0.y * 255.0 + 0.5) * 256.0; cut = CUSTOM0.z; both = CUSTOM0.w;
                relief = floor(CUSTOM1.x * 255.0 + 0.5) + floor(CUSTOM1.y * 255.0 + 0.5) * 256.0; shine = CUSTOM2;
                source_fog_factor = owned_vertex_fog(MODELVIEW_MATRIX * vec4(VERTEX, 1.0), PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units());
                // All its corners in one place leave nothing to draw.
                if (opennv_detail_far <= 0.0) VERTEX = vec3(0.0);
            }
            void fragment() {
                if (!FRONT_FACING && both < 0.5 || opennv_detail_hidden(FRAGCOORD.xy)) discard;
                vec4 seen = texture(pictures, vec3(UV, picture));
                // Leaves and wire keep their fullness though the picture is small.
                vec2 span = UV * {{NativeFarPictures.Side}}.0; float level = max(0.0, 0.5 * log2(max(dot(dFdx(span), dFdx(span)), dot(dFdy(span), dFdy(span)))));
                if (cut > 0.0 && seen.a * (1.0 + level * 0.25) < cut) discard;
                shines = 1.0;
                if (relief > 0.0) {
                    vec4 uneven = texture(pictures, vec3(UV, relief)); vec3 bent = normalize(uneven.rgb * 2.0 - 1.0);
                    NORMAL = normalize(TANGENT * bent.x + BINORMAL * bent.y + NORMAL * bent.z); shines = uneven.a;
                }
                vec3 base = seen.rgb * COLOR.rgb;
                ALBEDO = base; FOG = vec4(owned_environment_fog_color(), source_fog_factor);
                EMISSION = base * owned_environment_ambient() * owned_sky_open(FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz);
            }
            """);
        RetailLighting.AppendDiffuseLightFunction(code);
        RetailLighting.AddShine(code, "shine.rgb * shines", $"max(shine.a * {RuntimeNativeNifMeshBuilder.NarrowestShine:F1}, 1.0)");
        return code.ToString();
    }

    private void Fault(string what, Exception error)
    {
        Interlocked.Increment(ref _faults); lock (_left) { if (_left.ContainsKey(what)) return; _left[what] = error.Message; }
        GD.PushError($"OPENNV_STAND_IN_DIVERGENCE source={what}: {error.Message}");
    }

    internal void Stop() => _cancellation.Cancel();
    public override void _Notification(int what) { if (what == NotificationPredelete) { Stop(); _pictures?.Dispose(); } }
}
