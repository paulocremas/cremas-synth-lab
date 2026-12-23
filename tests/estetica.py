"""REVISAO DE ESTETICA: fotografa TODAS as superficies do /v6 (1366x768, o notebook do usuario) numa pasta — o antes/depois de uma
rodada de pele (rodada 5: o MAPA, a lente, o Q, a paleta, o menu, a gaveta Cenas, as gavetas). Sobe o dash isolado (= tests/dash_gestos.py: porta 8799, tuning temporario, cena fixa).

    .venv/bin/python tests/estetica.py design/revisao/antes            # todas
    .venv/bin/python tests/estetica.py design/revisao/depois lente equip   # so' as que tem essas palavras no nome
"""
import base64
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dash_gestos as T   # noqa: E402

FAMS = ['cor', 'luz', 'forma', 'geometria', 'distorcao', 'textura', 'tempo', 'gerador', 'mascara']

# um modulo de cada FAMILIA (o 1o atomo de cada uma), cada um lendo a fonte (o mapa arruma sozinho: rodada 5, sem posicao)
VITRINE = """
  const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
  const keep = new Set([chKey(src)]); lastOverlays = lastOverlays.filter(o => keep.has(chKey(o)));
  for (const k of Object.keys(lastBindings)) if (k !== chKey(src)) delete lastBindings[k];
  const atoms = lastShaderList.filter(f => isAtomFile(f) && metaOf(f).atom), made = [];
  for (const fam of FAMS){ const f = atoms.find(a => catOf(a) === fam); if (!f) continue; made.push(newNode(ref, [0, 0], newModule(f))); }
  newMix('out', '@' + made[made.length - 1].id, [0, 0]);
  sendOverlays(true); sendBindings(true); cvSig = ''; renderBoxes(); MAPAV.refaz(true); return made.length"""


def shot(c, out, name, only):
    if only and not any(w in name for w in only):
        return
    png = base64.b64decode(c.send('Page.captureScreenshot', format='png')['data'])
    open(os.path.join(out, name + '.png'), 'wb').write(png)
    print('  foto:', name)


def esc(c):
    c.js("document.querySelectorAll('.nmenu').forEach(x => x.remove()); if (drawer) openDrawer(drawer); document.body.classList.remove('cn-open');"
         " const t = document.getElementById('tpop'); if (t) t.remove(); return 1")
    T.tecm(c, 'Escape')
    time.sleep(0.3)


def main(out, only):
    os.makedirs(out, exist_ok=True)
    c, br, tmp, _ = T.boot()
    try:
        c.send('Emulation.setDeviceMetricsOverride', width=1366, height=768, deviceScaleFactor=1, mobile=False)
        T.v6_open(c)
        mz, ct = T.KX('Matiz'), T.KX('Contornar')
        c.js(f"const k = {mz}; applyPreset(k, 0, knobsOf(stackOf(k)[0].file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
        time.sleep(0.4)
        c.js(f"const k = {ct}; applyPreset(k, 0, knobsOf(stackOf(k)[0].file)[1], 'drop'); cvSig = ''; renderBoxes(); return 1")
        time.sleep(1.0)
        shot(c, out, '01-mapa', only)
        T.foca(c, T.RX('Contornar'), 0, 'lente')
        time.sleep(0.6)
        shot(c, out, '02-lente', only)
        esc(c)
        T.foca(c, T.RX('Contornar'), 0, 'qm')
        time.sleep(0.6)
        shot(c, out, '03-quem-mexe', only)
        esc(c)
        T.tecm(c, 'k', mods=2)   # Ctrl+K = a paleta (tudo)
        time.sleep(0.5)
        shot(c, out, '04-paleta', only)
        esc(c)
        T.foca(c, T.RX('Matiz'), 0)
        T.tecm(c, 'l')   # L = quem mexe aqui (no controle em foco)
        time.sleep(0.5)
        shot(c, out, '04-paleta-mexe', only)
        esc(c)
        c.js(f"menuOf({ct}, 0); return 1")
        time.sleep(0.5)
        shot(c, out, '05-menu-modulo', only)
        esc(c)
        c.js("abreCenas(true); return 1")   # a gaveta Cenas (rodada 5)
        time.sleep(0.5)
        shot(c, out, '07-cenas', only)
        esc(c)
        c.click(*T.center(c, '#music'))
        time.sleep(0.5)
        shot(c, out, '10-tempo', only)
        esc(c)
        # as GAVETAS
        for tab in ['entrada', 'saida', 'telao', 'luzes', 'lib', 'controle']:
            c.js(f"openDrawer('eq', '{tab}'); return 1")
            time.sleep(0.6)
            shot(c, out, '11-equip-' + tab, only)
        c.js("openDrawer('eq'); return 1")
        time.sleep(0.3)
        c.js("openDrawer('sos'); return 1")
        time.sleep(0.6)
        shot(c, out, '12-socorro', only)
        c.js("openDrawer('sos'); return 1")
        time.sleep(0.3)
        # a MAO ligada num knob: o bloco dela no Q
        c.js("newMao([40, 40]); return 1")
        time.sleep(0.4)
        c.js(f"const k = {ct}; linkMv(k, 0, knobsOf(stackOf(k)[0].file)[2], 'mao-m1'); cvSig = ''; renderBoxes(); return 1")
        time.sleep(0.6)
        c.js("MAPAV.act('mao'); return 1")
        time.sleep(0.6)
        shot(c, out, '14-mao', only)
        esc(c)
        # a VITRINE: um modulo de cada familia
        n = c.js("const FAMS = " + repr(FAMS).replace("'", '"') + ";" + VITRINE)
        time.sleep(1.4)
        shot(c, out, '13-familias', only)
        print(f'  ({n} familias na vitrine)')
    finally:
        T.kill_browser(br)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
