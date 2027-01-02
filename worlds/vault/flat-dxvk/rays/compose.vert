#version 460
void main() {
    vec2 coord=vec2((gl_VertexIndex<<1)&2,gl_VertexIndex&2);
    gl_Position = vec4(2.0*coord-1.0,0,1);
}
