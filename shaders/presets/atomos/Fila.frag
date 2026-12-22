// fx: forca=0.5, angulo=0.66, tamanho=0.4, forma=0.17, cor=0.3
// opcoes: forma=reta|cobra|leque; cor=da imagem|arco-íris|brasa|listrado
// cat: geometria
// volta: angulo
// bipolar: tamanho
// mod: forca=pulsa
// ATOMOS · Fila. Dezenas de cópias saem de trás do desenho, uma atrás da outra, como letra de cartaz dos anos 70. forca = até onde a fila
// vai (0 = nada); angulo = pra onde (a volta fecha: com a tecla ∞ ela roda); tamanho = as de trás menores (abaixo do meio), iguais (no
// meio) ou maiores; forma = reta, cobra que se mexe ou leque que gira; cor = a do desenho, escurecendo, ou uma por cópia.

uniform float u_fx_forca, u_fx_angulo, u_fx_tamanho, u_fx_forma, u_fx_cor;

vec3 arco(float i) {                                         // tinta de cartaz: chapada, sem virar RGB puro
    return i < 1.0 ? vec3(0.95, 0.12, 0.16) : i < 2.0 ? vec3(1.0, 0.47, 0.06) : i < 3.0 ? vec3(1.0, 0.84, 0.12) : i < 4.0 ? vec3(0.1, 0.68, 0.36) : i < 5.0 ? vec3(0.1, 0.38, 0.9) : vec3(0.5, 0.14, 0.68);
}

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float a = u_fx_angulo * 6.2831853, fm = floor(u_fx_forma * 2.999), m = floor(u_fx_cor * 3.999), T = mod(u_time, 3600.0);
    float z = (u_fx_tamanho - 0.5) * 2.0, L = u_fx_forca * 0.75;
    vec2 v = vec2(cos(a), -sin(a)), l = vec2(-v.y, v.x);
    float rec = step(min(min(A(vec2(0.003, 0.01)).a, A(vec2(0.997, 0.01)).a), min(A(vec2(0.003, 0.99)).a, A(vec2(0.997, 0.99)).a)), 0.5);
    vec4 o = vec4(0.0);
    for (int i = 0; i < 30; i++) {                           // da frente pra tras: a primeira que cobre, manda
        float k = float(i) / 29.0;
        vec2 q = p - v * L * k;
        if (fm > 0.5 && fm < 1.5) q -= l * sin(k * 7.0 - T * 2.5) * 0.11 * k * smoothstep(0.0, 0.3, u_fx_forca);
        if (fm > 1.5) q = rot((k * 1.6 + 0.25 * sin(T * 1.3) * k) * u_fx_forca) * q;
        q = desasp(q / max(1.0 + z * k * 0.9 * min(u_fx_forca * 2.0, 1.0), 0.05));
        if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) continue;
        vec4 s = A(q);
        float g = s.a * mix(smoothstep(0.15, 0.4, max(s.r, max(s.g, s.b))), 1.0, rec);
        if (i > 0) {
            float lz = max(s.r, max(s.g, s.b));
            if (m < 0.5) s.rgb *= mix(0.8, 0.12, k) * (mod(float(i), 2.0) < 0.5 ? 1.0 : 0.62);
            else if (m < 1.5) s.rgb = mix(0.35, 1.0, lz) * arco(mod(float(i) * 0.4 - T * 2.0, 6.0));
            else if (m < 2.5) { float b = fract(k * 2.0 - T * 0.35); b = abs(b * 2.0 - 1.0); s.rgb = mix(0.4, 1.0, lz) * clamp(vec3(0.25 + b * 1.6, b * 1.5 - 0.45, b * 1.2 - 1.0), 0.0, 1.0); }
            else s.rgb = vec3(mod(float(i) + floor(T * 6.0), 4.0) < 1.5 ? 1.0 : 0.0);
        }
        o += vec4(s.rgb, 1.0) * g * (1.0 - o.a);
        if (o.a > 0.995) break;
    }
    float e = smoothstep(0.0, 0.03, u_fx_forca);             // atras da fila, o fundo que ja' estava
    o += vec4(c.rgb, 1.0) * c.a * (1.0 - o.a);
    vec4 r = mix(vec4(c.rgb * c.a, c.a), o, e);
    gl_FragColor = vec4(r.rgb / max(r.a, 1e-4), r.a);
}
