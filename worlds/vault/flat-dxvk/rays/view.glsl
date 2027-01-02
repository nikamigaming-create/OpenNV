// The reconstructed surface contains only first-hit samples from this view.
// Coordinates are in approximate near-plane units. No world-space light or
// off-screen geometry is inferred from the buffer.
layout(push_constant) uniform View {
    ivec2 size;
    int stride;
    int downsample;
    int bits;
    float slope;
    float strength;
    int mode;
} view;
layout(set=0, binding=0, std430) readonly buffer Depth { uint depth[]; };

ivec2 grid(ivec2 n, int stepSize) {
    return (n+stepSize-1)/stepSize;
}

float linearDepth(ivec2 p) {
    uint z = depth[clamp(p.y, 0, view.size.y-1)*view.size.x+clamp(p.x, 0, view.size.x-1)];
    float raw = view.bits == 24 ? float(z & 0xffffffu)/16777215.0 : uintBitsToFloat(z);
    return raw > 0.0 && raw < .999998 ? 1.0/(1.00005-raw) : 0.0;
}

vec3 positionAt(ivec2 p) {
    p = clamp(p, ivec2(0), view.size-1);
    vec2 xy = (2.0*vec2(p)+1.0-vec2(view.size))*(view.slope/float(view.size.y));
    return vec3(xy.x, -xy.y, 1.0)*linearDepth(p);
}
