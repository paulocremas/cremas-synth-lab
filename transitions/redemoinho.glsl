// ms: 1700
// cat: mover
// A velha se torce num redemoinho e a nova se desenrola no mesmo giro.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec2 dobra_(vec2 p) { return 1.0 - abs(mod(p, 2.0) - 1.0); }      // fora da imagem = ela espelhada
vec2 gira_(vec2 d, float g) { return mat2(cos(g), -sin(g), sin(g), cos(g)) * d; }
vec4 transition(vec2 uv) {
    vec2 k = vec2(u_resolution.x / u_resolution.y, 1.0), d = (uv - 0.5) * k;
    float r = clamp(1.0 - length(d) / length(0.5 * k), 0.0, 1.0), p = e_(progress);
    r = r * r * 7.0;                                             // o meio gira mais que a borda
    vec4 a = getFromColor(dobra_(gira_(d, r * p) * (1.0 - 0.25 * p) / k + 0.5));
    vec4 b = getToColor(dobra_(gira_(d, -r * (1.0 - p)) * (0.75 + 0.25 * p) / k + 0.5));   // nunca para nem volta: um giro só
    return luz_(a, b, e_((p - 0.15) / 0.7));
}
