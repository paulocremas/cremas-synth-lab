// fx: forca=0.55, quantos=0.55, angulo=0.7, fio=0.17, cor=0.17
// opcoes: fio=liso|crespo|arame; cor=da imagem|listrado|neon
// cat: textura
// volta: angulo
// mod: angulo=respira
// ATOMOS · Pelúcia. O desenho cria pelo, que balança e pode ser penteado. forca = comprimento (0 = nada); quantos = de tufos grossos (0) a
// pelo fino (1); angulo = pra que lado está penteado (a volta fecha: a tecla ∞ penteia em roda); fio = liso, crespo ou arame
// espetado pra fora do centro; cor = a da imagem, manchas de onça ou ponta neon.

uniform float u_fx_forca, u_fx_quantos, u_fx_angulo, u_fx_fio, u_fx_cor;

float sorte1(vec2 i) { return abs(hash(i) * 2.0 - 1.0); }     // dobrado: o arredondamento da placa troca 0 por 1 no hash, e a casa vizinha sairia diferente
float liso(vec2 p) {
    vec2 i = floor(p), f = fract(p), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(sorte1(i), sorte1(i + vec2(1.0, 0.0)), u.x), mix(sorte1(i + vec2(0.0, 1.0)), sorte1(i + 1.0), u.x), u.y);
}

float forma(vec4 c) { return max(c.r, max(c.g, c.b)) * c.a; }

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float a = u_fx_angulo * 6.2831853, L = u_fx_forca * 0.13, N = mix(38.0, 130.0, u_fx_quantos), m = floor(u_fx_fio * 2.999), cr = floor(u_fx_cor * 2.999), T = mod(u_time, 3600.0);
    vec2 v = vec2(cos(a), -sin(a));
    if (m > 1.5) v = normalize(p + 1e-4);
    v += (vec2(liso(p * 3.0 + T * 0.5), liso(p * 3.0 + 40.0 - T * 0.4)) - 0.5) * 0.9;   // o vento passa
    vec4 o = vec4(0.0); float pulo = hash(gl_FragCoord.xy);   // sem isto a ponta do fio sai em bolinhas
    for (int i = 0; i < 36; i++) {                           // cascas, da ponta do pelo ate' a raiz: a primeira que bate, manda
        float h = 1.0 - (float(i) + pulo) / 36.0;
        vec2 q = p - v * L * h * h;
        if (m > 0.5 && m < 1.5) { float k = h * 9.0 + liso(p * 14.0) * 6.0; q += vec2(sin(k), cos(k)) * 0.012 * h; }
        vec2 g = floor(q * N), f = q * N - g - 0.5;
        float r = hash(g + 9.0);
        if (r < h * 0.95) continue;                          // cada fio tem a altura dele
        vec2 j = (vec2(hash(g + 3.0), hash(g + 5.0)) - 0.5) * 0.5;
        if (length(f - j) > 0.62 * (1.15 - h) + 0.08) continue;
        vec4 s = A(clamp(desasp((g + 0.5) / N), 0.0, 1.0));
        if (forma(s) < 0.2) continue;
        vec3 x = s.rgb;
        if (cr > 0.5 && cr < 1.5) { float o1 = liso(g / N * 22.0), o2 = liso(g / N * 22.0 + 60.0); x *= mix(1.0, 0.12, smoothstep(0.06, 0.02, abs(o1 - 0.5)) + smoothstep(0.7, 0.75, o2)); }
        if (cr > 1.5) x = mix(x * 0.5, mix(vec3(1.0, 0.05, 0.6), vec3(0.1, 0.9, 1.0), smoothstep(-0.5, 0.5, p.x + p.y)), h);
        o = vec4(x * (0.22 + 0.85 * h) * (0.75 + 0.4 * r), 1.0);
        break;
    }
    if (o.a < 0.5) { float l = smoothstep(0.12, 0.3, forma(c)); o = vec4(c.rgb * mix(1.0, 0.2, l), c.a); }
    gl_FragColor = mix(vec4(c.rgb, c.a), o, smoothstep(0.0, 0.05, u_fx_forca));
}
