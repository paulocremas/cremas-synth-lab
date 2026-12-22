// fx: forca=0.6, quantos=0.4, velocidade=0.25, sentido=0.25, onde=0.17, cor=0.1
// opcoes: sentido=pra fora|pra dentro; onde=em volta|por dentro|os dois; cor=arco-íris|brasa|ácido|gelo|da imagem
// cat: textura
// anda: velocidade, sentido
// estado: canais=4, passos=1, fases=10, escala=0.35
// mod: forca=grave
// ATOMOS · Camadas. Papéis coloridos empilhados em volta do desenho, cada um maior que o de cima, com a sombra entre eles. forca = até
// onde a pilha vai (0 = nada, 1 = a tela toda); quantos = de poucas e largas (0) a muitas e finas (1); velocidade e sentido = como as cores
// correm; onde = em volta, por dentro da letra ou os dois; cor = a família de cores.

uniform float u_fx_forca, u_fx_quantos, u_fx_sentido, u_fx_onde, u_fx_cor;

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
vec2 caminho(vec2 st) {                                      // ate' a beirada; onde dois vizinhos apontam pra lados diferentes, o de um so'
    vec2 g = vec2(floor(378.0 * aspecto() + 0.5), 378.0), a = E(st).xy, b = E((floor(st * g) + 0.5) / g).xy;
    return length((a - b) * vec2(aspecto(), 1.0)) > 0.006 ? b : a;
}
vec3 tinta(float k, vec3 im) {                               // 6 cores por familia, chapadas
    float m = floor(u_fx_cor * 4.999), i = mod(k, 6.0);
    if (m < 0.5) return i < 0.5 ? vec3(0.93, 0.11, 0.14) : i < 1.5 ? vec3(1.0, 0.45, 0.05) : i < 2.5 ? vec3(1.0, 0.83, 0.1) : i < 3.5 ? vec3(0.1, 0.65, 0.3) : i < 4.5 ? vec3(0.08, 0.35, 0.85) : vec3(0.45, 0.12, 0.6);
    if (m < 1.5) return i < 0.5 ? vec3(0.12, 0.0, 0.02) : i < 1.5 ? vec3(0.55, 0.02, 0.03) : i < 2.5 ? vec3(1.0, 0.1, 0.0) : i < 3.5 ? vec3(1.0, 0.42, 0.0) : i < 4.5 ? vec3(1.0, 0.82, 0.1) : vec3(1.0, 0.35, 0.0);
    if (m < 2.5) return i < 0.5 ? vec3(0.8, 1.0, 0.0) : i < 1.5 ? vec3(1.0, 0.0, 0.55) : i < 2.5 ? vec3(0.08, 0.0, 0.16) : i < 3.5 ? vec3(0.0, 0.95, 0.75) : i < 4.5 ? vec3(1.0, 0.4, 0.0) : vec3(0.4, 0.0, 0.9);
    if (m < 3.5) return i < 0.5 ? vec3(0.95, 1.0, 1.0) : i < 1.5 ? vec3(0.6, 0.9, 1.0) : i < 2.5 ? vec3(0.15, 0.6, 0.95) : i < 3.5 ? vec3(0.05, 0.25, 0.7) : i < 4.5 ? vec3(0.02, 0.06, 0.28) : vec3(0.3, 0.75, 0.95);
    return im * (1.0 - 0.75 * abs(i - 3.0) / 3.0);
}

void main() {
    recorte();
    if (u_vista < 0.5) { distancia(); return; }
    vec2 st = uv(), ap = vec2(aspecto(), 1.0);
    vec4 c = A(st), e = E(st);
    if (u_fx_forca <= 0.0 || e.z < 0.01) { gl_FragColor = c; return; }
    float t0 = mix(0.25, 0.5, REC), dd = e.w * (forma(st) > t0 ? -1.0 : 1.0), on = floor(u_fx_onde * 2.999);
    float n = floor(mix(7.0, 45.0, u_fx_quantos * u_fx_quantos)) * (dd < 0.0 ? 7.0 : 1.0), R = u_fx_forca * u_fx_forca * 1.3 * (dd < 0.0 ? 0.3 : 1.0), d = abs(dd);
    float corre = u_anda.y * 12.0, x = d * n + corre, i = floor(x), f = x - i, w = n / u_resolution.y;
    vec2 v = caminho(st), u = v * ap / max(length(v * ap), 1e-5);
    vec4 im = A(clamp(st + v + u / ap * (dd < 0.0 ? -0.004 : 0.006), 0.0, 1.0));
    vec3 ic = im.rgb / max(max(im.r, max(im.g, im.b)), 0.25);
    vec3 a = tinta(i, ic), b = tinta(i + 1.0, ic);
    if (floor(u_fx_sentido * 1.999) > 0.5) { a *= 1.0 - 0.55 * exp(-(1.0 - f) * 5.0); b *= 2.0; }   // pra dentro: a folha de fora e' a de cima
    else a *= 1.0 - 0.55 * exp(-f * 5.0);        // a sombra do papel de cima
    vec3 o = mix(a, b * 0.45, smoothstep(1.0 - w, 1.0 + w, f));
    float beira = (floor(R * n + corre) + 1.0 - corre) / n;  // a ultima folha sai inteira
    beira = min(beira, R + 1.0 / n);
    float k = smoothstep(beira + 1.0 / u_resolution.y, beira - 1.0 / u_resolution.y, d) * smoothstep(0.0, 0.03, u_fx_forca);
    if (on < 0.5) k *= step(0.0, dd); else if (on < 1.5) k *= step(dd, 0.0);
    float perto = step(e.w, 0.004) * (1.0 - REC) * step(0.0, dd), s = REC > 0.5 ? c.a : perto > 0.5 ? clamp(forma(st) / max(max(im.r, max(im.g, im.b)), 0.3), 0.0, 1.0) : smoothstep(t0 - 0.15, t0 + 0.15, forma(st));
    if (dd > 0.0) k *= 1.0 - s * step(on, 0.5); else k *= s;
    float al = k + c.a * (1.0 - k);
    gl_FragColor = vec4(min(o * k + c.rgb * c.a * (1.0 - k * (1.0 - perto)), 1.0) / max(al, 1e-4), al);
}
