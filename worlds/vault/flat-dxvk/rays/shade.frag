#version 460
#extension GL_GOOGLE_include_directive : require
#extension GL_EXT_samplerless_texture_functions : require
#include "share.glsl"
#include "beam.glsl"
// Lays the traced light over the lit picture. The blend multiplies the picture
// by the share of light that is left and adds what hangs in the air before it.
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
    float torch;        // is the flashlight on
} view;
layout(set=0, binding=0, std430) readonly buffer Depth { uint depth[]; };
layout(set=0, binding=3, std430) readonly buffer Shade { uint result[]; };   // depth, share, air, flashlight, light
layout(set=0, binding=5) uniform texture2D picture;                             // before the rays, for the flashlight and what glows
layout(location=0, index=0) out vec4 air;
layout(location=0, index=1) out vec4 share;

float distanceAt(ivec2 p) {
    uint z = depth[p.y*view.size.x+p.x];
    float raw = view.bits == 24 ? float(z & 0xffffffu)/16777215.0 : uintBitsToFloat(z);
    if (raw <= 0. || raw >= .9999999) return 0.;
    return view.nearest*view.farthest/(view.farthest-raw*(view.farthest-view.nearest));
}

float most(vec3 c) { return max(c.r,max(c.g,c.b)); }

// The picture divided by the light that the game drew it with is the colour of
// the thing itself. The flashlight falls on that, so its grain stays and the
// bright core and the stray light stay apart. Bright things level off softly.
// Our headset version brightens the picture itself. Here the game's own glow
// around the player is still in it, which turned the spot into a flat disc.
vec3 torch(vec3 drawn, vec3 share, vec3 air, vec2 lit, vec3 given) {
    vec3 tone = drawn/max(given,vec3(.04));
    vec3 added = tone/max(1.,most(tone))*Bulb*(1.6*lit.x);
    added /= 1.+.85*most(added);
    return added+Bulb*max(0.,lit.y-.012)*(1.-smoothstep(.25,.9,most(drawn*share+air+added)));
}

void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    float z = distanceAt(p);
    if (z <= 0.) z = 1e6;                      // the sky, as shadow.comp writes it
    ivec2 count = (view.size+view.downsample-1)/view.downsample;
    ivec2 block = p/view.downsample;
    vec3 left = vec3(0), hung = vec3(0), given = vec3(0);
    vec2 lit = vec2(0);
    float total = 0.;
    // Only samples of this same surface, by distance and by nearness. The four
    // kinds of a two by two tile count nearly alike, so no pattern is left.
    for (int y=-1; y<=1; ++y) for (int x=-1; x<=1; ++x) {
        ivec2 k = block+ivec2(x,y);
        if (any(lessThan(k,ivec2(0))) || any(greaterThanEqual(k,count))) continue;
        int at = 5*(k.y*count.x+k.x);
        vec2 delta = vec2(k*view.downsample+view.downsample/2-p)/float(view.downsample);
        float weight = exp2(-.9*dot(delta,delta)-60.*abs(uintBitsToFloat(result[at])-z)/z)+1e-7;
        total += weight;
        left += weight*unpack(result[at+1]);
        hung += weight*unpack(result[at+2]);
        lit += weight*unpackHalf2x16(result[at+3]);
        given += weight*unpack(result[at+4]);
    }
    share = vec4(mix(vec3(1),left/total,min(1.,view.strength)),1);
    air = vec4(hung/total/256.,0);
    vec3 drawn = view.mode >= 5 || view.torch > 0. ? max(texelFetch(picture,p,0).rgb,vec3(0)) : vec3(0);
    // Nothing throws back more light than falls on it. What is brighter than
    // that glows by itself, a bulb or a sign, and no shadow dims it.
    float glows = smoothstep(.9,1.5,most(drawn/max(given/total,vec3(.04))))*smoothstep(.3,.6,most(drawn));
    share.rgb = mix(share.rgb,max(share.rgb,vec3(1)),glows);
    if (view.torch > 0.) air.rgb += torch(drawn,share.rgb,air.rgb,lit/total,given/total);
    // The checks show the share itself in place of the picture.
    if (view.mode == 3 || view.mode == 4 || view.mode == 6) {
        air = vec4(share.rgb+air.rgb,0);
        share = vec4(0,0,0,1);
    }
}
