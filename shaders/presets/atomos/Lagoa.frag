// fx: forca=0.6, quantos=0.4, rastro=0.6, cor=0.1
// opcoes: cor=água|linhas|brasa|ácido|só a onda
// cat: distorcao
// estado: canais=4, passos=3, escala=0.28
// mod: forca=pulsa
// ATOMOS · Lagoa. O desenho boia na água e manda ondas de verdade, com a forma dele: elas se cruzam, batem e se somam. forca = altura
// das ondas (0 = calma); quantos = de ondas largas (0) a apertadas (1); rastro = quanto elas viajam antes de sumir; cor = a água entorta a
// imagem, linhas preto e branco, brasa, ácido, ou só a onda em cinza (pra uma Paleta, ou pra entrada B do Deslocar). limpar = acalma.

uniform float u_fx_forca, u_fx_quantos, u_fx_rastro, u_fx_cor;

float forma(vec2 q) { vec4 c = A(clamp(q, 0.0, 1.0)); return max(c.r, max(c.g, c.b)) * c.a; }

void main() {
    vec2 st = uv(), d = px();
    vec4 c = A(st), e = E(st);                               // x = altura, y = velocidade, z = o relogio das ondas
    if (u_vista < 0.5) {
        float v = (E(st + vec2(d.x, 0.0)).x + E(st - vec2(d.x, 0.0)).x + E(st + vec2(0.0, d.y)).x + E(st - vec2(0.0, d.y)).x) * 0.25;
        v = e.y + (v - e.x) * 0.62;
        float m = smoothstep(0.25, 0.6, forma(st)), t = fract(e.z + u_dt * mix(1.2, 5.0, u_fx_quantos * u_fx_quantos));
        vec2 b = min(st, 1.0 - st) * vec2(aspecto(), 1.0);
        v *= decai(mix(0.06, 2.5, u_fx_rastro * u_fx_rastro)) * (1.0 - 0.12 * smoothstep(0.06, 0.0, min(b.x, b.y)));   // a margem engole a onda
        float h = e.x + v;
        h = mix(h, u_fx_forca * sin(t * 6.2831853), m * 0.35); v *= 1.0 - m * 0.35;
        gl_FragColor = vec4(clamp(h, -2.0, 2.0), clamp(v, -1.0, 1.0), t, 1.0);
        return;
    }
    float m = floor(u_fx_cor * 4.999), h = e.x;
    vec2 g = vec2(E(st + vec2(0.004 / aspecto(), 0.0)).x - E(st - vec2(0.004 / aspecto(), 0.0)).x, E(st + vec2(0.0, 0.004)).x - E(st - vec2(0.0, 0.004)).x);
    float des = smoothstep(0.2, 0.45, forma(st)), al = mix(c.a, 1.0, smoothstep(0.0, 0.05, abs(h) + length(g)));
    float anda = smoothstep(0.0, 0.03, abs(h) + length(g) * 2.0);
    vec3 o;
    if (m < 0.5) {
        vec4 s = A(clamp(st + g * 0.07, 0.0, 1.0)); float luz = dot(g, vec2(-0.6, -0.8)) * 2.6;
        o = s.rgb * s.a + vec3(0.02, 0.16, 0.26) * smoothstep(0.0, 0.3, abs(h)) + vec3(0.5, 0.85, 1.0) * max(luz, 0.0) * 0.7 + vec3(0.9, 1.0, 1.0) * pow(clamp(luz * 1.3, 0.0, 1.0), 6.0);
        o *= 1.0 - 0.35 * clamp(-luz, 0.0, 1.0);
    } else if (m < 3.5) {
        float k = h * 5.0 + 0.5, i = floor(k), w = length(vec2(dFdx(k), dFdy(k))) + 1e-3, x = smoothstep(1.0 - min(w, 0.9), 1.0, k - i);
        if (m < 1.5) o = vec3(mix(mod(i, 2.0), 1.0 - mod(i, 2.0), x));
        else { float q = mod(i + 2.0, 4.0); q += x; vec3 a0 = m < 2.5 ? vec3(0.75, 0.0, 0.0) : vec3(0.15, 0.0, 0.35), a1 = m < 2.5 ? vec3(1.0, 0.3, 0.0) : vec3(1.0, 0.0, 0.5), a2 = m < 2.5 ? vec3(1.0, 0.65, 0.0) : vec3(0.0, 0.85, 0.8), a3 = m < 2.5 ? vec3(1.0, 0.92, 0.25) : vec3(0.85, 1.0, 0.0);
            q = mod(q, 4.0); o = q < 1.0 ? mix(a0, a1, q) : q < 2.0 ? mix(a1, a2, q - 1.0) : q < 3.0 ? mix(a2, a3, q - 2.0) : mix(a3, a0, q - 3.0); }
        o = mix(o, c.rgb, des); anda = max(anda, smoothstep(0.0, 0.05, u_fx_forca));
    } else { o = vec3(clamp(0.5 + h * 0.5, 0.0, 1.0)); anda = 1.0; }
    al = mix(c.a, 1.0, anda);
    gl_FragColor = vec4(clamp(mix(c.rgb * c.a, o, anda), 0.0, 1.0) / max(al, 1e-4), al);
}
