// fx: tamanho=0.6, fase=0
// cat: geometria
// mod: fase=anda
// ATOMOS · Infinito. A imagem dentro dela mesma, dentro dela mesma, sem fim. tamanho = a cópia de dentro (0 = nenhuma, 1 = quase
// do tamanho da de fora, um corredor); fase = entra na imagem: de 0 a 1 chega na cópia seguinte e fecha igual, então um
// movimento que anda faz a viagem sem fim.

uniform float u_fx_tamanho, u_fx_fase;

void main() {
    vec2 st = uv();
    if (u_fx_tamanho <= 0.0) { gl_FragColor = A(st); return; }
    float s = mix(0.08, 0.9, u_fx_tamanho);                  // cada copia = s x a de fora
    vec2 p = (st - 0.5) * pow(s, u_fx_fase);
    float m = max(abs(p.x), abs(p.y)) * 2.0;                 // 1 = a moldura de fora
    float n = clamp(floor(log(max(m, 1e-5)) / log(s)), 0.0, 60.0);
    gl_FragColor = A(clamp(p / pow(s, n) + 0.5, 0.0, 1.0));
}
