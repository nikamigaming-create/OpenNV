#version 460
layout(location=0) in vec2 across;
layout(location=1) in flat vec3 colour;
layout(location=0) out vec4 light;

void main() {
    light = vec4(colour*max(0.,exp2(-5.*dot(across,across))-.03),0);
}
