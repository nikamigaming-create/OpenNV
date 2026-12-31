shader_type spatial;

// One surface for our own models: a clean part of an owned texture gives the grain, the model says what it is made of.
// The part is folded back on itself, so no border or panel line of the source sheet ever repeats across a prop.
uniform sampler2D surface : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D bumps : hint_normal, filter_linear_mipmap_anisotropic;
uniform vec4 part = vec4(0.0, 0.0, 1.0, 1.0);
uniform vec2 metres = vec2(1.0);
uniform vec3 mean = vec3(0.2);
uniform vec3 tint = vec3(0.2);
uniform vec4 base_factor = vec4(1.0);
uniform float hue = 0.35;
uniform float contrast = 1.0;
uniform float relief = 1.0;
uniform float wear = 0.5;
uniform float roughness_value = 0.8;
uniform float metallic_value = 0.0;
uniform float patches = 0.35;
uniform bool grain = false;
uniform bool turned = false;
// Loose pieces carry their own colour instead of shade and wear.
uniform bool lent = false;

varying vec3 place;
varying vec3 facing;

float hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float cloud(vec3 p) {
    vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
               mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void vertex() { place = VERTEX; facing = NORMAL; }

void look(vec2 at, out vec3 colour, out vec2 slope) {
    vec2 p = turned ? at.yx : at; vec2 span = turned ? metres.yx : metres; p /= span;
    vec2 size = part.zw - part.xy, turn = mod(p, 2.0), way = vec2(turn.x < 1.0 ? 1.0 : -1.0, turn.y < 1.0 ? 1.0 : -1.0);
    vec2 uv = part.xy + (1.0 - abs(turn - 1.0)) * size, dx = dFdx(p) * size, dy = dFdy(p) * size;
    colour = textureGrad(surface, uv, dx, dy).rgb;
    slope = (textureGrad(bumps, uv, dx, dy).xy * 2.0 - 1.0) * way; if (turned) slope = slope.yx;
}

void fragment() {
    vec3 colour, normal = normalize(NORMAL);
    if (grain) {
        vec2 slope; look(UV, colour, slope);
        vec3 px = dFdx(VERTEX), py = dFdy(VERTEX); vec2 ux = dFdx(UV), uy = dFdy(UV);
        vec3 a = cross(py, normal), b = cross(normal, px), t = a * ux.x + b * uy.x, s = a * ux.y + b * uy.y;
        float most = max(dot(t, t), dot(s, s));
        if (most > 0.0) { t *= inversesqrt(most); s *= inversesqrt(most); normal = normalize(normal - (t * slope.x + s * slope.y) * relief * 0.6); }
    } else {
        vec3 n = normalize(facing), w = pow(abs(n), vec3(6.0)); w /= w.x + w.y + w.z; colour = vec3(0.0); vec3 lean = vec3(0.0), c; vec2 slope;
        if (w.x > 0.01) { look(place.zy, c, slope); colour += c * w.x; lean += vec3(0.0, slope.y, slope.x) * w.x; }
        if (w.y > 0.01) { look(place.xz + 0.37, c, slope); colour += c * w.y; lean += vec3(slope.x, 0.0, slope.y) * w.y; }
        if (w.z > 0.01) { look(place.xy + 0.71, c, slope); colour += c * w.z; lean += vec3(slope.x, slope.y, 0.0) * w.z; }
        vec3 bent = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(lean, 0.0)).xyz + 1e-5) * min(1.0, length(lean));
        normal = normalize(normal + (bent - normal * dot(bent, normal)) * relief * 0.6);
    }
    vec3 weights = vec3(0.2126, 0.7152, 0.0722); float own = dot(mean, weights), light = dot(colour, weights) / own;
    vec3 detail = mix(vec3(light), colour / max(mean, vec3(0.004)), hue);
    detail = pow(max(detail, vec3(0.02)), vec3(contrast)); detail = min(detail, vec3(2.6));
    float broad = cloud(place * 3.1) * 0.6 + cloud(place * 9.7) * 0.4;
    vec3 body = tint * (lent ? COLOR.rgb : vec3(1.0)) * pow(base_factor.rgb, vec3(1.6)) * detail * (1.0 + patches * (broad * 2.0 - 1.0));
    // Handled corners are rubbed pale. Places the sky cannot reach hold dirt.
    float edge = lent ? 0.0 : COLOR.g * wear * smoothstep(0.35, 0.7, broad * 0.6 + light * 0.25);
    body = mix(body, body * 1.7 + 0.03, edge);
    float open = lent ? 1.0 : COLOR.r; body *= mix(0.42, 1.0, open);
    ALBEDO = clamp(body, vec3(0.0), vec3(0.85));
    NORMAL = normal;
    AO = open; AO_LIGHT_AFFECT = 0.45;
    ROUGHNESS = clamp(roughness_value + (1.0 - light) * 0.12 + (1.0 - open) * 0.2, 0.05, 1.0);
    METALLIC = metallic_value * (1.0 - 0.5 * (1.0 - open));
}
