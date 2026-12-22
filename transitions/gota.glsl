// ms: 1800
// cat: mover
// Uma gota cai no meio: as ondas correm pra fora e deixam a nova atrás.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec4 transition(vec2 uv) {
    vec2 k = vec2(u_resolution.x / u_resolution.y, 1.0), d = (uv - 0.5) * k;
    float r = length(d) / length(0.5 * k), p = progress * (0.6 + 0.4 * progress);
    float f = r - p * 1.35 + 0.05, v = e_(progress * 8.0) * e_((1.0 - progress) * 3.0);     // f = distância da frente da onda
    float o = cos(f * 42.0) * exp(-abs(f) * (f > 0.0 ? 11.0 : 4.0)) * v;       // na frente some logo, atrás ficam os anéis
    vec2 q = clamp(uv - normalize(d + 0.00001) / k * o * 0.045, 0.0, 1.0);
    vec4 c = luz_(getFromColor(q), getToColor(q), e_((0.06 - f) / 0.18) * e_(progress * 12.0));
    c.rgb *= 1.0 + 0.28 * sin(f * 42.0) * exp(-abs(f) * 7.0) * v;                // o brilho na crista
    return c;
}
