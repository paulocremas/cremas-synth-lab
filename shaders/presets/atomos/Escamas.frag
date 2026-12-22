// fx: forca=0.8, tamanho=0.4, giro=0.12, forma=0.125, cor=0.17
// opcoes: forma=escama|hexágono|losango|tijolo; cor=da imagem|alterna|metal
// cat: textura
// volta: giro
// mod: giro=anda
// ATOMOS · Escamas. A imagem coberta de escamas em relevo, cada uma de uma cor só. forca = quanto (0 = nada; no meio elas aparecem por
// baixo da imagem); tamanho = de miúdas (0) a grandes (1); giro = de onde vem a luz (a volta fecha: a tecla ∞ faz o brilho correr);
// forma = escama de peixe, hexágono, losango ou tijolo; cor = a da imagem, uma clara e uma escura, ou metal furta-cor.

uniform float u_fx_forca, u_fx_tamanho, u_fx_giro, u_fx_forma, u_fx_cor;

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float N = mix(48.0, 7.0, sqrt(u_fx_tamanho)), m = floor(u_fx_forma * 3.999), cr = floor(u_fx_cor * 2.999), beira = 1.0;
    vec2 q = p * N, id = vec2(0.0), n = vec2(0.0);
    if (m < 0.5) {                                           // fileiras de meia-lua: a de cima cobre a de baixo
        for (int j = 2; j >= 0; j--) {
            float l = floor(q.y / 0.32) - float(j), dx = mod(l, 2.0) * 0.5;
            vec2 o = vec2(floor(q.x + dx) + 0.5 - dx, l * 0.32), d = q - o;
            float r = length(d) / 0.62;
            if (r < 1.0 || j == 0) { id = o + vec2(0.0, 0.3); n = vec2(d.x / 0.5, d.y / 0.31 - 1.0); beira = (1.0 - r) * 1.6; break; }
        }
    } else if (m < 1.5) {
        vec2 s = vec2(1.0, 1.7320508), a = mod(q, s) - s * 0.5, b = mod(q + s * 0.5, s) - s * 0.5, g = dot(a, a) < dot(b, b) ? a : b;
        id = q - g; vec2 e = abs(g); float r = max(e.x, dot(e, vec2(0.5, 0.8660254)));
        n = g * 2.0; beira = (0.5 - r) * 2.0;
    } else if (m < 2.5) {
        vec2 a = mod(q, vec2(1.0, 2.0)) - vec2(0.5, 1.0), b = mod(q + vec2(0.5, 1.0), vec2(1.0, 2.0)) - vec2(0.5, 1.0);
        float ra = abs(a.x) * 2.0 + abs(a.y), rb = abs(b.x) * 2.0 + abs(b.y);
        vec2 g = ra < rb ? a : b; id = q - g; n = vec2(g.x * 2.0, g.y); beira = 1.0 - min(ra, rb);
    } else {
        float l = floor(q.y * 1.6); vec2 g = vec2(fract(q.x * 0.8 + mod(l, 2.0) * 0.5), fract(q.y * 1.6)) - 0.5;
        id = q - g / vec2(0.8, 1.6); n = g * 2.0; vec2 e = 0.5 - abs(g); beira = min(e.x * 1.25, e.y * 0.625) * 2.5;
    }
    vec4 s = A(clamp(desasp(id / N), 0.0, 1.0));             // a cor inteira da escama = a do meio dela
    float a = u_fx_giro * 6.2831853, sorte = hash(floor(id * 4.0 + 0.5));
    vec2 L = vec2(sin(a), -cos(a));
    float luz = dot(n, L), w = 1.5 * N / u_resolution.y;
    if (cr > 0.5 && cr < 1.5) s.rgb *= mod(floor(id.x * 2.0 + 0.5) + floor(id.y * 2.0 + 0.5), 2.0) < 0.5 ? 1.0 : 0.45;
    if (cr > 1.5) { float l = max(s.r, max(s.g, s.b)); s.rgb = l * (0.55 + 0.45 * cos(6.2831853 * (luz * 0.35 + sorte * 0.25 + u_fx_giro + vec3(0.0, 0.33, 0.67)))); }
    vec3 o = s.rgb * (0.62 + 0.45 * luz + 0.16 * sorte) + s.rgb * 0.8 * pow(clamp(luz * 0.9 + 0.2, 0.0, 1.0), 5.0);
    o *= smoothstep(0.0, 0.1 + w, beira) * 0.75 + 0.25;
    float f = u_fx_forca;
    float al = mix(c.a, s.a, f);
    gl_FragColor = vec4(mix(c.rgb * c.a, clamp(o, 0.0, 1.0) * s.a, f) / max(al, 1e-4), al);
}
