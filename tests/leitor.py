"""O LEITOR das fontes sem GL e sem camera: o native_synth._pool_reader DE VERDADE (a thread que le o ffmpeg de cada
camera/video e reabre o que cai) com o _spawn_ffmpeg trocado por um processo falso, e FRAME_SIZE / READER_STALL_S
encolhidos pra caber em segundos.

Por que: camera que cai no meio do show e' o caminho menos exercitado do app e o que mais custa (tela travada). Cada
modo de falha do ffmpeg vira um teste: entrega normal, morre, trava, frame curto, meio frame e trava, spawn que levanta.

    .venv/bin/python tests/leitor.py            # roda tudo; sai 1 se algum falhar
    .venv/bin/python tests/leitor.py trava args # so' os que tem essas palavras no nome
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
TMP = tempfile.mkdtemp(prefix='prisma-leitor-')
shutil.copyfile(os.path.join(SRC, 'tuning.py'), os.path.join(TMP, 'tuning.py'))
sys.path[:0] = [TMP, SRC]   # o `tuning` que o native importa (e recarrega) e' a COPIA: o do repo nao e' tocado
import native_synth as ns   # noqa: E402  (so' importa: nao abre janela nem dash)
import plat                 # noqa: E402

N = 3000                    # "frame" de 3000 bytes (o de verdade tem 2,7 MB)
STALL = 0.6                 # READER_STALL_S encolhido
REAL_SPAWN = ns._spawn_ffmpeg

# o ffmpeg falso: cada frame = N bytes IGUAIS (1, 2, 3...) -> frame desalinhado aparece como bytes diferentes
FALSO = r'''
import os, sys, time
modo, n = sys.argv[1], int(sys.argv[2]) if sys.argv[2].isdigit() else 0
out = sys.stdout.buffer
def dorme(pai=os.getppid()):     # "trava": fica vivo sem mandar nada — mas nao sobrevive ao teste (orfao seguraria o terminal)
    while os.getppid() == pai:
        time.sleep(0.2)
def frame(i):
    out.write(bytes([i % 250 + 1]) * n); out.flush()
if modo == 'ok':
    i = 0
    while True:
        frame(i); i += 1; time.sleep(0.02)
elif modo == 'trava':            # 1 frame e para de mandar, vivo (camera em pane)
    frame(0); dorme()
elif modo == 'curto':            # meio frame e sai (ffmpeg morto no meio da escrita)
    out.write(b'\x07' * (n // 2)); out.flush()
elif modo == 'meio':             # 1 frame, MEIO frame e para de mandar, vivo
    frame(0); out.write(b'\x07' * (n // 2)); out.flush(); dorme()
elif modo == 'cai':              # entrega e cai (o cabo USB soltou)
    for i in range(5):
        frame(i); time.sleep(0.02)
elif modo == 'som':              # o parec falso: silencio em blocos de 1024 amostras
    while True:
        out.write(bytes(2048)); out.flush(); time.sleep(0.02)
elif modo == 'pedacos':          # o parec falso com o PCM de um arquivo, em pedacos tortos (como o PipeWire: ~941 amostras; e byte impar)
    pcm, i, k = open(sys.argv[2], 'rb').read(), 0, 0
    while i < len(pcm):
        m = (1882, 1881, 1883, 500, 3764, 5646)[k % 6]
        out.write(pcm[i:i + m]); out.flush(); i += m; k += 1; time.sleep(0.004)
    dorme()
# 'morre' = sai sem mandar nada
'''


class Roteiro:
    """_spawn_ffmpeg falso: cada abertura pega o proximo modo da lista (o ultimo repete). 'excecao' = levanta."""

    def __init__(self, *modos):
        self.modos, self.procs, self.t = list(modos), [], []

    def __call__(self, v, **kw):   # paced/ss/rev (roda-painel: tocar do ponto, inverter) nao mudam o roteiro
        modo = self.modos.pop(0) if len(self.modos) > 1 else self.modos[0]
        self.t.append(time.monotonic())
        if modo == 'excecao':
            raise OSError('spawn falso: o ffmpeg sumiu')
        p = subprocess.Popen([sys.executable, '-S', FALSO_PATH, modo, str(N)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.procs.append(p)
        return p


def leitor(*modos):
    """Uma entrada do _ovl/_pool com o leitor rodando (como o _sync_overlays cria) -> (entrada, roteiro)."""
    rot = ns._spawn_ffmpeg = Roteiro(*modos)
    v = {'mode': 'webcam', 'device': '/dev/falsa'}
    e = {'v': v, 'proc': rot(v), 'frame': None, 'win': (1, 1), 'run': True, 't': time.monotonic()}
    e['thr'] = threading.Thread(target=ns._pool_reader, args=(e,), daemon=True)
    e['thr'].start()
    return e, rot


def espera(cond, s=8.0):
    end = time.monotonic() + s
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def inteiro(e):
    """o frame entregue e' UM frame do falso (N bytes iguais): nada de pedaco de um colado no outro."""
    f = e['frame']
    return f is not None and len(f) == N and f.min() == f.max()


def para(e, rot):
    """e['run'] = False -> a thread sai e nenhum processo fica vivo."""
    e['run'] = False
    e['thr'].join(4.0)
    assert not e['thr'].is_alive(), 'a thread do leitor nao saiu com run = False'
    assert espera(lambda: all(p.poll() is not None for p in rot.procs), 3.0), 'sobrou ffmpeg vivo'


def t_entrega():
    e, rot = leitor('ok')
    assert espera(lambda: inteiro(e)), 'nenhum frame chegou'
    a = int(e['frame'][0])
    assert espera(lambda: inteiro(e) and int(e['frame'][0]) != a), 'o frame nao anda'
    assert time.monotonic() - e['t'] < 1.0 and e.get('fails', 0) == 0
    assert len(rot.procs) == 1, 'reabriu uma fonte que estava bem'
    para(e, rot)


def t_troca_camera():
    """Equipamento > Camera: mudar o nome gravado (CAM_NAME) fecha o ffmpeg da fonte e o leitor reabre sozinho; sem mudanca, ninguem e' tocado"""
    e, rot = leitor('ok', 'ok')
    antes = getattr(ns.tuning, 'CAM_NAME', None)
    try:
        assert espera(lambda: inteiro(e)), 'nenhum frame chegou'
        ns._watch_readers(); ns._watch_readers()
        time.sleep(0.3)
        assert len(rot.procs) == 1 and rot.procs[0].poll() is None, 'o vigia mexeu numa camera que ninguem trocou'
        ns.tuning.CAM_NAME = {'/dev/falsa': 'C922'}
        ns._watch_readers()
        assert espera(lambda: len(rot.procs) == 2 and inteiro(e)), 'trocou o nome e a fonte nao reabriu'
        assert rot.procs[0].poll() is not None, 'a camera de antes ficou presa'
    finally:
        ns.tuning.CAM_NAME = antes or {}
        para(e, rot)


def t_morre_backoff():
    e, rot = leitor('morre', 'morre', 'morre', 'morre', 'ok')
    assert espera(lambda: inteiro(e), 15.0), 'nao voltou depois de 4 quedas'
    gaps = [b - a for a, b in zip(rot.t, rot.t[1:])]
    for i, g in enumerate(gaps):   # espera antes de reabrir: 0,3 s dobrando (camera em pane nao leva rajada de aberturas)
        assert g >= 0.3 * 2 ** i - 0.05, f'backoff nao cresceu: {[round(x, 2) for x in gaps]}'
    assert espera(lambda: e.get('fails') == 0, 2.0), 'frame bom nao zerou o backoff'
    assert all(p.poll() is not None for p in rot.procs[:-1]), 'processo velho ficou vivo'
    para(e, rot)


def t_trava():
    e, rot = leitor('trava', 'ok')
    assert espera(lambda: inteiro(e)), 'o 1o frame nao chegou'
    t0 = time.monotonic()
    assert espera(lambda: len(rot.procs) == 2, STALL + 5.0), 'fonte travada nao foi reaberta'
    assert time.monotonic() - t0 >= STALL - 0.1, 'reabriu antes do prazo de travada'
    assert rot.procs[0].poll() is not None, 'o ffmpeg travado ficou vivo (segura a camera pra sempre)'
    a = int(e['frame'][0])
    assert espera(lambda: inteiro(e) and int(e['frame'][0]) != a), 'a fonte reaberta nao entrega'
    para(e, rot)


def t_frame_curto():
    e, rot = leitor('curto', 'ok')
    assert espera(lambda: len(rot.procs) == 2 and inteiro(e)), 'meio frame + fim: nao reabriu'
    assert rot.procs[0].poll() is not None
    para(e, rot)


def t_spawn_levanta():
    """reabrir a fonte LEVANTA (sem memoria pro fork, ffmpeg sumiu): a thread do leitor segue e tenta de novo."""
    e, rot = leitor('morre', 'excecao', 'excecao', 'ok')
    assert espera(lambda: inteiro(e), 10.0), 'o leitor morreu na excecao do spawn (a fonte nunca mais volta)'
    assert e['thr'].is_alive() and len(rot.t) == 4
    para(e, rot)


CAM = 'webcam:/dev/falsa'
CENA = [{'file': CAM, 'opacity': 1.0, 'id': 'c1'}, {'kind': 'out', 'id': 'o1', 'layers': [{'from': '@c1'}]}]


class VideoThread:
    """o video_thread DE VERDADE com a cena CENA (a camera como camada viva) e o ffmpeg falso do roteiro: a 1a abertura
    e' a fonte selecionada (fechada assim que a camada abre), as seguintes sao da camada."""

    def __init__(self, *modos):
        self.rot = ns._spawn_ffmpeg = Roteiro(*modos)

    def __enter__(self):
        ns.state['overlays'], ns.state['bindings'], ns.tuning.VIDEO_POOL, ns.MEDIA_DIR = CENA, {}, 0, TMP
        self.thr = threading.Thread(target=ns.video_thread, args=('webcam', None, '/dev/falsa'), daemon=True)
        self.thr.start()
        return self

    def __exit__(self, *exc):
        ns.running = False
        self.thr.join(6.0)
        ns.running, ns.state['overlays'] = True, []
        if exc[0] is None:
            assert not self.thr.is_alive(), 'o video_thread nao saiu'
            assert not ns._ovl and espera(lambda: all(p.poll() is not None for p in self.rot.procs), 3.0), 'sobrou fonte aberta ao sair'


def t_video_thread_levanta():
    """uma volta do video_thread que LEVANTA (aqui: abrir a camada viva) nao fecha as fontes nem mata a thread: antes o
    `finally` esvaziava o _ovl/_pool e a saida ficava sem fonte nenhuma ate' reabrir o app."""
    with VideoThread('ok', 'excecao', 'ok') as vt:
        assert espera(lambda: len(vt.rot.t) >= 2), 'o video_thread nao tentou abrir a camada'
        assert espera(lambda: CAM in ns._ovl and inteiro(ns._ovl[CAM]), 6.0), 'depois da volta com erro a camada nao abriu'
        assert vt.thr.is_alive()
        f = ns._ovl[CAM]['frame']
        assert espera(lambda: ns.state['frame'] is not f and len(ns.state['frame']) == N), 'a fonte selecionada nao segue a camada'


def t_meio_frame_trava():
    """o ffmpeg entrega MEIO frame e trava: o read do leitor bloqueia pra sempre (a deteccao de travada so' roda entre
    frames). O vigia (_watch_readers, a cada volta do video_thread) mata o ffmpeg preso e o leitor reabre."""
    with VideoThread('ok', 'meio', 'ok') as vt:
        assert espera(lambda: CAM in ns._ovl and inteiro(ns._ovl[CAM])), 'o 1o frame nao chegou'
        e = ns._ovl[CAM]
        assert espera(lambda: len(vt.rot.procs) == 3, STALL + 6.0), 'leitor PRESO no meio do frame: a fonte nunca reabriu'
        assert espera(lambda: vt.rot.procs[1].poll() is not None, 3.0), 'o ffmpeg preso ficou vivo (segura a camera)'
        a = int(e['frame'][0])
        assert espera(lambda: inteiro(e) and int(e['frame'][0]) != a), 'a fonte reaberta nao entrega'


def t_saude_sem_leitor():
    """fonte viva NA MISTURA sem leitor (o video_thread nao conseguiu abrir) aparece na saude; troca de cena (sem leitor
    por um instante) nao."""
    real, ns.SRC_STALE_S = ns.SRC_STALE_S, 0.3
    ns.state['overlays'], ns.state['bindings'], ns.MEDIA_DIR = CENA, {}, TMP
    try:
        ns._ovl.clear(); ns._no_reader.clear()
        assert ns._stale_sources() == [], 'acusou no 1o instante (toda troca de cena piscaria o aviso)'
        time.sleep(0.4)
        assert ns._stale_sources() == [CAM], ns._stale_sources()
        ns._ovl[CAM] = {'v': {'mode': 'webcam', 'device': '/dev/falsa'}, 't': time.monotonic()}
        assert ns._stale_sources() == [] and not ns._no_reader
        ns._ovl[CAM]['t'] -= 1.0
        assert ns._stale_sources() == ['/dev/falsa'], 'fonte com leitor e frame velho'
    finally:
        ns.SRC_STALE_S, ns.state['overlays'] = real, []
        ns._ovl.clear(); ns._no_reader.clear()


def t_para_no_backoff():
    e, rot = leitor('morre')
    assert espera(lambda: e.get('fails', 0) >= 3, 10.0)   # ja' esperando ~1,2 s
    t0 = time.monotonic()
    para(e, rot)
    assert time.monotonic() - t0 < 1.0, 'run = False ficou esperando o backoff inteiro'


def t_proxima_cena():
    """a PROXIMA marcada: o video dela abre e PARA no 1o quadro (nada de CPU); com o GO ele anda do ponto em que estava, sem reabrir,
    mesmo com a PROXIMA solta um instante antes de a cena nova entrar; quem ninguem mais usa fecha."""
    rot = ns._spawn_ffmpeg = Roteiro('ok')
    mid = lambda n: {'file': f'default/{n}.mp4', 'kind': 'video', 'name': n}
    real_it, guarda = ns._overlay_items, {k: ns.state.get(k) for k in ('scene_cue', 'scene_cue_sc', 'scene_cue_t', 'scene_pending', 'overlays', 'video')}
    no_ar = [mid('a')]
    ns._overlay_items = lambda chans=False, scene=None: [(m, 1.0) for m in (no_ar if scene is None else scene['itens'])]
    pa, pb = (ns._media_v(mid(n))['path'] for n in 'ab')
    try:
        ns.state.update(overlays=[], video={}, scene_from=None)
        ns._sync_overlays()
        assert set(ns._ovl) == {pa} and not ns._ovl[pa]['espera']
        ns.state.update(scene_cue='B', scene_cue_sc={'itens': [mid('b')], 'overlays': []}, scene_cue_t=time.monotonic())
        ns._sync_overlays()
        assert set(ns._ovl) == {pa}, 'a PROXIMA abriu na hora: o BANK passando por 5 cenas abriria 5 ffmpeg'
        time.sleep(ns.PROX_S + 0.05)
        ns._sync_overlays()
        b = ns._ovl[pb]
        assert b['espera'] and espera(lambda: b['frame'] is not None), 'o video da PROXIMA nao abriu'
        time.sleep(0.5)
        assert b['n'] == 1 and time.monotonic() - b['t'] < 0.3, ('esperando: so\' o 1o quadro, e nao conta como travado', b['n'])
        for k in ('scene_cue', 'scene_cue_sc', 'scene_cue_t'):   # GO: a PROXIMA some ANTES de a cena nova entrar na mesa
            ns.state.pop(k)
        assert ns._sync_overlays() is True and ns._ovl.get(pb) is b, 'o GO fechou o video que ia entrar'
        no_ar[:] = [mid('b')]
        ns._sync_overlays()
        assert ns._ovl[pb] is b and not b['espera'] and espera(lambda: b['n'] > 5, 2.0), 'no ar, o video nao andou'
        time.sleep(ns.SOLTA_S)
        assert ns._sync_overlays() is False and set(ns._ovl) == {pb}, 'o video da cena que saiu seguiu aberto'
        assert len(rot.procs) == 2, 'abriu video a mais'
    finally:
        ns._overlay_items = real_it
        for e in ns._ovl.values():
            e['run'] = False
        ns._ovl.clear()
        for k, v in guarda.items():
            ns.state.pop(k, None) if v is None else ns.state.__setitem__(k, v)
    assert espera(lambda: all(p.poll() is not None for p in rot.procs), 4.0), 'sobrou ffmpeg vivo'


def t_pre_camera():
    """(2026-12-21) a camera da PROXIMA so' abre com o PRE ligado (a previa pedida com src=pre), andando; o GO nao a fecha pra reabrir; saiu do
    PRE sem GO = fecha. O video com 🔊 dela tambem aparece no PRE."""
    rot = ns._spawn_ffmpeg = Roteiro('ok')
    cam, som = 'webcam:/dev/falsa', {'file': 'default/s.mp4', 'kind': 'video', 'name': 's'}
    real_it, guarda = ns._overlay_items, {k: ns.state.get(k) for k in ('scene_cue', 'scene_cue_sc', 'scene_cue_t', 'scene_pending', 'overlays', 'video', 'pre_want')}
    no_ar = []
    ns._overlay_items = lambda chans=False, scene=None: [(m, 1.0) for m in (no_ar if scene is None else scene['itens'])]
    ps = ns._media_v(som)['path']
    try:
        ns.state.update(overlays=[], video={}, scene_from=None, pre_want=0, scene_cue='B', scene_cue_t=time.monotonic() - 1.0,
                        scene_cue_sc={'itens': [cam, som], 'overlays': [{'file': som['file'], 'audio': 1}]})
        ns._sync_overlays()
        assert not ns._ovl, f'sem o PRE a camera (e o video com som) da PROXIMA fica fechada: {set(ns._ovl)}'
        ns._preview_frame('cue', 'pre')
        assert ns._falta_leitor(), 'ligou o PRE: falta a camera dela'
        ns._sync_overlays()
        e = ns._ovl[cam]
        assert set(ns._ovl) == {cam, ps} and not e['espera'] and espera(lambda: e['frame'] is not None and e['frame'][0] > 5, 2.0), 'no PRE a camera da PROXIMA anda na previa'
        for k in ('scene_cue', 'scene_cue_sc', 'scene_cue_t'):   # GO: a PROXIMA some um instante antes de a cena nova entrar
            ns.state.pop(k)
        assert ns._sync_overlays() is True and ns._ovl.get(cam) is e, 'o GO fechou a camera que ia entrar'
        no_ar[:] = [cam]; ns._sync_overlays()
        assert ns._ovl[cam] is e and not e['pre'] and len([p for p in rot.procs]) == 2, 'no ar: a mesma camera, sem reabrir'
        no_ar[:] = []; ns._sync_overlays()
        assert cam not in ns._ovl, 'a camera que saiu do ar fecha na hora (e\' exclusiva)'
    finally:
        ns._overlay_items = real_it
        for e in ns._ovl.values():
            e['run'] = False
        ns._ovl.clear()
        for k, v in guarda.items():
            ns.state.pop(k, None) if v is None else ns.state.__setitem__(k, v)
    assert espera(lambda: all(p.poll() is not None for p in rot.procs), 4.0), 'sobrou ffmpeg vivo'


def t_som_blocos():
    """o audio_thread le o som em pedacos e ESPIA entre os blocos: mesmo assim o Tempo recebe TODO bloco de 1024, em ordem, sem pular
    nem repetir (pular distorce o BPM), e cada bumbo sobe o contador de batidas UMA vez."""
    import numpy as np
    rate, rng = 44100, np.random.default_rng(5)
    x, t = rng.normal(0, 0.0005, 1024 * 300), np.arange(5000) / rate
    ons = list(range(1024 * 60 + 333, len(x) - 6000, 17011))
    for a in ons:
        x[a:a + 5000] += 0.85 * np.sin(2 * np.pi * 60 * t + 0.6) * np.exp(-t * 18)
    pcm = (np.clip(x, -1, 1) * 32767).astype('<i2')
    arq = os.path.join(TMP, 'som.pcm')
    pcm.tofile(arq)
    vistos, real_up, real_sp, espiadas = [], ns.ritmo.Tempo.update, ns._spawn_parec, []
    real_es = ns.ritmo.Kick.espia
    ns.ritmo.Tempo.update = lambda self, t_, sp: (vistos.append(np.array(sp)), real_up(self, t_, sp))[1]
    ns.ritmo.Kick.espia = lambda self, *a: (espiadas.append(1), real_es(self, *a))[1]
    ns._spawn_parec = lambda dev: subprocess.Popen([sys.executable, '-S', FALSO_PATH, 'pedacos', arq], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    ns.state['beats'] = 0.0
    thr = threading.Thread(target=ns.audio_thread, args=('falso',), daemon=True)
    try:
        thr.start()
        assert espera(lambda: len(vistos) >= 300, 15.0), f'so {len(vistos)} blocos de 300 chegaram no Tempo'
        bat = ns.state['beats']
    finally:
        ns.running = False
        thr.join(4.0)
        ns.running, ns.ritmo.Tempo.update, ns._spawn_parec, ns.ritmo.Kick.espia = True, real_up, real_sp, real_es
    assert not thr.is_alive(), 'o audio_thread nao saiu'
    w = np.hanning(1024)
    for i in range(300):
        esp = np.abs(np.fft.rfft(pcm[i * 1024:(i + 1) * 1024].astype(np.float32) / 32768.0 * w))
        assert np.allclose(vistos[i], esp, atol=1e-6), f'o bloco {i} que o Tempo recebeu nao e\' o {i}o bloco do som'
    assert len(espiadas) > 100, 'ninguem espiou entre os blocos'
    assert bat == len(ons), f'{len(ons)} bumbos viraram {bat:.0f} batidas'


class Audio:
    """o audio_thread DE VERDADE (e' ele que recarrega o tuning.py) com um parec falso; grava(txt, quando) regrava o
    tuning.py da pasta temporaria com o mtime `quando` (o reload olha so' o mtime)."""

    def __enter__(self):
        self.path = ns.TUNING_PATH = os.path.join(TMP, 'tuning.py')
        self.bom = open(self.path, encoding='utf-8').read()
        self.real, ns._spawn_parec = ns._spawn_parec, lambda dev: subprocess.Popen([sys.executable, '-S', FALSO_PATH, 'som', '0'], stdout=subprocess.PIPE,
                                                                              stderr=subprocess.DEVNULL)
        ns.state.pop('audio_t', None)
        self.thr = threading.Thread(target=ns.audio_thread, args=('falso',), daemon=True)
        self.thr.start()
        assert espera(lambda: ns.state.get('audio_t')), 'o audio_thread nao comecou a ler'
        return self

    def grava(self, txt, quando):
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write(txt)
        os.utime(self.path, (quando, quando))

    def __exit__(self, *exc):
        ns.running = False
        self.thr.join(4.0)
        ns.running, ns._spawn_parec = True, self.real
        self.grava(self.bom, time.time())
        assert not self.thr.is_alive(), 'o audio_thread nao saiu'


def t_tuning_quebrado():
    """tuning.py que nao executa (edicao a mao errada no meio do show): o audio_thread segue vivo com o tuning antigo
    e volta a recarregar quando o arquivo e' consertado. Antes: a thread morria — som, tempo e hot-reload ate' fechar."""
    with Audio() as a:
        antes = ns.tuning.SMOOTHING
        a.grava(a.bom + '\nSMOOTHING = 0.5\nISTO NAO E PYTHON(\n', time.time() + 10)
        time.sleep(1.0)
        assert a.thr.is_alive(), 'tuning.py quebrado matou o audio_thread'
        assert time.monotonic() - ns.state['audio_t'] < 0.5, 'o audio parou de ser lido'
        assert ns.tuning.SMOOTHING == antes, 'o tuning quebrado entrou pela metade'
        a.grava(a.bom + '\nSMOOTHING = 0.5\n', time.time() + 20)
        assert espera(lambda: ns.tuning.SMOOTHING == 0.5, 3.0), 'consertado, o tuning.py nao recarregou'


def t_tuning_mesmo_segundo():
    """o dash grava o tuning.py 2x no MESMO SEGUNDO com o MESMO TAMANHO ("on": 0 -> 1, knob 0.25 -> 0.75): o native tem
    que ficar com o 2o valor. Antes: o reload reaproveitava o .pyc do 1o (o cache do Python confere so' segundo + tamanho)."""
    with Audio() as a:
        seg = int(time.time()) + 40
        for i in range(6):   # vai e volta: cada gravacao no mesmo segundo, mesmo tamanho, mtime diferente
            v = (0.25, 0.75)[i % 2]
            a.grava(a.bom + f'\nSMOOTHING = {v}\n', seg + 0.1 * (i + 1))
            assert espera(lambda: ns.tuning.SMOOTHING == v, 2.0), \
                f'gravacao {i + 1}: o arquivo diz {v} e o native ficou com {ns.tuning.SMOOTHING} (o .pyc velho)'


class _Popen:   # grava o comando em vez de abrir o ffmpeg
    cmds = []

    def __init__(self, cmd, **kw):
        _Popen.cmds.append(list(cmd))

    def poll(self):
        return None


def cmd_de(v):
    """o comando que o _spawn_ffmpeg DE VERDADE monta pra `v` (do 'ffmpeg' em diante: sem o setpriv do plat.child_cmd)."""
    real = subprocess.Popen, ns._cam_preset, ns._probe_dims, plat.cam_modes, plat.hw_decode
    _Popen.cmds = []
    subprocess.Popen, ns._cam_preset, ns._probe_dims = _Popen, (lambda *a: None), (lambda p: (1920, 1080))
    plat.cam_modes, plat.hw_decode = (lambda d: [(640, 480, 30.0), (1280, 720, 60.0), (1920, 1080, 30.0)]), (lambda s, vf, key=None: ([], vf))
    try:
        REAL_SPAWN(v)
    finally:
        subprocess.Popen, ns._cam_preset, ns._probe_dims, plat.cam_modes, plat.hw_decode = real
    cmd = _Popen.cmds[-1]
    return cmd[cmd.index('ffmpeg'):]


def tem(cmd, *seq):
    return any(cmd[i:i + len(seq)] == list(seq) for i in range(len(cmd)))


def t_args():
    w, h = ns.WIDTH, ns.HEIGHT
    saida = ['-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    c = cmd_de({'mode': 'webcam', 'device': '/dev/video7', 'region': None, 'fit': 'fill'})
    assert c[-5:] == saida and tem(c, *plat.FFMPEG_SIG), c
    assert tem(c, '-vf', f'scale={w}:{h},setsar=1'), c
    if not plat.IS_WIN:   # MJPEG no menor tamanho que cobre a textura, a 60 (USB 2.0 so' leva 720p60 comprimido)
        mw, mh, _ = plat.pick_cam_mode([(640, 480, 30.0), (1280, 720, 60.0), (1920, 1080, 30.0)], w, h)
        assert tem(c, '-f', 'v4l2', '-input_format', 'mjpeg', '-framerate', '60', '-video_size', f'{mw}x{mh}', '-i', '/dev/video7'), c
    c = cmd_de({'mode': 'media', 'media_kind': 'video', 'path': '/x/a.mp4', 'fit': 'fill'})
    assert c[-5:] == saida and tem(c, '-stream_loop', '-1', '-re') and tem(c, '-i', '/x/a.mp4') and tem(c, '-r', '30'), c
    vf = c[c.index('-vf') + 1]
    assert vf.startswith(f'fps=30,scale={w}:{h}:flags=area'), vf   # 30 fps ANTES de escalar
    c = cmd_de({'mode': 'media', 'media_kind': 'image', 'path': '/x/a.png', 'fit': 'fill'})
    assert c[-5:] == saida and tem(c, '-loop', '1') and tem(c, '-i', '/x/a.png'), c
    r = {'name': 'eDP-1', 'w': 1920, 'h': 1080, 'x': 0, 'y': 0}
    c = cmd_de({'mode': 'screen', 'region': r, 'fit': 'fill'})
    assert c[-5:] == saida and tem(c, *plat.screen_input_args(r)), c


def t_camera_pelo_nome_args():
    """CAM_NAME: a fonte que a cena chama de /dev/video0 abre a camera com aquele NOME, onde ela estiver; outra camera
    da cena nao e' sequestrada; camera ausente NAO cai no /dev/video0 (seria a webcam do notebook no telao)."""
    real, onde = plat.find_cam, {'C922': '/dev/video4'}
    plat.find_cam = lambda nome: onde.get(nome)
    dev = lambda d: (lambda c: c[c.index('-i') + 1])(cmd_de({'mode': 'webcam', 'device': d, 'region': None, 'fit': 'fill'}))
    try:
        assert dev('/dev/video0') == '/dev/video0', 'sem CAM_NAME = o caminho da cena, como sempre'
        ns.tuning.CAM_NAME = {'/dev/video0': 'C922'}
        assert dev('/dev/video0') == '/dev/video4', 'a fonte com nome abre a camera onde ela esta\''
        assert dev('/dev/video2') == '/dev/video2', 'a 2a camera da cena foi sequestrada pelo nome'
        onde.clear()
        assert dev('/dev/video0') not in ('/dev/video0', '/dev/video4'), 'camera ausente abriu outra no lugar'
        ns.tuning.CAM_NAME, onde['C922'] = 'C922', '/dev/video6'   # so' o nome = a fonte da camera padrao
        assert dev(plat.default_cam()) == '/dev/video6' and dev('/dev/video2') == '/dev/video2'
    finally:
        plat.find_cam = real
        del ns.tuning.CAM_NAME


def t_camera_volta_com_outro_numero():
    """o cabo USB cai e a camera volta em OUTRO /dev/videoN: o leitor reabre pelo NOME e a reencontra; enquanto ela
    esta' fora, nunca abre o caminho da cena (/dev/video0 = a webcam do notebook)."""
    onde, abertos = {'C922': '/dev/video2'}, []
    real = plat.find_cam, plat.child_cmd, plat.cam_modes, ns._cam_preset

    def child(cmd):   # o ffmpeg falso, pelo device que o _spawn_ffmpeg DE VERDADE escolheu
        d = cmd[cmd.index('-i') + 1]
        abertos.append(d)
        modo = {'/dev/video2': 'cai', '/dev/video4': 'ok', '/dev/video0': 'ok'}.get(d, 'morre')
        return [sys.executable, '-S', FALSO_PATH, modo, str(N)]
    plat.find_cam, plat.child_cmd, plat.cam_modes, ns._cam_preset = (lambda n: onde.get(n)), child, (lambda d: []), (lambda *a: None)
    ns.tuning.CAM_NAME = {'/dev/video0': 'C922'}
    v = {'mode': 'webcam', 'device': '/dev/video0', 'region': None, 'fit': 'fill'}
    e = {'v': v, 'proc': ns._spawn_ffmpeg(v), 'frame': None, 'win': (1, 1), 'run': True, 't': time.monotonic()}
    e['thr'] = threading.Thread(target=ns._pool_reader, args=(e,), daemon=True)
    try:
        onde.clear()                     # a camera some antes de o leitor reabrir
        e['thr'].start()
        assert espera(lambda: inteiro(e)), 'a camera no 1o numero nao entregou'
        assert espera(lambda: len(abertos) >= 3, 6.0), 'o leitor nao tentou reabrir a camera que caiu'
        onde['C922'] = '/dev/video4'     # replugada: outro numero
        assert espera(lambda: abertos[-1] == '/dev/video4' and inteiro(e) and time.monotonic() - e['t'] < 0.3, 8.0), \
            f'a camera voltou em /dev/video4 e o leitor nao a reencontrou: {abertos}'
        assert '/dev/video0' not in abertos, f'com a camera fora, abriu o caminho da cena (outra camera): {abertos}'
        assert abertos[0] == '/dev/video2', abertos
    finally:
        e['run'] = False
        e['thr'].join(4.0)
        plat.find_cam, plat.child_cmd, plat.cam_modes, ns._cam_preset = real
        del ns.tuning.CAM_NAME
    assert not e['thr'].is_alive()


def mesa(b_off):
    """duas fontes num mixer ligado na saida; a 2a com a entrada desligada ou nao (so' o CABO muda, a lista de fontes nao)."""
    return [{'file': 'webcam:/dev/falsaA', 'opacity': 1.0, 'id': 'fa'}, {'file': 'webcam:/dev/falsaB', 'opacity': 1.0, 'id': 'fb'},
            {'kind': 'mix', 'id': 'm1', 'jacks': 4, 'layers': [{'from': '@fa', 'slot': 0}, dict({'from': '@fb', 'slot': 1}, **({'off': 1} if b_off else {}))]},
            {'kind': 'out', 'id': 'o1', 'layers': [{'from': '@m1'}]}]


def com_video_thread(fn):
    """o video_thread DE VERDADE rodando com o ffmpeg falso; fn() faz o show."""
    ns._spawn_ffmpeg = Roteiro('ok')
    antes = {k: ns.state.get(k) for k in ('overlays', 'bindings', 'pool', 'video', 'video_id')}
    ns.state.update(overlays=mesa(True), bindings={}, pool=None)
    ns.running = True
    t = threading.Thread(target=ns.video_thread, args=('webcam', None, '/dev/falsaA'), daemon=True)
    t.start()
    try:
        fn()
    finally:
        ns.running = False
        t.join(5.0)
        ns.running = True
        ns.state.update(antes)
    assert not t.is_alive(), 'o video_thread nao terminou'


def t_entrada_religada_abre_a_fonte():
    """(2026-12-18) entrada do mixer desligada quando a mesa foi conferida -> a fonte sem leitor; RELIGADA, ela tem que abrir (antes so'
    uma mudanca na LISTA de fontes conferia de novo: o video ficava parado/preto ate' trocar de cena ou reabrir o app)."""
    A, B = 'webcam:/dev/falsaA', 'webcam:/dev/falsaB'

    def show():
        assert espera(lambda: A in ns._ovl and inteiro(ns._ovl[A])), 'a fonte ligada nao abriu'
        assert B not in ns._ovl, 'a fonte de entrada desligada nao precisa de leitor'
        ns.state['overlays'] = mesa(False)
        assert espera(lambda: B in ns._ovl and inteiro(ns._ovl[B]), 3.0), 'religou a entrada do mixer e a fonte ficou SEM leitor'
        ea, eb = ns._ovl[A], ns._ovl[B]
        n = len(ns._spawn_ffmpeg.procs)
        ns.state['overlays'] = mesa(True)      # desligar ao vivo nao fecha (religar volta na hora, sem recomecar)
        time.sleep(0.5)
        ns.state['overlays'] = mesa(False)
        time.sleep(0.5)
        assert ns._ovl.get(A) is ea and ns._ovl.get(B) is eb and len(ns._spawn_ffmpeg.procs) == n, 'reabriu fonte a toa'
    com_video_thread(show)


def t_leitor_que_morreu_renasce():
    """a thread do leitor acabou por um erro com a fonte na mesa: o quadro congelava pra sempre; agora outra assume."""
    A = 'webcam:/dev/falsaA'

    def show():
        assert espera(lambda: A in ns._ovl and inteiro(ns._ovl[A])), 'a fonte nao abriu'
        e = ns._ovl[A]
        e['proc'] = None                       # o proximo uso levanta: a thread morre
        assert espera(lambda: not e['thr'].is_alive(), 2.0), 'o leitor devia ter morrido'
        assert espera(lambda: ns._ovl.get(A) not in (None, e) and inteiro(ns._ovl[A]), 4.0), 'o leitor morreu e ninguem assumiu: imagem congelada'
        assert e not in ns._readers, 'o leitor morto seguiu na lista do vigia'
    com_video_thread(show)


def main():
    global FALSO_PATH
    FALSO_PATH = os.path.join(TMP, 'falso.py')
    with open(FALSO_PATH, 'w') as f:
        f.write(FALSO)
    ns.FRAME_SIZE, ns.READER_STALL_S = N, STALL
    words = sys.argv[1:]
    tests = [(k[2:], v) for k, v in globals().items() if k.startswith('t_') and callable(v)
             and (not words or any(w in k for w in words))]
    fails = []
    for name, fn in tests:
        t0 = time.monotonic()
        try:
            fn()
            print(f'ok     {name}  ({time.monotonic() - t0:.1f} s)')
        except AssertionError as e:
            fails.append(name)
            print(f'FALHOU {name}: {e}')
        finally:
            ns._spawn_ffmpeg = REAL_SPAWN
    print(f'leitor: {len(tests) - len(fails)}/{len(tests)} ok' + (f' — FALHOU: {", ".join(fails)}' if fails else ''))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
