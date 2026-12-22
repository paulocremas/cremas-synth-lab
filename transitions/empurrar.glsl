// ms: 1100
// cat: mover
// A nova entra pela direita e empurra a velha, com rastro de movimento.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec4 transition(vec2 uv) {
    float p = e_(e_(progress)), v = 4.0 * p * (1.0 - p);         // v = quanto está andando
    float w = 0.10 * v + 0.0001, g = h_(gl_FragCoord.xy);
    vec4 s = vec4(0.0);
    for (int i = 0; i < 14; i++) {
        float x = uv.x + p + ((float(i) + g) / 14.0 - 0.5) * 0.16 * v;
        vec4 c = luz_(getFromColor(vec2(clamp(x, 0.0, 1.0), uv.y)), getToColor(vec2(clamp(x - 1.0, 0.0, 1.0), uv.y)), p >= 1.0 ? 1.0 : smoothstep(1.0 - w, 1.0 + w, x) * step(0.0001, p));
        s += c * c;
    }
    return sqrt(s / 14.0);
}
