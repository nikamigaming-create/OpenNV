#version 460
#extension GL_GOOGLE_include_directive : require
#include "share.glsl"
struct Speck { vec2 place; float size; uint colour; };
layout(set=0, binding=4, std430) readonly buffer Dust { Speck speck[]; };
layout(push_constant) uniform View { ivec2 size; } view;
layout(location=0) out vec2 across;
layout(location=1) out flat vec3 colour;

void main() {
    Speck s = speck[gl_VertexIndex/6];
    const vec2 Corner[6] = vec2[](vec2(-1),vec2(1,-1),vec2(1),vec2(-1),vec2(1),vec2(-1,1));
    across = Corner[gl_VertexIndex%6];
    colour = unpack(s.colour);
    gl_Position = s.size > 0. ? vec4(s.place+across*s.size*4./vec2(view.size),0,1) : vec4(2,2,0,1);
}
