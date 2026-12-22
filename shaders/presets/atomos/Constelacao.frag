// fx: quantos=0.85, espessura=0.45, limiar=0.2, fundo=0.25
// opcoes: fundo=preto|imagem
// cat: forma
// mod: espessura=pulsa
// ATOMOS · Constelação. A imagem vira estrelas ligadas por fios, na cor de cada ponto; onde ela é escura não há estrela. quantos = de
// poucas (0) a muitas (1); espessura = dos fios e das estrelas; limiar = a partir de que brilho nasce uma; fundo = só o desenho, ou por cima
// da imagem.

uniform float u_fx_quantos, u_fx_espessura, u_fx_limiar, u_fx_fundo;

float N;
vec2 ponto(vec2 i) {
    float t = mod(u_time, 3600.0), h = hash(i), k = hash(i + 31.0);
    return i + 0.5 + vec2(cos(t * (0.3 + 0.5 * h) + k * 6.28), sin(t * (0.3 + 0.5 * k) + h * 6.28)) * (0.15 + 0.25 * hash(i + 77.0));
}
vec4 fio(vec2 p, vec2 a, vec2 b, vec4 ca, vec4 cb, float g) {
    vec2 d = b - a; float x = clamp(dot(p - a, d) / max(dot(d, d), 1e-5), 0.0, 1.0), l = length(p - a - d * x);
    float f = smoothstep(g, 0.0, l) * ca.a * cb.a * smoothstep(1.75, 0.9, length(d));
    return vec4(mix(ca.rgb, cb.rgb, x) * f, f);
}

void main() {
    vec2 st = uv();
    vec4 c = A(st);
    N = mix(9.0, 60.0, u_fx_quantos * u_fx_quantos);
    vec2 p = asp(st) * N, g = floor(p), P[9]; vec4 K[9];
    float px1 = N / u_resolution.y, g0 = mix(0.05, 0.18, u_fx_espessura * u_fx_espessura), e = max(g0, px1 * 1.2), fraco = g0 / e, lim = max(u_fx_limiar, 0.02);
    vec4 o = vec4(0.0);
    for (int i = 0; i < 9; i++) {
        vec2 q = ponto(g + vec2(mod(float(i), 3.0), floor(float(i) / 3.0 + 0.01)) - 1.0);
        vec4 s = Am(clamp(desasp(q / N), 0.0, 1.0));
        float l = max(s.r, max(s.g, s.b));
        P[i] = q; K[i] = vec4(s.rgb / max(l, 0.05) * (0.55 + 0.45 * l), smoothstep(lim * 0.8, lim * 1.2 + 0.05, l));
        float pisca = 0.75 + 0.25 * sin(mod(u_time, 3600.0) * (1.0 + 3.0 * hash(q * 0.0 + g + float(i))) + float(i)), d = length(p - q), r = e * 1.5 + 0.04;
        float b = K[i].a * (smoothstep(r, r * 0.45, d) + 0.35 * exp(-d * d / (r * r * 5.0)));
        o = max(o, vec4(mix(K[i].rgb, vec3(1.0), 0.5 * smoothstep(r * 0.6, 0.0, d)) * b, b));
    }
    for (int i = 0; i < 9; i++) if (i != 4) o = max(o, fio(p, P[4], P[i], K[4], K[i], e));
    o = max(o, fio(p, P[1], P[3], K[1], K[3], e)); o = max(o, fio(p, P[1], P[5], K[1], K[5], e));
    o = max(o, fio(p, P[7], P[3], K[7], K[3], e)); o = max(o, fio(p, P[7], P[5], K[7], K[5], e));
    o *= fraco;                                              // menor que um pixel: mais fraco, nao mais grosso
    vec4 ch = vec4(0.0); float w = 1e-4;                      // entre as estrelas, um resto da cor delas: o desenho fecha
    for (int i = 0; i < 9; i++) { float k = exp(-dot(p - P[i], p - P[i]) * 3.0); ch += vec4(K[i].rgb, 1.0) * K[i].a * k; w += k; }
    ch /= w; o = max(o, ch * smoothstep(0.35, 0.8, ch.a) * 0.22);
    o = clamp(o, 0.0, 1.0);
    if (floor(u_fx_fundo * 1.999) < 0.5) { float al = max(step(0.002, c.a), o.a); gl_FragColor = vec4(o.rgb / max(al, 1e-4), al); }
    else gl_FragColor = vec4(o.rgb / max(o.a, 1e-4), o.a);
}
