// fx: forca=0.6, quantos=0.5, limiar=0.25, cor=0
// opcoes: cor=azul|da imagem
// cat: forma
// estado: canais=4, passos=1, fases=8, escala=0.35
// mod: forca=grave
// ATOMOS · Choque. Raios elétricos correm em volta do desenho e mudam de lugar o tempo todo. forca = até onde eles saltam (0 = nada);
// quantos = de um fio (0) a uma tempestade (1); limiar = a partir de que brilho é desenho; cor = azul de faísca ou a da própria imagem.

uniform float u_fx_forca, u_fx_quantos, u_fx_limiar, u_fx_cor;

float forma(vec2 q) { vec4 c = A(clamp(q, 0.0, 1.0)); return max(c.r, max(c.g, c.b)) * c.a; }
float risco(vec2 p) {                                        // ruido de quina viva, 4 tamanhos: o raio quebra em vez de ondular
    float s = 0.0, a = 0.5;
    for (int i = 0; i < 4; i++) { s += a * abs(noise(p) * 2.0 - 1.0); p = rot(0.8) * p * 2.1 + 9.7; a *= 0.55; }
    return s;
}

void main() {
    vec2 st = uv(), ap = vec2(aspecto(), 1.0);
    vec4 e = E(st);                                          // xy = o caminho ate' a beirada, z = o relogio (negativo = nao achou), w = distancia
    if (u_vista < 0.5) {
        float rel = abs(e.z);
        if (u_fase < 0.5) {
            rel = 1.0 + fract(max(rel, 1.0) - 1.0 + u_dt * 0.25);   // uma volta a cada 4 s
            vec2 d = px();
            float t = max(u_fx_limiar, 0.04), l = forma(st);
            vec2 g = vec2(forma(st + vec2(d.x, 0.0)) - forma(st - vec2(d.x, 0.0)), forma(st + vec2(0.0, d.y)) - forma(st - vec2(0.0, d.y))) * 0.5;
            float m = length(g), k = (t - l) / max(m, 1e-4);
            vec2 v = g / max(m, 1e-4) * k;
            gl_FragColor = m > 0.04 && abs(k) < 1.5 ? vec4(v * d, rel, length(v * d * ap)) : vec4(0.0, 0.0, -rel, 4.0);
            return;
        }
        vec2 d = px() * exp2(7.0 - u_fase);
        vec2 m = vec2(0.0); float b = 1e3;
        for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
            vec2 j = vec2(float(x), float(y)) * d, q = st + j;
            if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) continue;
            vec3 s = E(q).xyz;
            if (s.z < 0.5) continue;
            s.xy += j;
            float l = length(s.xy * ap);
            if (l < b) { b = l; m = s.xy; }
        }
        gl_FragColor = b < 100.0 ? vec4(m, rel, min(b, 4.0)) : vec4(0.0, 0.0, -rel, 4.0);
        return;
    }
    float R = u_fx_forca * u_fx_forca * 0.28, d = e.w;
    if (e.z < 0.5 || R <= 0.0) { gl_FragColor = vec4(0.0); return; }
    vec2 p = asp(st);
    float n = 1.0 + u_fx_quantos * 5.0, t = fract(e.z) * 48.0, soma = 0.0, quente = 0.0;
    for (int i = 0; i < 6; i++) {
        float k = float(i), q = clamp(n - k, 0.0, 1.0);
        if (q <= 0.0) break;
        float tt = t + k * 0.37, passo = mod(floor(tt), 48.0), vida = 1.0 - fract(tt);   // 12 desenhos por segundo, um de cada vez
        vec2 s = vec2(hash(vec2(passo, k)), hash(vec2(k, passo + 50.0))) * 40.0;
        float onde = smoothstep(0.42, 0.62, noise(p * 3.0 + s.yx));                      // so' em pedacos do contorno
        float f = abs(d - R * max(risco(p * 4.0 + s) * 2.6 - 0.75, 0.0));                       // a linha em que o raio passa
        float g = q * onde * (0.35 + 0.65 * vida);
        soma += g * 0.0035 / (f + 0.0025) * smoothstep(0.05, 0.0, f);
        quente += g * smoothstep(0.0045, 0.001, f);
    }
    soma += 0.25 * exp(-d * 60.0) * u_fx_forca;
    float dentro = mix(1.0, 0.3, smoothstep(0.0, 0.1, forma(st) - u_fx_limiar));   // por cima do desenho as faiscas sao fracas: ele continua legivel
    soma *= dentro; quente *= dentro;
    vec3 cor = vec3(0.3, 0.5, 1.0);
    if (floor(u_fx_cor * 1.999) > 0.5) {
        vec3 c = vec3(0.0); float m = 1e-5;
        for (int i = 0; i < 12; i++) {                       // a cor em volta da beirada, pesada pelo brilho: 12 pontos, senao a luz sai em leque
            float a = float(i) * 2.3999632;
            vec4 s = A(clamp(st + e.xy + vec2(cos(a), sin(a)) * (0.006 + 0.0028 * float(i)) / ap, 0.0, 1.0));
            float l = max(s.r, max(s.g, s.b)) * s.a; l *= l;
            c += s.rgb * l; m += l;
        }
        c /= m; c /= max(max(c.r, max(c.g, c.b)), 0.003); cor = c * c;
    }
    float b = clamp(quente, 0.0, 1.0), al = clamp(soma * 1.3 + b, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(cor, vec3(1.0), clamp(b + 0.3 * (soma - 0.8), 0.0, 1.0)), 0.0, 1.0), al);
}
