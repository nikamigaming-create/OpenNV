#version 460
#extension GL_GOOGLE_include_directive : require
#include "view.glsl"

layout(set=0, binding=3, std430) readonly buffer Visibility { vec2 result[]; };
layout(location=0) out vec4 colour;

void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    float z = linearDepth(p);
    ivec2 count = grid(view.size,view.downsample);
    ivec2 block = p/view.downsample;
    float total = 0.;
    float sum = 0.;
    // Combine only samples near this surface in both depth and screen space.
    if (z>0.) {
        for (int y=-1; y<=1; ++y) for (int x=-1; x<=1; ++x) {
            ivec2 k = block + ivec2(x,y);
            if (any(lessThan(k,ivec2(0))) || any(greaterThanEqual(k,count))) continue;
            vec2 v = result[k.y*count.x+k.x];
            vec2 delta = vec2(k*view.downsample+view.downsample/2-p)/float(view.downsample);
            float weight = exp2(-1.6*dot(delta,delta)-60.*abs(v.x-z)/z);
            total += weight;
            sum += weight*v.y;
        }
    }
    float ao = sum/max(.001,total);
    float shade = clamp(ao*view.strength,0.,.65);
    // The diagnostic view shows visibility before the game's tone mapper.
    // Both paths preserve the original HDR alpha channel.
    colour = view.mode == 1 ? vec4(vec3(1.-shade),1.) : vec4(0.,0.,0.,shade);
}
