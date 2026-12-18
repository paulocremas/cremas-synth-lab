// fx: forca=0.75, espessura=0.35, limiar=0.25, cor=0, fundo=0
// opcoes: cor=rosa e azul|da imagem; fundo=preto|imagem
// cat: forma
// estado: canais=4, passos=1, fases=8, escala=0.4
// mod: forca=pulsa
// ATOMOS · Neon. O contorno do desenho vira tubo de luz, como letreiro de bar, com o clarão em volta. forca = quanto está aceso (0 =
// apagado, só o vidro); espessura = do tubo; limiar = a partir de que brilho é desenho; cor = rosa virando azul de um lado ao outro, ou
// a da própria imagem; fundo = preto ou por cima da imagem.

uniform float u_fx_forca, u_fx_espessura, u_fx_limiar, u_fx_cor, u_fx_fundo;

float forma(vec2 q) {                                        // fora da tela = escuro: imagem toda clara ganha uma moldura de neon, nao uma tela preta
    if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) return 0.0;
    vec4 c = A(q);
    return max(c.r, max(c.g, c.b)) * c.a;
}

void main() {
    vec2 st = uv(), ap = vec2(aspecto(), 1.0);
    vec4 e = E(st);                                          // xy = o caminho ate' a beirada mais perto, z = achou, w = a distancia
    if (u_vista < 0.5) {
        if (u_fase < 0.5) {                                  // semente: o ponto EXATO da beirada, nao o pixel (senao o tubo sai serrilhado)
            vec2 d = px();
            float t = max(u_fx_limiar, 0.04), l = forma(st);
            vec2 g = vec2(forma(st + vec2(d.x, 0.0)) - forma(st - vec2(d.x, 0.0)), forma(st + vec2(0.0, d.y)) - forma(st - vec2(0.0, d.y))) * 0.5;
            float m = length(g), k = (t - l) / max(m, 1e-4);
            vec2 v = g / max(m, 1e-4) * k;
            gl_FragColor = m > 0.04 && abs(k) < 1.7 ? vec4(v * d, 1.0, length(v * d * ap)) : vec4(0.0);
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
    float preto = floor(u_fx_fundo * 1.999) < 0.5 ? 1.0 : 0.0;
    if (e.z < 0.01) { gl_FragColor = vec4(0.0, 0.0, 0.0, preto); return; }
    float r = mix(0.003, 0.014, u_fx_espessura), d = e.w, w = 1.0 / u_resolution.y, f = u_fx_forca;
    vec3 cor = mix(vec3(1.0, 0.1, 0.5), vec3(0.1, 0.45, 1.0), smoothstep(0.2, 0.8, st.x + 0.25 * (st.y - 0.5)));
    if (floor(u_fx_cor * 1.999) > 0.5) {
        vec3 c = vec3(0.0); float m = 1e-5;
        for (int i = 0; i < 12; i++) {                       // a cor em volta da beirada, pesada pelo brilho: 12 pontos, senao a luz sai em leque
            float a = float(i) * 2.3999632;
            float R = 0.006 + 0.0028 * float(i) + d * 1.1 * fract(float(i) * 0.618);
            vec4 s = A(clamp(st + e.xy * (1.0 - 0.3 * smoothstep(0.0, 0.08, d)) + vec2(cos(a), sin(a)) * R / ap, 0.0, 1.0));
            float l = max(s.r, max(s.g, s.b)) * s.a; l *= l;
            c += s.rgb * l; m += l;
        }
        c /= m; c /= max(max(c.r, max(c.g, c.b)), 0.003); cor = c * c;
    }
    float tubo = 1.0 - smoothstep(r - w, r + w, d), x = clamp(d / r, 0.0, 1.0);
    float clarao = (0.5 * exp(-max(d - r, 0.0) * 55.0) + 0.3 * exp(-max(d - r, 0.0) * 14.0)) * smoothstep(0.22, 0.12, d) * f;
    vec3 vidro = cor * 0.1 + 0.05 + 0.25 * smoothstep(0.5, 0.0, abs(x - 0.35));   // apagado: um vidro escuro com um fio de reflexo
    vec3 luz = mix(cor * 1.1, vec3(1.0), (1.0 - smoothstep(0.0, 0.85, x)) * 0.92);
    vec3 o = mix(cor * clarao, mix(vidro, luz, smoothstep(0.0, 0.5, f)) * (0.75 + 0.25 * f), tubo);
    if (preto > 0.5) { gl_FragColor = vec4(o, 1.0); return; }
    float al = max(tubo, clarao);
    gl_FragColor = vec4(mix(cor, o, tubo), al);
}
