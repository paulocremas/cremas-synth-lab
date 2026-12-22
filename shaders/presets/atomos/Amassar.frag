// fx: forca=0.5, tamanho=0.5
// cat: distorcao
// mod: forca=pulsa
// ATOMOS · Amassar. A imagem impressa num papel que alguém amassou: vincos, faces tortas e a luz batendo em cada uma. forca = quanto
// amassou (0 = liso); tamanho = de muitos vincos miúdos (0) a poucas dobras grandes (1).

uniform float u_fx_forca, u_fx_tamanho;

void main() {
    vec2 st = uv(), p = asp(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = A(st); return; }
    float n = mix(5.0, 1.1, u_fx_tamanho), t = 0.0;
    vec2 q = p * n + (vec2(noise(p * n * 0.9 + 3.0), noise(p * n * 0.9 + 47.0)) - 0.5) * 0.5, g = vec2(0.0);
    for (int i = 0; i < 7; i++) {                            // 7 dobras em sanfona, cada uma num angulo: a soma tem faces planas e vincos
        float k = float(i), a = (k + hash(vec2(k, 1.0))) * 2.3999632, s = 1.0 + 0.33 * k, u = 1.0 / (1.0 + 0.25 * k);
        vec2 d = vec2(cos(a), sin(a));
        float x = fract(dot(q, d) * s * 0.5 + hash(vec2(k, 9.0)));
        float w = 0.5 * s * n / u_resolution.y + 0.004;      // o vinco tem 1 pixel de largura: nao serrilha
        float y = smoothstep(0.0, w, x) * (1.0 - smoothstep(0.5 - w, 0.5 + w, x)) + smoothstep(1.0 - w, 1.0, x);
        g += d * (y * 2.0 - 1.0) * u; t += u;
        q += d.yx * vec2(1.0, -1.0) * y * 0.08;              // a dobra de cima desencontra a de baixo
    }
    g /= t;
    vec4 o = A(abs(mod(desasp(p + g * u_fx_forca * 0.13 / n) + 1.0, 2.0) - 1.0));
    float l = dot(g, vec2(-0.6, -0.8)) * 1.7 * u_fx_forca;
    o.rgb = o.rgb * (1.0 + (l > 0.0 ? 0.55 : 0.9) * l) + max(l - 0.35, 0.0) * 0.25 * u_fx_forca;
    gl_FragColor = vec4(max(o.rgb, 0.0), o.a);
}
