"""(PROMPT 3, rodada 3, 2026-12-22) MEDE o telão com o MAPA NOVO pedindo as prévias ("imagem em toda etapa = até 25 prévias ao vivo").
Uma cena (padrão 37 caixas: 6 faixas de fonte + 4 efeitos, mix, 5 efeitos gerais, saída) num motor oculto (cópia, porta própria, --screen,
NUNCA a webcam), e o fps/ms de trabalho do motor (state.output, pelo /events) ALTERNANDO 3x: 5 s sem prévia, 5 s com N prévias pedidas
como o mapa pede (/frame?which=fx&fmt=rgba&w=180, cada uma a cada 125 ms).
Uso: .venv/bin/python tests/medir_previas.py [N=25]   (~60 s; fx = um pedido por caixa (o canvas de hoje), atlas = o do mapa novo; não entra no tudo.sh: é medida, não teste)
Tamanho da cena: FAIXAS=6 EFEITOS=4 (por faixa) GERAIS=5 DESLIGADOS=0 (efeitos desligados por faixa, os primeiros) FX="Matiz Paleta" (os átomos).
Numa GPU integrada (i5-1334U) 30 átomos em 720p já não dão 60 fps SEM prévia: meça as prévias numa cena que o motor segura."""
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escurece_motor as M   # noqa: E402
import video_motor as V      # noqa: E402

PORT = 8794
V.PORT, V.URL = PORT, f'http://127.0.0.1:{PORT}'
FX = os.environ.get('FX', 'Paleta Desfocar Contornar Onda Lente Matiz Espelhar Saturar Vinheta Grao Neon Polar').split()


def cena():
    """-> (overlays, bindings, chaves das 37 caixas na ordem do mapa)"""
    ov, bd, ks, fins = [], {}, [], []
    nf, na, ng, off = (int(os.environ.get(k, d)) for k, d in (('FAIXAS', 6), ('EFEITOS', 4), ('GERAIS', 5), ('DESLIGADOS', 0)))
    for f in range(nf):
        sid = f's{f}'
        ov.append({'file': f'default/p{f}.png', 'opacity': 1.0, 'id': sid})
        ks.append(f'default/p{f}.png')
        ant = sid
        for j in range(na):
            rid = f'a{f}{j}'
            ov.append({'file': '@' + ant, 'opacity': 1.0, 'id': rid})
            bd['@' + ant] = {'shaders': [{'file': f'presets/atomos/{FX[(f * 4 + j) % len(FX)]}.frag', 'opacity': 1.0, 'in': 'chain', 'id': 'x' + rid, 'fx': {},
                                          **({'off': 1} if j < off else {})}], 'fx': {}}
            ks.append('@' + ant)
            ant = rid
        fins.append(ant)
    ov.append({'kind': 'mix', 'id': 'm1', 'layers': [{'from': '@' + x, 'opacity': 0.5} for x in fins]})
    ks.append('+m1')
    ant = 'm1'
    for j in range(ng):
        rid = f'g{j}'
        ov.append({'file': '@' + ant, 'opacity': 1.0, 'id': rid})
        bd['@' + ant] = {'shaders': [{'file': f'presets/atomos/{FX[(j * 5 + 3) % len(FX)]}.frag', 'opacity': 1.0, 'in': 'chain', 'id': 'x' + rid, 'fx': {}}], 'fx': {}}
        ks.append('@' + ant)
        ant = rid
    ov.insert(0, {'kind': 'out', 'id': 'o1', 'n': 1, 'layers': [{'from': '@' + ant}]})
    ks.append('+o1')
    return ov, bd, ks


def main(n=25):
    tmp = M.make_copy()
    for f in range(int(os.environ.get('FAIXAS', 6))):   # as imagens diferentes (cor + listras: os efeitos têm o que mexer)
        im = np.zeros((360, 640, 3), np.uint8)
        im[:] = ((f * 40) % 255, 255 - f * 30, 80 + f * 25)
        im[::24] = 255
        cv2.imwrite(os.path.join(tmp, 'media', 'default', f'p{f}.png'), im)
    home = os.path.join(tmp, 'home')
    os.makedirs(home)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PRISMA_NO_BROWSER='1')
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))
    log = open(os.path.join(tmp, 'native.log'), 'w')
    prof = ['-m', 'cProfile', '-o', os.environ['PROF']] if os.environ.get('PROF') else []   # PROF=<arquivo>: o perfil do laco (cProfile)
    proc = subprocess.Popen([M.PY, *prof, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)

    def post(path, obj):
        urllib.request.urlopen(urllib.request.Request(V.URL + path, data=json.dumps(obj).encode(), method='POST'), timeout=5).read()

    def saida(secs):
        """[(fps, ms)] do state.output, um por pacote do /events"""
        out, t0 = [], time.time()
        with urllib.request.urlopen(V.URL + '/events', timeout=5) as r:
            for raw in r:
                ln = raw.decode('utf-8', 'replace').strip()
                if ln.startswith('data:'):
                    o = json.loads(ln[5:]).get('output') or {}
                    if o.get('fps'):
                        out.append((o['fps'], o.get('ms') or 0))
                if time.time() - t0 > secs:
                    break
        return out

    para = threading.Event()

    pegou = []

    def pede(keys, modo):   # = o mapa: fx = cada caixa pede a sua a cada 125 ms (o de antes); atlas = UM pedido com todas, a cada 125 ms
        urls = [V.URL + '/frame?which=fx&fmt=rgba&w=180&src=' + urllib.parse.quote(k) for k in keys] if modo == 'fx' else \
            [V.URL + '/frame?which=atlas&fmt=rgba&src=' + urllib.parse.quote('|'.join(keys))]

        def um(u):
            while not para.is_set():
                t = time.time()
                try:
                    with urllib.request.urlopen(u, timeout=3) as r:
                        if r.status == 200 and r.read():
                            pegou.append(modo)
                except OSError:
                    pass
                time.sleep(max(0.0, 0.125 - (time.time() - t)))
        ts = [threading.Thread(target=um, args=(u,), daemon=True) for u in urls]
        for t in ts:
            t.start()
        return ts

    def resumo(xs):
        if not xs:
            return {'fps': None, 'ms': None}
        f = sorted(x[0] for x in xs)
        m = sorted(x[1] for x in xs)
        return {'fps_med': f[len(f) // 2], 'fps_min': f[0], 'ms_med': m[len(m) // 2], 'ms_max': m[-1]}

    res = {}
    try:
        t0 = time.time()
        while time.time() - t0 < 40 and not V.up() and proc.poll() is None:
            time.sleep(0.3)
        if not V.up():
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        ov, bd, ks = cena()
        post('/bindings', {'bindings': bd, 'save': True})
        post('/overlays', {'overlays': ov, 'save': True})
        time.sleep(3.0)
        res['caixas'], res['previas'] = len(ks), min(n, len(ks))
        # ALTERNADO no mesmo motor (sem, fx, sem, atlas, ... 2x): a máquina esquentando / a CPU mudando de frequência pesa igual em todos
        med = {'sem': [], 'fx': [], 'atlas': []}   # por TRECHO: a mediana de cada trecho de 4 s (um soluço da máquina estraga 1 trecho, não a conta)
        mid = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
        for r in range(int(os.environ.get('RODADAS', 4))):
            for modo in (('fx', 'atlas') if r % 2 == 0 else ('atlas', 'fx')):
                med['sem'].append(saida(4)[2:])
                para.clear()
                ts = pede(ks[:n], modo)
                time.sleep(0.8)
                med[modo].append(saida(4)[2:])
                para.set()
                for t in ts:
                    t.join(2)
                time.sleep(0.8)
        for k, ws in med.items():
            fs, ms = [mid([x[0] for x in w]) for w in ws if w], [mid([x[1] for x in w]) for w in ws if w]
            res[k] = {'fps': mid(fs), 'ms': mid(ms), 'trechos_fps': fs}
        res['quadros_atlas'] = pegou.count('atlas')   # quantos atlas chegaram (0 = o atlas nao funciona)
        bad = [ln.strip() for ln in open(os.path.join(tmp, 'native.log'), encoding='utf-8', errors='replace') if 'Traceback' in ln]
        res['erros'] = bad[:2]
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            os.killpg(proc.pid, signal.SIGKILL)
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps(res, ensure_ascii=False))
    return res


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 25)
