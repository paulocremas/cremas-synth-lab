// fx: forca=0.45, tamanho=0.5, brasa=0.5, fundo=0.17
// opcoes: fundo=preto|transparente|entrada B
// cat: textura
// in: src
// B: o que aparece no buraco
// mod: forca=respira
// ATOMOS · Queimar. A imagem queima como papel: buracos abrem, a beirada fica em brasa e o papel em volta escurece. forca = quanto já
// queimou (0 = inteira, 1 = só cinza); tamanho = de muitos furinhos (0) a poucos buracos grandes (1); brasa = o quanto a beirada acende;
// fundo = o que se vê pelo buraco.

uniform float u_fx_forca, u_fx_tamanho, u_fx_brasa, u_fx_fundo;

void main() {
    vec2 st = uv();
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    vec2 p = asp(st);
    float z = mix(9.0, 1.8, sqrt(u_fx_tamanho)), t = mod(u_time, 600.0);
    float f = (fbm(p * z + 5.0, 1.0) - 0.2) / 0.6 + (noise(p * 34.0) - 0.5) * 0.07 + (noise(p * 90.0) - 0.5) * 0.03;
    f += (noise(vec2(p.x * 6.0 + t * 0.7, p.y * 6.0 - t * 0.5)) - 0.5) * 0.035;   // o fogo nao para quieto
    float d = f - mix(-0.22, 1.2, u_fx_forca);               // > 0 = ainda ha' papel
    float k = mix(1.4, 0.8, u_fx_tamanho);
    float vivo = 0.55 + 0.9 * noise(p * 22.0 + vec2(t * 1.9, -t * 2.7));
    vec3 papel = mix(c.rgb * vec3(0.5, 0.3, 0.16), c.rgb, smoothstep(0.03, 0.15, d * k));   // torrado
    papel *= smoothstep(0.002, 0.05, d * k);                // carvao
    float linha = exp(-abs(d * k - 0.008) * 130.0), halo = exp(-max(d, 0.0) * k * 38.0);
    vec3 fogo = (vec3(1.0, 0.82, 0.45) * linha * 1.5 + vec3(1.0, 0.26, 0.03) * halo * 0.75) * vivo * u_fx_brasa * 2.0;
    float ha = smoothstep(-0.012, 0.0, d * k);
    float cinza = exp(min(d, 0.0) * 16.0) * smoothstep(0.66, 0.9, noise(rot(0.6) * p * 170.0)) * noise(rot(1.1) * p * 47.0) * vivo * u_fx_brasa * (1.0 - ha);
    vec3 cor = clamp(papel + fogo, 0.0, 1.0) * ha;
    float m = floor(u_fx_fundo * 2.999);
    vec4 b = m > 1.5 ? B(st) : vec4(0.0, 0.0, 0.0, m < 0.5 ? c.a : 0.0);
    float luz = clamp(cinza + (1.0 - ha) * linha, 0.0, 1.0) * c.a;
    vec4 o = vec4(cor * c.a * ha, c.a * ha) + vec4(b.rgb * b.a, b.a) * (1.0 - c.a * ha);
    o.rgb += vec3(1.0, 0.4, 0.08) * luz; o.a = max(o.a, luz);
    gl_FragColor = vec4(clamp(o.rgb / max(o.a, 1e-4), 0.0, 1.0), o.a);
}
