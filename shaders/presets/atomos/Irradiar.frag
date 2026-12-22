// fx: tamanho=0.6, quantos=0.35, velocidade=0.4, sentido=0.25
// opcoes: sentido=pra fora|pra dentro
// cat: forma
// anda: velocidade, sentido
// estado: canais=4, passos=1, fases=10, escala=0.35
// mod: tamanho=respira
// ATOMOS · Irradiar. O contorno do desenho se repete em volta dele, cada vez maior, como onda saindo de pedra na água. As linhas levam
// a cor da beirada mais perto. tamanho = até onde vão (0 = nada, 1 = a tela toda); quantos = de poucas e grossas (0) a muitas e finas
// (1); velocidade = rapidez (0 = paradas); sentido = saem do desenho ou voltam pra ele. O desenho é a parte clara da imagem.

uniform float u_fx_tamanho, u_fx_quantos, u_fx_sentido;

void main() {
    vec2 st = uv();
    vec4 e = E(st);                                          // xy = o caminho ate' a beirada mais perto, z = achou, w = a distancia
    if (u_vista < 0.5) {
        if (u_fase < 0.5) {
            vec4 c = A(st);
            gl_FragColor = vec4(0.0, 0.0, step(0.25, max(c.r, max(c.g, c.b)) * c.a), 0.0);
            return;
        }
        vec2 d = px() * exp2(9.0 - u_fase), asp2 = vec2(aspecto(), 1.0);   // pula longe, depois perto (jump flooding): 9 passes acham tudo
        vec3 m = vec3(0.0); float b = 1e3;
        for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
            vec2 j = vec2(float(x), float(y)) * d, q = st + j;
            if (min(q.x, q.y) < 0.0 || max(q.x, q.y) > 1.0) continue;
            vec3 s = E(q).xyz;
            if (s.z < 0.5) continue;
            s.xy += j;
            float l = length(s.xy * asp2);
            if (l < b) { b = l; m = s; }
        }
        gl_FragColor = vec4(m, min(b, 4.0));
        return;
    }
    float n = floor(mix(5.0, 40.0, u_fx_quantos)), R = u_fx_tamanho * u_fx_tamanho * 1.3, d = e.w;
    if (e.z < 0.5 || d <= 0.0 || R <= 0.0) { gl_FragColor = vec4(0.0); return; }
    float f = fract(d * n + u_anda.y * 4.0), w = n / u_resolution.y * 1.5;   // u_anda.y desce pra fora, sobe pra dentro
    if (floor(u_fx_sentido * 1.999) > 0.5) f = 1.0 - f;      // a frente da onda e' dura, o rastro some
    float a = smoothstep(0.35 - w, 0.35 + w, f) * smoothstep(1.0, 1.0 - 2.0 * w, f) * mix(0.35, 1.0, smoothstep(0.35, 0.95, f));
    a *= smoothstep(0.0, 0.3, 1.0 - d / R) * smoothstep(0.003, 0.007, d);
    vec2 t = vec2(floor(378.0 * aspecto() + 0.5), 378.0);    // o caminho e' lido sem misturar vizinhos: entre dois donos, a media nao e' de nenhum
    vec2 z = (floor(st * t) + 0.5) / t, v = E(z).xy, u = normalize(v + 1e-6);
    vec3 cor = vec3(0.0); float m = 0.0;
    for (int i = 0; i < 4; i++) {                            // a cor mais viva logo depois da beirada (o traco escuro em volta nao conta)
        vec3 c = A(clamp(z + v + u * 0.007 * float(i), 0.0, 1.0)).rgb;
        float l = max(c.r, max(c.g, c.b));
        if (l > m) { m = l; cor = c; }
    }
    gl_FragColor = vec4(cor / max(m, 0.12), a);
}
