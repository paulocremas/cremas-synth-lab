/* PRISMA · clicável da fusão 2 · AS CENAS (só dados). Nomes e knobs = os de shaders/presets/atomos e dash_data, como na rodada 3.
   controle = {n nome, v valor 0..100, q quem mexe (midi alt som tec mao), r rótulo (F7, LFO1, KICK, J), g tipo (∿ contínuo, ! batida, ⌒ ADSR,
   ∞ sem fim), lo/hi faixa do movimento, mais = outro no mesmo knob, off = pausado, fis = fader do MIDI ainda não pegou, os = opções, tx = texto}
   nó = {nm, im (imagem em ../rodada3/img), nv nível 1..5, cs controles, en entradas do MIX [{de, nm, md, c}], de entrada única, inf, ref} */
const c = (n, v, q = 'mao', r = '', o = {}) => ({n, v, q, r, ...o});

function cenaPequena(){
  return {
    nome: 'pequena', faixas: [{l: 'A', etapas: ['A1', 'A2', 'A3']}, {l: 'B', etapas: ['B1', 'B2']}],
    nos: {
      A1: {nm: 'câmera', im: 'cam', nv: 1, cs: [], inf: ['<b>C922</b> 720p 60', '<span class=bt>trocar ▾</span>'], infm: 'C922 720p'},
      A2: {nm: 'limiar', im: 'limiar', nv: 2, cs: [c('força', 100), c('corte', 44, 'midi', 'K5', {p: 1}), c('borda', 10, 'som', 'KICK', {g: '!', lo: 10, hi: 45})]},
      A3: {nm: 'neon', im: 'neon', nv: 2, cs: [c('força', 80, 'midi', 'F3', {p: 1}), c('espessura', 62, 'midi', 'F7', {fis: 31}),
        c('limiar', 30, 'alt', 'LFO1', {g: '∿', lo: 20, hi: 45}), c('cor', 0, 'mao', '', {os: ['rosa e azul', 'da imagem']}), c('fundo', 0, 'mao', '', {os: ['preto', 'imagem']})]},
      B1: {nm: 'vídeo', im: 'vid', nv: 1, cs: [c('posição', 38, 'mao', '', {tx: '0:07', marca: 12, s: 'marca em 0:02 · vídeo de 0:18'}),
        c('lista', 20, 'som', 'CAIXA', {g: '!', lista: 5, li: 1, s: 'cada caixa passa pro próximo da lista · − + troca na mão'})],
        inf: ['<span class="bt on">▶</span><span class=bt>⏸</span><span class=bt>⇄</span><span class=bt>▶▶</span>'], infm: '▶ ⏸ ⇄ ▶▶'},
      B2: {nm: 'virar', im: 'virar', nv: 2, cs: [c('giro', 6, 'alt', 'LFO2', {g: '∞', lo: 0, hi: 100}), c('ângulo', 0, 'alt', 'LFO2', {g: '∞', lo: 0, hi: 100, off: 1}),
        c('fundo', 0, 'mao', '', {os: ['preto', 'imagem']})], inf: ['onde <b>▒ corpo</b>'], infm: 'onde ▒ corpo'},
      M: {nm: 'MIX', im: 'mix', nv: 3, en: [{de: 'A3', nm: 'A câmera', md: 'soma', c: c('opacidade', 100)},
        {de: 'B2', nm: 'B vídeo', md: 'normal', c: c('opacidade', 72, 'som', 'GRAVE', {g: '∿', lo: 50, hi: 100})}]},
      G1: {nm: 'grão', im: 'grao', nv: 4, de: 'M', cs: [c('força', 12, 'tec', 'J', {g: '⌒', lo: 12, hi: 85}), c('tamanho', 30, 'alt', 'LFO1', {g: '∿', lo: 15, hi: 50, mais: 'GRAVE'})]},
      S1: {nm: 'SAÍDA 1', im: 'grao', nv: 5, de: 'G1', cs: [c('master', 99, 'midi', 'MASTER', {p: 1})], inf: ['telão 1 <b>HDMI</b>', 'entra: <b>dissolver 2 bat.</b>'], infm: 'telão 1 HDMI'}},
    botoes: {J: botao('G1')},
    soltos: []};
}

/* A CENA GRANDE (a de rodada3/grande.js): 25 etapas ligadas + 4 soltas. Nomes, valores e movimentos = os das pilhas da `default`;
   as LIGAÇÕES fomos nós que refizemos (na default de verdade só 5 das 28 pilhas seguem ligadas). Tem todos os casos difíceis: fonte em 2
   caminhos (A1 → B), efeito em 2 caminhos (B2 → C), mix dentro de mix (M1 → R1 → M), mix com 4 entradas, efeito na MARCA de outro (F2 ▒ A2),
   laço (D2 ↺ D4), gerador sem fonte (F1), duas saídas. */
function cenaGrande(){
  const n = (nm, im, nv, cs = [], o = {}) => ({nm, im: im, nv, cs, ...o});
  return {
    nome: 'grande', aviso: 'ligações refeitas por nós: na default de verdade só 5 das 28 pilhas seguem ligadas',
    faixas: [{l: 'A', etapas: ['A1', 'A2', 'A3', 'A4']}, {l: 'B', de: 'A1', etapas: ['B2', 'B3', 'B4']}, {l: 'C', de: 'B2', etapas: ['C3', 'C4']},
      {l: 'D', etapas: ['D1', 'D2', 'D3', 'D4']}, {l: 'E', etapas: ['E1', 'E2', 'E3']}, {l: 'F', etapas: ['F1', 'F2']}],
    nos: {
      A1: n('câmera', 'cam', 1, [], {inf: ['<b>C922</b> 720p 60'], infm: 'C922'}), A2: n('contornar', 'gA2', 2, [c('limiar', 12)]),
      A3: n('paleta', 'gA3', 2, [c('matiz', 68, 'alt', 'LFO1', {g: '∿', lo: 40, hi: 90})]), A4: n('brilhar', 'gA4', 2, [c('força', 60, 'midi', 'K1', {p: 1})]),
      B2: n('paleta', 'gB2', 2, [c('força', 100), c('matiz', 68, 'alt', 'LFO1', {g: '∿', lo: 40, hi: 90}), c('paleta', 0, 'mao', '', {os: ['arco', 'fogo', 'mar', 'neon']})]),
      B3: n('onda', 'gB3', 2, [c('força', 44), c('tamanho', 59, 'midi', 'F2', {p: 1}), c('velocidade', 100)]),
      B4: n('desfocar', 'gB4', 2, [c('tamanho', 25, 'som', 'KICK', {g: '!', lo: 5, hi: 60})]),
      C3: n('contornar', 'gC3', 2, [c('borda', 43)]), C4: n('lente', 'gC4', 2, [c('onde', 50, 'midi', 'F5', {fis: 20})]),
      M1: n('MIX 1', 'gM1', 3, [], {en: [{de: 'A4', nm: 'A', md: 'soma', c: c('opac.', 100)}, {de: 'B4', nm: 'B', md: 'tela', c: c('opac.', 80, 'midi', 'F1', {p: 1})},
        {de: 'C4', nm: 'C', md: 'tela', c: c('opac.', 80)}]}),
      R1: n('polar', 'gN2', 3, [c('força', 25), c('giro', 31, 'alt', 'LFO2', {g: '∞', lo: 0, hi: 100}), c('sentido', 0, 'mao', '', {os: ['desenr.', 'enrolar']})], {de: 'M1'}),
      D1: n('trampolim', 'vid', 1, [c('lista', 30, 'som', 'CAIXA', {g: '!', lista: 8, li: 2})]), D2: n('níveis', 'gD2', 2, [c('força', 70)], {ref: '↺ D4'}),
      D3: n('onda', 'gD3', 2, [c('força', 55, 'som', 'GRAVE', {g: '∿', lo: 20, hi: 70})]), D4: n('feedback', 'gD4', 2, [c('rastro', 80, 'midi', 'F6', {p: 1})]),
      E1: n('câmera 2', 'cam', 1, [], {inf: ['<b>C270</b> 720p 30'], infm: 'C270'}), E2: n('fatias', 'gE2', 2, [c('giro', 50, 'alt', 'LFO2', {g: '∞', lo: 0, hi: 100})]),
      E3: n('matiz', 'gE3', 2, [c('giro', 98, 'alt', 'LFO2', {g: '∞', lo: 0, hi: 100})]),
      F1: n('rampa', 'gF1', 1, [c('quantos', 12)]), F2: n('paleta', 'gF2', 2, [c('matiz', 10, 'alt', 'LFO1', {g: '∿', lo: 0, hi: 60})], {ref: '▒ A2'}),
      M: n('MIX', 'gM2', 3, [], {en: [{de: 'R1', nm: 'M1', md: 'soma', c: c('opac.', 90)}, {de: 'D4', nm: 'D', md: 'tela', c: c('opac.', 50, 'midi', 'F3', {p: 1})},
        {de: 'E3', nm: 'E', md: 'tela', c: c('opac.', 50, 'midi', 'F4', {fis: 70})}, {de: 'F2', nm: 'F', md: 'soma', c: c('opac.', 30, 'som', 'GRAVE', {g: '∿', lo: 0, hi: 60})}]}),
      G1: n('vinheta', 'gP1', 4, [c('força', 60), c('tamanho', 50), c('borda', 50)], {de: 'M'}),
      G2: n('grão', 'gP2', 4, [c('força', 12, 'tec', 'J', {g: '⌒', lo: 12, hi: 85}), c('tamanho', 30)], {de: 'G1'}),
      S1: n('SAÍDA 1', 'gP2', 5, [c('master', 99, 'midi', 'MASTER', {p: 1})], {de: 'G2', inf: ['telão 1 <b>HDMI</b>'], infm: 'telão 1'}),
      S2: n('SAÍDA 2', 'gN2', 5, [], {de: 'R1', inf: ['projetor <b>HDMI 2</b>'], infm: 'projetor'})},
    botoes: {J: botao('G2')},
    soltos: ['revelar', 'ciclo de cor', 'ondular', 'contorno']};
}

/* LOTADA: a grande com 8 faixas e uma faixa de 6 efeitos, pra ver o que DOBRA (nada some calado). */
function cenaLotada(){
  const g = cenaGrande();
  g.nome = 'lotada'; g.aviso = 'a grande com 2 faixas e 3 efeitos a mais: o que não cabe dobra e avisa';
  const N = g.nos;
  N.B5 = {nm: 'neon', im: 'neon', nv: 2, cs: [c('força', 70, 'midi', 'F8', {p: 1})]};
  N.B6 = {nm: 'virar', im: 'virar', nv: 2, cs: [c('giro', 20, 'alt', 'LFO2', {g: '∞', lo: 0, hi: 100})]};
  N.B7 = {nm: 'limiar', im: 'limiar', nv: 2, cs: [c('corte', 40)]};
  g.faixas[1].etapas.push('B5', 'B6', 'B7');
  N.M1.en[1].de = 'B7';
  N.H1 = {nm: 'câmera 3', im: 'cam', nv: 1, cs: [], inf: ['<b>C920</b>'], infm: 'C920'};
  N.H2 = {nm: 'grão', im: 'gG2', nv: 2, cs: [c('força', 40, 'som', 'KICK', {g: '!', lo: 10, hi: 80})]};
  N.I1 = {nm: 'vídeo 2', im: 'vid', nv: 1, cs: []};
  N.I2 = {nm: 'paleta', im: 'gB2', nv: 2, cs: [c('matiz', 20, 'alt', 'LFO1', {g: '∿', lo: 0, hi: 50})]};
  N.I3 = {nm: 'desfocar', im: 'gB4', nv: 2, cs: [c('tamanho', 30)]};
  g.faixas.push({l: 'H', etapas: ['H1', 'H2']}, {l: 'I', etapas: ['I1', 'I2', 'I3']});
  N.M.en.push({de: 'H2', nm: 'H', md: 'soma', c: c('opac.', 40)}, {de: 'I3', nm: 'I', md: 'tela', c: c('opac.', 60, 'midi', 'F7', {p: 1})});
  return g;
}

/* as cenas do show: cada uma tem a SUA mesa (cópia do grafo, valores um pouco outros). Letra P = respiro: tocar P = PRÉ, segurar = a cena. */
const CENAS = [['abertura', 'T', 200], ['calma', 'Y', 150], ['intro', 'I', 0], ['drop 1', 'O', 300], ['respiro', 'P', 100], ['drop 2', 'U', 55]];
function mesas(tipo){
  const base = {pequena: cenaPequena, grande: cenaGrande, lotada: cenaLotada}[tipo];
  return Object.fromEntries(CENAS.map(([nome, letra, cor], i) => {
    const g = base(); g.cena = nome; g.letra = letra; g.cor = cor;
    if (nome != 'intro') for (const id in g.nos) for (const k of todosCs(g.nos[id])) if (k.q == 'mao' && !k.os && !k.tx && !k.lista) k.v = Math.max(0, Math.min(100, Math.round(k.v + ((i * 37 + id.charCodeAt(0) * 13) % 41) - 20)));
    return [nome, g];
  }));
}
/* o BOTÃO com a forma dentro (DECISOES 12-20): cinco knobs + o modo. Os tempos saem do btn_s (10 ms + 4 s × knob²). */
const botao = alvo => ({nm: 'FLASH', alvo: [alvo, 0], cs: [c('modo', 0, 'mao', '', {os: ['segurar', 'disparar']}), c('quanto', 100, 'midi', 'K2', {p: 1}),
  c('sobe', 15, 'mao', '', {seg: 1}), c('assenta', 30, 'mao', '', {seg: 1}), c('nível', 70, 'midi', 'K3', {p: 1}), c('cai', 40, 'mao', '', {seg: 1})]});
const todosCs = no => [...(no.cs || []), ...(no.en || []).map(e => e.c)];
