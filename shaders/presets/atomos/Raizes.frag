// fx: forca=0.5, quantos=0.5, espessura=0.4, forma=0.125, cor=0.3
// opcoes: forma=raiz|mofo|cristal|rachadura; cor=da imagem|verde|brasa|branco|preto
// cat: textura
// estado: canais=4, passos=1, fases=16, escala=0.35
// mod: forca=respira
// ATOMOS · Raízes. Alguma coisa cresce pra fora do desenho e se espalha pela tela. forca = até onde já cresceu (0 = nada, 1 = quase tudo);
// subindo ela avança, descendo recolhe, no ritmo de quem mexer. quantos = de poucos ramos largos (0) a uma teia miúda (1); espessura =
// dos ramos; forma = raiz, mofo em manchas, cristal de cacos ou rachadura reta; cor = a do desenho, ou uma própria com a ponta acesa.

uniform float u_fx_forca, u_fx_quantos, u_fx_espessura, u_fx_forma, u_fx_cor;

float sorte1(vec2 i) { return abs(hash(i) * 2.0 - 1.0); }     // dobrado: o arredondamento da placa troca 0 por 1 no hash, e a casa vizinha sairia diferente
float liso(vec2 p) {
    vec2 i = floor(p), f = fract(p), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(sorte1(i), sorte1(i + vec2(1.0, 0.0)), u.x), mix(sorte1(i + vec2(0.0, 1.0)), sorte1(i + 1.0), u.x), u.y);
}

float forma(vec2 q) { vec4 c = A(clamp(q, 0.0, 1.0)); return max(c.r, max(c.g, c.b)) * c.a; }
vec2 cacos(vec2 p) {                                         // x = a distancia ate' a divisa entre dois cacos, y = a sorte do caco
    vec2 g = floor(p), f = p - g, m = vec2(9.0), r = vec2(0.0); float a = 9.0, b = 9.0, s = 0.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 i = vec2(float(x), float(y)), o = i + vec2(hash(g + i), hash(g + i + 31.0)) - f; float d = dot(o, o);
        if (d < a) { b = a; a = d; s = hash(g + i + 77.0); } else if (d < b) b = d;
    }
    return vec2(sqrt(b) - sqrt(a), s);
}
float preco(vec2 p) {                                        // quanto custa crescer por aqui: barato no veio, caro fora dele
    float m = floor(u_fx_forma * 3.999), N = mix(4.0, 13.0, u_fx_quantos), e = mix(0.35, 1.5, u_fx_espessura);
    if (m < 0.5) {
        vec2 q = p * N + (vec2(liso(p * N * 1.7 + 3.0), liso(p * N * 1.7 + 23.0)) - 0.5) * 1.3;
        float a = abs(liso(q) - 0.5) * 2.0, b = abs(liso(q * 2.1 + 40.0) - 0.5) * 2.0;
        return min(mix(0.6, 34.0, smoothstep(0.03 * e, 0.16 * e + 0.02, a)), mix(1.5, 34.0, smoothstep(0.03 * e, 0.13 * e + 0.02, b)));
    }
    if (m < 1.5) { float a = fbm(p * N * 1.6, 0.8); return 0.5 + 60.0 * pow(a, mix(3.0, 5.5, u_fx_espessura)); }
    vec2 k = cacos(p * N * (m < 2.5 ? 1.1 : 0.9));
    if (m < 2.5) return mix(0.5, 8.0 - 4.0 * u_fx_espessura, k.y * k.y);
    return mix(0.6, 22.0, smoothstep(0.03 * e, 0.09 * e + 0.02, k.x));
}

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st), e = E(st);                               // rgb = a cor de onde veio, a = 1 / (1 + quanto custou chegar ate' aqui)
    float l = forma(st);
    if (u_vista < 0.5) {
        if (l > 0.35) { gl_FragColor = vec4(c.rgb, 1.0); return; }
        vec2 d = px(); float w = preco(p) / u_resolution.y, b = 60.0; vec3 cor = e.rgb;
        for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
            if (x == 0 && y == 0) continue;
            vec2 j = vec2(float(x), float(y)), q = st + j * d;
            if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) continue;
            vec4 s = E(q);
            if (s.a < 0.016) continue;
            float t = 1.0 / s.a - 1.0 + w * length(j);       // o vizinho mais barato me alcanca
            if (t < b) { b = t; cor = s.rgb; }
        }
        gl_FragColor = b < 59.0 ? vec4(cor, 1.0 / (1.0 + b)) : vec4(0.0);
        return;
    }
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float t = e.a > 0.016 ? 1.0 / e.a - 1.0 : 60.0, F = u_fx_forca * u_fx_forca * 1.6, w = max(length(vec2(dFdx(t), dFdy(t))), 1e-4);
    float k = smoothstep(w, -w, t - F) * smoothstep(0.0, 0.04, u_fx_forca), x = clamp(t / max(F, 1e-3), 0.0, 1.0), m = floor(u_fx_cor * 4.999), f = floor(u_fx_forma * 3.999);
    float ponta = exp(-(F - t) / max(w * 5.0, 0.035 * F));   // a frente que acabou de crescer
    vec3 b = e.rgb / max(max(e.r, max(e.g, e.b)), 0.3), o = b * mix(0.75, 0.35, x);
    if (m > 0.5) o = m < 1.5 ? mix(vec3(0.35, 0.85, 0.1), vec3(0.02, 0.22, 0.08), x) : m < 2.5 ? mix(vec3(1.0, 0.3, 0.0), vec3(0.45, 0.0, 0.02), x) : vec3(m < 3.5 ? mix(1.0, 0.6, x) : 0.0);
    vec3 vivo = m < 0.5 ? b : m < 1.5 ? vec3(0.85, 1.0, 0.35) : m < 2.5 ? vec3(1.0, 0.85, 0.2) : vec3(m < 3.5 ? 1.0 : 0.0);
    o = mix(o, vivo, clamp(ponta, 0.0, 1.0) * 0.85);
    if (f > 1.5 && f < 2.5) o *= 0.7 + 0.5 * cacos(p * mix(4.0, 13.0, u_fx_quantos) * 1.1).y;
    float des = smoothstep(0.15, 0.4, l); k *= 1.0 - des;
    float al = k + c.a * (1.0 - k);
    gl_FragColor = vec4(clamp(o * k + c.rgb * c.a * (1.0 - k), 0.0, 1.0) / max(al, 1e-4), al);
}
