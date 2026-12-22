// ms: 1800
// cat: desmanchar
// Manchas da nova crescem e se juntam, como tinta na água.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec2 perto_(vec2 uv, float z) { return 0.5 + (uv - 0.5) * (1.0 - z); }                                    // z = quanto a imagem chega perto
float n_(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h_(i), h_(i + vec2(1.0, 0.0)), f.x), mix(h_(i + vec2(0.0, 1.0)), h_(i + 1.0), f.x), f.y);
}
vec4 transition(vec2 uv) {
    vec2 p = uv * vec2(u_resolution.x / u_resolution.y, 1.0) * 2.4;
    vec2 d = vec2(n_(p * 1.4 + 11.0), n_(p * 1.4 + 37.0)) - 0.5;
    p += d * 1.6;                                                // a água torce a mancha: fios, não bolhas
    float n = n_(p) * 0.55 + n_(p * 2.3 + 7.0) * 0.28 + n_(p * 5.1 + 3.0) * 0.17, w = 0.35;
    n = clamp((n - 0.22) / 0.56, 0.0, 1.0);                      // o ruído quase só dá valores do meio: espalha pelo tempo todo
    float q = e_(progress), m = e_((progress * (1.0 + w) - n) / w);
    vec2 x = d * 0.10 * m * (1.0 - m) * 4.0;                     // na beira da mancha a imagem ondula
    return luz_(getFromColor(clamp(perto_(uv, 0.04 * q) + x, 0.0, 1.0)), getToColor(clamp(perto_(uv, 0.05 * (1.0 - q)) - x, 0.0, 1.0)), m);
}
