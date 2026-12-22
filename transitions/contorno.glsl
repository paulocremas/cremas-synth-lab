// ms: 1800
// cat: misturar
// Da velha sobra só o contorno, que vira o da nova, e ela se preenche.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec3 de_(vec2 uv, float q) { return q < 0.5 ? getFromColor(uv).rgb : getToColor(uv).rgb; }
vec3 risco_(vec2 uv, float q) {                                  // onde a imagem muda de claridade ou de cor = um traço, na cor dela
    vec2 r = 0.0032 * vec2(u_resolution.y / u_resolution.x, 1.0);
    vec3 a = de_(uv + vec2(r.x, 0.0), q), b = de_(uv - vec2(r.x, 0.0), q), c = de_(uv + vec2(0.0, r.y), q), d = de_(uv - vec2(0.0, r.y), q);
    vec3 g = abs(a - b) + abs(c - d), m = max(max(a, b), max(c, d));
    return m / max(max(m.r, max(m.g, m.b)), 0.001) * smoothstep(0.10, 0.45, max(g.r, max(g.g, g.b)));
}
vec4 transition(vec2 uv) {
    float t = progress, v = e_((t - 0.36) / 0.28);               // v = de um contorno pro outro
    vec4 a = getFromColor(uv), b = getToColor(uv);
    float fa = 1.0 - e_(t / 0.42), fb = e_((t - 0.58) / 0.42);
    vec3 la = risco_(uv, 0.0) * e_(t / 0.25) * (1.0 - v), lb = risco_(uv, 1.0) * v * (1.0 - e_((t - 0.75) / 0.25));
    vec3 o = max(a.rgb * a.rgb * fa + b.rgb * b.rgb * fb, la * la + lb * lb);
    return vec4(sqrt(o), mix(a.a, b.a, e_(t)));
}
