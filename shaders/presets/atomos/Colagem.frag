// fx: forca=0.6, tamanho=0.5, sorteio=0, cor=0.25
// opcoes: cor=da imagem|de zine
// cat: geometria
// mod: sorteio=acaso
// ATOMOS · Colagem. A imagem rasgada em pedaços de papel e colada de novo, torta, como capa de zine. forca = quanto os pedaços saem do
// lugar (0 = inteira); tamanho = de retalho miúdo (0) a pedaço grande (1); sorteio = outra arrumação a cada valor (ligue a batida aqui);
// cor = a da imagem, ou pedaços em xerox, rosa e amarelo.

uniform float u_fx_forca, u_fx_tamanho, u_fx_sorteio, u_fx_cor;

float N, Z;
// o pedaco i visto de p (em celulas): xy = onde ele le' a imagem, z = distancia ate' a beirada (> 0 = dentro)
vec3 pedaco(vec2 i, vec2 p) {
    vec2 s = i + Z * 13.0, o = i + 0.5;
    float h = hash(s + 1.0), h2 = hash(s + 2.0), h3 = hash(s + 5.0), h4 = hash(s + 8.0), f = u_fx_forca;
    vec2 q = rot((h3 - 0.5) * 0.75 * f) * (p - o - (vec2(h, h2) - 0.5) * 0.55 * f);
    if (max(abs(q.x), abs(q.y)) > 0.95) return vec3(0.0, 0.0, -1.0);
    vec2 lado = vec2(0.56 + 0.14 * h4, 0.7 - 0.14 * h4);
    vec2 e = lado - abs(q) + (vec2(noise(q.yx * 5.0 + s * 3.0), noise(q * 5.0 - s * 3.0)) - 0.5) * 0.1 + (noise(q * 19.0 + s) - 0.5) * 0.035;
    return vec3(o + q * (1.0 - 0.3 * (h4 - 0.3) * f), min(e.x, e.y));
}

void main() {
    vec2 st = uv();
    vec4 c = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = c; return; }
    N = mix(9.0, 2.2, sqrt(u_fx_tamanho)); Z = floor(16.0 * min(u_fx_sorteio, 0.999));
    vec2 p = asp(st) * N, g = floor(p), id = vec2(0.0);
    vec3 m = vec3(0.0); float topo = -1.0, som = 0.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 i = g + vec2(float(x), float(y));
        float z = hash(i + Z * 7.0 + 90.0);
        if (z <= topo) continue;
        vec3 q = pedaco(i, p);
        if (q.z > 0.0) { topo = z; m = q; id = i; }
    }
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {   // a sombra de quem esta' colado por cima
        vec2 i = g + vec2(float(x), float(y));
        if (hash(i + Z * 7.0 + 90.0) > topo) som = max(som, smoothstep(-0.16, 0.05, pedaco(i, p - vec2(0.03, 0.05)).z));
    }
    if (topo < 0.0) { gl_FragColor = vec4(c.rgb * 0.5, c.a); return; }
    float entra = smoothstep(0.0, 0.12, u_fx_forca);
    vec4 o = A(clamp(desasp(m.xy / N), 0.0, 1.0));
    if (floor(u_fx_cor * 1.999) > 0.5) {
        float h = hash(id + Z * 3.0 + 60.0), l = smoothstep(0.25, 0.6, max(o.r, max(o.g, o.b)) + (noise(m.xy / N * 300.0) - 0.5) * 0.25);
        vec3 k = h < 0.3 ? vec3(l) * vec3(0.95, 0.94, 0.9) : h < 0.48 ? mix(vec3(0.05, 0.02, 0.05), vec3(1.0, 0.18, 0.55), l) : h < 0.64 ? mix(vec3(0.04), vec3(1.0, 0.86, 0.08), l) : h < 0.74 ? vec3(1.0 - l) * vec3(0.95, 0.94, 0.9) : o.rgb;
        o.rgb = mix(o.rgb, k, entra);
    }
    float rasgo = smoothstep(0.05, 0.03, m.z + (noise(m.xy * 23.0) - 0.5) * 0.05);       // a beirada branca do papel rasgado
    o.rgb = mix(o.rgb, vec3(0.93, 0.91, 0.87) * (0.85 + 0.15 * noise(m.xy * 60.0)), rasgo * entra);
    o.rgb *= 1.0 - 0.65 * som * entra;
    gl_FragColor = o;
}
