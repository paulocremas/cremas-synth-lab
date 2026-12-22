// fx: tamanho=0.5, borda=0.3
// cat: geometria
// mod: borda=pulsa
// ATOMOS · Vitral. Parte a imagem em cacos de uma cor só, como vitral de igreja. tamanho = de nada (0) a cacos grandes (1);
// borda = o chumbo preto entre eles (0 = sem, 1 = grosso).

uniform float u_fx_tamanho, u_fx_borda;

vec2 caco(vec2 c) { return c + 0.5 + (vec2(hash(c), hash(c + 19.7)) - 0.5) * 0.8; }

void main() {
    vec2 st = uv();
    float b = u_fx_tamanho * u_fx_tamanho * 0.2;             // caco em fracao da ALTURA
    if (b * u_resolution.y < 1.0) { gl_FragColor = A(st); return; }
    vec2 p = asp(st) / b, i = floor(p), m = vec2(0.0);
    float d = 1e3, e = 1e3;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 q = caco(i + vec2(float(x), float(y)));
        float l = length(q - p);
        if (l < d) { d = l; m = q; }
    }
    for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) {   // distancia ate' a divisa com cada vizinho
        vec2 q = caco(i + vec2(float(x), float(y))), v = q - m;
        float l = length(v);
        if (l > 1e-3) e = min(e, dot((m + q) * 0.5 - p, v / l));
    }
    vec4 c = A(clamp(desasp(m * b), 0.0, 1.0));
    float g = u_fx_borda * 0.16, w = 1.0 / (b * u_resolution.y);
    c.rgb *= 1.0 - clamp(min(e + 0.5 * w, g) - max(e - 0.5 * w, -g), 0.0, w) / w;   // quanto do pixel o chumbo cobre
    gl_FragColor = c;
}
