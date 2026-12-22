// ms: 1600
// cat: cortina
// A nova chega em pontos, como foto de jornal, que crescem até se juntar.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec2 perto_(vec2 uv, float z) { return 0.5 + (uv - 0.5) * (1.0 - z); }                                    // z = quanto a imagem chega perto
vec4 transition(vec2 uv) {
    vec2 k = vec2(u_resolution.x / u_resolution.y, 1.0), p = uv * k * 15.0;
    p = vec2(p.x - p.y, p.x + p.y) * 0.7071;                     // a grade em pé de diamante, como na gráfica
    vec2 c = floor(p) + 0.5, q = vec2(c.x + c.y, c.y - c.x) * 0.7071 / (15.0 * k);   // q = onde o ponto está na tela
    float w = 0.9, i = clamp(q.x * 0.8 + (1.0 - q.y) * 0.2, 0.0, 1.0);   // da esquerda pra direita, um pouco inclinada
    float t = clamp((progress * (1.0 + w) - i) / w, 0.0, 1.0), s = 0.07;
    float r = mix(-s, 0.7072 + s, pow(t, 0.75)), m = 1.0 - smoothstep(r - s, r + s, length(p - c));
    return luz_(getFromColor(perto_(uv, 0.05 * e_(progress))), getToColor(perto_(uv, 0.06 * (1.0 - e_(progress)))), m);
}
