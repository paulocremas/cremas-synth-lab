// ms: 1900
// cat: desmanchar
// nome: estilhaço
// A velha racha como vidro e os cacos caem, do meio pra fora.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
const vec2 G = vec2(6.0, 3.0);                                   // quantos cacos na tela
vec2 meio_(vec2 i) { return i + 0.5 + 0.8 * (vec2(h_(i + 3.0), h_(i + 71.0)) - 0.5); }
vec3 caco_(vec2 p) {                                             // de que caco é o ponto, e a distância até a rachadura
    vec2 b = floor(p), id = b; float d1 = 9.0, d2 = 9.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 i = b + vec2(float(x), float(y)), v = meio_(i) - p; float d = length(v);
        if (d < d1) { d2 = d1; d1 = d; id = i; } else d2 = min(d2, d);
    }
    return vec3(id, d2 - d1);
}
vec4 transition(vec2 uv) {
    vec2 p = uv * G;
    vec4 o = getToColor(0.5 + (uv - 0.5) * (1.0 - 0.08 * (1.0 - e_(progress))));
    float racha = e_(progress / 0.12);
    for (int y = -1; y <= 3; y++) for (int x = -1; x <= 6; x++) {
        vec2 i = vec2(float(x), float(y)), c = meio_(i), fora = c / G - 0.5;
        float a = h_(i + 17.0), t = clamp((progress - 0.10 - 0.30 * length(fora) - 0.08 * a) / 0.52, 0.0, 1.0);
        if (t >= 1.0) continue;
        vec2 m = c + G * (fora * 0.55 * t + vec2(0.0, 0.08 * t - 1.75 * t * t));           // abre, e cai cada vez mais depressa
        vec2 v = (p - m) / (1.0 + 0.35 * t);
        if (dot(v, v) > 1.9) continue;
        float g = (a - 0.5) * 5.0 * t, s = sin(g), k = cos(g); v = mat2(k, -s, s, k) * v;
        v.x /= mix(1.0, 0.35 + 0.65 * abs(cos(5.0 * a + 4.0 * t)), e_(t * 3.0));             // vira de lado no ar
        vec3 q = caco_(c + v);
        if (abs(q.x - i.x) + abs(q.y - i.y) > 0.5) continue;
        vec4 f = getFromColor(clamp((c + v) / G, 0.0, 1.0));
        f.rgb *= 1.0 + e_(t * 4.0) * 0.5 * (h_(i + 5.0) - 0.6);    // cada caco pega a luz de um jeito
        f.rgb = mix(f.rgb, f.rgb * 0.35 + 0.45, racha * (1.0 - smoothstep(0.0, 0.05, q.z)));   // a quina do vidro
        o = mix(o, f, 1.0 - e_((t - 0.7) / 0.3));
    }
    return o;
}
