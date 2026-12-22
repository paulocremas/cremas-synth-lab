// fx: tamanho=0.4, modo=0
// opcoes: modo=cor|jornal
// cat: textura
// mod: tamanho=pulsa
// ATOMOS · Meio-tom. A imagem feita de bolinhas, como foto impressa vista de perto. tamanho = de nada (0) a bolinhas
// grandes (1); modo = cor (bolinhas coloridas no preto, maiores onde é claro) ou jornal (tinta preta no papel branco).

uniform float u_fx_tamanho, u_fx_modo;

void main() {
    vec2 st = uv();
    vec4 o = A(st);
    float b = u_fx_tamanho * u_fx_tamanho * 0.08;            // casa da bolinha em fracao da ALTURA
    if (b * u_resolution.y < 2.0) { gl_FragColor = o; return; }
    vec2 p = rot(0.7853982) * asp(st) / b, c = floor(p) + 0.5;   // grade a 45 graus: a da grafica, o olho nao ve a linha
    vec4 s = A(clamp(desasp(rot(-0.7853982) * (c * b)), 0.0, 1.0));
    float w = 1.0 / (b * u_resolution.y), r = length(p - c), l = luma(s.rgb);
    vec3 k;
    if (floor(u_fx_modo * 1.999) > 0.5) {
        float R = sqrt(1.0 - l) * 0.75;
        k = vec3(smoothstep(R - w, R + w, r) * step(0.02, 1.0 - l) + step(1.0 - l, 0.02));
    } else {
        float m = max(s.r, max(s.g, s.b)), R = sqrt(m) * 0.72;
        k = s.rgb / max(m, 1e-3) * (1.0 - smoothstep(R - w, R + w, r)) * smoothstep(0.0, 0.03, m);
    }
    gl_FragColor = vec4(k, o.a);
}
