// fx: forca=0.5, quantos=0.35, angulo=0.06, fundo=0
// opcoes: fundo=preto|transparente
// cat: geometria
// in: src
// B: o verso das placas
// volta: angulo
// mod: forca=respira
// ATOMOS · Placas. A imagem vira um painel de placas que giram em onda e mostram o verso, como placar de aeroporto. forca = quanto já
// viraram (0 = a frente, 1 = todas no verso); quantos = de poucas (0) a muitas (1); angulo = de que lado a onda vem (0 = da esquerda,
// 0.25 = de baixo; a volta fecha). O verso é a entrada B: sem cabo, a imagem crua.

uniform float u_fx_forca, u_fx_quantos, u_fx_angulo, u_fx_fundo;

void main() {
    vec2 st = uv();
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float l = floor(mix(3.0, 18.0, u_fx_quantos)), W = aspecto(), a = u_fx_angulo * 6.2831853;
    vec2 n = vec2(floor(l * W + 0.5), l), i = floor(st * n), x = fract(st * n) - 0.5;
    vec2 o = (i + 0.5) / n, v = vec2(cos(a), -sin(a));
    float w = dot(asp(o), v) / (0.5 * (abs(v.x) * W + abs(v.y)));      // -1 = por onde a onda entra
    float h = smoothstep(0.0, 1.0, clamp((u_fx_forca * 2.0 - 0.5 * (w + 1.0) - 0.12 * hash(i)) / 0.88, 0.0, 1.0));
    float g = h * 3.1415927, co = cos(g), si = sin(g), P = 0.55;       // a placa gira no eixo de pe', com um pouco de perspectiva
    float X = x.x / (abs(co) < 1e-3 ? 1e-3 : co - x.x * si * P), Y = x.y * (1.0 + X * si * P);
    vec2 t = vec2(W / n.x, 1.0 / n.y) * u_resolution.y;                // a beirada lisa, de 1 pixel
    float cob = clamp((0.5 - abs(X)) * t.x * abs(co) + 0.5, 0.0, 1.0) * clamp((0.5 - abs(Y)) * t.y + 0.5, 0.0, 1.0);
    cob = mix(1.0, cob, smoothstep(0.0, 0.05, si));
    vec2 q = clamp(o + vec2(co > 0.0 ? X : -X, Y) / n, 0.0, 1.0);
    vec4 s = co > 0.0 ? A(q) : B(q);
    float luz = mix(1.0, 0.35 + 0.65 * abs(co), smoothstep(0.0, 0.3, si)) + 0.5 * pow(max(sin(g * 2.0 - 0.6), 0.0), 12.0) * si;
    s.rgb = min(s.rgb * luz, 1.0);
    s.a *= cob;
    if (floor(u_fx_fundo * 1.999) < 0.5) { float al = max(s.a, c.a); s.rgb *= s.a / max(al, 1e-4); s.a = al; }
    gl_FragColor = s;
}
