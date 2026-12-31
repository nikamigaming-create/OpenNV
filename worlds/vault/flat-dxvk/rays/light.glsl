// What the rays ask of the scene: is the way free, and what do the sun, the
// lamps and the flashlight give to a place that they can see.
layout(set=0, binding=2) uniform accelerationStructureEXT scene;

const uint Solid = 1;

// The flashlight sits below the right eye, so what it meets throws a shadow
// that can be seen. It takes the place of the glow that the game puts around
// the player when the Pip-Boy light is on.
const vec3 Bulb = vec3(2.6,2.4,2.0);
const float Reach = 500.;

rayQueryEXT q;

// Whole surfaces stop a ray at once. Only those with holes are asked about.
void follow() {
    while (rayQueryProceedEXT(q)) {
        if (rayQueryGetIntersectionTypeEXT(q,false) == gl_RayQueryCandidateIntersectionTriangleEXT
            && covered(cut[rayQueryGetIntersectionInstanceCustomIndexEXT(q,false)],
                       rayQueryGetIntersectionPrimitiveIndexEXT(q,false),rayQueryGetIntersectionBarycentricsEXT(q,false)))
            rayQueryConfirmIntersectionEXT(q);
    }
}

bool blocked(vec3 from, vec3 towards, float near, float far) {
    rayQueryInitializeEXT(q,scene,gl_RayFlagsTerminateOnFirstHitEXT,Solid,from,near,towards,far);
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

vec3 flashlight(vec3 from, vec3 n, float near) {
    if (eye.flashlight <= 0.) return vec3(0);
    vec3 to = eye.right*14.-eye.up*10.-from;
    float far = length(to), cone = smoothstep(.9,.975,-dot(to,eye.forward)/far);
    vec3 beam = Bulb*cone*max(0.,dot(n,to)/far)/(1.+far*far/(Reach*Reach));
    return dot(beam,vec3(1)) > .01 && !blocked(from,to/far,near,far-2.) ? beam : vec3(0);
}
