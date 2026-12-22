// fx: forca=0.6, tamanho=0.4, rastro=0.5, modo=0.17
// opcoes: modo=blocos|liso|derrete
// cat: tempo
// in: src
// B: quem arrasta
// estado: canais=4, passos=1, escala=0.5
// mod: forca=pulsa
// ATOMOS · Arrastar. O vídeo quebrado de propósito (datamosh): o que se mexe na entrada B arrasta os pontos da imagem, que não voltam
// pro lugar. Com um vídeo na B e o logo na corrente, a banda borra o logo. forca = o tamanho do arrasto (0 = nada); tamanho = dos blocos;
// rastro = quanto demora pra imagem se refazer (1 = quase nunca); modo = em blocos, liso, ou derretendo pra baixo. limpar = refaz na hora.

uniform float u_fx_forca, u_fx_tamanho, u_fx_rastro, u_fx_modo;

void main() {
    vec2 st = uv();
    vec4 c = A(st), e = E(st);                               // rgb = a imagem arrastada, a = a luz de B no passo anterior
    if (u_vista > 0.5) {
        float f = smoothstep(0.0, 0.05, u_fx_forca);
        gl_FragColor = vec4(mix(c.rgb * c.a, e.rgb, f) / max(mix(c.a, max(c.a, smoothstep(0.02, 0.15, max(e.r, max(e.g, e.b)))), f), 1e-4), mix(c.a, max(c.a, smoothstep(0.02, 0.15, max(e.r, max(e.g, e.b)))), f));
        return;
    }
    float m = floor(u_fx_modo * 2.999), n = mix(60.0, 9.0, sqrt(u_fx_tamanho)), agora = luma(B(st).rgb) * 0.96 + 0.02;
    if (e.a <= 0.0 || u_fx_forca <= 0.0) { gl_FragColor = vec4(c.rgb * c.a, agora); return; }   // 1o passo: a imagem como veio
    vec2 bl = vec2(n * aspecto(), n), o = m > 0.5 ? st : (floor(st * bl) + 0.5) / bl, h = vec2(0.006 / aspecto(), 0.006), N = vec2(0.0);
    float D = 0.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {   // pra onde a B andou aqui: a diferenca no tempo sobre o relevo
        vec2 q = clamp(o + vec2(float(x), float(y)) / bl * 0.33, 0.0, 1.0);
        float t = luma(B(q).rgb) * 0.96 + 0.02 - E(q).a;
        vec2 g = vec2(luma(B(q + vec2(h.x, 0.0)).rgb) - luma(B(q - vec2(h.x, 0.0)).rgb), luma(B(q + vec2(0.0, h.y)).rgb) - luma(B(q - vec2(0.0, h.y)).rgb));
        N -= t * g; D += dot(g, g);
    }
    vec2 v = N / (D + 0.02) * 0.012; float l = length(v); v *= min(1.0, 0.03 / max(l, 1e-5)) * step(0.0004, l);
    if (m > 1.5) v = vec2(v.x * 0.3, abs(v.y) + l * 0.7);
    vec2 q = clamp(st - v * u_fx_forca * 3.2 * vec2(1.0 / aspecto(), 1.0), 0.0, 1.0);
    vec3 r = E(q).rgb;
    float volta = 1.0 - decai(mix(0.03, 12.0, pow(u_fx_rastro, 3.0)));
    if (m < 0.5) volta = volta * step(hash(floor(st * bl) + floor(agora * 37.0)), 0.5) * 2.0;   // cada bloco se refaz na hora dele
    gl_FragColor = vec4(clamp(mix(r, c.rgb * c.a, clamp(volta, 0.0, 1.0)), 0.0, 1.0), agora);
}
