"""FOTO DA TELA INTEIRA do painel (barra, mapa, aviso) com a cena fixa dos testes — o antes/depois da pele.
    .venv/bin/python tests/tela_foto.py design/fase4/depois.png [lente]   # lente = com a lente do Contornar aberta (rodada 5: era o painel do modulo)"""
import base64
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dash_gestos as T


def main(out, lente=False):
    c, br, tmp, _ = T.boot()
    try:
        c.send('Emulation.setDeviceMetricsOverride', width=1366, height=768, deviceScaleFactor=1, mobile=False)
        T.v6_open(c)
        c.js(f"const k = {T.KX('Matiz')}; applyPreset(k, 0, knobsOf(stackOf(k)[0].file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
        time.sleep(0.6)
        c.js(f"const k = {T.KX('Contornar')}; applyPreset(k, 0, knobsOf(stackOf(k)[0].file)[1], 'drop'); cvSig = ''; renderBoxes(); return 1")   # um envelope pela SECAO
        time.sleep(0.6)
        if lente:
            T.foca(c, T.RX('Contornar'), 0, 'lente')
        c.js("toast('exemplo de aviso no visor'); return 1")
        time.sleep(1.0)
        png = base64.b64decode(c.send('Page.captureScreenshot', format='png')['data'])
        open(out, 'wb').write(png)
        print('foto:', out)
    finally:
        T.kill_browser(br)


if __name__ == '__main__':
    main(sys.argv[1], 'lente' in sys.argv[2:] or 'painel' in sys.argv[2:])
