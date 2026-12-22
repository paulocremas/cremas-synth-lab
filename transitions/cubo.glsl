// ms: 1600
// cat: mover
// As duas são lados de um cubo, que gira e mostra a nova.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float dentro_(vec2 p) { p = min(p, 1.0 - p); return smoothstep(-0.003, 0.0, min(p.x, p.y)); }
vec4 cubo_(vec2 uv, float p) {
    float m = 0.5 * u_resolution.x / u_resolution.y, g = p * 1.5707963, c = cos(g), s = sin(g);   // m = meio lado
    vec3 o = vec3(0.0, 0.0, 1.9 + m + 1.1 * c * s), d = vec3((uv.x - 0.5) * 2.0 * m, uv.y - 0.5, -1.9);   // c*s: ele recua enquanto vira
    o.xz = vec2(c * o.x + s * o.z, c * o.z - s * o.x); d.xz = vec2(c * d.x + s * d.z, c * d.z - s * d.x);
    vec4 r = vec4(0.0, 0.0, 0.0, 1.0);
    if (d.x < -0.0001) {                                         // o lado da nova
        vec3 h = o + d * (m - o.x) / d.x; vec2 q = vec2(0.5 - h.z / (2.0 * m), h.y + 0.5);
        vec4 b = getToColor(clamp(q, 0.0, 1.0)); b.rgb *= mix(0.25, 1.0, s); r = mix(r, b, dentro_(q));
    }
    if (d.z < -0.0001) {                                         // o lado da velha
        vec3 h = o + d * (m - o.z) / d.z; vec2 q = vec2(0.5 + h.x / (2.0 * m), h.y + 0.5);
        vec4 a = getFromColor(clamp(q, 0.0, 1.0)); a.rgb *= mix(0.25, 1.0, c); r = mix(r, a, dentro_(q));
    }
    return r;
}
vec4 transition(vec2 uv) {
    float p = e_(progress), w = 0.10 * p * (1.0 - p), g = h_(gl_FragCoord.xy);
    vec4 o = vec4(0.0);
    for (int i = 0; i < 6; i++) { vec4 c = cubo_(uv, p + w * ((float(i) + g) / 6.0 - 0.5)); o += c * c; }   // rastro, só enquanto anda
    return sqrt(o / 6.0);
}
