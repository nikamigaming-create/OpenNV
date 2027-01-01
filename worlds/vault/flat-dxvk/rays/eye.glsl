// The same layouts as exchange.hpp. Places are relative to the camera, along
// the game's own axes.
struct Lamp {
    vec3 place; float radius;
    vec3 colour; float own;
};
layout(set=0, binding=1, std430) readonly buffer Scene {
    vec3 origin; uint indoors;
    vec3 forward; float nearest;
    vec3 right; float farthest;
    vec3 up; float left;
    vec3 ambient; float width;
    vec3 sunColour; float top;
    vec3 sun; float height;
    uint lamps; uint objects; float reach; float flashlight;
    float seconds; float air; uint memory; uint where;
    vec3 torch; uint frame;
    vec4 ghost[16];
    uint ghosts; uint spare; vec2 aside;
    Lamp lamp[192];
} eye;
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

// Distance along the view, or zero where nothing was drawn.
float distanceAt(ivec2 p) {
    p = clamp(p,ivec2(0),view.size-1);
    uint z = depth[p.y*view.size.x+p.x];
    float raw = view.bits == 24 ? float(z & 0xffffffu)/16777215.0 : uintBitsToFloat(z);
    if (raw <= 0. || raw >= .9999999) return 0.;
    return eye.nearest*eye.farthest/(eye.farthest-raw*(eye.farthest-eye.nearest));
}

vec3 rayAt(ivec2 p) {
    vec2 uv = (vec2(p)+.5)/vec2(view.size);
    return eye.forward+eye.right*(eye.left+uv.x*eye.width)+eye.up*(eye.top-uv.y*eye.height);
}

vec3 placeAt(ivec2 p) {
    p = clamp(p,ivec2(0),view.size-1);
    return rayAt(p)*distanceAt(p);
}
