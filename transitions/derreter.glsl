// ms: 1900
// cat: desmanchar
// A velha derrete e escorre pra baixo, e a nova aparece por trás.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n_(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h_(i), h_(i + vec2(1.0, 0.0)), f.x), mix(h_(i + vec2(0.0, 1.0)), h_(i + 1.0), f.x), f.y);
}
float desce_(float x) {                                          // quanto a velha já escorreu nesta coluna
    float n = n_(vec2(x * 6.0, 2.0)) * 0.62 + n_(vec2(x * 14.0, 8.0)) * 0.38;
    n = 1.0 - clamp((n - 0.2) / 0.6, 0.0, 1.0); n = 1.0 - n * n;   // pontas redondas embaixo, como gota
    float t = clamp(progress * 1.6 - 0.6 * n, 0.0, 1.0);
    return 1.06 * t * t * (1.6 - 0.6 * t);
}
vec4 transition(vec2 uv) {
    float k = u_resolution.x / u_resolution.y, x = uv.x * k, e = 0.006;
    float c = desce_(x), g = (desce_(x + e) - desce_(x - e)) / (2.0 * e);
    float d = (1.0 - c - uv.y) / sqrt(1.0 + g * g);              // distância até a beira de cima do que escorre
    float m = e_(c * 12.0), z = m * exp(-max(d, 0.0) * 26.0);    // z = perto da beira o líquido é grosso
    vec4 a = getFromColor(clamp(vec2(uv.x + 0.03 * z * clamp(g, -1.5, 1.5) / k, uv.y + c * (1.0 - 0.35 * uv.y) - 0.05 * z), 0.0, 1.0));
    a.rgb *= 1.0 - 0.45 * z; a.rgb += 0.35 * m * exp(-pow((d - 0.018) / 0.007, 2.0)) * (0.25 + a.rgb);   // a beira escura e o fio de luz nela
    vec4 b = getToColor(0.5 + (uv - 0.5) * (1.0 - 0.07 * (1.0 - e_(progress))));
    b.rgb *= 1.0 - 0.5 * m * (1.0 - e_(progress)) * exp(-max(-d, 0.0) * 16.0);                     // a sombra dela na nova
    return mix(b, a, smoothstep(-0.004, 0.0, d));
}
