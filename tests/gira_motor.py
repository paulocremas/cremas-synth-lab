"""(2026-12-18, pedido: "o girar do polar com algum modulador seja capaz de girar infinito, ao inves de no maximo -100 e 100")
A LIGACAO SEM FIM (mod[knob].gira, so' em knob // volta:) NO MOTOR DE VERDADE.

Um raio branco feito pelo Polar, numa copia do native (modelo: tests/anda_motor.py: porta propria, janela oculta, --screen, NUNCA a webcam).
Mede o angulo do raio na saida: passa de uma volta sem salto e na velocidade da faixa, inverte com de > ate', para onde esta' com a faixa vazia.
Roda: .venv/bin/python tests/gira_motor.py      (~25 s; entra no tests/tudo.sh --lento)"""
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escurece_motor as M   # noqa: E402
import video_motor as V      # noqa: E402

PORT = 8789
V.PORT, V.URL = PORT, f'http://127.0.0.1:{PORT}'
IMG = 'default/coluna.png'


def angulo():
    """(t, volta 0..1) do raio na saida | None"""
    with urllib.request.urlopen(V.URL + '/frame?which=out', timeout=3) as r:
        b, w, h = r.read(), int(r.headers.get('X-W') or 0), int(r.headers.get('X-H') or 0)
    if not b or not w:
        return None
    im = np.frombuffer(b, np.uint8).reshape(h, w, 3).astype(float).mean(2)
    y, x = np.nonzero(im > 110)
    if len(x) < 5:
        return None
    return time.time(), (np.arctan2(y.mean() - (h - 1) / 2, x.mean() - (w - 1) / 2) / (2 * np.pi)) % 1.0


def mede(secs):
    out, t0 = [], time.time()
    while time.time() - t0 < secs:
        p = angulo()
        if p and (not out or p[1] != out[-1][1]):
            out.append(p)
        time.sleep(0.03)
    return out


def passo(a, b):
    return (b - a + 0.5) % 1.0 - 0.5


def voltas(ps):
    """(voltas/s, voltas somadas, o maior passo) — o caminho desenrolado"""
    d = [passo(a[1], b[1]) for a, b in zip(ps, ps[1:])]
    return sum(d) / (ps[-1][0] - ps[0][0]), sum(d), max(map(abs, d))


def main():
    fails = []

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + msg, flush=True)
        if not ok:
            fails.append(msg)

    tmp = M.make_copy()
    im = np.zeros((360, 640, 3), np.uint8)
    im[120:300, 312:328] = 255   # uma coluna: o Polar (enrolar) faz dela um raio
    cv2.imwrite(os.path.join(tmp, 'media', IMG), im)
    home = os.path.join(tmp, 'home')
    os.makedirs(home)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PRISMA_NO_BROWSER='1', PRISMA_CHECK='1')
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))
    log = open(os.path.join(tmp, 'native.log'), 'w')
    proc = subprocess.Popen([M.PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)

    def post(path, obj):
        urllib.request.urlopen(urllib.request.Request(V.URL + path, data=json.dumps(obj).encode(), method='POST'), timeout=5).read()

    def mesa(lo, hi, gira=1):   # passos [1, 1] = um sinal parado em 1: a velocidade e' a faixa
        m = {'b': ['lfo'], 'modo': 'loop', 'lfo': {'f': 'passos', 'r': 4, 'ph': 0, 'st': [1, 1]}, 'lo': lo, 'hi': hi, 'id': 'g1'}
        if gira:
            m['gira'] = 1
        it = {'file': 'presets/atomos/Polar.frag', 'opacity': 1.0, 'in': 'chain', 'id': 'po1', 'fx': {'forca': 1.0, 'sentido': 0.25, 'giro': 0.5}, 'mod': {'giro': m}}
        post('/bindings', {'bindings': {IMG: {'shaders': [it], 'fx': {}}}, 'save': True})
    try:
        t0 = time.time()
        while time.time() - t0 < 40 and not V.up() and proc.poll() is None:
            time.sleep(0.3)
        if not V.up():
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        time.sleep(1.5)
        post('/overlays', {'overlays': [{'kind': 'out', 'id': 'o1', 'n': 1, 'layers': [{'from': '@p1'}]}, {'file': IMG, 'opacity': 1.0, 'id': 'p1'}], 'save': True})
        mesa(0.5, 0.75)
        mede(1.0)
        v, n, mx = voltas(mede(6.0))
        check(abs(abs(v) - 0.25) < 0.02 and abs(n) > 1.3, f'sem fim: {v:.3f} volta/s (0.25), {n:.2f} voltas seguidas')
        check(mx < 0.12, f'sem salto na emenda: maior passo {mx:.3f} de volta')
        mesa(0.75, 0.5)
        mede(0.4)
        v2 = voltas(mede(2.0))[0]
        check(abs(v2 + v) < 0.04, f'de > ate\' = pro outro lado: {v2:.3f}')
        mesa(0.5, 0.5)
        mede(0.5)
        a, b = mede(0.2)[-1], (time.sleep(0.5), mede(0.3))[1][-1]
        check(abs(passo(a[1], b[1])) < 0.004, 'faixa vazia = para onde esta\'')
        mesa(0.5, 0.75, gira=0)
        mede(0.5)
        a, b = mede(0.2)[-1], (time.sleep(0.5), mede(0.3))[1][-1]
        check(abs(passo(a[1], b[1])) < 0.004, 'sem a marca: como antes (o sinal e\' o LUGAR)')
        bad = [ln for ln in open(os.path.join(tmp, 'native.log'), encoding='utf-8', errors='replace') if 'invariantes ->' in ln or 'Traceback' in ln or 'erro no shader' in ln]
        check(not bad, f'sem erro no log do motor: {bad[:2]}')
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
        log.close()
        shutil.rmtree(tmp, ignore_errors=True)
    print('gira_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
