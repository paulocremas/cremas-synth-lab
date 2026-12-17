// ms: 800
// cat: cortina
// nome: relógio
// Um ponteiro dá a volta e descobre a nova.
vec4 transition(vec2 uv) {
    vec2 p = (uv - 0.5) * vec2(u_resolution.x / u_resolution.y, 1.0);
    float a = fract(atan(p.x, p.y) / 6.2831853);                 // 0 = meio-dia, cresce no sentido do relógio
    float m = progress >= 1.0 ? 1.0 : smoothstep(a - 0.008, a + 0.008, progress * 1.016 - 0.008);
    return mix(getFromColor(uv), getToColor(uv), m);
}
