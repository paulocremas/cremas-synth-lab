// fx: forca=0.5, tamanho=0.5, rastro=0.5, modo=0.125
// opcoes: modo=incha|balança|torce|amassa
// cat: distorcao
// estado: canais=4, passos=4, escala=0.12
// mod: forca=pulsa
// ATOMOS · Gelatina. A imagem é mole: leva um empurrão, passa do ponto e fica balançando até parar. forca = o empurrão (0 = parada); é
// quando ela MUDA que tudo treme: ligue um botão, o bumbo ou a caixa. tamanho = de tremida miúda (0) a um bloco só (1); rastro = quanto
// tempo balança; modo = incha do meio, balança presa no chão, torce ou amassa em calombos. limpar = para na hora.

uniform float u_fx_forca, u_fx_tamanho, u_fx_rastro, u_fx_modo;

float sorte1(vec2 i) { return abs(hash(i) * 2.0 - 1.0); }     // dobrado: o arredondamento da placa troca 0 por 1 no hash, e a casa vizinha sairia diferente
float liso(vec2 p) {
    vec2 i = floor(p), f = fract(p), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(sorte1(i), sorte1(i + vec2(1.0, 0.0)), u.x), mix(sorte1(i + vec2(0.0, 1.0)), sorte1(i + 1.0), u.x), u.y);
}

vec2 alvo(vec2 p) {                                          // onde cada ponto quer ficar com esta forca
    float m = floor(u_fx_modo * 3.999), f = u_fx_forca; vec2 k = p * mix(9.0, 2.0, u_fx_tamanho);
    vec2 r = vec2(liso(k + 7.0), liso(k + 37.0)) - 0.5;
    if (m < 0.5) return -p * f * 0.75 * exp(-dot(p, p) * 3.0) + r * f * 0.05;
    if (m < 1.5) return vec2((p.y - 0.45) * (0.75 + r.x), r.y * 0.08) * f * 0.55;
    if (m < 2.5) return (rot(-f * 1.5 * exp(-dot(p, p) * mix(6.0, 1.5, u_fx_tamanho))) * p - p) * 0.9;
    return r * f * mix(0.2, 0.42, u_fx_tamanho);
}

void main() {
    vec2 st = uv();
    vec4 e = E(st);                                          // xy = onde o ponto esta', zw = a rapidez dele
    if (u_vista < 0.5) {
        vec2 d = px(), p = asp(st);
        vec2 viz = (E(st + vec2(d.x, 0.0)).xy + E(st - vec2(d.x, 0.0)).xy + E(st + vec2(0.0, d.y)).xy + E(st - vec2(0.0, d.y)).xy) * 0.25;
        float w = mix(22.0, 11.0, u_fx_tamanho) * (0.85 + 0.3 * liso(p * 3.0 + 90.0));   // cada pedaco balanca no tempo dele
        vec2 f = (alvo(p) - e.xy) * w * w + (viz - e.xy) * 2600.0;   // a mola, e o vizinho que puxa: o tremor anda
        vec2 v = (e.zw + f * u_dt) * decai(mix(0.04, 0.7, u_fx_rastro));
        gl_FragColor = vec4(clamp(e.xy + v * u_dt, -1.0, 1.0), clamp(v, -40.0, 40.0));
        return;
    }
    vec2 d = e.xy * vec2(1.0 / aspecto(), 1.0), q = st + d;
    vec4 c = A(st), o = A(clamp(q, 0.0, 1.0));
    float dentro = step(0.0, min(q.x, q.y)) * step(max(q.x, q.y), 1.0);
    vec2 h = vec2(0.02, 0.0);
    float luz = (E(st + h).x - E(st - h).x) + (E(st + h.yx).y - E(st - h.yx).y);   // onde ela estica fica mais clara
    o.rgb *= (1.0 + clamp(luz * 1.4, -0.35, 0.35)) * mix(1.0, dentro, step(0.98, c.a));
    o.a = mix(o.a * dentro, 1.0, step(0.98, c.a));
    gl_FragColor = vec4(clamp(o.rgb, 0.0, 1.0), o.a);
}
