"""(fase 0B, 2026-12-04) A CAIXA-PRETA NO MOTOR DE VERDADE: "as vezes a tela de saida simplesmente escurece".

Sobe o native numa COPIA (pasta temporaria; porta propria PRISMA_PORT; janela oculta PRISMA_HIDDEN; --screen = a fonte
principal e' a tela, NUNCA a webcam: a camera do app aberto nao e' presa) com uma cena de imagem CLARA gerada aqui, e confere
cada suspeito no motor inteiro (GL, leitura async, SSE, /escureceu):
  1. ESTROBO a 8/s na opacidade + anti-estrobo: a protecao age (why 'flash'), a saida NAO escurece (media fica) e nada acusa
  2. GO com dip_black (troca normal): escuro curto = nada acusa
  3. BLACKOUT 3 s: acusa o BLACKOUT (master) em 1o
  4. camada desligada 3 s: acusa a camada
  5. teto de brilho 20%: acusa a PROTECAO (teto de brilho)
Roda: .venv/bin/python tests/escurece_motor.py      (~1 min; entra no tests/tudo.sh --lento)"""
import ast
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(ROOT, '.venv', 'bin', 'python')
PY = PY if os.path.exists(PY) else sys.executable
PORT = 8796
URL = f'http://127.0.0.1:{PORT}'
IMG = 'default/claro.png'
STROBE = {'b': ['lfo'], 'modo': 'loop', 'lfo': {'f': 'sq', 'r': 0.25, 'ph': 0}, 'lo': 0.0, 'hi': 1.0, 'id': 'strb'}


def scene(name, strobe=False, off=False):
    layer = {'from': '@v1', 'opacity': 1.0}
    if strobe:
        layer['mod'] = {'opacity': dict(STROBE)}
    if off:
        layer['off'] = 1
    src = [{'kind': 'out', 'id': 'o1', 'n': 1, 'nome': 'saída 1', 'layers': [layer]},
           {'file': IMG, 'opacity': 1.0, 'id': 'v1', 'n': 2}]
    return {'name': name, 'key': '', 'transition': 'dip_black.glsl', 'selected': IMG, 'sources': src, 'overlays': src,
            'bindings': {IMG: {'shaders': [], 'fx': {}}}}


def make_copy():
    tmp = tempfile.mkdtemp(prefix='prisma-escurece-')
    shutil.copytree(os.path.join(ROOT, 'src'), os.path.join(tmp, 'src'), ignore=shutil.ignore_patterns('__pycache__'))
    for d in ('shaders', 'transitions'):
        shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d), ignore=shutil.ignore_patterns('__pycache__'))
    for f in ('dash5.html', 'favicon.png'):
        if os.path.exists(os.path.join(ROOT, f)):
            shutil.copy(os.path.join(ROOT, f), tmp)
    os.makedirs(os.path.join(tmp, 'media', 'default'))
    import cv2
    import numpy as np
    cv2.imwrite(os.path.join(tmp, 'media', IMG), np.full((180, 320, 3), 235, np.uint8))   # quase branco: flash de verdade (WCAG)
    # tuning da copia: as atribuicoes de cena/saida TROCADAS PELO AST (spans exatos — trocar so' a 1a linha de um bloco
    # multilinha deixava o arquivo quebrado e o motor nem subia)
    p = os.path.join(tmp, 'src', 'tuning.py')
    src = open(p, encoding='utf-8').read()
    lines = src.split('\n')
    sc = [scene('estrobo', strobe=True), scene('C')]
    new = {'SCENES': sc, 'SCENE': 'estrobo', 'OVERLAYS': sc[0]['overlays'], 'BINDINGS': sc[0]['bindings'], 'MEDIA': [],
           'OUTPUT_GRADE': {'on': 1}, 'LIMITS': {'on': 1, 'flash': 1, 'forca': 0.8, 'limiar': 3, 'bright': 1.0},
           'VCAM': None, 'SCENE_QUANT': '', 'MEDIA_SET': 'default',
           'SCREENS': []}   # o palco INTEIRO: com as telas do repo a imagem ocupa 44% da largura e as medias daqui caem junto
    spans = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id in new:
            spans[n.targets[0].id] = (n.lineno - 1, n.end_lineno)
    for k, (a, b) in sorted(spans.items(), key=lambda kv: -kv[1][0]):
        lines[a:b] = [f'{k} = {json.dumps(new[k], ensure_ascii=False) if new[k] is not None else "None"}']
    for k in new:
        if k not in spans:
            lines.append(f'{k} = {json.dumps(new[k], ensure_ascii=False) if new[k] is not None else "None"}')
    open(p, 'w', encoding='utf-8').write('\n'.join(lines))
    compile(open(p, encoding='utf-8').read(), p, 'exec')   # a copia tem que importar
    return tmp


def get(path, timeout=3):
    return urllib.request.urlopen(URL + path, timeout=timeout).read()


def post(path, obj):
    req = urllib.request.Request(URL + path, data=json.dumps(obj).encode(), method='POST')
    return urllib.request.urlopen(req, timeout=3).read()


def sse():
    """o 1o pacote do SSE (/events) como dict"""
    with urllib.request.urlopen(URL + '/events', timeout=5) as r:
        for raw in r:
            ln = raw.decode('utf-8', 'replace').strip()
            if ln.startswith('data:'):
                return json.loads(ln[5:])
    return {}


def retratos():
    return json.loads(get('/escureceu'))['retratos']


def out_luma():
    """luminancia media (0..1, sRGB) da previa da SAIDA"""
    for _ in range(20):   # o motor so' le a tela enquanto alguem pede: o 1o pedido depois de um tempo vem vazio, e o de verdade em seguida
        b = get('/frame?which=out&w=64&fmt=rgba')
        if b:
            break
        time.sleep(0.05)
    if not b or len(b) % 4:
        return None
    px = [b[i:i + 3] for i in range(0, len(b), 4)]
    return sum(sum(p) for p in px) / (3 * 255.0 * len(px))


def main():
    with socket.socket() as s_:
        if s_.connect_ex(('127.0.0.1', PORT)) == 0:
            sys.exit(f'porta {PORT} ocupada (outro teste do motor rodando?)')
    tmp = make_copy()
    log = open(os.path.join(tmp, 'native.log'), 'w')
    env = dict(os.environ, PRISMA_HIDDEN='1', PRISMA_NO_BROWSER='1', PRISMA_PORT=str(PORT), PRISMA_CHECK='1')   # (fase 3) + invariantes
    proc = subprocess.Popen([PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT,
                            start_new_session=True)
    fails = []

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + msg)
        if not ok:
            fails.append(msg)

    try:
        t0 = time.time()
        while time.time() - t0 < 60:   # sobe: o servidor responde e a saida tem quadro
            if proc.poll() is not None:
                break
            try:
                if out_luma() is not None:
                    break
            except OSError:
                pass
            time.sleep(0.5)
        if proc.poll() is not None or out_luma() is None:
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        time.sleep(5)

        # 1. estrobo + anti-estrobo
        lim = sse().get('limit') or {}
        vs = []
        for _ in range(25):
            v = out_luma()
            if v is not None:
                vs.append(v)
            time.sleep(0.06)
        check(lim.get('why') == 'flash' and lim.get('g') == 1, f'estrobo 8/s: o anti-estrobo age SEM baixar o master ({lim})')
        check(vs and max(vs) - min(vs) < 0.4 and sum(vs) / len(vs) > 0.2,
              f'estrobo: a saida vira pulso lento e NAO escurece (min {min(vs):.2f}, max {max(vs):.2f}, media {sum(vs) / len(vs):.2f})')
        check(not retratos(), f'estrobo: nada acusa ({[r["resumo"] for r in retratos()]})')

        def resumos(n0):
            return [r['resumo'] for r in retratos()[n0:]]

        # 2. GO com dip_black
        n0 = len(retratos())
        post('/scene', {'name': 'C'})
        time.sleep(5)
        check(not resumos(n0), f'GO com dip_black (troca normal): nada acusa ({resumos(n0)})')
        check((out_luma() or 0) > 0.6, f'cena C clara no ar ({out_luma()})')

        def espera_retrato(secs=4.5):
            """o PRIMEIRO retrato NOVO (contando do comeco do passo)"""
            n0_, t_ = len(retratos()), time.time()
            while time.time() - t_ < secs:
                rs = retratos()
                if len(rs) > n0_:
                    return rs[n0_]
                time.sleep(0.2)
            return None

        # 3. BLACKOUT
        post('/output-grade', {'grade': {'on': 1, 'master': 0}, 'save': False})
        r = espera_retrato()
        check(bool(r) and r['culpados'][0]['id'] == 'master' and 'BLACKOUT' in r['resumo'], f'BLACKOUT: acusa o BLACKOUT em 1o ({r and r["resumo"]})')
        post('/output-grade', {'grade': {'on': 1}, 'save': False})
        time.sleep(3.5)

        # 4. camada desligada
        post('/overlays', {'overlays': scene('C', off=True)['overlays'], 'save': False})
        r = espera_retrato()
        check(bool(r) and r['culpados'][0]['id'].startswith('camada:'), f'camada desligada: acusa a camada ({r and r["resumo"]})')
        post('/overlays', {'overlays': scene('C')['overlays'], 'save': False})
        time.sleep(3.5)

        # 5. teto de brilho
        post('/limits', {'bright': 0.2})
        r = espera_retrato()
        check(bool(r) and r['culpados'][0]['id'] == 'protecao' and 'teto de brilho' in r['resumo'], f'teto de brilho 20%: acusa a PROTEÇÃO ({r and r["resumo"]})')
        post('/limits', {'bright': 1.0})

        err = [ln for ln in open(os.path.join(tmp, 'native.log')).read().splitlines()
               if 'Traceback' in ln or 'invariantes ->' in ln or 'caixa-preta ->' in ln or 'protecao da saida ->' in ln]
        check(not err, f'sem erro no log do motor ({err[:3]})')
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(8)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        log.close()
        time.sleep(1)
        left = subprocess.run(['pgrep', '-f', tmp], capture_output=True, text=True).stdout.split()
        if left:
            fails.append(f'processo da copia ficou vivo: {left}')
            print('FALHA processo da copia ficou vivo:', left)
        shutil.rmtree(tmp, ignore_errors=True)
    print('escurece_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
