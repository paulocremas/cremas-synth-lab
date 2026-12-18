// fx: giro=0.1, angulo=0, fundo=0
// opcoes: fundo=preto|transparente
// cat: geometria
// volta: giro
// mod: giro=anda
// ATOMOS · Virar. A imagem vira no espaço, como um cartão girando na sua frente; atrás ela aparece ao contrário. giro = quanto virou
// (0 = nada, 0.25 = de lado, 0.5 = as costas; a volta fecha: um alterador com a tecla ∞ gira sem fim); angulo = pra onde vira (0 =
// de lado, 0.25 = de cabeça pra baixo); fundo = preto ou transparente em volta.

uniform float u_fx_giro, u_fx_angulo, u_fx_fundo;

void main() {
    float t = u_fx_giro * 6.2831853, c = cos(t), s = sin(t), D = 2.0;   // D = distancia do olho, em alturas de tela
    mat2 R = rot(u_fx_angulo * 6.2831853);
    vec2 p = R * asp(uv());                                  // x = o lado que vem e vai, y = o eixo
    float k = c * D + p.x * s;
    vec4 o = vec4(0.0);
    float v = 0.0;                                           // quanto do pixel o cartao cobre
    if (k * c > 1e-5) {                                      // senao: de perfil, ou atras do olho
        float m = c * D / k;                                 // quanto esta' longe (1 = no plano da tela)
        vec2 q = desasp(vec2(p.x * D / k, p.y * m) * R);     // (v * R = a rotacao de volta)
        vec2 w = vec2(m * max(1.0, m / abs(c))) * px(), e = 0.5 - abs(q - 0.5);   // w = um pixel da tela medido na imagem
        o = A(clamp(q, 0.0, 1.0));
        v = clamp(e.x / w.x + 0.5, 0.0, 1.0) * clamp(e.y / w.y + 0.5, 0.0, 1.0);   // beirada lisa
    }
    float f = floor(u_fx_fundo * 1.999) > 0.5 ? 0.0 : (1.0 - v) * A(uv()).a;   // preto so' onde ja' havia imagem: em cima de outro, o fundo fica
    float a = o.a * v + f;
    gl_FragColor = vec4(o.rgb * (o.a * v / max(a, 1e-4)), a);
}
