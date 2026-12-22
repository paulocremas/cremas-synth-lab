// fx: forca=0.6, quantos=0.5, giro=0, cor=0.125, desenho=0.25
// opcoes: cor=da imagem|brasa|branco|fria; desenho=por cima|some
// cat: forma
// volta: giro
// estado: canais=4, passos=1, fases=10, escala=0.35
// mod: giro=respira
// ATOMOS · Limalha. O desenho é um ímã, e milhares de agulhas apontam pra ele. forca = até onde ele puxa (0 = nada, 1 = a tela toda);
// quantos = de agulhas grandes (0) a miúdas (1); giro = elas viram todas juntas, de apontar pra apontar até correr em volta (a volta fecha:
// com a tecla ∞ giram sem parar); cor = a da beirada, brasa, branco ou fria; desenho = por cima ou só as agulhas.

uniform float u_fx_forca, u_fx_quantos, u_fx_giro, u_fx_cor, u_fx_desenho;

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
    vec2 d = px() * exp2(9.0 - u_fase);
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
    float N = mix(16.0, 62.0, u_fx_quantos), m = floor(u_fx_cor * 3.999), t0 = mix(0.25, 0.5, REC), R = u_fx_forca * u_fx_forca * 1.3 + 1e-4, T = u_bar * 6.2831853;
    vec2 p = asp(st) * N, g = floor(p); mat2 vira = rot(u_fx_giro * 6.2831853);
    vec4 o = vec4(0.0);
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 i = g + vec2(float(x), float(y)), b = i + 0.5 + (vec2(hash(i), hash(i + 50.0)) - 0.5) * 0.55, s = clamp(desasp(b / N), 0.0, 1.0);
        vec4 e = E(s);
        if (e.z < 0.01) continue;
        float f = smoothstep(R, R * 0.35, e.w) * step(forma(s), t0);
        if (f <= 0.01) continue;
        vec2 v = e.xy * ap, u = v / max(length(v), 1e-5);
        u = vira * rot((liso(b * 0.35 + vec2(cos(T), sin(T)) * 0.6) - 0.5) * 1.1 * (1.2 - f)) * u;   // longe, o ima puxa menos e elas tremem
        vec2 q = p - b; float c = mix(0.35, 0.98, f), a = dot(q, u), h = abs(dot(q, vec2(-u.y, u.x))), w = N / u_resolution.y;
        float k = clamp(a / c, -1.0, 1.0), l = mix(0.13, 0.02, k * 0.5 + 0.5);   // grossa atras, fina na ponta que aponta
        float z = smoothstep(l + w, l - w * 0.3, h) * smoothstep(c + w, c - w, abs(a));
        if (z <= 0.0) continue;
        vec3 cor = vec3(1.0);
        if (m < 0.5) { vec4 im = A(clamp(s + e.xy + v / max(length(v), 1e-5) / ap * 0.012, 0.0, 1.0)); cor = im.rgb / max(max(im.r, max(im.g, im.b)), 0.2); }
        else if (m < 1.5) cor = mix(vec3(0.85, 0.02, 0.0), vec3(1.0, 0.85, 0.15), f * f);
        else if (m > 2.5) cor = mix(vec3(0.15, 0.2, 0.95), vec3(0.5, 1.0, 0.95), f * f);
        cor *= mix(0.45, 1.0, f) * (0.75 + 0.25 * u.y);
        o = max(o, vec4(cor * z, z));
    }
    vec4 c = A(st);
    float des = REC > 0.5 ? c.a : smoothstep(t0 - 0.1, t0 + 0.15, forma(st)), some = floor(u_fx_desenho * 1.999);
    o *= 1.0 - des;
    if (some > 0.5) { o.rgb += 0.0; o.a = max(o.a, max(des, step(0.98, c.a))); }
    gl_FragColor = vec4(o.rgb / max(o.a, 1e-4), o.a);
}
