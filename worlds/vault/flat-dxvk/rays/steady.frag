#version 460
#extension GL_EXT_samplerless_texture_functions : require

// Each picture is drawn a fraction of a pixel aside from the last. Put on top of each other where they show the
// same spot of the world, they give every edge, leaf and wire its true share of a pixel, and nothing flickers.
layout(push_constant) uniform Past {
    vec4 across, down, away;    // from a pixel and its distance to where the last picture had it
    ivec2 size;
    vec2 aside;                 // how far this picture was moved, in pixels
    float nearest, farthest;
    int bits;
    float trust;                // 0 when there is no last picture of this place
    int downsample;
} past;
layout(set=0, binding=0, std430) readonly buffer Depth { uint depth[]; };
layout(set=0, binding=1) uniform texture2D now;
layout(set=0, binding=2) uniform sampler2D kept;      // squeezed colours, and how many pictures are in them, plus Mover
layout(set=0, binding=3, std430) readonly buffer Shade { uint result[]; };   // as in shadow.comp: a distance first, a movement last
layout(location=0) out vec4 keep;

const float Most = 20.;         // pictures that count at most
const float Mover = 64.;        // marks what moves by itself

// One glaring pixel must not outweigh all others.
vec3 squeeze(vec3 c) { return c/(1.+max(c.r,max(c.g,c.b))); }
vec3 toTone(vec3 c) { return vec3(dot(c,vec3(.25,.5,.25)),.5*(c.r-c.b),.5*c.g-.25*(c.r+c.b)); }
vec3 fromTone(vec3 t) { float g = t.x-t.z; return vec3(g+t.y,t.x+t.z,g-t.y); }

// Distance along the view, or zero in the sky.
float distanceAt(ivec2 p) {
    uint z = depth[p.y*past.size.x+p.x];
    float raw = past.bits == 24 ? float(z & 0xffffffu)/16777215. : uintBitsToFloat(z);
    return raw <= 0. || raw >= .9999999 ? 0. : past.nearest*past.farthest/(past.farthest-raw*(past.farthest-past.nearest));
}

// How something that moves by itself went on since the last picture, as the rays found it. Zero is what stands still.
uint movement(ivec2 p, float z) {
    ivec2 count = (past.size+past.downsample-1)/past.downsample, block = p/past.downsample;
    float best = .02;
    uint found = 0;
    for (int y=-1; y<=1; ++y) for (int x=-1; x<=1; ++x) {
        ivec2 k = block+ivec2(x,y);
        if (any(lessThan(k,ivec2(0))) || any(greaterThanEqual(k,count))) continue;
        int at = 7*(k.y*count.x+k.x);
        vec2 to = vec2(k*past.downsample+past.downsample/2-p);
        float off = abs(uintBitsToFloat(result[at])-z)/z+.0005*dot(to,to);
        if (off < best) { best = off; found = result[at+6]; }
    }
    return found;
}

// Catmull-Rom in five looks: plain blending would soften the picture a little more each time.
vec3 recall(vec2 at) {
    vec2 mid = floor(at-.5)+.5, f = at-mid, texel = 1./vec2(past.size);
    vec2 w0 = f*(-.5+f*(1.-.5*f)), w1 = 1.+f*f*(-2.5+1.5*f), w2 = f*(.5+f*(2.-1.5*f)), w3 = f*f*(-.5+.5*f);
    vec2 w12 = w1+w2, p0 = (mid-1.)*texel, p12 = (mid+w2/w12)*texel, p3 = (mid+2.)*texel;
    float a = w12.x*w0.y, b = w0.x*w12.y, c = w12.x*w12.y, d = w3.x*w12.y, e = w12.x*w3.y;
    vec3 sum = textureLod(kept,vec2(p12.x,p0.y),0).rgb*a+textureLod(kept,vec2(p0.x,p12.y),0).rgb*b+textureLod(kept,p12,0).rgb*c
              +textureLod(kept,vec2(p3.x,p12.y),0).rgb*d+textureLod(kept,vec2(p12.x,p3.y),0).rgb*e;
    return max(sum/(a+b+c+d+e),0.);
}

void main() {
    ivec2 p = ivec2(gl_FragCoord.xy), last = past.size-1;
    vec3 sum = vec3(0), mean = vec3(0), square = vec3(0);
    float total = 0., close = 0.;
    for (int y=-1; y<=1; ++y) for (int x=-1; x<=1; ++x) {
        ivec2 q = clamp(p+ivec2(x,y),ivec2(0),last);
        vec3 c = toTone(squeeze(max(texelFetch(now,q,0).rgb,0.)));
        vec2 off = vec2(x,y)-past.aside;
        float w = exp(-2.3*dot(off,off));
        sum += w*c;
        total += w;
        mean += c;
        square += c*c;
        float z = distanceAt(q);
        if (z > 0. && (close == 0. || z < close)) close = z;     // an edge moves with what is in front
    }
    vec3 fresh = sum/total;
    mean /= 9.;
    vec3 spread = sqrt(max(square/9.-mean*mean,0.));

    vec2 uv = (vec2(p)+.5)/vec2(past.size);
    vec4 spot = close > 0. ? vec4(close*vec3(1,uv),1) : vec4(1,uv,0);
    float z = dot(past.away,spot);
    vec2 was = vec2(dot(past.across,spot),dot(past.down,spot))/max(z,1e-4);
    uint moves = close > 0. ? movement(p,close) : 0;
    if (moves != 0) {
        was = uv+unpackHalf2x16(moves)/vec2(past.size);
        z = 1.;
    }
    vec3 tone = fresh;
    float count = 1.;
    if (past.trust > 0. && z > 0. && all(greaterThan(was,vec2(0))) && all(lessThan(was,vec2(1)))) {
        vec4 counts = textureGather(kept,was,3);
        bvec4 movers = greaterThan(counts,vec4(Mover));
        // Ground that a person has just left was not in the last picture, and neither was someone who just came into view.
        // Along its outline both are there, and a few pictures are enough to keep it smooth.
        bool strange = moves == 0 ? all(movers) : !any(movers), outline = moves == 0 && any(movers);
        counts = mod(counts,Mover);
        float worth = strange ? 0. : min(min(min(counts.x,counts.y),min(counts.z,counts.w)),outline ? 3. : Most);
        vec3 before = toTone(recall(was*vec2(past.size)));
        // What the last pictures had may stay as far as the nearest pixels allow it. Something else came into view beyond that.
        vec3 apart = before-mean, room = 1.4*spread+.004;
        float over = max(max(abs(apart.x)/room.x,abs(apart.y)/room.y),max(abs(apart.z)/room.z,1.));
        before = mean+apart/over;
        count = min(worth*mix(1.,.6,clamp(over-1.,0.,1.))+1.,Most);
        tone = mix(before,fresh,1./count);
    }
    keep = vec4(clamp(fromTone(tone),0.,.998),count+(moves != 0 ? Mover : 0.));
}
