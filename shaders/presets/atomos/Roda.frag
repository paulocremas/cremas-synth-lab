// fx: quantos=0.35, tamanho=0.4, giro=0, vira=0.25, junta=0.17
// opcoes: vira=pra fora|em pé; junta=empilha|soma|recorta
// cat: geometria
// volta: giro
// mod: giro=anda
// ATOMOS · Roda. Cópias da imagem em círculo, como flor ou roda-gigante. quantos = de 1 (0) a 16 cópias (1); tamanho = do miolo fechado (0)
// à roda aberta (1), e as cópias crescem junto; giro = a roda gira (a volta fecha: com a tecla ∞ não para); vira = cada cópia aponta pra
// fora ou fica em pé; junta = uma em cima da outra, somando a luz, ou recortando onde duas se cruzam.

uniform float u_fx_quantos, u_fx_tamanho, u_fx_giro, u_fx_vira, u_fx_junta;

void main() {
    vec2 st = uv(), p = asp(st);
    vec4 c = A(st);
    float n = 1.0 + floor(15.0 * u_fx_quantos + 0.5), m = floor(u_fx_junta * 2.999), pe = floor(u_fx_vira * 1.999);
    if (n < 1.5) { gl_FragColor = c; return; }
    float R = mix(0.02, 0.36, u_fx_tamanho), k = mix(0.62, 0.3, u_fx_tamanho * smoothstep(1.0, 8.0, n));
    vec4 o = vec4(0.0); float par = 0.0;
    for (int i = 0; i < 16; i++) {
        if (float(i) >= n) break;
        float a = (float(i) / n + u_fx_giro) * 6.2831853;
        vec2 u = vec2(sin(a), -cos(a)), q = p - u * R;
        if (pe < 0.5) q = vec2(dot(q, vec2(-u.y, u.x)), -dot(q, u));   // o topo da copia aponta pra fora
        q = desasp(q / k);
        if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) continue;
        vec4 s = Am(q);
        float l = max(s.r, max(s.g, s.b));
        if (m < 0.5) { if (l > max(o.r, max(o.g, o.b))) o.rgb = s.rgb; o.a = max(o.a, s.a); }
        else if (m < 1.5) o = vec4(o.rgb + s.rgb * 0.75, max(o.a, s.a));
        else { o = vec4(abs(o.rgb - s.rgb), max(o.a, s.a)); }
    }
    o.a = max(o.a, step(0.98, c.a));
    gl_FragColor = vec4(min(o.rgb, 1.0) / max(o.a, 1e-4), o.a);
}
