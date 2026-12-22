// fx: forca=0.5, quantos=0.35, velocidade=0.35, sentido=0.25, cor=0.125, brilho=0.25
// opcoes: sentido=pra baixo|pra cima; cor=da imagem|sangue|slime|preto; brilho=chapado|molhado
// cat: distorcao
// anda: velocidade, sentido
// mod: forca=grave
// ATOMOS · Pingar. Pingos grossos descem da beirada do desenho, engordam na ponta e se soltam, como tinta ou letreiro de terror. forca =
// comprimento (0 = nada); quantos = de poucos e grossos (0) a muitos e finos (1); velocidade = com que rapidez as gotas caem (0 = só
// penduradas); sentido = pra baixo ou pra cima; cor = a da beirada, sangue, slime ou preto; brilho = chapado ou molhado.

uniform float u_fx_forca, u_fx_quantos, u_fx_sentido, u_fx_cor, u_fx_brilho;

float forma(vec2 q) {
    if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) return 0.0;
    vec4 c = A(q);
    return max(c.r, max(c.g, c.b)) * c.a;
}

void main() {
    vec2 st = uv();
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float lado = floor(u_fx_sentido * 1.999) < 0.5 ? 1.0 : -1.0, N = floor(mix(14.0, 90.0, u_fx_quantos * u_fx_quantos)) * aspecto(), L = u_fx_forca * 0.42;
    float w = N / u_resolution.y, al = 0.0, luz = 0.5, br = 0.0; vec4 tom = vec4(0.0);
    float x = st.x * N, i = floor(x), f = x - i - 0.5, cx = (i + 0.5) / N;
    float meu = L * (0.12 + 0.88 * pow(hash(vec2(i, 3.0)), 1.6)) * (0.8 + 0.2 * sin(mod(u_time, 3600.0) * (0.5 + hash(vec2(i, 8.0))) + i)), y0 = -1.0;
    if (max(forma(st), forma(vec2(cx, st.y))) < 0.3) for (int k = 1; k <= 48; k++) {     // sobe pela coluna do pingo ate' a beirada de onde ele sai
        float y = float(k) / 48.0 * L * 2.6;
        if (forma(vec2(cx, st.y - y * lado)) > 0.3) { y0 = y; break; }
    }
    if (y0 > 0.0) {
        float a = y0 - L * 2.6 / 48.0, b = y0;
        for (int k = 0; k < 5; k++) { float m = (a + b) * 0.5; if (forma(vec2(cx, st.y - m * lado)) > 0.3) b = m; else a = m; }
        float y = b, r = 0.30 + 0.1 * hash(vec2(i, 5.0));   // y = quanto desceu da beirada
        float h = mix(0.5, r * 0.62, smoothstep(0.0, 1.6 / N, y)), t = clamp(y / max(meu, 1e-3), 0.0, 1.0);
        h = mix(h, r, smoothstep(0.55, 0.95, t));
        float d = abs(f) - h;                                // o fio, fechado por uma ponta redonda
        if (y > meu) d = length(vec2(f, (y - meu) * N)) - r;
        al = smoothstep(w * 0.7, -w * 0.7, d);
        vec2 n = vec2(f / max(h, 0.1), y > meu ? (y - meu) * N / r : 0.0);
        float q = fract(u_anda.y * lado + hash(vec2(i, 13.0)));   // a gota que se solta: cai acelerando
        if (u_anda.y > 0.0) {
            float yg = meu + q * q * L * 1.9, rg = r * 0.85 * smoothstep(0.0, 0.15, q) * smoothstep(1.0, 0.8, q);
            vec2 g = vec2(f, (y - yg) * N * (y < yg ? 0.55 : 1.0));
            float dg = smoothstep(w * 0.7, -w * 0.7, length(g) - rg);
            if (dg > al) { al = dg; n = g / max(rg, 0.05); }
        }
        n *= vec2(1.0, lado);
        float z = sqrt(max(1.0 - dot(n, n), 0.0));
        luz = clamp(0.5 + 0.5 * dot(n, vec2(-0.5, -0.6)) + 0.25 * z, 0.0, 1.0); br = smoothstep(0.35, 0.1, length(n - vec2(-0.45, -0.25 * lado)));
        for (int k = 0; k < 6; k++) { vec4 s = A(clamp(vec2(cx + (hash(vec2(i, float(k))) - 0.5) * 0.02, st.y - (b + 0.004 + 0.009 * float(k)) * lado), 0.0, 1.0)); if (max(s.r, max(s.g, s.b)) * s.a > max(tom.r, max(tom.g, tom.b)) * tom.a) tom = s; }
    }
    float m = floor(u_fx_cor * 3.999), molha = floor(u_fx_brilho * 1.999);
    vec3 o = tom.rgb;
    if (m > 0.5) o = m < 1.5 ? vec3(0.72, 0.0, 0.03) : m < 2.5 ? vec3(0.45, 0.95, 0.08) : vec3(0.0);
    if (molha > 0.5) o = o * mix(0.45, 1.1, luz) + br * 0.75;
    float a = al + c.a * (1.0 - al);
    gl_FragColor = vec4(clamp(o * al + c.rgb * c.a * (1.0 - al), 0.0, 1.0) / max(a, 1e-4), a);
}
