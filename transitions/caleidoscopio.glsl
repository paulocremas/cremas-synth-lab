// ms: 2000
// cat: mover
// nome: caleidoscópio
// A velha se dobra num caleidoscópio girando, e a nova se desdobra dele.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec2 dobra_(vec2 p) { return 1.0 - abs(mod(p, 2.0) - 1.0); }      // fora da imagem = ela espelhada
vec4 transition(vec2 uv) {
    vec2 k = vec2(u_resolution.x / u_resolution.y, 1.0), d = (uv - 0.5) * k;
    float p = e_(progress), t = e_(1.0 - abs(2.0 * progress - 1.0)), r = length(d), s = 1.0471976;   // s = uma fatia de seis
    float a = atan(d.y, d.x + 0.00001) + 1.6 * (p - 0.5);
    a = abs(mod(a, s) - 0.5 * s) + 1.1 * (p - 0.5) + 0.4;        // dobra em fatias, e a fatia anda por dentro da imagem
    vec2 f = r * 0.85 * vec2(cos(a), sin(a));
    vec2 q = dobra_(0.5 + mix(d, f, t) / k);                     // a imagem escorrega da forma certa pra dobrada, e de volta
    return luz_(getFromColor(q), getToColor(q), e_((progress - 0.3) / 0.4));
}
