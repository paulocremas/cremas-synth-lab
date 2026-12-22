"""(2026-12-21, pedido: "pre-selecao: editar a PROXIMA sem tocar no telao") O PRE NO MOTOR DE VERDADE.

Numa copia do native (modelo: tests/lista_motor.py) duas cenas DUPLICADAS (os mesmos ids de modulo: o pior caso, tudo que o motor guarda por
id podia vazar de uma pra outra), paradas. Com A no ar e B sendo editada pelo PRE (cabecalho X-Prisma-Cena): knobs, opacidade, imagem da
cena, botao e pad — a SAIDA nao muda um byte, a previa da PROXIMA muda; o GO leva B ja' editada; A volta igual.
Roda: .venv/bin/python tests/pre_motor.py      (~20 s; entra no tests/tudo.sh --lento)"""
import json
import os
import runpy
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escurece_motor as M   # noqa: E402

PORT = 8786
M.PORT, M.URL = PORT, f'http://127.0.0.1:{PORT}'
URL = M.URL
INV = 'presets/atomos/Inverter.frag'
ANDA = 'presets/atomos/Multiplicar.frag'
BA = {'b': [], 'modo': 'botao', 'id': 'ba', 'btn': {'g': 1, 'q': 1, 'a': 0, 'd': 0, 's': 1, 'r': 0}}


def binds(rapidez=0.0):
    """o Inverter liga pelo botao `ba`; o atomo que ANDA parado (o caminho somado e' guardado pelo id do no')"""
    return {M.IMG: {'shaders': [{'file': ANDA, 'opacity': 1.0, 'in': 'chain', 'id': 'and1', 'fx': {'velocidade': rapidez}},
                                {'file': INV, 'opacity': 1.0, 'in': 'chain', 'id': 'inv1', 'mod': {'opacity': dict(BA, lo=0.0, hi=1.0)}}], 'fx': {}},
            '~ctl': {'shaders': [{'file': 'ctl', 'opacity': 1, 'id': 'ba', 'mod': {'sinal': BA}}], 'fx': {}}}


def mesa(op=1.0):
    return [{'kind': 'out', 'id': 'o1', 'n': 1, 'layers': [{'from': '@v1', 'opacity': op}]}, {'file': M.IMG, 'opacity': 1.0, 'id': 'v1', 'n': 2}]


def cena(name, strobe=False, off=False):
    return {'name': name, 'key': '', 'transition': 'none', 'selected': M.IMG, 'sources': mesa(), 'overlays': mesa(), 'bindings': binds()}


def up():
    try:
        urllib.request.urlopen(URL + '/vocab', timeout=1).read()
        return True
    except OSError:
        return False


def pre(path, obj, cena_='C'):
    req = urllib.request.Request(URL + path, data=json.dumps(obj).encode(), method='POST', headers={'X-Prisma-Cena': cena_})
    return json.loads(urllib.request.urlopen(req, timeout=5).read() or b'{}')


def quadro(which, src=''):
    for _ in range(40):
        b = M.get(f'/frame?which={which}&fmt=rgba&src={src}')
        if b:
            return b
        time.sleep(0.03)
    return b''


def luma(b):
    return round(float(np.frombuffer(b, np.uint8).reshape(-1, 4)[:, :3].mean()) / 255, 3) if b else None


def main():
    fails = []

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + msg, flush=True)
        if not ok:
            fails.append(msg)

    M.scene = cena
    tmp = M.make_copy()
    g = np.tile(np.linspace(120, 250, 320, dtype=np.uint8), (180, 1))   # um degrade' com listras: andar 1 pixel ja' muda a imagem
    g[:, ::16] = 60
    cv2.imwrite(os.path.join(tmp, 'media', M.IMG), cv2.merge([g, g, g]))
    home = os.path.join(tmp, 'home')
    os.makedirs(home)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PRISMA_NO_BROWSER='1', PRISMA_CHECK='1')
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))
    log = open(os.path.join(tmp, 'native.log'), 'w')
    proc = subprocess.Popen([M.PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    fim = threading.Event()
    ar, errado = [], []        # quadros da SAIDA enquanto edita | os que diferem do 1o

    def espia():               # a aba no PRE: pede a previa da PROXIMA, a miniatura do no' dela e a saida, sem parar
        while not fim.is_set():
            try:
                M.get('/frame?which=cue&fmt=rgba&src=pre')
                M.get('/frame?which=fx&fmt=rgba&src=pre~' + M.IMG)
                b = M.get('/frame?which=out&fmt=rgba')
            except OSError:
                break
            if b:
                ar.append(1)
                if ref[0] and b != ref[0]:
                    errado.append(luma(b))
            time.sleep(0.03)
    ref = [b'']
    try:
        t0 = time.time()
        while time.time() - t0 < 40 and not up() and proc.poll() is None:
            time.sleep(0.3)
        if not up():
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        quadro('out')
        t1 = time.time()   # espera ASSENTAR (12-22: no PC de mesa a saida ainda subia aos 1,5 s fixos de antes: luma 0 -> 0,33 -> 0,69)
        a1, a2 = b'', quadro('out')
        while time.time() - t1 < 15 and (not a2 or a1 != a2 or luma(a2) < 0.05):   # (preto parado = a imagem ainda nao chegou)
            a1 = a2
            time.sleep(0.4)
            a2 = quadro('out')
        check(a1 and a1 == a2,f'a cena no ar esta\' parada (dois quadros iguais, luma {luma(a1)})')
        M.post('/cue', {'name': 'C'})
        M.post('/pre', {'on': 1})
        th = threading.Thread(target=espia, daemon=True)
        th.start()
        time.sleep(1.0)
        ref[0] = a1
        p0 = quadro('cue', 'pre')
        check(p0 and abs(luma(p0) - luma(a1)) < 0.02, f'a previa da PROXIMA (duplicada) nasce igual a do ar: {luma(p0)} x {luma(a1)}')
        # EDITA B: cada mudanca aparece na previa
        pre('/btn', {'id': 'ba', 'on': 1})
        time.sleep(0.6)
        p1, d = quadro('cue', 'pre'), M.sse()
        check(luma(p1) < luma(p0) - 0.15, f'botao apertado no PRE: inverte SO\' a previa ({luma(p0)} -> {luma(p1)})')
        check((d.get('pre_mv') or {}).get('ba') == 1.0 and not (d.get('mv') or {}).get('ba'), f'o sinal do botao: {(d.get("pre_mv") or {}).get("ba")} na PROXIMA, {(d.get("mv") or {}).get("ba")} no ar')
        pre('/btn', {'id': 'ba', 'on': 0})
        pre('/grid', {'op': 'ev', 'name': 'pad:1'})
        pre('/bindings', {'bindings': binds(rapidez=1.0), 'save': False})   # (gesto ao vivo)
        time.sleep(0.5)
        p2 = quadro('cue', 'pre')
        time.sleep(0.3)
        check(p2 != quadro('cue', 'pre'), 'o atomo que anda, ligado so\' na PROXIMA, anda na previa')
        for op in (0.9, 0.7, 0.5, 0.4):
            pre('/overlays', {'overlays': mesa(op), 'save': op == 0.4})
            time.sleep(0.05)
        pre('/bindings', {'bindings': binds(), 'save': True})
        time.sleep(0.6)
        p3, f3 = quadro('cue', 'pre'), M.get('/frame?which=fx&fmt=rgba&src=pre~' + M.IMG)
        check(abs(luma(p3) - luma(p0) * 0.4) < 0.05, f'fader da PROXIMA a 40%: {luma(p0)} -> {luma(p3)}')
        check(f3 and luma(f3) > luma(p3) + 0.1, f'a miniatura do modulo dela (antes do fader): {luma(f3)}')
        try:
            pre('/vid', {'id': 'v1', 'play': 0})
            check(False, 'rota que mexe em TODAS as cenas recusada no PRE')
        except urllib.error.HTTPError as e:
            check(e.code == 400, 'rota que mexe em TODAS as cenas recusada no PRE')
        n = len(ar)
        check(n > 40 and not errado, f'enquanto isso a SAIDA nao mudou um byte: {n} quadros, {len(errado)} diferentes {errado[:3]}')
        ref[0] = b''
        # GO: entra ja' editada
        M.post('/cue', {'take': 1})
        time.sleep(1.2)
        g1 = quadro('out')
        check(abs(luma(g1) - luma(p3)) < 0.03, f'GO: entra com o valor editado ({luma(g1)}; a previa dizia {luma(p3)})')
        try:
            pre('/overlays', {'overlays': mesa(0.1), 'save': True}, 'nao existe')
            check(False, 'cena que nao existe: recusada')
        except urllib.error.HTTPError as e:
            check(e.code in (400, 409), f'cena que nao existe: recusada ({e.code})')
        M.post('/scene', {'name': 'estrobo'})
        time.sleep(1.2)
        a2 = quadro('out')
        check(a2 == a1, f'a que estava no ar volta igual, byte a byte ({luma(a2)})')
        time.sleep(1.0)
        sc = {s['name']: s for s in runpy.run_path(os.path.join(tmp, 'src', 'tuning.py'))['SCENES']}
        op = {k: next(o for o in s['sources'] if o.get('id') == 'o1')['layers'][0].get('opacity', 1.0) for k, s in sc.items()}
        check(op == {'estrobo': 1.0, 'C': 0.4}, f'no disco, cada uma com a sua: {op}')
        bad = [ln for ln in open(os.path.join(tmp, 'native.log'), encoding='utf-8', errors='replace')
               if any(w in ln for w in ('invariantes ->', 'Traceback', 'travas', 'previa da proxima', 'quadro largado'))]
        check(not bad, f'sem erro/invariante no log do motor: {bad[:2]}')
    finally:
        fim.set()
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
    print('pre_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
