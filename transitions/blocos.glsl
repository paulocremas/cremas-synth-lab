// ms: 800
// cat: desmanchar
// A velha vira quadrados cada vez maiores, e a nova volta deles.
vec4 transition(vec2 uv) {
    float t = 1.0 - abs(2.0 * progress - 1.0);
    float n = floor(mix(64.0, 7.0, sqrt(t)));                    // quadrados na altura
    vec2 g = vec2(floor(n * u_resolution.x / u_resolution.y), n);
    vec2 q = t < 0.02 ? uv : (floor(uv * g) + 0.5) / g;
    return mix(getFromColor(q), getToColor(q), smoothstep(0.4, 0.6, progress));
}
