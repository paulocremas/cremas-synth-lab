// fx: forca=0.6, velocidade=0.6, angulo=0.25, cor=0
// opcoes: cor=fogo|da imagem
// cat: forma
// anda: velocidade, angulo
// estado: canais=4, passos=1, escala=0.4
// mod: forca=grave
// ATOMOS · Fogo. O claro da imagem pega fogo: as chamas saem dele e sobem. forca = altura das chamas (0 = nada); velocidade = o quanto
// elas tremem; angulo = pra onde o fogo vai (0.25 = cima, 0 = direita); cor = de fogo (vermelho, laranja, branco) ou da própria
// imagem. O desenho fica legível: na frente dele a chama é fraca. limpar = apaga o fogo.

uniform float u_fx_forca, u_fx_angulo, u_fx_cor;

float casa(vec2 i, vec2 n) { return hash(mod(i, n) + 3.0); }
float onda(vec2 p, vec2 n) {                                 // ruido que fecha de n em n casas: o caminho da' a volta sem salto
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(casa(i, n), casa(i + vec2(1.0, 0.0), n), f.x), mix(casa(i + vec2(0.0, 1.0), n), casa(i + 1.0, n), f.x), f.y);
}

void main() {
    vec2 st = uv();
    vec4 c = A(st), e = E(st);
    float l = max(c.r, max(c.g, c.b)) * c.a, claro = smoothstep(0.45, 0.75, l);
    if (u_vista > 0.5) {
        float h = clamp(e.a, 0.0, 1.0);
        vec3 q = clamp(vec3(h * 2.6, h * 2.3 - 0.75, h * 2.6 - 1.75), 0.0, 1.0);
        if (floor(u_fx_cor * 1.999) > 0.5) q = e.rgb / max(max(e.r, max(e.g, e.b)), 1e-3) * (0.2 + 0.75 * h);
        gl_FragColor = vec4(q, smoothstep(0.04, 0.4, h) * (1.0 - 0.94 * smoothstep(0.3, 0.55, l)));
        return;
    }
    float a = u_fx_angulo * 6.2831853;
    vec2 v = vec2(cos(a), -sin(a)), lado = vec2(-v.y, v.x), n = vec2(16.0, 9.0);
    float r1 = onda(st * n - u_anda * n * 2.0, n), r2 = onda(st * n * 3.0 - u_anda * n * 6.0, n * 3.0);
    vec2 d = v * mix(0.12, 0.75, u_fx_forca) * (0.45 + r1) + lado * ((r1 - 0.5) * 0.5 + (r2 - 0.5) * 0.45);   // sobe e se torce
    vec4 o = E(st - d * u_dt * vec2(1.0 / aspecto(), 1.0));
    o.a = o.a * decai(mix(0.06, 0.38, u_fx_forca)) - u_dt * (0.25 + 1.5 * r2 * r2);   // esfria: aos poucos e em buracos
    float brasa = claro * step(0.001, u_fx_forca) * (0.55 + 0.6 * r2);
    if (brasa > o.a) o = vec4(c.rgb, brasa);
    gl_FragColor = vec4(clamp(o.rgb, 0.0, 1.0), clamp(o.a, 0.0, 1.2));
}
