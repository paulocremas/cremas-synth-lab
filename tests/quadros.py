"""QUADROS do motor: o native DE VERDADE (main() + render_mix, com GL) desenhando cenas fixas, comparadas pixel a pixel.

Por que: o src/matriz.py tem renderizador proprio e nao chama o render_mix — a matriz de atomos nao prova o motor. Aqui
cada caminho do motor (fonte crua, fileira de atomos, ramo '@id' com marca, mistura, mascara, saida com rect, telao,
grades) vira uma cena parada; mexeu no native e a imagem mudou = o teste acusa. E' a rede da refatoracao do main().

Como: copia src/ + shaders/ + transitions/ pra uma pasta temporaria (o truque do packaging/launcher.py) com um tuning.py
de teste, sobe o native la' num subprocesso (PRISMA_HIDDEN=1, PRISMA_NO_BROWSER=1, porta LIVRE: a 8765 pode ser o prisma
aberto), monta cada cena pelo HTTP do dash e le /frame?which=cv (o canvas) e which=out (a janela). Fontes = imagens
paradas geradas pelo ffmpeg; nenhuma camera e' aberta. Limiter e auto-nivel desligados; espera o _smooth assentar.

A referencia NAO vai pro git (driver/GPU mudam os pixels): e' gerada na mesma maquina, do commit anterior.

    .venv/bin/python tests/quadros.py                # roda as cenas; compara com a referencia guardada, se houver
    .venv/bin/python tests/quadros.py --grava        # guarda o que saiu como referencia (tests/.quadros/)
    .venv/bin/python tests/quadros.py --contra HEAD~1  # gera a referencia com o codigo daquele commit e compara: 1 comando
    .venv/bin/python tests/quadros.py --anterior     # = --contra o commit anterior (HEAD se ha' mudanca nao commitada no
                                                     #   codigo, senao HEAD~1): o que o tests/tudo.sh --lento roda
    .venv/bin/python tests/quadros.py ramo telao     # so' as cenas (e provas: reabre, quadro_falha) com essas palavras
"""
import ast
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, 'tests', '.quadros')
TOL_MAX, TOL_MEDIA = 3, 0.25     # diferenca por canal (0..255): o pior pixel e a media. Mesma maquina = costuma dar 0
A, B = 'default/qa.png', 'default/qb.png'
ATOMO = 'presets/atomos/'

# o que o tuning de teste fixa (o resto vem do src/tuning.py de quem roda): nada de cena, telao, grade, protecao
TUNING = '''
MEDIA = [
    {"name": "qa", "file": "default/qa.png", "kind": "image", "fit": "fill", "transition": ""},
    {"name": "qb", "file": "default/qb.png", "kind": "image", "fit": "fill", "transition": ""},
    {"name": "qc", "file": "default/qc.png", "kind": "image", "fit": "fit", "transition": ""},
]
MEDIA_SET = "default"
MEDIA_KEYS = {}
SCENES = [
]
SCENE = ""
OVERLAYS = [
]
BINDINGS = {
}
SCENE_GRADE = {"fx": {}, "on": 1}
OUTPUT_GRADE = {"fx": {}, "on": 1, "test": 0}
PIXEL_MAP = {"on": 0, "w": 800, "h": 600}
SCREENS = [
]
LIMITS = {"on": 0}
LIGHTS = {"on": 0, "host": "255.255.255.255", "fps": 40, "fixtures": []}
VCAM = {"on": 0}
VIDEO_POOL = 0
SOURCE_FIT = {}
CONTENT_RES = (1280, 720)
OUTPUT_FPS = 60
PARAM_SMOOTH_MS = 80
OUT_ANALYSIS_ENABLED = 0
'''

# roda o native_synth.py da pasta sem mexer nele: so' troca a porta do dash e a camera padrao (nenhuma camera abre) e
# deixa provocar uma excecao no meio de um quadro (o gancho mora AQUI, no embrulho do teste; a producao nao tem nenhum).
# Sem .pyc: o hot-reload do tuning.py carrega o .pyc VELHO quando o arquivo e' regravado no mesmo segundo com o mesmo
# tamanho (PIXEL_MAP "on": 0 -> 1) — a cena do telao saia sem o pixel map numa rodada a cada tantas.
RODA = '''
import os, runpy, sys
sys.dont_write_bytecode = True
aqui = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, aqui)
import dash_data, dash_server, plat
_start = dash_server.start
dash_server.start = lambda *a, **k: _start(*a, **dict(k, port=int(os.environ['QUADROS_PORTA'])))
plat.default_cam = lambda: '/dev/quadros-sem-camera'
_ordem = dash_data.graph_order          # so' o render_mix chama (no meio do quadro, framebuffer ja' ligado)
def _ordem_que_falha(*a, **k):          # FALHA PROVOCADA num quadro GL: enquanto o arquivo existir
    if os.path.exists(os.environ['QUADROS_FALHA']):
        raise RuntimeError('quadros: falha provocada')
    return _ordem(*a, **k)
dash_data.graph_order = _ordem_que_falha
app = os.path.join(aqui, 'native_synth.py')
sys.argv[0] = app
runpy.run_path(app, run_name='__main__')
'''


def saida(*layers, **kw):
    return dict({'kind': 'out', 'id': 'o1', 'n': 1, 'layers': [L if isinstance(L, dict) else {'from': L} for L in layers]}, **kw)


def atomo(nome, i, **fx):
    return {'file': f'{ATOMO}{nome}.frag', 'opacity': 1.0, 'in': 'chain', 'id': i, 'fx': fx}


FA, FB = {'file': A, 'opacity': 1.0, 'id': 'sa'}, {'file': B, 'opacity': 1.0, 'id': 'sb'}
TELAS = [{'name': 't1', 'x': 0, 'y': 0, 'w': 2, 'h': 2, 'pw': 256, 'ph': 256, 'ox': 0, 'oy': 0},
         {'name': 't2', 'x': 3, 'y': 0.5, 'w': 2, 'h': 1, 'pw': 256, 'ph': 128, 'ox': 300, 'oy': 40}]
# nome -> cena: overlays (o grafo), bindings (a pilha de cada no'), extras; 'viva' = animada/com estado: so' "nao esta' preta"
CENAS = {
    'fonte': {'overlays': [FA, saida('@sa')]},
    'fileira': {'overlays': [FA, saida('@sa')],
                'bindings': {A: {'shaders': [atomo('Espelhar', 'x1', modo=0.5), atomo('Matiz', 'x2', giro=0.3)]}}},
    # CORRENTE um sobre o outro: Contornar le a fonte, a Vinheta le SO' a marca do Contornar (as linhas somem nas bordas);
    # a fonte segue inteira por baixo
    'ramo': {'overlays': [FA, {'file': '@sa', 'opacity': 1.0, 'dup': 2, 'id': 'r1'}, {'file': '@r1', 'opacity': 1.0, 'id': 'r2'},
                          saida('@r2')],
             'bindings': {'@sa#2': {'shaders': [atomo('Contornar', 'c1', limiar=0.1, espessura=0.4, borda=0.3, fundo=0.0)]},
                          '@r1': {'shaders': [atomo('Vinheta', 'c2', forca=1.0, tamanho=0.2, borda=0.3)]}}},
    'mistura': {'overlays': [FA, FB, {'kind': 'mix', 'id': 'm1', 'n': 2,
                                      'layers': [{'from': '@sa'}, {'from': '@sb', 'opacity': 0.5, 'blend': 'tela'}]}, saida('@m1')]},
    'mascara': {'overlays': [FA, FB, saida('@sb', '@sa')],
                'bindings': {A: {'shaders': [atomo('Inverter', 'i1')],
                                 'matte': {'items': [dict(atomo('Luma', 'l1', limiar=0.5, borda=0.2, inverter=0.0), **{'in': 'src', 'ins': ['@sb']})]}}}},
    'rect': {'overlays': [FA, FB, saida('@sb', {'from': '@sa', 'rect': [0.1, 0.2, 0.5, 0.6]})]},
    'telao': {'overlays': [FA, saida('@sa')], 'screens': TELAS, 'pixelmap': {'on': 1, 'w': 640, 'h': 360}},
    'grades': {'overlays': [FA, saida('@sa')], 'scene_grade': {'on': 1, 'fx': {'contraste': 0.7, 'azul': 0.7}},
               'output_grade': {'on': 1, 'test': 0, 'fx': {'exposicao': 0.4, 'saturacao': 0.8}}},
    'viva': {'viva': 1, 'overlays': [FA, saida('@sa')],
             'bindings': {A: {'shaders': [atomo('Ruido', 'v1', tamanho=0.6, velocidade=0.5, detalhe=0.4), atomo('Feedback', 'v2', rastro=0.6)]}}},
}
NEUTRO = {'bindings': {}, 'screens': [], 'pixelmap': {'on': 0, 'w': 800, 'h': 600}, 'scene_grade': {'on': 1, 'fx': {}},
          'output_grade': {'on': 1, 'test': 0, 'fx': {}}}


def tuning_de_teste(base):
    """o tuning.py `base` com as atribuicoes do TUNING trocadas (tiradas pelo AST e postas no fim, uma vez so': o dash
    regrava o 1o bloco que acha, e bloco repetido faria o hot-reload desfazer o que ele gravou)."""
    src = open(base, encoding='utf-8').read()
    nomes = {t.id for n in ast.parse(TUNING).body for t in n.targets}
    linhas = src.split('\n')
    for n in sorted((n for n in ast.parse(src).body if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id in nomes for t in n.targets)), key=lambda n: -n.lineno):
        del linhas[n.lineno - 1:n.end_lineno]
    return '\n'.join(linhas).rstrip('\n') + '\n' + TUNING


def arvore(tmp, rev=None):
    """A pasta do app de teste: o codigo do repo como esta' (rev=None) ou o de um commit (git archive)."""
    codigo = ['src', 'shaders', 'transitions', 'dash5.html', 'favicon.png']
    if rev:
        ar = subprocess.Popen(['git', '-C', ROOT, 'archive', rev, *codigo], stdout=subprocess.PIPE)
        subprocess.run(['tar', '-x', '-C', tmp], stdin=ar.stdout, check=True)
        if ar.wait():
            raise SystemExit(f'git archive {rev} falhou')
    else:
        for c in codigo:
            s, d = os.path.join(ROOT, c), os.path.join(tmp, c)
            if os.path.isdir(s):
                shutil.copytree(s, d, ignore=shutil.ignore_patterns('__pycache__'))
            else:
                shutil.copyfile(s, d)
    with open(os.path.join(tmp, 'src', 'tuning.py'), 'w', encoding='utf-8') as f:   # o tuning e' sempre o de quem roda (dado, nao codigo)
        f.write(tuning_de_teste(os.path.join(ROOT, 'src', 'tuning.py')))
    with open(os.path.join(tmp, 'src', 'quadros_roda.py'), 'w') as f:
        f.write(RODA)
    med = os.path.join(tmp, 'media', 'default')
    os.makedirs(med)
    logo = 'color=c=white:s=600x600,format=rgba,geq=r=255:g=255:b=255:a=255*lt(hypot(X-300\\,Y-300)\\,200)'   # disco branco no vazio (um logo)
    for nome, fonte in (('qa.png', 'testsrc2=size=1280x720'), ('qb.png', 'smptehdbars=size=1280x720'), ('qc.png', logo)):
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i', fonte, '-frames:v', '1', os.path.join(med, nome)], check=True)


class Native:
    def __init__(self, tmp):
        with socket.socket() as s:   # porta livre (a 8765 pode ser o prisma aberto)
            s.bind(('127.0.0.1', 0))
            self.porta = s.getsockname()[1]
        self.log, self.falha = os.path.join(tmp, 'native.log'), os.path.join(tmp, 'falha')
        env = dict(os.environ, PRISMA_HIDDEN='1', PRISMA_NO_BROWSER='1', PRISMA_PV_W='480', QUADROS_PORTA=str(self.porta),
                   QUADROS_FALHA=self.falha, PYTHONUNBUFFERED='1')   # log na hora: as provas contam linhas dele
        env.pop('PRISMA_LAT', None)
        if os.environ.get('MEDIR_VISIVEL'):   # medir_atraso.py: janela de verdade na tela (vsync + compositor)
            env.pop('PRISMA_HIDDEN')
        self.p = subprocess.Popen([sys.executable, os.path.join(tmp, 'src', 'quadros_roda.py')], cwd=tmp, env=env,
                                  stdout=open(self.log, 'w'), stderr=subprocess.STDOUT)
        end = time.monotonic() + 60
        while time.monotonic() < end and self.p.poll() is None:
            try:
                self.post('/input', 'kind=video&id=media:qa', form=True)   # a fonte SELECIONADA sai da camera padrao
                return
            except (urllib.error.URLError, OSError):
                time.sleep(0.3)
        raise SystemExit('o native nao subiu:\n' + self.rabo())

    def rabo(self, n=25):
        return ''.join(open(self.log, errors='replace').readlines()[-n:])

    def post(self, path, body, form=False):
        data = body.encode() if form else json.dumps(body).encode()
        req = urllib.request.Request(f'http://127.0.0.1:{self.porta}{path}', data=data, method='POST')
        return urllib.request.urlopen(req, timeout=10).read()

    def frame(self, which):
        r = urllib.request.urlopen(f'http://127.0.0.1:{self.porta}/frame?which={which}', timeout=10)
        if r.status != 200:
            return None
        return np.frombuffer(r.read(), np.uint8).reshape(int(r.headers['X-H']), int(r.headers['X-W']), 3)

    def cena(self, c):
        c = dict(NEUTRO, **c)
        self.post('/bindings', {'bindings': c['bindings'], 'save': False})
        self.post('/overlays', {'overlays': c['overlays'], 'save': False})
        # telas e grades moram no tuning.py: GRAVADAS (no tuning da pasta temporaria) — so' ao vivo, o hot-reload do
        # proximo que gravasse (o /pixelmap grava sempre) trazia de volta o valor do arquivo
        self.post('/screens', {'screens': c['screens'], 'save': True})
        self.post('/pixelmap', c['pixelmap'])
        self.post('/scene-grade', {'grade': c['scene_grade'], 'save': True})
        self.post('/output-grade', {'grade': c['output_grade'], 'save': True})

    def parado(self, which, viva=False, assenta=1.2, prazo=20.0):
        """O quadro de `which` depois de ASSENTAR: passado o tempo do _smooth, 3 leituras seguidas iguais (a previa
        le com 1 quadro de atraso). viva = cena que se mexe: devolve o que tiver depois do tempo."""
        t0, ant, iguais = time.monotonic(), None, 0
        while time.monotonic() - t0 < prazo:
            if self.p.poll() is not None:
                raise SystemExit(f'o native caiu (codigo {self.p.returncode}):\n' + self.rabo())
            f = self.frame(which)
            time.sleep(0.12)
            if f is None or time.monotonic() - t0 < assenta:
                continue
            if viva:
                return f
            iguais = iguais + 1 if ant is not None and ant.shape == f.shape and np.array_equal(ant, f) else 0
            ant = f
            if iguais >= 3:
                return f
        raise AssertionError(f'{which}: a imagem nao parou em {prazo:.0f} s (cena que devia ser fixa)')

    def fecha(self):
        if self.p.poll() is None:
            try:
                self.post('/quit', {})
                self.p.wait(10)
            except (urllib.error.URLError, OSError, subprocess.TimeoutExpired):
                self.p.kill()
                self.p.wait()


def png(path, a=None):
    """grava (a dado) ou le um PNG rgb (pygame: ja' e' dependencia do app; sem abrir janela)."""
    os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
    import pygame
    if a is None:
        s = pygame.image.load(path)
        return np.frombuffer(pygame.image.tostring(s, 'RGB'), np.uint8).reshape(s.get_height(), s.get_width(), 3)
    pygame.image.save(pygame.image.frombuffer(np.ascontiguousarray(a).tobytes(), (a.shape[1], a.shape[0]), 'RGB'), path)


def difere(a, b):
    """'' se a e b sao a mesma imagem dentro da tolerancia; senao o motivo."""
    if a.shape != b.shape:
        return f'tamanho {b.shape[1]}x{b.shape[0]}, era {a.shape[1]}x{a.shape[0]}'
    d = np.abs(a.astype(np.int16) - b.astype(np.int16))
    if d.max() > TOL_MAX or d.mean() > TOL_MEDIA:
        return f'pior pixel {int(d.max())}, media {d.mean():.2f}, {100.0 * (d.max(axis=2) > TOL_MAX).mean():.1f}% dos pixels'
    return ''


def prova_reabre(nat):
    """REABRIR A JANELA (F11, Esc, troca de monitor = contexto GL novo): a corrente 'um sobre o outro' tem que sair igual
    depois. Vai pra outro tamanho e volta: toda textura guardada de antes aponta pra um contexto que nao existe mais."""
    nat.cena(CENAS['ramo'])
    antes = nat.parado('cv')
    nat.post('/output', {'monitor': '', 'fullscreen': False, 'w': 800, 'h': 600})
    meio = nat.parado('cv')
    if meio.shape == antes.shape:
        return ['reabre: a janela nao reabriu em 800x600 (nao da\' pra exercitar a troca de saida escondida?)']
    nat.post('/output', {'monitor': '', 'fullscreen': False, 'w': 1280, 'h': 720})
    depois = nat.parado('cv')
    d = difere(antes, depois)
    if d:
        onde = os.path.join(tempfile.gettempdir(), 'prisma-quadros-diff')
        os.makedirs(onde, exist_ok=True)
        png(os.path.join(onde, 'reabre.antes.png'), antes)
        png(os.path.join(onde, 'reabre.depois.png'), depois)
        return [f'reabre: a cena mudou depois de reabrir a janela — {d}  -> {onde}/reabre.depois.png']
    # HDMI que cai e volta: pedir a MESMA saida de novo nao reabre (o dash manda pedido igual a toda hora: nao pode piscar);
    # com again (botao "reabrir") reabre, e a cena volta igual
    aberturas = lambda: open(nat.log, errors='replace').read().count('saida: janela')
    n, igual = aberturas(), {'monitor': '', 'fullscreen': False, 'w': 1280, 'h': 720}
    nat.post('/output', igual)
    time.sleep(0.6)
    if aberturas() != n:
        return ['reabre: pedido de saida IGUAL ao atual reabriu a janela (piscaria a cada pedido repetido)']
    nat.post('/output', dict(igual, again=1))
    fim = time.monotonic() + 5.0         # (maquina carregada: 0,6 s fixos falhavam a toa)
    while aberturas() == n and time.monotonic() < fim:
        time.sleep(0.1)
    time.sleep(0.3)                      # e nao abre DUAS
    if aberturas() != n + 1:
        return [f'reabre: pedido igual COM again nao reabriu a janela ({aberturas() - n} aberturas): HDMI que volta fica sem imagem']
    d = difere(antes, nat.parado('cv'))
    return [f'reabre: a cena mudou depois do reabrir com again — {d}'] if d else []


def prova_fundo(nat):
    """FUNDO da fonte transparente (logo, SVG; OVERLAYS[].fundo): sem = aparece a de tras; claro/escuro = cobre o quadro inteiro (as margens do
    encaixe tambem), com o desenho por cima; e' de cada fonte e muda ao vivo"""
    def ve(fundo):
        logo = dict({'file': 'default/qc.png', 'opacity': 1.0, 'id': 'sc'}, **({'fundo': fundo} if fundo else {}))
        nat.cena({'overlays': [FB, logo, {'kind': 'mix', 'id': 'm1', 'n': 2, 'layers': [{'from': '@sb'}, {'from': '@sc'}]}, saida('@m1')]})
        return nat.parado('cv')
    sem, claro, escuro, de_novo = ve(''), ve('claro'), ve('escuro'), ve('')
    h, w = sem.shape[:2]
    falhas = []
    if sem.std() < 10 or sem[h // 2, w // 2].min() < 250:
        falhas.append('fundo: sem fundo, devia ver as barras de tras e o disco branco no meio')
    if claro.min() < 250:
        falhas.append(f'fundo: disco branco no fundo claro devia dar tudo branco (pior pixel {int(claro.min())}: contorno escuro ou margem vazia)')
    if escuro[2, 2].max() > 3 or escuro[h // 2, 2].max() > 3 or escuro[h // 2, w // 2].min() < 250:
        falhas.append('fundo: escuro devia ser preto em volta, com o disco branco')
    if difere(sem, de_novo):
        falhas.append('fundo: voltar pra sem fundo nao deu a mesma imagem')
    return falhas


def prova_quadro_falha(nat):
    """EXCECAO NUM QUADRO GL: o app nao fecha, o quadro e' largado e, passada a falha, a imagem volta IGUAL (o estado GL
    largado no meio nao vaza). Falhando seguido por ~2 s, o native sai com erro (o show.sh reabre). Roda por ultimo:
    termina com o native fechado."""
    falhas = []
    nat.cena(CENAS['ramo'])
    antes = nat.parado('cv')
    open(nat.falha, 'w').close()
    time.sleep(0.8)
    vivo = nat.p.poll() is None
    os.remove(nat.falha)
    if not vivo:
        return [f'quadro_falha: uma excecao num quadro FECHOU o app (codigo {nat.p.returncode}): o telao mostraria a area de trabalho']
    d = difere(antes, nat.parado('cv'))
    if d:
        falhas.append(f'quadro_falha: depois da falha a imagem nao voltou igual — {d}')
    n = open(nat.log, errors='replace').read().count('RuntimeError: quadros: falha provocada')
    if n != 1:
        falhas.append(f'quadro_falha: o erro apareceu {n}x no log (era pra avisar 1x, sem repetir a cada quadro)')
    open(nat.falha, 'w').close()         # agora a falha NAO passa
    t0 = time.monotonic()
    try:
        rc = nat.p.wait(8)
    except subprocess.TimeoutExpired:
        return falhas + ['quadro_falha: falhando sem parar, o native nao saiu (o show.sh nunca reabriria com contexto limpo)']
    dt = time.monotonic() - t0
    if rc in (0, 130, 143) or not 1.5 < dt < 5.0:
        falhas.append(f'quadro_falha: saiu com codigo {rc} em {dt:.1f} s (esperado: erro, ~2 s depois; 0/130/143 o show.sh nao reabre)')
    return falhas


PROVAS = {'fundo': prova_fundo, 'reabre': prova_reabre, 'quadro_falha': prova_quadro_falha}   # alem das cenas: so' no codigo do repo (a referencia de um commit velho pode ter o bug)


def roda(nomes, rev=None, provas=()):
    """Sobe o native (do repo, ou do commit `rev`) e devolve {'cena.cv' | 'cena.out': imagem} + as falhas de sanidade."""
    tmp = tempfile.mkdtemp(prefix='prisma-quadros-')
    arvore(tmp, rev)
    nat, quadros, falhas = Native(tmp), {}, []
    try:
        for nome in nomes:
            c = CENAS[nome]
            nat.cena(c)
            for which in ('cv', 'out'):
                try:
                    f = quadros[f'{nome}.{which}'] = nat.parado(which, viva=bool(c.get('viva')))
                except AssertionError as e:
                    falhas.append(f'{nome}: {e}')
                    continue
                if f.max() < 16 or f.std() < 1.0:     # preta ou lisa: a cena nao desenhou (NaN no shader tambem cai aqui)
                    falhas.append(f'{nome}.{which}: imagem preta ou lisa (max {int(f.max())}, desvio {f.std():.1f})')
        fixas = [k for k in quadros if k.endswith('.cv') and not CENAS[k[:-3]].get('viva')]
        for i, a in enumerate(fixas):       # cada cena exercita um caminho: duas iguais = alguma nao foi aplicada
            for b in fixas[i + 1:]:
                if not difere(quadros[a], quadros[b]):
                    falhas.append(f'{a} e {b} sairam iguais (a cena nao chegou no motor?)')
        for p in provas:
            try:
                falhas += PROVAS[p](nat)
            except AssertionError as e:
                falhas.append(f'{p}: {e}')
    finally:
        nat.fecha()
        if falhas:
            print('--- fim do log do native\n' + nat.rabo(12))
        shutil.rmtree(tmp, ignore_errors=True)
    return quadros, falhas


def compara(ref, novo, onde):
    """Compara os quadros FIXOS com a referencia; o que diferir fica em <onde>/<nome>.novo.png pra olhar."""
    falhas = []
    pior = 0
    for k, f in sorted(novo.items()):
        if CENAS[k.split('.')[0]].get('viva'):
            continue
        if k not in ref:
            print(f'  {k}: sem referencia')
            continue
        d = difere(ref[k], f)
        if ref[k].shape == f.shape:
            pior = max(pior, int(np.abs(ref[k].astype(np.int16) - f.astype(np.int16)).max()))
        if d:
            os.makedirs(onde, exist_ok=True)
            png(os.path.join(onde, k + '.novo.png'), f)
            png(os.path.join(onde, k + '.png'), ref[k])
            falhas.append(f'{k}: {d}  -> {os.path.join(onde, k)}.novo.png')
    print(f'quadros: maior diferenca de um pixel contra a referencia = {pior} (tolerancia {TOL_MAX})')
    return falhas


def main():
    args = sys.argv[1:]
    grava = '--grava' in args
    contra = args[args.index('--contra') + 1] if '--contra' in args else None
    if '--anterior' in args:
        sujo = subprocess.run(['git', '-C', ROOT, 'diff', '--quiet', 'HEAD', '--', 'src', 'shaders', 'transitions',
                               ':!src/tuning.py']).returncode   # o tuning e' dado (o teste usa sempre o de quem roda)
        contra = 'HEAD' if sujo else 'HEAD~1'
    words = [a for a in args if not a.startswith('--') and a != contra]
    nomes = [n for n in CENAS if not words or any(w in n for w in words)]
    provas = [n for n in PROVAS if not words or any(w in n for w in words)]
    ref = {}
    if contra:
        print(f'quadros: referencia do commit {contra}')
        ref, falhas = roda(nomes, rev=contra)
        if falhas:
            raise SystemExit('a referencia ja\' nasceu ruim:\n  ' + '\n  '.join(falhas))
    elif not grava and os.path.isdir(REF):
        ref = {f[:-4]: png(os.path.join(REF, f)) for f in os.listdir(REF) if f.endswith('.png') and not f.endswith('.novo.png')}
    novo, falhas = roda(nomes, provas=provas)
    if grava:
        os.makedirs(REF, exist_ok=True)
        for k, f in novo.items():
            png(os.path.join(REF, k + '.png'), f)
        print(f'quadros: {len(novo)} imagens guardadas em {REF}')
    elif ref:
        falhas += compara(ref, novo, REF if not contra else os.path.join(tempfile.gettempdir(), 'prisma-quadros-diff'))
    else:
        print('quadros: sem referencia (--grava guarda uma; --contra <commit> gera e compara) — so\' a sanidade')
    for f in falhas:
        print('FALHOU', f)
    print(f'quadros: {len(nomes)} cenas, {len(novo)} imagens' + (f', provas: {", ".join(provas)}' if provas else '') + (f', comparadas com {contra or "a referencia guardada"}' if ref else '')
          + (' — ok' if not falhas else f' — {len(falhas)} falha(s)'))
    sys.exit(1 if falhas else 0)


if __name__ == '__main__':
    main()
