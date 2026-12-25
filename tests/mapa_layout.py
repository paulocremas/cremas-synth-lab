#!/usr/bin/env python3
"""MAPA (painel novo, PROMPT 3 · rodada 2): o layout PURO do dash5.html no node, sem navegador.

Corta o bloco entre as linhas "// MAPA:início" e "// MAPA:fim" do dash5.html e confere:
  1. VOLTA: as 3 mesas do clicável (design/prototipos-painel/clicavel/cena.js) viram OVERLAYS/BINDINGS de verdade e o MAPA.topo
     devolve as MESMAS faixas, ramos, níveis, entradas do MIX e marcas (▒ / ↺) — o rótulo de cada etapa = o do clicável;
  2. as CENAS DE VERDADE (src/tuning.py do repo e o da pasta de dados do app, se houver) passam pelo topo sem perder nada;
  3. cada vista do mapa SOLTO (rodada 6: cada etapa em foco, sem e com o Q; a janela e a lente não mudam o layout) MONTA, sem caixa sobre
     caixa, sem fio por dentro de caixa, sem etapa sumida, e o foco não move caixa nenhuma;
  4. fio cruzando fio: o clicável, nenhuma vista; nas cenas de verdade, o número é o de hoje (CRUZA_REAIS): piorou = falha;
  5. (rodada 6b) caixa com LUGAR ESCOLHIDO (mp): pra frente, pra trás, em cima de um vão, o mix embaixo: monta, fica onde ele pôs, fio com caminho;
  6. (revisão, A1) o plugue do movimento em 0, 1, 2 e todos os efeitos: nenhum fio por dentro de caixa.
Uso: .venv/bin/python tests/mapa_layout.py [-v]   (precisa do node; sem ele, avisa e sai 0)"""
import glob, json, os, re, shutil, subprocess, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, 'src'))
import dash_data as D   # noqa: E402

CRUZA_REAIS = 116   # vistas com fio cruzando fio nas cenas de verdade do app (trava contra piora; baixar quando melhorar). Rodada 6: 309 → 116 (sobra a faixa que entra 2× no mix: a fonte direto e o fim)


def bloco():
    linhas = open(os.path.join(RAIZ, 'dash5.html'), encoding='utf-8').read().split('\n')
    a = linhas.index('// MAPA:início')
    b = linhas.index('// MAPA:fim')
    return '\n'.join(linhas[a + 1:b])


def meta():
    """família, knobs (// fx:) e opções (// opcoes:) de cada átomo: o que o dash mostra numa caixa."""
    out, pasta = {}, os.path.join(RAIZ, 'shaders', 'presets')
    for d, _, fs in os.walk(pasta):
        for f in fs:
            if not f.endswith('.frag'):
                continue
            src = open(os.path.join(d, f), encoding='utf-8').read()
            m = D.parse_meta(src)
            fx = re.search(r'(?m)^//\s*fx:\s*(.+)$', src)
            ks = [(k.strip(), float(v)) for k, _, v in (x.partition('=') for x in fx.group(1).split(',')) if k.strip() and v.strip()] if fx else []
            op = re.search(r'(?m)^//\s*opcoes:\s*(.+)$', src)
            os_ = {k.strip(): v.split('|') for k, _, v in (x.partition('=') for x in op.group(1).split(',')) if v} if op else {}
            out[os.path.relpath(os.path.join(d, f), os.path.join(RAIZ, 'shaders'))] = {'cat': m.get('cat', ''), 'nome': m.get('nome') or f[:-5], 'knobs': ks, 'os': os_}
    return out


def cenas_reais():
    """(nome, overlays, bindings) de cada cena dos tuning.py que existem aqui (o do repo e o da pasta de dados do app). Só LÊ."""
    caminhos = [os.path.join(RAIZ, 'src', 'tuning.py'), os.path.expanduser('~/.local/share/prisma/src/tuning.py')]
    out = []
    for p in caminhos:
        if not os.path.exists(p):
            continue
        ns = {}
        try:
            exec(compile(open(p, encoding='utf-8').read(), p, 'exec'), ns)
        except Exception as e:   # tuning estragado: não é deste teste
            print(f'  (pulei {p}: {e})')
            continue
        tag = 'repo' if p.startswith(RAIZ) else 'app'
        for s in ns.get('SCENES') or []:
            ov = s.get('sources') or s.get('overlays') or []
            out.append((f"{tag}:{s.get('name')}", D.migrate_graph(json.loads(json.dumps(ov))), s.get('bindings') or {}))
        if ns.get('OVERLAYS'):
            out.append((f'{tag}:ao vivo', D.migrate_graph(json.loads(json.dumps(ns['OVERLAYS']))), ns.get('BINDINGS') or {}))
    return out


JS = r"""
const entrada = JSON.parse(require('fs').readFileSync(0, 'utf8'));
eval(entrada.bloco + '\nglobalThis.MAPA = MAPA;');
const {LY, topo, veste} = MAPA;
const vm = require('vm'), fs = require('fs');
const C = {}; vm.runInNewContext(fs.readFileSync(entrada.cena, 'utf8') + '\nObject.assign(C, {cenaPequena, cenaGrande, cenaLotada});', {C});

/* (rodada 6, 2026-12-23) o mapa SOLTO: o tamanho da janela e o painel (a lente é modal) não mudam o layout; cada foco, sem e com o Q (o Q põe o
   número do alvo nas linhas: a caixa pode alargar) */
function vistas(G, focos){
  const out = [];
  for (const painel of [null, 'qm']) for (const foco of focos) out.push({tam: 'solto', painel, V: {foco, livre: true, qm: painel == 'qm', pre: false, nCenas: 8}});
  return out;
}
/* o que o layout promete, medido na geometria (o confere() do clicável mede o texto no DOM; isto é a parte pura) */
function confere(G, L){
  const ruim = [], cx = Object.entries(L.caixas).map(([id, b]) => ({id, ...b})).concat(Object.entries(L.sats).map(([id, b]) => ({id, ...b})));
  for (let i = 0; i < cx.length; i++) for (let j = i + 1; j < cx.length; j++){ const a = cx[i], b = cx[j];
    if (a.x < b.x + b.w - .5 && b.x < a.x + a.w - .5 && a.y < b.y + b.h - .5 && b.y < a.y + a.h - .5) ruim.push(`caixa sobre caixa: ${a.id} × ${b.id}`); }
  for (const b of cx) if (b.x < -.5 || b.x + b.w > L.W + .5 || b.y < -.5 || b.y + b.h > L.H + .5) ruim.push(`caixa fora do mapa: ${b.id}`);
  for (const f of L.fios){ for (let i = 1; i < f.pts.length; i++){ const [p, q] = [f.pts[i - 1], f.pts[i]];
    const lx = Math.min(p[0], q[0]), hx = Math.max(p[0], q[0]), ly = Math.min(p[1], q[1]), hy = Math.max(p[1], q[1]);
    for (const b of cx){ if ((b.id == f.A && lx >= b.x + b.w - 1) || (b.id == f.B && hx <= b.x + 1)) continue;
      if (hx > b.x + .5 && lx < b.x + b.w - .5 && hy > b.y + .5 && ly < b.y + b.h - .5) ruim.push(`fio ${f.de}→${f.para} por dentro de ${b.id}`); } } }
  for (const id of Object.keys(G.nos)) if (!L.caixas[id] && !L.rep[id]) ruim.push(`sumiu: ${id}`);
  for (const a of L.avisos) if (/sem caminho/.test(a)) ruim.push(a);
  return ruim;
}
function varre(nome, G){
  const r = {nome, vistas: 0, naoMonta: [], ruim: [], cruza: {solto: 0}, ms: []}, lugar = {};
  for (const v of vistas(G, Object.keys(G.nos))){
    let L; const t0 = performance.now();
    try { L = LY.monta(G, v.V); } catch (e){ r.ruim.push(`${v.tam} ${v.painel || '-'} ${v.V.foco}: ERRO ${e.message} ${(e.stack || '').split('\n')[1] || ''}`); continue; }
    r.ms.push(performance.now() - t0); r.vistas++;
    if (!L){ r.naoMonta.push(`${v.tam} ${v.painel || '-'} ${v.V.foco}`); continue; }
    for (const x of confere(G, L)) r.ruim.push(`${v.tam} ${v.painel || '-'} ${v.V.foco}: ${x}`);
    const cz = LY.cruzes(L.fios); if (cz.length){ r.cruza[v.tam]++; if (!r.cruzaEx) r.cruzaEx = cz.slice(0, 4).map(([f, g]) => `${f.de}→${f.para} × ${g.de}→${g.para}`).join(' · '); }
    // o FOCO não move caixa nenhuma (pedido dele: "evitar mexer no formato das coisas")
    const sig = JSON.stringify(Object.entries(L.caixas).map(([id, b]) => [id, b.x, b.y, b.w, b.h])), pk = v.painel || '-';
    if (lugar[pk] == null) lugar[pk] = sig; else if (lugar[pk] != sig && !r.ruim.some(x => /o foco mexeu/.test(x))) r.ruim.push(`${pk} ${v.V.foco}: o foco mexeu nas caixas`);
  }
  r.ms.sort((a, b) => a - b); r.msMed = r.ms[r.ms.length >> 1]; r.msMax = r.ms[r.ms.length - 1]; delete r.ms;
  return r;
}

/* 1. VOLTA: a mesa do clicável → OVERLAYS/BINDINGS de verdade (o id da fileira = o rótulo do clicável) → topo */
function real(g){
  const ov = [], bd = {}; let n = 0;
  const atomo = (id, de, no) => { const o = {file: de ? '@' + de : '@-', dup: ++n, id}, k = o.file + '#' + o.dup, m = /^[▒↺] (\S+)/.exec(no.ref || '');
    ov.push(o); bd[k] = {shaders: [{file: (no.nv == 1 ? 'gen:' : 'fx:') + id, id: id + '_a', ...(m ? {ins: ['@' + m[1]]} : {})}]}; };
  for (const f of g.faixas){ let ant = f.de || null;
    for (const id of f.etapas){ const no = g.nos[id];
      if (no.nv == 1 && /^(cam|vid)$/.test(no.im)) ov.push({file: 'src:' + id, id}); else atomo(id, ant, no);
      ant = id; } }
  for (const [id, no] of Object.entries(g.nos)){ if (no.nv < 3) continue;
    if (no.en) ov.push({kind: 'mix', id, layers: no.en.map(e => ({from: '@' + e.de}))});
    else if (no.nv == 5) ov.push({kind: 'out', id, layers: no.de ? [{from: '@' + no.de}] : []});
    else atomo(id, no.de, no); }
  (g.soltos || []).forEach((s, i) => { const o = {file: '@-', dup: ++n, id: 'solto' + i}; ov.push(o); bd['@-#' + n] = {shaders: [{file: 'fx:' + s}]}; });
  return {ov, bd};
}
const volta = [], resultados = [];
for (const [nome, fn] of [['pequena', C.cenaPequena], ['grande', C.cenaGrande], ['lotada', C.cenaLotada]]){
  const g = fn(), {ov, bd} = real(g), T = topo(ov, bd, f => f.startsWith('gen:') ? 'gerador' : '');
  const rid = r => { const u = T.un[r]; return u && u.row.id; }, erros = [];
  // o rótulo de cada caixa = o do clicável (menos o MIX: M1/M2 no lugar de M1/M) e a forma igual
  const faixa = T.G.faixas.map(f => ({l: f.l, de: f.de && rid(f.de), etapas: f.etapas.map(rid)}));
  const orig = g.faixas.map(f => ({l: f.l, de: f.de, etapas: f.etapas}));
  if (JSON.stringify(faixa) != JSON.stringify(orig)) erros.push(`faixas: ${JSON.stringify(faixa)}\n  clicável: ${JSON.stringify(orig)}`);
  for (const [r, no] of Object.entries(T.G.nos)){ const id = rid(r), o = g.nos[id];
    if (!o){ erros.push(`${r} (${id}) não existe no clicável`); continue; }
    if (o.en == null && r != id) erros.push(`rótulo ${r} ≠ ${id}`);
    if (no.nv != o.nv) erros.push(`${id}: nível ${no.nv} ≠ ${o.nv}`);
    if (!o.en && o.nv >= 3 && rid(no.de) != o.de) erros.push(`${id}: lê ${rid(no.de)} ≠ ${o.de}`);
    if (o.en){ const a = (no.en || []).map(e => rid(e.de)).join(), b = o.en.map(e => e.de).join(); if (a != b) erros.push(`${id}: entradas ${a} ≠ ${b}`); }
    const rf = (no.ref || '').replace(/\S+$/, x => rid(x) || x); if (rf != (o.ref || '')) erros.push(`${id}: marca “${rf}” ≠ “${o.ref || ''}”`); }
  if (T.G.soltos.length != (g.soltos || []).length) erros.push(`soltos ${T.G.soltos.length} ≠ ${(g.soltos || []).length}`);
  volta.push({nome, erros});
  // veste com a roupa do clicável (os mesmos controles) e o mesmo botão: o layout tem de dar o MESMO mapa
  const G = veste(T, u => { const o = g.nos[u.row.id] || {}; return {nm: o.nm || u.file, im: o.im, cs: o.cs || [], inf: o.inf, infm: o.infm}; },
    (u, x) => { const o = g.nos[u.row.id]; return {nm: o.en[x.i].nm, md: o.en[x.i].md, c: o.en[x.i].c}; });
  const lab = {}; for (const r of Object.keys(T.G.nos)) lab[rid(r)] = r;
  G.botoes = Object.fromEntries(Object.entries(g.botoes || {}).map(([b, bt]) => [b, {...bt, alvo: [lab[bt.alvo[0]], bt.alvo[1]]}]));
  resultados.push(Object.assign(varre('clicável:' + nome, G), {clicavel: 1}));
}

/* 2. as cenas de verdade: roupa = a dos átomos (knobs, opções, movimento), como a caixa do dash mostra */
const M = entrada.meta, cat = f => (M[f] || {}).cat || '';
const pct = v => Math.round(Math.max(0, Math.min(1, +v || 0)) * 100);
const quem = m => !m ? {q: 'mao', r: ''} : (m.b || []).includes('lfo') || m.lfo ? {q: 'alt', r: 'LFO', g: '∿'} : (m.b || []).length ? {q: 'som', r: String(m.b[0]).toUpperCase().slice(0, 6), g: '∿'} : {q: 'alt', r: 'ALT', g: '∿'};
const roupa = (u, r) => {
  if (u.kind == 'src') return {nm: String(u.file).split(/[\/:]/).pop().replace(/\.[^.]*$/, '').slice(0, 24) || 'fonte', cs: [], inf: [String(u.file).slice(0, 30)], infm: String(u.file).slice(0, 16)};
  if (u.kind == 'mix') return {nm: u.row.nome || 'MIX', cs: []};
  if (u.kind == 'out') return {nm: (u.row.nome || 'saída').toUpperCase(), cs: [{n: 'master', v: 100, q: 'mao', r: ''}], inf: ['telão'], infm: 'telão'};
  const m = M[u.file] || {knobs: [], os: {}, nome: String(u.file).split('/').pop()}, fx = u.it.fx || {}, mod = u.it.mod || {};
  return {nm: m.nome.toLowerCase().slice(0, 24), cs: m.knobs.map(([n, d]) => ({n, v: pct(fx[n] ?? d), ...quem(mod[n]), ...(m.os[n] ? {os: m.os[n], v: 0} : {})}))};
};
const ent = (u, x, de) => ({nm: de, md: x.L.blend || 'normal', c: {n: 'opac.', v: pct(x.L.opacity ?? 1), q: 'mao', r: ''}});
for (const [nome, ov, bd] of entrada.reais){
  const T = topo(ov, bd, cat), G = veste(T, roupa, ent);
  const perdidos = [];   // toda unidade vira caixa ou solto; todo de/en aponta pra uma caixa
  for (const [r, no] of Object.entries(G.nos)){ for (const d of [no.de, ...(no.en || []).map(e => e.de)]) if (d && !G.nos[d]) perdidos.push(`${r} lê ${d}, que não é caixa`); }
  const R = varre(nome, G); R.perdidos = perdidos; R.caixas = Object.keys(G.nos).length; R.soltos = G.soltos.length; R.faixas = G.faixas.length;
  resultados.push(R);
}
/* 3. os casos raros do formato de verdade (cada um: o topo responde o que se espera, e o mapa monta) */
const casos = [];
const caso = (nome, ov, bd, espera) => { let erro = null, T;
  try { T = topo(ov, bd, f => /Gera/.test(f) ? 'gerador' : ''); const x = espera(T.G, T.un); if (x !== true) erro = x || 'não bateu'; }
  catch (e){ erro = 'ERRO ' + e.message; }
  if (!erro){ const G = veste(T, (u, r) => ({nm: r, cs: [{n: 'força', v: 50, q: 'mao', r: ''}]}), (u, x, de) => ({nm: de, md: 'normal', c: {n: 'opac.', v: 100, q: 'mao', r: ''}}));
    const R = varre('caso ' + nome, G); if (R.naoMonta.length || R.ruim.length) erro = 'mapa: ' + [...R.naoMonta, ...R.ruim].slice(0, 3).join(' | '); }
  casos.push({nome, erro}); };
const at = (file, o = {}) => ({shaders: [{file, ...o}]}), J = x => JSON.stringify(x);
caso('solto e gerador', [{file: 'cam', id: 'c'}, {file: '@-', dup: 1, id: 's'}, {file: '@-', dup: 2, id: 'g'}, {kind: 'out', id: 'o', layers: [{from: '@c'}, {from: '@g'}]}],
  {'@-#1': at('Borrar'), '@-#2': at('Gera')}, G => G.soltos.length == 1 && G.nos.S1 && G.nos.S1.en && G.nos.S1.en.length == 2 && G.faixas.length == 2 || J(G));
caso('solto lido vira raiz', [{file: '@-', dup: 1, id: 's'}, {kind: 'mix', id: 'm', layers: [{from: '@s'}]}, {kind: 'out', id: 'o', layers: [{from: '@m'}]}],
  {'@-#1': at('Borrar')}, G => G.soltos.length == 0 && G.nos.A1 && G.nos.A1.nv == 1 && G.nos.M.en[0].de == 'A1' && G.nos.S1.de == 'M' || J(G));
caso('fileira sem átomo passa adiante', [{file: 'cam', id: 'c'}, {file: '@c', dup: 1, id: 'p'}, {file: '@p', dup: 2, id: 'e'}, {kind: 'out', id: 'o', layers: [{from: '@e'}]}],
  {'@c#1': {shaders: []}, '@p#2': at('Matiz')}, G => J(G.faixas) == J([{l: 'A', etapas: ['A1', 'A2']}]) && G.nos.S1.de == 'A2' || J(G));
caso('saída vazia e mix vazio', [{file: 'cam', id: 'c'}, {kind: 'mix', id: 'm', layers: []}, {kind: 'out', id: 'o', layers: []}], {},
  G => G.nos.M && G.nos.S1 && !G.nos.S1.de || J(G));
caso('átomo que lê a saída', [{file: 'cam', id: 'c'}, {kind: 'out', id: 'o', layers: [{from: '@c'}]}, {file: '@o', dup: 1, id: 'x'}], {'@o#1': at('Matiz')},
  G => G.nos.G1 && !G.nos.G1.de && G.nos.G1.ref == '↺ S1' || J(G));   // o fio voltaria: vira a marca de laço
caso('máscara e entrada B', [{file: 'cam', id: 'c'}, {file: 'vid', id: 'v'}, {file: '@c', dup: 1, id: 'e'}, {kind: 'out', id: 'o', layers: [{from: '@e'}]}],
  {'@c#1': {shaders: [{file: 'Matiz', ins: ['@v']}], matte: {items: [{file: 'Luma', ins: ['@v']}]}}},
  G => /▒ B1/.test(G.nos.A2.ref) && /máscara ▒ B1/.test(G.nos.A2.ref) || J(G));
caso('pilha antiga de 3 na fonte', [{file: 'cam', id: 'c'}, {kind: 'out', id: 'o', layers: [{from: '@c'}]}], {cam: {shaders: [{file: 'A'}, {file: 'B'}, {file: 'C'}]}},
  (G, un) => J(G.faixas) == J([{l: 'A', etapas: ['A1', 'A2', 'A3', 'A4']}]) && G.nos.S1.de == 'A4' && un.A3.j == 1 && un.A3.key == 'cam' || J(G));
caso('ramo do meio de uma pilha', [{file: 'cam', id: 'c'}, {file: '@i2', dup: 1, id: 'r'}, {kind: 'out', id: 'o', layers: [{from: '@c'}, {from: '@r'}]}],
  {cam: {shaders: [{file: 'A', id: 'i1'}, {file: 'B', id: 'i2'}, {file: 'C', id: 'i3'}]}, '@i2#1': at('Matiz')},
  G => J(G.faixas) == J([{l: 'A', etapas: ['A1', 'A2', 'A3', 'A4']}, {l: 'B', de: 'A3', etapas: ['B4']}]) || J(G));
caso('laço sem fonte', [{file: '@y', dup: 1, id: 'x'}, {file: '@x', dup: 2, id: 'y'}, {kind: 'out', id: 'o', layers: [{from: '@y'}]}],
  {'@y#1': at('A'), '@x#2': at('B')}, G => !!G.nos.S1 || J(G));
caso('cena antiga sem saída (migrate_graph)', entrada.antiga, {}, G => G.nos.S1 && G.nos.S1.en && G.nos.S1.en.length == 2 || J(G));
/* 4. (rodada 6b) a caixa com LUGAR ESCOLHIDO (mp, arrastada por ele): pra frente, pra trás, em cima de um vão, o MIX embaixo de tudo, duas juntas —
   o mapa monta, a caixa fica onde ele pôs, sem caixa sobre caixa, sem fio por dentro de caixa, todo fio com caminho (também o que volta pra trás) */
const movidos = [];
{ const ov = [{file: 'cam', id: 'c'}, {file: 'vid', id: 'v'}, {file: '@c', dup: 1, id: 'e1'}, {file: '@e1', dup: 2, id: 'e2'}, {file: '@e2', dup: 3, id: 'e3'},
    {file: '@v', dup: 4, id: 'f1'}, {kind: 'mix', id: 'm', layers: [{from: '@e3'}, {from: '@f1'}]}, {kind: 'out', id: 'o', layers: [{from: '@m'}]}];
  const bd = {'@c#1': at('A', {id: 'a1'}), '@e1#2': at('B', {id: 'a2'}), '@e2#3': at('C', {id: 'a3'}), '@v#4': at('D', {id: 'a4'})};
  const lugar = u => u.kind === 'atom' ? u.it : u.row;
  const monta = () => { const T = topo(ov, bd, () => ''); return veste(T, (u, r) => ({nm: r, cs: [{n: 'força', v: 50, q: 'mao', r: ''}, {n: 'giro', v: 20, q: 'alt', r: 'LFO1'}],
    ...(lugar(u).mp ? {mp: lugar(u).mp} : {})}), (u, x, de) => ({nm: de, md: 'normal', c: {n: 'opac.', v: 100, q: 'mao', r: ''}})); };
  const L0 = LY.monta(monta(), {foco: null, livre: true, nCenas: 8});
  const meio = bd['@e1#2'].shaders[0], mix = ov[6], fim = bd['@e2#3'].shaders[0];   // o 2º efeito da faixa A (o fio chega e sai), o MIX, o 3º efeito
  for (const [nome, poe] of [['pra frente', [[meio, [L0.W + 40, 120]]]], ['pra trás', [[meio, [60, L0.H + 30]]]], ['em cima de um vão', [[meio, [L0.X[2] - 90, L0.H + 30]]]],
                             ['o mix embaixo de tudo', [[mix, [L0.X[1], L0.H + 40]]]], ['duas juntas, trocadas', [[meio, [L0.X[3] + 40, L0.H + 30]], [fim, [L0.X[1], L0.H + 30]]]]]){
    for (const [o, xy] of poe) o.mp = xy;
    let erro = null;
    try { const G = monta(), R = varre('movida ' + nome, G), L = LY.monta(G, {foco: null, livre: true, nCenas: 8});
      erro = [...R.naoMonta, ...R.ruim].slice(0, 3).join(' | ') || null;
      for (const [o, xy] of poe){ const r = Object.keys(G.nos).find(r => G.nos[r].mp === o.mp), b = r && L.caixas[r];
        if (!b || b.x != xy[0] || b.y != xy[1]) erro = (erro ? erro + ' | ' : '') + `a caixa ${r} devia ficar em ${xy}: ${b && [b.x, b.y]}`; }
    } catch (e){ erro = 'ERRO ' + e.message + ' ' + (e.stack || '').split('\n')[1]; }
    movidos.push({nome, erro});
    for (const [o] of poe) delete o.mp; } }
/* 5. (revisão, A1) o PLUGUE do movimento ocupa o vão antes da caixa: com 0, 1, 2 e todos os efeitos com movimento, nenhum fio passa por dentro de
   caixa nem fica sem caminho. Em cada mesa daqui (a fixa dos gestos, faixas longas com pulos, o clicável e as cenas de verdade). */
const plugues = [];
{ const PLUG = {q: 'alt', r: 'LFO1', g: '∿'};
  const mesas = [];
  const jaMao = G => { const H = JSON.parse(JSON.stringify(G)); for (const no of Object.values(H.nos)) for (const k of [...(no.cs || []), ...(no.en || []).map(e => e.c)]){ k.q = 'mao'; k.r = ''; delete k.g; } return H; };
  const deOv = (nome, ov, bd) => { const T = topo(ov, bd, () => ''); mesas.push([nome, jaMao(veste(T, (u, r) => ({nm: r, cs: u.kind === 'atom' ? [{n: 'força', v: 50}, {n: 'giro', v: 20}, {n: 'limiar', v: 20}] : []}),
    (u, x, de) => ({nm: de, md: 'normal', c: {n: 'opac.', v: 100}})))]); };
  // a mesa fixa dos gestos (v6_open): câmera → Contornar → Matiz; o MIX lê as três; três saídas
  deOv('a fixa dos gestos', [{file: 'cam', id: 'c'}, {file: '@c', dup: 1, id: 'e1'}, {file: '@e1', dup: 2, id: 'e2'}, {kind: 'mix', id: 'm', layers: [{from: '@c'}, {from: '@e1'}, {from: '@e2'}]},
    {kind: 'out', id: 'o', layers: [{from: '@m'}]}, {kind: 'out', id: 'p', layers: [{from: '@e1'}]}, {kind: 'out', id: 'q', layers: [{from: '@c'}]}], {'@c#1': at('A'), '@e1#2': at('B')});
  // duas faixas de 5 efeitos; o MIX lê a fonte, o meio e o fim de cada uma; dois efeitos gerais; uma saída lê o MIX direto
  { const ov = [], bd = {}; let n = 0; const lay = [];
    for (const f of ['a', 'b']){ ov.push({file: f, id: f}); let ant = f; lay.push({from: '@' + f});
      for (let i = 1; i <= 5; i++){ const id = f + i; ov.push({file: '@' + ant, dup: ++n, id}); bd[`@${ant}#${n}`] = at('E'); ant = id; if (i == 2 || i == 5) lay.push({from: '@' + id}); } }
    ov.push({kind: 'mix', id: 'm', layers: lay}, {file: '@m', dup: ++n, id: 'g1'}); bd['@m#' + n] = at('E'); ov.push({file: '@g1', dup: ++n, id: 'g2'}); bd['@g1#' + n] = at('E');
    ov.push({kind: 'out', id: 'o', layers: [{from: '@g2'}]}, {kind: 'out', id: 'p', layers: [{from: '@m'}]});
    deOv('duas faixas com pulos', ov, bd); }
  for (const [nome, fn] of [['clicável pequena', C.cenaPequena], ['clicável grande', C.cenaGrande], ['clicável lotada', C.cenaLotada]]){ const g = fn(), {ov, bd} = real(g); deOv(nome, ov, bd); }
  for (const [nome, ov, bd] of entrada.reais) mesas.push([nome, jaMao(veste(topo(ov, bd, cat), roupa, ent))]);
  for (const [nome, G0] of mesas){
    const ids = Object.keys(G0.nos).filter(r => (G0.nos[r].cs || []).length), conj = [[], ...ids.map(r => [r])];
    for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) conj.push([ids[i], ids[j]]);
    conj.push(ids);
    const r = {nome, conj: 0, com: {}, ex: [], cruza: 0, W: [0, 0]};
    for (const cj of conj){ const G = JSON.parse(JSON.stringify(G0)); for (const id of cj) for (const k of G.nos[id].cs) Object.assign(k, PLUG);
      const L = LY.monta(G, {foco: null, livre: true, nCenas: 8}), n = cj.length > 2 ? 'todos' : cj.length, ruim = confere(G, L); r.conj++;
      if (cj.length == 0) r.W[0] = L.W; if (cj.length == ids.length) r.W[1] = L.W;
      if (LY.cruzes(L.fios).length) r.cruza++;
      if (ruim.length){ r.com[n] = (r.com[n] || 0) + 1; if (r.ex.length < 4) r.ex.push(`[${cj}] ` + ruim.slice(0, 3).join(' | ')); } }
    plugues.push(r); } }
process.stdout.write(JSON.stringify({volta, resultados, casos, movidos, plugues}));
"""


def main():
    v = '-v' in sys.argv
    node = shutil.which('node') or next(iter(sorted(glob.glob(os.path.expanduser('~/.local/node-*/bin/node')), reverse=True)), None)   # (rodada 6) o node fora do PATH também
    if not node:
        print('mapa_layout: sem node aqui — pulei (o layout do mapa precisa do node pra rodar fora do navegador)')
        return 0
    antiga = D.migrate_graph([{'file': 'webcam:/dev/video0', 'opacity': 0.5}, {'file': 'default/a.mp4'}])
    entrada = {'antiga': antiga, 'bloco': bloco(), 'cena': os.path.join(RAIZ, 'design', 'prototipos-painel', 'clicavel', 'cena.js'), 'meta': meta(),
               'reais': cenas_reais()}
    p = subprocess.run([node, '-e', JS], input=json.dumps(entrada), capture_output=True, text=True, timeout=600)
    if p.returncode:
        print(p.stderr[-3000:])
        raise SystemExit('mapa_layout: o node falhou')
    r = json.loads(p.stdout)
    falhas = []
    for x in r['volta']:
        if x['erros']:
            falhas.append(f"VOLTA {x['nome']}: o topo não devolve a mesa do clicável:\n  " + '\n  '.join(x['erros'][:12]))
    for x in r['casos']:
        if x['erro']:
            falhas.append(f"caso {x['nome']}: {x['erro'][:400]}")
    print(f"  {len(r['casos'])} casos raros do formato de verdade: {sum(not x['erro'] for x in r['casos'])} ok")
    for x in r['movidos']:
        if x['erro']:
            falhas.append(f"caixa movida ({x['nome']}): {x['erro'][:500]}")
    print(f"  {len(r['movidos'])} mapas com caixa movida (rodada 6b): {sum(not x['erro'] for x in r['movidos'])} ok")
    for x in r['plugues']:
        print(f"  movimento em 0, 1, 2 e todos os efeitos · {x['nome']}: {x['conj']} mapas, com problema: {x['com'] or 0}, fio cruzando: {x['cruza']}, largura {x['W'][0]:.0f} → {x['W'][1]:.0f}")
        if x['com']:
            falhas.append(f"plugue ({x['nome']}): {sum(x['com'].values())} de {x['conj']} mapas com fio por dentro de caixa ou sem caminho:\n  " + '\n  '.join(x['ex']))
    cruza_reais = 0
    for x in r['resultados']:
        cab = f"{x['nome']}: {x['vistas']} vistas, layout {x['msMed']:.1f} ms (pior {x['msMax']:.0f}), fio cruzando: {x['cruza']['solto']}"
        if 'caixas' in x:
            cab += f" · {x['caixas']} caixas, {x['faixas']} faixas, {x['soltos']} soltos"
        print(' ', cab)
        if x.get('cruzaEx'):
            print('     cruzam:', x['cruzaEx'])
        if x['naoMonta']:
            falhas.append(f"{x['nome']}: {len(x['naoMonta'])} vistas não montam: {x['naoMonta'][:6]}")
        if x['ruim']:
            falhas.append(f"{x['nome']}: {len(x['ruim'])} problemas:\n  " + '\n  '.join(x['ruim'][:12]))
        for q in x.get('perdidos') or []:
            falhas.append(f"{x['nome']}: {q}")
        if x.get('clicavel'):
            if x['cruza']['solto']:
                falhas.append(f"{x['nome']}: {x['cruza']['solto']} vistas com fio cruzando (o clicável: 0)")
        else:
            cruza_reais += x['cruza']['solto']
        if x['msMax'] > 250:
            falhas.append(f"{x['nome']}: o layout levou {x['msMax']:.0f} ms numa vista (o clicável: pior 57 ms)")
    if cruza_reais > CRUZA_REAIS:
        falhas.append(f'cenas de verdade: {cruza_reais} vistas com fio cruzando (trava: {CRUZA_REAIS})')
    elif cruza_reais < CRUZA_REAIS:
        print(f'  melhorou: {cruza_reais} vistas com fio cruzando nas cenas de verdade (trava {CRUZA_REAIS}): baixe o CRUZA_REAIS')
    if falhas:
        print('\n'.join('FALHA ' + f for f in falhas))
        return 1
    print('mapa_layout ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
