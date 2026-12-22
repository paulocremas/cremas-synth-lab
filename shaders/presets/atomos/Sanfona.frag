// fx: forca=0.5, quantos=0.35, angulo=0, modo=0.17
// opcoes: modo=dobra|onda|degrau
// cat: geometria
// mod: forca=respira
// ATOMOS · Sanfona. A imagem dobra como leque de papel: encolhe, e cada face pega a luz de um jeito. forca = quanto fechou (0 = lisa, 1 =
// quase toda fechada); quantos = de 3 a 40 dobras; angulo = pra que lado ela fecha; modo = dobra viva, onda redonda ou degraus.

uniform float u_fx_forca, u_fx_quantos, u_fx_angulo, u_fx_modo;

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    float a = u_fx_angulo * 6.2831853, f = u_fx_forca, m = floor(u_fx_modo * 2.999), n = floor(mix(3.0, 40.99, u_fx_quantos * u_fx_quantos));
    vec2 v = vec2(cos(a), -sin(a)), u = vec2(-v.y, v.x);
    float C = abs(v.x) * aspecto() * 0.5 + abs(v.y) * 0.5, enc = mix(1.0, 0.28, f), w = 2.0 * C / n, x = dot(p, v), y = dot(p, u), z = 0.0, r = 0.0;
    float t = fract(x / enc / w + n * 0.5);
    if (m < 0.5) { z = abs(t - 0.5) * 4.0 - 1.0; r = t < 0.5 ? -1.0 : 1.0; }
    else if (m < 1.5) { z = cos(t * 6.2831853); r = -sin(t * 6.2831853); }
    else { z = smoothstep(0.22, 0.28, t) * smoothstep(0.78, 0.72, t) * -2.0 + 1.0; r = (smoothstep(0.17, 0.25, t) * smoothstep(0.33, 0.25, t) * -1.0 + smoothstep(0.67, 0.75, t) * smoothstep(0.83, 0.75, t)); }
    float k = 1.0 + z * f * 0.2;                             // a dobra que vem pra frente fica maior
    vec2 q = desasp(v * x / enc + u * y / k);
    vec4 o = A(clamp(q, 0.0, 1.0));
    float d = step(0.0, min(q.x, q.y)) * step(max(q.x, q.y), 1.0), op = step(0.98, c.a);
    float luz = 1.0 - f * (0.38 + 0.38 * r) - f * 0.16 * (0.5 - 0.5 * z);
    o.rgb *= luz * mix(1.0, d, op); o.a = mix(o.a * d, 1.0, op);
    gl_FragColor = o;
}
