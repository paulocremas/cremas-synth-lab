// fx: forca=0.4, tamanho=0.15, velocidade=0.4
// cat: distorcao
// mod: forca=pulsa
// ATOMOS · Tremer. O desenho treme como animação feita à mão, redesenhada a cada quadro. forca = quanto (0 = parado); tamanho = de traço
// tremido (0) à tela toda sacudindo de uma vez (1); velocidade = de 4 (0) a 24 desenhos por segundo (1).

uniform float u_fx_forca, u_fx_tamanho, u_fx_velocidade;

void main() {
    vec2 st = uv(), p = asp(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = A(st); return; }
    // a velocidade so' SORTEIA outro desenho: mexer nela nao da' salto
    float q = floor(mod(u_time, 600.0) * floor(mix(4.0, 24.5, u_fx_velocidade))), g = u_fx_tamanho * u_fx_tamanho;
    vec2 s = vec2(hash(vec2(q, 3.0)), hash(vec2(q, 8.0)));
    float n = mix(16.0, 1.5, u_fx_tamanho);
    vec2 d = vec2(noise(p * n + s * 90.0), noise(p * n + s.yx * 90.0 + 41.0)) - 0.5;                 // o traco: cada pedaco pra um lado
    d += (vec2(noise(p * n * 2.7 + s * 70.0), noise(p * n * 2.7 + s.yx * 70.0 + 13.0)) - 0.5) * 0.5;
    d *= mix(0.03, 0.10, u_fx_tamanho) * (1.0 - g);
    vec2 t = (s - 0.5) * 0.16 * g;                                                                   // a tela: tudo junto, com um giro
    float a = (hash(vec2(q, 21.0)) - 0.5) * 0.16 * g * u_fx_forca, z = 1.0 - 0.10 * g * u_fx_forca * hash(vec2(q, 34.0));
    vec2 r = desasp(rot(a) * p * z + (d + t) * u_fx_forca);
    gl_FragColor = A(abs(mod(r + 1.0, 2.0) - 1.0));
}
