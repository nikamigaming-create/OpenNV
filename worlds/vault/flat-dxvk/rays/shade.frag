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
    float fogFar, fogSpan, fogPower, fogRed, fogGreen, fogBlue;
    float left, width, top, height;
    float night;        // the game's own fog darkens with the land
} view;
layout(set=0, binding=0, std430) readonly buffer Depth { uint depth[]; };
layout(set=0, binding=3, std430) readonly buffer Shade { uint result[]; };   // depth, share, air, flashlight, light, what the air lets through, movement
layout(set=0, binding=5) uniform texture2D picture;                             // before the rays, for the flashlight and what glows
layout(location=0, index=0) out vec4 air;
layout(location=0, index=1) out vec4 share;

float distanceAt(ivec2 p) {
    uint z = depth[p.y*view.size.x+p.x];
    float raw = view.bits == 24 ? float(z & 0xffffffu)/16777215.0 : uintBitsToFloat(z);
    if (raw <= 0. || raw >= .9999999) return 0.;
    return view.nearest*view.farthest/(view.farthest-raw*(view.farthest-view.nearest));
}

// The fog that the game laid over this place. It hides the thing behind it,
// and no lamp makes it brighter.
float fogged(vec2 at, float z) {
    if (view.fogSpan <= 0. || z >= 1e6) return 0.;
    vec2 uv = at/vec2(view.size);
    float away = z*length(vec3(1.,view.left+uv.x*view.width,view.top-uv.y*view.height));
    return pow(clamp(1.-(view.fogFar-away)/view.fogSpan,0.,1.),view.fogPower);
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
    float total = 0., through = 0.;
    // Only samples of this same surface, by distance and by nearness. The four
    // kinds of a two by two tile count nearly alike, so no pattern is left.
    for (int y=-1; y<=1; ++y) for (int x=-1; x<=1; ++x) {
        ivec2 k = block+ivec2(x,y);
        if (any(lessThan(k,ivec2(0))) || any(greaterThanEqual(k,count))) continue;
        int at = 7*(k.y*count.x+k.x);
        vec2 delta = vec2(k*view.downsample+view.downsample/2-p)/float(view.downsample);
        float weight = exp2(-.9*dot(delta,delta)-60.*abs(uintBitsToFloat(result[at])-z)/z)+1e-7;
        total += weight;
        left += weight*unpack(result[at+1]);
        hung += weight*unpack(result[at+2]);
        lit += weight*unpackHalf2x16(result[at+3]);
        given += weight*unpack(result[at+4]);
        through += weight*uintBitsToFloat(result[at+5]);
    }
    share = vec4(mix(vec3(1),left/total,min(1.,view.strength)),1);
    air = vec4(hung/total/AirSteps,0);
    vec3 drawn = view.mode >= 5 || view.torch > 0. ? max(texelFetch(picture,p,0).rgb,vec3(0)) : vec3(0), fog = vec3(0);
    if (view.mode >= 5) {
        float thick = fogged(gl_FragCoord.xy,z);
        fog = min(drawn,vec3(view.fogRed,view.fogGreen,view.fogBlue)*thick);
        drawn -= fog;
        fog *= 1.-.5*view.night;
        given *= 1.-.95*thick;
    }
    // Nothing throws back more light than falls on it. What is brighter than
    // that glows by itself, a bulb or a sign, and no shadow dims it.
    float glows = smoothstep(.9,1.5,most(drawn/max(given/total,vec3(.04))))*smoothstep(.3,.6,most(drawn));
    // Nor does a lamp next to it change its colour.
    share.rgb = mix(share.rgb,view.mode >= 5 ? vec3(1.2) : max(share.rgb,vec3(1)),glows);
    // What is already bright keeps its own colour and only gets lighter.
    if (view.mode >= 5) share.rgb = mix(share.rgb,vec3(dot(share.rgb,vec3(.3333))),.85*smoothstep(.3,.7,most(drawn)));
    // A lamp that shines harder must not burn its wall out to plain white.
    if (view.mode >= 5) share.rgb /= 1.+.7*max(0.,most(drawn*share.rgb)-max(.5,most(drawn)));
    if (view.torch > 0.) air.rgb += torch(drawn,share.rgb,air.rgb,lit/total,given/total);
    // Mist hides the thing, its glow and the game's own fog alike. Otherwise
    // far hills would shine brighter than the sky behind them.
    through /= total;
    share.rgb *= through;
    // The checks show the share itself in place of the picture.
    if (view.mode == 3 || view.mode == 4 || view.mode == 6) {
        air = vec4(share.rgb+air.rgb,0);
        share = vec4(0,0,0,1);
    } else if (view.mode >= 5) {
        air.rgb += drawn*share.rgb+fog*through;
        share = vec4(0,0,0,1);
    }
}
