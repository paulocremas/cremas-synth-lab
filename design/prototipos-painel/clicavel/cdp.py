"""Um Chrome só, sem cabeça, numa porta longe da 9333 dos gestos do dash (outra sessão pode estar testando). O cliente CDP é o de
tests/dash_gestos.py. Usado por foto.py e gestos.py."""
import contextlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv
sys.argv = sys.argv[:1]   # o dash_gestos lê o argv ao ser importado
sys.path.insert(0, os.path.join(AQUI, '..', '..', '..', 'tests'))
from dash_gestos import CDP  # noqa: E402
sys.argv = _argv

PORTA = 9478
URL = f'file://{AQUI}/index.html'


@contextlib.contextmanager
def chrome():
    with tempfile.TemporaryDirectory(prefix='prisma-clicavel-', ignore_cleanup_errors=True) as d:
        p = subprocess.Popen(['google-chrome', '--headless=new', '--no-first-run', '--hide-scrollbars', '--allow-file-access-from-files',
                              f'--user-data-dir={d}', f'--remote-debugging-port={PORTA}', 'about:blank'],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    ab = json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORTA}/json'))
                    break
                except OSError:
                    time.sleep(.2)
            yield CDP(next(x['webSocketDebuggerUrl'] for x in ab if x['type'] == 'page'))
        finally:
            p.terminate()
            p.wait(10)


def abre(c, w, h, dpr=1):
    """tela w×h (o Chrome sem cabeça encolhe a janela em 87 px: a métrica vai forçada) e a página do zero"""
    c.send('Emulation.setDeviceMetricsOverride', width=w, height=h, deviceScaleFactor=dpr, mobile=False)
    c.send('Page.navigate', url=f'{URL}?v={time.time()}')
    for _ in range(80):
        time.sleep(.1)
        try:
            if c.js('return !!(window.T && document.querySelector(".mapa"))'):
                break
        except RuntimeError:
            continue
    c.js("await Promise.all([...document.images].map(i => i.decode().catch(() => 0))); return 1")


TECLA = {'ArrowLeft': 37, 'ArrowUp': 38, 'ArrowRight': 39, 'ArrowDown': 40, 'Enter': 13, 'Escape': 27, 'Delete': 46, ' ': 32, '.': 190,
         '-': 189, '=': 187, '+': 187, '[': 219, ']': 221, '?': 191}
CODE = {' ': 'Space', '.': 'Period', '-': 'Minus', '=': 'Equal', '+': 'Equal', '[': 'BracketLeft', ']': 'BracketRight', '?': 'Slash'}


def tecla(c, k, mods=0, tipo=('keyDown', 'keyUp')):
    """mods: 2 = Ctrl, 8 = Shift. Letra e símbolo levam `text` (vira keypress de verdade)."""
    um = len(k) == 1
    code = CODE.get(k, ('Key' + k.upper() if k.isalpha() else 'Digit' + k) if um else k)
    vk = TECLA.get(k, ord(k.upper()) if um else 0)
    for t in tipo:
        extra = {'text': k} if um and t == 'keyDown' and not mods & 2 else {}
        c.send('Input.dispatchKeyEvent', type=t, key=k, code=code, windowsVirtualKeyCode=vk, modifiers=mods, **extra)
