// ms: 600
// cat: mover
// A nova entra pela direita e empurra a velha pra fora.
vec4 transition(vec2 uv) {
    float p = progress * progress * (3.0 - 2.0 * progress), x = uv.x + p;
    return x < 1.0 ? getFromColor(vec2(x, uv.y)) : getToColor(vec2(min(x - 1.0, 1.0), uv.y));
}
