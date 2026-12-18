// fx: forca=1, tamanho=0.4, giro=0.1, cor=0
// opcoes: cor=prata|ouro|da imagem
// cat: textura
// volta: giro
// estado: canais=4, passos=1, fases=8, escala=0.4
// mod: giro=anda
// ATOMOS · Cromar. O desenho vira metal polido em relevo, como logotipo de banda pesada. forca = quanto (0 = nada); tamanho = da quina
// fina (0) à letra toda chanfrada (1); giro = de onde vem a luz (a volta fecha: com a tecla ∞ o brilho corre sem parar); cor = prata, ouro ou
// a da própria imagem.

uniform float u_fx_forca, u_fx_tamanho, u_fx_giro, u_fx_cor;

float forma(vec2 q) { vec4 c = A(clamp(q, 0.0, 1.0)); return max(c.r, max(c.g, c.b)) * c.a; }

void main() {
    vec2 st = uv(), ap = vec2(aspecto(), 1.0);
    vec4 e = E(st);                                          // xy = o caminho ate' a beirada mais perto, z = achou, w = a distancia
    if (u_vista < 0.5) {
        if (u_fase < 0.5) {                                  // semente: o ponto EXATO da beirada
            vec2 d = px();
            float l = forma(st);
            vec2 g = vec2(forma(st + vec2(d.x, 0.0)) - forma(st - vec2(d.x, 0.0)), forma(st + vec2(0.0, d.y)) - forma(st - vec2(0.0, d.y))) * 0.5;
            float m = length(g), k = (0.25 - l) / max(m, 1e-4);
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
    float f = smoothstep(0.17, 0.33, forma(st)) * u_fx_forca;
    if (f <= 0.0) { gl_FragColor = c; return; }
    float R = mix(0.006, 0.07, u_fx_tamanho), r = max(0.004, R * 0.22);
    vec2 n = vec2(0.0);                                      // a inclinacao da face = a diferenca de altura em volta (12 pontos: sem serrilha)
    for (int i = 0; i < 12; i++) {
        float a = float(i) * 0.5235988;
        vec2 d = vec2(cos(a), sin(a)), q = clamp(st + d * r * (i / 2 * 2 == i ? 1.0 : 0.55) / ap, 0.0, 1.0);
        vec4 s = E(q);
        float x = s.z < 0.01 ? 1.0 : clamp(s.w / R, 0.0, 1.0);
        n -= d * (forma(q) > 0.25 ? x * (2.0 - x) : 0.0);    // perfil redondo: ingreme na beirada, plano no meio
    }
    n *= 0.3 * mix(1.5, 1.0, u_fx_tamanho); n /= max(1.0, length(n) / 0.95);
    vec2 p = asp(st);
    n += vec2(noise(p * 4.0) - 0.5, noise(p * 4.0 + 20.0) - 0.5) * 0.14;   // metal nunca e' um espelho perfeito
    float a = u_fx_giro * 6.2831853;
    vec2 L = vec2(sin(a), -cos(a));
    float h = -n.y * 0.75 - p.y * 0.3 + 0.1 + 0.12 * dot(n, L);    // o que a face reflete: > 0 = ceu, < 0 = chao
    float ceu = smoothstep(0.0, 0.75, h), chao = smoothstep(-0.02, -0.42, h);
    float k = h > 0.0 ? mix(0.95, 0.3, ceu) : mix(0.1, 0.88, chao);
    k = mix(k, mix(0.08, 1.0, smoothstep(-0.012, 0.012, h)), smoothstep(0.03, 0.0, abs(h)));
    float z = sqrt(max(1.0 - dot(n, n), 0.0));
    float brilho = pow(clamp(dot(n, L) * 0.8 + z * 0.35, 0.0, 1.0), 7.0);
    float faixa = exp(-pow((dot(p, vec2(0.94, 0.34)) - sin(a) * 1.1) * 9.0, 2.0)) * 0.45;   // um risco de luz que atravessa a peca
    vec3 tom = vec3(0.86, 0.92, 1.0), cao = vec3(0.95, 0.9, 0.86);
    float m = floor(u_fx_cor * 2.999);
    if (m > 1.5) { float l = max(c.r, max(c.g, c.b)); tom = c.rgb / max(l, 0.1); tom = mix(tom, tom * tom, 0.6); cao = tom; }
    else if (m > 0.5) { tom = vec3(1.0, 0.8, 0.36); cao = vec3(1.0, 0.62, 0.22); }
    vec3 o = (h > 0.0 ? tom : cao) * k + (brilho + faixa) * mix(vec3(1.0), tom, 0.35);
    gl_FragColor = vec4(mix(c.rgb, clamp(o, 0.0, 1.0), f), c.a);
}
