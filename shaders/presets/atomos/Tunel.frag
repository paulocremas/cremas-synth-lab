// fx: forca=0.85, velocidade=0.45, sentido=0.25, forma=0
// opcoes: sentido=pra dentro|pra fora; forma=corredor|tubo|chão e teto
// cat: geometria
// anda: velocidade, sentido
// mod: forca=respira
// ATOMOS · Túnel. A imagem forra as paredes de um túnel e a câmera voa por dentro dele. forca = o fundo do túnel vai pra longe (0 = nada:
// ele enche a tela; 1 = um ponto no fim); velocidade = do voo; sentido = entra ou sai de ré; forma = corredor, tubo, ou só chão e
// teto até o horizonte.

uniform float u_fx_forca, u_fx_sentido, u_fx_forma;

void main() {
    vec2 st = uv();
    if (u_fx_forca <= 0.0) { gl_FragColor = A(st); return; }
    float re = floor(u_fx_sentido * 1.999);                  // de re' a luz alcanca menos
    float W = aspecto(), fm = floor(u_fx_forma * 2.999), N = max(1.0, floor(W + 0.5));
    float s = pow(1.0 - u_fx_forca, 1.5);                    // o fim do tunel, em fracao da tela
    vec4 som = vec4(0.0);
    for (int i = 0; i < 8; i++) {                            // 8 pontos no pixel: longe, a parede tem muita imagem em pouco espaco
        vec2 p = asp(st + (vec2(fract(float(i) * 0.5 + 0.25), (float(i) + 0.5) / 8.0) - 0.5) * px()), q;
        vec2 a = abs(p) / vec2(W, 1.0) * 2.0;
        float m = fm < 0.5 ? max(a.x, a.y) : fm < 1.5 ? length(p) * 2.0 / length(vec2(W, 1.0)) : a.y;   // 1 = a beirada da tela, 0 = o infinito
        if (m <= s) {                                        // o fim do tunel: a imagem de pe', inteira
            q = p / max(s, 1e-4);
            if (abs(q.x) <= 0.5 * W) som += Am(desasp(q));
            continue;
        }
        float z = 1.0 / max(m, 1e-3) - 1.0, g = 1.0;         // o quanto a parede esta' longe, em alturas de tela
        if (fm > 0.5 && fm < 1.5) {
            q = vec2(atan(p.x, p.y) / 6.2831853 * 3.0 + 0.5, z * W * 0.5 - u_anda.y * 2.0);
            q.y = 1.0 - fract(q.y);
        } else if (fm > 1.5 || a.y >= a.x) {                 // chao e teto: a imagem deitada, o topo dela longe
            q = vec2((st.x - 0.5) / m + 0.5, fract(z - u_anda.y * N));
            if (p.y > 0.0) q.y = 1.0 - q.y;                 // no teto, o topo fica perto: le-se de pe' dos dois lados
            g = p.y > 0.0 ? 0.8 : 1.0;
        } else {                                             // paredes: a imagem em pe', como cartaz
            q = vec2(fract((z - u_anda.y * N) / N), 0.5 + 0.5 * p.y / (abs(p.x) / W));
            if (p.x > 0.0) q.x = 1.0 - q.x;
            g = 0.62;
        }
        vec4 c = Am(vec2(fract(q.x), clamp(q.y, 0.0, 1.0)));
        float luz = g * smoothstep(0.0, 0.3 + 0.15 * re, m) * mix(1.0, smoothstep(s, s + 0.1, m), 0.5);
        c.rgb *= luz;
        som += c;
    }
    gl_FragColor = vec4(som.rgb / max(som.a, 1e-4), som.a / 8.0);
}
