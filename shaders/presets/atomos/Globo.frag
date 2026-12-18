// fx: forca=1, giro=0, angulo=0.56, forma=0, fundo=0
// opcoes: forma=bola|anel; fundo=preto|transparente
// cat: geometria
// bipolar: angulo
// volta: giro
// mod: giro=anda
// ATOMOS · Globo. A imagem embrulha uma bola ou um anel que gira no espaço; onde ela é transparente se vê o lado de trás. forca = de
// plana (0 = nada) a embrulhada (1); giro = quanto girou (a volta fecha: um alterador com a tecla ∞ gira sem parar); angulo =
// inclina pra frente ou pra trás (0.5 = reto); forma = bola (globo) ou anel (carrossel de cópias); fundo = preto ou transparente em volta.

uniform float u_fx_forca, u_fx_giro, u_fx_angulo, u_fx_forma, u_fx_fundo;

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 cru = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = cru; return; }
    float f = u_fx_forca, D = 2.6, W = aspecto(), an = floor(u_fx_forma * 1.999);
    float R = an > 0.5 ? 1.0 : 0.95, n = an > 0.5 ? 3.0 : 2.0;   // n = copias na volta toda
    float S = mix(1.0, an > 0.5 ? 1.55 : 2.1, f);            // a camera se afasta enquanto embrulha
    mat2 I = rot((u_fx_angulo - 0.5) * 3.1415927 * f);
    vec3 o = vec3(0.0, 0.0, -D - R), d = normalize(vec3(p * S, D + R * 0.5));
    o.yz = I * o.yz; d.yz = I * d.yz;
    float a = an > 0.5 ? dot(d.xz, d.xz) : 1.0, b = an > 0.5 ? dot(o.xz, d.xz) : dot(o, d);
    float c = (an > 0.5 ? dot(o.xz, o.xz) : dot(o, o)) - R * R, h = b * b - a * c, al = 0.0;
    vec3 cor = vec3(0.0);
    float beira = clamp((R - sqrt(max(R * R - h / a, 0.0))) * u_resolution.y / S, 0.0, 1.0);   // beirada lisa, de 1 pixel
    if (h > 0.0) for (int i = 0; i < 2; i++) {               // a face da frente, depois a de tras
        vec3 x = o + d * ((i == 0 ? -b - sqrt(h) : -b + sqrt(h)) / a);
        float g = atan(x.x, -x.z) / 6.2831853, H = 6.2831853 * R / (n * W);   // H = altura da copia sem esticar
        vec2 q = vec2(g * n + 0.5 + u_fx_giro * n, 0.5 + (an > 0.5 ? x.y / H : asin(clamp(x.y / R, -1.0, 1.0)) / 2.1));
        float v = 1.0;
        if (an > 0.5) v = clamp((0.5 - abs(q.y - 0.5)) * H * u_resolution.y / S + 0.5, 0.0, 1.0);
        q = vec2(fract(q.x), abs(mod(q.y + 1.0, 2.0) - 1.0));
        vec4 s = A(mix(st, q, i == 0 ? smoothstep(0.0, 1.0, f) : 1.0));
        float lz = i == 0 ? 0.45 + 0.55 * smoothstep(-0.2, 0.9, -x.z / R) : 0.4;   // o lado de tras e' escuro
        float k = s.a * v * beira * (i == 0 ? 1.0 : smoothstep(0.1, 0.6, f)) * (1.0 - al);
        cor += s.rgb * mix(1.0, lz, f) * k; al += k;
    }
    float m = smoothstep(0.0, 0.25, f);                      // sai da imagem plana sem pular
    cor = mix(cru.rgb * cru.a, cor, m); al = mix(cru.a, al, m);
    if (floor(u_fx_fundo * 1.999) < 0.5) al = max(al, cru.a);   // preto so' onde ja' havia imagem
    gl_FragColor = vec4(cor / max(al, 1e-4), al);
}
