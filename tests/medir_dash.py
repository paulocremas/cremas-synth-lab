"""(revisão de design, fase 4, 2026-12-05) MEDE o dash pra refatoração "comportamento igual, código menor": antes/depois de cada
sub-fase. Sobe o dash isolado (= tests/dash_gestos.py: porta 8799, tuning temporário, Chromium sem tela) com a cena fixa e mede:
  linhas    dash5.html / dash_server.py
  abrir     ms do Page.navigate até o mapa ter a cena
  parado    fps real (requestAnimationFrame) sem nada mexendo
  andando   o mesmo com um knob mudando a cada quadro (= girar um knob do MIDI: a barra, o envio ao vivo)
  heap      MB de JS depois de 1 min de uso simulado (sem crescer = sem vazamento grosseiro)
  (rodada 5, 2026-12-23: o canvas G6 saiu — as medidas são do MAPA; antes = o G6: parado_ms/andando_ms eram o quadro do canvas)
Uso: .venv/bin/python tests/medir_dash.py [rótulo]   (o rótulo vai na linha do resultado; ~40 s)
     .venv/bin/python tests/medir_dash.py --mapa [rótulo]   (PROMPT 3, rodada 3) o MAPA NOVO com a cena grande (37 caixas: 6 faixas de 4
     efeitos, mix, 5 gerais, saída, um LFO andando): fps real parado e com a lente, e os ms de refazer o desenho
Obs.: Chromium SEM tela = sem GPU de verdade; serve pra COMPARAR antes/depois na mesma máquina, não como número absoluto."""
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dash_gestos as T   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lines(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return sum(1 for _ in f)


def fps_ms(c, secs, move):
    """fps real em secs segundos; move = um knob do Contornar mudando a cada quadro (o alvo do MIDI dele: set + envio ao vivo)"""
    return c.js(f"""const k = {T.KX('Contornar')}, s = k && stackOf(k)[0], C = s ? CTRL[`bar:${{k}}:${{s.id || 0}}:limiar`] : null;
      return new Promise(res => {{ let n = 0, t0 = performance.now();
      const tick = t => {{ n++; if ({'true' if move else 'false'} && C){{ C.set(0.5 + Math.sin(t / 300) * 0.4); if (C.io) C.io.live(); }}
        if (t - t0 < {secs * 1000}) requestAnimationFrame(tick);
        else res([Math.round(n / ((t - t0) / 1000) * 10) / 10, !!C]); }};
      requestAnimationFrame(tick); }})""")


def mapa(label=''):
    out = {'rotulo': label}
    c, br, tmp, _ = T.boot()
    try:
        c.send('Emulation.setDeviceMetricsOverride', width=1920, height=1080, deviceScaleFactor=1, mobile=False)
        T.v6_open(c)
        out['caixas'] = c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), sid = ensureRowId(src);
          const fx = ['Paleta', 'Contornar', 'Matiz', 'Saturar', 'Vinheta', 'Espelhar', 'Grao', 'Neon'].map(n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'))).filter(Boolean);
          const cria = (ref, xy, f) => { const antes = new Set(lastOverlays.map(chKey)); newNode(ref, xy, newModule(f)); return '@' + rowOf(lastOverlays.map(chKey).find(k => !antes.has(k))).id; };
          const fins = [];
          for (let f = 0; f < 6; f++){ let ref = '@' + sid; for (let j = 0; j < 4; j++) ref = cria(ref, [40 + 400 * j, 3000 + 500 * f], fx[(f * 4 + j) % fx.length]); fins.push(ref); }
          const m = newMix('mix', fins[0], [2000, 3000], 8); for (const f of fins.slice(1)) m.layers.push({ from: f, slot: m.layers.length });
          let ref = '@' + m.id; for (let j = 0; j < 5; j++) ref = cria(ref, [2400 + 400 * j, 3000], fx[(j + 3) % fx.length]);
          newMix('out', ref, [4600, 3000]); newCtl({ kind: 'lfo' }, [40, 6000]);
          const k = Object.keys(lastBindings).find(k => (stackOf(k)[0] || {}).file === fx[0]); linkMv(k, 0, 'matiz', ctlStore()[ctlStore().length - 1].id);
          sendOverlays(true); sendBindings(true); return 1""")
        time.sleep(1.5)
        out['caixas'] = c.js("return Object.keys(MAPAV.dados().G.nos).length")
        fps = """return new Promise(res => { let n = 0, t0 = performance.now(); const tick = t => { n++; if (t - t0 < 4000) requestAnimationFrame(tick); else res(Math.round(n / ((t - t0) / 1000) * 10) / 10); }; requestAnimationFrame(tick); })"""
        out['parado_fps'] = c.js(fps)
        out['refaz_ms'] = c.js("const t = performance.now(); for (let i = 0; i < 10; i++) MAPAV.refaz(true); return Math.round((performance.now() - t) / 10 * 10) / 10")
        c.js("MAPAV.sh.querySelector('[data-a=lente]').click(); return 1")
        time.sleep(0.5)
        out['lente_fps'] = c.js(fps)
        out['linhas_vivas'] = c.js("return MAPAV.sh.querySelectorAll('[data-k]').length")
    finally:
        T.kill_browser(br)
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps(out, ensure_ascii=False))
    return out


def main(label=''):
    out = {'rotulo': label, 'dash5_linhas': lines('dash5.html'), 'dash_server_linhas': lines('src/dash_server.py')}
    c, br, tmp, _ = T.boot()
    try:
        c.send('Emulation.setDeviceMetricsOverride', width=1366, height=768, deviceScaleFactor=1, mobile=False)
        t0 = time.time()
        T.v6_open(c)
        out['abrir_ms'] = round((time.time() - t0) * 1000)
        time.sleep(1.0)
        out['parado_fps'], _ = fps_ms(c, 4, False)
        out['andando_fps'], ok = fps_ms(c, 4, True)
        assert ok, 'o knob do Contornar devia ser um alvo do MIDI'
        # uso simulado: o foco anda entre as caixas, abre/fecha a lente e o Q, abre o menu do módulo, 1 min
        t1 = time.time()
        while time.time() - t1 < 60:
            c.js("""const d = MAPAV.dados(), rs = Object.keys(d.G.nos), r = rs[(Math.random() * rs.length) | 0]; if (r){ MAPAV.focaEm(r, 0);
              const u = d.T.un[r]; menuOf(u.key, u.kind === 'atom' ? u.j : -1); document.querySelectorAll('.nmenu').forEach(x => x.remove());
              MAPAV.act(Math.random() < 0.5 ? 'lente' : 'qm'); }
              cvSig = ''; renderBoxes(); return 1""")
            time.sleep(0.15)
        c.send('HeapProfiler.collectGarbage')
        time.sleep(0.5)
        out['heap_mb'] = round(c.js("return performance.memory ? performance.memory.usedJSHeapSize : 0") / 1e6, 1)
    finally:
        T.kill_browser(br)
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps(out, ensure_ascii=False))
    return out


if __name__ == '__main__':
    if sys.argv[1:2] == ['--mapa']:
        mapa(' '.join(sys.argv[2:]))
    else:
        main(' '.join(sys.argv[1:]))
