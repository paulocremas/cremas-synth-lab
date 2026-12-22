// ms: 1600
// cat: cortina
// A nova abre do meio pros lados, com a beira esticada em riscos de cor.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec4 transition(vec2 uv) {
    float p = e_(progress), x = (uv.x - 0.5) * 2.0, d = abs(x) - p * 1.001;   // d = quanto falta pra beira chegar aqui
    vec4 b = getToColor(uv);
    if (d <= 0.0) return b;
    vec4 a = getFromColor(vec2(0.5 + 0.5 * x * (1.0 - 0.12 * p), uv.y));
    vec4 r = getToColor(vec2(0.5 + 0.5 * sign(x) * p, uv.y));     // a coluna da beira, repetida até longe
    float l = 0.55 * e_(p * 4.0) + 0.0001, k = e_(p * 12.0) * exp(-d / l) * (1.0 - smoothstep(0.0, 2.6 * l, d));
    return luz_(a, r, clamp(k, 0.0, 1.0));
}
