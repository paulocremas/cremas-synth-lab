"""(2026-12-18, "acabou de desconfigurar uma cena sozinha") O QUE ESTA' NA MESA FUNCIONA, NO MOTOR DE VERDADE.

Cena antiga com a lista de disponiveis ('pool') de OUTRA cena: o efeito e a fonte da mesa que nao estavam na lista sumiam da saida, calados,
com o modulo e os cabos no lugar. Numa copia do native (modelo: tests/reabrir_motor.py: porta propria, janela oculta, --screen, NUNCA a webcam):
imagem clara + Inverter = saida escura; ao abrir, e indo e voltando de cena; e a lista sai da cena quando ela e' gravada.
Roda: .venv/bin/python tests/mesa_vale_motor.py      (~15 s; entra no tests/tudo.sh --lento)"""
import ast
import json
import os
import shutil
import signal
import sys
import time
import urllib.request

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escurece_motor as M   # noqa: E402
import reabrir_motor as R    # noqa: E402

R.PORT = 8790
M.URL = f'http://127.0.0.1:{R.PORT}'
INV = 'presets/atomos/Inverter.frag'


def brilho():
    """o brilho medio (0..255) da saida, depois de assentar"""
    v, t0 = None, time.time()
    while time.time() - t0 < 2.0:
        with urllib.request.urlopen(M.URL + '/frame?which=out', timeout=3) as r:
            b = r.read()
        v = float(np.frombuffer(b, np.uint8).mean()) if b else v
        time.sleep(0.1)
    return v


def cena(nome, efeito, pool=None):
    sc = {'name': nome, 'key': '', 'transition': 'none', 'selected': M.IMG,
          'sources': [{'kind': 'out', 'id': 'o1', 'n': 1, 'layers': [{'from': '@f1'}]}, {'file': M.IMG, 'opacity': 1.0, 'id': 'f1'}],
          'bindings': {M.IMG: {'shaders': [{'file': INV, 'opacity': 1.0, 'in': 'chain', 'id': 'i1', 'fx': {'forca': 1.0}}] if efeito else [], 'fx': {}}}}
    return dict(sc, pool=pool) if pool else sc


def main():
    fails = []

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + msg, flush=True)
        if not ok:
            fails.append(msg)

    def vai(nome):
        urllib.request.urlopen(urllib.request.Request(M.URL + '/scene', data=json.dumps({'name': nome}).encode(), method='POST'), timeout=5).read()

    tmp, p = M.make_copy(), None
    try:
        cs = [cena('velha', True, {'sources': ['default/outra.png'], 'shaders': ['presets/atomos/Matiz.frag']}), cena('clara', False)]
        tp = os.path.join(tmp, 'src', 'tuning.py')
        src = open(tp, encoding='utf-8').read().split('\n')
        new = {'SCENES': cs, 'SCENE': 'velha', 'OVERLAYS': cs[0]['sources'], 'BINDINGS': cs[0]['bindings']}
        sp = {n.targets[0].id: n for n in ast.parse('\n'.join(src)).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in new}
        for k, n in sorted(sp.items(), key=lambda kv: -kv[1].lineno):
            src[n.lineno - 1:n.end_lineno] = [f'{k} = {json.dumps(new[k])}']
        open(tp, 'w', encoding='utf-8').write('\n'.join(src))
        p, _ = R.abre(tmp)
        v = brilho()
        check(v is not None and 5 < v < 90, f'ao abrir: o efeito fora da lista velha funciona (claro = 235, invertido = 20): {v}')
        vai('clara')
        v = brilho()
        check(v is not None and v > 150, f'a outra cena, sem o efeito, clara: {v}')
        vai('velha')
        v = brilho()
        check(v is not None and 5 < v < 90, f'de volta pra cena antiga: {v}')
        vai('clara')
        time.sleep(1.5)
        sc = next(s for s in R.val(tmp, 'SCENES') if s['name'] == 'velha')
        check('pool' not in sc and len(sc['sources']) == 2 and sc['bindings'][M.IMG]['shaders'][0]['file'] == INV,
              'a lista velha saiu da cena gravada, a mesa ficou inteira')
        bad = [ln for ln in open(os.path.join(tmp, 'native.log'), encoding='utf-8', errors='replace') if 'invariantes ->' in ln or 'Traceback' in ln]
        check(not bad, f'sem erro no log do motor: {bad[:2]}')
    finally:
        if p:
            try:
                R.fecha(p)
            except Exception:  # noqa: BLE001 — o teste nunca deixa o motor aberto
                os.killpg(p.pid, signal.SIGKILL)
        shutil.rmtree(tmp, ignore_errors=True)
    print('mesa_vale_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
