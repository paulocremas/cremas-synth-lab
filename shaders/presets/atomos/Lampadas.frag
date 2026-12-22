// fx: quantos=0.5, tamanho=0.5, velocidade=0.5, sentido=0.25, onde=0.25, pisca=0.125, cor=0.125, fundo=0.25
// opcoes: sentido=pra direita|pra esquerda; onde=na beirada|no desenho todo; pisca=corre|alterna|onda|acaso; cor=quente|colorida|da imagem|fria; fundo=preto|imagem
// cat: forma
// anda: velocidade, sentido
// estado: canais=4, passos=1, fases=8, escala=0.4
// mod: tamanho=pulsa
// ATOMOS · Lâmpadas. O desenho vira letreiro de circo: lâmpadas redondas que acendem em sequência. quantos = de poucas e grandes (0) a
// muitas e miúdas (1); tamanho = cada lâmpada, com o clarão; velocidade e sentido = como a luz anda; onde = só na beirada ou enchendo o
// desenho; pisca = correndo, uma sim e uma não, em onda ou ao acaso; cor = quente, colorida, a da imagem ou fria.

uniform float u_fx_quantos, u_fx_tamanho, u_fx_sentido, u_fx_onde, u_fx_pisca, u_fx_cor, u_fx_fundo;

float REC = 0.0;                                             // 1 = a imagem tem recorte: o desenho e' a silhueta; 0 = o que e' claro nela
void recorte() {
    float m = 1.0;
    for (int i = 0; i < 4; i++) { float k = float(i) / 3.0; m = min(m, min(min(A(vec2(k, 0.004)).a, A(vec2(k, 0.996)).a), min(A(vec2(0.003, k)).a, A(vec2(0.997, k)).a))); }
    REC = step(m, 0.5);
}
float forma(vec2 q) {                                        // fora da tela = escuro: imagem toda clara ganha uma moldura
    if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) return 0.0;
    vec4 c = A(q); return mix(max(c.r, max(c.g, c.b)), 1.0, REC) * c.a;
}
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
void main() {
    recorte();
    if (u_vista < 0.5) { distancia(); return; }
    vec2 st = uv(), ap = vec2(aspecto(), 1.0);
    float N = mix(14.0, 52.0, u_fx_quantos), t0 = mix(0.25, 0.5, REC), beira = 1.0 - floor(u_fx_onde * 1.999), ps = floor(u_fx_pisca * 3.999), m = floor(u_fx_cor * 3.999);
    vec2 p = asp(st) * N, g = floor(p); vec3 o = vec3(0.0); float al = 0.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 i = g + vec2(float(x), float(y)), b = (i + 0.5) / N, s = desasp(b);
        if (min(s.x, s.y) < 0.0 || max(s.x, s.y) > 1.0) continue;
        vec4 e = E(s);
        if (e.z < 0.01) continue;
        float f = forma(s), dentro = step(t0, f), d = e.w * N;
        if (beira > 0.5) {                                   // encosta a lampada na beirada: a fileira segue a letra
            if (d > 0.5) continue;
            vec2 v = e.xy; s = clamp(s + v, 0.0, 1.0); b = asp(s);
        } else if (dentro < 0.5) continue;
        float q = i.x - i.y * (1.0 - 2.0 * floor(u_fx_sentido * 1.999)), fase = u_anda.y * 24.0, lig;
        if (ps < 0.5) lig = 0.35 + smoothstep(1.6, 0.4, abs(mod(q + fase, 4.0) - 2.0));
        else if (ps < 1.5) lig = smoothstep(-0.2, 0.2, sin((fase + (mod(i.x + i.y, 2.0)) ) * 3.1415927));
        else if (ps < 2.5) lig = pow(0.5 + 0.5 * sin((i.x * 0.12 + i.y * 0.2 + fase * 0.5) * 6.2831853 * 0.5), 2.0);
        else { float k = floor(fase); lig = mix(step(0.55, hash(i + mod(k, 24.0) * 7.0)), step(0.55, hash(i + mod(k + 1.0, 24.0) * 7.0)), smoothstep(0.7, 1.0, fract(fase))); }
        lig = clamp(lig, 0.06, 1.0);
        vec3 cor = vec3(1.0, 0.74, 0.32);
        if (m > 0.5 && m < 1.5) { float h = mod(i.x + i.y * 2.0, 4.0); cor = h < 1.0 ? vec3(1.0, 0.12, 0.1) : h < 2.0 ? vec3(1.0, 0.75, 0.1) : h < 3.0 ? vec3(0.1, 0.85, 0.35) : vec3(0.15, 0.4, 1.0); }
        else if (m > 1.5 && m < 2.5) { vec2 u = e.xy / max(length(e.xy * ap), 1e-4); vec4 z = A(clamp(s + (beira > 0.5 ? u * 0.008 * (dentro > 0.5 ? -1.0 : 1.0) : vec2(0.0)), 0.0, 1.0)); cor = z.rgb / max(max(z.r, max(z.g, z.b)), 0.2); }
        else if (m > 2.5) cor = vec3(0.75, 0.9, 1.0);
        float r = length(p - b * N), R = mix(0.2, 0.5, u_fx_tamanho), w = N / u_resolution.y;
        float vidro = smoothstep(R + w, R - w, r), z = clamp(r / R, 0.0, 1.0);
        vec3 l = mix(cor * 0.16 + 0.02, mix(cor, vec3(1.0), 0.75 * (1.0 - z * z)) * 1.1, lig) + 0.35 * smoothstep(0.35, 0.1, length((p - b * N) / R + vec2(0.35, 0.4))) * (1.0 - lig * 0.5);
        float cl = lig * (0.85 * exp(-max(r - R, 0.0) * 2.4)) * smoothstep(1.5, 0.6, r) * (0.4 + 0.6 * u_fx_tamanho);
        o = max(o, max(l * vidro, cor * cl)); al = max(al, max(vidro, cl));
    }
    if (floor(u_fx_fundo * 1.999) < 0.5) gl_FragColor = vec4(clamp(o, 0.0, 1.0), 1.0);
    else gl_FragColor = vec4(clamp(o / max(al, 1e-3), 0.0, 1.0), al);
}
