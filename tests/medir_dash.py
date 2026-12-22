"""(revisão de design, fase 4, 2026-12-05) MEDE o dash pra refatoração "comportamento igual, código menor": antes/depois de cada
sub-fase. Sobe o dash isolado (= tests/dash_gestos.py: porta 8799, tuning temporário, Chromium sem tela) com a cena fixa e mede:
  linhas    dash5.html / dash_server.py
  abrir     ms do Page.navigate até o canvas ter a cena
  parado    fps real (requestAnimationFrame) e ms do quadro do canvas (G6.stats.ms) sem nada mexendo
  andando   o mesmo com a câmera andando a cada quadro (o canvas redesenha tudo)
  heap      MB de JS depois de 1 min de uso simulado (sem crescer = sem vazamento grosseiro)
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
    return c.js(f"""return new Promise(res => {{ let n = 0, t0 = performance.now(), ms = [], x0 = G6.cam.x;
      const tick = t => {{ n++; if ({'true' if move else 'false'}){{ G6.cam.x = x0 + Math.sin(t / 300) * 200; G6.dirty(); }}
        if (G6.stats) ms.push(G6.stats.ms);
        if (t - t0 < {secs * 1000}) requestAnimationFrame(tick);
        else {{ G6.cam.x = x0; G6.dirty(); ms.sort((a, b) => a - b); res([Math.round(n / ((t - t0) / 1000) * 10) / 10, ms.length ? Math.round(ms[ms.length >> 1] * 100) / 100 : null]); }} }};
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
          sendOverlays(true); sendBindings(true); MAPAV.liga(true); return 1""")
        time.sleep(1.5)
        out['caixas'] = c.js("return Object.keys(MAPAV.dados().G.nos).length")
        fps = """return new Promise(res => { let n = 0, t0 = performance.now(); const tick = t => { n++; if (t - t0 < 4000) requestAnimationFrame(tick); else res(Math.round(n / ((t - t0) / 1000) * 10) / 10); }; requestAnimationFrame(tick); })"""
        out['parado_fps'] = c.js(fps)
        out['refaz_ms'] = c.js("const t = performance.now(); for (let i = 0; i < 10; i++) MAPAV.refaz(true); return Math.round((performance.now() - t) / 10 * 10) / 10")
        c.js("MAPAV.sh.querySelector('[data-a=lente]').click(); return 1")
        time.sleep(0.5)
        out['lente_fps'] = c.js(fps)
        out['linhas_vivas'] = c.js("return MAPAV.sh.querySelectorAll('[data-k]').length")
        c.js("MAPAV.liga(false); return 1")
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
        out['parado_fps'], out['parado_ms'] = fps_ms(c, 4, False)
        out['andando_fps'], out['andando_ms'] = fps_ms(c, 4, True)
        # uso simulado: abre/fecha menus e o popover, enquadra, mexe em knob e cabo (o que os gestos mais fazem), 1 min
        t1 = time.time()
        while time.time() - t1 < 60:
            c.js("""const n = G6.scene.nodes[(Math.random() * G6.scene.nodes.length) | 0]; if (n){ menuOf(n.key, n.an ? 0 : -1);
              document.querySelectorAll('.nmenu').forEach(x => x.remove()); G6.frameBox(n.x, n.y, n.x + n.w, n.y + n.h); }
              const a = G6.scene.nodes.find(q => q.an); if (a){ const k = (a.ctrls.find(q => q.kind === 'knob') || {}).kn;
              if (k){ openPop({ kind: 'mov', key: a.key, j: 0, n: k.n }); closePop(); } }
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
