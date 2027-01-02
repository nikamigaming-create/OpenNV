// What the rays ask of the scene: is the way free, and what do the sun, the
// lamps and the flashlight give to a place that they can see.
layout(set=0, binding=2) uniform accelerationStructureEXT scene;

const uint Solid = 1;

#include "beam.glsl"

rayQueryEXT q;

// Light in the air and light off the walls pass a leaf or a wire by.
#ifndef Passing
#define Passing gl_RayFlagsNoneEXT
#endif

// Whole surfaces stop a ray at once. Only those with holes are asked about,
// and a ray that has met so many leaves will not come through the bush.
void follow() {
    for (int asked=0; rayQueryProceedEXT(q); ++asked) {
        if (asked == 24) {
            rayQueryConfirmIntersectionEXT(q);
            rayQueryTerminateEXT(q);
            return;
        }
        if (rayQueryGetIntersectionTypeEXT(q,false) == gl_RayQueryCandidateIntersectionTriangleEXT
            && covered(cut[rayQueryGetIntersectionInstanceCustomIndexEXT(q,false)],
                       rayQueryGetIntersectionPrimitiveIndexEXT(q,false),rayQueryGetIntersectionBarycentricsEXT(q,false)))
            rayQueryConfirmIntersectionEXT(q);
    }
}

bool blocked(vec3 from, vec3 towards, float near, float far) {
    rayQueryInitializeEXT(q,scene,gl_RayFlagsTerminateOnFirstHitEXT|Passing,Solid,from,near,towards,far);
    follow();
    return rayQueryGetIntersectionTypeEXT(q,true) != gl_RayQueryCommittedIntersectionNoneEXT;
}

// Grass is not in the copy. Its blades are thinner than a pixel and sway, so a side guessed from the pixels around is
// another one in every picture. Whatever is drawn before all that the rays know gets the light of level ground at its place,
// and so does what stands before the open sea or the sky, where the rays meet nothing.
bool grass(ivec2 p, float z) {
    if (eye.indoors != 0) return false;
    rayQueryInitializeEXT(q,scene,gl_RayFlagsNoneEXT,Solid,vec3(0),eye.nearest,rayAt(p),eye.farthest);
    follow();
    return rayQueryGetIntersectionTypeEXT(q,true) == gl_RayQueryCommittedIntersectionNoneEXT
        || rayQueryGetIntersectionTEXT(q,true) > z*1.005+1.;
}

vec3 edge(ivec2 p, vec3 centre, ivec2 offset) {
    vec3 a = centre-placeAt(p-offset), b = placeAt(p+offset)-centre;
    return dot(a,a) < dot(b,b) ? a : b;
}

// The side of the drawn surface that faces the camera, or zero on a seam.
vec3 facing(ivec2 p, vec3 place) {
    vec3 n = cross(edge(p,place,ivec2(1,0)),edge(p,place,ivec2(0,1)));
    if (dot(n,n) < 1e-12) return vec3(0);
    n = normalize(n);
    return dot(n,place) > 0. ? -n : n;
}

// The game's meshes have flat faces, which it lights as if they were round.
// So does this: the sides seen close by on the same surface count as well.
vec3 rounded(ivec2 p, vec3 place, vec3 n, float z, float turn) {
    float pixels = clamp(30.*float(view.size.x)/(eye.width*z),2.,float(view.size.x)*.03);
    vec3 sum = n;
    for (int i=0; i<5; ++i) {
        float angle = (float(i)+turn)*2.39996;
        ivec2 k = p+ivec2(round(sqrt((float(i)+.5)/5.)*pixels*vec2(cos(angle),sin(angle))));
        vec3 there = placeAt(k), to = there-place;
        if (there == vec3(0) || dot(to,to) > 6400. || abs(dot(n,to)) > .5*length(to)+1.) continue;
        vec3 side = facing(clamp(k,ivec2(0),view.size-1),there);
        sum += side*smoothstep(.4,.7,dot(side,n));
    }
    return normalize(sum);
}

vec3 lampAt(uint i, vec3 from, vec3 n, out vec3 way, out float far) {
    way = eye.lamp[i].place-from;
    far = length(way);
    float turned = dot(n,way);
    if (far >= eye.lamp[i].radius || turned <= 0. || far < 1.) return vec3(0);
    way /= far;
    float share = far/eye.lamp[i].radius;
    return eye.lamp[i].colour*(1.-share*share)*(turned/far);
}

// The moon is the only light of the sky that is bluer than it is red.
float night() {
    return eye.indoors == 0 ? smoothstep(1.05,1.2,eye.sunColour.b/max(eye.sunColour.r,1e-3)) : 0.;
}

// Where the light of the sky comes from. The game keeps its moon just above the
// hills, and nearly everything would stand in shadow. Ours looks down from higher up.
vec3 skyward() {
    return normalize(vec3(eye.sun.xy,max(eye.sun.z,.75*night())));
}

// How much of the night's even light, of its moon and of its sky is left. The dark stays dark, and the lamps are what one sees by.
const float NightFill = .4, NightMoon = .55, NightFar = .5, NightSky = .7;

const float Reach = 3.;     // in the lamp's own radius, for the lamps that reach furthest

// The same lamp as a real one would shine: much stronger close by, and on past
// the edge where the game cuts it off.
vec3 lampGives(uint i, vec3 from, vec3 n, out vec3 way, out float far) {
    way = eye.lamp[i].place-from;
    far = length(way);
    float turned = dot(n,way), share = far/eye.lamp[i].radius;
    // A bed of glowing plants shines cold and from all over, so its light
    // crosses a cave floor. A bulb or a flame is warm and small. The big cold
    // lamps are the ones that only fill a hall. One that stands alone is a
    // jukebox or a sign, and shines like any bulb.
    vec3 colour = eye.lamp[i].colour;
    float bed = eye.lamp[i].own < 0. ? smoothstep(1.1,1.5,max(colour.g,colour.b)/max(colour.r,1e-3))*(1.-smoothstep(330.,450.,eye.lamp[i].radius)) : 0.;
    float end = share/mix(2.,Reach,bed);
    if (end >= 1. || turned <= 0. || far < 1.) return vec3(0);
    way /= far;
    float fade = 1.-end*end*end*end;
    // A bulb is wide and its glow comes from around it, so a floor that it only
    // grazes still gets some, and a whole bed of mushrooms is wider still.
    float turn = turned/far, wide = mix(.06,.4,bed);
    // In the open at night a lamp or a fire is the brightest thing around.
    return colour*(1.+.9*night())*(mix(3.,4.5,bed)*fade*fade/(1.+mix(7.,4.5,bed)*share*share))*((turn+wide*smoothstep(0.,.1,turn))/(1.+wide));
}

// The bulb sits inside its own fitting, which must not block it.
bool lampBlocked(vec3 from, vec3 way, float near, float far) {
    return blocked(from,way,near,far-min(32.,far*.35));
}

// The beam at a place, before anything stands in its way.
float beamAt(vec3 from, out vec3 way, out float far) {
    way = eye.torch-from;
    far = max(length(way),1e-3);
    way /= far;
    return eye.flashlight > 0. ? beam(-dot(way,eye.forward),far) : 0.;
}

vec3 flashlight(vec3 from, vec3 n, float near) {
    vec3 way;
    float far, power = beamAt(from,way,far)*max(0.,dot(n,way));
    return power > .005 && !blocked(from,way,near,far-2.) ? Bulb*power : vec3(0);
}

// What the nearest lamp gives to a bit of dust in the air, which has no side to face with.
vec3 inAir(vec3 from) {
    vec3 sum = vec3(0), best = vec3(0), to = vec3(0);
    float power = .02, reach = 0., late = night();
    for (uint i=0; i<eye.lamps; ++i) {
        if (eye.lamp[i].own > 0.) continue;
        vec3 there = eye.lamp[i].place-from;
        float away = length(there), share = away/eye.lamp[i].radius;
        if (share >= 1.) continue;
        float fade = 1.-share*share;
        vec3 lamp = eye.lamp[i].colour*fade*fade;
        // At night the glow is thick around the bulb and thin further out. The
        // big lamps that only fill a street stay out, or they lay a veil over the sky.
        lamp *= mix(1.,4./(1.+24.*share*share)*(1.-.85*smoothstep(500.,1100.,eye.lamp[i].radius)),late);
        float all = dot(lamp,vec3(1));
        if (all > power) { power = all; best = lamp; to = there; reach = away; }
    }
    if (reach > 0. && !blocked(from,to/max(reach,1e-3),.1,reach-min(32.,reach*.35))) sum += best*(1.+late);
    return sum;
}
