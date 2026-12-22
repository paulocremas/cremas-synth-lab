// ms: 1400
// cat: mover
// Mergulha no meio da velha e sai dentro da nova.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec2 dobra_(vec2 p) { return 1.0 - abs(mod(p, 2.0) - 1.0); }      // fora da imagem = ela espelhada
float h_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec4 transition(vec2 uv) {
    float p = e_(progress), g = h_(gl_FragCoord.xy);
    vec2 d = uv - 0.5;
    vec4 a = vec4(0.0), b = vec4(0.0);
    float borra = p * (1.0 - p) * 1.1;                           // rastro pra fora, só enquanto anda
    for (int i = 0; i < 14; i++) {
        float k = 1.0 - borra * (float(i) + g) / 14.0;
        vec4 x = getFromColor(0.5 + d * mix(1.0, 0.3, p) * k), y = getToColor(dobra_(0.5 + d * mix(1.75, 1.0, p) * k));   // a nova vem de longe
        a += x * x; b += y * y;
    }
    return luz_(sqrt(a / 14.0), sqrt(b / 14.0), e_((p - 0.15) / 0.7));
}
