#version 460
#extension GL_GOOGLE_include_directive : require
#include "share.glsl"
// Lays the traced shade over the lit picture. The blend multiplies, so black
// stays black and a pixel with all its light is untouched.
layout(push_constant) uniform View {
    ivec2 size;
    int stride;
    int downsample;
    int bits;
    float slope;
    float strength;
    int mode;
    float nearest;
    float farthest;
} view;
layout(set=0, binding=0, std430) readonly buffer Depth { uint depth[]; };
layout(set=0, binding=3, std430) readonly buffer Shade { uvec2 result[]; };
layout(location=0) out vec4 colour;

float distanceAt(ivec2 p) {
    uint z = depth[p.y*view.size.x+p.x];
    float raw = view.bits == 24 ? float(z & 0xffffffu)/16777215.0 : uintBitsToFloat(z);
    if (raw <= 0. || raw >= .9999999) return 0.;
    return view.nearest*view.farthest/(view.farthest-raw*(view.farthest-view.nearest));
}

void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    float z = distanceAt(p);
    colour = vec4(1);
    if (z <= 0.) return;
    ivec2 count = (view.size+view.downsample-1)/view.downsample;
    ivec2 block = p/view.downsample;
    vec3 sum = vec3(0);
    float total = 0.;
    // Only samples of this same surface, by distance and by nearness.
    for (int y=-1; y<=1; ++y) for (int x=-1; x<=1; ++x) {
        ivec2 k = block+ivec2(x,y);
        if (any(lessThan(k,ivec2(0))) || any(greaterThanEqual(k,count))) continue;
        uvec2 v = result[k.y*count.x+k.x];
        vec2 delta = vec2(k*view.downsample+view.downsample/2-p)/float(view.downsample);
        float weight = exp2(-1.6*dot(delta,delta)-60.*abs(uintBitsToFloat(v.x)-z)/z);
        total += weight;
        sum += weight*unpack(v.y);
    }
    if (total > 1e-6) colour.rgb = mix(vec3(1),sum/total,min(1.,view.strength));
}
