// The Filthy flashlight, with the numbers of our own headset version: a bright
// core of nine degrees, stray light out to thirty-two, thirty-five metres of
// reach and a warm bulb.
const vec3 Bulb = vec3(1.,.93,.78)*1.3;
const float Outer = .9612617, Inner = .9969446, Range = 2450.;

// What a place in the beam gets, by its angle to the middle and its distance.
float beam(float turned, float far) {
    float x = far/1000.;
    return .85*smoothstep(Outer,Inner,turned)*(1.-smoothstep(.72,1.,far/Range))/(1.+x*x);
}
