// fx: forca=0.45, quantos=0.5, espessura=0.35, cor=0.125, dentro=0.17, fundo=0.25
// opcoes: cor=giz branco|da imagem|três canetas|brasa; dentro=vazio|riscado|cheio; fundo=preto|imagem
// cat: forma
// estado: canais=4, passos=1, fases=8, escala=0.4
// mod: forca=pulsa
// ATOMOS · Rabisco. O contorno do desenho refeito à mão, várias vezes por cima, e redesenhado 4 vezes por batida. forca = capricho (0) ou mão
// solta (1); quantos = de 1 a 8 voltas de caneta; espessura = do traço; cor = giz branco, a da imagem, três canetas ou brasa; dentro =
// vazio, riscado na diagonal ou cheio.

uniform float u_fx_forca, u_fx_quantos, u_fx_espessura, u_fx_cor, u_fx_dentro, u_fx_fundo;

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
float plano(vec2 p) {
    vec2 q = clamp(desasp(p), 0.0, 1.0); vec4 e = E(q);
    return (e.z > 0.01 ? e.w : 1.0) * mix(1.0, -1.0, smoothstep(-0.2, 0.2, forma(q) - mix(0.25, 0.5, REC)));
}

void main() {
    recorte();
    if (u_vista < 0.5) { distancia(); return; }
    vec2 st = uv(), p = asp(st);
    float n = 1.0 + floor(7.0 * u_fx_quantos + 0.5), quadro = floor(u_bar * 15.999), m = floor(u_fx_cor * 3.999), dn = floor(u_fx_dentro * 2.999);
    float w = 1.0 / u_resolution.y, r = mix(0.0008, 0.0075, u_fx_espessura * u_fx_espessura), f = u_fx_forca;
    vec4 im = A(clamp(st + E(st).xy * 1.0, 0.0, 1.0)), c = A(st);
    vec3 ci = c.rgb * c.a; float li = max(ci.r, max(ci.g, ci.b));
    for (int i = 0; i < 6; i++) { float a = float(i) * 1.0471976; vec3 z = Am(clamp(st + E(st).xy + vec2(cos(a), sin(a)) * 0.011, 0.0, 1.0)).rgb; float l = max(z.r, max(z.g, z.b)); if (l > li) { li = l; ci = z; } }
    ci /= max(li, 0.25);
    vec4 o = vec4(0.0);
    for (int i = 0; i < 8; i++) {
        if (float(i) >= n) break;
        float k = float(i), s = quadro + k * 13.0;           // cada volta de caneta erra de um jeito, e erra de novo a cada redesenho
        vec2 t = vec2(liso(p * 3.2 + s * 1.7), liso(p * 3.2 + s * 2.3 + 50.0)) - 0.5, u = vec2(liso(p * 11.0 + s * 3.1), liso(p * 11.0 + s * 4.7 + 9.0)) - 0.5;
        float d = plano(p + t * 0.11 * f + u * 0.03 * (f * 0.8 + 0.1));
        float g = r * (0.6 + 0.8 * liso(p * 6.0 + s)), x = smoothstep(g + w, g - w * 0.5, abs(d)) * (0.65 + 0.35 * liso(p * 260.0 + s));   // o grao do papel
        vec3 cor = vec3(1.0);
        if (m > 2.5) cor = mix(vec3(0.95, 0.05, 0.02), vec3(1.0, 0.85, 0.15), k / max(n - 1.0, 1.0));
        else if (m > 1.5) { float h = mod(k, 3.0); cor = h < 1.0 ? vec3(1.0, 0.15, 0.25) : h < 2.0 ? vec3(0.1, 0.75, 1.0) : vec3(1.0, 0.85, 0.1); }
        else if (m > 0.5) cor = ci;
        o = max(o, vec4(cor * x, x));
    }
    if (dn > 0.5) {
        vec2 t = vec2(liso(p * 4.0 + quadro * 1.9), liso(p * 4.0 + quadro * 2.9 + 5.0)) - 0.5;
        float d = plano(p + t * 0.05 * f), a = (p.x + p.y * 0.8 + t.x * 0.04 * (0.3 + f)) * 42.0;
        float x = dn < 1.5 ? smoothstep(0.5, 0.2, abs(fract(a) - 0.5) / clamp(r * 42.0 * 2.2, 0.12, 0.5)) * smoothstep(0.004, -0.004, d) * 0.8 : smoothstep(w, -w, d) * 0.9;
        vec3 cor = m > 0.5 && m < 1.5 ? (dn > 1.5 ? c.rgb : ci) : m > 2.5 ? vec3(0.8, 0.08, 0.0) : m > 1.5 ? vec3(0.1, 0.12, 0.35) : vec3(dn > 1.5 ? 0.22 : 0.85);
        o = vec4(mix(cor * x, o.rgb, o.a), max(o.a, x));
    }
    if (floor(u_fx_fundo * 1.999) < 0.5) gl_FragColor = vec4(min(o.rgb, 1.0), 1.0);
    else gl_FragColor = vec4(min(o.rgb / max(o.a, 1e-4), 1.0), o.a);
}
