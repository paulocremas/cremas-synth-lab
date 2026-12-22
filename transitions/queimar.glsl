// ms: 2000
// cat: desmanchar
// A velha queima como papel, de baixo pra cima, com a beira em brasa.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n_(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h_(i), h_(i + vec2(1.0, 0.0)), f.x), mix(h_(i + vec2(0.0, 1.0)), h_(i + 1.0), f.x), f.y);
}
vec4 transition(vec2 uv) {
    vec2 p = uv * vec2(u_resolution.x / u_resolution.y, 1.0);
    float n = n_(p * 3.1 + 5.0) * 0.5 + n_(p * 7.3 + 9.0) * 0.28 + n_(p * 19.0) * 0.14 + n_(p * 47.0) * 0.08;
    n = 0.5 * uv.y + 0.5 * e_((n - 0.12) / 0.76);
    float d = progress * 1.44 - 0.22 - n;                        // < 0 = ainda papel, > 0 = já queimou
    float v = 0.75 + 0.5 * n_(p * 9.0 + vec2(0.0, -progress * 14.0));    // a brasa respira
    vec4 a = getFromColor(uv), b = getToColor(uv);
    float seco = smoothstep(-0.20, -0.02, d);
    a.rgb = mix(a.rgb, dot(a.rgb, vec3(0.3, 0.6, 0.1)) * vec3(0.42, 0.22, 0.09), seco) * (1.0 - 0.9 * smoothstep(-0.07, -0.015, d));   // amarela, depois preteja
    vec4 o = luz_(a, b, smoothstep(0.0, 0.05, d));
    float q = smoothstep(-0.035, 0.0, d) * (1.0 - smoothstep(0.0, 0.05, d)), c = smoothstep(-0.16, 0.0, d) * (1.0 - smoothstep(0.0, 0.16, d));
    o.rgb = max(o.rgb, vec3(1.0, 0.30 + 0.45 * q, 0.06 + 0.25 * q) * q * v);
    o.rgb += vec3(0.30, 0.09, 0.01) * c * c * v * (1.0 - o.rgb);   // o clarão em volta
    return o;
}
