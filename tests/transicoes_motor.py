"""(2026-12-17, etapa 7) AS TRANSICOES NO MOTOR DE VERDADE: uma troca de cena com cada transitions/*.glsl, numa copia do native (modelo:
tests/escurece_motor.py: porta propria, janela oculta, --screen, NUNCA a webcam). A passagem aparece na saida (quadros que nao sao nem uma cena nem a
outra), dura o tempo do arquivo, termina na cena nova, e o log nao tem erro. Cada uma sozinha, pixel a pixel: tests/transicoes.py.
Roda: .venv/bin/python tests/transicoes_motor.py      (~45 s; entra no tests/tudo.sh --lento)"""
import glob
import json
import os
import re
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

PORT = 8792
V.PORT, V.URL = PORT, f'http://127.0.0.1:{PORT}'
IA, IB = 'default/ta.png', 'default/tb.png'


def cena(name, strobe=False, off=False):
    img = IB if name == 'C' else IA
    src = [{'kind': 'out', 'id': 'o1', 'n': 1, 'nome': 'saída 1', 'layers': [{'from': '@n2', 'opacity': 1.0}]},
           {'file': img, 'opacity': 1.0, 'id': 'v1', 'n': 2}, {'file': '@v1', 'opacity': 1.0, 'id': 'n1', 'n': 3}, {'file': '@n1', 'opacity': 1.0, 'id': 'n2', 'n': 4}]
    return {'name': name, 'key': '', 'transition': 'none', 'selected': img, 'sources': src, 'overlays': src, 'bindings': {img: {'shaders': [], 'fx': {}},
                '@v1': {'shaders': [{'file': 'presets/atomos/Saturar.frag', 'opacity': 1.0, 'in': 'chain', 'id': 'a1', 'fx': {'saturacao': 0.2 if name == 'C' else 0.9}}], 'fx': {}},
                '@n1': {'shaders': [{'file': 'presets/atomos/Vinheta.frag', 'opacity': 1.0, 'in': 'chain', 'id': 'a2' if name == 'C' else 'a3'}], 'fx': {}}}}


# so' um lado da passagem: a que sai tem que seguir INTEIRA ate' o fim, a que entra tem que NASCER pronta (2026-12-18: "fica tudo preto", "as coisas
# estao erradas e se ajeitam": no' lendo no' ('@id') perdia a textura na cena que saia, e camadas/knobs da nova deslizavam a transicao inteira)
SONDA = '// ms: 1200\n// cat: misturar\n// sonda\nvec4 transition(vec2 uv) { return %s(uv); }\n'


def quadro():
    with urllib.request.urlopen(V.URL + '/frame?which=out', timeout=3) as r:
        b, w, h = r.read(), int(r.headers.get('X-W') or 0), int(r.headers.get('X-H') or 0)
    return (time.time(), np.frombuffer(b, np.uint8).reshape(h, w, 3).astype(float)) if b and w else None


def main():
    fails = []

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + msg, flush=True)
        if not ok:
            fails.append(msg)
    M.scene = cena
    tmp = M.make_copy()
    y, x = np.mgrid[0:360, 0:640]
    a, b = np.zeros((360, 640, 3), np.uint8), np.zeros((360, 640, 3), np.uint8)
    a[..., 0], a[..., 1] = 200, 60 + (x // 40 + y // 40) % 2 * 60
    b[..., 2], b[..., 1] = 220, 40 + x // 8
    cv2.imwrite(os.path.join(tmp, 'media', IA), a)
    cv2.imwrite(os.path.join(tmp, 'media', IB), b)
    for n, fn in (('zz_velha', 'getFromColor'), ('zz_nova', 'getToColor')):
        open(os.path.join(tmp, 'transitions', n + '.glsl'), 'w', encoding='utf-8').write(SONDA % fn)
    home = os.path.join(tmp, 'home')
    os.makedirs(home)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PRISMA_NO_BROWSER='1', PRISMA_CHECK='1')
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))
    log = open(os.path.join(tmp, 'native.log'), 'w')
    proc = subprocess.Popen([M.PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)

    def post(path, obj):
        urllib.request.urlopen(urllib.request.Request(V.URL + path, data=json.dumps(obj).encode(), method='POST'), timeout=5).read()

    def olha(secs):
        out, t0 = [], time.time()
        while time.time() - t0 < secs:
            q = quadro()
            if q:
                out.append(q)
            time.sleep(0.02)
        return out
    try:
        t0 = time.time()
        while time.time() - t0 < 40 and not V.up() and proc.poll() is None:
            time.sleep(0.3)
        if not V.up():
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        time.sleep(1.5)
        post('/tempo', {'quant': '', 'beats': 0})
        qa = olha(0.8)[-1][1]
        post('/scene', {'name': 'C'})
        qb = (olha(0.4), olha(0.6))[1][-1][1]
        dif = lambda p, q: float(np.abs(p - q).mean())
        check(dif(qa, qb) > 25, f'as duas cenas sao diferentes: {dif(qa, qb):.0f}')
        for f in sorted(glob.glob(os.path.join(tmp, 'transitions', '*.glsl'))):
            n = os.path.basename(f)
            ms = int(re.search(r'// ms: (\d+)', open(f, encoding='utf-8').read()).group(1))
            post('/scene-transition', {'name': 'C', 'transition': 'none'})
            post('/scene-transition', {'name': 'estrobo', 'transition': 'none'})
            post('/scene', {'name': 'estrobo'})
            olha(0.5)
            post('/scene-transition', {'name': 'C', 'transition': n})
            antes = olha(0.2)[-1][1]
            post('/scene', {'name': 'C'})
            if n.startswith('zz_'):
                qs = olha(1.0)
                alvo = qa if n.startswith('zz_velha') else qb
                fora = max(min(dif(q, alvo), dif(q, qa)) if t - qs[0][0] < 0.15 else dif(q, alvo) for t, q in qs)
                check(fora < 2, f"{'a cena que SAI segue inteira' if n.startswith('zz_velha') else 'a cena que ENTRA nasce pronta'}: o maior erro foi {fora:.1f}")
                olha(0.6)
                continue
            qs = olha(ms / 1000 + 0.7)
            meio = [t for t, q in qs if dif(q, qa) > 3 and dif(q, qb) > 3]
            dura = (meio[-1] - meio[0]) * 1000 if meio else 0
            check(dif(antes, qa) < 2 and len(meio) >= 4 and 0.45 * ms < dura < 1.25 * ms and dif(qs[-1][1], qb) < 2,
                  f'{n:16} {len(meio):3} quadros no meio, {dura:4.0f} de {ms} ms, acaba na nova ({dif(qs[-1][1], qb):.1f})')
        ruim = [ln for ln in open(os.path.join(tmp, 'native.log'), encoding='utf-8', errors='replace') if 'invariantes ->' in ln or 'Traceback' in ln or 'erro n' in ln]
        check(not ruim, f'sem erro no log do motor: {ruim[:2]}')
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
    print('transicoes_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
