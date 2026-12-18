// fx: forca=0.6, limiar=0.5, tamanho=0.6
// cat: luz
// fader: opacidade
// mod: forca=grave
// ATOMOS · Raios. Feixes de luz saem do que é claro, pra longe do centro, como sol entre as folhas. forca = quanto (0 = nada);
// limiar = a partir de que brilho sai luz; tamanho = comprimento dos feixes.

uniform float u_fx_forca, u_fx_limiar, u_fx_tamanho;

void main() {
    vec2 st = uv(), p = floor(gl_FragCoord.xy);
    vec4 c = A(st);
    float j = fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));   // desencontra as 24 amostras: sem degraus no feixe
    vec3 g = vec3(0.0);
    float t = 0.0;
    for (int i = 0; i < 24; i++) {
        float k = (float(i) + j) / 24.0, w = (1.0 - k) * (1.0 - k);
        vec4 s = Am(mix(st, vec2(0.5), k * mix(0.12, 0.7, u_fx_tamanho)));
        g += s.rgb * smoothstep(u_fx_limiar, u_fx_limiar + 0.25, luma(s.rgb)) * w;
        t += w;
    }
    g = g / t * u_fx_forca * 4.5;
    gl_FragColor = vec4(1.0 - (1.0 - c.rgb) * exp(-g), c.a);   // soma que nao estoura: chega no branco devagar
}
