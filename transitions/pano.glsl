// ms: 1900
// cat: cortina
// A velha vira um pano de palco, com dobras, e abre pros dois lados.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec2 perto_(vec2 uv, float z) { return 0.5 + (uv - 0.5) * (1.0 - z); }                                    // z = quanto a imagem chega perto
vec4 transition(vec2 uv) {
    float l = uv.x < 0.5 ? 0.0 : 1.0, x = min(uv.x, 1.0 - uv.x);      // x = 0 na parede, 0,5 no meio do palco
    float o = e_(progress * 1.22 - 0.22 * (1.0 - uv.y));         // puxado por cima: a barra de baixo vem depois
    float s = 0.004, beira = 0.5 - o * (0.5 + s);
    float u = 0.5 - (beira - x) / mix(1.0, 0.42, o);              // o pano junta enquanto corre
    float g = e_(o * 4.0), f = u * 75.0 + 1.2 * sin(u * 23.0);   // as dobras nascem quando ele começa a andar
    u += 0.006 * g * sin(f);
    vec4 a = getFromColor(clamp(vec2(mix(u, 1.0 - u, l), uv.y), 0.0, 1.0));
    a.rgb *= 1.0 - g * (0.34 - 0.34 * cos(f + 0.7));
    vec4 b = getToColor(perto_(uv, 0.07 * (1.0 - e_(progress))));
    b.rgb *= 1.0 - 0.6 * (1.0 - o) * exp(-max(x - beira, 0.0) * 14.0);   // a sombra do pano no fundo
    return mix(a, b, smoothstep(beira, beira + s, x));
}
