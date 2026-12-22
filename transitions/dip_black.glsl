// ms: 1200
// cat: misturar
// Escurece até o preto e volta já na nova; as luzes são as últimas a apagar.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 transition(vec2 uv) {
    float t = 1.0 - abs(2.0 * progress - 1.0);                   // 0 nas pontas, 1 no preto
    vec2 r = 0.014 * t * vec2(u_resolution.y / u_resolution.x, 1.0);   // perde o foco enquanto apaga
    vec4 c = vec4(0.0);
    for (int i = 0; i < 12; i++) {
        float a = float(i) * 2.39996, k = sqrt((float(i) + 0.5) / 12.0);
        vec2 q = clamp(uv + r * k * vec2(cos(a), sin(a)), 0.0, 1.0);
        c += progress < 0.5 ? getFromColor(q) : getToColor(q);
    }
    c /= 12.0;
    float l = clamp(dot(c.rgb, vec3(0.2126, 0.7152, 0.0722)), 0.0, 1.0);
    float k = clamp(1.15 * (1.0 - t) - 0.15 * (1.0 - l), 0.0, 1.0);
    return vec4(c.rgb * mix(k, e_(k), 0.6), mix(c.a, 1.0, t));
}
