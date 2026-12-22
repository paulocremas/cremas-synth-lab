// fx: forca=0.6, giro=0.1, tamanho=0.6, parede=0.125, cor=0.125
// opcoes: parede=lisa|tijolo|madeira|cortina; cor=quente|branca|vermelha|duas luzes
// cat: textura
// volta: giro
// mod: giro=anda
// ATOMOS · Holofote. O desenho pendurado na frente de uma parede, com um holofote que anda em volta e joga a sombra comprida dele. forca =
// comprimento da sombra (0 = nada); giro = onde está a luz (a volta fecha: com a tecla ∞ ela roda sem parar); tamanho = do facho; parede =
// lisa, tijolo, madeira ou cortina; cor = da luz, ou duas luzes que se cruzam, uma de cada lado.

uniform float u_fx_forca, u_fx_giro, u_fx_tamanho, u_fx_parede, u_fx_cor;

float sorte1(vec2 i) { return abs(hash(i) * 2.0 - 1.0); }     // dobrado: o arredondamento da placa troca 0 por 1 no hash, e a casa vizinha sairia diferente
float liso(vec2 p) {
    vec2 i = floor(p), f = fract(p), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(sorte1(i), sorte1(i + vec2(1.0, 0.0)), u.x), mix(sorte1(i + vec2(0.0, 1.0)), sorte1(i + 1.0), u.x), u.y);
}

float forma(vec2 q) { if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) return 0.0; vec4 c = A(q); return smoothstep(0.12, 0.4, max(c.r, max(c.g, c.b)) * c.a); }
float REC = 0.0;
float solido(vec2 q) { if (REC < 0.5) return forma(q); if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) return 0.0; return A(q).a; }
vec3 muro(vec2 p, out vec2 n) {                              // a cor da parede e a inclinacao dela em cada ponto
    float m = floor(u_fx_parede * 3.999); n = vec2(0.0); vec3 o = vec3(0.62, 0.6, 0.58) * (0.85 + 0.2 * fbm(p * 5.0, 0.8));
    if (m > 0.5 && m < 1.5) {
        vec2 q = p * vec2(7.0, 15.0); float l = floor(q.y); q.x += mod(l, 2.0) * 0.5; vec2 i = floor(q), f = q - i - 0.5;
        vec2 b = smoothstep(vec2(0.5), vec2(0.5 - 0.035 * 1.2, 0.5 - 0.08 * 1.2), abs(f)); float k = b.x * b.y;
        n = -sign(f) * (1.0 - b) * 0.8 + (vec2(liso(p * 60.0), liso(p * 60.0 + 9.0)) - 0.5) * 0.5;
        o = mix(vec3(0.3, 0.28, 0.26), vec3(0.55, 0.2, 0.13) * (0.65 + 0.6 * hash(i)) * (0.8 + 0.4 * liso(p * 45.0)), k);
    } else if (m > 1.5 && m < 2.5) {
        float x = p.x * 6.0, i = floor(x), f = x - i; float v = liso(vec2(p.x * 45.0 + 3.0 * liso(vec2(p.y * 3.0, i)), p.y * 2.5 + i * 7.0));
        o = mix(vec3(0.28, 0.15, 0.07), vec3(0.58, 0.36, 0.18), v) * (0.7 + 0.4 * hash(vec2(i, 2.0))) * smoothstep(0.0, 0.03, min(f, 1.0 - f)); n.x = (v - 0.5) * 0.5;
    } else if (m > 2.5) { float x = p.x * 19.0 + 1.2 * liso(vec2(p.x * 4.0, p.y * 1.5)); o = vec3(0.62, 0.03, 0.05) * (0.55 + 0.45 * sin(x * 2.0)); n.x = cos(x * 2.0) * 0.8; }
    return o;
}
float sombra(vec2 p, vec2 L) {                               // segue o raio da parede ate' a luz: bateu no desenho, escuro
    float s = 0.0, j = hash(gl_FragCoord.xy + 3.0), K = u_fx_forca * 0.42;
    for (int i = 0; i < 24; i++) { float k = (float(i) + j) / 24.0; s = max(s, solido(desasp(p + (L - p) * k * K)) * (1.0 - 0.55 * k)); }
    return s;
}

void main() {
    vec2 st = uv(), p = asp(st), n;
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    REC = step(min(min(A(vec2(0.003, 0.01)).a, A(vec2(0.997, 0.01)).a), min(A(vec2(0.003, 0.99)).a, A(vec2(0.997, 0.99)).a)), 0.5);
    vec3 m = muro(p, n), luz = vec3(0.025);
    float cr = floor(u_fx_cor * 3.999), R = mix(0.25, 1.1, u_fx_tamanho);
    for (int i = 0; i < 2; i++) {
        if (i == 1 && cr < 2.5) break;
        float a = (u_fx_giro + float(i) * 0.5) * 6.2831853; vec2 L = vec2(sin(a) * 0.95, -cos(a) * 0.62);
        vec3 cor = cr < 0.5 ? vec3(1.0, 0.82, 0.55) : cr < 1.5 ? vec3(1.0) : cr < 2.5 ? vec3(1.0, 0.1, 0.06) : i == 0 ? vec3(1.0, 0.12, 0.25) : vec3(0.1, 0.5, 1.0);
        vec2 d = L - p; float f = smoothstep(R, R * 0.45, length(p - L * 0.28)) * (0.35 + 0.95 * exp(-length(d) * 0.9));
        luz += cor * f * (1.0 - 0.94 * sombra(p, L)) * clamp(0.85 + dot(n, normalize(d)) * 0.6, 0.1, 1.6) * 1.25;
    }
    float s = solido(st); vec3 o = m * luz;
    o = REC > 0.5 ? c.rgb * c.a + o * (1.0 - c.a) : mix(o, c.rgb, s);
    float f = smoothstep(0.0, 0.1, u_fx_forca), al = mix(c.a, 1.0, f);
    gl_FragColor = vec4(mix(c.rgb * c.a, clamp(o, 0.0, 1.0), f) / max(al, 1e-4), al);
}
