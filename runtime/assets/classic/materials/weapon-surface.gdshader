shader_type spatial;

// The surface of our own weapons. The original's picture gives the colours, the model says what each part is made of and where its
// edges and corners are, and everything finer than the picture's own dots is made here: brushed steel, scratches, chipped edges,
// wood grain, pores, thumb marks, oil and dirt. All of it is laid out in metres on the model, so it stays sharp at any distance.
uniform sampler2D surface : source_color, filter_linear_mipmap_anisotropic;
uniform vec4 part = vec4(0.0, 0.0, 1.0, 1.0);
uniform vec2 metres = vec2(1.0);
uniform vec3 mean = vec3(0.2);
uniform vec3 tint = vec3(0.2);
uniform vec4 base_factor = vec4(1.0);
uniform float hue = 0.35;
uniform float contrast = 1.0;
uniform float wear = 0.5;
uniform float roughness_value = 0.8;
uniform float metallic_value = 0.0;
uniform bool turned = false;
uniform float wasteland = 1.0; // how long it has lain about in the dust: 0 is as it left the workshop
// The picture, and how far it is followed.
uniform sampler2D portrait : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float likeness = 0.0;
// 0 coated metal, 1 bare metal, 2 wood, 3 cloth and leather, 4 plastic and rubber.
uniform int stuff = 0;
uniform bool upright = false; // blades and clubs stand on end, so their length runs up

varying vec3 place;
varying vec3 facing;
varying flat float piece;

float hash1(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
float hash2(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float hash3(vec3 q) { q = fract(q * 0.1031); q += dot(q, q.zyx + 31.32); return fract((q.x + q.y) * q.z); }
float cloud(vec3 p) {
    vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(hash3(i), hash3(i + vec3(1, 0, 0)), f.x), mix(hash3(i + vec3(0, 1, 0)), hash3(i + vec3(1, 1, 0)), f.x), f.y),
               mix(mix(hash3(i + vec3(0, 0, 1)), hash3(i + vec3(1, 0, 1)), f.x), mix(hash3(i + vec3(0, 1, 1)), hash3(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float clouds(vec3 p) { return cloud(p) * 0.5 + cloud(p * 2.13 + 7.1) * 0.28 + cloud(p * 4.41 + 3.7) * 0.22; }

// Fine lines at one slant: each cell may hold one scratch, which fades towards its ends. x is how much of a scratch, y how deep.
vec2 scratch(vec2 p, float slant, vec2 cell, float share, float width, float seed) {
    float c = cos(slant), s = sin(slant); p = vec2(p.x * c + p.y * s, p.y * c - p.x * s); vec2 best = vec2(0.0); float pixel = fwidth(p.y);
    for (int row = -1; row <= 1; row++) {
        vec2 q = p / cell; q.y += float(row); vec2 id = floor(q); q.x += hash1(id.y + seed) * 7.0; id.x = floor(q.x); float luck = hash2(id + seed * 3.7);
        if (luck > share) continue;
        float along = fract(q.x), bend = (hash2(id + 5.3 + seed) - 0.5) * 0.7 * (along - 0.5) + (hash2(id + 9.1 + seed) - 0.5) * 0.5;
        float off = abs(fract(q.y) - 0.5 - bend) * cell.y, thick = width * (0.5 + hash2(id + 1.7 + seed));
        float line = (1.0 - smoothstep(thick * 0.5, thick * 0.5 + max(pixel, thick * 0.4), off)) * min(1.0, thick / max(pixel, 1e-6));
        float ends = smoothstep(0.0, 0.25, along) * smoothstep(1.0, 0.6, along) * (0.35 + 0.65 * hash2(id + 13.0 + seed));
        best = max(best, vec2(line * ends, line * ends));
    }
    return best;
}

vec3 sheet(vec2 at) {
    vec2 p = (turned ? at.yx : at) / (turned ? metres.yx : metres), size = part.zw - part.xy, turn = mod(p, 2.0);
    return textureGrad(surface, part.xy + (1.0 - abs(turn - 1.0)) * size, dFdx(p) * size, dFdy(p) * size).rgb;
}

void vertex() { place = VERTEX; facing = NORMAL; piece = COLOR.b; if (upright) { place = place.yxz; facing = facing.yxz; } }

void fragment() {
    vec3 way = abs(normalize(facing)); float shift = piece * 13.7;
    // The side a point is seen from decides how it lies on the page. x always runs along the weapon where it can.
    vec2 flat_ = way.z >= way.x && way.z >= way.y ? place.xy : way.y >= way.x ? place.xz + 0.37 : place.zy + 0.71; flat_ += vec2(shift * 0.31, shift * 0.17);
    vec3 solid = place + shift * vec3(0.13, 0.29, 0.07); bool letter = COLOR.g > 0.2 && COLOR.g < 0.8; float open = COLOR.r, edge = letter ? 0.0 : COLOR.g, wear_ = letter ? wear * 0.15 : wear, pixel = length(fwidth(place));
    float fine = 1.0 - smoothstep(0.0003, 0.0012, pixel); // what is smaller than a dot of the screen is left out
    float broad = clouds(solid * 22.0), mid = clouds(solid * 90.0), small = cloud(solid * 420.0), dust = cloud(solid * 1500.0);

    // Colour. The original's dots are smoothed a little, since the detail comes from below.
    vec3 own = tint * pow(base_factor.rgb, vec3(1.6)); vec3 old = own;
    if (likeness > 0.0) {
        // The picture is made of coloured dots, so its light is read closely and its colour from further round. The part's own
        // material has the last word on colour, or paint would run from one part onto the next.
        const vec3 W = vec3(0.2126, 0.7152, 0.0722); float side = smoothstep(0.35, 0.8, way.z);
        vec3 round_ = textureLod(portrait, UV, 3.4).rgb; float light = mix(dot(round_, W), mix(dot(textureLod(portrait, UV, 2.0).rgb, W), dot(textureLod(portrait, UV, 0.8).rgb, W), 0.4), side);
        // Deep black and glare in the picture are its painted light. The scene has light of its own.
        float base = dot(own, W), step_ = light / max(base, 0.002); step_ = step_ < 1.0 ? mix(1.0, max(step_, 0.35), 0.7) : 1.0 + min(step_ - 1.0, 2.0) * 0.45;
        vec3 shade = own / max(base, 0.002), seen = round_ / max(dot(round_, W), 0.004); old = mix(own, max(mix(shade, seen, 0.3), vec3(0.0)) * base * step_, likeness);
    }

    vec3 colour = old; float rough = roughness_value, metal = metallic_value, height = 0.0;
    float corner = 1.0 - open, dirt = smoothstep(0.12, 0.6, corner + (broad - 0.5) * 0.35);
    // Hands and holsters rub the edges first, and unevenly.
    float rub = wear_ * edge * smoothstep(0.34, 0.62, broad * 0.55 + mid * 0.45), chips = wear_ * smoothstep(0.66, 0.72, mid * 0.72 + small * 0.2 + edge * 0.14 + (broad - 0.5) * 0.3) * (0.35 + 0.65 * edge);
    float where = piece * 6.28; vec2 long_ = scratch(flat_, 0.12 + 0.3 * sin(where), vec2(0.048, 0.013), 0.16 * wear_ + 0.02, 0.00017, 1.0 + shift), cross_ = scratch(flat_, -0.9 + 0.5 * cos(where), vec2(0.019, 0.011), 0.15 * wear_ + 0.02, 0.00014, 17.0 + shift), third = scratch(flat_, 1.9 + 0.4 * sin(where * 2.0), vec2(0.026, 0.017), 0.12 * wear_ + 0.02, 0.00014, 23.0 + shift);
    vec2 hair = scratch(flat_, 0.05, vec2(0.016, 0.0021), 0.32, 0.00006, 31.0 + shift), hair2 = scratch(flat_, 0.9 + where, vec2(0.011, 0.0027), 0.22, 0.00006, 47.0 + shift);
    float cuts = max(max(long_.x, cross_.x), third.x) * smoothstep(0.38, 0.62, broad), hairs = max(hair.x, hair2.x) * smoothstep(0.35, 0.6, mid) * fine;

    if (stuff == 0 || stuff == 1) {
        float brushed = cloud(vec3(flat_.x * 60.0, flat_.y * 2600.0, shift)) * fine, pits = smoothstep(0.7, 0.86, small * 0.6 + mid * 0.4);
        vec3 steel = vec3(0.45, 0.44, 0.425) * (0.8 + 0.4 * brushed);
        if (stuff == 0) {
            colour *= 0.86 + 0.28 * mid + (dust - 0.5) * 0.12 * fine;
            // Where the finish thins it goes grey before it goes to bare steel.
            float thin = clamp(rub * 0.55 + wear_ * smoothstep(0.55, 0.8, broad) * 0.22 + hairs * 0.35, 0.0, 1.0), bare = clamp(rub * smoothstep(0.4, 0.62, mid) + chips + cuts * 0.6, 0.0, 1.0);
            colour = mix(colour, mix(colour * 1.7 + 0.012, steel, 0.25), thin); colour = mix(colour, steel, bare * 0.8);
            metal = mix(max(metal, 0.45), 0.95, bare); rough = mix(rough + (small - 0.5) * 0.16 * fine, 0.3, max(bare, thin * 0.4)); height -= bare * 0.00004 + cuts * 0.00005;
        } else {
            colour = mix(colour, steel, 0.12) * (0.92 + 0.2 * (brushed - 0.5) * fine + 0.16 * mid); colour = mix(colour, steel * 1.5, clamp(rub * 0.6 + cuts * 0.7 + hairs * 0.4, 0.0, 1.0) * 0.7);
            metal = max(metal, 0.8); rough = mix(rough + (brushed - 0.5) * 0.14, 0.2, rub * 0.7); height -= cuts * 0.00003;
        }
        // Rust starts where water stays: in corners and in old pits.
        float rust = wear_ * smoothstep(0.6, 0.85, dirt * 0.5 + broad * 0.45 + small * 0.12) * 0.5 + pits * wear_ * smoothstep(0.55, 0.7, broad) * 0.55; vec3 brown = mix(vec3(0.075, 0.03, 0.012), vec3(0.17, 0.065, 0.02), mid);
        colour = mix(colour, brown, rust * 0.75); metal *= 1.0 - rust * 0.85; rough = mix(rough, 0.92, rust);
    } else if (stuff == 2) {
        vec3 board = sheet(flat_); float light = dot(board, vec3(0.2126, 0.7152, 0.0722)) / dot(mean, vec3(0.2126, 0.7152, 0.0722));
        vec2 run = vec2(flat_.x, flat_.y + (clouds(vec3(flat_.x * 14.0, flat_.y * 30.0, shift)) - 0.5) * 0.012); float ring = 0.5 + 0.5 * sin(run.y * 1300.0 + clouds(vec3(run.x * 9.0, run.y * 60.0, shift)) * 9.0);
        float fibre = cloud(vec3(run.x * 90.0, run.y * 2200.0, shift)), pores = smoothstep(0.74, 0.86, cloud(vec3(run.x * 130.0, run.y * 3000.0, shift + 4.0))) * fine;
        colour *= mix(1.0, clamp(light, 0.45, 1.7), 0.45) * (0.76 + 0.34 * ring * (0.6 + 0.4 * mid)) * (0.85 + 0.3 * fibre * fine + 0.15 * (1.0 - fine)); colour = mix(colour, colour * vec3(0.38, 0.3, 0.25), pores * 0.8);
        // The varnish is gone from the edges and from every knock. The wood below is pale and dry.
        float gone = clamp(rub * 0.8 + chips * 0.9 + cuts * 0.8 + hairs * 0.25, 0.0, 1.0); colour = mix(colour, mix(colour * 1.55, vec3(0.30, 0.19, 0.095), 0.35), gone * 0.75); colour = mix(colour, colour * vec3(0.42, 0.34, 0.3), dirt * 0.6);
        rough = mix(0.42 + 0.2 * mid, 0.85, gone); metal = 0.0; height += (fibre * 0.000012 - pores * 0.00003) * fine - cuts * 0.00008 - chips * 0.00006;
    } else if (stuff == 3) {
        vec2 thread = flat_ * 5200.0; float weave = (0.5 + 0.5 * sin(thread.x)) * step(0.5, fract(thread.y / 6.2832)) + (0.5 + 0.5 * sin(thread.y)) * step(fract(thread.y / 6.2832), 0.5); weave = mix(0.5, weave, fine);
        colour *= (0.72 + 0.4 * weave) * (0.8 + 0.4 * mid); colour = mix(colour, colour * vec3(0.35, 0.3, 0.25), smoothstep(0.45, 0.75, broad) * 0.45 + dirt * 0.4); colour = mix(colour, colour * 1.5 + 0.01, rub * 0.4);
        rough = 0.95; metal = 0.0; height += weave * 0.00003;
    } else if (stuff == 5) {
        // Broken stone: grains that catch the light beside dark ones.
        float grain = smoothstep(0.36, 0.66, cloud(solid * 1050.0) * 0.6 + cloud(solid * 2300.0) * 0.4), speck = smoothstep(0.62, 0.8, dust) * fine;
        colour *= mix(0.3, 1.9, grain) * (0.7 + 0.6 * mid); colour = mix(colour, colour * 1.9 + 0.02, speck * 0.6); metal = metallic_value * grain; rough = mix(0.95, roughness_value, grain * step(0.01, metallic_value)); height += grain * 0.00012;
    } else {
        float orange = cloud(solid * 1100.0); colour *= 0.86 + 0.24 * mid; colour = mix(colour, colour * 1.7 + 0.02, clamp(rub * 0.6 + hairs * 0.5 + cuts * 0.7, 0.0, 1.0)); rough = mix(rough + (orange - 0.5) * 0.12, 0.72, max(rub * 0.6, cuts)); metal = 0.0; height += orange * 0.00001 * fine - cuts * 0.00005;
    }
    // Eighty years outdoors, judged beside the later games' own weapons: steel gone nearly black with old oil and soot, pale where edges
    // and corners are rubbed bare, a little rust in the pits, and thin dust in the hollows. Lettering keeps most of its paint.
    float years = wasteland * (letter ? 0.35 : 1.0), spread = clouds(solid * 13.0 + 5.3), grit = small * 0.6 + dust * 0.4;
    float soot = years * smoothstep(0.38, 0.6, spread * 0.55 + mid * 0.45 + corner * 0.12 - edge * 0.12);
    if (stuff == 0 || stuff == 1) {
        colour = mix(colour, colour * vec3(0.30, 0.31, 0.32), soot * 0.8); colour *= mix(1.0, 0.8 + 0.4 * grit, years);
        float crust = years * smoothstep(0.585, 0.7, spread * 0.5 + mid * 0.3 + small * 0.12 + corner * 0.16 - edge * 0.05), halo = years * smoothstep(0.47, 0.66, spread * 0.5 + mid * 0.3 + small * 0.12 + corner * 0.16);
        vec3 flakes = mix(vec3(0.03, 0.016, 0.01), vec3(0.13, 0.055, 0.022), smoothstep(0.3, 0.75, grit)); colour = mix(colour, colour * vec3(0.9, 0.7, 0.55) + vec3(0.006, 0.003, 0.0), halo * 0.5); colour = mix(colour, flakes, crust * 0.75);
        float bare = years * edge * smoothstep(0.36, 0.56, mid * 0.6 + small * 0.4) * (1.0 - crust); colour = mix(colour, vec3(0.42, 0.42, 0.40), bare * 0.7);
        metal = mix(metal, 0.9, bare * 0.6) * (1.0 - max(crust * 0.9, halo * 0.3)); rough = mix(mix(rough, 0.58, soot * 0.5), 0.94, max(crust, halo * 0.4)); height += crust * grit * 0.00006;
    } else if (stuff == 3) { colour *= mix(vec3(1.0), vec3(0.5, 0.41, 0.29), years * (0.35 + 0.65 * smoothstep(0.3, 0.62, spread)) * 0.8); }
    else {
        colour = mix(colour, colour * vec3(0.36, 0.31, 0.27), soot * 0.72); float dry = years * smoothstep(0.5, 0.7, 1.0 - spread) * 0.3; float grey = dot(colour, vec3(0.2126, 0.7152, 0.0722)); colour = mix(colour, mix(vec3(grey) * vec3(1.2, 1.0, 0.8), colour, 0.6) * 1.1, dry); rough = mix(rough, 0.9, dry);
    }
    float film = years * clamp(smoothstep(0.4, 0.8, broad * 0.6 + mid * 0.25 + corner * 0.45) * 0.2 + smoothstep(0.2, 0.7, corner) * 0.14, 0.0, 0.4) * (1.0 - 0.8 * edge) * (0.7 + 0.6 * grit);
    colour = mix(colour, vec3(0.135, 0.105, 0.07) * (0.75 + 0.5 * mid), film); metal *= 1.0 - film * 0.7; rough = mix(rough, 0.95, film);
    // Dirt settles in the corners, and hands leave oil on what they hold.
    colour = mix(colour, mix(colour * 0.3, vec3(0.022, 0.018, 0.014), 0.4), dirt * 0.7); float hands = smoothstep(0.5, 0.75, clouds(solid * 38.0 + 11.0)); rough = clamp(rough - hands * 0.09 + dirt * 0.2 + (broad - 0.5) * 0.12, 0.14, 1.0);

    // Bends the light over every groove.
    vec3 px = dFdx(VERTEX), py = dFdy(VERTEX), n = normalize(NORMAL), a = cross(py, n), b = cross(n, px); float area = dot(px, a), hx = clamp(dFdx(height), -0.00003, 0.00003), hy = clamp(dFdy(height), -0.00003, 0.00003);
    NORMAL = normalize(abs(area) * n - sign(area) * (hx * a + hy * b) * 1.0);
    ALBEDO = clamp(colour, vec3(0.0), vec3(0.9)); ROUGHNESS = rough; METALLIC = metal; SPECULAR = 0.5; AO = mix(0.35, 1.0, open); AO_LIGHT_AFFECT = 0.3;
}
