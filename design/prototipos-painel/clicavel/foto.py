"""Fotos e conferência do clicável, com UM Chrome só: python foto.py [filtro…]
Cada estado em 1280×720 (fotos/<estado>.webp, a 1,5×) e 1920×1080 (fotos/<estado>-1080.webp), e o conferidor da página (app.js: texto
cortado ou fora da caixa, encavalado, fio sobre texto ou por dentro de caixa, caixa sobre caixa, plugue sobre caixa, tecla com dois donos)
nos dois tamanhos. Termina com erro se sobrar acusação."""
import base64
import os
import sys
import time

import cv2
import numpy as np

from cdp import AQUI, abre, chrome

FIL = sys.argv[1:]
# estado: o que fazer depois de abrir (JS, com T = os ganchos do app)
ESTADOS = {
    'normal': '',
    'lente': 'T.A.lente()',
    'quem-mexe': 'T.A.qm(); T.S.qmSel = T.movers(T.mesa()).findIndex(m => m.r == "LFO1"); T.pinta()',
    'adsr': 'T.A.flash(true); await new Promise(r => setTimeout(r, 900))',
    'adsr-lente': 'T.S.foco = {id: "J", ci: 4}; T.A.lente(); T.A.flash(true); await new Promise(r => setTimeout(r, 900))',
    'pre-moldura': 'T.A.jeito("moldura"); T.A.pre()',
    'pre-negativo': 'T.A.jeito("negativo"); T.A.pre()',
    'pre-listra': 'T.A.jeito("listra"); T.A.pre()',
    'grande': 'T.A.tipo("grande")',
    'grande-lente': 'T.A.tipo("grande"); T.A.lente()',
    'grande-qm': 'T.A.tipo("grande"); T.A.qm()',
    'lotada': 'T.A.tipo("lotada")',
    'paleta': 'T.A.pal(); const i = document.querySelector(".pal input"); i.value = "ne"; i.dispatchEvent(new Event("input"))',
    'teclas': 'T.A.aj()',
    'learn': 'T.A.learnS()',
}


def main():
    ruim = 0
    os.makedirs(os.path.join(AQUI, 'fotos'), exist_ok=True)
    with chrome() as c:
        for nome, js in ESTADOS.items():
            if FIL and not any(x in nome for x in FIL):
                continue
            for w, h, dpr in ((1920, 1080, 1), (1280, 720, 1.5)):
                abre(c, w, h, dpr)
                c.js(js + '; return 1')
                time.sleep(.15)
                c.js("await Promise.all([...document.images].map(i => i.decode().catch(() => 0))); return 1")
                r = c.js('const r = T.confere(); return r.length ? r.join("\\n") : "ok"')
                ruim += r != 'ok'
                print(f'{nome} {w}: {r}')
                b = base64.b64decode(c.send('Page.captureScreenshot', format='png')['data'])
                cv2.imwrite(os.path.join(AQUI, 'fotos', nome + ('-1080' if w == 1920 else '') + '.webp'),
                            cv2.imdecode(np.frombuffer(b, np.uint8), 1), [cv2.IMWRITE_WEBP_QUALITY, 90])
    return ruim


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
