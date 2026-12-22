/* LAYOUT PURO da fusão 2 — o que o PROMPT 3 pede no lugar do hzLayout: grafo + vista → caixas, plugues, fios, dobras e avisos. Sem DOM:
   as alturas saem das constantes de cada modo e o desenho (app.js) usa as MESMAS medidas; o conferidor mede o DOM depois.
   Modos de caixa: cheia (2 linhas por controle, plugue do lado de fora) · mini (1 linha, etiqueta dentro) · est (2 linhas, etiqueta dentro)
   · dob (dobrada: imagem + só quem mexe e o valor). A cascata tenta do mais aberto ao mais dobrado; o que não cabe nem dobrado vai pra uma
   TIRA que avisa quantas faixas dobrou. Nada some calado. */
const LY = (() => {
const K = {HEAD: 20, HD: 18, ZH: 26, GAPL: 10, CAP: 4, RM: 16, RE: 29, REN: 31, INFO: 22, INFOM: 16, L1: 17, STUB: 5, WG: 24, SLOT: 6, TIRA: 24, SHELF: 28,
  SAT_J: 168, SAT_JM: 68, SAT_C: 136};
const cw = px => px * 0.602;   // DejaVu Sans Mono: avanço = 0,602 em

/* ── texto que o layout precisa medir (o desenho usa as mesmas funções) ── */
const sinal = k => k.off ? '‖' : k.fis != null && !k.p ? (k.fis < k.v ? '↑' : '↓') : k.p ? '●' : k.g || '';
const tagTxt = (k, big) => k.q == 'mao' ? '' : big ? ({midi: 'MIDI ', tec: 'TECLA ', som: 'SOM ', alt: ''}[k.q] + k.r + ' ' + sinal(k) + (k.mais ? ' +1' : ''))
  : k.r + sinal(k) + (k.mais ? '+1' : '');
const tagW = (k, px = 10) => k.q == 'mao' ? 0 : Math.ceil(cw(px) * [...tagTxt(k)].length + 6);
const valW = k => k.os ? 0 : [...String(k.tx || (k.lista ? `${k.li + 1}/${k.lista} ▶▶` : '100'))].length;

/* ── geometria de uma caixa num modo e numa largura: alturas, linhas e plugues ── */
function geo(no, modo, w, R){
  const g = {rows: [], ens: [], inf: [], plugs: []};
  const ext = modo == 'cheia';
  let y = modo == 'dob' ? K.HD : K.HEAD;
  if (modo == 'dob'){
    const th = Math.round((w - 8) * 9 / 16 * .6); g.th = {y: y + 4, h: th}; y += 4 + th + 2;
    const its = dobItens(no); let lin = 0, x = 1e9;
    for (const t of its){ const tw = cw(11) * [...t.txt].length + (t.k ? 9 : 0); if (x + tw > w - 10){ lin++; x = 0; } x += tw + 6; }
    g.lin = Math.max(1, lin); g.itens = its; y += g.lin * 15 + 4; g.h = y; return g;
  }
  const th = Math.round(w * (modo == 'mini' ? 5.6 : 9) / 16); g.th = {y, h: th}; y += th;
  const cs = no.cs || [], ens = no.en || [];
  if (cs.length || ens.length || no.inf) y += 3;
  const rh = modo == 'cheia' ? R : modo == 'mini' ? K.RM : K.RE;
  cs.forEach((k, i) => { g.rows.push({y, h: rh, i}); if (ext && k.q != 'mao'){ const pw = tagW(k) + K.STUB; g.plugs.push({y, h: rh, w: pw, i}); } y += rh; });
  ens.forEach((e, i) => {
    const h = modo == 'cheia' ? K.L1 + R : modo == 'mini' ? K.RM : K.REN;
    g.ens.push({y, h, l1: y + (modo == 'cheia' ? K.L1 / 2 : modo == 'mini' ? K.RM / 2 : 8), i});
    if (ext && e.c.q != 'mao') g.plugs.push({y: y + K.L1, h: R, w: tagW(e.c) + K.STUB, i, en: 1});
    y += h; });
  if (no.inf){ if (modo == 'cheia') no.inf.forEach(() => { g.inf.push({y, h: K.INFO}); y += K.INFO; }); else { g.inf.push({y, h: K.INFOM}); y += K.INFOM; } }
  if (cs.length || ens.length || no.inf) y += 4;
  g.h = y; return g;
}
/* o que uma caixa DOBRADA ainda mostra: cada controle com quem mexe e o valor, o laço/marca, e quantos são só da mão */
function dobItens(no){
  const its = [], cs = no.cs || [];
  for (const k of cs) if (k.q != 'mao') its.push({k, txt: tagTxt(k) + ' ' + (k.lista ? `${k.li + 1}/${k.lista}` : '100')});
  const m = cs.filter(k => k.q == 'mao').length;
  if (no.ref) its.push({txt: no.ref});
  if (m) its.push({txt: `mão ${m}`, mao: 1});
  if (!its.length && no.infm) its.push({txt: no.infm, mao: 1});
  return its;
}
/* largura mínima de uma caixa num modo (nenhum texto pode cortar) */
function minW(id, no, modo, nb = 0){
  const t12 = s => cw(12) * [...s].length, t11 = s => cw(11) * [...s].length;
  let m = (modo == 'dob' ? t11(id + ' ' + no.nm) + 12 : t12(id + ' ' + no.nm) + 34);
  if (no.nv == 5) m = Math.max(m, t12(no.nm + ' ● NO AR') + 18);
  if (modo == 'dob'){ for (const t of dobItens(no)) m = Math.max(m, t11(t.txt) + (t.k ? 9 : 0) + 10); return Math.ceil(m); }
  const mini = modo != 'cheia';
  for (const k of no.cs || []){
    const nv = [...k.n].length + 1 + (k.os ? Math.max(...k.os.map(o => [...o].length)) : valW(k));
    m = Math.max(m, cw(mini ? 11 : 12) * nv + 16 + (mini ? tagW(k) + 4 : 0) + nb);
  }
  const sem = x => x.replace(/<[^>]+>/g, '').replace(/&[a-z]+;/g, ' ');
  if (modo == 'cheia') for (const x of no.inf || []) m = Math.max(m, cw(11) * [...sem(x)].length + 16 + (x.includes('class=bt') ? 4 * 10 : 0));
  else if (no.infm) m = Math.max(m, cw(11) * [...no.infm].length + 16);
  for (const e of no.en || []) m = Math.max(m, cw(12) * ([...e.nm].length + [...e.md].length + 2) + 18, cw(11) * ([...e.nm].length + [...e.md].length + 5) + (modo != 'cheia' ? tagW(e.c) + 30 : 0) + nb);
  return Math.ceil(m);
}

/* ── colunas: fonte = 0; efeitos da faixa = 1..CAP; depois os nós depois do mix pela profundidade; saídas sempre na última ── */
function colunas(G, cap){
  let maxE = 0;
  for (const f of G.faixas){ const n = f.etapas.filter(id => G.nos[id].nv == 2).length; maxE = Math.max(maxE, desloc(G, f) + Math.min(cap, n)); }
  const Kc = 1 + maxE, col = {}, prof = {};
  const pos = Object.keys(G.nos).filter(id => G.nos[id].nv >= 3);
  const entradas = id => { const n = G.nos[id]; return [n.de, ...(n.en || []).map(e => e.de)].filter(Boolean); };
  const d = id => { if (prof[id] != null) return prof[id]; prof[id] = 0; const ps = entradas(id).filter(x => G.nos[x].nv >= 3);
    return prof[id] = ps.length ? 1 + Math.max(...ps.map(d)) : 0; };
  let ult = Kc;
  for (const id of pos) if (G.nos[id].nv < 5){ col[id] = Kc + d(id); ult = Math.max(ult, col[id] + 1); }
  for (const id of pos) if (G.nos[id].nv == 5) col[id] = ult;
  return {Kc, n: ult + 1, col, entradas};
}

/* faixa que sai do meio de outra (ramo) começa na coluna seguinte à de onde sai */
function desloc(G, f){
  if (!f.de) return 0;
  const g = G.faixas.find(x => x.etapas.includes(f.de)); if (!g) return 0;
  const fx = g.etapas.filter(id => G.nos[id].nv == 2), i = fx.indexOf(f.de);
  return i < 0 ? 0 : desloc(G, g) + i + 1;
}
/* janela de uma faixa com mais de CAP efeitos: o foco fica à vista, o resto vira uma caixa "+N dobradas" */
function janela(ids, fi, cap){
  const n = ids.length; if (n <= cap) return ids.map(id => ({id}));
  const v1 = cap - 1, out = [], mostra = (a, b) => { for (let i = a; i < b; i++) out.push({id: ids[i]}); };
  if (fi < v1){ mostra(0, v1); out.push({dobra: ids.slice(v1)}); return out; }                       // o foco no começo: dobra o fim
  if (fi >= n - v1){ out.push({dobra: ids.slice(0, n - v1)}); mostra(n - v1, n); return out; }      // no fim: dobra o começo
  const v = Math.max(1, cap - 2), s = Math.max(1, Math.min(n - v - 1, fi - Math.floor((v - 1) / 2)));   // no meio: dobra os dois lados
  out.push({dobra: ids.slice(0, s)}); mostra(s, s + v); out.push({dobra: ids.slice(s + v)}); return out;
}

/* ── a vista inteira ── V = {foco, Wm, Hm, painel} ── */
function monta(G, V){
  const {Wm, Hm} = V;
  const focoNo = G.nos[V.foco] ? V.foco : null;
  const fLane = G.faixas.findIndex(f => f.etapas.includes(V.foco) || (G.nos[V.foco]?.nv >= 3 && false));
  const shelf = G.soltos && G.soltos.length ? K.SHELF : 0;
  const ehMix = id => !!G.nos[id].en;
  const NIV = [
    {foco: 'cheia', mix: 'cheia', resto: 'cheia'}, {foco: 'cheia', mix: 'cheia', resto: 'mini'}, {foco: 'mini', mix: 'mini', resto: 'mini'},
    {foco: 'est', mix: 'est', resto: 'dob'}, {foco: 'mini', mix: 'est', resto: 'dob'}];
  const nFaixas = G.faixas.length;
  // ordem de tentativa: nível × R; depois a janela de faixas encolhe
  const NIV2 = [{foco: 'mini', mix: 'mini', resto: 'dob'}, {foco: 'dob', mix: 'mini', resto: 'dob'}];
  for (const NV of [NIV, NIV2]) for (const cap of [K.CAP, 3, 2]) for (let nf = nFaixas; nf >= 1; nf--){
    const C = colunas(G, cap);
    const ini = Math.max(0, Math.min(nFaixas - nf, (fLane < 0 ? 0 : fLane - Math.floor((nf - 1) / 2))));
    const visF = G.faixas.slice(ini, ini + nf), escF = G.faixas.filter(f => !visF.includes(f));
    for (let ni = 0; ni < NV.length; ni++) for (const R of (NV[ni].resto == 'cheia' || NV[ni].foco == 'cheia' ? [36, 34, 32, 30] : [0])){
      const r = tenta(G, V, C, NV[ni], R, visF, escF, ini, shelf, cap);
      if (r){ r.nivel = ni; r.R = R; if (escF.length) r.avisos.push(`${escF.length} faixa${escF.length > 1 ? 's' : ''} dobrada${escF.length > 1 ? 's' : ''} numa tira: ↑ ↓ abre`); return rota(G, r); }
    }
  }
  return null;
}

function tenta(G, V, C, niv, R, visF, escF, ini, shelf, cap){
  const {Wm, Hm} = V;
  const acima = G.faixas.slice(0, ini), abaixo = G.faixas.slice(ini + visF.length);
  const modo = id => G.nos[id].en ? (id == V.foco && niv.foco != 'dob' ? niv.foco : niv.mix) : id == V.foco ? niv.foco : niv.resto;   // MIX nunca dobra
  // itens de cada faixa visível (com dobra horizontal)
  const linhas = visF.map(f => {
    const src = G.nos[f.etapas[0]].nv == 1 ? f.etapas[0] : null, fx = f.etapas.filter(id => G.nos[id].nv == 2);
    const d0 = desloc(G, f), its = janela(fx, fx.indexOf(V.foco), cap).map((it, i) => ({...it, col: 1 + d0 + i}));
    if (src) its.unshift({id: src, col: 0});
    return {f, its};
  });
  // caixas pós-mix e saídas
  const pos = Object.keys(C.col);
  // larguras: mínimo por coluna, gutter por coluna (plugues de fora + vagas de fio)
  const minC = Array(C.n).fill(40), wt = Array(C.n).fill(1), plugC = Array(C.n).fill(0), entC = Array(C.n).fill(0);
  const conta = (id, col) => {
    const no = G.nos[id], m = modo(id);
    minC[col] = Math.max(minC[col], minW(id, no, m, V.qm ? 18 : 0));
    if (m == 'cheia') for (const k of [...(no.cs || []), ...(no.en || []).map(e => e.c)]) if (k.q != 'mao') plugC[col] = Math.max(plugC[col], tagW(k) + K.STUB + 4);
    const dob = niv.resto == 'dob';   // só quando o resto dobra a caixa em foco e o MIX ganham largura
    if (dob && id == V.foco && m != 'mini') wt[col] = Math.max(wt[col], 1.45);
    if (no.en){ if (dob) wt[col] = Math.max(wt[col], 1.2); entC[col] += no.en.length; }
    if (dob && no.nv == 5) wt[col] = Math.max(wt[col], 1.12);
  };
  for (const L of linhas) for (const it of L.its){ if (it.id) conta(it.id, it.col); else minC[it.col] = Math.max(minC[it.col], 100); }
  for (const id of pos) conta(id, C.col[id]);
  const gut = minC.map((_, c) => c == 0 ? plugC[0] : Math.max(K.WG + (entC[c] > 1 ? (entC[c] - 1) * K.SLOT - 4 : 0), plugC[c] + (entC[c] && plugC[c] ? 12 : 0)));
  if (V.pre) gut[C.n - 1] += 8;   // a moldura da PRÉ passa no vão antes da SAÍDA, sem pisar no plugue
  const livre = Wm - gut.reduce((a, b) => a + b, 0);
  if (livre < minC.reduce((a, b) => a + b, 0)) return null;
  // reparte: quem pede menos que o mínimo fica no mínimo
  let w = Array(C.n).fill(0), fixo = new Set();
  for (let k = 0; k < C.n; k++){
    const sw = wt.reduce((a, b, i) => a + (fixo.has(i) ? 0 : b), 0), resto = livre - [...fixo].reduce((a, i) => a + minC[i], 0), u = resto / sw;
    let mudou = false;
    for (let i = 0; i < C.n; i++) if (!fixo.has(i) && u * wt[i] < minC[i]){ fixo.add(i); mudou = true; }
    if (!mudou){ for (let i = 0; i < C.n; i++) w[i] = fixo.has(i) ? minC[i] : Math.floor(u * wt[i]); break; }
  }
  const X = []; let x = 0; for (let i = 0; i < C.n; i++){ x += gut[i]; X.push(x); x += w[i]; }
  // alturas das faixas
  const cx = {};
  const tiraH = (acima.length ? K.TIRA + 6 : 0) + (abaixo.length ? K.TIRA + 6 : 0);
  let hL = 0;
  for (const L of linhas){
    L.h = 0;
    for (const it of L.its){
      const ww = w[it.col];
      if (it.id){ const m = modo(it.id), g = geo(G.nos[it.id], m, ww, R); it.m = m; it.g = g; L.h = Math.max(L.h, g.h); }
      else { it.g = {h: K.HD + 6 + 15 * Math.min(3, 1 + dobraTags(G, it.dobra).length) }; it.m = 'dobra'; L.h = Math.max(L.h, it.g.h); }
    }
    hL += L.h;
  }
  const util = Hm - K.ZH - shelf - tiraH;
  const gaps = Math.max(0, linhas.length - 1);
  if (hL + gaps * K.GAPL > util) return null;
  // nós pós-mix: cada coluna tem de caber em pé
  const porCol = {};
  for (const id of pos){ const m = modo(id), g = geo(G.nos[id], m, w[C.col[id]], R); porCol[C.col[id]] = (porCol[C.col[id]] || 0) + g.h + 10; cx[id] = {m, g}; }
  for (const c in porCol) if (porCol[c] > Hm - K.ZH - shelf) return null;
  // reparte o espaço que sobra entre as faixas (vão de até 48)
  const sobra = util - hL - gaps * K.GAPL, vao = K.GAPL + (gaps ? Math.min(48, sobra / gaps) : 0);
  let y = K.ZH + (acima.length ? K.TIRA + 6 : 0);
  const out = {W: Wm, H: Hm, X, w, gut, Kc: C.Kc, caixas: {}, sats: {}, tiras: [], avisos: [], faixas: [], shelf: shelf ? {y: Hm - shelf, h: shelf} : null};
  const tira = (fs, yy, lado) => out.tiras.push({lado, x: 0, y: yy, w: X[C.Kc - 1] + w[C.Kc - 1], h: K.TIRA, faixas: fs.map(f => f.l),
    resumo: fs.map(f => ({l: f.l, n: f.etapas.length, tags: dobraTags(G, f.etapas)}))});
  if (acima.length) tira(acima, K.ZH, 'cima');
  for (const L of linhas){
    let lo = 0, hi = 1e9;
    for (const it of L.its){ const g = it.g; lo = Math.max(lo, g.th ? g.th.y : K.HD + 4); hi = Math.min(hi, g.th ? g.th.y + g.th.h : g.h - 4); }
    out.faixas.push({l: L.f.l, y, h: L.h, fy: hi - lo >= 8 ? y + Math.round((lo + hi) / 2) : null});
    for (const it of L.its){
      const b = {x: X[it.col], y, w: w[it.col], h: it.g.h, modo: it.m, geo: it.g, col: it.col, lane: L.f.l};
      if (it.id) out.caixas[it.id] = b;
      else { const did = 'dobra:' + it.dobra[0]; b.dobra = it.dobra; b.tags = dobraTags(G, it.dobra); out.caixas[did] = b; }
    }
    y += L.h + vao;
  }
  if (abaixo.length) tira(abaixo, Math.min(y - vao + 6, Hm - shelf - K.TIRA), 'baixo');
  // ids escondidos (dobra horizontal ou tira) → quem os representa
  out.rep = {};
  for (const [id, b] of Object.entries(out.caixas)) if (b.dobra) for (const d of b.dobra) out.rep[d] = id;
  for (const t of out.tiras) for (const l of t.faixas) for (const id of G.faixas.find(f => f.l == l).etapas) out.rep[id] = 'tira:' + t.lado;
  // pós-mix na ordem das colunas, alinhados com o que entra
  const fyDe = b => b.lane != null ? out.faixas.find(f => f.l == b.lane)?.fy : null;
  const portaOut = id => { const r = out.rep[id] ? null : out.caixas[id]; if (r) return fyDe(r) ?? r.y + (r.geo.th ? r.geo.th.y + r.geo.th.h / 2 : r.h / 2);
    const rp = out.rep[id]; if (rp?.startsWith('tira:')){ const t = out.tiras.find(t => 'tira:' + t.lado == rp); return t.y + t.h / 2; }
    const d = out.caixas[rp]; return fyDe(d) ?? d.y + d.h / 2; };
  for (const id of pos.sort((a, b) => C.col[a] - C.col[b])){
    const no = G.nos[id], {m, g} = cx[id], c = C.col[id];
    let top, alvo;
    if (no.en){ const ys = no.en.map(e => portaOut(e.de)); alvo = (Math.min(...ys) + Math.max(...ys)) / 2;
      top = alvo - (g.ens[0].l1 + g.ens[g.ens.length - 1].l1) / 2; }
    else { alvo = portaOut(no.de); top = alvo - (g.th.y + g.th.h / 2); }
    top = Math.max(K.ZH + 10, Math.min(Hm - shelf - g.h, Math.round(top)));   // 10 de folga no topo: um desvio passa por cima
    out.caixas[id] = {x: X[c], y: top, w: w[c], h: g.h, modo: m, geo: g, col: c, alvo};
  }
  // mesma coluna: empurra pra não encavalar
  const cols = {}; for (const id of pos) (cols[C.col[id]] ||= []).push(id);
  for (const ids of Object.values(cols)){
    // pela altura do fio que chega (a caixa em foco, mais alta, não pula a vizinha); empate: em cima a que recebe de mais longe (o fio dela passa por cima)
    const deCol = id => { const no = G.nos[id], ds = no.en ? no.en.map(e => e.de) : [no.de]; return Math.min(...ds.map(d => out.caixas[d]?.col ?? C.col[d] ?? 0)); };
    ids.sort((a, b) => Math.abs(out.caixas[a].alvo - out.caixas[b].alvo) < 12 ? deCol(a) - deCol(b) : out.caixas[a].alvo - out.caixas[b].alvo);
    for (let i = 1; i < ids.length; i++){ const p = out.caixas[ids[i - 1]], q = out.caixas[ids[i]]; if (q.y < p.y + p.h + 12) q.y = p.y + p.h + 12; }
    const u = out.caixas[ids[ids.length - 1]], exc = u.y + u.h - (Hm - shelf);
    if (exc > 0) for (const id of ids) out.caixas[id].y = Math.max(K.ZH, out.caixas[id].y - exc);
  }
  // satélites: o botão com ADSR embaixo da caixa que ele move; as cenas embaixo das saídas
  const fundo = c => Math.max(K.ZH, ...Object.values(out.caixas).filter(b => b.col == c).map(b => b.y + b.h));
  for (const [bid, bt] of Object.entries(G.botoes || {})){
    const c = out.caixas[bt.alvo[0]]?.col; if (c == null) continue;
    const y0 = fundo(c) + 12, cabe = Hm - shelf - y0;
    const h = cabe >= K.SAT_J && w[c] >= 140 ? K.SAT_J : cabe >= K.SAT_JM ? K.SAT_JM : 0;
    if (h) out.sats[bid] = {x: X[c], y: y0, w: w[c], h, modo: h == K.SAT_J ? 'cheia' : 'mini', col: c};
    else out.avisos.push(`botão ${bid} sem lugar no mapa: Ctrl+K acha`);
  }
  { const c = C.n - 1, y0 = fundo(c) + 10, cabe = Hm - shelf - y0; if (cabe >= K.SAT_C) out.sats.CENAS = {x: X[c], y: y0, w: w[c], h: Math.min(cabe, 170), col: c}; }
  // zonas (níveis)
  const nivCol = Array(C.n).fill(0).map((_, c) => c == 0 ? 1 : c < C.Kc ? 2 : Math.max(3, ...pos.filter(id => C.col[id] == c).map(id => G.nos[id].nv)));
  out.zonas = []; const NOME = {1: 'FONTE', 2: 'EFEITOS DA FAIXA', 3: 'MIX', 4: 'EFEITOS GERAIS', 5: 'SAÍDA'};
  for (let c = 0; c < C.n; c++){
    const n = nivCol[c], l = c == 0 ? 0 : X[c] - gut[c] / 2 - (c == 0 ? 0 : 0);
    const z = out.zonas[out.zonas.length - 1];
    if (z && z.n == n) z.r = c + 1 < C.n ? X[c + 1] - gut[c + 1] / 2 : Wm; else out.zonas.push({n, t: NOME[n], x: c == 0 ? 0 : l, r: c + 1 < C.n ? X[c + 1] - gut[c + 1] / 2 : Wm});
  }
  out.col = C.col; out.entradas = C.entradas;
  return out;
}
function dobraTags(G, ids){ const t = []; for (const id of ids) for (const k of G.nos[id].cs || []) if (k.q != 'mao') t.push(k); return t; }

function cruzes(fios){
  const out = [], segs = f => f.pts.slice(1).map((p, i) => [f.pts[i], p]);
  for (let i = 0; i < fios.length; i++) for (let j = i + 1; j < fios.length; j++){ const f = fios[i], g = fios[j]; if (f.A == g.A) continue;
    let bate = false;
    for (const [a, b] of segs(f)) for (const [c, d] of segs(g)){
      const fh = a[1] == b[1], gh = c[1] == d[1];
      if (fh != gh){ const [h1, h2, v1, v2] = fh ? [a, b, c, d] : [c, d, a, b], x = v1[0], y = h1[1];
        if (x > Math.min(h1[0], h2[0]) + 1 && x < Math.max(h1[0], h2[0]) - 1 && y > Math.min(v1[1], v2[1]) + 1 && y < Math.max(v1[1], v2[1]) - 1) bate = true; }
      else { const k = fh ? 1 : 0, o = 1 - k;
        if (Math.abs(a[k] - c[k]) < 3 && Math.min(Math.max(a[o], b[o]), Math.max(c[o], d[o])) - Math.max(Math.min(a[o], b[o]), Math.min(c[o], d[o])) > 2) bate = true; }
    }
    if (bate) out.push([f, g]);
  }
  return out;
}

/* ── fios de imagem: cada um com até duas dobras, nos vãos; nunca por dentro de caixa nem por cima de plugue ── */
function rota(G, L){
  const obs = [];
  const add = (r, dono) => obs.push({...r, dono});
  for (const [id, b] of Object.entries(L.caixas)){
    add({x: b.x, y: b.y, w: b.w, h: b.h}, id);
    for (const p of b.geo.plugs || []) add({x: b.x - p.w, y: b.y + p.y + 1, w: p.w, h: p.h - 2}, id);
  }
  for (const [id, s] of Object.entries(L.sats)) add({x: s.x, y: s.y, w: s.w, h: s.h}, id);
  for (const t of L.tiras) add({x: t.x, y: t.y, w: t.w, h: t.h}, 'tira:' + t.lado);
  const pega = id => L.caixas[id] ? id : L.rep[id];
  const porta = (id, lado) => {
    const k = pega(id); if (!k) return null;
    if (k.startsWith('tira:')){ const t = L.tiras.find(t => 'tira:' + t.lado == k); return {x: t.x + t.w, y: t.y + t.h / 2, id: k, col: L.Kc - 1}; }
    const b = L.caixas[k], fy = b.lane != null ? L.faixas.find(f => f.l == b.lane)?.fy : null;
    const yy = fy ?? (b.geo.th ? b.y + b.geo.th.y + b.geo.th.h / 2 : b.y + b.h / 2);
    return {x: lado == 'out' ? b.x + b.w : b.x, y: Math.round(yy), id: k, col: b.col};
  };
  const arestas = [];
  // dentro das faixas: em sequência; ramo = de onde a faixa sai
  for (const f of G.faixas){
    let ant = f.de ? f.de : null;
    for (const id of f.etapas){ const a = ant && pega(ant), b = pega(id); if (a && b && a != b) arestas.push({de: ant, para: id}); ant = id; }
  }
  for (const [id, no] of Object.entries(G.nos)){
    if (no.de && L.caixas[id]) arestas.push({de: no.de, para: id});
    (no.en || []).forEach((e, i) => arestas.push({de: e.de, para: id, en: i}));
  }
  /* Os fios. Reto e ramo da tira = fixo. Quem desce num vão tem a lista dos vãos possíveis (o mais perto do destino primeiro); quem
     precisa de desvio tem a lista de alturas. Monta com a primeira opção de cada um; se sobrar cruzamento, troca a opção só dos fios
     que cruzam e fica com a de menos cruzamentos (busca local: só gasta quando há o que melhorar). */
  const visto = new Set(), nos = [], fixos = [], pend = [], desvios = [], av0 = [];
  let fios = [], usados = [], avisos = [];
  const livre = (x1, y1, x2, y2, A, B) => {
    const lx = Math.min(x1, x2), hx = Math.max(x1, x2), ly = Math.min(y1, y2), hy = Math.max(y1, y2);
    for (const o of obs){
      if (o.dono == A && lx >= o.x + o.w - 1) continue;   // a própria caixa de onde sai
      if (o.dono == B && hx <= o.x + 1) continue;         // a caixa onde chega (o plugue dela, no vão, conta)
      if (hx > o.x + .5 && lx < o.x + o.w - .5 && hy > o.y + .5 && ly < o.y + o.h - .5) return false; }
    return true;
  };
  const caminhoOk = (s, t, x, A, B) => livre(s.x, s.y, x, s.y, A, B) && livre(x, s.y, x, t.y, A, B) && livre(x, t.y, t.x, t.y, A, B);
  // onde cabe um trilho no vão da coluna c: depois do toco que sai da origem, antes do pedaço reto da seta
  const faixaX = (c, s, t) => [Math.round(Math.max(L.X[c] - L.gut[c] + 6, s.x + 8)), Math.round(Math.min(L.X[c] - 6, t.x - 14))];
  /* Trilhos de um vão. O que sai da mesma origem divide UM trilho (abre no quadradinho). Ordem que não cruza: quem desce, o destino mais alto
     mais perto da caixa; quem sobe, o destino mais baixo mais perto; dois trilhos nunca na mesma reta (pareceriam um fio só). */
  const trilhos = () => {
    const porVao = {}; for (const p of [...pend, ...partes]) ((porVao[p.c] ||= {})[p.A] ||= []).push(p);
    for (const [c, grupos] of Object.entries(porVao)){
      const gs = Object.values(grupos).map(ms => { const ys = ms.map(m => m.t.y), s0 = ms[0].s.y;
        return {ms, a: Math.min(s0, ...ys), b: Math.max(s0, ...ys), sobe: ys.every(y => y < s0), top: Math.min(...ys), pe: Math.max(...ys)}; });
      gs.sort((g, h) => (g.sobe - h.sobe) || (g.sobe ? h.pe - g.pe : g.top - h.top));
      const [lo, hi] = gs.reduce(([l, r], g) => g.ms.reduce(([l2, r2], m) => { const [a, b] = faixaX(+c, m.s, m.t); return [Math.max(l2, a), Math.min(r2, b)]; }, [l, r]), [-1e9, 1e9]);
      const ini = Math.round(Math.min(hi, (lo + hi) / 2 + (gs.length - 1) * K.SLOT / 2));
      const xs = []; for (let x = ini; x >= lo; x -= K.SLOT) xs.push(x); for (let x = ini + K.SLOT; x <= hi; x += K.SLOT) xs.push(x);
      for (let x = Math.min(lo, ini) - 3; x >= L.X[c] - L.gut[c] + 3; x -= 3) xs.push(x);
      const postos = [];
      for (const g of gs){
        const serve = (x, emOrdem) => g.ms.every(m => caminhoOk(m.s, m.t, x, m.A, m.B)) && postos.every(p => Math.abs(p.x - x) >= 4 &&
          !(emOrdem && x > p.x && g.a < p.b && g.b > p.a)) && !usados.some(u => u.de != g.ms[0].A && Math.abs(u.x - x) < 4 && g.a < Math.max(u.a, u.b) && g.b > Math.min(u.a, u.b));
        let x = xs.find(x => serve(x, 1)) ?? xs.find(x => serve(x, 0));
        if (x == null){ x = hi; for (const m of g.ms) avisos.push(`fio ${m.a.de} → ${m.a.para} sem caminho livre`); }
        postos.push({x, a: g.a, b: g.b}); usados.push({x, a: g.a, b: g.b, de: g.ms[0].A});
        for (const m of g.ms){ const f = m.fio([[m.s.x, m.s.y], [x, m.s.y], [x, m.t.y], [m.t.x, m.t.y]]); if (f) fios.push(f); }
      }
    }
  };
  const corredores = () => { const ys = []; const fs = L.faixas; for (let i = 0; i + 1 < fs.length; i++) ys.push(Math.round((fs[i].y + fs[i].h + fs[i + 1].y) / 2)); return ys; };
  for (const a of arestas){
    const s = porta(a.de, 'out'); if (!s) continue;
    let t;
    if (a.en != null){ const b = L.caixas[a.para]; if (!b) continue; t = {x: b.x, y: Math.round(b.y + b.geo.ens[a.en].l1), id: a.para, col: b.col}; }
    else { t = porta(a.para, 'in'); if (!t || t.id.startsWith('tira:')) continue; }
    if (s.id == t.id) continue;
    const chave = s.id + '>' + t.id + '>' + (a.en ?? ''); if (visto.has(chave)) continue; visto.add(chave);
    const A = s.id, B = t.id, fio = pts => ({de: a.de, para: a.para, en: a.en, A, B, pts, a});
    if (A.startsWith('tira:') && t.col < L.Kc){   // a faixa escondida é de onde sai um ramo: o fio desce (ou sobe) da tira até a caixa
      const tr = L.tiras.find(x => 'tira:' + x.lado == A), xg = Math.round(L.X[t.col] - L.gut[t.col] / 2), y0 = tr.lado == 'cima' ? tr.y + tr.h : tr.y;
      fixos.push({f: fio([[xg, y0], [xg, t.y], [t.x, t.y]]), u: [{x: xg, a: y0, b: t.y, de: A}]}); continue;
    }
    if (Math.abs(s.y - t.y) < 3 && livre(s.x, s.y, t.x, s.y, A, B)){ t.y = s.y; fixos.push({f: fio([[s.x, s.y], [t.x, t.y]]), u: []}); continue; }
    // os vãos onde dá pra descer, do destino pra trás
    const cs = []; for (let c = t.col; c > s.col && c >= 0; c--){ const [lo, hi] = faixaX(c, s, t); for (let x = hi; x >= lo; x -= 2) if (caminhoOk(s, t, x, A, B)){ cs.push(c); break; } }
    if (cs.length){ pend.push({a, s, t, A, B, fio, cs, c: cs[0]}); continue; }
    // desvio com duas dobras: logo acima ou abaixo de cada caixa no caminho, os corredores entre faixas, o topo e o pé; o mais curto primeiro
    const pe = L.H - (L.shelf ? L.shelf.h : 0) - 6, ys = new Set([...corredores(), pe, K.ZH + 2]);
    for (const o of obs) if (o.x < t.x && o.x + o.w > s.x){ ys.add(Math.round(o.y - 7)); ys.add(Math.round(o.y + o.h + 7)); }
    const custo = y => Math.abs(y - s.y) + Math.abs(y - t.y), ops = [];
    for (const cy of [...ys].filter(y => y >= K.ZH + 2 && y <= pe).sort((a, b) => custo(a) - custo(b))){
      busca: for (let ca = s.col + 1; ca <= t.col; ca++) for (let cb = t.col; cb >= ca; cb--){
        const xa = Math.round(L.X[ca] - L.gut[ca] / 2), xb = Math.round(L.X[cb] - L.gut[cb] / 2);
        if (xa <= s.x || xb >= t.x || xb < xa) continue;
        for (const dx of [0, 6, -6, 12]){
          const xa2 = xa + dx, xb2 = xb + dx;
          if (livre(s.x, s.y, xa2, s.y, A, B) && livre(xa2, s.y, xa2, cy, A, B) && livre(xa2, cy, xb2, cy, A, B) && livre(xb2, cy, xb2, t.y, A, B) && livre(xb2, t.y, t.x, t.y, A, B)){
            ops.push({ca, cb, cy, xa: xa2, xb: xb2});   // e a mesma altura 6 acima e abaixo: dois desvios no mesmo corredor não deitam um no outro
            for (const v of [cy + 6, cy - 6]) if (v >= K.ZH + 2 && v <= pe && livre(xa2, s.y, xa2, v, A, B) && livre(xa2, v, xb2, v, A, B) && livre(xb2, v, xb2, t.y, A, B)) ops.push({ca, cb, cy: v, xa: xa2, xb: xb2});
            break busca; }
        }
      }
      if (ops.length >= 12) break;
    }
    if (ops.length){ desvios.push({a, A, B, s, t, fio, ops, k: 0}); continue; }
    av0.push(`fio ${a.de} → ${a.para} sem caminho livre`); const x = Math.round((s.x + t.x) / 2);
    fixos.push({f: fio([[s.x, s.y], [x, s.y], [x, t.y], [t.x, t.y]]), u: []});
  }
  // as duas descidas de cada desvio viram trilhos dos vãos delas (a de volta conta como uma origem à parte): entram na mesma ordem dos outros
  let partes = [];
  const arma = () => {
    fios = fixos.map(x => x.f); usados = fixos.flatMap(x => x.u); avisos = [...av0]; partes = [];
    for (const d of desvios){ const o = d.ops[d.k], ini = o.ca == o.cb ? o.xa : L.X[o.cb] - L.gut[o.cb] - 2;
      partes.push({a: d.a, A: d.A, B: d.B, s: d.s, t: {x: o.xb, y: o.cy}, c: o.ca, fio: pts => (d.x1 = pts[1][0], null)},
                  {a: d.a, A: d.A + '~', B: d.B, s: {x: ini, y: o.cy}, t: d.t, c: o.cb, fio: pts => (d.x2 = pts[1][0], null)}); }
    trilhos();
    for (const d of desvios){ const {s, t} = d, cy = d.ops[d.k].cy; fios.push(d.fio([[s.x, s.y], [d.x1, s.y], [d.x1, cy], [d.x2, cy], [d.x2, t.y], [t.x, t.y]])); }
  };
  const nota = () => { arma(); return cruzes(fios).length * 1000 + avisos.length * 5000 + pend.reduce((n, p) => n + p.cs.indexOf(p.c), 0) + desvios.reduce((n, d) => n + d.k, 0); };
  let melhor = nota();
  for (let volta = 0; volta < 3 && melhor >= 1000; volta++){
    const ruins = new Set(cruzes(fios).flatMap(([f, g]) => [f.a, g.a])); let mudou = false;
    const tenta1 = (o, campo, vals) => { for (const v of vals){ if (v == o[campo]) continue; const old = o[campo]; o[campo] = v; const n = nota(); if (n < melhor){ melhor = n; mudou = true; } else o[campo] = old; } };
    for (const p of pend) if (ruins.has(p.a)) tenta1(p, 'c', p.cs);
    for (const d of desvios) if (ruins.has(d.a)) tenta1(d, 'k', d.ops.map((_, i) => i));
    if (!mudou) break;
  }
  arma();
  // ramo: onde dois fios da mesma origem se separam (depois de andarem juntos) → quadradinho branco
  const dir = (p, q) => [Math.sign(q[0] - p[0]), Math.sign(q[1] - p[1])] + '';
  const separa = (P, Q) => { let i = 1, j = 1, cur = P[0];
    while (i < P.length && j < Q.length){
      if (dir(cur, P[i]) != dir(cur, Q[j])) return cur;
      const lp = Math.abs(P[i][0] - cur[0]) + Math.abs(P[i][1] - cur[1]), lq = Math.abs(Q[j][0] - cur[0]) + Math.abs(Q[j][1] - cur[1]);
      if (lp < lq){ cur = P[i]; i++; } else if (lq < lp){ cur = Q[j]; j++; } else { cur = P[i]; i++; j++; } }
    return null; };
  const visto2 = new Set();
  for (const f of fios) for (const g of fios) if (f != g && f.A == g.A && f.pts[0] + '' == g.pts[0] + ''){
    const p = separa(f.pts, g.pts); if (p && p + '' != f.pts[0] + '' && !visto2.has(p + '')){ visto2.add(p + ''); nos.push(p); } }
  L.fios = fios; L.nos = nos; L.avisos.push(...avisos);
  return L;
}

return {monta, cruzes, geo, tagTxt, tagW, sinal, dobItens, K, cw};
})();
if (typeof module != 'undefined') module.exports = LY;
