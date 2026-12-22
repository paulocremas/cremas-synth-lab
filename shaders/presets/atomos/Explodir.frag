// fx: forca=0.25, quantos=0.4, giro=0.5, fundo=0.25
// opcoes: fundo=preto|transparente
// cat: geometria
// mod: forca=pulsa
// ATOMOS · Explodir. A imagem estoura em cacos que voam do centro, rodando no ar. forca = o instante da explosão (0 = inteira, 1 = já
// sumiu tudo; voltando a zero, ela se monta de novo); quantos = de poucos cacos grandes (0) a muitos (1); giro = quanto eles rodam.

uniform float u_fx_forca, u_fx_quantos, u_fx_giro, u_fx_fundo;

vec2 quina(vec2 i) { return i + (vec2(hash(i + 3.0), hash(i + 41.0)) - 0.5) * 0.6; }
float beira(vec2 p, vec2 a, vec2 b) { vec2 d = b - a; return (d.x * (p.y - a.y) - d.y * (p.x - a.x)) / max(length(d), 1e-5); }

void main() {
    vec2 st = uv();
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float N = floor(mix(3.0, 15.0, u_fx_quantos)), e = pow(u_fx_forca, 1.7) * 2.6, some = 1.0 - smoothstep(0.6, 1.0, u_fx_forca);
    vec2 p = asp(st);
    float R = length(p), b = 0.25 + e - R, r = 0.5 * (sqrt(b * b + R) - b);   // de onde veio quem esta' aqui: r + e r / (r + 0.25) = R
    vec2 g = floor(p * r / max(R, 1e-4) * N), q1 = vec2(0.0), q2 = vec2(0.0);
    vec3 t1 = vec3(-1.0, 0.0, 0.0), t2 = t1;                 // os 2 cacos mais na frente: ordem, cobertura, luz
    float folga = 1.5 - smoothstep(0.0, 0.06, u_fx_forca);
    for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) {
        vec2 i = g + vec2(float(x), float(y)), z = (i + 0.5) / N;
        float lz = e / (length(z) + 0.25);                   // longe demais pra chegar aqui: fora, antes da conta cara
        if (length(p - z * (1.0 + lz)) * N > 0.95 * (1.0 + 0.5 * min(e, 1.5)) * some + 0.85 * min(e, 1.0) + 0.45 * lz + 0.1) continue;
        vec2 v00 = quina(i), v11 = quina(i + 1.0);
        for (int k = 0; k < 2; k++) {
            vec2 v = k == 0 ? quina(i + vec2(1.0, 0.0)) : v11, u = k == 0 ? v11 : quina(i + vec2(0.0, 1.0));
            vec2 m = (v00 + v + u) / 3.0, s = i + float(k) * 57.0;
            float h = hash(s + 11.0), h2 = hash(s + 23.0), h3 = hash(s + 71.0);
            vec2 o = m / N; o *= 1.0 + e / (length(o) + 0.25);
            o += (vec2(h, h2) - 0.5) * min(e, 1.0) * 1.2 / N;
            float esc = (1.0 + 0.5 * h3 * min(e, 1.5)) * some;
            if (esc < 0.02) continue;
            vec2 q = rot((h - 0.5) * 5.0 * u_fx_giro * min(e, 2.0)) * (p - o) / esc * N;
            float w = (h2 - 0.5) * 9.0 * u_fx_giro * e, co = cos(w), ei = h3 * 6.2831853, ac = max(abs(co), 0.04);
            vec2 a = vec2(cos(ei), sin(ei)), n = vec2(-a.y, a.x);
            q = a * dot(q, a) + n * dot(q, n) / (co < 0.0 ? -ac : ac) + m;
            float d = min(beira(q, v00, v), min(beira(q, v, u), beira(q, u, v00)));
            float cob = clamp(d * esc * ac / N * u_resolution.y + folga, 0.0, 1.0);
            if (cob <= 0.0) continue;
            float lu = mix(1.0, 0.3 + 0.7 * abs(co), min(e * 3.0, 1.0)) * (co < 0.0 ? 0.7 : 1.0) + 0.9 * pow(abs(sin(w * 0.5 + h * 3.0)), 24.0) * min(e, 1.0);
            vec3 t = vec3(h + 0.5 * h3, cob, lu);
            if (t.x > t1.x) { t2 = t1; q2 = q1; t1 = t; q1 = q; } else if (t.x > t2.x) { t2 = t; q2 = q; }
        }
    }
    vec4 f = Am(clamp(desasp(q1 / N), 0.0, 1.0)) * t1.y, a = Am(clamp(desasp(q2 / N), 0.0, 1.0)) * t2.y;
    f.rgb = min(f.rgb * t1.z, f.a); a.rgb = min(a.rgb * t2.z, a.a);
    f += a * (1.0 - t1.y);
    f.a = min(f.a, 1.0);
    f.rgb /= max(f.a, 1e-4);
    if (floor(u_fx_fundo * 1.999) < 0.5) { float al = max(f.a, c.a); f.rgb *= f.a / max(al, 1e-4); f.a = al; }
    gl_FragColor = f;
}
