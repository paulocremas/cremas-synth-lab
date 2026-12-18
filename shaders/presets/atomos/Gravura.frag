// fx: tamanho=0.5, giro=0, forma=0.83, fundo=0
// opcoes: forma=retas|anéis|espiral; fundo=preto|transparente
// cat: textura
// volta: giro
// mod: giro=anda
// ATOMOS · Gravura. A imagem feita de um risco que engorda onde ela é clara e some onde é escura, como retrato de dinheiro. tamanho =
// de nada (0) a riscos largos (1); giro = gira os riscos: nas retas muda o ângulo, nos anéis e na espiral eles caminham pra fora
// (a volta fecha: com a tecla ∞ vira hipnose); forma = retas, anéis ou uma espiral só; fundo = preto ou transparente.

uniform float u_fx_tamanho, u_fx_giro, u_fx_forma, u_fx_fundo;

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 o = A(st);
    float b = u_fx_tamanho * u_fx_tamanho * 0.085;           // de um risco ao outro, em fracao da ALTURA
    if (b * u_resolution.y < 2.5) { gl_FragColor = o; return; }
    float m = floor(u_fx_forma * 2.999), r = length(p), x;
    vec2 n = p / max(r, 1e-4);
    if (m < 0.5) { float a = u_fx_giro * 6.2831853 + 0.5; n = vec2(sin(a), cos(a)); x = dot(p, n) / b; }
    else x = r / b - u_fx_giro - (m > 1.5 ? atan(p.y, p.x) / 6.2831853 : 0.0);
    float y = fract(x) - 0.5;                                // 0 = o meio do risco
    vec4 s = vec4(0.0);
    for (int i = 0; i < 3; i++)                              // o brilho e' lido no MEIO do risco: os dois lados engordam juntos
        s += Am(clamp(desasp(p - n * (y + (float(i) - 1.0) * 0.3) * b), 0.0, 1.0)) / 3.0;
    vec3 k = s.rgb / max(s.a, 1e-4);
    float l = max(k.r, max(k.g, k.b)), g = 0.5 * pow(l, 0.8) * s.a, w = 1.0 / (b * u_resolution.y);
    float t = clamp((min(abs(y) + 0.5 * w, g) - max(abs(y) - 0.5 * w, -g)) / w, 0.0, 1.0) * smoothstep(0.02, 0.08, l);
    k /= max(l, 0.05);
    if (floor(u_fx_fundo * 1.999) > 0.5) gl_FragColor = vec4(k, t);
    else gl_FragColor = vec4(k * t, o.a);
}
