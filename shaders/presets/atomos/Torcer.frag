// fx: forca=0.7, tamanho=0.7
// cat: distorcao
// bipolar: forca
// mod: forca=respira
// ATOMOS · Torcer. Torce a imagem em volta do centro, como água no ralo: o miolo gira mais, a beirada fica. forca = quanto e
// pra que lado (0.5 = nada; abaixo/acima = um sentido/outro); tamanho = até onde a torção chega (0 = só o miolo, 1 = a tela toda).

uniform float u_fx_forca, u_fx_tamanho;

void main() {
    vec2 st = uv(), p = asp(st);
    float k = max(0.0, 1.0 - length(p) / mix(0.15, 1.1, u_fx_tamanho));
    if (k <= 0.0 || u_fx_forca == 0.5) { gl_FragColor = A(st); return; }
    vec2 q = desasp(rot((u_fx_forca - 0.5) * 18.0 * k * k) * p);
    gl_FragColor = A(abs(mod(q + 1.0, 2.0) - 1.0));          // o que gira pra fora da tela volta espelhado
}
