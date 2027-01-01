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

vec3 lampAt(uint i, vec3 from, vec3 n, out vec3 way, out float far) {
    way = eye.lamp[i].place-from;
    far = length(way);
    float turned = dot(n,way);
    if (far >= eye.lamp[i].radius || turned <= 0. || far < 1.) return vec3(0);
    way /= far;
    float share = far/eye.lamp[i].radius;
    return eye.lamp[i].colour*(1.-share*share)*(turned/far);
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

// What reaches a bit of dust in the air, which has no side to face with. Dust
// throws most light onward, so a sun behind it shows it best.
vec3 inAir(vec3 from, vec3 sight) {
    vec3 sum = vec3(0), best = vec3(0), to = vec3(0);
    float power = .02, reach = 0.;
    for (uint i=0; i<eye.lamps; ++i) {
        if (eye.lamp[i].own > 0.) continue;
        vec3 there = eye.lamp[i].place-from;
        float away = length(there), share = away/eye.lamp[i].radius;
        if (share >= 1.) continue;
        float fade = 1.-share*share;
        vec3 lamp = eye.lamp[i].colour*fade*fade;
        float all = dot(lamp,vec3(1));
        if (all > power) { power = all; best = lamp; to = there; reach = away; }
    }
    if (reach > 0. && !blocked(from,to/max(reach,1e-3),.1,reach-min(32.,reach*.35))) sum += best;
    if (eye.indoors == 0 && dot(eye.sunColour,vec3(1)) > .01) {
        float onward = max(0.,dot(sight,eye.sun));
        if (!blocked(from,eye.sun,.1,eye.reach)) sum += eye.sunColour*(.08+.6*onward*onward*onward*onward);
    }
    return sum;
}
