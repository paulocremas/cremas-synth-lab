// ms: 1500
// cat: cortina
// nome: relógio
// Um ponteiro de luz macia dá a volta e descobre a nova.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec2 perto_(vec2 uv, float z) { return 0.5 + (uv - 0.5) * (1.0 - z); }                                    // z = quanto a imagem chega perto
float passa_(float a, float p) { float w = 0.22; return e_((p * (1.0 + w) - a) / w); }
vec4 transition(vec2 uv) {
    vec2 d = (uv - 0.5) * vec2(u_resolution.x / u_resolution.y, 1.0);
    float a = fract(atan(d.x, d.y) / 6.2831853);                 // 0 = meio-dia, cresce no sentido do relógio
    float p = progress, m = passa_(a, p), e = 0.07;
    m = mix(m, passa_(1.0, p), 0.5 * e_(1.0 - a / e));           // a emenda do meio-dia também é macia, dos dois lados
    m = mix(m, passa_(0.0, p), 0.5 * e_(1.0 - (1.0 - a) / e));
    m = mix(e_(p), m, e_(length(d) / 0.12));                         // no eixo as voltas se juntam: sem bico
    return luz_(getFromColor(perto_(uv, 0.05 * e_(p))), getToColor(perto_(uv, 0.05 * e_(1.0 - p))), m);
}
