// ms: 1200
// cat: cortina
// Um véu passa da esquerda pra direita, com as duas imagens andando de leve.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec2 perto_(vec2 uv, float z) { return 0.5 + (uv - 0.5) * (1.0 - z); }                                    // z = quanto a imagem chega perto
vec4 transition(vec2 uv) {
    float p = e_(progress), w = 0.4;                             // w = largura do véu (fração da tela)
    float m = e_((progress * (1.0 + w) - uv.x) / w);
    return luz_(getFromColor(perto_(uv, 0.06 * p)), getToColor(perto_(uv, 0.06 * (1.0 - p))), m);
}
