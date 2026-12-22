// fx: forca=1, sujeira=0.5, papel=0
// opcoes: papel=branco|amarelo|rosa|verde
// cat: textura
// mod: sujeira=pulsa
// ATOMOS · Xerox. Cartaz de show tirado em máquina ruim: só tinta e papel, falha de toner no preto, sujeira e risco. forca = quanto (0 =
// nada); sujeira = de cópia limpa (0) a cópia da cópia da cópia (1); papel = a cor da folha.

uniform float u_fx_forca, u_fx_sujeira, u_fx_papel;

void main() {
    vec2 st = uv();
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float q = floor(mod(u_time, 60.0) * 8.0), s = u_fx_sujeira;             // 8 copias por segundo
    vec2 bal = (vec2(hash(vec2(q, 1.0)), hash(vec2(q, 2.0))) - 0.5) * 0.004 * s;
    vec2 p = st + bal + vec2((noise(vec2(st.y * 5.0, q)) - 0.5) * 0.006 * s, 0.0), k = asp(p);
    p = clamp(p, 0.0, 1.0);
    vec2 e = vec2(0.02 / aspecto(), 0.02);
    vec4 o = Am(p), m = vec4(0.0);
    for (int i = 0; i < 8; i++) { float a = float(i) * 0.7853982; m += Am(clamp(p + vec2(cos(a), sin(a)) * e * (i < 4 ? 1.0 : -0.5), 0.0, 1.0)); }
    float l = luma(o.rgb), viz = luma(m.rgb) / 8.0;
    float v = l + (l - viz) * 1.4;                           // a maquina exagera toda beirada
    float gr = noise(k * 420.0 + q * 3.1) * 0.6 + noise(k * 190.0 - q * 1.7) * 0.4;   // o po' do toner
    float falha = fbm(k * 3.0 + 4.0, 0.6), w = mix(0.08, 0.2, s);
    float b = smoothstep(0.36 - w, 0.36 + w, v + (gr - 0.5) * mix(0.2, 0.7, s));
    float risca = smoothstep(0.93, 1.0, noise(vec2(k.x * 90.0, 3.0))) * smoothstep(0.3, 0.7, noise(vec2(k.x * 40.0, k.y * 1.5 + q * 0.2)));
    float pinta = smoothstep(0.72, 0.78, fbm(rot(0.7) * k * 120.0 + hash(vec2(q, 7.0)) * 20.0, 0.3)) * smoothstep(0.45, 0.75, noise(k * 9.0 + 3.0));
    float raso = smoothstep(0.62, 0.8, falha) * smoothstep(0.5, 0.9, gr) * 0.5;
    b = mix(b, 1.0, s * (1.0 - b) * max(pinta * 0.9, max(risca * 0.6, raso)));   // falta tinta no preto
    float po = smoothstep(0.73, 0.77, fbm(rot(0.4) * k * 110.0 + 50.0, 0.3)) * 0.9, nuvem = smoothstep(0.6, 0.35, falha) * smoothstep(0.55, 0.85, gr) * 0.55;
    b = mix(b, 0.0, s * b * max(po, nuvem));                 // sujeira no papel
    float f = floor(u_fx_papel * 3.999);
    vec3 pp = f < 0.5 ? vec3(0.96, 0.95, 0.92) : f < 1.5 ? vec3(1.0, 0.87, 0.12) : f < 2.5 ? vec3(1.0, 0.32, 0.6) : vec3(0.35, 0.95, 0.4);
    vec3 cor = mix(vec3(0.025, 0.025, 0.035), pp, b) * (0.97 + 0.03 * gr);
    gl_FragColor = vec4(mix(c.rgb, cor, u_fx_forca), mix(c.a, o.a, u_fx_forca));
}
