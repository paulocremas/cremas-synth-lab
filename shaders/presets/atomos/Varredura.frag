// fx: forca=1, velocidade=0.45, sentido=0.125, linha=0
// opcoes: sentido=direita|cima|esquerda|baixo; linha=acesa|sem
// cat: tempo
// anda: velocidade, sentido
// estado: canais=4, passos=1, escala=0.6667
// ATOMOS · Varredura. Uma linha atravessa a tela e congela a imagem por onde passa, como máquina de xerox: quem se mexe sai torto,
// esticado ou repetido. Feito pra câmera e vídeo (numa imagem parada nada muda). forca = quanto da congelada aparece (0 = ao vivo);
// velocidade = rapidez da linha; sentido = pra onde ela vai; linha = acesa ou sem. limpar = volta ao vivo até a linha passar.

uniform float u_fx_forca, u_fx_sentido, u_fx_linha;

void main() {
    vec2 st = uv();
    float s = floor(u_fx_sentido * 3.999);                   // o angulo do meio de cada escolha e' uma diagonal: um eixo serve a cada uma
    float b = s < 0.5 ? u_anda.x - st.x : s < 1.5 ? st.y - u_anda.y : s < 2.5 ? st.x - u_anda.x : u_anda.y - st.y;
    b = fract(b);                                            // ha' quanto a linha passou por aqui (0 = agora)
    vec4 e = E(st), c = A(st);
    if (u_vista < 0.5) {                                     // alfa + 1: 0 = a linha ainda nao passou
        gl_FragColor = b < 0.07 || b > 0.998 ? vec4(c.rgb, c.a + 1.0) : e;
        return;
    }
    vec2 d = vec2(1.0 / aspecto(), 1.0) / 720.0;             // vizinho ainda sem imagem = a beirada da 1a passada: ao vivo, senao fura
    float n = min(e.a, min(min(E(st + vec2(d.x, 0.0)).a, E(st - vec2(d.x, 0.0)).a), min(E(st + vec2(0.0, d.y)).a, E(st - vec2(0.0, d.y)).a)));
    vec4 o = n < 0.99 ? c : vec4(e.rgb, min(e.a - 1.0, 1.0));
    o = mix(c, o, u_fx_forca);
    if (floor(u_fx_linha * 1.999) < 0.5) o.rgb += exp(-b * 220.0) * 0.8 * u_fx_forca * o.a;
    gl_FragColor = o;
}
