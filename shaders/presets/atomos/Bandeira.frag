// fx: forca=0.35, tamanho=0.67, velocidade=0.6, angulo=0, presa=0.25, sombra=1
// opcoes: presa=em cima|no lado
// cat: distorcao
// anda: velocidade, angulo
// ATOMOS · Bandeira. A imagem vira um pano ao vento: uma onda larga passa por ela e cada ponto anda em círculo. É o balanço do
// Polar em desenrolar com pouca força e o giro andando, sem precisar girar nada. forca = quanto balança (0 = nada); tamanho = de 4
// ondas na tela (0) a meia (1); velocidade = rapidez (0 = parado); angulo = pra onde a onda vai (0 = direita, 0.25 = cima, 0.5 =
// esquerda); presa = em cima (faixa pendurada) ou no lado de onde vem o vento (mastro); sombra = luz nas dobras.

uniform float u_fx_forca, u_fx_tamanho, u_fx_angulo, u_fx_presa, u_fx_sombra;

void main() {
    vec2 st = uv();
    if (u_fx_forca <= 0.0) { gl_FragColor = A(st); return; }
    float ang = u_fx_angulo * 6.2831853, n = 4.0 * pow(0.125, u_fx_tamanho);   // ondas por largura de tela
    vec2 v = vec2(cos(ang), -sin(ang)), w = v * v;           // w = quanto a onda corre deitada e quanto em pé
    float e = st.y;                                          // 0 = preso, 1 = a ponta, que balança mais
    if (floor(u_fx_presa * 1.999) > 0.5) e = clamp(0.5 + dot(st - 0.5, v) / (abs(v.x) + abs(v.y)), 0.0, 1.0);
    float q = u_fx_forca * e;
    // o caminho dá a volta em 1: só entra multiplicado por inteiro, senão o pano pula a cada volta
    vec2 f = 6.2831853 * (vec2(st.x, st.y / aspecto()) * n - 2.0 * u_anda);
    vec2 d = -(vec2(cos(f.x), sin(f.x)) * w.x + vec2(sin(f.y), cos(f.y)) * w.y) * q * 0.15 / max(n, 1.0);
    vec2 r = st + vec2(d.x / aspecto(), d.y);
    vec4 o = A(abs(mod(r + 1.0, 2.0) - 1.0));                // passou da beirada = espelha
    float luz = dot(cos(f), w) * q * step(0.5, u_fx_sombra); // a dobra virada pra luz clareia, a outra escurece
    gl_FragColor = vec4(o.rgb * (1.0 + (luz > 0.0 ? 0.4 : 0.8) * luz), o.a);
}
