// fx: giro=0.12, quantos=0.35, sentido=0.125
// opcoes: sentido=em pé|deitado|em pé, alternado|deitado, alternado
// cat: geometria
// volta: giro
// mod: giro=anda
// ATOMOS · Roleta. A imagem em tiras que rolam cada uma na sua rapidez, como caça-níquel, e se juntam de novo na volta. giro = quanto
// rolou (0 e 1 = inteira: a tecla ∞ roda sem parar, um botão ou a batida dá uma volta e para no lugar); quantos = de 2 a 24 tiras;
// sentido = pra cima ou pro lado, todas juntas ou uma pra cada lado.

uniform float u_fx_giro, u_fx_quantos, u_fx_sentido;

void main() {
    vec2 st = uv();
    float s = floor(u_fx_sentido * 3.999), n = floor(mix(2.0, 24.99, u_fx_quantos * u_fx_quantos)), de = mod(s, 2.0);
    vec2 q = de > 0.5 ? st.yx : st;
    float i = floor(q.x * n), v = 1.0 + floor(hash(vec2(i, 4.0)) * 3.0);   // 1, 2 ou 3 voltas INTEIRAS: todas chegam juntas
    if (s > 1.5 && mod(i, 2.0) > 0.5) v = -v;
    float g = smoothstep(0.0, 1.0, fract(u_fx_giro));
    g = mix(fract(u_fx_giro), g, 0.35);
    q.y = fract(q.y + g * v);
    vec4 c = A(de > 0.5 ? q.yx : q);
    float f = fract(q.x * n), solta = smoothstep(0.0, 0.04, min(g, 1.0 - g));
    c.rgb *= 1.0 - solta * 0.55 * smoothstep(0.46, 0.5, abs(f - 0.5));   // a fresta entre as tiras so' aparece rolando
    gl_FragColor = c;
}
