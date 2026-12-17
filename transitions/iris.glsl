// ms: 700
// cat: cortina
// nome: íris
// A nova abre num círculo, do meio pra fora.
vec4 transition(vec2 uv) {
    vec2 a = vec2(u_resolution.x / u_resolution.y, 1.0);
    float r = length((uv - 0.5) * a) / length(0.5 * a);          // 0 no meio, 1 no canto
    float m = smoothstep(r - 0.03, r + 0.03, progress * 1.06 - 0.03);
    return mix(getFromColor(uv), getToColor(uv), m);
}
