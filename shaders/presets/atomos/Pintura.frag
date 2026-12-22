// fx: tamanho=0.75
// cat: textura
// mod: tamanho=respira
// ATOMOS · Pintura. A imagem vira tinta: some o detalhe fino, ficam manchas chapadas de borda viva, como pincel. tamanho = do
// pincel: de nada (0) a largo (1).

uniform float u_fx_tamanho;

void main() {
    vec2 st = uv();
    vec4 o = A(st);
    float r = u_fx_tamanho * u_fx_tamanho * 0.036;           // raio em fracao da ALTURA
    if (r * u_resolution.y < 0.5) { gl_FragColor = o; return; }
    vec4 c0 = Am(st), soma = vec4(0.0);
    float t = 0.0;
    for (int i = 0; i < 8; i++) {                            // 8 fatias em volta (Kuwahara): a mais LISA manda, entao a borda nao borra
        vec4 m = c0, q = c0 * c0;
        for (int j = 0; j < 6; j++) {
            float a = (float(i) + (j == 1 || j == 3 ? -0.28 : j == 2 || j == 5 ? 0.28 : 0.0)) * 0.7853982;
            float d = j == 0 ? 0.3 : j < 3 ? 0.55 : j == 4 ? 0.8 : 1.0;
            vec4 s = Am(st + vec2(cos(a) / aspecto(), sin(a)) * r * d);
            m += s; q += s * s;
        }
        m /= 7.0;
        vec4 v = max(q / 7.0 - m * m, 0.0);
        float w = 1.0 / (1e-7 + pow(dot(v, vec4(1.0)) * 60.0, 4.0));
        soma += m * w; t += w;
    }
    soma /= t;
    gl_FragColor = vec4(soma.rgb / max(soma.a, 1e-4), soma.a);
}
