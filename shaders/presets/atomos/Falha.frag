// fx: forca=0.5, tamanho=0.5
// cat: distorcao
// mod: forca=pulsa
// ATOMOS · Falha. Sinal com defeito: faixas da imagem pulam pro lado, pedaços aparecem no lugar errado e as cores descolam. forca =
// quantas faixas falham e quão longe pulam (0 = nada); tamanho = de faixas finas (0) a blocos grandes (1).

uniform float u_fx_forca, u_fx_tamanho;

void main() {
    vec2 st = uv();
    if (u_fx_forca <= 0.0) { gl_FragColor = A(st); return; }
    float t = floor(mod(u_time, 600.0) * 10.0), n = mix(48.0, 6.0, u_fx_tamanho), f = u_fx_forca;   // 10 sorteios por segundo
    float y = st.y + 0.03 * hash(vec2(t, 1.7));
    float a = floor(y * n), b = floor(y * n * 0.31 + 7.0);   // faixa fina e faixa larga, sorteadas a' parte
    float pa = step(1.0 - f * 0.65, hash(vec2(a, t))), pb = step(1.0 - f * 0.45, hash(vec2(b, t + 31.0)));
    vec2 d = vec2((hash(vec2(a + 3.0, t)) - 0.5) * pa * 0.35 + (hash(vec2(b + 5.0, t)) - 0.5) * pb * 0.6, 0.0) * f;
    vec2 bl = floor(vec2(st.x * aspecto() * n * 0.25, y * n * 0.5));
    if (hash(bl + t * 1.37) > 1.0 - f * f * 0.22) d += (vec2(hash(bl + t), hash(bl + t + 9.0)) - 0.5) * 0.7;   // um pedaco de outro lugar
    float s = (pa * 0.5 + pb) * f * 0.025 + f * 0.003;       // as cores descolam mais onde pulou
    vec2 q = fract(st + d);
    vec4 g = A(q), r = A(fract(q + vec2(s, 0.0))), z = A(fract(q - vec2(s, 0.0)));
    float al = max(g.a, max(r.a, z.a));
    gl_FragColor = vec4(vec3(r.r * r.a, g.g * g.a, z.b * z.a) / max(al, 1e-4), al);
}
