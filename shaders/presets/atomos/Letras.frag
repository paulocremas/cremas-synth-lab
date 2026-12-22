// fx: tamanho=0.45, modo=0
// opcoes: modo=sinais|letras
// cat: textura
// mod: tamanho=pulsa
// ATOMOS · Letras. A imagem escrita em letrinhas, como tela de computador antigo. tamanho = de nada (0) a letras grandes (1); modo =
// sinais (o claro vira @ e #, o escuro vira ponto e vazio) ou letras (sorteadas, e vão trocando sozinhas).

uniform float u_fx_tamanho, u_fx_modo;

// cada desenho = 5 x 5 pontos em dois numeros (3 linhas + 2), um bit por ponto
vec2 sinal(float i) {
    if (i < 0.5) return vec2(0.0, 0.0);   // (vazio)
    if (i < 1.5) return vec2(0.0, 128.0);   // .
    if (i < 2.5) return vec2(128.0, 4.0);   // :
    if (i < 3.5) return vec2(14336.0, 0.0);   // -
    if (i < 4.5) return vec2(14464.0, 4.0);   // +
    if (i < 5.5) return vec2(448.0, 14.0);   // =
    if (i < 6.5) return vec2(10688.0, 14.0);   // o
    if (i < 7.5) return vec2(4433.0, 554.0);   // x
    if (i < 8.5) return vec2(4467.0, 826.0);   // %
    if (i < 9.5) return vec2(11242.0, 351.0);   // #
    return vec2(22446.0, 973.0);   // @
}
vec2 letra(float i) {
    if (i < 0.5) return vec2(32302.0, 561.0);   // A
    if (i < 1.5) return vec2(15423.0, 993.0);   // E
    if (i < 2.5) return vec2(15423.0, 33.0);   // F
    if (i < 3.5) return vec2(32305.0, 561.0);   // H
    if (i < 4.5) return vec2(7473.0, 553.0);   // K
    if (i < 5.5) return vec2(22129.0, 569.0);   // N
    if (i < 6.5) return vec2(15919.0, 33.0);   // P
    if (i < 7.5) return vec2(15919.0, 553.0);   // R
    if (i < 8.5) return vec2(14398.0, 496.0);   // S
    if (i < 9.5) return vec2(4255.0, 132.0);   // T
    if (i < 10.5) return vec2(4383.0, 994.0);   // Z
    if (i < 11.5) return vec2(14863.0, 496.0);   // 3
    if (i < 12.5) return vec2(8735.0, 132.0);   // 7
    if (i < 13.5) return vec2(22523.0, 693.0);   // M
    if (i < 14.5) return vec2(4433.0, 132.0);   // Y
    return vec2(4433.0, 554.0);   // x
}

float ponto(vec2 g, vec2 c) {                                // o ponto (coluna, linha) do desenho esta' aceso?
    if (min(c.x, c.y) < 0.0 || max(c.x, c.y) > 4.0) return 0.0;
    float b = c.x + 5.0 * (c.y < 2.5 ? c.y : c.y - 3.0);
    return mod(floor((c.y < 2.5 ? g.x : g.y) / floor(exp2(b) + 0.5)), 2.0);
}

void main() {
    vec2 st = uv();
    vec4 o = A(st);
    float b = u_fx_tamanho * u_fx_tamanho * 0.14;            // altura da letra em fracao da ALTURA
    if (b * u_resolution.y < 4.0) { gl_FragColor = o; return; }
    vec2 q = vec2(b * 6.0 / 7.0, b), p = asp(st) / q, c = floor(p);
    vec4 s = vec4(0.0);
    for (int i = 0; i < 4; i++)                              // a cor da casa = a media de 4 pontos dela
        s += Am(clamp(desasp((c + vec2(i == 0 || i == 2 ? 0.25 : 0.75, i < 2 ? 0.25 : 0.75)) * q), 0.0, 1.0)) * 0.25;
    vec3 k = s.rgb / max(s.a, 1e-4);
    float m = max(k.r, max(k.g, k.b)), l = sqrt(luma(k)), h = hash(c);
    bool sorte = floor(u_fx_modo * 1.999) > 0.5;
    vec2 g = sorte ? letra(floor(hash(c + floor(mod(u_time, 900.0) * 1.5 + h * 8.0) * 3.1) * 16.0)) : sinal(floor(min(l, 0.999) * 11.0));
    float t = 0.0;
    vec2 w = px() * vec2(aspecto(), 1.0) / q;
    for (int i = 0; i < 4; i++)                              // 4 leituras do desenho por pixel: letra pequena nao serrilha
        t += ponto(g, floor((p - c + w * vec2(i == 0 || i == 2 ? -0.25 : 0.25, i < 2 ? -0.25 : 0.25)) * vec2(6.0, 7.0) - vec2(0.5, 1.0))) * 0.25;
    vec3 tinta = k / max(m, 1e-3) * (sorte ? min(1.0, l * 1.3) : mix(0.6, 1.0, l));   // a letra leva a cor da casa, mais viva
    gl_FragColor = vec4(mix(k * 0.3, tinta, t), o.a);        // e um fundo fraco dela: so' as letras, a imagem ficava escura
}
