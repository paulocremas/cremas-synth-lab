// fx: forca=0.5, quantos=0.4, espessura=0.3, fundo=0
// opcoes: fundo=preto|transparente
// cat: forma
// mod: forca=grave
// ATOMOS · Linhas. A imagem vira linhas deitadas que sobem onde ela é clara, como montanhas (o Rutt/Etra dos anos 70). forca =
// altura do relevo (0 = linhas retas); quantos = de poucas linhas (0) a muitas (1); espessura = fina (0) a grossa (1);
// fundo = preto ou transparente (as linhas por cima do que estiver embaixo). A linha leva a cor da imagem.

uniform float u_fx_forca, u_fx_quantos, u_fx_espessura, u_fx_fundo;

float alt(vec2 p) { vec4 c = A(p); return luma(c.rgb) * c.a; }

void main() {
    vec2 st = uv();
    float d = 1.0 / floor(mix(18.0, 90.0, u_fx_quantos));   // vao entre as linhas, em fracao da altura
    float h = u_fx_forca * 9.0 * d;                         // o pico sobe ate' 9 vaos: 11 linhas bastam pra achar quem passa aqui
    float g = d * mix(0.05, 0.3, u_fx_espessura), w = px().y, ex = 1.0 / 400.0;
    float base = floor(st.y / d) + 10.0;
    vec4 o = vec4(0.0);
    for (int i = 0; i < 11; i++) {                          // da linha da FRENTE (mais embaixo) pra de tras: a da frente tampa
        float y = (base - float(i) + 0.5) * d;
        if (y > 1.0 || y < 0.0) continue;
        vec2 q = vec2(st.x, y);
        float e = y - alt(q) * h - st.y;                    // > 0 = o pixel esta' acima da linha
        if (abs(e) < d * 1.5) {
            float s = (alt(q + vec2(ex, 0.0)) - alt(q - vec2(ex, 0.0))) * h / (2.0 * ex * aspecto());
            float z = abs(e) / sqrt(1.0 + s * s);           // ladeira: mesma grossura
            float a = clamp(min(z + 0.5 * w, g) - max(z - 0.5 * w, -g), 0.0, w) / w;   // quanto do pixel a linha cobre: fina nao cintila
            vec4 c = A(q);
            a *= c.a * (1.0 - o.a);
            o += vec4(c.rgb * a, a);
        }
        if (e < 0.0 && st.y < y || o.a > 0.99) break;       // dentro da montanha da frente: nada de tras aparece
    }
    if (floor(u_fx_fundo * 1.999) > 0.5) gl_FragColor = vec4(o.rgb / max(o.a, 1e-4), o.a);
    else gl_FragColor = vec4(o.rgb, 1.0);
}
