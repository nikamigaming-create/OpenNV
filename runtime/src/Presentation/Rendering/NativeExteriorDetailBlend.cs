using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Presentation.Rendering;

// Presentation scheduling policy, not a retail distance/parity claim. Both
// source LAND and distant NIF passes use complementary opaque coverage, so
// their handoff does not introduce an alpha-sorted ring or remove collision.
internal static class NativeExteriorDetailBlend
{
    internal const string ShaderSource = """
        global uniform vec4 opennv_detail_region;
        global uniform vec4 opennv_object_detail_region;
        float opennv_detail_coverage(vec2 world_xz, bool terrain) {
            vec4 region = terrain ? opennv_detail_region : opennv_object_detail_region;
            if (region.w <= 0.0) return 1.0;
            float distance_xz = length(world_xz - region.xy);
            return 1.0 - smoothstep(region.z, region.w, distance_xz);
        }
        // Fine uneven grain: a regular grid of dots shows, this does not.
        float opennv_detail_threshold(vec2 pixel) {
            return clamp(fract(52.9829189 * fract(dot(floor(pixel), vec2(0.06711056, 0.00583715)))), 0.002, 0.998);
        }
        """;
    internal const string FarDeclarations = ShaderSource + """

        global uniform sampler2D opennv_detail_cells;
        global uniform vec4 opennv_detail_bounds;
        // Whether the full world has a cell here. Where it has none, the distant land is all there is.
        bool opennv_detail_stands(vec2 world_xz) {
            vec2 share = (world_xz - opennv_detail_bounds.xy) / max(opennv_detail_bounds.zw - opennv_detail_bounds.xy, vec2(0.001));
            if (any(lessThan(share, vec2(0.0))) || any(greaterThanEqual(share, vec2(1.0)))) return false;
            return texelFetch(opennv_detail_cells, ivec2(share * vec2(textureSize(opennv_detail_cells, 0))), 0).r > 0.5;
        }
        """;
    // 1 land, 2 what the shipped far land also holds, 3 a stand-in seen from afar, 4 everything else near by.
    internal const int StandIn = 3, NearOnly = 4;
    internal const string Arrive = "opennv_detail_arrive";
    private static readonly StringName Kind = "opennv_detail_kind";
    internal const string NearDeclarations = ShaderSource + """

        global uniform vec4 opennv_stand_region;
        instance uniform int opennv_detail_kind : instance_index(6) = 0;
        instance uniform float opennv_detail_arrive : instance_index(9) = 1.0;
        varying vec2 opennv_detail_world;
        varying float opennv_detail_far;
        bool opennv_detail_hidden(vec2 pixel) {
            if (opennv_detail_kind == 0) return false;
            float grain = opennv_detail_threshold(pixel);
            if (opennv_detail_kind < 3) return opennv_detail_coverage(opennv_detail_world, opennv_detail_kind == 1) <= grain;
            float near = opennv_stand_region.w <= 0.0 ? 1.0 :
                1.0 - smoothstep(opennv_stand_region.z, opennv_stand_region.w, length(opennv_detail_world - opennv_stand_region.xy));
            return opennv_detail_kind == 4 ? near <= grain : near > grain || 1.0 - opennv_detail_far * opennv_detail_arrive > grain;
        }
        """;
    // A stand-in dissolves as one piece, at the distance its own size asks for.
    internal const string NearVertex = """
        opennv_detail_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
        opennv_detail_far = opennv_detail_kind != 3 ? 1.0 : 1.0 - smoothstep(INSTANCE_CUSTOM.x * 0.82, INSTANCE_CUSTOM.x, length(MODEL_MATRIX[3].xz - opennv_stand_region.xy));
        """;
    internal const string NearFragment = "if (opennv_detail_hidden(FRAGCOORD.xy)) discard;";

    internal static void Bind(Node root, bool terrain)
    {
        foreach (var mesh in root.FindChildren("*", "", true, false).OfType<MeshInstance3D>())
        {
            if (Enumerable.Range(0, mesh.Mesh.GetSurfaceCount()).All(index => mesh.GetActiveMaterial(index)?.ResourceName is
                NativeNifLightingMaterial.ResourceIdentity or RuntimeNativeLandscapeTransportBuilder.MaterialIdentity))
                Mark(mesh, terrain ? 1 : 2);
        }
    }

    /// <summary>
    /// Says how something gives way in the distance; nothing (0) for what does not. The mark is kept on the node as well, because asking the
    /// renderer for it makes the whole game wait for the picture that is being drawn.
    /// </summary>
    internal static void Mark(GeometryInstance3D mesh, int kind)
    {
        mesh.SetMeta(Kind, kind);
        mesh.SetInstanceShaderParameter(Kind, kind);
    }

    /// <summary>Where the full world is drawn now: its middle, where it begins to give way, and where it ends. Nothing while no land gives way.</summary>
    internal static Vector4 FullWorld { get; private set; }
    /// <summary>The land that is loaded: its western, northern, eastern and southern edge.</summary>
    internal static Vector4 LoadedLand { get; set; }

    /// <summary>
    /// How far out the full world is drawn. It never reaches past the edge of what has loaded, and when more loads it grows
    /// outward at a steady pace, so land, buildings and things always dissolve and never switch.
    /// </summary>
    internal sealed class Reach
    {
        private const float Pace = 60;
        private static Reach? _last;
        private float _land = -1, _objects = -1, _things = -1;
        private Vector3 _eye;

        internal void Publish(Vector3 eye, float cell, int radius, float edge, bool landCovered, bool objectsCovered, bool farObjects, float delta, bool atOnce)
        {
            _last = this;
            float outer = Math.Clamp(Math.Min(radius * cell, edge), 1, radius * cell), all = (radius + 1) * cell * 1.5f + cell;
            var step = Pace * Math.Clamp(delta, 0, .1f); var back = step + new Vector2(eye.X - _eye.X, eye.Z - _eye.Z).Length(); _eye = eye;
            void Ease(ref float now, float goal) => now = atOnce || now < 0 ? goal : Math.Clamp(goal, now - back, now + step);
            Ease(ref _land, landCovered ? outer : all); Ease(ref _things, outer); Ease(ref _objects, objectsCovered ? outer : all);
            Vector4 Region(float reach) => new(eye.X, eye.Z, Math.Max(0, reach - cell * .3f), reach);
            FullWorld = Region(_land);
            RenderingServer.GlobalShaderParameterSet("opennv_detail_region", FullWorld);
            RenderingServer.GlobalShaderParameterSet("opennv_object_detail_region", Region(farObjects ? _objects : _things));
            RenderingServer.GlobalShaderParameterSet("opennv_stand_region", Region(_things));
        }

        /// <summary>Indoors nothing dissolves with distance. What the player carries in from outside is still marked for it.</summary>
        internal void Leave()
        {
            if (_last != this) return;
            _last = null;
            FullWorld = LoadedLand = Vector4.Zero;
            foreach (var region in new[] { "opennv_detail_region", "opennv_object_detail_region", "opennv_stand_region", "opennv_detail_bounds" })
                RenderingServer.GlobalShaderParameterSet(region, Vector4.Zero);
        }
    }

    /// <summary>Whether something is marked as belonging to the land outdoors, where it dissolves in the distance.</summary>
    internal static bool Outdoors(GeometryInstance3D mesh) => mesh.HasMeta(Kind) && mesh.GetMeta(Kind).AsInt32() != 0;

    internal static void SetRegion(Vector3 camera, float cellWidth, int radius, bool terrainCovered, bool objectsCovered)
    {
        var outer = radius * cellWidth;
        RenderingServer.GlobalShaderParameterSet("opennv_detail_region",
            terrainCovered ? new Vector4(camera.X, camera.Z, Math.Max(0, outer - cellWidth * .5f), outer) : Vector4.Zero);
        RenderingServer.GlobalShaderParameterSet("opennv_object_detail_region",
            objectsCovered ? new Vector4(camera.X, camera.Z, Math.Max(0, outer - cellWidth * .5f), outer) : Vector4.Zero);
    }
}
