// ms: 900
// cat: misturar
// Uma some enquanto a outra aparece.
// Estilo gl-transitions. Recebe:
//   getFromColor(uv) = imagem que SAI (A)   getToColor(uv) = imagem que ENTRA (B)
//   progress = 0.0 -> 1.0 ao longo de `ms` (cabeçalho acima; ausente = 400)
// Devolve o pixel misturado em `uv` (0..1). GLSL ES 1.00 (texture2D, sem #version).
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec4 transition(vec2 uv) {
    return luz_(getFromColor(uv), getToColor(uv), e_(progress));
}
