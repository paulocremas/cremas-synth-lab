// fx: quantos=0.6, giro=0.1
// cat: geometria
// volta: giro
// mod: giro=anda
// ATOMOS · Fractal. Dobra a imagem, gira, e dobra de novo: espelhos dentro de espelhos, como cristal ou mandala. quantos = de
// nenhuma dobra (0) a cinco (1); giro = quanto gira entre uma dobra e outra, e muda o desenho todo (a volta fecha: um alterador com a
// tecla ∞ não para nunca).

uniform float u_fx_quantos, u_fx_giro;

void main() {
    vec2 p = asp(uv());
    mat2 R = rot(u_fx_giro * 6.2831853);
    float n = u_fx_quantos * 5.0;
    for (int i = 0; i < 5; i++) {
        float k = clamp(n - float(i), 0.0, 1.0);             // a ultima dobra entra aos poucos: o knob nao pula
        if (k <= 0.0) break;
        p = mix(p, R * (abs(p) - vec2(0.32, 0.18)) * 1.3, k);
    }
    gl_FragColor = A(abs(mod(desasp(p) + 1.0, 2.0) - 1.0));
}
