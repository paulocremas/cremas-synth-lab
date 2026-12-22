/* PRISMA · clicável da fusão 2, "mapa com caixas". ESTADO → DESENHO: todo gesto (tecla, clique, arrasto, MIDI de mentira) muda S e chama
   pinta(); o laço de animação só atualiza o que anda (LFO, batida, ADSR) no lugar, sem refazer nada. O layout é o de layout.js (puro). */
{
const Z = document.getElementById('z');
const IMG = '../rodada3/img/', BPM = 128, P = 60 / BPM, HOLD_MS = 450;
const NIVEL = {1: 'fonte', 2: 'efeitos da faixa', 3: 'mix', 4: 'efeitos gerais', 5: 'saída'};
let U = 1, W = 1280, H = 720, L = null, VIVOS = [], T0 = performance.now();
const agora = () => (performance.now() - T0) / 1000;
const esc = s => String(s).replace(/[&<>"]/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[ch]));
const fold = t => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

/* ── estado ── */
const FOCO0 = {pequena: {id: 'A3', ci: 1}, grande: {id: 'B3', ci: 1}, lotada: {id: 'B3', ci: 1}};
const S = {tipo: 'pequena', mesas: mesas('pequena'), noAr: 'intro', proxima: null, pre: false, preJeito: 'moldura', foco: {...FOCO0.pequena},
  painel: null, qmSel: 0, qmAlvo: -1, learn: null, blk: false, f7: 31, aj: false, pal: null, lado: false, undo: [], toast: null,
  bt: {on: false, presses: 0, st: {}, y: 0, t0: 0, ph: 'r'}, ultBat: -1};
const mesaNome = () => S.pre ? S.proxima : S.noAr;
const mesa = () => S.mesas[mesaNome()];
const noDe = (G, id) => id == 'J' ? G.botoes.J : G.nos[id];
const ctls = (G, id) => { const n = noDe(G, id); return n ? todosCs(n) : []; };
const ctl = (G, id, ci) => ctls(G, id)[ci];
const ehSaida = (G, id) => G.nos[id]?.nv == 5;
/* a SAÍDA no PRÉ é a do ar: mostra a mesa do ar, não a da próxima */
const noVisto = (G, id) => S.pre && ehSaida(G, id) ? S.mesas[S.noAr].nos[id] : noDe(G, id);
const corDe = (G, id) => (S.pre && ehSaida(G, id) ? S.mesas[S.noAr] : G).cor;

/* ── tempo: batida a 128, LFOs, som de mentira ── */
const fase = () => (agora() / P) % 1, nBat = () => Math.floor(agora() / P);
const grave = () => Math.max(0, Math.min(1, .5 + .28 * Math.sin(2 * Math.PI * agora() / (4 * P)) + .22 * Math.exp(-fase() * 4)));
function vivo(k){
  if (k.off) return k.v;
  let x = null;
  if (k.q == 'alt') x = k.r == 'LFO2' ? (agora() / (16 * P)) % 1 : .5 + .5 * Math.sin(2 * Math.PI * agora() / (4 * P));
  else if (k.q == 'som') x = k.r == 'GRAVE' ? grave() : k.r == 'KICK' ? Math.exp(-fase() * 5) : null;
  else if (k.q == 'tec') x = S.bt.y;
  if (x == null || k.lo == null) return k.v;
  if (k.mais) x = Math.min(1, x + .15 * grave());
  return Math.round(k.lo + (k.hi - k.lo) * x);
}
/* ── o BOTÃO: a conta do dash_data.btn_step (segurar = três retas; disparar = sobe, assenta e cai sozinho) ── */
const btnS = k => .01 + 4 * k * k;
const fmtS = v => btnS(v / 100).toFixed(2).replace('.', ',') + ' s';
function envAD(a, d, x, h){ if (x < 0) return 0; if (x < a) return x / a; if (x < a + h) return 1; const t = (x - a - h) / d; return t < 1 ? (1 - t) ** 2 : 0; }
function btnStep(cs, st, now, on, presses){
  const g = cs[0].v ? 0 : 1, q = cs[1].v / 100, ta = btnS(cs[2].v / 100), sl = cs[4].v / 100, td = sl < 1 ? btnS(cs[3].v / 100) : 0, tr = btnS(cs[5].v / 100);
  if (!('c' in st)) Object.assign(st, {c: presses, t0: -1e9, y: 0, t: now, ph: 'r'});
  if (presses != st.c){ if (presses > st.c){ st.t0 = now; st.ph = 'a'; } st.c = presses; }
  let y;
  if (g){
    const dt = Math.max(0, now - st.t); y = st.y; let ph = st.ph;
    if (on || now - st.t0 < ta){
      if (ph == 'r') ph = 'a';
      if (ph == 'a'){ y += dt / ta; if (y >= 1){ y = 1; ph = 'd'; st.ts = now; } }
      else if (ph == 'd'){ y = td > 0 ? y - dt / td * (1 - sl) : sl; if (y <= sl){ y = sl; ph = 's'; st.ts = now; } }
      else y = sl;
    } else { if (ph != 'r') st.yr = Math.max(y, 1e-6); y = Math.max(0, y - dt / tr * (st.yr || 1)); ph = 'r'; }
    st.y = y; st.ph = ph;
  } else {
    const x = now - st.t0, h = Math.max(0, .12 - ta - td - tr);
    if (x < ta + td || td <= 0) y = td <= 0 ? envAD(ta, tr, x, h) : x < 0 ? 0 : x < ta ? x / ta : 1 - (1 - sl) * (x - ta) / td;
    else { const u = Math.max(0, (x - ta - td - h) / tr); y = u < 1 ? sl * (1 - u) ** 2 : 0; }
    st.ph = x < ta ? 'a' : x < ta + td ? 'd' : y > 0 ? 'r' : 'r'; st.y = y;
  }
  st.t = now; return y * q;
}

/* ── desfazer: uma foto da mesa antes de cada mudança (gestos seguidos no mesmo controle = uma foto só) ── */
let ultGuarda = {k: '', t: 0};
function guarda(chave = ''){
  const t = performance.now(); if (chave && chave == ultGuarda.k && t - ultGuarda.t < 700){ ultGuarda.t = t; return; }
  ultGuarda = {k: chave, t}; S.undo.push({cena: mesaNome(), j: JSON.stringify(mesa())}); if (S.undo.length > 60) S.undo.shift();
}
function desfaz(){ const u = S.undo.pop(); if (!u) return aviso('nada pra desfazer'); S.mesas[u.cena] = JSON.parse(u.j); aviso('desfeito'); pinta(); }

/* ── avisos ── */
let toastT = 0;
function aviso(t){ S.toast = t; clearTimeout(toastT); toastT = setTimeout(() => { S.toast = null; pintaOv(); }, 2600); pintaOv(); }

/* ── MIDI de mentira: o fader F7. Pegada (soft takeover): longe do valor = não manda; cruzou = pega (●) e passa a mandar ── */
function f7Alvo(G){ for (const id of [...Object.keys(G.nos), 'J']) { const cs = ctls(G, id); const i = cs.findIndex(k => k.q == 'midi' && k.r == 'F7'); if (i >= 0) return {id, ci: i, k: cs[i]}; } return null; }
function soltaMidi(){ const a = f7Alvo(mesa()); if (a){ a.k.p = Math.abs(a.k.v - S.f7) < 1 ? 1 : 0; a.k.fis = S.f7; } }
function moveF7(v){
  v = Math.max(0, Math.min(100, Math.round(v))); const a0 = S.f7; if (v == a0) return; S.f7 = v;
  const G = mesa();
  if (S.learn){ aprende(G); pinta(); return; }
  const a = f7Alvo(G);
  if (a){ const k = a.k;
    if (k.p){ guarda('f7'); k.v = v; }
    else if ((a0 - k.v) * (v - k.v) <= 0){ guarda('f7'); k.p = 1; k.v = v; aviso(`F7 pegou ${a.id} › ${k.n} em ${v}`); }
    k.fis = v; }
  pinta();
}
/* learn: o alvo é o controle em foco; mexer no aparelho liga o F7 nele (e solta de onde estava) */
function aprende(G){
  const {id, ci} = S.foco, k = ctl(G, id, ci);
  if (!k || k.os){ aviso('escolha um controle com valor'); return; }
  guarda();
  const a = f7Alvo(G); if (a && a.k != k){ Object.assign(a.k, {q: 'mao', r: ''}); delete a.k.p; delete a.k.fis; }
  Object.assign(k, {q: 'midi', r: 'F7', p: Math.abs(k.v - S.f7) < 1 ? 1 : 0, fis: S.f7}); delete k.g; delete k.lo; delete k.hi; delete k.off;
  aviso(`F7 → ${noDe(G, id).nm} › ${k.n}`);
  if (S.learn.modo == 'tiro') S.learn = null;
}

/* ── mudar o valor de um controle (− +, arrasto, lente) ── */
function muda(G, id, ci, d, abs){
  const k = ctl(G, id, ci); if (!k) return;
  if (S.pre && ehSaida(G, id)) return aviso('no PRÉ a SAÍDA é a do ar: P sai do PRÉ pra mexer nela');
  guarda(id + ':' + ci);
  if (k.os){ const n = k.os.length; k.v = abs != null ? Math.min(n - 1, Math.floor(abs / 100 * n)) : (k.v + Math.sign(d) + n) % n; }
  else if (k.lista){ k.li = abs != null ? Math.min(k.lista - 1, Math.floor(abs / 100 * k.lista)) : (k.li + Math.sign(d) + k.lista) % k.lista; aviso(`lista: ${k.li + 1}/${k.lista}`); }
  else if (k.lo != null && k.q != 'mao'){ const w = k.hi - k.lo, c = abs != null ? abs - w / 2 : k.lo + d; k.lo = Math.max(0, Math.min(100 - w, Math.round(c))); k.hi = k.lo + w; }
  else {
    k.v = Math.max(0, Math.min(100, Math.round(abs != null ? abs : k.v + d)));
    if (k.tx && k.n == 'posição'){ const s = Math.round(k.v / 100 * 18); k.tx = `0:${String(s).padStart(2, '0')}`; }
    if (k.q == 'midi' && k.r == 'F7'){ k.p = Math.abs(k.v - S.f7) < 1 ? 1 : 0; k.fis = S.f7; }
  }
  pinta();
}

/* ── o layout da vista de agora ── */
const ALT = {har: 28, top: 26, vis: 25, tk: 26, mg: 8};
function altMain(){ return H - ALT.har - ALT.top - ALT.vis - ALT.tk - ALT.mg; }
function altPainel(hm){ return S.painel == 'lente' ? Math.round(Math.max(236, Math.min(330, hm * .44))) : S.painel == 'qm' ? 118 : 0; }
function calcula(){
  const G = mesa(), hm = altMain(), hp = altPainel(hm), hl = S.learn?.modo == 'sessao' ? 32 : 0;
  L = LY.monta(G, {foco: S.foco.id, Wm: W - 16, Hm: hm - hp - (hp ? 10 : 0) - hl, qm: S.painel == 'qm', pre: S.pre});
  if (L){ L.top = hl; L.hp = hp; L.hm = hm; }
  return G;
}

/* ── peças do desenho ── */
const tagH = (k, big) => k.q == 'mao' ? (big ? '<span class="tg mao">só a mão</span>' : '') :
  `<span class="tg ${k.q} ${k.off || (k.fis != null && !k.p) ? 'oco' : ''}">${esc(LY.tagTxt(k, big))}</span>`;
function valTxt(k, v){ return k.os ? k.os[k.v] : k.lista ? `${k.li + 1}/${k.lista} ▶▶` : k.seg ? fmtS(k.v) : k.tx || v; }
function barH(k, v){
  if (k.os) return `<span class="seg">${k.os.map((_, i) => `<i class="${i == k.v ? 'on' : ''}"></i>`).join('')}</span>`;
  if (k.lista) return `<span class="seg">${Array.from({length: k.lista}, (_, i) => `<i class="${i == k.li ? 'on' : ''}"></i>`).join('')}</span>`;
  if (k.lo != null && k.q != 'mao') return `<span class="bar"><i class="fa" style="left:${k.lo}%;width:${k.hi - k.lo}%"></i><i class="fx" style="left:${k.lo}%;width:${Math.max(0, v - k.lo)}%"></i><i class="vv" style="left:${v}%"></i></span>`;
  const esp = k.q == 'midi' && !k.p && k.fis != null;
  return `<span class="bar"><i class="fx" style="width:${k.v}%"></i>${esp ? `<i class="vv" style="left:${k.v}%"></i><i class="fi" style="left:${k.fis}%"></i>` : ''}${k.marca ? `<i class="vv" style="left:${k.marca}%"></i>` : ''}</span>`;
}
function sub(k){
  if (k.s) return k.s;
  if (k.off) return `${k.r} pausado: o valor fica parado em ${k.v} · X solta a pausa`;
  if (k.q == 'midi' && k.fis != null && !k.p) return `fader em ${k.fis}: ${k.fis < k.v ? 'suba' : 'desça'} até ${k.v} pra pegar`;
  if (k.q == 'midi') return 'pegou · manda direto';
  if (k.lo != null && k.q != 'mao') return `anda de ${k.lo} a ${k.hi}` + (k.mais ? ` · junto com ${k.mais}` : '') + (k.g == '∞' ? ' · gira sem fim' : '') + (k.g == '!' ? ' · a cada batida' : '') + (k.q == 'tec' ? ` · segure ${k.r}` : '') + ' · − + move a faixa';
  if (k.os) return '− + troca';
  if (k.seg) return 'tempo = 10 ms + 4 s × knob²';
  return 'só a mão · − + muda';
}
function rowH(G, id, ci, k, modo, o = {}){
  const v = vivo(k), key = `${id}:${ci}`, wt = k.q == 'midi' && !k.p && k.fis != null;
  const nb = o.nb ? `<i class="nb">${o.nb}</i>` : '';
  const pl = modo == 'cheia' && k.q != 'mao' ? `<span class="pl ${k.q}">${tagH(k)}</span>` : '';
  const q = modo == 'cheia' ? '' : `<span class="q">${tagH(k)}</span>`;
  return `<div class="r ${k.q} ${wt ? 'wt' : ''} ${o.cf ? 'cf' : ''} ${o.nb ? 'alvo' : ''}" data-k="${key}" style="top:${o.y}px;height:${o.h}px">${pl}<span class="n">${nb}${esc(o.nome || k.n)}</span><span class="v">${esc(valTxt(k, v))}</span>${modo == 'mini' ? '' : barH(k, v)}${q}</div>`;
}
const imgH = (G, id, im) => `<img src="${IMG}${im}.jpg" alt="" style="filter:hue-rotate(${corDe(G, id)}deg)">`;
function alvosQm(G){ const m = movers(G)[S.qmSel]; return m ? m.alvos : []; }
function caixaH(G, id, b){
  const foco = focoCaixa() == id, sty = `left:${b.x}px;top:${b.y}px;width:${b.w}px;height:${b.h}px`;
  if (b.dobra){
    const linhas = [`<span>${b.dobra.join(' ')}</span>`, ...b.tags.slice(0, 2).map(k => `<span class="x">${tagH(k)}</span>`)];
    return `<section class="bx dob dobra ${foco ? 'foco' : ''}" data-id="${id}" style="${sty}"><h3><b>⋯</b><span>+${b.dobra.length} dobradas</span></h3><div class="dl" style="top:${LY.K.HD + 3}px;flex-direction:column">${linhas.join('')}</div></section>`;
  }
  const no = noVisto(G, id), g = b.geo, m = b.modo, sai = no.nv == 5, al = S.painel == 'qm' ? alvosQm(G) : [];
  const nbDe = ci => { const i = al.findIndex(a => a.id == id && a.ci == ci); return i < 0 ? 0 : i + 1; };
  const im = (S.bt.y > .3 && (sai || G.botoes?.J?.alvo[0] == id)) ? 'flash' : no.im;
  let h = `<section class="bx ${m} ${foco ? 'foco' : ''} ${sai ? 'sai' : ''} ${al.some(a => a.id == id) ? 'temalvo' : ''}" data-id="${id}" style="${sty}">`;
  h += `<h3>${sai ? '' : `<b>${id}</b>`}<span>${esc(no.nm)}</span>${m == 'dob' ? '' : `<span class="lg">${sai ? '● NO AR' : no.ref ? esc(no.ref) : '■'}</span>`}</h3>`;
  h += `<div class="th" data-p="${id}" style="top:${g.th.y}px;height:${g.th.h}px;${m == 'dob' ? 'left:4px;right:4px' : ''}">${imgH(G, id, im)}</div>`;
  if (m == 'dob'){
    h += `<div class="dl" style="top:${g.th.y + g.th.h + 2}px">${g.itens.map(t => t.k ? `<span class="x">${nbDe(todosCs(no).indexOf(t.k)) ? `<i class="nb" style="--c:var(--${t.k.q})">${nbDe(todosCs(no).indexOf(t.k))}</i>` : ''}${tagH(t.k)}<span data-k="${id}:${todosCs(no).indexOf(t.k)}" class="dv">${esc(valTxt(t.k, vivo(t.k)))}</span></span>` : `<span class="${t.mao ? 'm' : ''}">${esc(t.txt)}</span>`).join('')}</div>`;
    return h + '</section>';
  }
  const cs = no.cs || [];
  g.rows.forEach(r => { h += rowH(G, id, r.i, cs[r.i], m, {y: r.y, h: r.h, cf: foco && S.foco.ci == r.i, nb: nbDe(r.i)}); });
  g.ens.forEach(e => {
    const en = no.en[e.i], ci = cs.length + e.i;
    if (m == 'cheia'){ h += `<div class="en1" style="top:${e.y}px"><b>${esc(en.nm)}</b><span class="md">${esc(en.md)}</span></div>`;
      h += rowH(G, id, ci, en.c, m, {y: e.y + LY.K.L1, h: e.h - LY.K.L1, cf: foco && S.foco.ci == ci, nb: nbDe(ci)}); }
    else h += rowH(G, id, ci, en.c, m, {y: e.y, h: e.h, cf: foco && S.foco.ci == ci, nb: nbDe(ci), nome: `${en.nm} ${en.md}`});
  });
  g.inf.forEach((r, i) => { h += `<div class="info" style="top:${r.y}px;height:${r.h}px">${m == 'cheia' ? no.inf[i] : esc(no.infm || '')}</div>`; });
  return h + '</section>';
}
/* curva do ADSR em blocos, com o ponto onde a forma está agora */
function curvaSVG(w, h, n, cs, ponto){
  const a = cs[2].v / 100, d = cs[3].v / 100, s = cs[4].v / 100, r = cs[5].v / 100;
  const wa = .10 + .22 * a, wd = .12 + .25 * d, wr = .12 + .25 * r, ws = 1 - wa - wd - wr, cw = w / n;
  const y = x => x < wa ? x / wa : x < wa + wd ? 1 - (1 - s) * (x - wa) / wd : x < wa + wd + ws ? s : s * (1 - (x - wa - wd - ws) / wr);
  let g = ''; for (let i = 0; i < n; i++){ const v = y((i + .5) / n), bh = Math.max(1, Math.round(v * (h - 4)));
    g += `<rect x="${(i * cw).toFixed(1)}" y="${h - bh}" width="${(cw - 1).toFixed(1)}" height="${bh}" fill="${S.bt.y > 0 ? '#2fb5b5' : '#1f6f6f'}"/><rect x="${(i * cw).toFixed(1)}" y="${h - bh}" width="${(cw - 1).toFixed(1)}" height="2" fill="#3ee0e0"/>`; }
  if (ponto) for (const x of [wa, wa + wd, wa + wd + ws]) g += `<path d="M${(x * w).toFixed(1)} 0V${h}" stroke="#777" stroke-dasharray="2 3"/>`;
  return {svg: `<svg viewBox="0 0 ${w} ${h}" height="${h}" preserveAspectRatio="none">${g}</svg>`, P: [0, wa, wa + wd, wa + wd + ws, 1]};
}
/* onde o ponto está na curva (0..1), pela fase do botão */
function pontoX(cs){
  const st = S.bt.st, a = cs[2].v / 100, d = cs[3].v / 100, s = cs[4].v / 100, r = cs[5].v / 100;
  const wa = .10 + .22 * a, wd = .12 + .25 * d, wr = .12 + .25 * r, ws = 1 - wa - wd - wr, y = S.bt.y / (cs[1].v / 100 || 1);
  if (!(y > .002)) return null;
  if (st.ph == 'a') return wa * y;
  if (st.ph == 'd') return wa + wd * (s < 1 ? (1 - y) / (1 - s) : 1);
  if (st.ph == 's') return wa + wd + ws * Math.min(.95, (agora() - (st.ts || agora())) / 3);
  return wa + wd + ws + wr * (1 - y / Math.max(st.yr || s || 1, 1e-6));
}
function adH(G, b){
  const B = G.botoes.J, cs = B.cs, foco = focoCaixa() == 'J', alvo = B.alvo, ch = b.modo == 'cheia', cu = curvaSVG(b.w - 12, ch ? 40 : 22, ch ? 28 : 20, cs);
  return `<section class="ad ${S.bt.on || S.bt.y > .01 ? 'toca' : ''} ${foco ? 'foco' : ''}" data-id="J" style="left:${b.x}px;top:${b.y}px;width:${b.w}px;height:${b.h}px">
  <h3><kbd class="kj" style="margin:0;border-color:currentColor;color:inherit">J</kbd><b>FLASH</b>${ch ? `<span class="lg">${S.bt.on ? 'segurando' : '⌒'}</span>` : ''}</h3>
  <div style="padding:4px 6px 0;position:relative" class="cv">${cu.svg}<i class="pt" style="position:absolute;width:8px;height:8px;background:#fff;border:2px solid #000;display:none"></i></div>
  ${ch ? `<div class="vals"><span>quanto</span><span>${cs[1].v}</span><span>sobe</span><span>${fmtS(cs[2].v)}</span><span>assenta</span><span>${fmtS(cs[3].v)}</span><span>nível</span><span>${cs[4].v}</span><span>cai</span><span>${fmtS(cs[5].v)}</span></div>` : ''}
  <div class="pra">${ch ? '▸ ' : ''}<span style="color:var(--tec)">${alvo[0]}${ch ? ' ·' : ''} ${esc(ctl(G, alvo[0], alvo[1]).n)}</span></div></section>`;
}
function cenasH(b){
  const n = Math.min(CENAS.length, Math.floor((b.h - 24) / 18));
  return `<section class="cenas" style="left:${b.x}px;top:${b.y}px;width:${b.w}px;height:${b.h}px"><h3><b>CENAS</b><span class="lg">segure</span></h3><div style="height:3px"></div>${CENAS.slice(0, n).map(([nm, l]) => {
    const ar = nm == S.noAr, px = nm == S.proxima;
    return `<div data-cena="${nm}" style="color:${ar ? 'var(--ar)' : px ? 'var(--prox)' : 'var(--tx)'}"><kbd style="${ar || px ? 'color:inherit;border-color:currentColor' : ''}">${l}</kbd>${esc(nm)}${ar ? ' ●' : px ? ' ◆' : ''}</div>`; }).join('')}</section>`;
}
function fiosSVG(){
  let s = '';
  for (const f of L.fios){
    const p = f.pts, d = 'M' + p.map(([x, y], i) => (i == p.length - 1 ? [x - 7, y] : [x, y]).join(' ')).join('L');
    const [x, y] = p[p.length - 1];
    s += `<path d="${d}" fill="none" stroke="var(--fio)" stroke-width="2.5"/><path d="M${x - 8} ${y - 5}L${x} ${y}L${x - 8} ${y + 5}Z" fill="var(--fio)"/>`;
  }
  for (const [x, y] of L.nos) s += `<rect x="${x - 4}" y="${y - 4}" width="8" height="8" fill="var(--fio)"/>`;
  return `<svg class="w">${s}</svg>`;
}
function mapaH(G){
  let h = L.zonas.map(z => `<div class="zona" style="left:${z.x}px;width:${z.r - z.x}px;${z.x ? '' : 'border:0'}"><div class="nv" data-niv="${z.n}"><kbd>${z.n}</kbd><b>${z.t}</b></div></div>`).join('');
  for (const [id, b] of Object.entries(L.caixas)) h += caixaH(G, id, b);
  if (L.sats.J) h += adH(G, L.sats.J);
  if (L.sats.CENAS) h += cenasH(L.sats.CENAS);
  for (const t of L.tiras){ const cab = Math.floor((t.w - 12) / (11 * .602)), ini = `${t.lado == 'cima' ? '▲' : '▼'} +${t.faixas.length} faixa${t.faixas.length > 1 ? 's' : ''} dobrada${t.faixas.length > 1 ? 's' : ''}`, fim = '↑ ↓ abre';
    let usado = [...ini].length + [...fim].length + 4, meio = ''; const tags = new Map();
    for (const r of t.resumo){ const x = `${r.l}·${r.n}`; if (usado + x.length + 2 > cab) break; meio += `<span><b>${r.l}</b>·${r.n}</span>`; usado += x.length + 2; for (const k of r.tags) tags.set(k.q + k.r, k); }
    for (const k of tags.values()){ const n = [...LY.tagTxt(k)].length + 2; if (usado + n > cab) break; meio += tagH(k); usado += n; }
    h += `<div class="tira ${focoCaixa() == 'tira:' + t.lado ? 'foco' : ''}" data-tira="${t.lado}" style="left:${t.x}px;top:${t.y}px;width:${t.w}px;height:${t.h}px"><b>${ini}</b>${meio}<span>${fim}</span></div>`; }
  if (L.shelf) h += `<div class="shelf" style="top:${L.shelf.y}px;height:${L.shelf.h}px"><b>SOLTOS ${G.soltos.length}</b><span class="dim">sem ligação, não vão pro ar</span>${G.soltos.map(x => `<button data-solto="${esc(x)}" style="border-style:dashed">${esc(x)}</button>`).join('')}<span class="dim">clique liga depois do foco</span></div>`;
  h += fiosSVG();
  if (S.pre){ const u = L.X.length - 1; h += `<div class="preq" style="left:-4px;top:-2px;width:${L.X[u] - L.gut[u] + 11}px;height:${L.H + 4}px"></div>`; }
  return h;
}

/* ── lente (Z): a etapa em foco aberta embaixo, na largura toda; o mapa inteiro continua em cima ── */
function lenteH(G, h){
  const id = S.foco.id, no = noVisto(G, id), w = W - 16;
  const fc = focoCaixa(), b = L.caixas[fc] || L.sats[fc], ent = b ? `<i class="entalhe" style="left:${b.x + b.w / 2}px"></i>` : '';
  const cab = (t) => `<h3><b>${id}</b><span>${esc(no.nm)}</span><span>· ${t}</span><span class="lg">Z fecha · ← → anda pelo mapa · ↑ ↓ controle · − + muda (Shift = 10)</span></h3>`;
  const cs = todosCs(no), rb = Math.max(36, Math.min(50, Math.floor((h - 34) / Math.max(1, cs.length))));
  const linha = (k, ci, nome) => { const v = vivo(k), wt = k.q == 'midi' && !k.p && k.fis != null;
    return `<div class="r ${k.q} ${wt ? 'wt' : ''} ${S.foco.ci == ci ? 'cf' : ''}" data-k="${id}:${ci}" style="height:${rb}px"><span class="n">${esc(nome || k.n)}</span>${k.os ? `<span class="os">${k.os.map((o, i) => `<span class="${i == k.v ? 'on' : ''}" data-op="${i}">${esc(o)}</span>`).join('')}</span>` : `${barH(k, v)}<span class="v">${esc(valTxt(k, v))}</span>`}<span class="q">${tagH(k, 1)}</span><span class="sb">${esc(sub(k))}</span></div>`; };
  if (id == 'J'){
    const gw = Math.round(w * .46), ch = h - 22 - 30 - 38 - 14, cu = curvaSVG(gw, ch, Math.round(gw / 8), no.cs, 1), P = cu.P;
    const cel = (i, t, v) => `<span style="position:absolute;left:${P[i] * 100}%;width:${(P[i + 1] - P[i]) * 100}%;text-align:center;font-size:11px"><span class="dim">${t}</span><br><b>${v}</b></span>`;
    const al = G.botoes.J.alvo, ak = ctl(G, al[0], al[1]);
    return `<div class="painel" style="height:${h}px">${ent}<h3><kbd style="margin:0;border-color:#000;color:#000">J</kbd><b>FLASH</b><span>· botão com ADSR · segure J (ou o J da caixa)</span><span class="lg">Z fecha · ↑ ↓ knob · − + muda</span></h3>
    <div style="display:flex;gap:18px;padding:4px 10px"><div style="width:${gw}px;flex:none"><div style="height:24px;display:flex;align-items:center;gap:8px;font-size:12px"><span class="dim">agora</span><b class="ady">0</b><span class="dim">· move</span><span style="color:var(--tec)">${al[0]} › ${esc(ak.n)}</span><span class="dim">de ${ak.lo} a ${ak.hi}</span><span class="dim adt" style="margin-left:auto"></span></div>
    <div style="position:relative" class="cv">${cu.svg}<i class="pt" style="position:absolute;width:12px;height:12px;background:#fff;border:2px solid #000;outline:2px solid var(--tec);display:none"></i></div>
    <div style="position:relative;height:30px;border-top:1px solid #777;padding-top:2px;white-space:nowrap">${cel(0, 'sobe', fmtS(no.cs[2].v))}${cel(1, 'assenta', fmtS(no.cs[3].v))}${cel(2, 'nível', no.cs[4].v)}${cel(3, 'cai', fmtS(no.cs[5].v))}</div></div>
    <div class="big" style="flex:1;min-width:0">${no.cs.map((k, i) => linha(k, i)).join('')}</div></div></div>`.replace(/--rb/g, '');
  }
  const iw = Math.round((h - 34) * 16 / 9), im = (S.bt.y > .3 && (no.nv == 5 || G.botoes?.J?.alvo[0] == id)) ? 'flash' : no.im;
  const recebe = G.nos[id]?.de || (G.faixas.find(f => f.etapas.includes(id)) || {}).etapas?.[(G.faixas.find(f => f.etapas.includes(id)).etapas.indexOf(id)) - 1]
    || (G.faixas.find(f => f.etapas.includes(id)) || {}).de || '—';
  const manda = Object.entries(G.nos).filter(([k, n]) => n.de == id || (n.en || []).some(e => e.de == id)).map(([k]) => k).join(', ') ||
    (() => { const f = G.faixas.find(f => f.etapas.includes(id)); return f ? f.etapas[f.etapas.indexOf(id) + 1] || '—' : '—'; })();
  const info = `<div style="font-size:12px;line-height:1.5;white-space:nowrap;width:150px;flex:none"><span class="dim">nível</span><br><b>${no.nv} ${NIVEL[no.nv]}</b><br><span class="dim">recebe</span><br><b>${esc(recebe)}</b><br><span class="dim">manda pro</span><br><b>${esc(manda)}</b>${no.ref ? `<br><span class="dim">lê</span><br><b>${esc(no.ref)}</b>` : ''}</div>`;
  const lin = no.en ? no.en.map((e, i) => linha(e.c, (no.cs || []).length + i, `${e.nm} ${e.md}`)).join('') : (no.cs || []).map((k, i) => linha(k, i)).join('');
  return `<div class="painel" style="height:${h}px">${ent}${cab(`${no.nv} ${NIVEL[no.nv]}`)}<div style="display:flex;gap:16px;padding:6px 9px"><div style="width:${iw}px;height:${h - 34}px;flex:none;position:relative" class="th">${imgH(G, id, im)}</div>
  <div class="big" style="flex:1;min-width:0">${lin || (no.inf || []).map(x => `<div style="height:30px;font-size:14px;display:flex;gap:8px;align-items:center">${x}</div>`).join('')}</div>${info}</div></div>`;
}

/* ── quem mexe (Q): um bloco por fonte de movimento; escolher um acende os alvos no mapa com o número ── */
function movers(G){
  const m = new Map();
  for (const id of [...Object.keys(G.nos), 'J']){ const cs = ctls(G, id);
    cs.forEach((k, ci) => { if (k.q == 'mao') return; const key = k.q + ':' + k.r; if (!m.has(key)) m.set(key, {q: k.q, r: k.r, alvos: [], k}); m.get(key).alvos.push({id, ci, k}); }); }
  const ord = {midi: 0, alt: 1, som: 2, tec: 3};
  return [...m.values()].sort((a, b) => ord[a.q] - ord[b.q]);
}
function qmH(G, h){
  const ms = movers(G), w = W - 16, n = ms.length, bw = Math.floor((w - (n - 1) * 6) / n);
  return `<div class="painel qm" style="height:${h}px"><h3><b>Q QUEM MEXE</b><span>· ${n} movimentos nesta cena</span><span class="lg">← → escolhe · Enter vai até o alvo · X pausa · Del solta · Q fecha</span></h3>
  ${ms.map((m, i) => { const pa = m.alvos.every(a => a.k.off), k = m.k;
    return `<div class="nq ${m.q} ${i == S.qmSel ? 'pk' : ''} ${pa ? 'pausa' : ''}" data-mv="${i}" style="left:${i * (bw + 6)}px;top:28px;width:${bw}px;height:${h - 32}px">
    <span class="tg ${m.q} ${pa || (k.fis != null && !k.p) ? 'oco' : ''}">${esc(LY.tagTxt(pa ? {...k, off: 1} : k))}</span>
    <div style="height:16px;margin:5px 0 3px"><span class="bar" style="cursor:default" data-mvb="${i}"><i class="fx" style="width:0%"></i></span></div>
    <div class="d">move <b>${m.alvos.length}</b></div><div class="d">${pa ? 'pausado' : m.q == 'alt' ? (m.r == 'LFO2' ? '16 batidas' : '4 batidas') : m.q == 'som' ? (m.r == 'GRAVE' ? 'nível' : 'batida') : m.q == 'tec' ? 'ADSR' : 'aparelho'}</div></div>`; }).join('')}</div>`;
}

/* ── moldura: linha de cima, visor (caminho do foco) e teclas da hora ── */
function topoH(G){
  const fl = S.painel == 'lente' ? `<span class="chip flag">Z LENTE · ${S.foco.id}</span>` : S.painel == 'qm' ? '<span class="chip flag">Q QUEM MEXE</span>' : '';
  const lr = S.learn ? `<span class="chip midi">${S.learn.modo == 'tiro' ? 'M LEARN · mexa no aparelho' : 'MAPEANDO MIDI'}</span>` : '';
  const n = Object.keys(G.nos).length, so = G.soltos.length;
  return `<div class="top"><span class="chip ar">● NO AR</span><b>${esc(S.noAr)}</b>${S.pre ? `<span class="chip pre">◆ PRÉ · editando ${esc(S.proxima)}</span><span class="dim">Espaço = GO · P sai</span>` : `<span class="dim">próxima</span> ${S.proxima ? `<b style="color:var(--prox)">${esc(S.proxima)}</b>` : 'nenhuma'}`}
  <span class="bpm">♪ ${BPM} ${[0, 1, 2, 3].map(i => `<i data-b="${i}"></i>`).join('')}</span><span class="som">kick<i class="bat" data-bat="k"></i></span><span class="som">caixa<i class="bat" data-bat="c"></i></span>
  ${S.blk ? '<span class="chip mal">BLACKOUT · ponto volta</span>' : ''}<span class="f">${fl}${lr}${G.aviso ? '' : ''}<span class="dim">${n} etapas${so ? ` · ${so} soltas` : ''}</span><span class="dim">60 fps</span></span></div>`;
}
function caminho(G){
  const id = S.foco.id;
  if (id == 'J'){ const k = ctl(G, 'J', S.foco.ci); return `<span class="dim">botão ›</span> <b>J FLASH › ${esc(k.n)} ${esc(valTxt(k, k.v))}</b> <span class="dim">← ${k.q == 'mao' ? 'só a mão' : ''}</span>${k.q != 'mao' ? ' ' + tagH(k, 1) : ''}`; }
  const no = noVisto(G, id); if (!no) return '';
  const f = G.faixas.find(f => f.etapas.includes(id)), k = todosCs(no)[S.foco.ci];
  let t = `<span class="dim">${f ? `faixa ${f.l} › ` : ''}${no.nv} ${NIVEL[no.nv]} ›</span> <b>${esc(no.nm)}${k ? ` › ${esc(k.n)} ${esc(valTxt(k, vivo(k)))}` : ''}</b>`;
  if (k) t += ` <span class="dim">←</span> ${k.q == 'mao' ? '<span class="dim">só a mão</span>' : tagH(k, 1)} <span style="color:var(--${k.q})">${esc(k.q == 'mao' ? '' : sub(k))}</span>`;
  if (S.pre && no.nv == 5) t += ' <span style="color:var(--ar)">· a SAÍDA é a do ar</span>';
  return t;
}
function visH(G){
  if (S.learn?.modo == 'tiro'){ const k = ctl(G, S.foco.id, S.foco.ci); return `<div class="vis"><span class="chip midi">M</span> mexa no aparelho (o F7 de mentira lá em cima, ou <kbd>[</kbd><kbd>]</kbd>) pra ligar em <b>${S.foco.id} › ${esc(k ? k.n : '?')}</b> <span class="dim">· M desiste</span></div>`; }
  if (S.painel == 'qm'){ const m = movers(G)[S.qmSel]; if (m) return `<div class="vis">${tagH(m.k, 1)} move <b>${m.alvos.length}</b>: ${m.alvos.map((a, i) => `<i class="nb ${m.q}" style="--c:var(--${m.q})">${i + 1}</i><span style="color:var(--${m.q})">${a.id} ${esc(noDe(G, a.id).nm)} › ${esc(a.k.n)}</span>${L.caixas[a.id] || a.id == 'J' ? '' : ' <span class="dim">(dobrado)</span>'}`).join(' ')} <span class="dim">· Enter vai até ${S.qmAlvo < 0 ? 'o 1' : `o ${(S.qmAlvo + 1) % m.alvos.length + 1}`}</span></div>`; }
  return `<div class="vis">${caminho(G)}</div>`;
}
const TK = () => S.painel == 'qm' ? [['← →', 'movimento', 'qmAnt'], ['Enter', 'vai até o alvo', 'qmVai'], ['X', 'pausa', 'pausa'], ['Del', 'solta', 'solta'], ['Q', 'fecha', 'qm'], ['↑ ↓', 'controle', ''], ['Ctrl K', 'tudo', 'pal'], ['?', 'teclas', 'aj']]
  : [['← →', 'etapa', ''], ['↑ ↓', 'controle', ''], ['− +', 'valor', ''], ['Z', S.painel == 'lente' ? 'fecha a lente' : 'lente', 'lente'], ['Q', 'quem mexe', 'qm'], ['Enter', 'ligar', 'ligar'],
    ['M', S.learn?.modo == 'tiro' ? 'desiste' : 'learn', 'learn'], ['J', 'FLASH', ''], ['P', S.pre ? 'sai do PRÉ' : 'PRÉ', 'pre'], ['Espaço', 'GO', 'go'], ['.', 'blackout', 'blk'], ['1–5', 'nível', ''], ['Ctrl K', 'tudo', 'pal'], ['?', 'teclas', 'aj']];
const tkH = () => `<div class="tk">${TK().map(([k, t, a]) => `<button ${a ? `data-a="${a}"` : 'tabindex="-1"'}><kbd>${k}</kbd>${t}</button>`).join('')}</div>`;

/* ── pinta: o estado inteiro vira desenho ── */
function pinta(){
  const G = calcula();
  if (!L){ document.getElementById('app').innerHTML = '<div style="padding:20px">a tela é pequena demais pra este mapa</div>'; return; }
  const ls = S.learn?.modo == 'sessao' ? (() => { const a = f7Alvo(G); return `<div class="learn" style="top:0"><b style="color:var(--midi)">MAPEANDO MIDI</b><span>escolha um controle e mexa no aparelho (F7 de mentira ou <kbd>[</kbd><kbd>]</kbd>)</span><span class="dim">hoje: ${a ? `F7 → ${a.id} › ${esc(a.k.n)}` : 'F7 livre'}</span><button class="sair" data-a="learnS">SAIR</button></div>`; })() : '';
  const pre = S.pre ? `pre-${S.preJeito}` : '';
  const painel = S.painel == 'lente' ? lenteH(G, L.hp) : S.painel == 'qm' ? qmH(G, L.hp) : '';
  document.getElementById('app').innerHTML = topoH(G) +
    `<div class="main ${pre} ${S.blk ? 'blk' : ''}">${ls}<div class="mapa ${S.painel == 'qm' ? 'esc' : ''}" style="top:${L.top}px;height:${L.H}px">${mapaH(G)}</div>${painel}</div>` + visH(G) + tkH();
  VIVOS = [...document.querySelectorAll('#app [data-k]')].map(e => { const [id, ci] = e.dataset.k.split(':'); return [e, id, +ci]; });
  pintaHar(); pintaOv(); window.__pintou = (window.__pintou || 0) + 1;
}

/* ── laço: só o que anda ── */
function tick(){
  const G = mesa(); if (!G || !L) return requestAnimationFrame(tick);
  const nb = nBat(), fa = fase();
  if (nb != S.ultBat){ S.ultBat = nb;
    if (nb % 2 == 1) for (const id in G.nos) for (const k of G.nos[id].cs || []) if (k.lista && k.q == 'som' && k.r == 'CAIXA' && !k.off) k.li = (k.li + 1) % k.lista; }
  document.querySelectorAll('.bpm i').forEach((e, i) => e.classList.toggle('on', i == nb % 4));
  const bk = document.querySelector('[data-bat=k]'), bc = document.querySelector('[data-bat=c]');
  if (bk) bk.classList.toggle('on', fa < .25); if (bc) bc.classList.toggle('on', nb % 2 == 1 && fa < .25);
  const yAnt = S.bt.y; S.bt.y = btnStep(G.botoes.J.cs, S.bt.st, agora(), S.bt.on, S.bt.presses);
  if ((yAnt > .3) != (S.bt.y > .3) || (yAnt > .01) != (S.bt.y > .01)) pinta();
  for (const [e, id, ci] of VIVOS){
    const no = noVisto(G, id); if (!no) continue; const k = todosCs(no)[ci]; if (!k) continue;
    const v = vivo(k), vt = String(valTxt(k, v)), ve = e.classList.contains('dv') ? e : e.querySelector('.v');
    if (ve && ve.textContent != vt) ve.textContent = vt;
    if (k.lo != null && k.q != 'mao'){ const fx = e.querySelector('.bar .fx'), vv = e.querySelector('.bar .vv'); if (fx){ fx.style.width = Math.max(0, v - k.lo) + '%'; vv.style.left = v + '%'; } }
    if (k.lista){ e.querySelectorAll('.seg i').forEach((s, i) => s.classList.toggle('on', i == k.li)); }
  }
  for (const cv of document.querySelectorAll('.cv')){
    const pt = cv.querySelector('.pt'), x = pontoX(G.botoes.J.cs), svg = cv.querySelector('svg');
    if (!pt || !svg) continue;
    if (x == null){ pt.style.display = 'none'; continue; }
    const r = svg.getBoundingClientRect(), pr = cv.getBoundingClientRect(), hh = r.height / U, y = S.bt.y / (G.botoes.J.cs[1].v / 100 || 1);
    pt.style.display = 'block'; const s = pt.offsetWidth;
    pt.style.left = ((r.left - pr.left) / U + x * r.width / U - s / 2) + 'px'; pt.style.top = ((r.top - pr.top) / U + hh - 2 - y * (hh - 4) - s / 2) + 'px';
  }
  const ady = document.querySelector('.ady'); if (ady){ ady.textContent = Math.round(S.bt.y * 100); document.querySelector('.adt').textContent = S.bt.on ? `J apertado há ${(agora() - S.bt.t0).toFixed(1).replace('.', ',')} s` : S.bt.y > .01 ? 'J solto · caindo' : 'J solto'; }
  document.querySelectorAll('[data-mvb]').forEach(e => { const m = movers(G)[+e.dataset.mvb]; if (!m) return; const k = m.k, v = k.q == 'midi' ? k.v : vivo(k); e.querySelector('.fx').style.width = v + '%'; });
  requestAnimationFrame(tick);
}

/* ── navegação pelo mapa: ← → pela imagem, ↑ ↓ pelos controles e depois pras caixas de cima e de baixo ── */
function focoCaixa(){ const id = S.foco.id; if (L.caixas[id]) return id; if (id == 'J' && L.sats.J) return 'J'; return L.rep[id] || null; }
const retDe = id => id.startsWith('tira:') ? L.tiras.find(t => 'tira:' + t.lado == id) : L.caixas[id] || L.sats[id];
function entra(alvo, de){
  const G = mesa();
  if (alvo.startsWith('tira:')){ const t = L.tiras.find(t => 'tira:' + t.lado == alvo), l = t.lado == 'cima' ? t.faixas[t.faixas.length - 1] : t.faixas[0];
    const f = G.faixas.find(f => f.l == l); S.foco = {id: f.etapas[Math.min(f.etapas.length - 1, 1)], ci: 0}; return; }
  const b = L.caixas[alvo];
  if (b?.dobra){ S.foco = {id: de == 'esq' ? b.dobra[b.dobra.length - 1] : b.dobra[0], ci: 0}; return; }
  S.foco = {id: alvo, ci: 0};
}
function anda(dir){
  const G = mesa(), id = S.foco.id, n = ctls(G, id).length;
  if (dir == 'cima' || dir == 'baixo'){
    const ci = S.foco.ci + (dir == 'cima' ? -1 : 1);
    if (ci >= 0 && ci < n){ S.foco.ci = ci; return pinta(); }
  }
  const cur = focoCaixa(), a = cur && retDe(cur); if (!a) return;
  const cx = a.x + a.w / 2, cy = a.y + a.h / 2;
  let melhor = null, mv = 1e9;
  const todos = [...Object.keys(L.caixas), ...Object.keys(L.sats).filter(k => k == 'J'), ...L.tiras.map(t => 'tira:' + t.lado)];
  for (const k of todos){ if (k == cur) continue; const b = retDe(k), bx = b.x + b.w / 2, by = b.y + b.h / 2;
    const sobV = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y), sobH = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
    let s;
    if (dir == 'dir'){ if (b.x < a.x + a.w - 2) continue; s = (b.x - a.x - a.w) + (sobV > 0 ? 0 : 3 * Math.abs(by - cy)); }
    else if (dir == 'esq'){ if (b.x + b.w > a.x + 2) continue; s = (a.x - b.x - b.w) + (sobV > 0 ? 0 : 3 * Math.abs(by - cy)); }
    else if (dir == 'baixo'){ if (b.y < a.y + a.h - 2) continue; s = (b.y - a.y - a.h) + (sobH > 0 ? 0 : 2 * Math.abs(bx - cx)); }
    else { if (b.y + b.h > a.y + 2) continue; s = (a.y - b.y - b.h) + (sobH > 0 ? 0 : 2 * Math.abs(bx - cx)); }
    if (s < mv){ mv = s; melhor = k; } }
  if (!melhor) return;
  entra(melhor, dir);
  if (dir == 'cima'){ const m = ctls(mesa(), S.foco.id).length; S.foco.ci = Math.max(0, m - 1); }
  pinta();
}
function nivel(n){
  const G = mesa(), a = retDe(focoCaixa() || '') || {y: 0, h: 0}, cy = a.y + a.h / 2;
  let melhor = null, mv = 1e9;
  for (const [id, b] of Object.entries(L.caixas)){ if (b.dobra) continue; const nv = G.nos[id].nv; if (nv != n) continue; const d = Math.abs(b.y + b.h / 2 - cy) + b.x * .01; if (d < mv){ mv = d; melhor = id; } }
  if (!melhor){ const f = G.faixas.find(f => f.etapas.some(i => G.nos[i].nv == n)); if (f) melhor = f.etapas.find(i => G.nos[i].nv == n); }
  if (melhor){ S.foco = {id: melhor, ci: 0}; pinta(); }
}

/* ── ações (as mesmas pra tecla, clique na linha de teclas e paleta) ── */
const proxDe = c => { const i = CENAS.findIndex(x => x[0] == c); for (let k = 1; k < CENAS.length; k++){ const n = CENAS[(i + k) % CENAS.length][0]; if (n != S.noAr) return n; } return null; };
const A = {
  lente(){ S.painel = S.painel == 'lente' ? null : 'lente'; pinta(); },
  qm(){ S.painel = S.painel == 'qm' ? null : 'qm'; S.qmAlvo = -1; if (S.painel == 'qm'){ const ms = movers(mesa()), k = ctl(mesa(), S.foco.id, S.foco.ci), i = k ? ms.findIndex(m => m.q == k.q && m.r == k.r) : -1; if (i >= 0) S.qmSel = i; S.qmSel = Math.min(S.qmSel, ms.length - 1); } pinta(); },
  qmAnt(d = -1){ const n = movers(mesa()).length; S.qmSel = (S.qmSel + d + n) % n; S.qmAlvo = -1; pinta(); },
  qmVai(){ const m = movers(mesa())[S.qmSel]; if (!m) return; S.qmAlvo = (S.qmAlvo + 1) % m.alvos.length; const a = m.alvos[S.qmAlvo]; S.foco = {id: a.id, ci: a.ci}; pinta(); },
  pausa(){ const G = mesa(); let m;
    if (S.painel == 'qm') m = movers(G)[S.qmSel]; else { const k = ctl(G, S.foco.id, S.foco.ci); if (!k || k.q == 'mao') return aviso('este controle é só da mão'); m = movers(G).find(x => x.q == k.q && x.r == k.r); }
    if (!m) return; guarda(); const on = !m.alvos.every(a => a.k.off); for (const a of m.alvos){ if (on){ a.k.v = vivo(a.k); a.k.off = 1; } else delete a.k.off; }
    aviso(`${m.r} ${on ? 'pausado' : 'andando de novo'}`); pinta(); },
  solta(){ const G = mesa(); let m;
    if (S.painel == 'qm') m = movers(G)[S.qmSel]; else { const k = ctl(G, S.foco.id, S.foco.ci); if (!k || k.q == 'mao') return aviso('nada mexe neste controle'); m = {r: k.r, alvos: [{k}]}; }
    if (!m) return; guarda();
    for (const a of m.alvos){ const k = a.k; k.v = vivo(k); for (const x of ['q', 'r', 'g', 'lo', 'hi', 'p', 'fis', 'off', 'mais']) delete k[x]; k.q = 'mao'; k.r = ''; }
    aviso(`${m.r} solto (Ctrl+Z volta)`); S.qmSel = Math.max(0, Math.min(S.qmSel, movers(G).length - 1)); pinta(); },
  pre(){ if (!S.pre){ S.proxima ||= proxDe(S.noAr); if (!S.proxima) return aviso('uma cena só: não há PRÓXIMA'); S.pre = true; soltaMidi(); aviso(`PRÉ: o mapa mostra ${S.proxima}; a SAÍDA segue em ${S.noAr}`); }
    else { S.pre = false; soltaMidi(); aviso('fora do PRÉ: o mapa volta pro ar'); } pinta(); },
  go(){ if (!S.proxima) return aviso('sem PRÓXIMA: P marca a seguinte'); const n = S.proxima; S.noAr = n; S.proxima = null; S.pre = false; soltaMidi(); aviso(`GO: ${n} no ar`); pinta(); },
  blk(){ S.blk = !S.blk; pinta(); },
  learn(){ if (S.learn?.modo == 'tiro'){ S.learn = null; aviso('learn: desistiu'); } else { const k = ctl(mesa(), S.foco.id, S.foco.ci); if (!k || k.os) return aviso('learn: escolha um controle com valor'); S.learn = {modo: 'tiro'}; } pinta(); },
  learnS(){ S.learn = S.learn?.modo == 'sessao' ? null : {modo: 'sessao'}; pinta(); },
  aj(){ S.aj = !S.aj; pintaOv(); },
  pal(){ abrePal('tudo'); },
  ligar(){ abrePal('ligar'); },
  desfaz,
  cena(nm){ if (S.pre){ S.proxima = nm == S.noAr ? S.proxima : nm; soltaMidi(); aviso(nm == S.noAr ? `${nm} já está no ar` : `PRÉ: editando ${nm}`); }
    else { S.noAr = nm; if (S.proxima == nm) S.proxima = null; soltaMidi(); aviso(`${nm} no ar`); } pinta(); },
  marca(nm){ if (nm == S.noAr) return aviso(`${nm} já está no ar`); S.proxima = nm; if (S.pre) soltaMidi(); aviso(`PRÓXIMA: ${nm}`); pinta(); },
  tipo(t){ S.tipo = t; S.mesas = mesas(t); S.foco = {...FOCO0[t]}; S.undo = []; S.pre = false; S.proxima = null; S.painel = null; S.learn = null; soltaMidi(); pinta(); if (mesa().aviso) aviso(mesa().aviso); },
  jeito(j){ S.preJeito = j; pinta(); },
  lado(){ S.lado = !S.lado; pintaOv(); },
  flash(on){ if (on == S.bt.on) return; S.bt.on = on; if (on){ S.bt.presses++; S.bt.t0 = agora(); } pinta(); },
};

/* ── ligar (Enter): um efeito novo depois do foco, na mesma faixa ── */
const CATALOGO = [['neon', 'neon'], ['limiar', 'limiar'], ['virar', 'virar'], ['grão', 'grao'], ['paleta', 'gB2'], ['onda', 'gB3'], ['desfocar', 'gB4'], ['contornar', 'gA2'], ['brilhar', 'gA4']];
const IM_SOLTO = {revelar: 'gE2', 'ciclo de cor': 'gE3', ondular: 'gD3', contorno: 'gC3'};
function liga(nm, im, solto){
  const G = mesa(), id = S.foco.id, f = G.faixas.find(f => f.etapas.includes(id));
  if (!f) return aviso('ligar: escolha uma etapa de uma faixa (níveis 1 e 2)');
  guarda();
  let n = 2; while (G.nos[f.l + n]) n++; const nid = f.l + n;
  G.nos[nid] = {nm, im, nv: 2, cs: [c('força', 50)]};
  const i = f.etapas.indexOf(id); f.etapas.splice(i + 1, 0, nid);
  if (i + 1 == f.etapas.length - 1) for (const no of Object.values(G.nos)){ if (no.de == id) no.de = nid; for (const e of no.en || []) if (e.de == id) e.de = nid; }
  if (solto) G.soltos = G.soltos.filter(x => x != nm);
  S.foco = {id: nid, ci: 0}; aviso(`${nid} ${nm} ligado depois de ${id}`); pinta();
}

/* ── paleta (Ctrl+K): ações, etapas e cenas. Digitar filtra, Enter executa ── */
function itensPal(modo){
  const G = mesa();
  if (modo == 'ligar') return [...G.soltos.map(s => ({tp: 'solto', t: s, run: () => liga(s, IM_SOLTO[s] || 'gB2', 1)})), ...CATALOGO.map(([n, im]) => ({tp: 'efeito', t: n, run: () => liga(n, im)}))];
  const ac = [['lente', 'abrir/fechar a lente', 'Z'], ['qm', 'quem mexe', 'Q'], ['pre', S.pre ? 'sair do PRÉ' : 'PRÉ: editar a próxima', 'P'], ['go', 'GO: a próxima entra', 'Espaço'], ['blk', 'blackout', '.'],
    ['learn', 'learn de um tiro', 'M'], ['learnS', 'sessão de learn', 'Shift+M'], ['ligar', 'ligar um efeito aqui', 'Enter'], ['desfaz', 'desfazer', 'Ctrl+Z'], ['aj', 'todas as teclas', '?'], ['lado', 'PRÉ: os três jeitos lado a lado', '']]
    .map(([a, t, k]) => ({tp: 'ação', t, k, run: () => A[a]()}));
  const et = [...Object.entries(G.nos).map(([id, n]) => ({tp: 'etapa', t: `${id} ${n.nm}`, k: NIVEL[n.nv], run: () => { S.foco = {id, ci: 0}; pinta(); }})), {tp: 'etapa', t: 'J FLASH', k: 'botão', run: () => { S.foco = {id: 'J', ci: 0}; pinta(); }}];
  const ce = CENAS.map(([nm, l]) => ({tp: 'cena', t: `${nm} → PRÓXIMA`, k: `segure ${l} = no ar`, run: () => A.marca(nm)}));
  const ms = ['pequena', 'grande', 'lotada'].map(t => ({tp: 'mesa', t: `mesa ${t}`, run: () => A.tipo(t)}));
  const pj = ['moldura', 'negativo', 'listra'].map(j => ({tp: 'PRÉ', t: `jeito da PRÉ: ${j}`, run: () => A.jeito(j)}));
  return [...ac, ...et, ...ce, ...ms, ...pj];
}
function abrePal(modo){ S.pal = {modo, q: '', i: 0}; pintaOv(); }
function filtraPal(){ const its = itensPal(S.pal.modo), ws = fold(S.pal.q).split(/\s+/).filter(Boolean); return its.filter(x => ws.every(w => fold(x.tp + ' ' + x.t + ' ' + (x.k || '')).includes(w))); }
function listaPal(){ const its = filtraPal(), i0 = Math.max(0, Math.min(S.pal.i - 6, its.length - 12));
  return its.slice(i0, i0 + 12).map((x, j) => `<div class="li ${i0 + j == S.pal.i ? 'on' : ''}" data-pi="${i0 + j}"><span class="tp">${esc(x.tp)}</span><b>${esc(x.t)}</b><span class="k dim">${esc(x.k || '')}</span></div>`).join('') || '<div class="li dim">nada com isso</div>'; }
function execPal(i){ const x = filtraPal()[i]; S.pal = null; pintaOv(); if (x) x.run(); }

/* ── teclas: uma tabela só (o ? mostra; o conferidor acusa dono repetido) ── */
const TECLAS = [['← →', 'etapa (no Q: escolhe o movimento)'], ['↑ ↓', 'controle; no fim da caixa, a caixa de cima/de baixo (abre faixa dobrada)'], ['−  = (+)', 'muda o valor; Shift = passo de 10; em seletor e lista, troca'],
  ['1 a 5', 'pula pro nível: fonte, efeitos da faixa, mix, efeitos gerais, saída'], ['Z', 'abre e fecha a lente na etapa em foco'], ['Q', 'abre e fecha quem mexe'],
  ['Enter', 'liga um efeito aqui (no Q: vai até o alvo; na paleta: executa)'], ['X', 'pausa o movimento do controle (no Q: o escolhido)'], ['Del', 'solta o movimento do controle (no Q: o escolhido)'],
  ['J (segurar)', 'o botão FLASH (a letra dada a um botão sai das cenas)'], ['M', 'learn de um tiro no controle em foco; de novo = desiste'], ['Shift+M', 'sessão de learn (Esc ou SAIR saem)'],
  ['P', 'PRÉ: o mapa mostra e edita a PRÓXIMA; a SAÍDA segue no ar; de novo = sai'], ['Espaço', 'GO: a PRÓXIMA vai pro ar'], ['.', 'blackout'],
  ['segurar letra', 'cena (T Y I O P U). Tocar uma letra de cena = a função dela, se tiver (P = PRÉ)'], ['Ctrl+K', 'paleta: ações, etapas e cenas'], ['Ctrl+Z', 'desfaz'],
  ['?', 'esta lista'], ['Esc', 'fecha o que está aberto (paleta, lista, learn, lente, quem mexe)'], ['[  ]', 'MIDI de mentira: o fader F7 (Shift = 10)']];
const SAEM = [['+ − (zoom)', '− + agora mudam o valor; o mapa não tem zoom: a posição é automática'], ['H, G', 'caber tudo e enquadrar: não há câmera pra mover'],
  ['1–9 fileira (segurar liga/desliga)', '1–5 = nível'], ['B (botão escolhido)', 'a letra do próprio botão (J)'], ['Enter = lista de módulos', 'Enter = ligar aqui (a mesma lista, já no lugar)']];
const donoRepetido = () => { const v = {}; for (const [k] of TECLAS) for (const x of k.split(/\s+ou\s+|,/)) { const t = x.trim(); if (v[t]) return t; v[t] = 1; } return null; };
function ajH(){
  const rep = donoRepetido();
  return `<div class="aj"><div style="display:flex;justify-content:space-between"><b style="font-size:14px">TECLAS · cada uma com um dono só${rep ? ` <span style="color:var(--mal)">· REPETIDA: ${esc(rep)}</span>` : ' · conferido: nenhuma repetida'}</b><button data-a="aj" style="border:1px solid #666;padding:0 10px;height:24px">? fecha</button></div>
  <div class="cols"><table><tr><th>tecla</th><th>faz</th></tr>${TECLAS.map(([k, t]) => `<tr><td><kbd>${esc(k)}</kbd></td><td>${esc(t)}</td></tr>`).join('')}</table>
  <div><table><tr><th>sai do painel de hoje</th><th>por quê</th></tr>${SAEM.map(([k, t]) => `<tr><td>${esc(k)}</td><td>${esc(t)}</td></tr>`).join('')}</table>
  <p style="margin-top:12px;line-height:1.6" class="dim">Iguais ao de hoje: Espaço, ponto, Ctrl+Z, M, Shift+M, P, segurar letra.<br>O mouse faz tudo também: clique na caixa ou no controle, arraste a barra, clique no plugue (abre quem mexe nele), nas teclas aqui embaixo, na zona (pula o nível), na tira dobrada.</p></div></div></div>`;
}

/* ── bancada do protótipo e sobreposições (não são refeitas pelo pinta da mesa: a paleta não perde o que se digita) ── */
function pintaHar(){
  const h = document.getElementById('har');
  if (!h.dataset.ok){
    h.dataset.ok = 1;
    h.innerHTML = `<b style="color:var(--tx)">PROTÓTIPO</b><span class="g">mesa ${['pequena', 'grande', 'lotada'].map(t => `<button data-t="${t}">${t}</button>`).join('')}</span>
    <span class="g">PRÉ ${['moldura', 'negativo', 'listra'].map(j => `<button data-j="${j}"${j == 'moldura' ? ' title="escolhida em 21/12/2026"' : ''}>${j}${j == 'moldura' ? ' ✓' : ''}</button>`).join('')}<button data-a="lado" title="os três jeitos lado a lado">3 lado a lado</button></span>
    <span class="g">MIDI de mentira <span class="fad" id="f7"><i></i><span></span></span></span><span class="nota" style="color:var(--alt)"></span><span class="fim"><button data-a="aj">? teclas</button><a href="../rodada3.html">rodada 3 ↗</a></span>`;
  }
  h.querySelectorAll('[data-t]').forEach(b => b.setAttribute('aria-pressed', b.dataset.t == S.tipo));
  h.querySelectorAll('[data-j]').forEach(b => b.setAttribute('aria-pressed', b.dataset.j == S.preJeito));
  h.querySelector('.nota').textContent = S.tipo == 'pequena' ? '' : '⚠ ligações refeitas por nós';
  const f = h.querySelector('#f7'); f.querySelector('i').style.left = S.f7 + '%'; f.querySelector('span').textContent = `F7 ${S.f7}`;
}
function pintaOv(){
  const Pp = document.getElementById('ovp'), X = document.getElementById('ovx');
  if (S.pal){
    if (!Pp.firstChild){
      Pp.innerHTML = `<div class="pal"><input value="" placeholder="${S.pal.modo == 'ligar' ? 'ligar depois de ' + S.foco.id + ': digite o efeito' : 'ação, etapa ou cena…'}" aria-label="paleta"><div class="ls"></div></div>`;
      const inp = Pp.querySelector('input'); inp.addEventListener('input', () => { S.pal.q = inp.value; S.pal.i = 0; pintaOv(); }); inp.focus();
    }
    Pp.querySelector('.ls').innerHTML = listaPal();
  } else Pp.innerHTML = '';
  X.innerHTML = (S.aj ? ajH() : '') + (S.lado ? `<div class="lado"><div style="display:flex;justify-content:space-between"><b>PRÉ · os três jeitos (o mesmo instante: editando drop 1, a SAÍDA no ar em intro)</b><button data-a="lado" style="border:1px solid #666;padding:0 10px;height:24px">fecha</button></div><div class="fs">${['moldura', 'negativo', 'listra'].map(j => `<div><b>${j}</b><img src="fotos/pre-${j}.webp" alt="PRÉ ${j}"></div>`).join('')}</div></div>` : '')
    + (S.toast ? `<div class="toast">${esc(S.toast)}</div>` : '');
}

/* ── teclado ── */
const LETRAS_CENA = () => Object.fromEntries(CENAS.map(([nm, l]) => [l.toLowerCase(), nm]));
let hold = null;
addEventListener('keydown', e => {
  const k = e.key, lk = k.length == 1 ? k.toLowerCase() : k;
  if (S.pal){
    if (k == 'Escape'){ S.pal = null; pintaOv(); e.preventDefault(); return; }
    if (k == 'ArrowDown' || k == 'ArrowUp'){ const n = filtraPal().length; S.pal.i = (S.pal.i + (k == 'ArrowDown' ? 1 : -1) + n) % Math.max(1, n); pintaOv(); e.preventDefault(); return; }
    if (k == 'Enter'){ e.preventDefault(); execPal(S.pal.i); return; }
    return;
  }
  if ((e.ctrlKey || e.metaKey) && lk == 'k'){ e.preventDefault(); return A.pal(); }
  if ((e.ctrlKey || e.metaKey) && lk == 'z'){ e.preventDefault(); return desfaz(); }
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (k == 'Escape'){ e.preventDefault(); if (S.aj){ S.aj = false; return pintaOv(); } if (S.lado){ S.lado = false; return pintaOv(); } if (S.learn){ S.learn = null; return pinta(); } if (S.painel){ S.painel = null; return pinta(); } return; }
  if (k == '?'){ e.preventDefault(); return A.aj(); }
  if (S.aj) return;
  if (k == 'ArrowLeft' || k == 'ArrowRight'){ e.preventDefault(); if (S.painel == 'qm') return A.qmAnt(k == 'ArrowLeft' ? -1 : 1); return anda(k == 'ArrowLeft' ? 'esq' : 'dir'); }
  if (k == 'ArrowUp' || k == 'ArrowDown'){ e.preventDefault(); return anda(k == 'ArrowUp' ? 'cima' : 'baixo'); }
  if (k == '-' || k == '=' || k == '+' || e.code == 'NumpadAdd' || e.code == 'NumpadSubtract'){ e.preventDefault();
    const d = (k == '-' || e.code == 'NumpadSubtract' ? -1 : 1) * (e.shiftKey ? 10 : 1); return muda(mesa(), S.foco.id, S.foco.ci, d); }
  if (k == '[' || k == ']' || k == '{' || k == '}'){ e.preventDefault(); return moveF7(S.f7 + (k == '[' || k == '{' ? -1 : 1) * (e.shiftKey ? 10 : 1)); }
  if (e.repeat) return;
  if (k == ' '){ e.preventDefault(); return A.go(); }
  if (k == '.'){ e.preventDefault(); return A.blk(); }
  if (k == 'Enter'){ e.preventDefault(); return S.painel == 'qm' ? A.qmVai() : A.ligar(); }
  if (k == 'Delete' || k == 'Backspace'){ e.preventDefault(); return A.solta(); }
  if (/^[1-5]$/.test(k)){ e.preventDefault(); return nivel(+k); }
  if (lk == 'm' && e.shiftKey){ e.preventDefault(); return A.learnS(); }
  const LC = LETRAS_CENA();
  if (LC[lk]){ e.preventDefault(); clearTimeout(hold?.t);
    hold = {k: lk, t: setTimeout(() => { hold = null; A.cena(LC[lk]); }, HOLD_MS), tap: () => lk == 'p' ? A.pre() : aviso(`segure ${lk.toUpperCase()} pra pôr “${LC[lk]}” no ar${S.pre ? ' (no PRÉ: editar)' : ''}`)}; return; }
  if (lk == 'z'){ e.preventDefault(); return A.lente(); }
  if (lk == 'q'){ e.preventDefault(); return A.qm(); }
  if (lk == 'x'){ e.preventDefault(); return A.pausa(); }
  if (lk == 'm'){ e.preventDefault(); return A.learn(); }
  if (lk == 'j'){ e.preventDefault(); return A.flash(true); }
});
addEventListener('keyup', e => {
  const lk = e.key.length == 1 ? e.key.toLowerCase() : e.key;
  if (hold && hold.k == lk){ clearTimeout(hold.t); const t = hold.tap; hold = null; t(); }
  if (lk == 'j') A.flash(false);
});
addEventListener('blur', () => { if (S.bt.on) A.flash(false); });

/* ── mouse: tudo o que a tecla faz ── */
let arrasto = null;
function valorDoX(bar, x){ const r = bar.getBoundingClientRect(); return Math.max(0, Math.min(100, (x - r.left) / r.width * 100)); }
document.addEventListener('pointerdown', e => {
  const t = e.target;
  if (t.closest('#f7')){ const f = t.closest('#f7'); arrasto = {f7: f}; moveF7(valorDoX(f, e.clientX)); e.preventDefault(); return; }
  const kj = t.closest('.kj'); if (kj){ A.flash(true); arrasto = {kj: 1}; e.preventDefault(); return; }
  const bar = t.closest('.bar'), r = t.closest('[data-k]');
  if (bar && r && !t.closest('.nq')){ const [id, ci] = r.dataset.k.split(':'); S.foco = {id, ci: +ci}; arrasto = {id, ci: +ci, bar: r.dataset.k}; muda(mesa(), id, +ci, 0, valorDoX(bar, e.clientX)); e.preventDefault(); return; }
});
addEventListener('pointermove', e => {
  if (!arrasto) return;
  if (arrasto.f7) return moveF7(valorDoX(document.getElementById('f7'), e.clientX));
  if (arrasto.bar){ const bar = document.querySelector(`[data-k="${arrasto.bar}"] .bar`); if (bar) muda(mesa(), arrasto.id, arrasto.ci, 0, valorDoX(bar, e.clientX)); }
});
addEventListener('pointerup', () => { if (arrasto?.kj) A.flash(false); arrasto = null; });
document.addEventListener('click', e => {
  const t = e.target, q = s => t.closest(s);
  if (q('[data-t]')) return A.tipo(q('[data-t]').dataset.t);
  if (q('[data-j]')) return A.jeito(q('[data-j]').dataset.j);
  if (q('[data-a]')) return A[q('[data-a]').dataset.a]();
  if (q('[data-pi]')) return execPal(+q('[data-pi]').dataset.pi);
  if (q('.pal')) return;
  if (q('[data-mv]')){ S.qmSel = +q('[data-mv]').dataset.mv; S.qmAlvo = -1; return pinta(); }
  if (q('[data-op]')){ const r = q('[data-k]'), [id, ci] = r.dataset.k.split(':'); S.foco = {id, ci: +ci}; return muda(mesa(), id, +ci, 0, (+q('[data-op]').dataset.op + .5) / ctl(mesa(), id, +ci).os.length * 100); }
  if (q('.pl')){ const r = q('[data-k]'), [id, ci] = r.dataset.k.split(':'), k = ctl(mesa(), id, +ci); S.foco = {id, ci: +ci}; S.painel = 'qm'; S.qmSel = movers(mesa()).findIndex(m => m.q == k.q && m.r == k.r); S.qmAlvo = -1; return pinta(); }
  if (q('[data-niv]')) return nivel(+q('[data-niv]').dataset.niv);
  if (q('[data-tira]')){ entra('tira:' + q('[data-tira]').dataset.tira); return pinta(); }
  if (q('[data-solto]')){ const s = q('[data-solto]').dataset.solto; return liga(s, IM_SOLTO[s] || 'gB2', 1); }
  if (q('[data-cena]')) return A.marca(q('[data-cena]').dataset.cena);
  if (q('[data-k]')){ const [id, ci] = q('[data-k]').dataset.k.split(':'); S.foco = {id, ci: +ci}; return pinta(); }
  if (q('[data-id]')){ const id = q('[data-id]').dataset.id; entra(id); return pinta(); }
});

/* ── conferidor: texto cortado ou fora da caixa, encavalado, fio sobre texto ou por dentro de caixa, caixa sobre caixa, plugue sobre caixa ── */
function confere(){
  const ruim = [], T = [], w = document.createTreeWalker(document.getElementById('z'), NodeFilter.SHOW_TEXT), app = document.getElementById('z');
  const CX = '.bx,.ad,.cenas,.painel,.top,.vis,.tk,.tira,.shelf,.learn,#har,.pal,.aj,.toast,.nq,.nv';
  let n;
  while (n = w.nextNode()){
    if (!n.textContent.trim() || n.parentElement.closest('svg')) continue;
    const g = document.createRange(); g.selectNodeContents(n); const r = g.getBoundingClientRect(); if (r.width < 1) continue;
    const t = n.textContent.trim(), plug = n.parentElement.closest('.pl'), cx = plug ? null : n.parentElement.closest(CX), k = cx && cx.getBoundingClientRect();
    if (k && (r.right > k.right + 1 || r.left < k.left - 1 || r.bottom > k.bottom + 2 || r.top < k.top - 2)) ruim.push('fora da caixa: ' + t + ' [' + (cx.dataset.id || cx.className) + ']');
    const cl = n.parentElement.closest('.n,.os span'); if (cl){ const c = cl.getBoundingClientRect(); if (r.right > c.right + 1) ruim.push('cortado: ' + t); }
    if (r.right > innerWidth + 1 || r.bottom > innerHeight + 1 || r.left < -1) ruim.push('fora da tela: ' + t);
    T.push([r, t, !!n.parentElement.closest('.toast,.pal,.aj,.lado')]);
  }
  for (let i = 0; i < T.length; i++) for (let j = i + 1; j < T.length; j++){ if (T[i][2] != T[j][2]) continue; const a = T[i][0], b = T[j][0], x = Math.min(a.right, b.right) - Math.max(a.left, b.left), y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top); if (x > 2 && y > 5) ruim.push('encavalado: ' + T[i][1] + ' × ' + T[j][1]); }
  const mp = document.querySelector('.mapa'); if (mp){
    const m = mp.getBoundingClientRect(), caixas = [...mp.querySelectorAll('.bx,.ad,.cenas,.tira')].map(e => [e.getBoundingClientRect(), e]);
    for (const p of mp.querySelectorAll('svg.w path[fill=none]')){ const Lp = p.getTotalLength(), v = new Set(), vb = new Set();
      for (let d = 0; d < Lp; d += 3){ const q = p.getPointAtLength(d), x = m.left + q.x * U, y = m.top + q.y * U;
        for (const [r, t, ov] of T) if (!ov && x > r.left + 1 && x < r.right - 1 && y > r.top + 3 && y < r.bottom - 3) v.add(t);
        for (const [r, e] of caixas) if (x > r.left + 4 * U && x < r.right - 4 * U && y > r.top + 4 * U && y < r.bottom - 4 * U) vb.add(e.dataset.id || e.className); }
      for (const t of v) ruim.push('fio sobre texto: ' + t); for (const t of vb) ruim.push('fio por dentro da caixa: ' + t); }
    for (let i = 0; i < caixas.length; i++) for (let j = i + 1; j < caixas.length; j++){ const a = caixas[i][0], b = caixas[j][0];
      if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 2 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 2) ruim.push('caixa sobre caixa: ' + (caixas[i][1].dataset.id || caixas[i][1].className) + ' × ' + (caixas[j][1].dataset.id || caixas[j][1].className)); }
    for (const pl of mp.querySelectorAll('.pl')){ const r = pl.getBoundingClientRect(), dono = pl.closest('.bx');
      for (const [b, e] of caixas) if (e != dono && Math.min(r.right, b.right) - Math.max(r.left, b.left) > 1 && Math.min(r.bottom, b.bottom) - Math.max(r.top, b.top) > 1) ruim.push('plugue sobre caixa: ' + pl.textContent + ' × ' + (e.dataset.id || e.className)); }
    const pn = document.querySelector('.painel'), lim = pn ? pn.getBoundingClientRect().top : m.bottom + 3;
    for (const [r, e] of caixas) if (r.bottom > lim + 1 || r.bottom > m.bottom + 2) ruim.push('caixa passa do pé: ' + (e.dataset.id || e.className));
    for (const t of mp.querySelectorAll('.bx:not(.cheia) .tg')){ const b = t.closest('.bx'), r = t.getBoundingClientRect(); if (r.right > b.getBoundingClientRect().right - 1) ruim.push('etiqueta encosta na borda: ' + t.textContent); }
  }
  if (!L) ruim.push('o mapa não montou');
  if (L && L.avisos.some(a => a.startsWith('fio '))) ruim.push(...L.avisos.filter(a => a.startsWith('fio ')));
  if (L) for (const [f, g] of LY.cruzes(L.fios)) ruim.push(`fio cruza fio: ${f.de} → ${f.para} × ${g.de} → ${g.para}`);
  const rep = donoRepetido(); if (rep) ruim.push('tecla com dois donos: ' + rep);
  return ruim;
}

/* ── ganchos pros testes (foto.py, gestos.py) ── */
window.T = {S, A, pinta, confere, L: () => L, mesa, vivo, movers, f7Alvo, ctl, moveF7,
  estado: () => { const G = mesa(), k = ctl(G, S.foco.id, S.foco.ci); return {foco: S.foco, painel: S.painel, pre: S.pre, noAr: S.noAr, proxima: S.proxima, blk: S.blk, learn: S.learn, aj: S.aj, pal: !!S.pal,
    tipo: S.tipo, qmSel: S.qmSel, bt: {on: S.bt.on, y: S.bt.y, ph: S.bt.st.ph}, f7: S.f7, k: k ? {...k, vivo: vivo(k)} : null, undo: S.undo.length, mesa: mesaNome(), nos: Object.keys(G.nos).length,
    avisos: L ? L.avisos : [], f7alvo: (a => a ? a.id + ':' + a.ci + ':' + a.k.p : null)(f7Alvo(G))}; }};

function medidas(){ U = Math.max(1, 1 + (Math.min(innerWidth / 1280, innerHeight / 720) - 1) * .7); W = innerWidth / U; H = innerHeight / U; Z.style.cssText = `width:${W}px;height:${H}px;zoom:${U}`; }
addEventListener('resize', () => { medidas(); pinta(); });
medidas(); soltaMidi(); pinta(); requestAnimationFrame(tick);
}
