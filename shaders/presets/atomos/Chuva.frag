// fx: forca=0.6, tamanho=0.45, embaca=0.4
// cat: distorcao
// mod: forca=respira
// ATOMOS · Chuva. A imagem vista por uma janela molhada: gotas escorrem, deixam um caminho limpo e cada uma mostra a cena de cabeça pra
// baixo. forca = de seco (0) a temporal (1); tamanho = das gotas; embaca = quanto o vidro está embaçado entre elas.

uniform float u_fx_forca, u_fx_tamanho, u_fx_embaca;

// x = altura da agua, y = vidro limpo pela gota que passou
vec2 corre(vec2 p, float t, float s) {
    float col = floor(p.x), h = hash(vec2(col, s)), v = t * (0.1 + 0.12 * h);
    v += 0.12 * sin(v * 9.0 + h * 40.0) * 0.8;               // anda, para, anda
    float Y = p.y * 0.28 - v + h * 17.0, cel = floor(Y), f = fract(Y), h2 = hash(vec2(col + s * 7.0, mod(cel, 512.0)));
    if (h2 > 0.25 + 0.75 * u_fx_forca) return vec2(0.0);
    float cx = 0.5 + (hash(vec2(h2 * 91.0, col)) - 0.5) * 0.35 + 0.1 * sin(p.y * 1.7 + h2 * 20.0) + 0.04 * sin(p.y * 4.3 + h * 9.0);
    vec2 q = vec2(fract(p.x) - cx, (f - 0.82) / 0.28);
    float r = mix(0.13, 0.24, h2 * 3.0 - floor(h2 * 3.0)), c = length(vec2(q.x, q.y * (q.y < 0.0 ? 0.6 : 1.0))) / r;
    float gota = sqrt(max(1.0 - c * c, 0.0)), atras = step(f, 0.82) * smoothstep(0.0, 0.82, f);
    float via = smoothstep(r * 0.95 * sqrt(atras), r * 0.5 * atras, abs(q.x)) * atras;
    vec2 k = vec2(q.x, fract(p.y * 1.9 + h2 * 5.0) - 0.5) + (vec2(hash(vec2(floor(p.y * 1.9 + h2 * 5.0), col)), 0.5) - 0.5) * 0.16;   // pingos que ficam no caminho
    float rr = r * 0.5 * atras, pingo = sqrt(max(1.0 - dot(k * vec2(1.0, 0.53), k * vec2(1.0, 0.53)) / max(rr * rr, 1e-5), 0.0)) * rr / r * step(0.01, rr);
    return vec2(max(gota, pingo), max(via, step(0.01, gota)));
}
vec2 parada(vec2 p, float t, float s, float quanto) {
    vec2 i = floor(p); float h = hash(i + s), h2 = hash(i + s + 19.0), vida = fract(t * (0.05 + 0.08 * h2) + h * 7.0);
    vec2 q = fract(p) - 0.5 - (vec2(h, h2) - 0.5) * 0.5;
    float r = mix(0.08, 0.24, h2 * h2) * step(hash(i + s + 33.0), quanto) * smoothstep(0.0, 0.08, vida) * smoothstep(1.0, 0.6, vida);
    float g = r > 0.005 ? sqrt(max(1.0 - dot(q, q) / (r * r), 0.0)) * (0.4 + r) : 0.0;
    return vec2(g, step(0.01, g));
}
vec2 agua(vec2 p, float t) {
    float z = mix(16.0, 4.5, sqrt(u_fx_tamanho));
    vec2 a = corre(p * z, t * z * 0.11, 1.0), b = corre(p * z * 1.7 + 3.3, t * z * 0.15, 5.0), c = parada(p * z * 1.6, t, 2.0, u_fx_forca), d = parada(p * z * 3.6 + 7.0, t, 9.0, u_fx_forca * 0.9);
    return vec2(max(max(a.x, b.x * 0.65), max(c.x * 0.7, d.x * 0.35)), max(max(a.y, b.y), max(c.y, d.y)));
}

void main() {
    vec2 st = uv();
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float t = mod(u_time, 3600.0), entra = smoothstep(0.0, 0.1, u_fx_forca), e = 0.002;
    vec2 p = asp(st), h = agua(p, t);
    vec2 n = vec2(agua(p + vec2(e, 0.0), t).x - h.x, agua(p + vec2(0.0, e), t).x - h.x) / e;
    n *= 0.02 * mix(0.6, 1.6, u_fx_tamanho); n /= max(1.0, length(n) / 0.9);
    vec2 q = st + n * vec2(1.0 / aspecto(), 1.0) * 0.3 * entra;
    float bor = (1.0 - h.y) * u_fx_embaca * u_fx_embaca * 0.09 * entra;
    vec4 o = Am(clamp(q, 0.0, 1.0)); float w = 1.0;
    float gira = hash(gl_FragCoord.xy * 0.37) * 6.2831853;  // vidro embacado e' granulado: sem faixas no borrao
    if (bor > 0.0005) for (int i = 1; i < 16; i++) {
        float a = float(i) * 2.3999632 + gira;
        o += Am(clamp(q + vec2(cos(a), sin(a)) * vec2(1.0 / aspecto(), 1.0) * bor * sqrt(float(i) / 16.0), 0.0, 1.0)); w += 1.0;
    }
    o /= w;
    float nev = (1.0 - h.y) * u_fx_embaca * entra;
    float bri = pow(max(dot(normalize(vec3(-n, 0.45)), normalize(vec3(-0.45, -0.7, 0.55))), 0.0), 18.0) * step(0.02, h.x) * entra;
    float esc = 1.0 - 0.45 * smoothstep(0.35, 0.9, length(n)) * step(0.02, h.x) * entra;
    o.rgb = mix(o.rgb * esc, vec3(luma(o.rgb)) * 0.9 + 0.05 * o.a, nev * 0.35);
    o.rgb += bri * 0.55 * max(o.a, 0.14); o.a = max(o.a, bri * 0.5);
    gl_FragColor = vec4(clamp(o.rgb / max(o.a, 1e-4), 0.0, 1.0), o.a);
}
