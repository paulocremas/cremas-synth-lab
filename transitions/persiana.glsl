// ms: 700
// cat: cortina
// Dez faixas em pé se abrem, uma depois da outra.
vec4 transition(vec2 uv) {
    float n = 10.0, f = uv.x * n, i = floor(f) / (n - 1.0);
    float t = clamp(progress * 1.6 - i * 0.6, 0.0, 1.0);         // cada faixa começa um pouco depois da anterior
    float m = smoothstep(fract(f) - 0.04, fract(f) + 0.04, t * 1.08 - 0.04);
    return mix(getFromColor(uv), getToColor(uv), m);
}
