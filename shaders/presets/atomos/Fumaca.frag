// fx: forca=0.6, tamanho=0.5, velocidade=0.3, angulo=0.25, cor=0.3, desenho=0.17
// opcoes: cor=da imagem|brasa|ácido|gelo|tinta no papel; desenho=por cima|some|só a beirada
// cat: textura
// anda: velocidade, angulo
// estado: canais=4, passos=1, escala=0.5
// mod: forca=pulsa
// ATOMOS · Fumaça. O desenho solta fumaça que se enrola em redemoinhos, sem precisar de nada se mexendo. forca = quanto ela dura e se
// espalha (0 = nada); tamanho = dos redemoinhos; velocidade e angulo = o vento; cor = a da imagem, ou chapada em poucos tons, como
// serigrafia: brasa, ácido, gelo ou tinta no papel; desenho = por cima, escondido, ou só a beirada dele fumega. limpar = apaga.

uniform float u_fx_forca, u_fx_tamanho, u_fx_velocidade, u_fx_angulo, u_fx_cor, u_fx_desenho;

float casa(vec2 i, vec2 n) { return abs(hash(mod(i, n) + 3.0) * 2.0 - 1.0); }
float onda(vec2 p, vec2 n) {                                 // ruido que fecha de n em n casas: o vento da' a volta sem salto
    vec2 i = floor(p), f = fract(p); f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(casa(i, n), casa(i + vec2(1.0, 0.0), n), f.x), mix(casa(i + vec2(0.0, 1.0), n), casa(i + 1.0, n), f.x), f.y);
}
float forma(vec2 q) { vec4 c = A(clamp(q, 0.0, 1.0)); return max(c.r, max(c.g, c.b)) * c.a; }
float corr(vec2 q, vec2 n) { return onda(q * n + u_anda * n, n) + 0.5 * onda(q * n * 2.0 - u_anda * n * 2.0 + 0.5, n * 2.0) + 0.22 * onda(q * n * 4.0 + u_anda.yx * n * 4.0, n * 4.0); }
vec3 tom(float i) {                                          // 5 tintas chapadas: fundo, 3 de fumaca, desenho
    float m = floor(u_fx_cor * 4.999);
    if (m < 1.5) return i < 0.5 ? vec3(1.0, 0.39, 0.0) : i < 1.5 ? vec3(1.0, 0.62, 0.0) : i < 2.5 ? vec3(1.0, 0.92, 0.1) : i < 3.5 ? vec3(0.1, 0.0, 0.0) : vec3(0.98, 0.0, 0.0);
    if (m < 2.5) return i < 0.5 ? vec3(0.12, 0.0, 0.28) : i < 1.5 ? vec3(0.45, 0.0, 0.75) : i < 2.5 ? vec3(1.0, 0.0, 0.55) : i < 3.5 ? vec3(0.0, 0.95, 0.8) : vec3(0.85, 1.0, 0.0);
    if (m < 3.5) return i < 0.5 ? vec3(0.01, 0.05, 0.22) : i < 1.5 ? vec3(0.03, 0.2, 0.6) : i < 2.5 ? vec3(0.1, 0.55, 0.95) : i < 3.5 ? vec3(0.6, 0.92, 1.0) : vec3(1.0);
    return i < 0.5 ? vec3(0.93, 0.89, 0.8) : i < 1.5 ? vec3(0.7, 0.66, 0.6) : i < 2.5 ? vec3(0.42, 0.39, 0.38) : i < 3.5 ? vec3(0.16, 0.14, 0.16) : vec3(0.02);
}

void main() {
    vec2 st = uv();
    vec4 c = A(st), e = E(st);
    float l = forma(st), ds = floor(u_fx_desenho * 2.999);
    if (u_vista < 0.5) {
        vec2 n = floor(mix(vec2(16.0, 9.0), vec2(4.0, 2.0), sqrt(u_fx_tamanho)) + 0.5), h = vec2(0.004, 0.0);
        vec2 v = vec2(corr(st + h.yx, n) - corr(st - h.yx, n), -(corr(st + h, n) - corr(st - h, n)) / aspecto()) / 0.008;   // gira sem fonte nem ralo
        v *= mix(0.05, 0.2, u_fx_forca) / length(n) * 2.6;
        float a = u_fx_angulo * 6.2831853;
        v += vec2(cos(a), -sin(a)) * u_fx_velocidade * u_fx_velocidade * 0.45;
        vec2 q = st - v * u_dt * vec2(1.0 / aspecto(), 1.0), d = px();
        vec4 o = E(q);
        o = mix(o, (E(q + vec2(d.x, 0.0)) + E(q - vec2(d.x, 0.0)) + E(q + vec2(0.0, d.y)) + E(q - vec2(0.0, d.y))) * 0.25, 0.04);
        o.a = max(o.a * decai(mix(0.08, 2.2, u_fx_forca * u_fx_forca)) - u_dt * 0.02, 0.0);
        float fonte = smoothstep(0.2, 0.5, l);
        if (ds > 1.5) { vec2 g = vec2(0.006 / aspecto(), 0.006); fonte *= 1.0 - min(min(forma(st + vec2(g.x, 0.0)), forma(st - vec2(g.x, 0.0))), min(forma(st + vec2(0.0, g.y)), forma(st - vec2(0.0, g.y)))); }
        fonte *= step(0.001, u_fx_forca);
        if (fonte > o.a) o = vec4(c.rgb, mix(o.a, fonte, 0.6));
        gl_FragColor = clamp(o, 0.0, 1.0);
        return;
    }
    float f = smoothstep(0.0, 0.06, u_fx_forca), x = clamp(e.a, 0.0, 1.0), des = ds < 0.5 ? smoothstep(0.2, 0.4, l) : 0.0;
    if (floor(u_fx_cor * 4.999) < 0.5) {                     // da imagem: luz que soma por baixo do desenho
        vec3 k = e.rgb * x * x * (0.35 + 0.65 * x); float al = max(c.a, x);
        vec3 o = mix(k, c.rgb * c.a, ds < 0.5 ? max(des, 0.0) : 0.0);
        al = ds < 0.5 ? al : max(x, step(0.98, c.a));
        gl_FragColor = vec4(mix(c.rgb * c.a, o, f) / max(mix(c.a, al, f), 1e-4), mix(c.a, al, f));
        return;
    }
    float w = length(vec2(dFdx(x), dFdy(x))) * 0.8 + 1e-3;
    vec3 o = tom(0.0);
    o = mix(o, tom(1.0), smoothstep(-w, w, x - 0.1)); o = mix(o, tom(2.0), smoothstep(-w, w, x - 0.3)); o = mix(o, tom(3.0), smoothstep(-w, w, x - 0.62) );
    if (ds > 0.5) o = mix(o, tom(4.0), smoothstep(-w, w, x - 0.82));
    o = mix(o, tom(4.0), des);
    float al = mix(c.a, 1.0, f);
    gl_FragColor = vec4(mix(c.rgb * c.a, o, f) / max(al, 1e-4), al);
}
