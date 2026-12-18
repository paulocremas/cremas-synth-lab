// ms: 1400
// cat: misturar
// As partes claras da nova entram primeiro.
float e_(float x) { x = clamp(x, 0.0, 1.0); return x * x * (3.0 - 2.0 * x); }                                 // sai e chega devagar
vec4 luz_(vec4 a, vec4 b, float m) { return vec4(sqrt(mix(a.rgb * a.rgb, b.rgb * b.rgb, m)), mix(a.a, b.a, m)); }   // mistura como luz: o meio não escurece
vec4 transition(vec2 uv) {
    vec2 r = 0.02 * vec2(u_resolution.y / u_resolution.x, 1.0);
    vec3 s = getToColor(uv).rgb;
    for (int i = 0; i < 8; i++) {                                // a claridade em volta, não a do ponto: entra em manchas macias
        float a = float(i) * 0.7853982;
        s += getToColor(clamp(uv + r * vec2(cos(a), sin(a)), 0.0, 1.0)).rgb;
    }
    float l = 1.0 - clamp(dot(s / 9.0, vec3(0.2126, 0.7152, 0.0722)), 0.0, 1.0);
    return luz_(getFromColor(uv), getToColor(uv), e_((progress - l * 0.3) / 0.7));
}
