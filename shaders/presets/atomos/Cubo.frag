// fx: forca=0.6, giro=0.1, angulo=0.07, forma=0.25, fundo=0.25
// opcoes: forma=caixa|cubo; fundo=preto|transparente
// cat: geometria
// volta: giro, angulo
// mod: giro=anda
// ATOMOS · Cubo. A imagem em todas as faces de uma caixa que gira no espaço; onde ela é transparente se vê o lado de trás. forca = quanto
// a caixa se afasta (0 = a face da frente enche a tela: nada muda); giro = pra que lado está virada; angulo = quanto tomba (nos dois a volta
// fecha: com a tecla ∞ não para); forma = caixa (a imagem inteira em cada face) ou cubo (corta os lados).

uniform float u_fx_forca, u_fx_giro, u_fx_angulo, u_fx_forma, u_fx_fundo;

vec4 face(vec3 h, vec3 n, vec3 T, float W) {
    vec2 q;
    if (abs(n.y) > 0.5) q = vec2(h.x, h.z * n.y) / T.xz;     // tampa e fundo
    else if (abs(n.x) > 0.5) q = vec2(h.z * n.x, h.y) / T.zy;
    else q = vec2(-h.x * n.z, h.y) / T.xy;
    vec2 u = q * 0.5 + 0.5;
    if (T.x < W * 0.49) u.x = 0.5 + (u.x - 0.5) / W;
    else if (abs(n.y) > 0.5) u.y = 0.5 + (u.y - 0.5) * 1.0;
    vec4 c = Am(clamp(u, 0.0, 1.0));
    vec2 e = (1.0 - abs(q)) * vec2(abs(n.x) > 0.5 ? T.z : T.x, abs(n.y) > 0.5 ? T.z : T.y);
    float fio = smoothstep(0.006, 0.002, min(e.x, e.y)) * 0.6 * smoothstep(0.0, 0.25, u_fx_forca);
    return vec4(max(c.rgb, vec3(fio)), max(c.a, fio));
}

void main() {
    vec2 st = uv();
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float W = aspecto(), F = 1.4, solta = smoothstep(0.0, 0.3, u_fx_forca);
    vec3 T = floor(u_fx_forma * 1.999) < 0.5 ? vec3(W * 0.5, 0.5, W * 0.5) : vec3(0.5);
    float a = (fract(u_fx_giro + 0.5) - 0.5) * 6.2831853 * solta, b = (fract(u_fx_angulo + 0.5) - 0.5) * 6.2831853 * solta;
    vec4 som = vec4(0.0);
    for (int s = 0; s < 4; s++) {                            // 4 pontos no pixel: a quina da caixa sem serrilha
        float k = float(s);
        vec2 p = asp(st + (vec2(fract(k * 0.5 + 0.25), (k + 0.5) / 4.0) - 0.5) * px());
        vec3 o = vec3(0.0, 0.0, -F - T.z - u_fx_forca * u_fx_forca * 3.2 * (T.z + 0.3)), d = vec3(p, F);
        o.yz = rot(b) * o.yz; d.yz = rot(b) * d.yz;
        o.xz = rot(a) * o.xz; d.xz = rot(a) * d.xz;
        d += vec3(equal(d, vec3(0.0))) * 1e-5;
        vec3 i = -o / d, r = abs(T / d), t0 = i - r, t1 = i + r;
        float n = max(t0.x, max(t0.y, t0.z)), f = min(t1.x, min(t1.y, t1.z));
        if (n > f || f < 0.0) continue;
        vec3 nn = -sign(d) * step(t0.yzx, t0.xyz) * step(t0.zxy, t0.xyz), nf = sign(d) * step(t1.xyz, t1.yzx) * step(t1.xyz, t1.zxy);
        vec4 q = face(o + d * n, nn, T, W);
        float luz = mix(1.0, 0.55 + 0.5 * abs(dot(normalize(d), nn)), solta);
        q.rgb *= luz;
        if (q.a < 0.99) {
            vec4 z = face(o + d * f, nf, T, W); z.rgb *= 0.38;
            q += z * (1.0 - q.a);
        }
        som += q;
    }
    som /= 4.0;
    vec4 o = vec4(som.rgb / max(som.a, 1e-4), som.a);
    if (floor(u_fx_fundo * 1.999) < 0.5) { float al = max(o.a, c.a); o.rgb *= o.a / max(al, 1e-4); o.a = al; }
    gl_FragColor = o;
}
