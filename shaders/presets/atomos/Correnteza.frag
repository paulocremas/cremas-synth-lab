// fx: forca=0.8, tamanho=0.5, velocidade=0.4, sentido=0.25, rumo=0.25, cor=0.1
// opcoes: sentido=vai|volta; rumo=em volta|pra fora; cor=noite|brasa|ácido|da imagem|cinza
// cat: textura
// anda: velocidade, sentido
// estado: canais=4, passos=1, fases=10, escala=0.35
// mod: forca=grave
// ATOMOS · Correnteza. Pinceladas correm em volta do desenho como rio em volta de pedra, no jeito do céu do Van Gogh. forca = até onde
// (0 = nada, 1 = a tela toda); tamanho = de riscos curtos (0) a pinceladas longas (1); velocidade e sentido = como correm; rumo =
// contornando o desenho ou saindo dele; cor = noite estrelada, brasa, ácido, a da imagem ou cinza (pra uma Paleta depois).

uniform float u_fx_forca, u_fx_tamanho, u_fx_sentido, u_fx_rumo, u_fx_cor;

float sorte1(vec2 i) { return abs(hash(i) * 2.0 - 1.0); }     // dobrado: o arredondamento da placa troca 0 por 1 no hash, e a casa vizinha sairia diferente
float liso(vec2 p) {
    vec2 i = floor(p), f = fract(p), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(sorte1(i), sorte1(i + vec2(1.0, 0.0)), u.x), mix(sorte1(i + vec2(0.0, 1.0)), sorte1(i + 1.0), u.x), u.y);
}

float REC = 0.0;                                             // 1 = a imagem tem recorte: o desenho e' a silhueta; 0 = o que e' claro nela
void recorte() {
    float m = 1.0;
    for (int i = 0; i < 4; i++) { float k = float(i) / 3.0; m = min(m, min(min(A(vec2(k, 0.004)).a, A(vec2(k, 0.996)).a), min(A(vec2(0.003, k)).a, A(vec2(0.997, k)).a))); }
    REC = step(m, 0.5);
}
float forma(vec2 q) { vec4 c = A(clamp(q, 0.0, 1.0)); return mix(max(c.r, max(c.g, c.b)), 1.0, REC) * c.a; }
void distancia() {                                           // a beirada do desenho mais perto de cada ponto (jump flooding)
    vec2 st = uv(), ap = vec2(aspecto(), 1.0);
    if (u_fase < 0.5) {                                      // semente: o ponto EXATO da beirada
        vec2 d = px();
        float l = forma(st), t = mix(0.25, 0.5, REC);
        vec2 g = vec2(forma(st + vec2(d.x, 0.0)) - forma(st - vec2(d.x, 0.0)), forma(st + vec2(0.0, d.y)) - forma(st - vec2(0.0, d.y))) * 0.5;
        float m = length(g), k = (t - l) / max(m, 1e-4);
        vec2 v = g / max(m, 1e-4) * k;
        gl_FragColor = m > 0.04 && abs(k) < 1.5 ? vec4(v * d, 1.0, length(v * d * ap)) : vec4(0.0);
        return;
    }
    vec2 d = px() * exp2(9.0 - u_fase);
    vec3 m = vec3(0.0); float b = 1e3;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 j = vec2(float(x), float(y)) * d, q = st + j;
        if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) continue;
        vec3 s = E(q).xyz;
        if (s.z < 0.5) continue;
        s.xy += j;
        float l = length(s.xy * ap);
        if (l < b) { b = l; m = s; }
    }
    gl_FragColor = vec4(m, min(b, 4.0));
}
vec2 rio(vec2 p, float r) {                                  // pra onde a pincelada corre neste ponto
    vec2 q = clamp(desasp(p), 0.0, 1.0), h = vec2(0.008, 0.0); float l = E(q).w;
    vec2 v = vec2(E(q + h).w - E(q - h).w, E(q + h.yx).w - E(q - h.yx).w) * vec2(1.0 / aspecto(), 1.0) * (forma(q) > 0.3 ? -1.0 : 1.0); v /= max(length(v), 1e-4);   // a ladeira da distancia
    vec2 u = r < 0.5 ? vec2(-v.y, v.x) : v;
    float a = (liso(p * 2.3 + 3.0) - 0.5) * 5.0 * smoothstep(0.03, 0.4, l);   // longe da pedra, o rio faz o caminho dele
    return rot(a * (1.0 - 2.0 * floor(u_fx_sentido * 1.999))) * u;
}

void main() {
    recorte();
    if (u_vista < 0.5) { distancia(); return; }
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st), e = E(st);
    if (u_fx_forca <= 0.0 || e.z < 0.01) { gl_FragColor = c; return; }
    float r = floor(u_fx_rumo * 1.999), m = floor(u_fx_cor * 4.999), t0 = mix(0.25, 0.5, REC), N = 72.0, L = mix(0.02, 0.13, u_fx_tamanho), dt = L / 9.0;
    if (e.w > u_fx_forca * u_fx_forca * 1.3 + 0.09 && u_fx_forca < 0.98) { gl_FragColor = c; return; }
    float s = 0.0, w = 0.0, g = 0.0; vec2 a = p, b = p;
    for (int i = 0; i < 9; i++) {                           // soma o ruido ao longo do rio, pros dois lados, com uma janela que anda
        float k = float(i) / 9.0, f = u_anda.y * 6.0, wa = (0.5 + 0.5 * cos(3.1415927 * k)), ha = wa * (0.55 + 0.45 * cos(6.2831853 * (k - f))), hb = wa * (0.55 + 0.45 * cos(6.2831853 * (k + f)));
        s += liso(a * N) * ha + liso(b * N) * hb; w += ha + hb;
        g += (liso(a * 9.0) + liso(b * 9.0)) * wa * 0.5;
        a += rio(a, r) * dt; b -= rio(b, r) * dt;
    }
    s = clamp((s / w - 0.5) * 3.6 + 0.5, 0.0, 1.0); g = g / 4.95;
    float x = clamp(g * 0.9 + (s - 0.5) * 0.75 + 0.25 * sin(e.w * 34.0), 0.0, 1.0);
    vec3 o;
    if (m < 0.5) o = x < 0.5 ? mix(vec3(0.01, 0.03, 0.16), vec3(0.08, 0.3, 0.75), x * 2.0) : mix(vec3(0.2, 0.55, 0.85), vec3(1.0, 0.86, 0.35), smoothstep(0.62, 0.95, x));
    else if (m < 1.5) o = x < 0.5 ? mix(vec3(0.12, 0.0, 0.0), vec3(0.9, 0.08, 0.0), x * 2.0) : mix(vec3(1.0, 0.35, 0.0), vec3(1.0, 0.9, 0.25), smoothstep(0.55, 0.95, x));
    else if (m < 2.5) o = x < 0.5 ? mix(vec3(0.08, 0.0, 0.2), vec3(0.95, 0.0, 0.55), x * 2.0) : mix(vec3(0.0, 0.8, 0.7), vec3(0.85, 1.0, 0.1), smoothstep(0.55, 0.9, x));
    else if (m < 3.5) { vec4 z = A(clamp(st + e.xy * 1.02, 0.0, 1.0)); vec3 h = z.rgb / max(max(z.r, max(z.g, z.b)), 0.3); o = h * (0.08 + 0.95 * x * x); }
    else o = vec3(x);
    o *= 0.72 + 0.5 * s;
    float R = u_fx_forca * u_fx_forca * 1.3, des = REC > 0.5 ? c.a : smoothstep(t0 - 0.15, t0 + 0.15, forma(st));
    float k = smoothstep(R + 0.02, R * 0.55, e.w + (s - 0.5) * 0.12) * (1.0 - des) * smoothstep(0.0, 0.06, u_fx_forca);
    if (u_fx_forca > 0.98) k = 1.0 - des;
    float al = k + c.a * (1.0 - k);
    gl_FragColor = vec4((clamp(o, 0.0, 1.0) * k + c.rgb * c.a * (1.0 - k)) / max(al, 1e-4), al);
}
