"""REVISAO DE DESIGN (2026-12-03): fotografa o MENU DO MODULO de cada TIPO (o direito; ate' a fase 1 era o PAINEL do duplo clique) e o painel "cena ▾" com
bancos de verdade (varias cenas, um banco com mais de 8, PROXIMA marcada). Sobe o dash isolado (= tests/dash_gestos.py: porta 8799,
tuning temporario). Uso: .venv/bin/python tests/paineis_foto.py design/revisao-design/antes [palavra...]
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dash_gestos as T   # noqa: E402
from estetica import shot, esc   # noqa: E402

TIPOS = [   # (nome da foto, JS que devolve [key, j] do modulo)
    ('p1-fonte', "const o = lastOverlays.find(o => !isTapKey(o.file) && !o.kind); return [chKey(o), -1]"),
    ('p2-atomo', "const n = G6.scene.nodes.find(n => n.an && /Contornar/.test(n.an.file)); return [n.key, 0]"),
    ('p3-mistura', "const o = lastOverlays.find(o => o.kind === 'mix'); return o ? [chKey(o), -1] : null"),
    ('p4-saida', "const o = lastOverlays.find(o => o.kind === 'out'); return [chKey(o), -1]"),
    ('p5-alterador', "return [CTL_KEY, 0]"),
    ('p6-evento', "return [EV_KEY, -1]"),
    ('p7-mao', "return [MAO_KEY, -1]"),
]


def main(out, only):
    os.makedirs(out, exist_ok=True)
    c, br, tmp, _ = T.boot()
    try:
        c.send('Emulation.setDeviceMetricsOverride', width=1366, height=768, deviceScaleFactor=1, mobile=False)
        T.v6_open(c)
        # um MIXER no meio, um alterador num knob, o RELOGIO E SOM e a MAO
        c.js("const b = G6.scene.nodes.find(n => n.an && /Matiz/.test(n.an.file)); const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind);"
             "const m = newMix('mix', '@' + ensureRowId(src), [1340, 900]); return 1")
        time.sleep(0.4)
        c.js("const n = G6.scene.nodes.find(n => n.an && /Matiz/.test(n.an.file)); applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
        time.sleep(0.4)
        c.js("const yb = Math.max(...G6.scene.nodes.map(n => n.y + n.h)); newEvm([40, yb + 40]); newMao([500, yb + 40]); return 1")
        time.sleep(0.6)
        c.js("tidy(); G6.fit(true); return 1")
        time.sleep(0.8)
        for nome, js in TIPOS:
            if only and not any(w in nome for w in only):
                continue
            kj = c.js(js)
            if not kj:
                print('  (sem', nome, ')')
                continue
            c.js(f"G6.fit(true); return 1")
            time.sleep(0.5)
            c.js(f"menuOf({kj[0]!r}, {kj[1]}); return 1".replace("'", '"'))   # (fase 1) o MENU DO MODULO no lugar do painel
            time.sleep(0.5)
            shot(c, out, nome, None)
            esc(c)
            time.sleep(0.2)
        # CENAS E BANCOS: 11 cenas, 2 bancos (um com 10), PROXIMA marcada
        if not only or any('cena' in w for w in only):
            c.js("""(async () => {
              for (let i = 1; i <= 10; i++) await post('/scene-new', { name: 'música ' + i });
              await post('/set-cmd', { op: 'new', name: 'show sexta' });
              for (let i = 1; i <= 10; i++) await post('/set-cmd', { op: 'add', name: 'show sexta', scene: 'música ' + i });
              await post('/set-cmd', { op: 'new', name: 'ensaio' });
              await post('/set-cmd', { op: 'select', name: 'show sexta' });
              await post('/scene', { name: 'música 3' });
              await post('/cue', { name: 'música 4' }).catch(() => 0);
            })(); return 1""")
            time.sleep(2.5)
            c.js("if (typeof cueScene === 'function') cueScene('música 4'); return 1")
            time.sleep(0.8)
            c.click(*T.center(c, '#cn-btn'))
            time.sleep(0.6)
            shot(c, out, 'p8-cenas-banco', None)
            c.js("const p = document.querySelector('#scenes .pad[data-sc=\"música 6\"]'), r = p.getBoundingClientRect();"
                 " p.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, clientX: r.left + 60, clientY: r.top + 20 })); return 1")   # (fase 2) o MENU DA CENA no lugar da engrenagem
            time.sleep(0.4)
            shot(c, out, 'p9-cena-menu', None)
            esc(c)
            c.js("document.getElementById('sc-lib').open = true; document.getElementById('sc-tr').open = true; document.body.classList.remove('cn-open'); return 1")
            c.click(*T.center(c, '#cn-btn'))
            time.sleep(0.3)
            shot(c, out, 'p9b-cenas-recolhidos-abertos', None)
            esc(c)
            c.js("MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]), outputs: new Map(), onstatechange: null }; sceneSig = ''; renderScenes(); return 1")   # como se o MIDI Mix estivesse ligado: R1..R8 + paginas
            time.sleep(0.3)
            c.click(*T.center(c, '#cn-btn'))
            time.sleep(0.6)
            shot(c, out, 'p10-cenas-midimix', None)
            esc(c)
    finally:
        T.kill_browser(br)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
