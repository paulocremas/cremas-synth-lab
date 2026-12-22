// fx: forca=0.5, tamanho=0.5, velocidade=0.4, sentido=0.25, cor=0.17
// opcoes: sentido=sobe|desce; cor=da imagem|lava|slime
// cat: distorcao
// anda: velocidade, sentido
// estado: canais=4, passos=1, fases=8, escala=0.4
// mod: forca=grave
// ATOMOS · Lava. O desenho amolece e solta bolhas que grudam nele, se esticam e se soltam, como luminária de lava. forca = quanto amoleceu
// (0 = nada); tamanho = das bolhas; velocidade e sentido = como elas sobem ou descem; cor = a do desenho, lava ou slime, com brilho de molhado.

uniform float u_fx_forca, u_fx_tamanho, u_fx_sentido, u_fx_cor;

float sorte1(vec2 i) { return abs(hash(i) * 2.0 - 1.0); }     // dobrado: o arredondamento da placa troca 0 por 1 no hash, e a casa vizinha sairia diferente
float liso(vec2 p) {
    vec2 i = floor(p), f = fract(p), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(sorte1(i), sorte1(i + vec2(1.0, 0.0)), u.x), mix(sorte1(i + vec2(0.0, 1.0)), sorte1(i + 1.0), u.x), u.y);
}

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
vec2 caminho(vec2 st) {                                      // ate' a beirada; onde dois vizinhos apontam pra lados diferentes, o de um so'
    vec2 g = vec2(floor(432.0 * aspecto() + 0.5), 432.0), a = E(st).xy, b = E((floor(st * g) + 0.5) / g).xy;
    return length((a - b) * vec2(aspecto(), 1.0)) > 0.006 ? b : a;
}
float junta(float a, float b, float k) { float h = max(k - abs(a - b), 0.0) / k; return min(a, b) - h * h * k * 0.25; }

float campo(vec2 st, float R0) {                             // a distancia ate' a massa: desenho + bolhas, coladas
    vec2 p = asp(st); float f = u_fx_forca, T = u_anda.y * 6.2831853;
    vec4 e = E(clamp(st, 0.0, 1.0));
    float d = (e.z > 0.01 ? e.w : 1.0) * mix(1.0, -1.0, smoothstep(-0.2, 0.2, forma(st) - mix(0.25, 0.5, REC))), g = mix(0.02, 0.11, f);
    d += (liso(p * 7.0 + vec2(cos(T * 2.0), sin(T * 2.0)) * 1.3) - 0.5) * 0.05 * f;   // a beirada ferve
    for (int i = 0; i < 13; i++) {
        float h = float(i), a = hash(vec2(h, 1.0)), v = 1.0 + floor(hash(vec2(h, 2.0)) * 2.0);
        vec2 b = vec2((a - 0.5) * aspecto() * 0.86 + sin(T * (1.0 + floor(a * 3.0)) + h) * 0.05, fract(hash(vec2(h, 3.0)) + u_anda.y * v) * 1.5 - 0.75);
        float r = R0 * (0.35 + 0.75 * hash(vec2(h, 4.0))) * smoothstep(0.0, 0.25, f);
        vec2 q = p - b; q.y *= 0.85 + 0.15 * sin(T * 5.0 + h * 3.0);
        q.x *= 1.0 + (1.0 - 2.0 * floor(u_fx_sentido * 1.999)) * clamp(q.y * 3.0, -0.4, 0.4);   // a cauda fica pra tras
        d = junta(d, length(q) - r, g);
    }
    return d;
}

void main() {
    recorte();
    if (u_vista < 0.5) { distancia(); return; }
    vec2 st = uv(), ap = vec2(aspecto(), 1.0);
    vec4 c = A(st), e = E(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float R0 = mix(0.02, 0.13, u_fx_tamanho), d = campo(st, R0), w = 0.8 / u_resolution.y, m = floor(u_fx_cor * 2.999);
    float k = smoothstep(w, -w, d), t0 = mix(0.25, 0.5, REC);
    vec2 h = vec2(0.004, 0.0), v = caminho(st);
    vec2 n = vec2(campo(st + h / ap, R0) - d, campo(st + h.yx, R0) - d) / h.x;
    vec4 s = c;
    if (REC > 0.5 ? c.a < 0.95 : forma(st) < t0 + 0.2 || e.w < 0.004) {                              // a cor da bolha = a mais viva logo depois da beirada mais perto
        float x = max(s.r, max(s.g, s.b)) * s.a; vec2 u = v / max(length(v * ap), 1e-6);
        if (e.w < 0.005) { vec2 j = vec2(0.009, 0.0); u = vec2(forma(st + j / ap) - forma(st - j / ap), forma(st + j.yx) - forma(st - j.yx)); u /= max(length(u), 1e-5) * ap; }
        for (int i = 1; i < 7; i++) { vec4 z = A(clamp(st + v + u * 0.006 * float(i), 0.0, 1.0)); float y = max(z.r, max(z.g, z.b)) * z.a; if (y > x) { x = y; s = z; } }
    }
    float b = smoothstep(-0.05, 0.0, d);                     // arredonda perto da beirada
    vec3 N = normalize(vec3(n * b, 1.0 - b * 0.75));
    float luz = 0.5 + 0.5 * dot(N, normalize(vec3(-0.4, -0.8, 0.5))), br = pow(clamp(dot(N, normalize(vec3(-0.35, -0.6, 0.75))), 0.0, 1.0), 40.0);
    vec3 o = s.rgb * mix(1.0, 0.45 + 0.75 * luz, 0.55) + br * 0.55;
    if (m > 0.5 && m < 1.5) o = mix(vec3(0.75, 0.0, 0.05), vec3(1.0, 0.72, 0.05), smoothstep(0.15, 0.95, luz * 0.6 + st.y * 0.5)) + br * 0.6;
    if (m > 1.5) o = mix(vec3(0.02, 0.3, 0.04), vec3(0.6, 1.0, 0.1), luz) + br * 0.9;
    float al = max(k, step(0.98, c.a)), z = smoothstep(0.0, 0.06, u_fx_forca);
    vec3 r = clamp(o, 0.0, 1.0) * k; r += (1.0 - k) * step(0.98, c.a) * c.rgb * (1.0 - smoothstep(0.12, 0.3, forma(st)) * (1.0 - REC));
    r = mix(c.rgb * c.a, r, z); al = mix(c.a, al, z);
    gl_FragColor = vec4(r / max(al, 1e-4), al);
}
