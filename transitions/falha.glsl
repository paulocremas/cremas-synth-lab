// ms: 600
// cat: desmanchar
// Defeito de sinal: a nova toma conta aos pedaços.
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec4 cor_(vec2 uv, float m) { return m > 0.5 ? getToColor(uv) : getFromColor(uv); }
vec4 transition(vec2 uv) {
    float t = 1.0 - abs(2.0 * progress - 1.0), passo = floor(progress * 10.0);
    float y = floor(uv.y * 18.0);
    float sai = (h_(vec2(y, passo)) - 0.5) * 0.28 * t * step(0.45, h_(vec2(y, passo + 40.0)));
    float m = step(h_(vec2(floor(uv.x * 8.0), y)) * 0.8 + 0.1, progress);   // cada pedaço vira a nova uma vez só: não pisca
    vec2 q = vec2(fract(uv.x + sai), uv.y), c = vec2(0.018 * t, 0.0);
    vec4 o = cor_(q, m);
    o.r = cor_(clamp(q + c, 0.0, 1.0), m).r;
    o.b = cor_(clamp(q - c, 0.0, 1.0), m).b;
    return o;
}
