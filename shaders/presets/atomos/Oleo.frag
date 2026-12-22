// fx: forca=1, tamanho=0.5, velocidade=0.35, sentido=0.25, onde=0.17, cor=0.1, tinta=0.25
// opcoes: sentido=vai|volta; onde=em volta|no desenho|tudo; cor=brasa|ácido|óleo|gelo|preto e branco; tinta=chapada|macia
// cat: textura
// anda: velocidade, sentido
// estado: canais=4, passos=1, fases=10, escala=0.35
// mod: tamanho=respira
// ATOMOS · Óleo e água. Tintas que não se misturam boiam em volta do desenho. Acompanham o contorno dele, como os projetores de óleo dos
// shows dos anos 60. forca = quanto (0 = nada); tamanho = de manchas miúdas (0) a enormes (1); velocidade e sentido = como escorrem;
// onde = em volta, dentro do desenho ou em tudo; cor = a família de tintas; tinta = chapada, de serigrafia, ou macia.

uniform float u_fx_forca, u_fx_tamanho, u_fx_sentido, u_fx_onde, u_fx_cor, u_fx_tinta;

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
vec3 cores(float t) {                                        // 5 tintas por familia, em volta
    float m = floor(u_fx_cor * 4.999), i = mod(t, 5.0);
    if (m < 0.5) return i < 1.0 ? vec3(1.0, 0.38, 0.0) : i < 2.0 ? vec3(1.0, 0.8, 0.08) : i < 3.0 ? vec3(0.92, 0.04, 0.02) : i < 4.0 ? vec3(0.16, 0.0, 0.02) : vec3(1.0, 0.16, 0.0);
    if (m < 1.5) return i < 1.0 ? vec3(0.75, 1.0, 0.0) : i < 2.0 ? vec3(1.0, 0.0, 0.5) : i < 3.0 ? vec3(0.1, 0.0, 0.25) : i < 4.0 ? vec3(0.0, 0.9, 0.8) : vec3(1.0, 0.45, 0.0);
    if (m < 2.5) return i < 1.0 ? vec3(0.1, 0.05, 0.3) : i < 2.0 ? vec3(0.65, 0.1, 0.6) : i < 3.0 ? vec3(0.95, 0.65, 0.2) : i < 4.0 ? vec3(0.1, 0.65, 0.55) : vec3(0.1, 0.25, 0.75);
    if (m < 3.5) return i < 1.0 ? vec3(0.02, 0.07, 0.3) : i < 2.0 ? vec3(0.1, 0.5, 0.95) : i < 3.0 ? vec3(0.85, 0.98, 1.0) : i < 4.0 ? vec3(0.35, 0.8, 1.0) : vec3(0.04, 0.2, 0.6);
    return vec3(mod(floor(i), 2.0) * step(i, 4.0));
}

void main() {
    recorte();
    if (u_vista < 0.5) { distancia(); return; }
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st), e = E(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float a = u_anda.y * 6.2831853, t0 = mix(0.25, 0.5, REC), on = floor(u_fx_onde * 2.999), lg = on > 0.5 && on < 1.5 ? 2.2 : 1.0;
    float z = mix(5.0, 1.0, sqrt(u_fx_tamanho)) * lg, d = e.z > 0.01 ? e.w : 0.0, s = REC > 0.5 ? c.a : smoothstep(t0 - 0.15, t0 + 0.15, forma(st));
    vec2 o1 = vec2(cos(a), sin(a) * (1.0 - 2.0 * floor(u_fx_sentido * 1.999))), q = p * z;
    vec2 w = vec2(liso(q * 1.3 + o1 * 1.1 + 5.0), liso(q * 1.3 - o1.yx * 1.1 + 31.0)) - 0.5;
    vec2 w2 = vec2(liso(q * 1.1 + w * 3.2 + o1.yx * 0.8 + 57.0), liso(q * 1.1 + w * 3.2 - o1 * 0.8 + 83.0)) - 0.5;
    float k = liso(q + w2 * 3.6 + 11.0) * 7.0 + d * 9.0 * lg + length(w2) * 2.5;   // d: as manchas abracam o desenho
    float i = floor(k), f = k - i, g = length(vec2(dFdx(k), dFdy(k))) + 1e-4;
    vec3 x = cores(i), y = cores(i + 1.0), o;
    if (floor(u_fx_tinta * 1.999) < 0.5) {
        o = mix(x, y, smoothstep(1.0 - min(g, 0.9), 1.0, f));
        o *= 1.0 - 0.35 * smoothstep(0.16, 0.0, f);          // a tinta de cima faz sombra na de baixo
    } else { o = mix(x, y, smoothstep(0.1, 0.95, f)); o += 0.35 * pow(max(0.0, sin(k * 3.1415927)), 12.0); }
    float al = u_fx_forca * (on < 0.5 ? 1.0 - s : on < 1.5 ? s : 1.0), r = mix(c.a, 1.0, al);
    if (on > 0.5 && on < 1.5 && REC > 0.5) r = c.a;
    gl_FragColor = vec4(mix(c.rgb * c.a, clamp(o, 0.0, 1.0) * (r < 1.0 && on > 0.5 && on < 1.5 ? c.a : 1.0), al) / max(r, 1e-4), r);
}
