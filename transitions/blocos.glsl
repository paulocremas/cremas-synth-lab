// ms: 1500
// cat: desmanchar
// A velha se junta em quadrados cada vez maiores, e a nova volta deles.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec4 media_(vec2 uv, float i, float m) {                           // i = 0: a imagem; 1..5: quadrados de 1/128 a 1/8 da altura
    if (i < 0.5) return luz_(getFromColor(uv), getToColor(uv), m);
    float n = exp2(8.0 - i);
    vec2 g = vec2(floor(n * u_resolution.x / u_resolution.y / 8.0 + 0.5) * 8.0, n), c = floor(uv * g);
    vec4 s = vec4(0.0);
    for (int j = 0; j < 4; j++) {
        vec2 q = clamp((c + 0.25 + 0.5 * vec2(mod(float(j), 2.0), floor(float(j) / 2.0))) / g, 0.0, 1.0);
        s += luz_(getFromColor(q), getToColor(q), m);
    }
    return s / 4.0;
}
vec4 transition(vec2 uv) {
    float t = sin(3.1415927 * progress) * 5.0 * step(progress, 0.9999), i = min(floor(t), 4.0);
    vec2 g = vec2(floor(u_resolution.x / u_resolution.y + 0.5) * 8.0, 8.0);
    float m = e_((progress - 0.12 - 0.30 * h_(floor(uv * g))) / 0.46);   // cada quadrado vira a nova no tempo dele
    return luz_(media_(uv, i, m), media_(uv, i + 1.0, m), e_(t - i));   // um tamanho se desfaz no seguinte, sem pulo
}
