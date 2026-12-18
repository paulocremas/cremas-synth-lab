// fx: forca=0.5, tamanho=0.4
// cat: geometria
// mod: forca=pulsa
// ATOMOS · Espelho quebrado. A imagem num espelho que levou uma pancada no meio: cada caco reflete um pedaço torto, miúdos no centro
// e grandes na beirada. forca = quanto os cacos saem do lugar (0 = nada); tamanho = dos cacos, de muitos pequenos (0) a poucos grandes (1).

uniform float u_fx_forca, u_fx_tamanho;

float n_, passo_;                                            // cacos por anel; quanto cada anel cresce (log)

vec2 caco(vec2 c) {                                          // o centro do caco (anel, vez) na tela
    vec2 i = vec2(c.x, mod(c.y, n_));
    float a = (c.y + 0.5 * mod(c.x, 2.0) + 0.75 * (hash(i + 40.0) - 0.5)) * 6.2831853 / n_;
    return vec2(cos(a), sin(a)) * exp((c.x + 0.75 * (hash(i + 91.0) - 0.5)) * passo_);
}

void main() {
    vec2 st = uv(), p = asp(st);
    if (u_fx_forca <= 0.0) { gl_FragColor = A(st); return; }
    n_ = floor(mix(17.0, 6.0, u_fx_tamanho)); passo_ = 5.0 / n_;
    vec2 i = floor(vec2(log(max(length(p), 0.02)) / passo_, atan(p.y, p.x) / 6.2831853 * n_) + 0.5), m = vec2(0.0), id = i;
    float d = 1e3, e = 1e3;
    for (int y = -2; y <= 2; y++) for (int x = -1; x <= 1; x++) {
        vec2 c = i + vec2(float(x), float(y)), q = caco(c);
        float l = length(q - p);
        if (l < d) { d = l; m = q; id = c; }
    }
    for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) {   // distancia ate' a trinca mais perto
        vec2 q = caco(id + vec2(float(x), float(y))), v = q - m;
        float l = length(v);
        if (l > 1e-4) e = min(e, dot((m + q) * 0.5 - p, v / l));
    }
    id.y = mod(id.y, n_);
    float h = hash(id + 7.0), f = u_fx_forca;
    vec2 r = rot((h - 0.5) * 1.6 * f) * (p - m) + m + (vec2(hash(id + 13.0), hash(id + 29.0)) - 0.5) * 0.5 * f;
    vec4 o = A(abs(mod(desasp(r) + 1.0, 2.0) - 1.0));        // passou da beirada = espelha
    o.rgb *= 1.0 + (hash(id + 53.0) - 0.6) * 0.6 * f;        // cada caco pega a luz de um jeito
    float w = 1.0 / u_resolution.y, g = 0.0016;              // a trinca: escura, com um fio de luz ao lado
    float tr = clamp(min(e + 0.5 * w, g) - max(e - 0.5 * w, -g), 0.0, w) / w, k = min(1.0, f * 5.0);
    float fio = clamp(min(e + 0.5 * w, 3.0 * g) - max(e - 0.5 * w, g), 0.0, w) / w;
    o.rgb = mix(o.rgb * (1.0 - 0.8 * tr * k), vec3(1.0), fio * k * 0.35 * h);
    gl_FragColor = o;
}
