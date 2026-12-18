// fx: forca=0.5, limiar=0.4, angulo=0.75
// cat: distorcao
// mod: forca=grave
// ATOMOS · Escorrer. O claro derrete e escorre em fios, como tinta fresca. forca = comprimento dos fios (0 = nada); limiar = a
// partir de que brilho escorre; angulo = pra onde (0 = direita, 0.25 = cima, 0.5 = esquerda, 0.75 = baixo).

uniform float u_fx_forca, u_fx_limiar, u_fx_angulo;

void main() {
    vec2 st = uv();
    vec4 o = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = o; return; }
    float a = u_fx_angulo * 6.2831853;
    vec2 v = vec2(cos(a), -sin(a)), p = asp(st);
    float fio = floor(dot(p, vec2(-v.y, v.x)) * 270.0);      // cada fio tem o comprimento dele
    float L = u_fx_forca * 0.5 * mix(0.15, 1.0, hash(vec2(fio, 3.0)) * noise(vec2(fio * 0.09, 7.0)) * 1.6);
    float j = hash(vec2(fio, 11.0)), m = luma(o.rgb) * o.a;
    for (int i = 0; i < 32; i++) {
        float k = (float(i) + j) / 32.0;
        vec2 q = desasp(p - v * L * k);
        if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) break;
        vec4 s = A(q);
        float l = luma(s.rgb) * s.a, w = smoothstep(u_fx_limiar, u_fx_limiar + 0.15, l) * (1.0 - k * k);
        if (l * w > m) { m = l * w; o = vec4(s.rgb * mix(1.0, w, 0.6), max(s.a * w, o.a)); }   // o mais claro que chega aqui manda
    }
    gl_FragColor = o;
}
