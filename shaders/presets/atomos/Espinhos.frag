// fx: forca=0.5, quantos=0.45, velocidade=0.2, sentido=0.25, forma=0.125, cor=0.125
// opcoes: sentido=pra um lado|pro outro; forma=espinho|pelo|chama|onda; cor=da imagem|branco|preto|brasa
// cat: forma
// entra: troca
// anda: velocidade, sentido
// estado: canais=4, passos=1, fases=8, escala=0.4
// mod: forca=pulsa
// ATOMOS · Espinhos. Pontas nascem da beirada do desenho e correm em volta dele, como logo de metal. forca = comprimento (0 = nada);
// quantos = de poucas e largas (0) a muitas e finas (1); velocidade e sentido = como correm; forma = espinho reto, pelo torto,
// chama que lambe ou onda redonda; cor = a da beirada, branco, preto ou brasa.

uniform float u_fx_forca, u_fx_quantos, u_fx_sentido, u_fx_forma, u_fx_cor;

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
    vec2 d = px() * exp2(7.0 - u_fase);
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
    vec2 g = vec2(floor(432.0 * aspecto() + 0.5), 432.0), a = E(st).xy, b = E((floor(st * g) + 0.5) / g).xy;
    return length((a - b) * vec2(aspecto(), 1.0)) > 0.006 ? b : a;
}
void main() {
    recorte();
    if (u_vista < 0.5) { distancia(); return; }
    vec2 st = uv(), ap = vec2(aspecto(), 1.0);
    vec4 c = A(st), e = E(st);
    if (u_fx_forca <= 0.0 || e.z < 0.01) { gl_FragColor = c; return; }
    float fm = floor(u_fx_forma * 3.999), t0 = mix(0.25, 0.5, REC), d = e.w * (forma(st) > t0 ? -1.0 : 1.0);
    vec2 v = caminho(st), n = v * ap / max(length(v * ap), 1e-5), h1 = vec2(0.006, 0.0);
    if (e.w > 0.006) n = -vec2(E(st + h1 / ap).w - E(st - h1 / ap).w, E(st + h1.yx).w - E(st - h1.yx).w);   // a ladeira da distancia: lisa, sem o degrau da memoria
    else { h1 = vec2(0.008, 0.0); n = vec2(forma(st + h1 / ap) - forma(st - h1 / ap), forma(st + h1.yx) - forma(st - h1.yx)); }
    float firme = e.w > 0.006 ? smoothstep(0.003, 0.008, length(n)) : 1.0;   // no meio de dois tracos nao ha' lado: ali nao nasce espinho
    n /= max(length(n), 1e-5);
    vec2 b = asp(st) + n * e.w;
    float N = floor(mix(8.0, 60.0, u_fx_quantos * u_fx_quantos)) * (fm > 0.5 && fm < 1.5 ? 2.0 : 1.0), R = u_fx_forca * mix(0.32, 0.12, u_fx_quantos);
    float t = ((abs(n.x) > abs(n.y) ? b.y : b.x) + atan(n.y, n.x) * 0.05) * N, x = max(d, 0.0) / R;   // o lugar ao longo da beirada; numa quina, em leque
    if (fm > 0.5 && fm < 1.5) t += (liso(b * 9.0) - 0.5) * 5.0 * x * x;                                                // pelo: entorta na ponta
    if (fm > 1.5 && fm < 2.5) t += sin(x * 5.0 - u_anda.y * 6.2831853 * 9.0 + b.x * 9.0) * 0.45 * x;                    // chama: balanca
    t += x * 0.35 * (1.0 - 2.0 * floor(u_fx_sentido * 1.999));   // a ponta fica pra tras de quem corre
    t += u_anda.y * 32.0;
    float k = floor(t), f = t - k, h = mix(0.3, 1.0, hash(vec2(mod(k, 32.0), 5.0))), q = 1.0 - abs(f - 0.5) * 2.0;
    if (fm > 1.5 && fm < 2.5) { h *= 0.65 + 0.5 * liso(vec2(mod(k, 32.0) * 3.0, 0.0) + vec2(cos(u_anda.y * 6.2831853 * 3.0), sin(u_anda.y * 6.2831853 * 3.0)) * 1.4); q = pow(q, 0.8); }
    if (fm > 2.5) { h = 0.75; q = 0.5 + 0.5 * sin((f - 0.25) * 6.2831853); }
    float alto = max(R * h * q * firme, 0.007), w = sqrt(1.0 + pow(2.0 * N * R * h, 2.0)) / u_resolution.y;
    float a = smoothstep(w, -w, d - alto) * smoothstep(0.0, 0.02, u_fx_forca) * step(-0.003, d);
    vec4 s = A(clamp(st + v + n / ap * 0.006, 0.0, 1.0));
    float l = max(s.r, max(s.g, s.b)), m = floor(u_fx_cor * 3.999);
    vec3 o = s.rgb * mix(0.85, 0.3, clamp(d / R, 0.0, 1.0));    // escurece pra ponta: a letra continua legivel
    if (m > 0.5) o = vec3(m < 1.5 ? 1.0 : 0.0);
    if (m > 2.5) o = mix(vec3(1.0, 0.85, 0.2), vec3(0.9, 0.05, 0.02), smoothstep(0.0, 0.75, d / R));
    float perto = step(e.w, 0.004) * (1.0 - REC), des = REC > 0.5 ? c.a : perto > 0.5 ? clamp(forma(st) / max(l, 0.3), 0.0, 1.0) : step(t0, forma(st));
    a *= 1.0 - des;                                          // na beirada suave o desenho ja' vem misturado com o preto: soma, nao cobre
    float al = a + c.a * (1.0 - a);
    gl_FragColor = vec4(min(o * a + c.rgb * c.a * (1.0 - a * (1.0 - perto)), 1.0) / max(al, 1e-4), al);
}
