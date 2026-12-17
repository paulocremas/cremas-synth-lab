// fx: quantos=0.2, angulo=0, velocidade=0
// cat: geometria
// anda: velocidade, angulo
// ATOMOS · Multiplicar. Repete a imagem inteira numa grade em ordem, e a grade anda sem fim. quantos = de 1 (0) a 12 cópias
// por lado; angulo = pra onde elas andam (0 = direita, 0.25 = pra cima, e dá a volta); velocidade = 0 parado, 1 = uma tela
// por segundo. Mudar o ângulo ou a velocidade não dá salto: elas seguem de onde estão. Desligar e ligar volta ao começo.

uniform float u_fx_quantos;

void main() {
    vec2 st = uv() - u_anda;
    float n = floor(1.0 + u_fx_quantos * 11.0);
    if (n < 1.5) { gl_FragColor = A(fract(st)); return; }
    vec4 s = vec4(0.0);                        // cada cópia é a imagem encolhida n vezes: média de 16 pontos no pixel, senão cintila andando
    for (int i = 0; i < 16; i++) {
        vec2 q = vec2(mod(float(i), 4.0), floor(float(i) / 4.0)) / 4.0 - 0.375;
        s += Am(fract((st + q * px()) * n));
    }
    gl_FragColor = vec4(s.rgb / max(s.a, 1e-4), s.a / 16.0);
}
