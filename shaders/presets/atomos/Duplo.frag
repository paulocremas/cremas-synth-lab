// fx: forca=1, onde=0.5, inteira=0, modo=0
// opcoes: modo=lados|cima/baixo
// cat: geometria
// ATOMOS · Espelho duplo. Divide a tela em duas, com a mesma imagem de cada lado, uma espelhada da outra. forca = o espelho entra
// pela borda (0 = a imagem normal) até o meio da tela (1); onde = qual parte da imagem aparece (0.5 = o meio dela); inteira = 0 na
// proporção certa (corta as bordas), 1 a imagem toda, apertada; modo = lado a lado ou um em cima do outro.

uniform float u_fx_forca, u_fx_onde, u_fx_inteira, u_fx_modo;

void main() {
    vec2 st = uv();
    float v = floor(u_fx_modo * 1.999);
    float x = v > 0.5 ? st.y : st.x;
    float m = 1.0 - 0.5 * u_fx_forca;          // onde está o espelho
    float w = mix(m, 1.0, u_fx_inteira);       // quanto da imagem cabe em cada lado
    float s = u_fx_onde * (1.0 - w) + (m - abs(x - m)) / m * w;
    gl_FragColor = A(v > 0.5 ? vec2(st.x, s) : vec2(s, st.y));
}
