// ms: 1300
// cat: cortina
// nome: íris
// A nova abre num círculo macio, do meio pra fora.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec2 perto_(vec2 uv, float z) { return 0.5 + (uv - 0.5) * (1.0 - z); }                                    // z = quanto a imagem chega perto
vec4 transition(vec2 uv) {
    vec2 a = vec2(u_resolution.x / u_resolution.y, 1.0);
    float r = length((uv - 0.5) * a) / length(0.5 * a);          // 0 no meio, 1 no canto
    float p = e_(progress), w = 0.45, m = e_((progress * (1.0 + w) - r) / w);
    return luz_(getFromColor(perto_(uv, 0.10 * p)), getToColor(perto_(uv, 0.08 * (1.0 - p))), m);
}
