"""(revisão de design, fase 4, 2026-12-05) MEDE o dash pra refatoração "comportamento igual, código menor": antes/depois de cada
sub-fase. Sobe o dash isolado (= tests/dash_gestos.py: porta 8799, tuning temporário, Chromium sem tela) com a cena fixa e mede:
  linhas    dash5.html / dash_server.py
  abrir     ms do Page.navigate até o canvas ter a cena
  parado    fps real (requestAnimationFrame) e ms do quadro do canvas (G6.stats.ms) sem nada mexendo
  andando   o mesmo com a câmera andando a cada quadro (o canvas redesenha tudo)
  heap      MB de JS depois de 1 min de uso simulado (sem crescer = sem vazamento grosseiro)
Uso: .venv/bin/python tests/medir_dash.py [rótulo]   (o rótulo vai na linha do resultado; ~40 s)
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
    main(' '.join(sys.argv[1:]))
