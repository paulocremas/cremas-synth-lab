// fx: forca=1, dobra=0.5, distancia=0.5
// cat: geometria
// ATOMOS · Canto. Dois telões em 90° formando um CANTO (a aresta longe de você, como o canto de uma sala): a imagem é
// redesenhada pra parecer RETA, como numa tela só, pra quem olha de frente pra aresta. Vai na SAÍDA (depois da mistura), com
// o palco = os dois telões lado a lado. forca = quanto corrige (0 = nada); dobra = onde fica a aresta no palco (0.5 = no
// meio); distancia = quão longe está quem olha (perto = correção forte; longe = quase nada). A imagem PREENCHE as duas telas (corta um pouco nas pontas).

uniform float u_fx_forca, u_fx_dobra, u_fx_distancia;

const float K = -1.0;          // +1 = aresta pra você (as telas se afastam dela) · -1 = canto (as telas vêm na sua direção)
const float H = 0.70710678;  // cos 45°: cada tela faz 45° com a linha de quem olha

// ponto do telão (sx = distância da aresta, em alturas do palco; sy) -> onde ele cai no plano reto que quem olha vê
vec2 plano(float sx, float sy, float d) {
    float z = max(d + K * abs(sx) * H, d * 0.05);
    return vec2(sx * H, sy) * (d / z);
}

void main() {
    vec2 st = uv();
    float a = aspecto(), c = u_fx_dobra;
    float d = mix(0.6, 6.0, u_fx_distancia * u_fx_distancia);
    if (K < 0.0) d += max(c, 1.0 - c) * a * H;   // canto: quem olha fica na frente das pontas das telas
    vec2 p = plano((st.x - c) * a, st.y - 0.5, d);
    float uL = plano(-c * a, 0.0, d).x, uR = plano((1.0 - c) * a, 0.0, d).x, w = max(uR - uL, 1e-4);
    float zmin = K > 0.0 ? d : max(d - max(c, 1.0 - c) * a * H, d * 0.05);
    float m = max(w / a, d / zmin);   // PREENCHE (corta nas pontas em vez de deixar preto); mesma escala nos 2 eixos
    vec2 q = vec2(0.5 + (p.x - 0.5 * (uL + uR)) / (a * m), 0.5 + p.y / m);
    q = mix(st, q, u_fx_forca);
    vec4 cor = A(q);
    float dentro = step(0.0, q.x) * step(q.x, 1.0) * step(0.0, q.y) * step(q.y, 1.0);
    gl_FragColor = vec4(cor.rgb * dentro, A(st).a);   // fora = preto, mas a cobertura da corrente fica (filtro não fura)
}
