using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// How the full world and the distant land share one picture. Both are drawn solid, and every dot of the picture belongs to exactly one of
/// them, so nothing between them is missing, doubled or see-through. This is OpenNV's own arrangement, not the game's.
/// </summary>
internal static class NativeExteriorDetailBlend
{
    internal const string ShaderSource = """
        global uniform vec4 opennv_detail_region; // where the full land is drawn: its middle, where it begins to give way, and where it ends
        global uniform vec4 opennv_stand_region;  // the same for everything that stands on it
        global uniform vec4 opennv_shipped_region; // within it stand-ins of our own take the place of the shipped far things
        global uniform vec4 opennv_near_edges;    // how far the loaded land counts: west, north, east, south
        // How much of the full world shows at a place. It gives way in a circle around the eye, and earlier only where less has loaded.
        float opennv_detail_near(vec2 world_xz, vec4 region) {
            if (region.w <= 0.0) return 1.0;
            vec2 inside = min(world_xz - opennv_near_edges.xy, opennv_near_edges.zw - world_xz);
            float loaded = smoothstep(0.0, (region.w - region.z) * 0.3, min(inside.x, inside.y));
            return min(loaded, 1.0 - smoothstep(region.z, region.w, length(world_xz - region.xy)));
        }
        float opennv_shipped_shown(vec2 world_xz) {
            return smoothstep(opennv_shipped_region.z, opennv_shipped_region.w, length(world_xz - opennv_shipped_region.xy));
        }
        // Fine uneven grain: a regular grid of dots shows, this does not.
        float opennv_detail_threshold(vec2 pixel) {
            return clamp(fract(52.9829189 * fract(dot(floor(pixel), vec2(0.06711056, 0.00583715)))), 0.002, 0.998);
        }
        """;
    internal const string FarDeclarations = ShaderSource + """

        global uniform sampler2D opennv_detail_cells;
        global uniform vec4 opennv_detail_bounds;
        // The shipped distant land shows only where the world has no ground of its own, and gives way to loaded cells without any.
        bool opennv_far_land_hidden(vec2 world_xz, float grain) {
            vec2 share = (world_xz - opennv_detail_bounds.xy) / max(opennv_detail_bounds.zw - opennv_detail_bounds.xy, vec2(0.001));
            if (any(lessThan(share, vec2(0.0))) || any(greaterThanEqual(share, vec2(1.0)))) return false;
            float cell = texelFetch(opennv_detail_cells, ivec2(share * vec2(textureSize(opennv_detail_cells, 0))), 0).r;
            return cell > 0.75 || cell > 0.25 && opennv_detail_near(world_xz, opennv_detail_region) > grain;
        }
        bool opennv_far_things_hidden(vec2 world_xz, float grain) {
            return opennv_shipped_region.w > 0.0 && grain >= opennv_shipped_shown(world_xz);
        }
        """;
    // 1 the land and its water, 3 a stand-in seen from afar, 4 everything that stands near by.
    private const int Land = 1;
    internal const int StandIn = 3, NearOnly = 4;
    internal const string Arrive = "opennv_detail_arrive";
    private static readonly StringName Kind = "opennv_detail_kind";
    internal const string NearDeclarations = ShaderSource + """

        instance uniform int opennv_detail_kind : instance_index(6) = 0;
        instance uniform float opennv_detail_arrive : instance_index(9) = 1.0;
        varying vec2 opennv_detail_world;
        varying float opennv_detail_far;
        varying flat float opennv_detail_alone;
        bool opennv_detail_hidden(vec2 pixel) {
            if (opennv_detail_kind == 0) return false;
            float grain = opennv_detail_threshold(pixel);
            float near = opennv_detail_alone > 0.5 ? 0.0 : opennv_detail_near(opennv_detail_world, opennv_detail_kind == 1 ? opennv_detail_region : opennv_stand_region);
            return opennv_detail_kind == 3 ? near > grain || 1.0 - opennv_detail_far * opennv_detail_arrive > grain : near <= grain;
        }
        """;
    // A stand-in dissolves as one piece, at the distance its own size asks for, or where the shipped far things still stand. Its reach is given
    // as less than nought while the full thing has not been loaded: then nothing takes its place, however near a part of it comes.
    internal const string NearVertex = """
        opennv_detail_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
        opennv_detail_far = opennv_detail_kind != 3 ? 1.0 : (1.0 - opennv_shipped_shown(MODEL_MATRIX[3].xz)) *
            (1.0 - smoothstep(abs(INSTANCE_CUSTOM.x) * 0.82, abs(INSTANCE_CUSTOM.x), length(MODEL_MATRIX[3].xz - opennv_stand_region.xy)));
        opennv_detail_alone = opennv_detail_kind == 3 && INSTANCE_CUSTOM.x < 0.0 ? 1.0 : 0.0;
        """;
    internal const string NearFragment = "if (opennv_detail_hidden(FRAGCOORD.xy)) discard;";

    /// <summary>Marks what lies on the full land like its water, whose own distant shape takes over from it.</summary>
    internal static void MarkLand(GeometryInstance3D mesh) => Mark(mesh, Land);

    /// <summary>
    /// Says how something gives way in the distance; nothing (0) for what does not. The mark is kept on the node as well, because asking the
    /// renderer for it makes the whole game wait for the picture that is being drawn.
    /// </summary>
    internal static void Mark(GeometryInstance3D mesh, int kind)
    {
        mesh.SetMeta(Kind, kind);
        mesh.SetInstanceShaderParameter(Kind, kind);
    }

    /// <summary>Where the full land is drawn now: its middle, where it begins to give way, and where it ends. Nothing while it gives way nowhere.</summary>
    internal static Vector4 FullWorld { get; private set; }
    /// <summary>The same for everything that stands on the land.</summary>
    private static Vector4 FullThings { get; set; }
    /// <summary>
    /// How much of its circle the full world keeps for its things. Only a check narrows it, to see a stand-in where the full thing was a
    /// moment ago.
    /// </summary>
    internal static float ThingsShare { get; set; } = 1;
    /// <summary>How far from the eye our own stand-ins take the place of the shipped far things.</summary>
    internal static float OwnThings { get; private set; }
    /// <summary>How far the loaded land counts: its western, northern, eastern and southern edge.</summary>
    internal static Vector4 LoadedLand { get; private set; }
    /// <summary>The same edges as they are, and not as they count. Whatever belongs to the land between them is there in full.</summary>
    internal static Vector4 Loaded { get; private set; }
    /// <summary>The nearest that anything near by gives way to its stand-in, from the eye. It should never change while somebody travels.</summary>
    internal static float NearestChange { get; private set; }

    /// <summary>Whether a thing stands so deep within the full world that nothing of its stand-in can show.</summary>
    /// <param name="extent">How far it reaches around the place it stands on.</param>
    internal static bool Covered(Vector2 stands, float extent)
    {
        var inside = Math.Min(Math.Min(stands.X - LoadedLand.X, LoadedLand.Z - stands.X), Math.Min(stands.Y - LoadedLand.Y, LoadedLand.W - stands.Y));
        return stands.DistanceTo(new(FullThings.X, FullThings.Y)) + extent < FullThings.Z && inside > extent + FullThings.W - FullThings.Z;
    }

    /// <summary>
    /// How far out the full world is drawn: always equally far, whatever is being loaded. The land is loaded far enough ahead that its edge
    /// lies beyond that. Should it come nearer, only that side gives way earlier, and what loads there afterwards dissolves in.
    /// </summary>
    internal sealed class Reach
    {
        // In cells: how wide the change is, and how far it stays inside what is always loaded around the eye.
        private const float Change = .3f, Spare = .3f;
        private const float MetresPerSecond = 60;
        private static readonly string[] Regions = ["opennv_detail_region", "opennv_stand_region", "opennv_shipped_region", "opennv_near_edges", "opennv_detail_bounds"];
        private static Reach? _last;
        private Vector4? _edges;
        private Vector3 _eye;

        internal static float Width(int radius, float cell) => (radius - Spare) * cell;

        /// <param name="loaded">The edges of the land that has loaded.</param>
        /// <param name="landCovered">Whether distant land lies everywhere. Until then the full land gives way nowhere.</param>
        /// <param name="ownThings">How far away our own stand-ins take the place of the shipped far things.</param>
        internal void Publish(Vector3 eye, float cell, int radius, Vector4 loaded, bool landCovered, float ownThings, float delta, bool atOnce)
        {
            (_last, Loaded) = (this, loaded);
            var width = Width(radius, cell); var circle = new Vector4(eye.X, eye.Z, width - cell * Change, width);
            LoadedLand = Follow(loaded, MetresPerSecond * Math.Clamp(delta, 0, .1f) + new Vector2(eye.X - _eye.X, eye.Z - _eye.Z).Length(), atOnce);
            FullWorld = landCovered ? circle : Vector4.Zero; FullThings = circle with { Z = circle.Z * ThingsShare, W = circle.W * ThingsShare };
            (_eye, OwnThings) = (eye, ownThings);
            NearestChange = Math.Min(circle.Z, Math.Min(Math.Min(eye.X - LoadedLand.X, LoadedLand.Z - eye.X), Math.Min(eye.Z - LoadedLand.Y, LoadedLand.W - eye.Z)));
            RenderingServer.GlobalShaderParameterSet("opennv_detail_region", FullWorld);
            RenderingServer.GlobalShaderParameterSet("opennv_stand_region", FullThings);
            RenderingServer.GlobalShaderParameterSet("opennv_shipped_region", new Vector4(eye.X, eye.Z, ownThings * StandInFades, ownThings));
            RenderingServer.GlobalShaderParameterSet("opennv_near_edges", LoadedLand);
        }

        // Each edge moves outward steadily, but never lies beyond what is there.
        private Vector4 Follow(Vector4 loaded, float step, bool atOnce)
        {
            if (atOnce || _edges is not { } old || old.X > loaded.Z || old.Z < loaded.X || old.Y > loaded.W || old.W < loaded.Y) _edges = loaded;
            else _edges = new(Math.Max(loaded.X, old.X - step), Math.Max(loaded.Y, old.Y - step), Math.Min(loaded.Z, old.Z + step), Math.Min(loaded.W, old.W + step));
            return _edges.Value;
        }

        /// <summary>Indoors nothing dissolves with distance. What the player carries in from outside is still marked for it.</summary>
        internal void Leave()
        {
            if (_last != this) return;
            _last = null;
            FullWorld = FullThings = LoadedLand = Loaded = Vector4.Zero;
            foreach (var region in Regions) RenderingServer.GlobalShaderParameterSet(region, Vector4.Zero);
        }
    }

    /// <summary>The share of its reach at which a stand-in begins to dissolve.</summary>
    internal const float StandInFades = .82f;

    /// <summary>Whether something is marked as belonging to the land outdoors, where it dissolves in the distance.</summary>
    internal static bool Outdoors(GeometryInstance3D mesh) => mesh.HasMeta(Kind) && mesh.GetMeta(Kind).AsInt32() != 0;
}
