// fx: forca=0.9, tempo=0.45, quantos=0.6, modo=0.25, cor=0.25
// opcoes: modo=o claro|o escuro; cor=da imagem|arco-íris
// cat: tempo
// estado: canais=4, passos=1, escala=1
// mod: forca=grave
// ATOMOS · Eco. Quem se mexe deixa poses congeladas no caminho, que somem aos poucos. Feito pra câmera e vídeo; o que está parado não muda.
// forca = quanto as poses aparecem (0 = nada); tempo = de uma pose a outra, de um piscar (0) a meio segundo (1); quantos = de 1 a 9 poses;
// modo = fica o que é claro (gente na luz, fundo escuro) ou o que é escuro; cor = a da imagem ou uma por pose. limpar = apaga as poses.

uniform float u_fx_forca, u_fx_tempo, u_fx_quantos, u_fx_modo, u_fx_cor;

// a memoria e' um album de 3 x 3 fotos; a tira de baixo guarda o relogio (x = quanto falta, y = a ultima foto tirada)
const float ALT = 0.98;
vec4 foto(float i, vec2 q) {
    vec2 c = vec2(mod(i, 3.0), floor(i / 3.0 + 0.01)), b = vec2(0.0024, 0.0045);
    return E((c + clamp(q, b, 1.0 - b)) / 3.0 * vec2(1.0, ALT));
}

void main() {
    vec2 st = uv();
    vec2 r = E(vec2(0.5, 0.5 + 0.5 * ALT)).xy;
    if (u_vista < 0.5) {
        float x = r.x + u_dt / mix(0.034, 0.5, u_fx_tempo * u_fx_tempo), y = r.y;
        bool nova = x >= 1.0;
        if (nova) { x = fract(x); y = mod(floor(y + 0.5) + 1.0, 9.0); }
        if (st.y > ALT) { gl_FragColor = vec4(x, y, 0.0, 1.0); return; }
        vec2 g = st * 3.0 / vec2(1.0, ALT), c = min(floor(g), 2.0);
        gl_FragColor = nova && abs(c.x + c.y * 3.0 - y) < 0.5 ? A(g - c) : E(st);
        return;
    }
    vec4 o = A(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = o; return; }
    float n = 1.0 + u_fx_quantos * 8.0;
    bool escuro = floor(u_fx_modo * 1.999) > 0.5, cores = floor(u_fx_cor * 1.999) > 0.5;
    o.rgb *= o.a;
    for (int i = 0; i < 9; i++) {
        float k = float(i), id = (k + r.x) / n, w = clamp(1.0 - id, 0.0, 1.0);
        if (w <= 0.0) break;
        w = u_fx_forca * smoothstep(0.0, 0.7, w);
        vec4 s = foto(mod(floor(r.y + 0.5) - k + 9.0, 9.0), st);
        vec3 t = cores ? clamp(abs(fract(id * 0.85 + vec3(0.0, 0.667, 0.333)) * 6.0 - 3.0) - 1.0, 0.0, 1.0) : vec3(1.0);
        if (escuro) o.rgb = min(o.rgb, mix(vec3(1.0), max(s.rgb, t * 0.8 * float(cores)), w * s.a) * max(o.a, 1e-4));
        else { o.rgb = max(o.rgb, s.rgb * s.a * t * w); o.a = max(o.a, s.a * w); }
    }
    gl_FragColor = vec4(o.rgb / max(o.a, 1e-4), o.a);
}
