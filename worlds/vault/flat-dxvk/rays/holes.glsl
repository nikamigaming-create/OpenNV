// What a surface looks like to a ray. Those with holes: fences, leaves, wires. A ray asks the game's own
// picture, still compressed as BC1, BC2 or BC3, whether it met cloth or air.
layout(buffer_reference, std430, buffer_reference_align=8) readonly buffer Corners { vec2 corner[]; };
layout(buffer_reference, std430, buffer_reference_align=4) readonly buffer Blocks { uint word[]; };
struct Cut {
    uvec2 corners, blocks, tone;
    uint wide, tall, kind, limit, toneKind, step;     // step: 1 + where shadow.comp finds its last place, 0 when it stands still
};
layout(set=0, binding=5, std430) readonly buffer Cuts { Cut cut[]; };

// The colour of a whole surface: the smallest size of its picture.
vec3 toneOf(uint which) {
    Cut c = cut[which];
    if (c.toneKind == 0) return vec3(.35);
    uint ends = Blocks(c.tone).word[c.toneKind == 1 ? 0 : 2];
    uvec2 r = uvec2(ends >> 11,ends >> 27) & 31, g = uvec2(ends >> 5,ends >> 21) & 63, b = uvec2(ends,ends >> 16) & 31;
    return vec3(r.x+r.y,g.x+g.y,b.x+b.y)/vec3(62,126,62);
}

float cover(Blocks blocks, uint at, uint kind, uint texel) {
    if (kind == 1) {
        uint ends = blocks.word[at], pick = (blocks.word[at+1] >> (2*texel)) & 3;
        return (ends & 0xffffu) <= ends >> 16 && pick == 3 ? 0. : 255.;
    }
    if (kind == 2) return float((blocks.word[at+texel/8] >> (4*(texel%8))) & 15)*17.;
    uint head = blocks.word[at], bit = 16+3*texel;
    float a = float(head & 255), b = float((head >> 8) & 255);
    uint pick = blocks.word[at+bit/32] >> (bit%32);
    if (bit%32 > 29) pick |= blocks.word[at+bit/32+1] << (32-bit%32);
    pick &= 7;
    if (pick < 2) return pick == 0 ? a : b;
    if (a > b) return mix(a,b,float(pick-1)/7.);
    return pick == 6 ? 0. : pick == 7 ? 255. : mix(a,b,float(pick-1)/5.);
}

bool covered(Cut c, uint triangle, vec2 share) {
    Corners at = Corners(c.corners);
    vec2 place = at.corner[3*triangle]*(1.-share.x-share.y)+at.corner[3*triangle+1]*share.x+at.corner[3*triangle+2]*share.y;
    uvec2 size = uvec2(c.wide,c.tall), texel = min(uvec2(fract(place)*vec2(size)),size-1), block = texel/4;
    uint first = (block.y*((c.wide+3)/4)+block.x)*(c.kind == 1 ? 2 : 4);
    return cover(Blocks(c.blocks),first,c.kind,4*(texel.y%4)+texel.x%4) >= float(c.limit)-.5;
}
