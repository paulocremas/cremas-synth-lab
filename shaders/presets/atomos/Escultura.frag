// fx: giro=0.08, angulo=0, espessura=0.35, cor=0.1, fundo=0.25
// opcoes: cor=da imagem|metal|brasa|fatias|raio-x; fundo=preto|transparente
// cat: geometria
// volta: giro, angulo
// estado: canais=4, passos=1, fases=10, escala=0.35
// mod: giro=anda
// ATOMOS · Escultura. O desenho recortado em chapa grossa, girando no espaço como troféu. giro = de lado a lado; angulo = tomba pra frente e
// pra trás (nos dois a volta fecha: a tecla ∞ gira sem parar); espessura = de chapa fina (0) a bloco (1); cor = dos lados: a da
// imagem, metal, brasa, fatias empilhadas ou raio-x, que deixa ver por dentro.

uniform float u_fx_giro, u_fx_angulo, u_fx_espessura, u_fx_cor, u_fx_fundo;

float REC = 0.0;                                             // 1 = a imagem tem recorte: o desenho e' a silhueta; 0 = o que e' claro nela
void recorte() {
    float m = 1.0;
    for (int i = 0; i < 4; i++) { float k = float(i) / 3.0; m = min(m, min(min(A(vec2(k, 0.004)).a, A(vec2(k, 0.996)).a), min(A(vec2(0.003, k)).a, A(vec2(0.997, k)).a))); }
    REC = step(m, 0.5);
}
float forma(vec2 q) { vec4 c = A(clamp(q, 0.0, 1.0)); return mix(max(c.r, max(c.g, c.b)), 1.0, REC) * c.a; }
void distancia() {                                           // a beirada do desenho mais perto de cada ponto (jump flooding)
    vec2 st = uv(), ap = vec2(aspecto(), 1.0);
    if (u_fase < 0.5) {                                      // semente: o ponto EXATO da beirada
        vec2 d = px();
        float l = forma(st), t = mix(0.25, 0.5, REC);
        vec2 g = vec2(forma(st + vec2(d.x, 0.0)) - forma(st - vec2(d.x, 0.0)), forma(st + vec2(0.0, d.y)) - forma(st - vec2(0.0, d.y))) * 0.5;
        float m = length(g), k = (t - l) / max(m, 1e-4);
        vec2 v = g / max(m, 1e-4) * k;
        gl_FragColor = m > 0.04 && abs(k) < 1.5 ? vec4(v * d, 1.0, length(v * d * ap)) : vec4(0.0);
        return;
    }
    vec2 d = px() * exp2(9.0 - u_fase);
    vec3 m = vec3(0.0); float b = 1e3;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 j = vec2(float(x), float(y)) * d, q = st + j;
        if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) continue;
        vec3 s = E(q).xyz;
        if (s.z < 0.5) continue;
        s.xy += j;
        float l = length(s.xy * ap);
        if (l < b) { b = l; m = s; }
    }
    gl_FragColor = vec4(m, min(b, 4.0));
}
float plano(vec2 p) {                                        // a distancia no papel: < 0 = dentro do desenho
    vec2 s = desasp(p), q = clamp(s, 0.002, 0.998); vec4 e = E(q);
    float d = (e.z > 0.01 ? e.w : 1.0) * mix(1.0, -1.0, smoothstep(-0.15, 0.15, forma(q) - mix(0.25, 0.5, REC)));
    return max(d, length((s - q) * vec2(aspecto(), 1.0)) - 0.001);
}

void main() {
    recorte();
    if (u_vista < 0.5) { distancia(); return; }
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st);
    float a = u_fx_giro * 6.2831853, b = u_fx_angulo * 6.2831853, H = mix(0.008, 0.16, u_fx_espessura * u_fx_espessura), t0 = mix(0.25, 0.5, REC);
    float viva = clamp((1.0 - cos(a) * cos(b)) * 40.0, 0.0, 1.0), m = floor(u_fx_cor * 4.999);   // de frente = a imagem como veio
    vec3 ro = vec3(p * (1.0 - 0.85 * viva), -2.4), rd = normalize(vec3(p * 0.85 * viva, 2.4));
    ro.z -= H * viva;
    mat2 ra = rot(-a), rb = rot(-b);
    ro.yz = rb * ro.yz; rd.yz = rb * rd.yz; ro.xz = ra * ro.xz; rd.xz = ra * rd.xz;
    float tn = (-sign(rd.z) * H - ro.z) / rd.z, tf = (sign(rd.z) * H - ro.z) / rd.z;   // entra e sai da chapa
    vec4 o = vec4(0.0); float x = 0.0;
    vec3 q = ro + rd * tn;
    vec2 s = desasp(q.xy);
    float frente = step(0.0, min(s.x, s.y)) * step(max(s.x, s.y), 1.0);
    vec4 z = A(clamp(s, 0.0, 1.0));
    float f = frente * (REC > 0.5 ? z.a : smoothstep(t0 - 0.15, t0 + 0.2, forma(s)));
    float face = abs(rd.z);
    vec3 fr = z.rgb * mix(1.0, 0.55 + 0.45 * face, viva);
    if (rd.z < 0.0) fr *= 0.8;
    if (m > 3.5) {                                           // raio-x: soma tudo que o olho atravessa
        for (int i = 0; i < 28; i++) { float t = mix(tn, tf, (float(i) + 0.5) / 28.0); vec3 h = ro + rd * t; float d = plano(h.xy); x += step(d, 0.0) * 0.016; }
        x += 0.7 * smoothstep(0.004, 0.0, abs(plano(q.xy))) + 0.5 * smoothstep(0.004, 0.0, abs(plano((ro + rd * tf).xy))); x = min(x, 1.4) * viva;
        o = vec4(mix(vec3(0.05, 0.35, 0.9), vec3(0.85, 1.0, 1.0), smoothstep(0.2, 1.0, x)), clamp(x, 0.0, 1.0));
        o = mix(vec4(c.rgb, c.a), o, viva);
    } else {
        float t = tn, d = 1.0, hit = 0.0;
        if (f < 0.99) for (int i = 0; i < 44; i++) {         // anda por dentro da chapa ate' bater num lado
            d = plano((ro + rd * t).xy);
            if (d < 0.0015) { hit = 1.0; break; }
            t += max(d, 0.0015) / max(length(rd.xy), 0.05);
            if (t > tf) break;
        }
        if (hit > 0.5) {
            vec3 h = ro + rd * t; vec2 e = vec2(0.005, 0.0);
            vec2 n = normalize(vec2(plano(h.xy + e) - plano(h.xy - e), plano(h.xy + e.yx) - plano(h.xy - e.yx)) + 1e-5);
            vec3 N = vec3(n, 0.0); N.xz = N.xz * ra; N.yz = N.yz * rb;   // a luz fica parada, a peca gira
            float l = clamp(0.35 + 0.65 * dot(N, normalize(vec3(-0.45, -0.75, -0.5))), 0.06, 1.0), k = (h.z + H) / (2.0 * H);
            vec4 w = A(clamp(desasp(h.xy - n * 0.008), 0.0, 1.0));
            vec3 L = w.rgb * l * 0.75;
            if (m > 0.5 && m < 1.5) { float g = N.y * 0.6 - N.x * 0.3 + k * 0.25; L = vec3(0.75, 0.82, 0.9) * (0.12 + 0.9 * pow(0.5 + 0.5 * sin(g * 7.0), 2.0)); }
            else if (m > 1.5 && m < 2.5) L = mix(vec3(1.0, 0.75, 0.1), vec3(0.75, 0.0, 0.02), k) * (0.4 + 0.75 * l);
            else if (m > 2.5) { float g = fract(k * 7.0); L = mix(vec3(0.04), mix(vec3(1.0), w.rgb, 0.35) * (0.45 + 0.55 * l), smoothstep(0.42, 0.5, abs(g - 0.5) + 0.1)); }
            o = vec4(L, 1.0);
        }
        o = vec4(mix(o.rgb * o.a, fr, f), max(o.a, f)); o.rgb /= max(o.a, 1e-4);
        o = mix(vec4(c.rgb, c.a), o, viva);
    }
    float op = step(0.98, c.a);
    if (floor(u_fx_fundo * 1.999) < 0.5) op = 1.0;
    gl_FragColor = vec4(mix(o.rgb, o.rgb * o.a, op), mix(o.a, 1.0, op));
}
