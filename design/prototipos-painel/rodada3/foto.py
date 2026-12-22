"""Fotos e conferência das telas, com UM Chrome só (o cliente CDP dos testes): python foto.py [filtro…]
Grava fotos/<f>-<e>.webp (1280×720 a 1,5×) e fotos/<f>-<e>-1080.webp (1920×1080) e roda o conferidor da página (telas.js: texto cortado, encavalado,
etiqueta fora da caixa, fio sobre texto ou por dentro de caixa) em 1280×720 E em 1920×1080. Termina com erro se sobrar alguma acusação."""
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

import cv2
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
FIL = sys.argv[1:]
sys.argv = sys.argv[:1]   # o dash_gestos lê o argv ao ser importado
sys.path.insert(0, os.path.join(AQUI, '..', '..', '..', 'tests'))
from dash_gestos import CDP  # noqa: E402

PORTA = 9477   # longe da 9333 dos gestos: outra sessão pode estar testando
TELAS = [f'{f}-{e}' for f in '123' for e in ('normal', 'lente', 'trilho', 'adsr', 'grande')] + ['adsr-normal']


def main():
    ruim = 0
    os.makedirs(os.path.join(AQUI, 'fotos'), exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='prisma-foto-', ignore_cleanup_errors=True) as d:
        p = subprocess.Popen(['google-chrome', '--headless=new', '--no-first-run', '--hide-scrollbars', f'--user-data-dir={d}',
                              f'--remote-debugging-port={PORTA}', 'about:blank'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    ab = json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORTA}/json'))
                    break
                except OSError:
                    time.sleep(.2)
            c = CDP(next(x['webSocketDebuggerUrl'] for x in ab if x['type'] == 'page'))
            for t in TELAS:
                if FIL and not any(x in t for x in FIL):
                    continue
                f, e = t.split('-')
                for w, h, dpr in ((1920, 1080, 1), (1280, 720, 1.5)):
                    c.send('Emulation.setDeviceMetricsOverride', width=w, height=h, deviceScaleFactor=dpr, mobile=False)
                    c.send('Page.navigate', url=f'file://{AQUI}/telas.html?f={f}&e={e}&conf=1&v={time.time()}')
                    r = None
                    for _ in range(50):
                        time.sleep(.1)
                        try:
                            r = c.js("await Promise.all([...document.images].map(i=>i.decode().catch(()=>0)));return document.getElementById('conf')?.textContent")
                        except RuntimeError:
                            continue
                        if r:
                            break
                    r = r or 'ERRO: a tela não montou'
                    ruim += not r.startswith('ok')
                    print(f'{t} {w}: {r}')
                    b = base64.b64decode(c.send('Page.captureScreenshot', format='png')['data'])
                    cv2.imwrite(os.path.join(AQUI, 'fotos', t + ('-1080' if w == 1920 else '') + '.webp'),
                                cv2.imdecode(np.frombuffer(b, np.uint8), 1), [cv2.IMWRITE_WEBP_QUALITY, 90])
        finally:
            p.terminate()
            p.wait(10)
    return ruim


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
