// fx: forca=0.45, angulo=0.63, limiar=0.2
// cat: geometria
// volta: angulo
// mod: forca=pulsa
// ATOMOS · Volume. O desenho ganha corpo: um bloco sai de trás dele, como letreiro de cartaz. forca = quanto o bloco é comprido (0 =
// nada); angulo = pra onde ele vai (0 = direita, 0.25 = cima, 0.75 = baixo; a volta fecha: um alterador com a tecla ∞ roda o bloco sem
// parar); limiar = a partir de que brilho é desenho (0 = tudo que não é transparente).

uniform float u_fx_forca, u_fx_angulo, u_fx_limiar;

float forma(vec2 q) {
    if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) return 0.0;
    vec4 c = A(q);
    return smoothstep(u_fx_limiar - 0.06, u_fx_limiar + 0.04, max(c.r, max(c.g, c.b)) + 0.06 * step(u_fx_limiar, 0.0)) * c.a;
}

void main() {
    vec2 st = uv();
    vec4 o = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = o; return; }
    float a = u_fx_angulo * 6.2831853, L = u_fx_forca * u_fx_forca * 0.5, f = forma(st), m = 0.0, k = 1.0;
    vec2 v = vec2(cos(a), -sin(a)), p = asp(st);
    if (f < 0.99) for (int i = 1; i <= 40; i++) {            // anda pra tras no bloco ate' achar o desenho que o fez
        float t = float(i) / 40.0, g = forma(desasp(p - v * L * t));
        if (g > m) { m = g; k = t; }
        if (m > 0.5) break;
    }
    float k0 = k - 1.0 / 40.0, k1 = k;                       // afina o ponto: senao o lado sai em degraus
    if (m > 0.5) for (int i = 0; i < 5; i++) {
        float t = (k0 + k1) * 0.5;
        if (forma(desasp(p - v * L * t)) > 0.5) k1 = t; else k0 = t;
    }
    vec2 q = p - v * L * k1, e = vec2(0.009, 0.0);
    vec2 n = vec2(forma(desasp(q + e)) - forma(desasp(q - e)), forma(desasp(q + e.yx)) - forma(desasp(q - e.yx)));
    float luz = 0.5 + 0.5 * dot(n / max(length(n), 1e-3), vec2(0.6, 0.8));   // cada face pega a luz de um jeito
    vec4 c = A(clamp(desasp(q - v * 0.006), 0.0, 1.0));      // a cor do lado = a do desenho logo ali dentro
    float lado = smoothstep(0.1, 0.5, m) * (1.0 - f);
    vec3 cor = c.rgb * mix(0.2, 0.72, luz) * (1.0 - 0.35 * k1);
    float al = lado + o.a * (1.0 - lado);
    gl_FragColor = vec4((cor * lado + o.rgb * o.a * (1.0 - lado)) / max(al, 1e-4), al);
}
