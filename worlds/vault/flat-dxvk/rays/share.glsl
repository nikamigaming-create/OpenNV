// How much of the drawn light is left, or more than all of it where a
// flashlight adds some. Ten bits a colour, finest near black, exact at one.
const float AirSteps = 4.;     // what hangs in the air is kept this much larger, for finer steps near black
uint pack(vec3 share) {
    uvec3 v = uvec3(round(sqrt(clamp(share,vec3(0),vec3(15.9)))*256.));
    return v.r | v.g << 10 | v.b << 20;
}
vec3 unpack(uint v) {
    vec3 root = vec3(v & 1023u,(v >> 10) & 1023u,(v >> 20) & 1023u)/256.;
    return root*root;
}
