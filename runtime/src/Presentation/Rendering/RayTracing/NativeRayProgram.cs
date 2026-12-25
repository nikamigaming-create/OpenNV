namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>The program that follows the rays, and what surfaces use to read what it found.</summary>
internal static class NativeRayProgram
{
    internal const int GroupSide = 8, Lamps = 24;

    // Each answer is kept beside the distance of the surface it is for, so nothing takes the answer of something else at the same dot: not glass
    // in front of it, not the gun in the hand, not another picture altogether.
    internal const string Reading = """
        global uniform sampler2D opennv_ray_seen;  // how much of the sun is seen; how far away; how open the sky is
        global uniform sampler2D opennv_ray_lamps; // eight lamps that are kept away; how far away; eight more; eight more
        global uniform vec4 opennv_ray_eye;        // the eye all this is for; w: nothing while there is no answer, less than nothing for two eyes side by side
        global uniform vec4 opennv_ray_steps;      // how many dots of the picture share one answer about the sky, and about lamps; how dark shade is; how dark corners are
        float owned_ray_away(vec4 dot_at, mat4 projection) { return projection[3].z / (dot_at.z + projection[2].z); }
        bool owned_ray_known(vec3 eye) { return opennv_ray_eye.w != 0.0 && distance(eye, opennv_ray_eye.xyz) < 0.2; }
        // The four answers around one dot. How much each of them counts comes back beside it.
        ivec2 owned_ray_corner(int corner, vec2 at, ivec2 size, mat4 projection, out float counts) {
            ivec2 base = ivec2(floor(at + 0.001)); vec2 part = max(at - vec2(base), vec2(0.0));
            ivec2 side = ivec2(corner & 1, corner >> 1);
            counts = (side.x == 1 ? part.x : 1.0 - part.x) * (side.y == 1 ? part.y : 1.0 - part.y);
            if (opennv_ray_eye.w >= 0.0) return clamp(base + side, ivec2(0), size - 1);
            ivec2 own = clamp(base + side, ivec2(0), ivec2(size.x / 2, size.y) - 1);
            return projection[2].x > 0.0 ? own + ivec2(size.x / 2, 0) : own;
        }
        vec2 owned_sun_and_sky(vec2 dot_at, float away, float slack, vec2 unknown, mat4 projection) {
            vec2 sum = vec2(0.0); float all = 0.0;
            for (int corner = 0; corner < 4; corner++) {
                float counts; ivec2 at = owned_ray_corner(corner, dot_at / opennv_ray_steps.x - 0.5, textureSize(opennv_ray_seen, 0), projection, counts);
                if (counts < 0.01) continue;
                vec3 found = texelFetch(opennv_ray_seen, at, 0).rgb;
                if (abs(found.g - away) > slack) continue;
                sum += found.rb * counts; all += counts;
            }
            return all > 0.0 ? sum / all : unknown;
        }
        float owned_sun_seen(vec4 dot_at, mat4 projection, vec3 eye) {
            if (!owned_ray_known(eye)) return 1.0;
            float away = owned_ray_away(dot_at, projection);
            return mix(1.0 - opennv_ray_steps.z, 1.0, owned_sun_and_sky(dot_at.xy, away, away * 0.02, vec2(1.0), projection).x);
        }
        float owned_sky_open(vec4 dot_at, mat4 projection, vec3 eye) {
            if (!owned_ray_known(eye)) return 1.0;
            float away = owned_ray_away(dot_at, projection);
            return mix(1.0 - opennv_ray_steps.w, 1.0, owned_sun_and_sky(dot_at.xy, away, away * 0.02, vec2(1.0), projection).y);
        }
        // A lamp that rays are followed to carries its number where the engine keeps how strongly a light shines back.
        float owned_lamp_seen(float mark, vec4 dot_at, mat4 projection, vec3 eye) {
            float number = mark * 0.5 - 7.99; if (number < 0.0 || !owned_ray_known(eye)) return 1.0;
            int lamp = int(number); int bit = lamp & 7;
            float away = owned_ray_away(dot_at, projection); float sum = 0.0; float all = 0.0;
            for (int corner = 0; corner < 4; corner++) {
                float counts; ivec2 at = owned_ray_corner(corner, dot_at.xy / opennv_ray_steps.y - 0.5, textureSize(opennv_ray_lamps, 0), projection, counts);
                if (counts < 0.01) continue;
                vec4 found = texelFetch(opennv_ray_lamps, at, 0);
                if (abs(found.g - away) > away * 0.03) continue;
                int kept = int(lamp < 8 ? found.r : lamp < 16 ? found.b : found.a);
                sum += float(1 - ((kept >> bit) & 1)) * counts; all += counts;
            }
            // The rest of the number says how far its shadows have come in.
            return all > 0.0 ? mix(1.0, sum / all, min(fract(number) / 0.9, 1.0)) : 1.0;
        }
        """;

    internal const string Tracing = """
        #version 460
        #extension GL_EXT_ray_query : require
        layout(local_size_x = 8, local_size_y = 8, local_size_z = 1) in;
        layout(set = 0, binding = 0) uniform accelerationStructureEXT near_world;
        layout(set = 0, binding = 5) uniform accelerationStructureEXT land;
        layout(set = 0, binding = 1) uniform sampler2D depths;
        layout(set = 0, binding = 2) uniform sampler2D raw;
        layout(rgba16f, set = 0, binding = 3) uniform restrict writeonly image2D result;
        layout(set = 0, binding = 4, std140) uniform View {
            mat4 world_from_clip;
            vec4 eye;       // w: whether the picture runs down the way the lens does, or against it
            vec4 sun;       // toward it; w: how wide it is, or less than nothing when there is none
            vec4 lens;      // the two numbers that turn depth into distance, and the size of the picture
            vec4 full;      // where the full world is drawn: its middle, how far away the shipped far things begin, and where the full world ends
            vec4 bounds;    // the land that is loaded
            vec4 lamps[24]; // where each one is and how far it shines; less than nothing for one that walls do not keep in
        } view;
        layout(push_constant, std430) uniform Pass { int pass; int share; int beside; int lamps; } what;

        // Which rays meet what: all that is near, the distant ground, what was shipped to stand on it, everything else that stands on it, near things that are not the fitting of a lamp, and walls and houses.
        const uint NEAR = 0x0D, FAR = 0x02, HORIZON = 0x10, STANDING = 0x20, THINGS = 0x01, SHELL = 0x08;

        ivec2 size() { return ivec2(view.lens.zw); }
        ivec2 answers() { return (size() + what.share - 1) / what.share; }
        void keep(ivec2 at, vec4 found) { imageStore(result, at + ivec2(what.beside, 0), found); }

        vec3 place_at(ivec2 at) {
            at = clamp(at, ivec2(0), size() - 1);
            vec2 share = (vec2(at) + 0.5) / view.lens.zw;
            vec4 place = view.world_from_clip * vec4(share.x * 2.0 - 1.0, (share.y * 2.0 - 1.0) * view.eye.w, texelFetch(depths, at, 0).r, 1.0);
            return place.xyz / place.w;
        }
        vec3 nearer(vec3 one, vec3 other) { return dot(one, one) < dot(other, other) ? one : other; }

        struct Surface { float away; vec3 place; vec3 facing; };
        // What is seen at a dot; away is nothing for the sky.
        Surface surface_at(ivec2 at) {
            Surface found; float depth = texelFetch(depths, at, 0).r;
            found.away = depth <= 0.0 ? 0.0 : view.lens.x / (depth + view.lens.y);
            if (found.away <= 0.0) return found;
            vec3 place = place_at(at);
            vec3 across = nearer(place_at(at + ivec2(1, 0)) - place, place - place_at(at - ivec2(1, 0)));
            vec3 down = nearer(place_at(at + ivec2(0, 1)) - place, place - place_at(at - ivec2(0, 1)));
            found.facing = normalize(cross(down, across));
            if (dot(found.facing, view.eye.xyz - place) < 0.0) found.facing = -found.facing;
            // A ray that began on the surface itself would meet it.
            found.place = place + found.facing * (0.01 + found.away * 0.0015);
            return found;
        }

        bool blocked(vec3 from, vec3 toward, uint kinds, float begins, float ends) {
            rayQueryEXT ray;
            const uint first = gl_RayFlagsTerminateOnFirstHitEXT | gl_RayFlagsOpaqueEXT;
            if ((kinds & NEAR) != 0) rayQueryInitializeEXT(ray, near_world, first, kinds, from, begins, toward, ends);
            else rayQueryInitializeEXT(ray, land, first, kinds, from, begins, toward, ends);
            while (rayQueryProceedEXT(ray)) { }
            return rayQueryGetIntersectionTypeEXT(ray, true) != gl_RayQueryCommittedIntersectionNoneEXT;
        }

        uint far_things(vec3 from) { return length(from.xz - view.full.xy) < view.full.z ? STANDING : STANDING | HORIZON; }

        // How far a ray goes before it leaves the full world; nothing when it starts outside.
        float leaves_full_world(vec3 from, vec3 toward) {
            vec2 middle = from.xz - view.full.xy;
            if (length(middle) >= view.full.w || any(lessThan(from.xz, view.bounds.xy)) || any(greaterThanEqual(from.xz, view.bounds.zw))) return 0.0;
            float slant = dot(toward.xz, toward.xz);
            if (slant < 0.000001) return 100000.0;
            float along = dot(middle, toward.xz);
            float rim = (-along + sqrt(along * along - slant * (dot(middle, middle) - view.full.w * view.full.w))) / slant;
            vec2 edge = max((view.bounds.xy - from.xz) / toward.xz, (view.bounds.zw - from.xz) / toward.xz);
            return min(rim, min(edge.x, edge.y));
        }

        // Sixteen neighbours each take another of sixteen parts of whatever is looked at. Smoothing puts them together.
        int part_of(ivec2 at) {
            ivec2 cell = at & 3; int mixed = cell.x ^ cell.y;
            return ((mixed & 1) << 3) | ((cell.y & 1) << 2) | (mixed & 2) | ((cell.y & 2) >> 1);
        }
        vec3 beside_of(vec3 axis) { return normalize(abs(axis.y) < 0.99 ? cross(axis, vec3(0.0, 1.0, 0.0)) : vec3(1.0, 0.0, 0.0)); }
        vec3 around(vec3 axis, float turn, float reach) {
            vec3 side = beside_of(axis);
            return (side * cos(turn) + cross(axis, side) * sin(turn)) * reach;
        }

        float sun_seen(Surface at, int part) {
            if (view.sun.w < 0.0) return 1.0;
            if (dot(at.facing, view.sun.xyz) < -0.1) return 0.0;
            vec3 toward = normalize(view.sun.xyz + around(view.sun.xyz, float(part) * 2.39996, sqrt((float(part) + 0.5) / 16.0) * view.sun.w));
            float leaves = leaves_full_world(at.place, toward);
            if (leaves > 0.0 && blocked(at.place, toward, NEAR, 0.0, leaves + 60.0)) return 0.0;
            if (blocked(at.place, toward, far_things(at.place), leaves, 20000.0)) return 0.0;
            // The distant ground is a little coarser for rays than it looks, so it may lie above the very place they begin at.
            return blocked(at.place, toward, FAR, max(6.0, leaves), 20000.0) ? 0.0 : 1.0;
        }
        float sky_open(Surface at, int part) {
            // Corners darken until, far off, what they darken is only a few dots across.
            float gone = smoothstep(300.0, 700.0, at.away);
            if (gone >= 1.0) return 1.0;
            float share = (float(part) + 0.5) / 16.0;
            vec3 toward = normalize(at.facing * sqrt(1.0 - share) + around(at.facing, float(part) * 2.39996, sqrt(share)));
            uint around_it = leaves_full_world(at.place, toward) > 0.0 ? NEAR : FAR | far_things(at.place);
            return blocked(at.place, toward, around_it, 0.0, 0.3 + 2.2 * fract(float(part) * 0.618034)) ? gone : 1.0;
        }
        void sun_and_sky(ivec2 at) {
            Surface seen = surface_at(min(at * what.share + what.share / 2, size() - 1));
            if (seen.away <= 0.0) { keep(at, vec4(1.0, 0.0, 1.0, 0.0)); return; }
            int part = part_of(at);
            keep(at, vec4(sun_seen(seen, part), seen.away, sky_open(seen, part), 0.0));
        }

        vec4 raw_at(ivec2 at) { return texelFetch(raw, clamp(at, ivec2(0), answers() - 1) + ivec2(what.beside, 0), 0); }
        void smoothed(ivec2 at) {
            vec4 own = raw_at(at); vec2 sum = vec2(0.0); float all = 0.0;
            for (int y = -2; y < 2; y++)
                for (int x = -2; x < 2; x++) {
                    vec4 other = raw_at(at + ivec2(x, y));
                    if (abs(other.g - own.g) > own.g * 0.02) continue;
                    sum += other.rb; all += 1.0;
                }
            vec2 found = all > 0.0 ? sum / all : own.rb;
            keep(at, vec4(found.x, own.g, found.y, 0.0));
        }

        void lamps(ivec2 at) {
            Surface seen = surface_at(min(at * what.share + what.share / 2, size() - 1)); ivec3 kept = ivec3(0);
            if (seen.away > 0.0)
                for (int lamp = 0; lamp < what.lamps; lamp++) {
                    vec3 way = view.lamps[lamp].xyz - seen.place; float far = length(way); float reach = view.lamps[lamp].w;
                    if (far >= abs(reach) || dot(way, seen.facing) <= 0.0) continue;
                    if (blocked(seen.place, way / far, reach < 0.0 ? THINGS : THINGS | SHELL, 0.0, far - min(0.2, far * 0.5))) kept[lamp >> 3] |= 1 << (lamp & 7);
                }
            keep(at, vec4(float(kept.x), seen.away, float(kept.y), float(kept.z)));
        }

        void main() {
            ivec2 at = ivec2(gl_GlobalInvocationID.xy);
            if (any(greaterThanEqual(at, answers()))) return;
            if (what.pass == 0) sun_and_sky(at); else if (what.pass == 1) smoothed(at); else lamps(at);
        }
        """;
}
