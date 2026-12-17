// ms: 1000
// cat: mover
// A velha se torce num redemoinho e se desenrola já na nova.
vec4 transition(vec2 uv) {
    vec2 k = vec2(u_resolution.x / u_resolution.y, 1.0), d = (uv - 0.5) * k;
    float r = clamp(1.0 - length(d) / length(0.5 * k), 0.0, 1.0);
    float t = (1.0 - abs(2.0 * progress - 1.0));
    float g = r * r * t * t * 9.0;
    d = mat2(cos(g), -sin(g), sin(g), cos(g)) * d;
    vec2 q = clamp(d / k + 0.5, 0.0, 1.0);
    return mix(getFromColor(q), getToColor(q), smoothstep(0.35, 0.65, progress));
}
