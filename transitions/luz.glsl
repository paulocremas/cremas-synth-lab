// ms: 800
// cat: misturar
// As partes claras da nova entram primeiro.
vec4 transition(vec2 uv) {
    vec4 a = getFromColor(uv), b = getToColor(uv);
    float l = 1.0 - clamp(dot(b.rgb, vec3(0.2126, 0.7152, 0.0722)), 0.0, 1.0);
    return mix(a, b, clamp((progress - l * 0.4) / 0.6, 0.0, 1.0));   // cada ponto leva 60% do tempo: numa imagem de um tom só também se vê passar
}
