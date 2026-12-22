// ms: 1400
// cat: cortina
// Dez faixas em pé se abrem, uma puxando a outra.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec2 perto_(vec2 uv, float z) { return 0.5 + (uv - 0.5) * (1.0 - z); }                                    // z = quanto a imagem chega perto
vec4 transition(vec2 uv) {
    float n = 10.0, f = uv.x * n, i = floor(f) / (n - 1.0), w = 0.8;
    float t = e_(progress * 1.7 - i * 0.7);                      // cada faixa começa um pouco depois da anterior
    float m = e_((clamp(progress * 1.7 - i * 0.7, 0.0, 1.0) * (1.0 + w) - fract(f)) / w);
    return luz_(getFromColor(perto_(uv, 0.05 * t)), getToColor(perto_(uv, 0.07 * (1.0 - t))), m);
}
