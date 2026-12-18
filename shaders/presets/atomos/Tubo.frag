// fx: forca=0.7, quantos=0.4
// cat: textura
// mod: forca=pulsa
// ATOMOS · TV de tubo. A imagem numa televisão velha: vidro curvo, linhas deitadas, pontinhos vermelho-verde-azul e uma faixa clara
// que sobe devagar. forca = quanto (0 = nada); quantos = de poucas linhas grossas (0) a muitas finas (1).

uniform float u_fx_forca, u_fx_quantos;

void main() {
    vec2 st = uv(), p = st * 2.0 - 1.0;
    if (u_fx_forca <= 0.0) { gl_FragColor = A(st); return; }
    float f = u_fx_forca;
    p *= 1.0 + f * 0.16 * p.yx * p.yx;                       // o vidro estufado
    vec2 q = p * 0.5 + 0.5, e = (1.0 - abs(p)) * u_resolution * 0.5;
    vec4 o = A(clamp(q, 0.0, 1.0));
    float n = floor(mix(60.0, 240.0, u_fx_quantos)), h = u_resolution.y / n;   // h = uma linha, em pixels
    float g = f * smoothstep(1.8, 3.5, h);                   // linha menor que 2 pixels viraria moire: some
    float l = 0.5 - 0.5 * cos(6.2831853 * q.y * n);
    vec3 c = o.rgb * mix(1.0, 0.25 + 1.1 * l, g);
    float x = q.x * n * aspecto();                           // um trio de cores por linha de altura
    vec3 tri = 0.5 + 0.5 * cos(6.2831853 * (x - vec3(0.0, 1.0, 2.0) / 3.0));
    c *= mix(vec3(1.0), 0.65 + 0.9 * tri, g * 0.8 * smoothstep(2.5, 5.0, h));
    c *= 1.0 + f * (0.35 + 0.25 * smoothstep(0.75, 1.0, fract(q.y + u_time * 0.13)));   // devolve a luz que as linhas tiram + a faixa
    c *= 1.0 - f * 0.55 * smoothstep(0.5, 1.5, length(p));   // a beirada do tubo e' mais escura
    c *= clamp(e.x + 0.5, 0.0, 1.0) * clamp(e.y + 0.5, 0.0, 1.0);   // fora do vidro = preto
    gl_FragColor = vec4(c, o.a);
}
