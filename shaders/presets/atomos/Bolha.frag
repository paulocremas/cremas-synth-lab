// fx: forca=0.85, tamanho=0.6
// cat: distorcao
// bipolar: forca
// mod: forca=respira
// ATOMOS · Bolha. Incha ou murcha o meio da imagem, como olho de peixe ou um furo que puxa. forca = quanto e pra que lado (0.5 =
// nada; acima = incha, abaixo = murcha); tamanho = da bolha pequena (0) à que pega a tela toda (1).

uniform float u_fx_forca, u_fx_tamanho;

void main() {
    vec2 st = uv(), p = asp(st);
    float f = (u_fx_forca - 0.5) * 2.0, k = 1.0 - dot(p, p) / pow(mix(0.15, 1.1, u_fx_tamanho), 2.0);
    if (k <= 0.0 || f == 0.0) { gl_FragColor = A(st); return; }
    f *= f > 0.0 ? 0.88 : 1.2;                               // ate' 8x no miolo; murchar passa de 1.25 = a imagem dobraria nela mesma
    vec2 q = desasp(p * (1.0 - f * k * k));
    gl_FragColor = A(abs(mod(q + 1.0, 2.0) - 1.0));          // passou da beirada = espelha
}
