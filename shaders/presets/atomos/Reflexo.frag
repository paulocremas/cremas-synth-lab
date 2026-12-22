// fx: forca=1, altura=0.5, ondas=0.4
// cat: geometria
// mod: ondas=grave
// ATOMOS · Reflexo. A imagem fica de pé na beira da água, e a água a devolve de cabeça pra baixo, tremendo. forca = quanto se vê da água
// (0 = nada); altura = onde a água começa, de baixo (0) até o meio da tela (1); ondas = de espelho parado (0) a mar mexido (1).

uniform float u_fx_forca, u_fx_altura, u_fx_ondas;

float mar(vec2 q, float t) {
    return noise(q * vec2(1.0, 1.0) + vec2(t * 0.35, -t * 0.9)) * 0.55 + noise(q * vec2(1.9, 2.3) + vec2(-t * 0.6, -t * 1.3) + 11.0) * 0.3 + noise(q * vec2(4.1, 5.0) + vec2(t * 0.8, -t * 2.1) + 23.0) * 0.15;
}

void main() {
    vec2 st = uv();
    vec4 c = A(st);
    float y0 = mix(0.92, 0.5, u_fx_altura), f = st.y - y0;
    if (u_fx_forca <= 0.0 || f <= 0.0) { gl_FragColor = c; return; }
    float t = mod(u_time, 3600.0), z = 0.16 / (f + 0.035);   // longe = perto da linha: a onda aperta
    vec2 q = vec2((st.x - 0.5) * aspecto() * z * 4.0, z * 7.0);
    float w = u_fx_ondas, h = mar(q, t), hx = mar(q + vec2(0.15, 0.0), t) - h, hy = mar(q + vec2(0.0, 0.15), t) - h;
    vec2 d = vec2(hx * 0.22, hy * 0.5) * w * (0.15 + f * 1.6);
    vec4 o = vec4(0.0);
    for (int i = 0; i < 6; i++) {                            // a agua estica a luz na vertical
        float k = (float(i) / 5.0 - 0.5) * w * (0.01 + f * 0.1);
        vec2 s = vec2(st.x + d.x, y0 - f + d.y + k);
        o += s.y < 0.0 ? vec4(0.0) : Am(vec2(clamp(s.x, 0.0, 1.0), min(s.y, y0)));
    }
    o /= 6.0;
    float fundo = f / max(1.0 - y0, 1e-3), luz = mix(0.85, 0.35, fundo);
    luz *= 1.0 + w * (hy * 5.0);
    vec3 tom = mix(vec3(0.9, 0.96, 1.0), vec3(0.5, 0.75, 1.0), fundo);
    o.rgb = min(o.rgb * max(luz, 0.0) * tom, vec3(o.a));
    float al = o.a * mix(1.0, 0.75, fundo);
    al = max(al, c.a * step(0.999, c.a) * step(0.999, o.a));
    o = vec4(o.rgb / max(o.a, 1e-4), al);
    float m = u_fx_forca, sa = mix(c.a, o.a, m);
    gl_FragColor = vec4(clamp((c.rgb * c.a * (1.0 - m) + o.rgb * o.a * m) / max(sa, 1e-4), 0.0, 1.0), sa);
}
