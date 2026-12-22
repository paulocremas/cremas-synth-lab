// fx: forca=0.6, quantos=0.4, velocidade=0.2, angulo=0.625, forma=0.125, cor=0.17
// opcoes: forma=xadrez|listras|bolas|anéis; cor=preto e branco|brasa|da imagem
// cat: textura
// anda: velocidade, angulo
// estado: canais=4, passos=1, fases=8, escala=0.4
// mod: forca=pulsa
// ATOMOS · Xadrez. O desenho some e só a estampa o mostra: ela estufa e entorta onde ele está, como quadro de ilusão de ótica. forca =
// altura do relevo (0 = nada); quantos = estampa larga (0) a miúda (1); velocidade e angulo = pra onde ela corre; forma = xadrez,
// listras, bolas ou anéis; cor = preto e branco, vermelho e laranja, ou a da imagem.

uniform float u_fx_forca, u_fx_quantos, u_fx_forma, u_fx_cor;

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
float alto(vec2 q) {                                         // o perfil do relevo: redondo, com a saia pra fora da letra
    vec4 e = E(clamp(q, 0.0, 1.0));
    float d = e.w * smoothstep(0.2, 0.3, forma(q)) - e.w * (1.0 - smoothstep(0.2, 0.3, forma(q)));
    return smoothstep(-0.05, 0.045, d);
}

void main() {
    recorte();
    if (u_vista < 0.5) { distancia(); return; }
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float m = floor(u_fx_forma * 3.999), cr = floor(u_fx_cor * 2.999), N = floor(mix(8.0, 34.0, u_fx_quantos * u_fx_quantos) + 0.5), h = 0.0;
    for (int i = 0; i < 8; i++) { float a = float(i) * 0.7853982; h += alto(st + vec2(cos(a) / aspecto(), sin(a)) * 0.012); }
    h /= 8.0;
    vec2 q = p - vec2(0.25, -0.5) * h * u_fx_forca * 0.16, g = (q - vec2(u_anda.x * aspecto(), u_anda.y)) * N;
    vec2 an = (q - u_anda * vec2(0.0)) * N;
    float x, w = 0.9 * N / u_resolution.y * (1.0 + u_fx_forca * 2.0);
    if (m < 0.5) { vec2 s = abs(fract(g * 0.5) - 0.5) - 0.25; s = smoothstep(-w * 0.5, w * 0.5, s); x = mix(s.x, 1.0 - s.x, s.y); }
    else if (m < 1.5) { float y = (q.y * 1.0 - u_anda.y) * N; x = smoothstep(-w, w, abs(fract(y) - 0.5) - 0.25); }
    else if (m < 2.5) { vec2 s = fract(g) - 0.5; x = smoothstep(w, -w, length(s) - mix(0.2, 0.47, h)); }
    else x = smoothstep(-w, w, abs(fract(length(an) - u_anda.y * N) - 0.5) - 0.25);
    vec2 d = vec2(0.006, 0.0);
    float luz = clamp(0.5 + (alto(st - d.yx) - alto(st + d.yx) + alto(st - d) - alto(st + d)) * -0.5 * u_fx_forca, 0.25, 1.0);
    vec3 A1 = vec3(0.0), B1 = vec3(1.0);
    if (cr > 0.5) { A1 = vec3(0.75, 0.0, 0.02); B1 = vec3(1.0, 0.5, 0.02); }
    if (cr > 1.5) { vec4 s = A(st); A1 = s.rgb * s.a * 0.12; B1 = mix(vec3(0.32), s.rgb, smoothstep(0.1, 0.4, forma(st))); }
    vec3 o = mix(A1, B1, x) * mix(1.0, luz * 1.6, 0.35);
    float f = smoothstep(0.0, 0.12, u_fx_forca), al = mix(c.a, 1.0, f);
    gl_FragColor = vec4(mix(c.rgb * c.a, clamp(o, 0.0, 1.0), f) / max(al, 1e-4), al);
}
