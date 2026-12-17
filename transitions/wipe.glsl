// ms: 500
// cat: cortina
// Cortina da esquerda pra direita, com uma borda suave de 6%.
vec4 transition(vec2 uv) {
    float edge = smoothstep(uv.x - 0.06, uv.x + 0.06, progress * 1.12 - 0.06);
    return mix(getFromColor(uv), getToColor(uv), edge);
}
