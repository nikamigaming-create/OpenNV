using System.Buffers.Binary;
using System.Runtime.CompilerServices;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Formats.SpeedTree;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>The games' shrubs and trees, grown from their tree files and dressed in their own bark and leaf pictures.</summary>
internal static class RuntimeNativeSpeedTree
{
    internal const string ResourceIdentity = "Owned tree";
    /// <summary>Game units to one unit of a tree file.</summary>
    internal const float Scale = 10;
    private static readonly ConditionalWeakTable<RuntimeLiveContentSource, Dictionary<(FalloutFormKey Tree, int Seed), Grown>> Made = new();
    private static readonly object Gate = new();
    // In metres.
    private const float TallestBush = 3;
    private sealed record Grown(ArrayMesh Shape, Vector3[] Shade, IReadOnlyList<FalloutSpeedTreeObstacle> Obstacles, int Leaves, int Triangles);

    /// <summary>Which of a tree's few shapes stands at a place. Each place always holds the same one.</summary>
    internal static int SeedOf(FalloutPluginStack records, FalloutFormKey tree, FalloutFormKey reference)
    {
        var record = records.GetEffective(tree);
        if (record.Signature != "TREE") throw new InvalidDataException($"{tree} is not a tree.");
        var seeds = record.ReadSubrecords().FirstOrDefault(field => field.Signature == "SNAM").Data;
        var count = seeds.Length / 4;
        return count == 0 ? 0 : BinaryPrimitives.ReadInt32LittleEndian(seeds.Span[((int)(reference.ObjectId % (uint)count) * 4)..]);
    }

    private static Grown Known(FalloutPluginStack records, RuntimeLiveContentSource content, FalloutFormKey tree, FalloutFormKey reference, string model, float units)
    {
        var seed = SeedOf(records, tree, reference);
        lock (Gate)
        {
            var made = Made.GetOrCreateValue(content);
            if (!made.TryGetValue((tree, seed), out var grown) || !GodotObject.IsInstanceValid(grown.Shape)) made[(tree, seed)] = grown = Grow(records.GetEffective(tree), content, model, seed, units);
            return grown;
        }
    }

    /// <summary>The shape of the very tree that stands at a place.</summary>
    /// <returns>Its shape, and the corners of the triangles that keep the sun away in its place.</returns>
    internal static (ArrayMesh Mesh, Vector3[] Shade) FarShape(FalloutPluginStack records, RuntimeLiveContentSource content, FalloutFormKey tree, FalloutFormKey reference,
        string model, float units)
    {
        var grown = Known(records, content, tree, reference, model, units);
        return (grown.Shape, grown.Shade);
    }

    internal static Node3D Place(FalloutPluginStack records, RuntimeLiveContentSource content, FalloutFormKey tree, FalloutFormKey reference, string model,
        float units, uint collisionLayer)
    {
        var grown = Known(records, content, tree, reference, model, units);
        var root = new Node3D { Name = $"Reference_{reference}" };
        var standing = new MeshInstance3D { Name = "Tree", Mesh = grown.Shape };
        root.AddChild(standing);
        NativeExteriorDetailBlend.Mark(standing, NativeExteriorDetailBlend.NearOnly);
        if (grown.Obstacles.Count != 0)
        {
            var body = new StaticBody3D { Name = "Trunk", CollisionLayer = collisionLayer, CollisionMask = 0 };
            var size = Scale * units;
            foreach (var part in grown.Obstacles)
                body.AddChild(new CollisionShape3D
                {
                    Shape = part.Height > 0 ? NativeHold.Keep(new CylinderShape3D { Radius = part.Radius * size, Height = part.Height * size }) : NativeHold.Keep(new SphereShape3D { Radius = part.Radius * size }),
                    Position = new Vector3(part.X, part.Z + part.Height / 2, -part.Y) * size
                });
            root.AddChild(body);
        }
        return root;
    }

    /// <summary>A shrub or tree as a plain mesh, for land that has its own sky.</summary>
    internal static ArrayMesh Shape(RuntimeLiveContentSource content, string model, string leaves, int seed, float units) =>
        Make("shape", content, model, "textures\\trees\\leaves\\" + leaves, .5f, .05f, .07f, .35f, seed, units, true).Shape;

    // An installed TREE in a scene with its own lighting still owns the
    // seed, bark, leaf texture and shading parameters.
    internal static ArrayMesh Shape(FalloutPluginRecord record, RuntimeLiveContentSource content, string model, int seed, float units) =>
        Grow(record, content, model, seed, units, true).Shape;

    private static Grown Grow(FalloutPluginRecord record, RuntimeLiveContentSource content, string model, int seed, float units, bool plain = false)
    {
        var fields = record.ReadSubrecords().ToArray();
        var icon = fields.FirstOrDefault(field => field.Signature == "ICON").Data;
        var look = fields.FirstOrDefault(field => field.Signature == "CNAM").Data;
        float Look(int index, float otherwise) => look.Length >= (index + 1) * 4 && BinaryPrimitives.ReadSingleLittleEndian(look.Span[(index * 4)..]) is var value && float.IsFinite(value) ? value : otherwise;
        float branchDim = Math.Clamp(Look(3, 0), 0, 1), leafDim = Math.Clamp(Look(4, 0), 0, 1), rock = Look(6, 1), rustle = Look(7, 1);
        var picture = icon.Length > 1 ? "textures\\trees\\leaves\\" + System.Text.Encoding.Latin1.GetString(icon.Span[..^1]).TrimStart('\\', '/') : null;
        return Make(record.FormKey.ToString(), content, model, picture, branchDim, leafDim, rock, rustle, seed, units, plain);
    }

    // The biggest boughs of a tree. From far off its twigs are less than a dot wide and only the leaves are seen.
    private static int[] Boughs(IReadOnlyList<int> triangles, int most)
    {
        if (triangles.Count <= most * 3) return [.. triangles];
        var lead = Enumerable.Range(0, triangles.Max() + 1).ToArray();
        int Lead(int at)
        {
            while (lead[at] != at) at = lead[at] = lead[lead[at]];
            return at;
        }
        for (var at = 0; at + 2 < triangles.Count; at += 3)
        {
            int a = Lead(triangles[at]), b = Lead(triangles[at + 1]), c = Lead(triangles[at + 2]);
            lead[b] = a;
            lead[Lead(c)] = Lead(a);
        }
        var kept = new List<int>();
        foreach (var bough in Enumerable.Range(0, triangles.Count / 3).GroupBy(at => Lead(triangles[at * 3])).OrderByDescending(group => group.Count()))
        {
            if (kept.Count != 0 && kept.Count / 3 + bough.Count() > most) break;
            foreach (var at in bough) kept.AddRange([triangles[at * 3], triangles[at * 3 + 1], triangles[at * 3 + 2]]);
        }
        return [.. kept];
    }

    // From afar a leaf is as good as a triangle that covers half its card: about as much as the holes in its picture leave.
    private static IEnumerable<Vector3> LeafShade(Vector3 middle, float width, float height, int number)
    {
        const float goldenTurn = 2.39996f;
        var side = new Vector3(MathF.Cos(number * goldenTurn), 0, MathF.Sin(number * goldenTurn));
        var up = (Vector3.Up + side.Cross(Vector3.Up)).Normalized();
        return [middle - side * width / 2 - up * height / 2, middle + side * width / 2 - up * height / 2, middle + up * height / 2];
    }

    private static Grown Make(string name, RuntimeLiveContentSource content, string model, string? picture, float branchDim, float leafDim, float rock, float rustle, int seed, float units, bool plain)
    {
        if (!content.TryRead(model, null, out var payload, out _)) throw new FileNotFoundException($"Tree {model} is missing.", model);
        var file = FalloutSpeedTreeFile.Read(payload);
        var growth = new FalloutSpeedTreeGrowth(file, seed == 0 ? file.Seed : seed);
        ShaderMaterial Material(bool leaves, string path)
        {
            if (!content.TryRead(path, null, out var bytes, out var identity)) throw new FileNotFoundException($"Tree picture {path} is missing.", path);
            var shader = NativeShaderPrograms.For(plain ? Plain(leaves) : Code(leaves));
            var material = NativeHold.Keep(new ShaderMaterial { Shader = shader, ResourceName = ResourceIdentity });
            material.SetShaderParameter("picture", NativeDdsTexture.LoadCached(content, bytes, identity, logicalPath: path, holes: leaves));
            if (leaves)
            {
                material.SetShaderParameter("rock", Math.Clamp(rock, 0, 8));
                material.SetShaderParameter("rustle", Math.Clamp(rustle, 0, 8));
            }
            return material;
        }
        var bark = Material(false, "textures\\trees\\branches\\" + FileName(file.Bark) + ".dds");
        var leaf = file.Leaves.Count == 0 || picture is null ? null : Material(true, picture);
        var size = Scale * units;
        var middle = (growth.Low + growth.High) / 2;
        var half = MathF.Max(.001f, (growth.High - growth.Low).Length() / 2);
        ArrayMesh Build()
        {
            var mesh = NativeHold.Keep(new ArrayMesh());
            if (growth.Points.Count != 0)
            {
                using var arrays = new Godot.Collections.Array();
                arrays.Resize((int)Mesh.ArrayType.Max);
                arrays[(int)Mesh.ArrayType.Vertex] = growth.Points.Select(point => Scene(point) * size).ToArray();
                arrays[(int)Mesh.ArrayType.Normal] = growth.Normals.Select(Scene).ToArray();
                arrays[(int)Mesh.ArrayType.TexUV] = growth.Texture.Select(at => new Vector2(at.X, at.Y)).ToArray();
                arrays[(int)Mesh.ArrayType.Color] = growth.Points.Select(point =>
                {
                    var lit = 1 - branchDim * (1 - Math.Clamp((point - middle).Length() / half, 0, 1));
                    return new Color(lit, lit, lit);
                }).ToArray();
                arrays[(int)Mesh.ArrayType.Index] = growth.Triangles.ToArray();
                // Leaves hide the twigs of a bush. A tree is seen by them.
                using var coarser = size * (growth.High.Z - growth.Low.Z) < TallestBush && growth.Leaves.Count != 0 ? NativeUnseenDetail.OfTwigs(arrays) : NativeUnseenDetail.Of(arrays);
                mesh.AddTriangles(arrays, coarser: coarser);
                mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, bark);
            }
            if (leaf is not null && growth.Leaves.Count != 0)
            {
                var places = growth.Leaves;
                var points = new Vector3[places.Count * 4];
                var normals = new Vector3[points.Length];
                var uv = new Vector2[points.Length];
                var corners = new Vector2[points.Length];
                var colours = new Color[points.Length];
                var triangles = new int[places.Count * 6];
                for (var index = 0; index < places.Count; index++)
                {
                    var place = places[index];
                    var card = file.Leaves[place.Leaf];
                    var lit = 1 - leafDim * (1 - place.Shade);
                    var tint = new Color(Math.Clamp(card.Tint[0], 0, 1) * lit, Math.Clamp(card.Tint[1], 0, 1) * lit, Math.Clamp(card.Tint[2], 0, 1) * lit, place.Chance);
                    for (var corner = 0; corner < 4; corner++)
                    {
                        var at = index * 4 + corner;
                        float right = corner is 0 or 3 ? 1 : 0, up = corner is 0 or 1 ? 1 : 0;
                        points[at] = Scene(place.Point) * size;
                        normals[at] = Scene(place.Outward);
                        colours[at] = tint;
                        corners[at] = new Vector2((right - card.PivotX) * card.Width, (up - card.PivotY) * card.Height) * size;
                        uv[at] = new Vector2(card.Corners[corner * 2], 1 - card.Corners[corner * 2 + 1]);
                    }
                    int first = index * 4, t = index * 6;
                    (triangles[t], triangles[t + 1], triangles[t + 2], triangles[t + 3], triangles[t + 4], triangles[t + 5]) = (first, first + 2, first + 1, first, first + 3, first + 2);
                }
                using var arrays = new Godot.Collections.Array();
                arrays.Resize((int)Mesh.ArrayType.Max);
                arrays[(int)Mesh.ArrayType.Vertex] = points;
                arrays[(int)Mesh.ArrayType.Normal] = normals;
                arrays[(int)Mesh.ArrayType.TexUV] = uv;
                arrays[(int)Mesh.ArrayType.TexUV2] = corners;
                arrays[(int)Mesh.ArrayType.Color] = colours;
                arrays[(int)Mesh.ArrayType.Index] = triangles;
                mesh.AddTriangles(arrays);
                mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, leaf);
                // The cards stand out beyond the points they hang on.
                var reach = file.Leaves.Max(card => MathF.Max(card.Width, card.Height)) * size;
                mesh.CustomAabb = new Aabb(Scene(growth.Low) * size, Vector3.Zero).Expand(Scene(growth.High) * size).Grow(reach);
            }
            return mesh;
        }
        // A few larger leaves keep the sun away as well as all of them.
        const int every = 4;
        const float larger = 1.7f;
        Vector3[] shade = [.. Boughs(growth.Triangles, 60).Select(point => Scene(growth.Points[point]) * size),
            .. growth.Leaves.Where((_, index) => index % every == 0).SelectMany((place, number) =>
                LeafShade(Scene(place.Point) * size, file.Leaves[place.Leaf].Width * size * larger, file.Leaves[place.Leaf].Height * size * larger, number))];
        GD.Print($"OPENNV_TREE_GROWN tree={name} model={model} seed={seed} branchTriangles={growth.Triangles.Count / 3} leaves={growth.Leaves.Count} low={growth.Low * Scale} high={growth.High * Scale}");
        return new(Build(), shade, file.Obstacles, growth.Leaves.Count, growth.Triangles.Count / 3 + growth.Leaves.Count * 2);
    }

    private static Vector3 Scene(System.Numerics.Vector3 value) => new(value.X, value.Z, -value.Y);
    private static string FileName(string path)
    {
        path = path[(path.LastIndexOfAny(['\\', '/']) + 1)..];
        var dot = path.LastIndexOf('.');
        return dot < 0 ? path : path[..dot];
    }

    private static string Plain(bool leaves) => $$"""
        shader_type spatial;
        render_mode {{(leaves ? "cull_disabled, " : "")}}skip_vertex_transform;
        uniform sampler2D picture : source_color, filter_linear_mipmap_anisotropic, {{(leaves ? "repeat_disable" : "repeat_enable")}};
        uniform float rock = 1.0; uniform float rustle = 1.0;
        varying vec3 leaf_spot; // where on the tree it is, whatever the wind does
        {{NativeLeafGaps.ShaderSource}}
        void vertex() {
            {{(leaves ? """
            float turn = (sin(TIME * rock * 1.3 + COLOR.a * 31.0) * 0.05 + sin(TIME * rustle * 3.1 + COLOR.a * 57.0) * 0.02) + (COLOR.a - 0.5) * 0.5;
            leaf_spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + vec3(UV2, 0.0);
            vec2 corner = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * UV2 * length(MODEL_MATRIX[1].xyz);
            VERTEX = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz + vec3(corner, 0.0);
            """ : "VERTEX = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;")}}
            NORMAL = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
        }
        void fragment() {
            vec4 seen = texture(picture, UV);
            {{(leaves ? """
            if (seen.a < leaf_least(0.33, textureQueryLod(picture, UV).x, textureSize(picture, 0), leaf_spot, false)) discard;
            NORMAL = normalize(mix(NORMAL, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, 0.5)); BACKLIGHT = seen.rgb * 0.35;
            """ : "")}}
            // These pictures were made for light that is reckoned with their own numbers; in this light the leaves would be nearly black.
            ALBEDO = seen.rgb * COLOR.rgb * {{(leaves ? "2.3" : "1.3")}}; SPECULAR = 0.1; ROUGHNESS = 1.0;
        }
        """;

    private static string Code(bool leaves) => $$"""
        shader_type spatial;
        render_mode {{(leaves ? "cull_disabled, " : "")}}ambient_light_disabled, skip_vertex_transform;
        uniform sampler2D picture : filter_linear_mipmap_anisotropic, {{(leaves ? "repeat_disable" : "repeat_enable")}};
        uniform float rock = 1.0; uniform float rustle = 1.0;
        varying vec3 leaf_spot; // where on the tree it is, whatever the wind does
        {{NativeLeafGaps.ShaderSource}}
        {{NativeNifMaterialEnvironment.ShaderSource}}
        {{RetailVertexFog.ShaderSource}}
        {{NativeExteriorDetailBlend.NearDeclarations}}
        void vertex() {
            {{NativeExteriorDetailBlend.NearVertex}}
            {{(leaves ? """
            // A leaf card hangs at its point and turns to whoever looks at it.
            float turn = (sin(TIME * rock * 1.3 + COLOR.a * 31.0) * 0.05 + sin(TIME * rustle * 3.1 + COLOR.a * 57.0) * 0.02) + (COLOR.a - 0.5) * 0.5;
            leaf_spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + vec3(UV2, 0.0);
            vec2 corner = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * UV2 * length(MODEL_MATRIX[1].xyz);
            VERTEX = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz + vec3(corner, 0.0);
            """ : "VERTEX = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;")}}
            NORMAL = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
        }
        void fragment() {
            {{NativeExteriorDetailBlend.NearFragment}}
            vec4 seen = texture(picture, UV);
            {{(leaves ? """
            if (seen.a < leaf_least(0.33, textureQueryLod(picture, UV).x, textureSize(picture, 0), leaf_spot, false)) discard;
            """ : "")}}
            {{(leaves ? "" : "NORMAL = FRONT_FACING ? NORMAL : -NORMAL;")}}
            ALBEDO = seen.rgb * COLOR.rgb; SPECULAR = 0.0; ROUGHNESS = 1.0;
            EMISSION = ALBEDO * owned_environment_ambient() * owned_sky_open(FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz);
            FOG = vec4(owned_environment_fog_color(), owned_vertex_fog(vec4(VERTEX, 1.0), PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units()));
        }
        void light() {
            float shone = LIGHT_IS_DIRECTIONAL ? 1.0 : ATTENUATION;
            float open = LIGHT_IS_DIRECTIONAL ? min(ATTENUATION, owned_sun_seen(FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz)) : ATTENUATION * owned_lamp_seen(SPECULAR_AMOUNT, FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz);
            DIFFUSE_LIGHT += LIGHT_COLOR * {{(leaves ? "clamp(dot(NORMAL, LIGHT) * 0.6 + 0.4, 0.0, 1.0)" : "max(dot(NORMAL, LIGHT), 0.0)")}} * shone * {{(leaves ? "mix(0.55, 1.0, open)" : "open")}} / PI;
        }
        """;
}
