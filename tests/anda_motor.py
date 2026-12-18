"""(2026-12-17, pedido: "knob de movimento faz elas se moverem infinitamente pra um angulo que muda com knob, knob de velocidade muda a velocidade")
O MULTIPLICAR NO MOTOR DE VERDADE (// anda: o motor soma o caminho, dash_data.anda_passo).

Um quadrado branco no preto, 1 copia so', numa copia do native (modelo: tests/video_motor.py: porta propria, janela oculta, --screen, NUNCA a
webcam). Mede onde o quadrado esta' na saida: ele anda pra direita na velocidade certa, da' a volta, muda de rumo SEM SALTO quando o angulo muda,
e para onde esta' quando a velocidade vai a zero.
Roda: .venv/bin/python tests/anda_motor.py      (~25 s; entra no tests/tudo.sh --lento)"""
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

PORT = 8793
V.PORT, V.URL = PORT, f'http://127.0.0.1:{PORT}'
IMG = 'default/ponto.png'


def quadro():
    """a previa da saida em cinza (rgb24 cru; tamanho no cabecalho) | None (o motor so' le a tela enquanto alguem pede)"""
    with urllib.request.urlopen(V.URL + '/frame?which=out', timeout=3) as r:
        b, w, h = r.read(), int(r.headers.get('X-W') or 0), int(r.headers.get('X-H') or 0)
    return np.frombuffer(b, np.uint8).reshape(h, w, 3).astype(float).mean(2) if b and w else None


def onde():
    """(t, x, y) do quadrado na saida, em fracao da tela (media circular: ele da' a volta) | None"""
    im = quadro()
    if im is None:
        return None
    im[im < 90] = 0
    if im.sum() == 0:
        return None
    c = lambda v: (np.angle((v * np.exp(2j * np.pi * (np.arange(len(v)) + 0.5) / len(v))).sum()) / (2 * np.pi)) % 1.0
    return time.time(), c(im.sum(0)), c(im.sum(1))


def mede(secs):
    out, t0 = [], time.time()
    while time.time() - t0 < secs:
        p = onde()
        if p and (not out or p[1:] != out[-1][1:]):
            out.append(p)
        time.sleep(0.03)
    return out


def passo(a, b):
    return (b - a + 0.5) % 1.0 - 0.5


def vel(ps):
    """(vx, vy) em telas/s: o caminho desenrolado"""
    d = ps[-1][0] - ps[0][0]
    return tuple(sum(passo(a[i], b[i]) for a, b in zip(ps, ps[1:])) / d for i in (1, 2))


def main():
    fails = []

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + msg, flush=True)
        if not ok:
            fails.append(msg)

    tmp = M.make_copy()
    im = np.zeros((360, 640, 3), np.uint8)
    im[160:200, 300:340] = 255
    cv2.imwrite(os.path.join(tmp, 'media', IMG), im)
    home = os.path.join(tmp, 'home')
    os.makedirs(home)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PRISMA_NO_BROWSER='1', PRISMA_CHECK='1')
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))
    log = open(os.path.join(tmp, 'native.log'), 'w')
    proc = subprocess.Popen([M.PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)

    def post(path, obj):
        urllib.request.urlopen(urllib.request.Request(V.URL + path, data=json.dumps(obj).encode(), method='POST'), timeout=5).read()

    def mesa(atomo='Multiplicar', **fx):
        post('/bindings', {'bindings': {IMG: {'shaders': [{'file': f'presets/atomos/{atomo}.frag', 'opacity': 1.0, 'in': 'chain', 'id': 'mu1', 'fx': fx}], 'fx': {}}}, 'save': True})
    try:
        t0 = time.time()
        while time.time() - t0 < 40 and not V.up() and proc.poll() is None:
            time.sleep(0.3)
        if not V.up():
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        time.sleep(1.5)
        post('/overlays', {'overlays': [{'kind': 'out', 'id': 'o1', 'n': 1, 'layers': [{'from': '@p1'}]}, {'file': IMG, 'opacity': 1.0, 'id': 'p1'}], 'save': True})
        mesa(quantos=0.0, angulo=0.0, velocidade=0.0)
        mede(1.0)
        p = mede(0.6)
        check(bool(p) and abs(p[-1][1] - 0.5) < 0.02 and abs(p[-1][2] - 0.5) < 0.02, f'parado = no lugar: {p[-1:]}')
        h_, w_ = quadro().shape
        asp = w_ / h_                                        # com dois monitores o --screen abre 32:9: a conta em largura depende disso
        vx0 = 0.36 / asp
        print(f'      tela {w_}x{h_}', flush=True)
        mesa(quantos=0.0, angulo=0.0, velocidade=0.6)   # 0,36 altura/s
        mede(0.4)
        ps = mede(4.0)
        vx, vy = vel(ps)
        check(abs(vx - vx0) < 0.1 * vx0 and abs(vy) < 0.01, f'anda pra direita: {vx:.3f} telas/s ({vx0:.4f}), y {vy:.3f}')
        antes = mede(0.1)[-1]
        mesa(quantos=0.0, angulo=0.25, velocidade=0.6)
        tr = [antes] + mede(0.7)
        salto = max(max(abs(passo(a[1], b[1])), abs(passo(a[2], b[2]))) - 0.4 * (b[0] - a[0]) for a, b in zip(tr, tr[1:]))
        check(salto < 0.03, f'mudar o angulo nao da\' salto: maior passo fora do ritmo {salto:.3f} da tela')
        vx, vy = vel(mede(2.0))
        check(abs(vy + 0.36) < 0.035 and abs(vx) < 0.01, f'0.25 = pra cima: y {vy:.3f} telas/s (-0.36), x {vx:.3f}')
        mesa(quantos=0.0, angulo=0.25, velocidade=0.0)
        mede(0.6)
        a, b = mede(0.2)[-1], (time.sleep(0.5), mede(0.3))[1][-1]
        check(abs(passo(a[1], b[1])) < 0.004 and abs(passo(a[2], b[2])) < 0.004, 'velocidade 0 = para onde esta\'')
        mesa(quantos=0.2, angulo=0.0, velocidade=0.0)
        mede(0.6)
        mede(0.3)
        g = quadro()
        n = cv2.connectedComponents((g > 100).astype(np.uint8))[0] - 1
        check(9 <= n <= 15, f'quantos 0.2 = 3 x 3 copias: {n} quadrados (os da borda contam dobrado)')
        mesa(quantos=0.2, distancia=0.5, angulo=0.0, velocidade=0.0)
        mede(0.6)
        mede(0.3)
        n2 = cv2.connectedComponents((quadro() > 60).astype(np.uint8))[0] - 1
        check(n2 == n, f'distancia 0.5 = o mesmo numero de copias: {n2} ({n})')
        area = []
        for d in (0.0, 0.5):   # 1 copia so' (pixels de sobra pra medir): ela ocupa 1 - 0.5 x 0.85 = 0.575 da casa
            mesa(quantos=0.0, distancia=d, angulo=0.0, velocidade=0.0)
            mede(0.6)
            mede(0.3)
            area.append(quadro().sum())
        check(abs(area[1] / area[0] - 0.575 ** 2) < 0.06, f'distancia 0.5 encolhe a copia: area {area[1] / area[0]:.2f} (0.33)')
        mesa('Bandeira', forca=1.0, angulo=0.0, velocidade=0.6, sombra=0.0)   # o balanco do Polar/desenrolar com o giro andando: cada ponto anda em CIRCULO
        mede(0.6)
        ps = mede(5.0)                                       # 2 voltas por tela de caminho (em 16:9, 0,405 volta/s)
        z = np.array([(x - 0.5) * asp + 1j * (y - 0.5) for _, x, y in ps])
        raio, ph = np.abs(z), np.unwrap(np.angle(z))
        giro = abs(ph[-1] - ph[0]) / (2 * np.pi) / (ps[-1][0] - ps[0][0])
        check(abs(giro - 2 * vx0) < 0.2 * vx0 and 0.05 < raio.min() and raio.max() < 0.10, f'Bandeira: {giro:.3f} volta/s ({2 * vx0:.3f}), raio {raio.min():.3f} a {raio.max():.3f} da altura (0.075)')
        check(np.abs(np.diff(ph)).max() < 1.0, f'Bandeira nao pula: maior passo {np.abs(np.diff(ph)).max():.2f} rad')
        mesa('Bandeira', forca=1.0, angulo=0.0, velocidade=0.0, sombra=0.0)
        mede(0.6)
        a, b = mede(0.2)[-1], (time.sleep(0.5), mede(0.3))[1][-1]
        check(abs(passo(a[1], b[1])) < 0.004 and abs(passo(a[2], b[2])) < 0.004, 'Bandeira: velocidade 0 = para onde esta\'')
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
    print('anda_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
