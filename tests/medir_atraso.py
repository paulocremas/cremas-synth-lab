"""ATRASO do motor, de ponta a ponta, em ms (refatoracao do atraso, fase 1, 2026-12-16). O native INTEIRO numa copia (modelo:
tests/quadros.py — janela escondida, porta livre, nenhuma camera de verdade); um gancho no flip (so' no embrulho do teste)
carimba a hora e a cor do centro de CADA quadro que sai. Os caminhos:

  controle  POST da opacidade 0 -> 1 (o que o dash e o MIDI mandam) -> 1o quadro que MUDOU, e o quadro a 90% do caminho
  som       um bumbo sintetico num sink nulo do PipeWire -> 1o quadro que reage (kick e grave). O zero = a hora em que o som
            chega num gravador de referencia de baixa latencia no MESMO monitor
  ataque    caixa, chimbal e golpe (bumbo + caixa) sinteticos, um de cada vez -> 1o quadro em que o evento de CADA um dispara
            (so' no som dele: a caixa que tambem conta no golpe nao entra). Menos medidas que sons = evento perdido
  camera    um ffmpeg de mentira (no PATH) entrega quadros carimbados a 60 fps -> 1o flip com cada quadro
  troca     trocar o arquivo de uma fonte (/grid src_set): pedido -> 1o quadro do video novo, e quanto tempo ficou PRETO
  go        a PROXIMA cena marcada, com outro video (GO): CPU dos ffmpeg esperando, pedido -> 1o quadro do video novo, e o CPU depois
  carga     camera + 2 videos 1080p + atomos: fps, tremido, ms de trabalho, CPU do motor e dos ffmpeg
  parada    a camera sozinha no ar, com a galeria cheia de videos que NAO aparecem: o CPU gasto a toa

A janela escondida nao tem vsync: o que o vblank/compositor/telao somam NAO entra aqui (a prova fisica = PRISMA_LAT).
MEDIR_VISIVEL=1 = janela de verdade na tela (aparece e some; vsync ligado): pra mudanca que mexe no ritmo do laco (quadros perdidos).

    .venv/bin/python tests/medir_atraso.py                     # o codigo de agora (~1,5 min)
    .venv/bin/python tests/medir_atraso.py --contra HEAD~1     # aquele commit x agora, ALTERNANDO (a maquina carregada pesa igual)
    .venv/bin/python tests/medir_atraso.py --vezes 3 camera som   # 3 rodadas, so' esses caminhos
    ... --json saida.json                                      # os numeros crus das medianas
"""
import json
import os
import random
import shutil
import signal
import statistics
import struct
import subprocess
import sys
import tempfile
import threading
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quadros as Q   # noqa: E402 — a copia do app, o Native, saida(), atomo()

Q.TUNING = Q.TUNING.replace('VIDEO_POOL = 0', 'VIDEO_POOL = 1\nVIDEO_POOL_MAX = 4\nSCENE_QUANT = ""\nBANDS_OFF = []\nCHANNELS = []\nSILENCIO = {}')
Q.RODA = Q.RODA.replace("app = os.path.join(aqui, 'native_synth.py')", '''
import struct, time, pygame
_flip, _fd = pygame.display.flip, os.open(os.environ['MEDIR_FLIPS'], os.O_WRONLY | os.O_CREAT | os.O_APPEND)
def _flip_medido():                     # (hora, r, g, b) do centro da janela, logo antes da troca
    from OpenGL.GL import glReadPixels, glPixelStorei, GL_RGB, GL_UNSIGNED_BYTE, GL_PACK_ALIGNMENT
    w, h = pygame.display.get_window_size()
    glPixelStorei(GL_PACK_ALIGNMENT, 1)
    c = bytes(glReadPixels(w // 2, h // 2, 1, 1, GL_RGB, GL_UNSIGNED_BYTE))[:3]
    _flip()
    os.write(_fd, struct.pack('=dBBB', time.monotonic(), *c))
pygame.display.flip = _flip_medido
app = os.path.join(aqui, 'native_synth.py')
sys.argv += os.environ.get('MEDIR_ARGS', '').split()''')

CAM = '''#!%s
import os, sys, time
a = sys.argv[1:]
if 'v4l2' not in a or 'rawvideo' not in a:   # (listar os formatos da camera = o ffmpeg de verdade)
    os.execv(%r, ['ffmpeg', *a])
import numpy as np
fps, n, t0 = 60.0, 0, time.monotonic()
q = [np.full(1280 * 720 * 3, 8 + 16 * i, np.uint8).tobytes() for i in range(15)]
log = os.open(os.environ['MEDIR_CAM'], os.O_WRONLY | os.O_CREAT | os.O_APPEND)
while True:
    d = t0 + n / fps - time.monotonic()
    if d > 0:
        time.sleep(d)
    elif d < -0.1:
        t0 -= d
    os.write(log, ('%%d %%.6f\\n' %% (n, time.monotonic())).encode())
    m = memoryview(q[n %% 15])
    try:
        while m:
            m = m[os.write(1, m):]
    except OSError:
        break
    n += 1
'''
SINK = 'prisma_medir'
CENAS_N = {'controle': 25, 'som': 14, 'ataque': 14, 'troca': 5}
ALL = ('controle', 'som', 'ataque', 'camera', 'troca', 'go', 'carga', 'parada')


def ff(*a):
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *a], check=True)


def midia(d):
    """clipes e imagens de teste, uma vez por rodada (d = pasta)"""
    for n, c in (('branco', 'white'), ('verm', 'red'), ('verde', 'lime'), ('azul', 'blue')):
        ff('-f', 'lavfi', '-i', f'color={c}:s=1280x720', '-frames:v', '1', f'{d}/{n}.png')
    for n, c in (('va', 'red'), ('vb', 'lime')):
        ff('-f', 'lavfi', '-i', f'color={c}:s=1920x1080:r=30:d=8', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '30', '-pix_fmt', 'yuv420p', f'{d}/{n}.mp4')
    for n, s in (('g1', 'testsrc2=s=1920x1080:r=30:d=8'), ('g2', 'mandelbrot=s=1920x1080:r=30')):
        ff('-f', 'lavfi', '-i', s, '-t', '8', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '30', '-pix_fmt', 'yuv420p', f'{d}/{n}.mp4')


def cpu(pid):
    """segundos de CPU gastos ate' agora por `pid`"""
    try:
        f = open(f'/proc/{pid}/stat').read().rsplit(')', 1)[1].split()
        return (int(f[11]) + int(f[12])) / os.sysconf('SC_CLK_TCK')
    except OSError:
        return 0.0


def filhos(pid):
    out = []
    try:
        for t in os.listdir(f'/proc/{pid}/task'):
            for c in open(f'/proc/{pid}/task/{t}/children').read().split():
                out += [int(c)] + filhos(int(c))
    except OSError:
        pass
    return out


class Motor:
    """uma copia do app (rev = commit | None = como esta') rodando, com os carimbos do flip e da camera de mentira"""

    def __init__(self, rev, med, som):
        self.tmp = tempfile.mkdtemp(prefix='prisma-atraso-')
        Q.arvore(self.tmp, rev)
        for f in os.listdir(med):
            os.link(os.path.join(med, f), os.path.join(self.tmp, 'media', 'default', f))
        b = os.path.join(self.tmp, 'bin')
        os.makedirs(b)
        os.makedirs(os.path.join(self.tmp, 'home'))
        with open(b + '/ffmpeg', 'w') as f:
            f.write(CAM % (sys.executable, shutil.which('ffmpeg')))
        os.chmod(b + '/ffmpeg', 0o755)
        self.flips, self.cam = os.path.join(self.tmp, 'flips.bin'), os.path.join(self.tmp, 'cam.txt')
        keep = dict(os.environ)
        os.environ.update(PATH=b + ':' + os.environ['PATH'], MEDIR_FLIPS=self.flips, MEDIR_CAM=self.cam,
                          MEDIR_ARGS=f'--audio {SINK}.monitor' if som else '', XAUTHORITY=os.environ.get('XAUTHORITY') or os.path.expanduser('~/.Xauthority'),
                          XDG_CACHE_HOME=os.path.join(self.tmp, 'cache'))
        try:
            self.n = Q.Native(self.tmp)
        finally:
            os.environ.clear()
            os.environ.update(keep)

    def quadros(self, t0=0.0, t1=1e18):
        raw = open(self.flips, 'rb').read()
        a = np.frombuffer(raw[:len(raw) // 11 * 11], np.dtype([('t', '<f8'), ('c', 'u1', 3)]))
        return a[(a['t'] >= t0) & (a['t'] < t1)]

    def mesa(self, ov, bd=None):
        self.n.post('/bindings', {'bindings': bd or {}, 'save': False})
        self.n.post('/overlays', {'overlays': ov, 'save': False})

    def fecha(self):
        self.n.fecha()
        shutil.rmtree(self.tmp, ignore_errors=True)


IMG = lambda f, i: {'file': 'default/' + f, 'opacity': 1.0, 'id': i}


def m_controle(M):
    ov = lambda a: [IMG('branco.png', 's1'), Q.saida({'from': '@s1', 'opacity': a})]
    M.mesa(ov(0.0))
    time.sleep(2.0)
    t1, t90 = [], []
    for _ in range(CENAS_N['controle']):
        t0 = time.monotonic()
        M.n.post('/overlays', {'overlays': ov(1.0), 'save': False})
        time.sleep(0.7)
        q = M.quadros(t0, t0 + 0.7)
        g = q['c'][:, 1]
        if (g > 4).any() and (g > 229).any():
            t1.append((q['t'][np.argmax(g > 4)] - t0) * 1e3)
            t90.append((q['t'][np.argmax(g > 229)] - t0) * 1e3)
        M.n.post('/overlays', {'overlays': ov(0.0), 'save': False})
        time.sleep(0.6 + random.random() * 0.05)
    return {'controle: 1o quadro': t1, 'controle: 90%': t90}


def bumbo(rate=44100):
    """pcm s16 mono: silencio baixo + um bumbo de 60 Hz a cada ~0,9 s"""
    n = CENAS_N['som'] + 3
    x = np.random.default_rng(1).normal(0, 0.0005, int(rate * (n * 0.95 + 2))).astype(np.float32)
    for i in range(n):
        a = int(rate * (1.0 + i * 0.93 + (i % 5) * 0.004))
        t = np.arange(int(rate * 0.12)) / rate
        x[a:a + len(t)] += 0.85 * np.sin(2 * np.pi * 60 * t + 0.6) * np.exp(-t * 18)
    return (np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()


def toca(pcm):
    """toca o pcm no sink nulo -> [a hora em que o bloco COM cada ataque chegou no gravador de referencia]"""
    ref = subprocess.Popen(['parec', f'--device={SINK}.monitor', '--format=s16le', '--rate=44100', '--channels=1', '--latency-msec=5'], stdout=subprocess.PIPE)
    got = []

    def grava():
        while True:
            b = os.read(ref.stdout.fileno(), 4096)
            if not b:
                return
            got.append((time.monotonic(), np.frombuffer(b[:len(b) // 2 * 2], '<i2')))
    threading.Thread(target=grava, daemon=True).start()
    time.sleep(0.5)
    p = subprocess.Popen(['pacat', '--playback', f'--device={SINK}', '--format=s16le', '--rate=44100', '--channels=1'], stdin=subprocess.PIPE)
    p.stdin.write(pcm)
    p.stdin.close()
    p.wait(60)
    time.sleep(0.5)
    ref.kill()
    ref.wait()
    hits, last = [], 0.0
    for t, x in got:
        if len(x) and np.abs(x).max() > 3000:
            if t - last > 0.4:
                hits.append(t)
            last = t
    return hits


def m_som(M):
    mv = lambda b, i: {'opacity': {'b': [b], 'id': i, 'lo': 0.0, 'hi': 1.0}}
    M.mesa([IMG('verm.png', 's1'), IMG('azul.png', 's2'),
            Q.saida({'from': '@s1', 'opacity': 1.0, 'mod': mv('kick', 'm1')}, {'from': '@s2', 'opacity': 1.0, 'blend': 'tela', 'mod': mv('grave', 'm2')})])
    time.sleep(2.0)
    hits = toca(bumbo())
    kick, amp = [], []
    for t in hits[2:]:
        q = M.quadros(t - 0.03, t + 0.4)
        r, b = q['c'][:, 0].astype(int), q['c'][:, 2].astype(int)
        if (r > 200).any():
            kick.append((q['t'][np.argmax(r > 200)] - t) * 1e3)
        if (b > b[0] + 60).any():
            amp.append((q['t'][np.argmax(b > b[0] + 60)] - t) * 1e3)
    return {'som: kick': kick, 'som: grave': amp}


ATAQUES = ('caixa', 'chimbal', 'golpe')   # a ordem em que tocam; cada um acende um canal de cor (R, G, B)


def bateria(rate=44100):
    """pcm s16 mono: caixa, chimbal, golpe, caixa... um a cada ~0,65 s (o passo varia: cai em todo ponto do bloco de 1024)"""
    n, rng, t = (CENAS_N['ataque'] + 2) * 3, np.random.default_rng(2), np.arange(int(rate * 0.15)) / rate
    x = rng.normal(0, 0.0005, int(rate * (n * 0.67 + 2))).astype(np.float32)
    for i in range(n):
        a, r = int(rate * (1.0 + i * 0.653 + (i % 7) * 0.003)), rng.normal(0, 1, len(t) + 1)
        caixa = 0.22 * r[1:] * np.exp(-t * 28) + 0.3 * np.sin(2 * np.pi * 190 * t + 0.8) * np.exp(-t * 35)
        x[a:a + len(t)] += (caixa, 0.17 * np.diff(r) * np.exp(-t * 60),
                            0.6 * caixa + 0.55 * np.sin(2 * np.pi * 60 * t + 0.8) * np.exp(-t * 18))[i % 3]
    return (np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()


def m_ataque(M):
    mv = lambda ev: {'opacity': {'b': [], 'modo': 'disparo', 'ev': {'src': ev}, 'env': {'a': 0, 'd': 0.25}, 'id': 'm' + ev, 'lo': 0.0, 'hi': 1.0}}
    M.mesa([IMG('verm.png', 's1'), IMG('verde.png', 's2'), IMG('azul.png', 's3'),
            Q.saida(*({'from': f'@s{i + 1}', 'opacity': 1.0, 'blend': 'tela' if i else 'normal', 'mod': mv(ev)} for i, ev in enumerate(ATAQUES)))])
    time.sleep(2.0)
    hits = toca(bateria())
    n = (CENAS_N['ataque'] + 2) * 3
    if len(hits) != n:   # sem saber qual som e' qual a conta mentiria
        print(f'(ataque: o gravador ouviu {len(hits)} sons de {n}; rodada fora)')
        return {}
    out = {'ataque: ' + ev: [] for ev in ATAQUES}
    for i, t in list(enumerate(hits))[6:]:   # (os 2 primeiros de cada so' formam a media e o pico do detector)
        q = M.quadros(t - 0.03, t + 0.3)
        v = q['c'][:, i % 3] > 200
        if v.any():
            out['ataque: ' + ATAQUES[i % 3]].append((q['t'][np.argmax(v)] - t) * 1e3)
    return out


CAMN = {'file': 'webcam:/dev/medir', 'opacity': 1.0, 'id': 'c1'}


def m_camera(M):
    M.mesa([CAMN, Q.saida('@c1')])
    time.sleep(3.0)
    t0 = time.monotonic()
    time.sleep(8.0)
    q = M.quadros(t0, t0 + 8.0)
    ent = np.array([[float(v) for v in ln.split()] for ln in open(M.cam) if ln.count(' ') == 1])
    lat, seen, shown = [], None, 0
    for t, c in zip(q['t'], q['c'][:, 1].astype(int)):
        k = int(round((c - 8) / 16))
        if k == seen or not 0 <= k < 15 or abs(c - 8 - 16 * k) > 4:
            continue
        seen = k
        e = ent[(ent[:, 0] % 15 == k) & (ent[:, 1] < t) & (ent[:, 1] > t - 0.24)]
        if len(e):
            lat.append((t - e[-1, 1]) * 1e3)
            shown += 1
    return {'camera: quadro -> flip': lat, 'camera: quadros que aparecem /s': [shown / 8.0]}


def m_troca(M):
    key, novo = [], []
    preto = []
    M.mesa([dict(IMG('va.mp4', 's1')), Q.saida('@s1')])
    time.sleep(3.0)
    for i in range(CENAS_N['troca']):
        ch, f = (1, 'default/vb.mp4') if i % 2 == 0 else (0, 'default/va.mp4')
        t0 = time.monotonic()
        M.n.post('/grid', {'op': 'src_set', 'id': 's1', 'file': f, 'now': 1})
        time.sleep(2.5)
        q = M.quadros(t0, t0 + 2.5)
        ok = q['c'][:, ch] > 150
        if ok.any():
            novo.append((q['t'][np.argmax(ok)] - t0) * 1e3)
        d = np.diff(q['t'], append=q['t'][-1])
        preto.append(float(d[q['c'].max(axis=1) < 40].sum()) * 1e3)
    return {'troca de fonte: pedido -> novo': novo, 'troca de fonte: tela preta': preto}


def m_go(M):
    """duas cenas, cada uma com o seu video; corte seco (a transicao esconderia a hora do 1o quadro). No fim, uma troca COM
    transicao: passados 3 s dela, o video da cena que saiu ainda gasta?"""
    for nome, f in (('ga', 'va.mp4'), ('gb', 'vb.mp4')):
        M.mesa([dict(IMG(f, 's' + nome)), Q.saida('@s' + nome)])
        time.sleep(1.0)
        M.n.post('/scene-new', {'name': nome})
        M.n.post('/scene-transition', {'name': nome, 'transition': 'none'})
    time.sleep(1.5)

    def gasto(seg=2.0):
        k0, t0 = {p: cpu(p) for p in filhos(M.n.p.pid)}, time.monotonic()
        time.sleep(seg)
        return sum(max(0.0, cpu(p) - v) for p, v in k0.items()) / (time.monotonic() - t0) * 100
    so, marcada, novo, preto = [gasto()], [], [], []
    for i in range(6):
        ch, nome = ((0, 'ga'), (1, 'gb'))[i % 2]
        M.n.post('/cue', {'name': nome})
        time.sleep(1.5)
        marcada.append(gasto())
        t0 = time.monotonic()
        M.n.post('/cue', {'take': 1})
        time.sleep(1.5)
        q = M.quadros(t0, t0 + 1.5)
        ok = q['c'][:, ch] > 150
        if ok.any():
            novo.append((q['t'][np.argmax(ok)] - t0) * 1e3)
        d = np.diff(q['t'], append=q['t'][-1])
        preto.append(float(d[q['c'].max(axis=1) < 40].sum()) * 1e3)
    M.n.post('/scene-transition', {'name': 'ga', 'transition': 'dip_black.glsl'})
    M.n.post('/cue', {'name': 'ga'})
    time.sleep(1.5)
    M.n.post('/cue', {'take': 1})
    time.sleep(4.0)
    return {'go: CPU dos ffmpeg, so a cena no ar %': so, 'go: CPU dos ffmpeg com a PROXIMA marcada %': marcada, 'go: pedido -> video novo': novo,
            'go: tela preta': preto, 'go: CPU dos ffmpeg depois da transicao %': [gasto()]}


def _carga(M, seg, nome):
    P = M.n.p.pid
    f0 = filhos(P)
    c0, k0, t0 = cpu(P), {p: cpu(p) for p in f0}, time.monotonic()
    time.sleep(seg)
    t1 = time.monotonic()
    k1 = {p: cpu(p) for p in filhos(P)}
    cam = {p for p in k1 if 'v4l2' in open(f'/proc/{p}/cmdline').read()}   # a camera de mentira nao e' do app
    q = M.quadros(t0, t1)
    d = np.diff(q['t']) * 1e3
    return {nome + ': fps': [len(q) / (t1 - t0)], nome + ': intervalo p95 ms': [float(np.percentile(d, 95))], nome + ': tremido (desvio) ms': [float(d.std())],
            nome + ': quadros perdidos %': [float((d > 1.5 * np.median(d)).mean() * 100)],
            nome + ': CPU do motor %': [(cpu(P) - c0) / (t1 - t0) * 100],
            nome + ': CPU dos ffmpeg %': [sum(max(0.0, v - k0.get(p, 0.0)) for p, v in k1.items() if p not in cam) / (t1 - t0) * 100]}


def m_carga(M):
    M.mesa([CAMN, IMG('g1.mp4', 's1'), IMG('g2.mp4', 's2'), Q.saida('@s1', {'from': '@s2', 'opacity': 0.5, 'blend': 'tela'}, {'from': '@c1', 'opacity': 0.5})],
           {'default/g1.mp4': {'shaders': [Q.atomo('Espelhar', 'x1', modo=0.5), Q.atomo('Matiz', 'x2', giro=0.3)]},
            'default/g2.mp4': {'shaders': [Q.atomo('Ruido', 'v1', tamanho=0.6), Q.atomo('Feedback', 'v2', rastro=0.6)]}})
    time.sleep(3.0)
    return _carga(M, 8.0, 'carga')


def m_parada(M):
    """a cena do show: SO' a camera no ar; a bandeja dela (cena de antes de 12-16) tem 3 videos que nao aparecem"""
    M.mesa([dict(CAMN, tray=['default/va.mp4', 'default/g1.mp4', 'default/g2.mp4', CAMN['file']]), Q.saida('@c1')])
    time.sleep(4.0)
    return _carga(M, 8.0, 'so a camera')


def mede(rev, med, quais, som):
    M = Motor(rev, med, som)
    out = {}
    try:
        time.sleep(2.0)
        for c in quais:
            if c in ('som', 'ataque') and not som:
                continue
            out.update(globals()['m_' + c](M))
    finally:
        M.fecha()
    return out


def linha(v):
    if not v:
        return 'sem medida'
    if len(v) == 1:
        return f'{v[0]:7.1f}'
    return f'mediana {statistics.median(v):6.1f}   media {statistics.mean(v):6.1f}   p95 {float(np.percentile(v, 95)):6.1f}   pior {max(v):6.1f}   ({len(v)})'


def main():
    a, rev, vezes, js, quais = sys.argv[1:], None, 1, None, []
    while a:
        x = a.pop(0)
        if x == '--contra':
            rev = a.pop(0)
        elif x == '--vezes':
            vezes = int(a.pop(0))
        elif x == '--json':
            js = a.pop(0)
        elif x in ALL:
            quais.append(x)
        else:
            raise SystemExit(f'nao conheco {x!r}: ' + ' '.join(ALL))
    quais = quais or list(ALL)
    med = tempfile.mkdtemp(prefix='prisma-atraso-midia-')
    midia(med)
    mod = None
    som = {'som', 'ataque'} & set(quais)
    if som and shutil.which('pactl'):
        r = subprocess.run(['pactl', 'load-module', 'module-null-sink', f'sink_name={SINK}', 'sink_properties=device.description=prisma-medir'], capture_output=True, text=True)
        mod = r.stdout.strip() if r.returncode == 0 else None
    if som and not mod:
        print('(sem pactl / sink nulo: o caminho do som fica de fora)')
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))   # o finally solta o sink
    res = {}
    try:
        for i in range(vezes):
            lados = [('antes', rev), ('agora', None)] if rev else [('agora', None)]
            for nome, r in (lados if i % 2 == 0 else lados[::-1]):
                for k, v in mede(r, med, quais, bool(mod)).items():
                    res.setdefault(k, {}).setdefault(nome, []).extend(v)
                print(f'  rodada {i + 1}/{vezes} {nome} ok', flush=True)
    finally:
        if mod:
            subprocess.run(['pactl', 'unload-module', mod])
        shutil.rmtree(med, ignore_errors=True)
    for k, d in res.items():
        print(k)
        for nome in ('antes', 'agora'):
            if nome in d:
                print(f'    {nome}  {linha(d[nome])}')
    if js:
        json.dump(res, open(js, 'w'))


if __name__ == '__main__':
    main()
