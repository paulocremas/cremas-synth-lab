// fx: forca=1, rastro=0.45, limiar=0.2, cor=0
// opcoes: cor=arco-íris|fogo|gelo
// cat: tempo
// estado: canais=4, passos=1, escala=0.6667
// mod: forca=grave
// ATOMOS · Vulto. Quem se mexe deixa um rastro colorido, que muda de cor até sumir; o que está parado não muda. Feito pra câmera e vídeo.
// forca = quanto do rastro aparece (0 = nada); rastro = quanto dura, de um piscar (0) a 4 segundos (1); limiar = o movimento mínimo
// (suba se a imagem chia); cor = arco-íris, fogo ou gelo. limpar = apaga o rastro.

uniform float u_fx_forca, u_fx_rastro, u_fx_limiar, u_fx_cor;

void main() {
    vec2 st = uv();
    vec4 c = A(st), e = E(st);                               // x = o calor do rastro (1 = agora), y = o brilho de antes + 1 (0 = ainda nao viu)
    if (u_vista < 0.5) {
        vec2 d = vec2(1.0 / aspecto(), 1.0) / 360.0;         // um pouco borrado: o chiado da camera nao e' movimento
        vec3 s = c.rgb * c.a * 0.4;
        for (int i = 0; i < 4; i++) { float a = float(i) * 1.5707963; vec4 v = A(clamp(st + vec2(cos(a), sin(a)) * d, 0.0, 1.0)); s += v.rgb * v.a * 0.15; }
        vec3 g = vec3(0.0);                                  // a luz em volta sai da conta: refletor que pisca nao e' gente andando
        for (int i = 0; i < 8; i++) { float a = float(i) * 0.7853982; vec4 v = A(clamp(st + vec2(cos(a), sin(a)) * d * (i / 2 * 2 == i ? 36.0 : 20.0), 0.0, 1.0)); g += v.rgb * v.a * 0.125; }
        float l = dot(s - g * 0.85, vec3(0.4, 0.4, 0.2)) * 0.5 + 0.5, t = mix(0.01, 0.2, u_fx_limiar * u_fx_limiar);
        float m = e.y < 0.5 ? 0.0 : smoothstep(t, t * 2.0 + 0.015, abs(l - (e.y - 1.0)));
        float h = max(e.x - u_dt / mix(0.1, 4.0, u_fx_rastro * u_fx_rastro), 0.0);
        gl_FragColor = vec4(max(h, m), l + 1.0, 0.0, 1.0);
        return;
    }
    float h = clamp(e.x, 0.0, 1.0), m = floor(u_fx_cor * 2.999);
    vec3 cor = m < 0.5 ? clamp(abs(fract((1.0 - h) * 0.85 + vec3(0.0, 0.667, 0.333)) * 6.0 - 3.0) - 1.0, 0.0, 1.0)
             : m < 1.5 ? clamp(vec3(h * 2.6, h * 2.2 - 0.6, h * 2.6 - 1.7), 0.0, 1.0)
             : clamp(vec3(h * 2.6 - 1.6, h * 2.2 - 0.5, h * 1.8 + 0.1), 0.0, 1.0);
    float a = smoothstep(0.0, 0.35, h) * u_fx_forca * 0.9;
    float l = max(c.r, max(c.g, c.b)) * c.a;
    vec3 o = mix(c.rgb, cor * (0.65 + 0.5 * l), a);          // o rastro guarda a sombra de quem esta' atras dele
    gl_FragColor = vec4(o, c.a + (1.0 - c.a) * a);
}
