// fx: forca=0.5, quantos=0.35, angulo=0
// cat: distorcao
// mod: forca=respira
// ATOMOS · Vidro canelado. A imagem vista por um vidro de gomos: cada gomo é uma lente e repete um pedaço. forca = quanto o
// vidro entorta (0 = nada); quantos = de poucos gomos largos (0) a muitos finos (1); angulo = gira os gomos (0 = em pé, 0.25 = deitados).

uniform float u_fx_forca, u_fx_quantos, u_fx_angulo;

void main() {
    vec2 st = uv();
    float n = mix(6.0, 60.0, u_fx_quantos), a = u_fx_angulo * 6.2831853;   // gomos por altura de tela
    vec2 v = vec2(cos(a), -sin(a));
    float u = fract(dot(asp(st), v) * n) - 0.5;              // lugar dentro do gomo, centro 0
    vec2 p = asp(st) + v * u * (1.0 + 2.0 * u * u) * u_fx_forca * 5.0 / n;
    vec2 q = abs(mod(desasp(p) + 1.0, 2.0) - 1.0);           // passou da beirada = espelha, sem risco esticado
    gl_FragColor = A(q);
}
