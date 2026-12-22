// fx: forca=0.35, quantos=0.35, angulo=0.1, modo=0.125
// opcoes: modo=uma pra cada lado|leque|sorteio|abre no meio
// cat: geometria
// mod: forca=pulsa
// ATOMOS · Lâminas. Cortes retos atravessam a imagem e os pedaços escorregam no corte. forca = quanto escorregam (0 = inteira); quantos =
// de 2 a 30 pedaços; angulo = o rumo do corte; modo = um pra cada lado, em leque, cada um num lugar sorteado que troca sozinho, ou
// abrindo do meio pra fora, com vão.

uniform float u_fx_forca, u_fx_quantos, u_fx_angulo, u_fx_modo;

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float a = u_fx_angulo * 6.2831853, m = floor(u_fx_modo * 3.999), n = floor(mix(2.0, 30.99, u_fx_quantos * u_fx_quantos)), f = u_fx_forca;
    vec2 v = vec2(cos(a), -sin(a)), u = vec2(-v.y, v.x);     // v = ao longo do corte, u = de um corte pro outro
    float C = abs(u.x) * aspecto() * 0.5 + abs(u.y) * 0.5, x = dot(p, u);
    float w = 2.0 * C / n, al = 1.0;
    if (m > 2.5) {                                           // abre: cada pedaco se afasta do meio
        float k = 1.0 + f * 1.2, i = floor(x / (w * k) + n * 0.5), z = (i + 0.5 - n * 0.5) * w;
        float dx = x - z * k;
        al = smoothstep(w * 0.5 + 0.7 / u_resolution.y, w * 0.5 - 0.7 / u_resolution.y, abs(dx));
        p = v * dot(p, v) + u * (z + dx);
    } else {
        float i = floor(x / w + n * 0.5), s;
        if (m < 0.5) s = mod(i, 2.0) < 0.5 ? 1.0 : -1.0;
        else if (m < 1.5) s = (i + 0.5 - n * 0.5) / max(n * 0.5, 1.0) * 1.6;
        else s = (hash(vec2(i, floor(mod(u_time, 3600.0) * 6.0))) - 0.5) * 2.5;
        p -= v * s * f * f * 0.8;
    }
    vec2 q = desasp(p);
    vec4 o = A(clamp(q, 0.0, 1.0));
    float d = step(0.0, min(q.x, q.y)) * step(max(q.x, q.y), 1.0) * al;
    float op = step(0.98, c.a);                              // num quadro sem recorte, o vao e' preto; num PNG, transparente
    o.rgb *= mix(1.0, d, op); o.a = mix(o.a * d, 1.0, op);
    gl_FragColor = o;
}
