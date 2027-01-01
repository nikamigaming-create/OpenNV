#version 460
#extension GL_EXT_samplerless_texture_functions : require

// Laying pictures on top of each other softens them a little. This brings fine edges back, but never beyond what the
// pixels around them hold, so nothing gets a bright rim. After AMD's "robust contrast adaptive sharpening" (MIT).
layout(set=0, binding=1) uniform texture2D steadied;
layout(location=0) out vec4 shown;

const float Most = .1875, Share = .8;

void main() {
    ivec2 p = ivec2(gl_FragCoord.xy), last = textureSize(steadied,0)-1;
    vec3 here = texelFetch(steadied,p,0).rgb, sum = vec3(0), low = vec3(1), high = vec3(0);
    for (int i=0; i<4; ++i) {
        ivec2 o = ivec2[4](ivec2(-1,0),ivec2(1,0),ivec2(0,-1),ivec2(0,1))[i];
        vec3 c = texelFetch(steadied,clamp(p+o,ivec2(0),last),0).rgb;
        sum += c;
        low = min(low,c);
        high = max(high,c);
    }
    vec3 room = max(-low/max(4.*high,1e-4),(1.-high)/min(4.*low-4.,-1e-4));
    float less = clamp(max(room.r,max(room.g,room.b)),-Most,0.)*Share;
    vec3 c = clamp((here+less*sum)/(1.+4.*less),0.,.998);
    shown = vec4(c/(1.-max(c.r,max(c.g,c.b))),1);       // the squeeze of steady.frag undone
}
