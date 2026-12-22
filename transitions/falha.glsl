// ms: 1000
// cat: desmanchar
// Defeito de sinal: a nova toma conta aos pedaços.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec4 cor_(vec2 uv, float m) { return luz_(getFromColor(uv), getToColor(uv), m); }
float faixa_(float y, float n) { return (h_(vec2(y, n)) - 0.5) * step(0.45, h_(vec2(y, n + 40.0))); }
vec4 transition(vec2 uv) {
    float t = e_(1.0 - abs(2.0 * progress - 1.0)), n = progress * 9.0;
    float y = floor(uv.y * 18.0) + 40.0 * floor(uv.y * 5.0);
    float sai = mix(faixa_(y, floor(n)), faixa_(y, floor(n) + 1.0), e_(fract(n) * 2.0)) * 0.30 * t;   // escorrega até o lugar seguinte
    float m = e_((progress - 0.7 * h_(vec2(floor(uv.x * 8.0), y))) / 0.3);   // cada pedaço vira a nova uma vez só: não pisca
    vec2 q = vec2(fract(uv.x + sai), uv.y), c = vec2(0.006 * t + 0.10 * abs(sai), 0.0);
    if (sai == 0.0) q.x = uv.x;
    vec4 o = cor_(q, m);
    o.r = cor_(clamp(q + c, 0.0, 1.0), m).r;
    o.b = cor_(clamp(q - c, 0.0, 1.0), m).b;
    return o;
}
