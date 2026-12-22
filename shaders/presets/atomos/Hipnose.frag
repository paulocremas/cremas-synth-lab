// fx: forca=1, quantos=0.35, velocidade=0.35, sentido=0.25, forma=0.17, desenho=0.25
// opcoes: sentido=pra fora|pra dentro; forma=anéis|espiral|raios; desenho=por cima|nas listras
// cat: textura
// anda: velocidade, sentido
// mod: forca=respira
// ATOMOS · Hipnose. Listras pretas e brancas correm atrás do desenho, como disco de hipnotizar. forca = quanto (0 = nada); quantos = de
// poucas listras largas (0) a muitas finas (1); velocidade e sentido = como correm; forma = anéis, espiral ou raios; desenho = por cima,
// com uma folga preta em volta, ou feito nas próprias listras, trocando o preto pelo branco.

uniform float u_fx_forca, u_fx_quantos, u_fx_sentido, u_fx_forma, u_fx_desenho;

float forma(vec2 q) { vec4 c = A(clamp(q, 0.0, 1.0)); return max(c.r, max(c.g, c.b)) * c.a; }

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float r = length(p), a = atan(p.y, p.x) / 6.2831853, fm = floor(u_fx_forma * 2.999), n = floor(mix(4.0, 22.0, u_fx_quantos)), f, w;
    float lado = 1.0 - 2.0 * floor(u_fx_sentido * 1.999);    // a espiral enrola pro lado em que anda
    if (fm < 1.5) {
        f = r * n + (fm > 0.5 ? a * 2.0 * lado : 0.0) + u_anda.y * 4.0; w = n;
        if (fm > 0.5) w = length(vec2(n, 2.0 / (6.2831853 * max(r, 1e-3))));
    } else { float k = floor(mix(6.0, 30.0, u_fx_quantos)); f = a * k + u_anda.y * 3.0; w = k / (6.2831853 * max(r, 1e-3)); }
    w = max(w / u_resolution.y, 1e-4) * 1.2;                 // meia listra, com a beirada de 1 pixel
    float x = abs(fract(f) - 0.5) - 0.25, s = mix(smoothstep(-w, w, x), 0.5, smoothstep(0.25, 0.7, w));
    float d = smoothstep(0.22, 0.4, forma(st));
    vec3 o;
    if (floor(u_fx_desenho * 1.999) < 0.5) {
        float g = d; vec2 e = vec2(0.016 / aspecto(), 0.016);
        for (int i = 0; i < 12; i++) { float k = float(i) * 0.5235988; g = max(g, smoothstep(0.22, 0.4, forma(st + vec2(cos(k), sin(k)) * e))); }
        o = mix(vec3(s * (1.0 - g)), c.rgb, d);
    } else o = vec3(mix(s, 1.0 - s, d));
    float al = mix(c.a, 1.0, u_fx_forca);
    gl_FragColor = vec4(mix(c.rgb * c.a, o, u_fx_forca) / max(al, 1e-4), al);
}
