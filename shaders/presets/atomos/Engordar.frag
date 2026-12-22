// fx: forca=0.65, limiar=0.25, cor=0.17
// opcoes: cor=da imagem|branco|preto
// cat: distorcao
// bipolar: forca
// estado: canais=4, passos=1, fases=8, escala=0.4
// mod: forca=grave
// ATOMOS · Engordar. O traço do desenho engrossa ou afina, como letra que incha no grave. forca = quanto e pra que lado (0.5 = nada; acima
// engorda, abaixo emagrece); limiar = a partir de que brilho é desenho (PNG recortado usa o recorte); cor = a parte nova na cor
// do desenho, ou em branco ou preto, como borda de adesivo.

uniform float u_fx_forca, u_fx_limiar, u_fx_cor;

float REC = 0.0;                                             // 1 = a imagem tem recorte: o desenho e' a silhueta; 0 = o que e' claro nela
void recorte() {
    float m = 1.0;
    for (int i = 0; i < 4; i++) { float k = float(i) / 3.0; m = min(m, min(min(A(vec2(k, 0.004)).a, A(vec2(k, 0.996)).a), min(A(vec2(0.003, k)).a, A(vec2(0.997, k)).a))); }
    REC = step(m, 0.5);
}
float forma(vec2 q) { vec4 c = A(clamp(q, 0.0, 1.0)); return mix(max(c.r, max(c.g, c.b)), 1.0, REC) * c.a; }

void main() {
    vec2 st = uv(), ap = vec2(aspecto(), 1.0);
    vec4 e = E(st);                                          // xy = o caminho ate' a beirada mais perto, z = achou, w = a distancia
    recorte();
    float t = mix(max(u_fx_limiar, 0.04), 0.5, REC);
    if (u_vista < 0.5) {
        if (u_fase < 0.5) {                                  // semente: o ponto EXATO da beirada
            vec2 d = px();
            float l = forma(st);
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
        return;
    }
    vec4 c = A(st);
    float f = (u_fx_forca - 0.5) * 2.0, R = f * abs(f) * 0.09;
    if (abs(f) < 1e-3 || e.z < 0.01) { gl_FragColor = c; return; }
    const float D = 0.005;                                   // a cor se le' um pouco pra la' da beirada: nela, desenho e fundo estao misturados
    float w = 0.7 / u_resolution.y, sd = e.w * (forma(st) > t ? 1.0 : -1.0);
    vec2 gr = vec2(floor(432.0 * aspecto() + 0.5), 432.0), o0 = (floor(st * gr) + 0.5) / gr, v = E(o0).xy;   // a casa da memoria, sem misturar com a
    vec2 q = o0 + v;                                         // vizinha: no meio de dois tracos, cada uma aponta pra um lado
    vec2 h = D / ap, n = vec2(forma(st + vec2(h.x, 0.0)) - forma(st - vec2(h.x, 0.0)), forma(st + vec2(0.0, h.y)) - forma(st - vec2(0.0, h.y)));
    if (e.w > 0.0025 || length(n) < 0.05) n = v * ap * (sd > 0.0 ? -1.0 : 1.0);
    n /= max(length(n), 1e-5); n /= ap;                      // pra dentro do desenho
    vec4 F = sd > D ? c : A(clamp(q + n * D, 0.0, 1.0)), G = sd < -D ? c : A(clamp(q - n * D, 0.0, 1.0));
    F.rgb *= F.a; G.rgb *= G.a; c.rgb *= c.a;
    float k = smoothstep(-w, w, sd + R), m = floor(u_fx_cor * 2.999);
    vec4 o = mix(G, F, k);
    if (m > 0.5 && R > 0.0) {                                // borda de adesivo: a tinta por baixo, o desenho por cima
        o = mix(G, vec4(vec3(m < 1.5 ? 1.0 : 0.0), 1.0), k);
        o = REC > 0.5 ? c + o * (1.0 - c.a) : mix(o, F, smoothstep(-w, w, sd));
    }
    o = mix(c, o, smoothstep(0.0, 0.04, abs(f)));
    gl_FragColor = vec4(o.rgb / max(o.a, 1e-4), o.a);
}
