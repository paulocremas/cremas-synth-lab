// fx: forca=1, tamanho=0.4
// cat: textura
// mod: tamanho=respira
// ATOMOS · Bordado. A imagem costurada em linha, como remendo de jaqueta: cada cor tem os pontos deitados pra um lado e a luz corre no
// fio. forca = quanto (0 = nada); tamanho = de ponto miúdo (0) a lã grossa (1).

uniform float u_fx_forca, u_fx_tamanho;

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float b = mix(0.005, 0.018, u_fx_tamanho), L = 4.5, w = 1.0 / (b * u_resolution.y), al = 0.0;   // b = largura do fio, L = comprimento em fios
    float te = 0.5 + 0.5 * sin(p.x / b * 6.2831853) * sin(p.y / b * 6.2831853);                        // o pano por baixo
    vec4 f = Am(st); f.rgb *= 0.35 + 0.2 * te;
    vec3 cor = f.rgb;
    for (int k = 0; k < 3; k++) {                            // uma camada cheia e, por cima, duas que so' pegam certas cores
        float a = 0.5 + float(k) * 1.0471976, K = float(k);
        vec2 d = vec2(cos(a), sin(a)), n = vec2(-d.y, d.x);
        float v = dot(p, n) / b, j = floor(v), y = fract(v) - 0.5, h = hash(vec2(j, K));
        float u = dot(p, d) / (b * L) + h, i = floor(u), x = fract(u) - 0.5;
        float ux = (floor(u * 4.0) + 0.5) / 4.0;             // a cor e' lida no MEIO do fio, em quartos de ponto: a beirada sai costurada
        vec4 s = Am(clamp(desasp(d * (ux - h) * b * L + n * (j + 0.5) * b), 0.0, 1.0));
        float l = max(s.r, max(s.g, s.b));
        vec3 t = s.rgb / max(l, 1e-3);
        float qual = mod(floor(l * 2.0 + 0.5) + floor(t.r * 2.0 + 0.5) + floor(t.b * 2.0 + 0.5) * 2.0, 3.0);   // a cor escolhe o angulo
        if (l < 0.06 || (k > 0 && abs(qual - K) > 0.5)) continue;
        float r = 0.52 - 0.2 * pow(abs(x) * 2.0, 6.0);       // o ponto afina e afunda nas pontas
        float q = clamp((r - abs(y)) / w + 0.5, 0.0, 1.0);
        float luz = 0.3 + 0.75 * sqrt(max(1.0 - pow(y / r, 2.0), 0.0)) * (0.55 + 0.45 * (1.0 - pow(abs(x) * 2.0, 3.0)));
        luz *= 0.88 + 0.24 * hash(vec2(i, j + K * 50.0));
        luz += 0.16 * pow(max(1.0 - abs(y - 0.15) * 4.0, 0.0), 2.0) * (1.0 - 4.0 * x * x);
        cor = mix(cor, s.rgb * luz, q); al = max(al, q * s.a);
    }
    al = max(al, c.a);
    vec3 o = cor / max(al, 1e-4);
    gl_FragColor = vec4(mix(c.rgb, clamp(o, 0.0, 1.0), u_fx_forca), mix(c.a, al, u_fx_forca));
}
