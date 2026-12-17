// ms: 800
// cat: mover
// Mergulha no meio da velha e sai dentro da nova.
vec2 dobra_(vec2 p) { return 1.0 - abs(mod(p, 2.0) - 1.0); }      // fora da imagem = ela espelhada
vec4 transition(vec2 uv) {
    float p = progress * progress * (3.0 - 2.0 * progress);
    vec2 d = uv - 0.5;
    vec4 a = vec4(0.0), b = vec4(0.0);
    float borra = p * (1.0 - p) * 0.5;                           // rastro pra fora, só enquanto anda
    for (int i = 0; i < 8; i++) {
        float k = 1.0 - borra * float(i) / 7.0;
        a += getFromColor(0.5 + d * mix(1.0, 0.25, p) * k);
        b += getToColor(dobra_(0.5 + d * mix(1.75, 1.0, p) * k));   // a nova vem de longe
    }
    return mix(a, b, smoothstep(0.3, 0.7, p)) / 8.0;
}
