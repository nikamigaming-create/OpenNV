using System.Collections.Concurrent;
using System.Runtime.InteropServices;
using System.Text;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// The ground of a whole world, from under the player's feet to the horizon: one surface with one look, put on the card once before anybody
/// sets out. Nothing of it is exchanged while somebody travels.
/// </summary>
/// <remarks>
/// Far away it is drawn with fewer triangles. Every point slides towards the coarser surface with its own distance, and a square is given
/// fewer triangles only once all of it has arrived there, so that the exchange changes nothing that can be seen.
/// </remarks>
internal sealed partial class NativeGround : Node3D
{
    // As far as this every point of the land is drawn where it is. At twice, four times and so on as far, every other point has gone.
    private const float WholeReach = 600;
    private const int Coarsest = 4;
    // Rays from afar begin some way off the ground, so what they meet may be coarser than what is seen.
    private const int RayStep = 4;
    private const int TexelsPerQuadrant = 5;

    private static readonly Lazy<ArrayMesh[]> Grids = new(() => [.. Enumerable.Range(0, Coarsest + 1).Select(level => Grid(1 << level))]);
    private static readonly Lazy<Shader> Look = new(BuildShader);

    private sealed record Read((int X, int Y) West, FalloutGroundPaint Paint, ShaderMaterial Look, NativeRayShape? Solid);

    private sealed class Square(MeshInstance3D mesh, NativeRayShape? solid, Rect2 lies)
    {
        private int _level = Coarsest;
        internal NativeRayShape? Solid { get; } = solid;

        internal void Show(Vector2 eye)
        {
            var away = eye.DistanceTo(eye.Clamp(lies.Position, lies.End));
            var level = Math.Clamp((int)MathF.Floor(MathF.Log2(Math.Max(away, 1) / WholeReach)), 0, Coarsest);
            if (level == _level) return;
            _level = level;
            mesh.Mesh = Grids.Value[level];
        }
    }

    private readonly CancellationTokenSource _cancellation = new();
    private readonly ConcurrentQueue<(FalloutFormKey Cell, Exception Error)> _faults = [];
    private readonly HashSet<(int X, int Y)> _known = [];
    private readonly List<Square> _squares = [];
    private FalloutGroundPainter _painter = null!;
    private FalloutLandscapeTexture _usual = null!;
    private NativeFarPictures _pictures = null!;
    private Task<Read[]>? _reading;
    private NativeRayScene? _rays;
    private NativeRayScene.Piece[] _standing = [];
    private float _spacing, _tiling, _units;

    /// <summary>Whether all of it is there.</summary>
    internal bool Whole { get; private set; }
    /// <summary>Every cell of the world, whether or not it has any ground.</summary>
    internal IReadOnlySet<(int X, int Y)> Extent => _painter.Extent;
    /// <summary>The cells that have ground.</summary>
    internal IReadOnlyCollection<(int X, int Y)> Known => _known;
    internal bool Knows((int X, int Y) cell) => _known.Contains(cell);
    /// <summary>From one corner of the ground to the opposite one.</summary>
    internal float Span { get; private set; }
    internal object State => new { whole = Whole, squares = _squares.Count, cells = _known.Count, pictures = _pictures.Count, faults = _faults.Count };

    internal void Configure(FalloutPluginStack records, RuntimeLiveContentSource source, FalloutFormKey world, FalloutFormKey beyond, float units)
    {
        Name = "OwnedGround";
        var settings = FalloutInstallationSettings.Read(source);
        _usual = FalloutLandscapeTransportResolver.ReadDefaultTexture(settings);
        _painter = new(records, world, beyond, _usual);
        _pictures = new(path => source.TryRead(path, null, out var bytes, out _) ? bytes : null, side: 512, first: 1);
        _units = units;
        _spacing = FalloutLandscapeTransportResolver.VertexSpacingGameUnits * units;
        _tiling = FalloutLandscapeMaterialInputs.QuadrantTiling(settings.Number("Landscape", "fLandTextureTilingMult"));
        _reading = Task.Run(ReadAll);
    }

    private async Task<Read[]> ReadAll()
    {
        var read = new ConcurrentBag<Read>(); var cancellation = _cancellation.Token;
        var squares = _painter.Extent.Select(cell => (X: First(cell.X), Y: First(cell.Y))).Distinct();
        await Parallel.ForEachAsync(squares, new ParallelOptions { MaxDegreeOfParallelism = FalloutContentWorkers.Concurrency, CancellationToken = cancellation },
            async (west, token) =>
            {
                if (await FalloutContentWorkers.Run(() => ReadOne(west, token), token) is { } square) read.Add(square);
            });
        return [.. read];
        static int First(int cell) => cell & ~(FalloutGroundPaint.Cells - 1);
    }

    private Read? ReadOne((int X, int Y) west, CancellationToken cancellation) =>
        _painter.Read(west.X, west.Y, (cell, error) => _faults.Enqueue((cell, error)), cancellation) is { } paint
            ? new(west, paint, Paint(paint), NativeRayScene.Supported ? Solid(paint, Corner(west)) : null) : null;

    /// <summary>Shows the ground for an eye at this place. Until all of it is there nothing shows.</summary>
    /// <returns>Whether it has just become whole.</returns>
    internal bool Advance(Vector3 eye)
    {
        var arrived = _reading is { IsCompleted: true };
        if (arrived) HangUp(_reading!.GetAwaiter().GetResult());
        foreach (var square in _squares) square.Show(new(eye.X, eye.Z));
        return arrived;
    }

    private void HangUp(Read[] squares)
    {
        _reading = null;
        foreach (var (cell, error) in _faults) GD.PushError($"OPENNV_GROUND_DIVERGENCE cell={cell}: {error.Message}");
        if (squares.Length != 0) _pictures.Advance(out _);
        foreach (var (west, paint, look, solid) in squares)
        {
            look.SetShaderParameter("ground_pictures", _pictures.Stack!);
            var side = FalloutGroundPaint.Spans * _spacing; var corner = Corner(west); float low = paint.Lowest * _units, high = paint.Highest * _units;
            var mesh = new MeshInstance3D
            {
                // Whatever lights the world looks for a mesh as soon as this enters it.
                Mesh = Grids.Value[Coarsest],
                Position = corner,
                MaterialOverride = look,
                CustomAabb = new(new(0, low - 1, -side), new(side, high - low + 2, side)),
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
            };
            _squares.Add(new(mesh, solid, new(corner.X, corner.Z - side, side, side)));
            AddChild(mesh);
            for (var y = 0; y < FalloutGroundPaint.Cells; y++)
                for (var x = 0; x < FalloutGroundPaint.Cells; x++)
                    if (paint.Knows(x, y)) _known.Add((west.X + x, west.Y + y));
        }
        if (_known.Count != 0)
            Span = new Vector2(_known.Max(cell => cell.X) - _known.Min(cell => cell.X) + 1, _known.Max(cell => cell.Y) - _known.Min(cell => cell.Y) + 1).Length() *
                FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits * _units;
        Whole = true;
        if (IsInsideTree()) MeetRays();
    }

    private Vector3 Corner((int X, int Y) west) =>
        new Vector3(west.X, 0, -west.Y) * (FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits * _units);

    // The land goes from place to place, and each has rays of its own.
    public override void _EnterTree() => MeetRays();

    public override void _ExitTree()
    {
        foreach (var piece in _standing) _rays!.Leave(piece);
        _standing = []; _rays = null;
    }

    private void MeetRays()
    {
        _rays = NativeRayScene.PlaceOf(this);
        if (_rays is { } rays)
            _standing = [.. _squares.Select(square => square.Solid).OfType<NativeRayShape>().Select(solid => rays.Stand(solid, Transform3D.Identity, NativeRayScene.Far))];
    }

    internal Task Stop()
    {
        _cancellation.Cancel();
        return (_reading ?? Task.CompletedTask).ContinueWith(static _ => { }, TaskScheduler.Default);
    }

    public override void _Notification(int what)
    {
        if (what != NotificationPredelete) return;
        _ = Stop();
        _pictures?.Dispose();
    }

    private ShaderMaterial Paint(FalloutGroundPaint paint)
    {
        var look = NativeHold.Keep(new ShaderMaterial { Shader = Look.Value, ResourceName = NativeNifLodMaterial.ResourceIdentity });
        look.SetShaderParameter("ground_names", Names(paint));
        look.SetShaderParameter("ground_weights", Picture(FalloutGroundPaint.WeightSide, Image.Format.Rgba8, paint.Weights[0]));
        look.SetShaderParameter("ground_deep", paint.Deep);
        if (paint.Deep) look.SetShaderParameter("ground_more_weights", Picture(FalloutGroundPaint.WeightSide, Image.Format.Rgba8, paint.Weights[1]));
        look.SetShaderParameter("ground_colors", Picture(FalloutGroundPaint.PointSide, Image.Format.Rgba8, paint.Colors));
        look.SetShaderParameter("ground_facing", Picture(FalloutGroundPaint.PointSide, Image.Format.Rgba8, paint.Facing));
        float[] heights = [.. paint.Heights.Select(height => height * _units)];
        look.SetShaderParameter("ground_heights", Picture(FalloutGroundPaint.PointSide, Image.Format.Rf, MemoryMarshal.AsBytes<float>(heights).ToArray()));
        look.SetShaderParameter("ground_spacing", _spacing);
        look.SetShaderParameter("ground_tiling", _tiling);
        return look;
    }

    // For each quadrant: the places in the stack of colour and relief, one pair after another. Less than nothing where there is none.
    private ImageTexture Names(FalloutGroundPaint paint)
    {
        const int width = FalloutGroundPaint.Quadrants * TexelsPerQuadrant; var names = new Half[width * FalloutGroundPaint.Quadrants * 4];
        Array.Fill(names, (Half)(-1));
        for (var layer = 0; layer < paint.Textures.Length; layer++)
        {
            if (paint.Textures[layer] is not { } texture) continue;
            var at = layer / FalloutGroundPaint.Layers * TexelsPerQuadrant * 4 + layer % FalloutGroundPaint.Layers * 2;
            names[at] = (Half)Take(texture.DiffusePath, _usual.DiffusePath);
            if (texture.NormalPath is { } relief) names[at + 1] = (Half)Take(relief, _usual.NormalPath!);
        }
        using var picture = new PassingPicture(Image.CreateFromData(width, FalloutGroundPaint.Quadrants, false, Image.Format.Rgbah, MemoryMarshal.AsBytes<Half>(names).ToArray()));
        return NativeHold.Keep(ImageTexture.CreateFromImage(picture.Image));
    }

    private int Take(string path, string instead) => _pictures.Take(path) is >= 0 and var place ? place : _pictures.Take(instead);

    private static ImageTexture Picture(int side, Image.Format format, byte[] dots)
    {
        using var picture = new PassingPicture(Image.CreateFromData(side, side, false, format, dots));
        return NativeHold.Keep(ImageTexture.CreateFromImage(picture.Image));
    }

    // Counted in points of the land, eastward and northward. The shader lifts them to where they belong.
    private static ArrayMesh Grid(int step)
    {
        var side = FalloutGroundPaint.Spans / step + 1; var points = new Vector3[side * side];
        for (var at = 0; at < points.Length; at++) points[at] = new(at % side * step, 0, -(at / side) * step);
        using var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = points;
        arrays[(int)Mesh.ArrayType.Index] = FalloutLandscapeTriangles.Of(side - 1);
        var mesh = NativeHold.Keep(new ArrayMesh()); mesh.AddTriangles(arrays);
        return mesh;
    }

    private NativeRayShape? Solid(FalloutGroundPaint paint, Vector3 corner)
    {
        const int spans = FalloutGroundPaint.Spans / RayStep, side = spans + 1, cellSpans = spans / FalloutGroundPaint.Cells;
        var points = new Vector3[side * side];
        for (var at = 0; at < points.Length; at++)
        {
            var (x, y) = (at % side * RayStep, at / side * RayStep);
            points[at] = corner + new Vector3(x * _spacing, paint.Heights[y * FalloutGroundPaint.PointSide + x] * _units, -y * _spacing);
        }
        const int perSquare = 6;
        return NativeRayShape.Of(points, [.. FalloutLandscapeTriangles.Of(spans).Chunk(perSquare)
            .Where((_, square) => paint.Knows(square % spans / cellSpans, square / spans / cellSpans)).SelectMany(corners => corners)]);
    }

    private static Shader BuildShader()
    {
        var code = new StringBuilder($$"""
            shader_type spatial;
            render_mode cull_back, ambient_light_disabled, specular_disabled;
            {{NativeNifMaterialEnvironment.ShaderSource}}
            varying float source_fog_factor;
            {{RetailVertexFog.ShaderSource}}
            {{NativeExteriorDetailBlend.ShaderSource}}
            const float WHOLE_REACH = {{WholeReach}}.0;
            const float COARSEST = {{Coarsest}}.0;
            const int SPANS = {{FalloutGroundPaint.Spans}};
            {{Declarations}}
            void vertex() {
                ivec2 point = ivec2(round(vec2(VERTEX.x, -VERTEX.z)));
                ground_at = vec2(point) / QUADRANT_SPANS;
                VERTEX.xz *= ground_spacing;
                VERTEX.y = ground_height(point, (MODEL_MATRIX * vec4(VERTEX.x, 0.0, VERTEX.z, 1.0)).xz);
                source_fog_factor = owned_vertex_fog(MODELVIEW_MATRIX * vec4(VERTEX, 1.0),
                    PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units());
            }
            void fragment() {
                vec3 color, facing;
                if (!ground_look(color, facing)) discard;
                ALBEDO = color;
                NORMAL = normalize((VIEW_MATRIX * vec4(facing, 0.0)).xyz);
                EMISSION = color * owned_environment_ambient() * owned_sky_open(FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz);
                FOG = vec4(owned_environment_fog_color(), source_fog_factor);
            }
            """);
        RetailLighting.AppendDiffuseLightFunction(code);
        return NativeShare.Share(new Shader { Code = code.ToString() });
    }

    private const string Declarations = """
        const float QUADRANT_SPANS = 16.0;
        const int TEXELS = 5;
        uniform sampler2DArray ground_pictures : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D ground_heights : filter_nearest, repeat_disable;
        uniform sampler2D ground_names : filter_nearest, repeat_disable;
        uniform sampler2D ground_weights : filter_linear, repeat_disable;
        uniform sampler2D ground_more_weights : filter_linear, repeat_disable;
        uniform sampler2D ground_colors : filter_linear, repeat_disable;
        uniform sampler2D ground_facing : filter_linear, repeat_disable;
        uniform bool ground_deep;
        uniform float ground_spacing; // from one point to the next
        uniform float ground_tiling;  // how often a texture repeats on a quadrant
        // In quadrants from the south-western corner, eastward and northward.
        varying vec2 ground_at;

        float ground_point(ivec2 point) { return texelFetch(ground_heights, point, 0).r; }
        // How high the land is at a point when only every so many points of it are kept. Its squares are cut along alternating diagonals.
        float ground_surface(ivec2 point, int step_of) {
            ivec2 square = min(point / step_of, ivec2(SPANS / step_of - 1)); ivec2 first = square * step_of;
            vec2 within = vec2(point - first) / float(step_of);
            float low = ground_point(first), east = ground_point(first + ivec2(step_of, 0));
            float north = ground_point(first + ivec2(0, step_of)), high = ground_point(first + ivec2(step_of));
            if (((square.x + square.y) & 1) == 0)
                return within.x > within.y ? low + (east - low) * within.x + (high - east) * within.y : low + (north - low) * within.y + (high - north) * within.x;
            return within.x + within.y < 1.0 ? low + (east - low) * within.x + (north - low) * within.y
                : high + (north - high) * (1.0 - within.x) + (east - high) * (1.0 - within.y);
        }
        float ground_height(ivec2 point, vec2 world_xz) {
            float away = length(world_xz - opennv_shipped_region.xy);
            if (away <= WHOLE_REACH) return ground_point(point);
            float level = min(log2(away / WHOLE_REACH), COARSEST); int whole = int(level); float beyond = level - float(whole);
            float fine = ground_surface(point, 1 << whole);
            return beyond <= 0.0 ? fine : mix(fine, ground_surface(point, 2 << whole), beyond);
        }

        void ground_layer(vec4 names, bool second, float weight, vec2 at, vec2 across, vec2 down, inout vec3 color, inout vec3 relief) {
            vec2 name = second ? names.zw : names.xy;
            if (weight <= 0.002 || name.x < 0.0) return;
            color += textureGrad(ground_pictures, vec3(at, name.x), across, down).rgb * weight;
            relief += (name.y < 0.0 ? vec3(0.0, 0.0, 1.0) : textureGrad(ground_pictures, vec3(at, name.y), across, down).rgb * 2.0 - 1.0) * weight;
        }
        // What the land looks like here and which way it faces in the world, if there is any.
        bool ground_look(out vec3 color, out vec3 facing) {
            ivec2 last = textureSize(ground_names, 0) / ivec2(TEXELS, 1) - 1;
            ivec2 quadrant = clamp(ivec2(floor(ground_at)), ivec2(0), last); ivec2 names = ivec2(quadrant.x * TEXELS, quadrant.y);
            vec4 first = texelFetch(ground_names, names, 0);
            if (first.x < 0.0) return false;
            vec2 within = clamp(ground_at - vec2(quadrant), vec2(0.0), vec2(1.0));
            vec2 at = within * ground_tiling, across = dFdx(ground_at) * ground_tiling, down = dFdy(ground_at) * ground_tiling;
            vec2 spot = (vec2(quadrant) * (QUADRANT_SPANS + 1.0) + 0.5 + within * QUADRANT_SPANS) / vec2(textureSize(ground_weights, 0));
            vec4 some = textureLod(ground_weights, spot, 0.0);
            vec4 more = ground_deep ? textureLod(ground_more_weights, spot, 0.0) : vec4(0.0);
            color = vec3(0.0); vec3 relief = vec3(0.0);
            ground_layer(first, false, max(0.0, 1.0 - dot(some, vec4(1.0)) - dot(more, vec4(1.0))), at, across, down, color, relief);
            for (int layer = 1; layer < (ground_deep ? 9 : 5); layer++)
                ground_layer(texelFetch(ground_names, names + ivec2(layer / 2, 0), 0), (layer & 1) == 1, layer < 5 ? some[layer - 1] : more[layer - 5],
                    at, across, down, color, relief);
            vec2 point = (ground_at * QUADRANT_SPANS + 0.5) / vec2(textureSize(ground_colors, 0));
            color *= textureLod(ground_colors, point, 0.0).rgb;
            vec3 up = textureLod(ground_facing, point, 0.0).rgb * 2.0 - 1.0; up = normalize(vec3(up.x, up.z, -up.y));
            // The textures run eastward and northward over the land.
            vec3 east = normalize(vec3(1.0, 0.0, 0.0) - up * up.x); vec3 south = cross(east, up);
            relief = normalize(relief);
            facing = normalize(east * relief.x + south * relief.y + up * relief.z);
            return true;
        }
        """;
}
