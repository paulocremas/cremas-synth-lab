// ms: 1000
// cat: desmanchar
// Manchas da nova crescem e se juntam, como tinta na água.
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n_(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h_(i), h_(i + vec2(1.0, 0.0)), f.x), mix(h_(i + vec2(0.0, 1.0)), h_(i + 1.0), f.x), f.y);
}
vec4 transition(vec2 uv) {
    vec2 p = uv * vec2(u_resolution.x / u_resolution.y, 1.0) * 3.0;
    float n = n_(p) * 0.55 + n_(p * 2.3 + 7.0) * 0.28 + n_(p * 5.1 + 3.0) * 0.17;
    n = clamp((n - 0.22) / 0.56, 0.0, 1.0);                      // o ruído quase só dá valores do meio: espalha pelo tempo todo
    float m = smoothstep(n - 0.05, n + 0.05, progress * 1.1 - 0.05);
    return mix(getFromColor(uv), getToColor(uv), m);
}
