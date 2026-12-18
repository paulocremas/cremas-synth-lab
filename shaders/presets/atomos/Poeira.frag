// fx: forca=0.45, tamanho=0.35, angulo=0.08, fundo=0
// opcoes: fundo=preto|transparente
// cat: geometria
// volta: angulo
// mod: forca=pulsa
// ATOMOS · Poeira. A imagem se desfaz em grãos que o vento leva, e se refaz quando a força volta a zero. forca = quanto desfez (0 =
// nada, 1 = sumiu); tamanho = dos grãos, de areia (0) a pedaços (1); angulo = pra onde o vento sopra (0 = direita, 0.25 = cima);
// fundo = o que fica no lugar: preto ou transparente. Começa pelo lado pra onde o vento vai.

uniform float u_fx_forca, u_fx_tamanho, u_fx_angulo, u_fx_fundo;

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 cru = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = cru; return; }
    float a = u_fx_angulo * 6.2831853, b = mix(0.005, 0.05, u_fx_tamanho * u_fx_tamanho), al = 0.0;
    vec2 v = vec2(cos(a), -sin(a));
    float borda = dot(p, v) / (0.5 * (abs(v.x) * aspecto() + abs(v.y)));   // -1 = de onde vem o vento, 1 = pra onde vai
    float f = clamp(u_fx_forca * 2.2 - 0.6 + 0.6 * borda - 0.5 * (noise(p * 5.0) - 0.5) * (1.0 - u_fx_forca), 0.0, 1.6);
    f *= smoothstep(0.0, 0.12, u_fx_forca);
    vec3 cor = vec3(0.0);
    vec2 tor = vec2(noise(p * 3.0 + 7.0), noise(p * 3.0 + 31.0)) - 0.5;
    for (int i = 0; i < 24; i++) {                           // cada grao e' de uma camada; cada camada voa uma distancia
        float k = (float(i) + 0.5) / 24.0, voo = f * f * k;
        vec2 q = p - (v * 0.55 + tor * 0.5 + (vec2(hash(vec2(k, 2.0)), hash(vec2(k, 5.0))) - 0.5) * 0.3) * voo;
        vec2 c = floor(q / b);
        if (floor(hash(c) * 24.0) != float(i)) continue;
        float r = 0.5 * (1.0 - smoothstep(0.15, 1.1, f * (0.45 + 0.75 * k)));   // voando, encolhe ate' sumir
        vec2 g = abs(q / b - c - 0.5);
        float w = 1.0 / (b * u_resolution.y), m = f <= 0.0 ? 1.0 : clamp((r - max(g.x, g.y)) / w + 0.5 + step(0.499, r), 0.0, 1.0);
        vec2 s = desasp(f <= 0.0 ? q : mix(q, (c + 0.5) * b, smoothstep(0.0, 0.2, f)));
        if (min(s.x, s.y) < 0.0 || max(s.x, s.y) > 1.0) continue;
        vec4 o = A(s);
        m *= o.a * (1.0 - al);
        cor += o.rgb * m; al += m;
    }
    if (floor(u_fx_fundo * 1.999) < 0.5) al = max(al, cru.a);
    gl_FragColor = vec4(cor / max(al, 1e-4), al);
}
