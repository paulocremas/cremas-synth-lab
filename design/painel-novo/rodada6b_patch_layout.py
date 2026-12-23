"""6b, parte 1: o layout aceita caixa com lugar escolhido (mp) e os fios acham caminho em qualquer lugar."""
import sys
p = sys.argv[1]
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:100])
    s = s.replace(a, b)


# 1) depois de tudo posto (e antes dos satélites), quem tem mp vai pra lá; o mapa cresce pra caber
rep("""  // satélites: o botão com ADSR embaixo da caixa que ele move; as cenas embaixo das saídas
  const fundo = c =>""", """  // (rodada 6b) a caixa com LUGAR ESCOLHIDO (mp, arrastada por ele) fica onde ele pôs; o fio dela sai/chega no meio da prévia
  if (V.livre) for (const [id, b] of Object.entries(out.caixas)){ const m = G.nos[id] && G.nos[id].mp;
    if (m){ b.x = Math.max(0, Math.round(m[0])); b.y = Math.max(K.ZH + 4, Math.round(m[1])); b.solta = 1; } }
  // satélites: o botão com ADSR embaixo da caixa que ele move; as cenas embaixo das saídas
  const fundo = c =>""")
rep("""  if (V.livre){ const fim = Math.max(K.ZH, ...[...Object.values(out.caixas), ...Object.values(out.sats)].map(b => b.y + b.h));
    out.H = fim + 16 + (shelf ? shelf + 8 : 0); out.shelf = shelf ? {y: fim + 16, h: shelf} : null; }""",
    """  if (V.livre){ const todas = [...Object.values(out.caixas), ...Object.values(out.sats)], fim = Math.max(K.ZH, ...todas.map(b => b.y + b.h));
    out.H = fim + 16 + (shelf ? shelf + 8 : 0); out.shelf = shelf ? {y: fim + 16, h: shelf} : null;
    out.W = Math.max(out.W, ...todas.map(b => b.x + b.w + 24)); }""")
# 2) a porta da caixa solta: o meio da prévia (a altura da faixa não vale pra ela)
rep("""    const b = L.caixas[k], fy = b.lane != null ? L.faixas.find(f => f.l == b.lane)?.fy : null;""",
    """    const b = L.caixas[k], fy = b.lane != null && !b.solta ? L.faixas.find(f => f.l == b.lane)?.fy : null;""")
# 3) o caminho GERAL (rodada 6b): quando os vãos das colunas não servem (caixa solta, fio que volta pra trás), procura x e y nas bordas das caixas
rep("""    av0.push(`fio ${a.de} → ${a.para} sem caminho livre`); const x = Math.round((s.x + t.x) / 2);
    fixos.push({f: fio([[s.x, s.y], [x, s.y], [x, t.y], [t.x, t.y]]), u: []});""",
    """    const g = geral(s, t, A, B); if (g){ fixos.push({f: fio(g), u: []}); continue; }
    av0.push(`fio ${a.de} → ${a.para} sem caminho livre`); const x = Math.round((s.x + t.x) / 2);
    fixos.push({f: fio([[s.x, s.y], [x, s.y], [x, t.y], [t.x, t.y]]), u: []});""")
rep("""  const caminhoOk = (s, t, x, A, B) => livre(s.x, s.y, x, s.y, A, B) && livre(x, s.y, x, t.y, A, B) && livre(x, t.y, t.x, t.y, A, B);""",
    """  const caminhoOk = (s, t, x, A, B) => livre(s.x, s.y, x, s.y, A, B) && livre(x, s.y, x, t.y, A, B) && livre(x, t.y, t.x, t.y, A, B);
  /* (rodada 6b) o caminho GERAL: 1) sai pra direita, desce num x livre, entra pela esquerda (x das bordas das caixas, o mais perto do destino
     primeiro); 2) com desvio: sai, vai até uma altura livre (rente a uma caixa, o topo, o pé), anda até antes do destino e desce — também pra trás */
  const geral = (s, t, A, B) => {
    const xs0 = new Set([Math.round(t.x - 14), Math.round(s.x + 10), Math.round((s.x + t.x) / 2)]);
    for (const o of obs){ xs0.add(Math.round(o.x - 9)); xs0.add(Math.round(o.x + o.w + 9)); }
    const um = [...xs0].filter(x => x >= s.x + 6 && x <= t.x - 10).sort((a, b) => Math.abs(t.x - 14 - a) - Math.abs(t.x - 14 - b));
    for (const x of um) if (caminhoOk(s, t, x, A, B)) return [[s.x, s.y], [x, s.y], [x, t.y], [t.x, t.y]];
    const xa = [...xs0].filter(x => x >= s.x + 6).sort((a, b) => a - b).slice(0, 8), xb = [...xs0].filter(x => x <= t.x - 10).sort((a, b) => b - a).slice(0, 8);
    const pe = L.H - (L.shelf ? L.shelf.h : 0) - 6, ys = new Set([K.ZH + 2, pe]);
    for (const o of obs){ ys.add(Math.round(o.y - 8)); ys.add(Math.round(o.y + o.h + 8)); }
    const cys = [...ys].filter(y => y >= K.ZH + 2 && y <= pe).sort((a, b) => Math.abs(a - s.y) + Math.abs(a - t.y) - Math.abs(b - s.y) - Math.abs(b - t.y));
    for (const cy of cys) for (const x1 of xa) if (livre(s.x, s.y, x1, s.y, A, B) && livre(x1, s.y, x1, cy, A, B)) for (const x2 of xb)
      if (livre(x1, cy, x2, cy, A, B) && livre(x2, cy, x2, t.y, A, B) && livre(x2, t.y, t.x, t.y, A, B)) return [[s.x, s.y], [x1, s.y], [x1, cy], [x2, cy], [x2, t.y], [t.x, t.y]];
    return null;
  };""")
open(p, 'w', encoding='utf-8').write(s)
print('6b layout ok')
