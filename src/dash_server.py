"""Servidor do dashboard HTML — substitui (em paralelo) os dashes de terminal por uma
pagina interativa. Stdlib pura: http.server + SSE, sem dependencia nova.

Duas direcoes:
  - numeros SAINDO  : GET /events  -> stream text/event-stream com o `state` do synth
  - knobs ENTRANDO  : POST /knob   -> reescreve a linha em tuning.py; o hot-reload por
                      mtime do audio_thread aplica em <=1 chunk (~23ms), sem code path novo

O write-back e literalmente "editar tuning.py como o Paulo edita, so que por slider" — por
isso a posicao do knob persiste entre execucoes de graca. MIDI/potenciometro fisico depois
e so mais um chamador de set_knob().
"""
import ast
import atexit
import collections
import copy
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import dash_data  # parse_fx_manifest (mesma pasta src/)
import plat       # Linux x Windows (saidas, navegador, sair)
import luzes      # luzes: procurar na rede (Art-Net/WLED)
import arquivo_cenas   # o arquivo .prisma (todas as cenas)
import copias     # o arquivo do painel (do lado do tuning.py) e as copias de seguranca

_HERE = os.path.dirname(os.path.abspath(__file__))          # src/
_ROOT = os.path.dirname(_HERE)                              # raiz do repo
_HTML5 = os.path.join(_ROOT, 'dash5.html')                   # v5 (canvas de caixas de atomos + SAIDA), /v5
_FAVICON = os.path.join(_ROOT, 'favicon.png')  # copia do de paulocremas.github.io
_SHADERS = os.path.join(_ROOT, 'shaders')                   # image.frag + presets/*.frag
_MEDIA = os.path.join(_ROOT, 'media')                       # galeria da aba Visuais (imgs/videos)
_TRANS = os.path.join(_ROOT, 'transitions')                 # galeria "Transições": *.glsl
_RECIPES = os.path.join(_SHADERS, 'receitas')               # RECEITAS (dash v5): cada clássico refeito em átomos + controladores
_DEFAULT_TUNING = os.path.join(_HERE, 'tuning.py')

# knobs "ao vivo" — os fixos que controlam a DINAMICA (ver explicacao no README/CLAUDE.md).
# min/max = trilho do slider e clamp do POST; step so afeta o slider. group = secao na UI.
# popup: knob que sai da lista "Knobs" geral e vai pro popup "engrenagem" daquele alvo
# (kick / amp). Sem popup = fica na lista geral (globais + escalas).
KNOBS = [
    {"name": "KICK_THRESHOLD",      "min": 1.0,  "max": 3.0,    "step": 0.05,   "group": "kick", "popup": "kick", "label": "threshold (x baseline)"},
    {"name": "KICK_DECAY",          "min": 0.5,  "max": 0.99,   "step": 0.01,   "group": "kick", "popup": "kick", "label": "decay fixo (antes da 1a batida)"},
    {"name": "KICK_WARMUP_CHUNKS",  "min": 0,    "max": 80,     "step": 1,      "group": "kick", "popup": "kick", "label": "aquecimento (chunks mudos no boot)", "int": True},
    {"name": "KICK_FADE_FLOOR",     "min": 0.01, "max": 0.3,    "step": 0.01,   "group": "kick", "popup": "kick", "label": "'apagado' abaixo de"},
    {"name": "KICK_DECAY_FRACTION", "min": 0.3,  "max": 1.0,    "step": 0.05,   "group": "kick", "popup": "kick", "label": "pulso / intervalo"},
    {"name": "KICK_DECAY_MIN",      "min": 0.3,  "max": 0.9,    "step": 0.01,   "group": "kick", "popup": "kick", "label": "decay min (rapido)"},
    {"name": "KICK_DECAY_MAX",      "min": 0.8,  "max": 0.99,   "step": 0.01,   "group": "kick", "popup": "kick", "label": "decay max (lento)"},
    {"name": "AMP_SCALE",           "min": 0.5,  "max": 20.0,   "step": 0.5,    "group": "amp",  "popup": "amp",  "label": "ganho (RMS x isto, teto 1.0)"},
    {"name": "AMP_SMOOTHING",       "min": 0.5,  "max": 0.99,   "step": 0.01,   "group": "amp",  "popup": "amp",  "label": "release (perto de 1 = lento)"},
    {"name": "AMP_ATTACK_RATIO",    "min": 0.05, "max": 1.0,    "step": 0.05,   "group": "amp",  "popup": "amp",  "label": "attack / release (1 = sem soco)"},
    {"name": "ATTACK_RATIO",        "min": 0.05, "max": 1.0,    "step": 0.05,   "group": "smooth",   "label": "attack / release global (bass/mid/treble)"},
    {"name": "SMOOTHING",           "min": 0.5,  "max": 0.99,   "step": 0.01,   "group": "smooth",   "label": "release global (bass/mid/treble + espectro)"},
    {"name": "PEAK_DECAY",          "min": 0.99, "max": 0.9999, "step": 0.0001, "group": "autogain", "label": "memoria do teto (auto-gain da imagem)"},
    {"name": "BASS_SCALE",          "min": 0.01, "max": 1.0,    "step": 0.01,   "group": "scale",    "label": "bass x"},
    {"name": "MID_SCALE",           "min": 0.5,  "max": 20.0,   "step": 0.5,    "group": "scale",    "label": "mid x"},
    {"name": "TREBLE_SCALE",        "min": 1.0,  "max": 80.0,   "step": 1.0,    "group": "scale",    "label": "treble x"},
    {"name": "BASS_MID_HZ",         "min": 50,   "max": 500,    "step": 10,     "group": "scale",    "label": "corte bass|mid (Hz)",    "int": True},
    {"name": "MID_TREBLE_HZ",       "min": 1000, "max": 8000,   "step": 100,    "group": "scale",    "label": "corte mid|treble (Hz)",  "int": True},
]
_SPEC = {k["name"]: k for k in KNOBS}

# range de mixagem das 8 faixas finas — editado pela secao "Ranges das faixas" do dash (nao e
# um knob-slider comum, e um endpoint proprio /bands que reescreve o bloco FREQ_BAND_HZ inteiro).
_BAND_NAMES = ['Sub-bass', 'Low-mid', 'Midrange', 'High-mid', 'Presence', 'Treble', 'Brilliance', 'Air']
_HZ_MIN, _HZ_MAX = 20, 20000
_MAX_CHAN = 8  # teto (nao tamanho fixo) — tuning.CHANNELS e lista livre, add/remove no dash
# SOBREVIVE AO HOT-RELOAD (fase 5, stress): o native recarrega este arquivo (importlib.reload) quando ele muda no disco — com o app
# aberto, toda ENTREGA faz isso. O reload re-executa o modulo no MESMO dicionario: o que esta' abaixo com _fica(...) continua o que
# era (antes: revisao voltava a 0 e o historico da MESCLA sumia -> as abas achavam todo SSE "velho" e a lista inteira de uma aba
# desfazia a da outra; as travas novas nao seguravam quem estava com a velha; a gravacao pendente da grade se perdia).
def _fica(nome, novo):
    return globals()[nome] if nome in globals() else novo


_knob_lock = _fica('_knob_lock', threading.Lock())  # serializa read-modify-write do tuning.py (set_knob + set_band_ranges)

_state = _fica('_state', {})
_tuning = _fica('_tuning', None)
_cfg = _fica('_cfg', {'is_running': lambda: True, 'audio_source': '', 'video_mode': '', 'tuning_path': _DEFAULT_TUNING,
                      'on_inputs': None, 'on_set_input': None, 'on_set_output': None})  # callbacks (native_synth); o tuning_path do start() fica


def _write_atomic(path, text):
    """Grava o tuning.py de uma vez (temporario + os.replace): o native recarrega o arquivo pelo
    mtime a qualquer momento, e com open('w') ele podia ler o arquivo truncado pela metade.
    fsync antes do replace: PC que cai (driver de video, energia) logo depois deixava o tuning.py
    do tamanho certo mas cheio de bytes nulos (Windows/NTFS) -> app nao abria."""
    tmp = f'{path}.{os.getpid()}.{threading.get_ident()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    if hasattr(os, 'O_DIRECTORY'):   # (fase 3) fsync da PASTA: sem ele a entrada nova pode sumir num crash (POSIX; o Windows nao tem)
        try:
            fd = os.open(os.path.dirname(os.path.abspath(path)), os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            pass


# O QUE ESTE APP GRAVOU (2026-12-18, "uma cena gravada com a mesa de outra"): o motor relia o tuning.py (importlib.reload) a cada gravacao,
# inclusive as NOSSAS, que o _tx ja' pos no modulo. Relendo no meio de uma troca de cena, o nome da cena no ar voltava ao anterior com a mesa
# nova ja' posta, e o auto-save gravava a mesa nova dentro da cena velha. Agora so' relê quem veio DE FORA (editado a mao, backup de volta).
_meu = _fica('_meu', {'disco': None, 'indo': None})   # o texto NOSSO que esta' no disco, e o que o _tx esta' acabando de por la'
# O QUE SO' ESTA' AO VIVO (save=False: arrasto, fader do MIDI ainda sem o "soltou"): nomes do tuning.py a gravar ao fechar (grava_ao_fechar)
_vivo = _fica('_vivo', set())


def tuning_e_meu(path):
    """o motor, ao abrir: o modulo tuning E' este arquivo"""
    with open(path, encoding='utf-8') as f:
        _meu['disco'] = f.read()


def le_tuning(path, reler):
    """o tuning.py mudou no disco: chama `reler()` so' se a mudanca veio de FORA deste app. -> releu?"""
    s = None
    for _ in range(5):
        with open(path, encoding='utf-8') as f:
            novo = f.read()
        if novo in (_meu['disco'], _meu['indo']):
            return False
        if novo == s:
            break   # (2 leituras iguais e nao e' nosso: nao era uma gravacao nossa passando no meio da conta)
        s = novo
    reler()
    _meu['disco'] = s   # (se o reler falhou, nao chega aqui: o arquivo continua "de fora")
    return True


def _limpa_tmp(path, idade=60):
    """(fase 5, stress: kill -9 no meio da gravacao) o temporario do _write_atomic ({path}.{pid}.{thread}.tmp) de um processo que
    MORREU ficava na pasta pra sempre: ao abrir, apaga os de processo morto (Windows, onde nao da' pra saber: os com mais de `idade` s —
    uma gravacao leva milissegundos). Devolve quantos."""
    n = 0
    for f in glob.glob(glob.escape(path) + '.*.tmp'):
        pid = f[len(path) + 1:].split('.')[0]
        if not pid.isdigit() or int(pid) == os.getpid():
            continue
        vivo = plat.pid_vivo(int(pid)) if hasattr(plat, 'pid_vivo') else None   # (o plat.py so' recarrega reabrindo: no hot-reload pode ser o velho)
        try:
            if vivo is False or (vivo is None and time.time() - os.path.getmtime(f) > idade):
                os.remove(f)
                n += 1
        except OSError:
            pass
    return n


# ===== REVISAO e TRANSACAO (revisao de design, fase 3, 2026-12-05; design/revisao-design/ARQUITETURA.md §2) =====
# REVISAO da mesa = numero que SO' SOBE: +1 a cada gravacao do tuning.py (_tx) e a cada mudanca VIVA das camadas/pilhas
# (_set_layers/set_bindings). Vai no SSE ('rev') e em TODA resposta HTTP (header X-Prisma-Rev): a aba sabe se o que chegou e' mais
# velho do que o que ela mesma ja' mandou.
_rev = _fica('_rev', {'n': 0, 'lock': threading.Lock()})


def rev_now():
    return _rev['n']


_lote = threading.local()   # (fase 5) dentro de um LOTE da mesa (camadas + pilhas juntas) as invariantes esperam o fim dele


def rev_bump(why=''):
    with _rev['lock']:
        _rev['n'] += 1
        n = _rev['n']
    if _inv['on'] and not getattr(_lote, 'on', False):
        _check_inv(why)
    return n


_SHOW_LOCK = _fica('_SHOW_LOCK', threading.RLock())
# (fase 5, stress) LER-MUDAR-GRAVAR do SHOW (cenas e a mesa no disco): um de cada vez. Antes cada funcao lia SCENES,
# mudava e gravava sozinha: duas ao mesmo tempo (duas abas, a aba e o MIDI, o auto-save) = a ultima apagava o que a outra gravou
# (cena criada que sumia, ordem desfeita). ORDEM DAS TRAVAS: _SHOW_LOCK -> _GRID_LOCK -> _knob_lock (a do _tx).
# Nunca pegar a do show segurando a da grade (deadlock); com PRISMA_CHECK=1 isso vira erro. A da grade e' curta e SEM disco: o motor
# pega ela na troca de cena (fim do quadro) e nao pode esperar um fsync.


class _trava_show:
    def __enter__(self):
        if _inv['on'] and _GRID_LOCK._is_owned() and not _SHOW_LOCK._is_owned():
            raise RuntimeError('ordem das travas: a do SHOW tem que vir ANTES da da GRADE (deadlock)')
        _SHOW_LOCK.acquire()

    def __exit__(self, *exc):
        _SHOW_LOCK.release()


def _no_show(f):
    """a funcao inteira com a trava do show (le-muda-grava cenas/mesa no disco sem ninguem no meio)"""
    def g(*a, **k):
        with _trava_show():
            return f(*a, **k)
    g.__name__, g.__doc__, g.__wrapped__ = f.__name__, f.__doc__, f
    return g


class lote_da_mesa:
    """`with lote_da_mesa('x'):` = varias trocas da mesa viram UMA (fase 5, stress: em dois passos o motor, o SSE e as invariantes viam
    a mesa pela METADE — camadas novas com pilhas velhas, cabo pra no' que ainda nao existia). Trava a _GRID_LOCK (o SSE le as duas
    listas sob ela) e confere as invariantes uma vez, no fim."""
    def __init__(self, why):
        self.why = why

    def __enter__(self):
        _GRID_LOCK.acquire()
        self.prev = getattr(_lote, 'on', False)
        _lote.on = True
        return self

    def __exit__(self, *exc):
        _lote.on = self.prev
        try:
            if _inv['on'] and not self.prev and exc[0] is None:
                _check_inv(self.why)
        finally:
            _GRID_LOCK.release()


# MESA COM HISTORICO (fase 3, ARQUITETURA.md §4): "duas abas (ou a aba e o pad do MIDI) mexendo ao mesmo tempo nao se desfazem". O
# dash manda a lista INTEIRA (camadas | pilhas) calculada da revisao que ele tinha (X-Prisma-Base); se OUTRO (aba, grade, motor) mudou
# essa lista depois, o servidor MESCLA (dash_data.merge3: so' o que esta aba mudou, por cima do que esta' agora). Historico curto por
# lista (a base); base mais velha que ele ou que a ultima TROCA DE CENA (barreira: um gesto da cena anterior nao vaza pra nova) = 409.
_req = threading.local()   # o pedido HTTP deste thread: client = o id da aba (X-Prisma-Client); '' = motor/grade/teste
_mesa = _fica('_mesa', {'overlays': collections.deque(maxlen=256), 'bindings': collections.deque(maxlen=256), 'barreira': 0})
# A FOTO DA BASE DE CADA ABA (fase 6, stress `abas` com a maquina carregada): arrastando sem parar a aba sempre tem pedido no ar e nao
# adota o SSE; mesclada, a base dela fica PARADA (revHold). Quando o historico (256) passava dela, TODO pedido virava 409 — inclusive o
# do soltar, e o valor final sumia. A foto da base que a aba esta' usando fica guardada aqui: {(aba, lista): (base, json)}
_mesa.setdefault('fotos', {})


# PRE (12-21, DECISOES "PRÉ"): o pedido diz em QUE CENA mexe (X-Prisma-Cena -> _req.pre, so' nas _PRE_ROTAS). Com ela, quem le e grava a mesa
# (_current_layers, _current_bindings, _current_scene_grade, _set_layers, set_bindings, set_scene_grade, select_source, _grava_mesa,
# save_active_scene) usa a mesa DAQUELA cena, que mora em _persist['sai'][cena] ate' o disco ter; a do ar nao e' tocada.
_mesa.setdefault('fora', {})   # {cena: {'overlays' | 'bindings': historico}} (a mescla entre abas, por cena)
_mesa.setdefault('eco', 0)     # subiu = o SSE manda as mesas inteiras por 0,5 s (a aba trocou de mesa e nao espera o refresco de 1 s)


def _fora():
    """a cena FORA DO AR que este pedido edita ('' = a mesa no ar)"""
    return getattr(_req, 'pre', '')


def _hist(key, cena=None):
    cena = _fora() if cena is None else cena
    if not cena:
        return _mesa[key]
    return _mesa['fora'].setdefault(cena, {}).setdefault(key, collections.deque(maxlen=64))


def _mesa_log(key, n, value):
    _hist(key).append((n, getattr(_req, 'client', ''), json.dumps(value)))


def mesa_merge(key, posted, base, client, current):
    """-> (o que aplicar, mesclou?); (None, False) = base velha demais ou de antes da troca de cena (409: a aba adota e refaz).
    Sem client/base (teste, script, aba velha) = aplica como veio."""
    if base is None or not client:
        return posted, False
    h, fotos, fk = _hist(key), _mesa['fotos'], (client, key + '~' + _fora() if _fora() else key)
    snap = next((j for n, _c, j in reversed(h) if n <= base), None)   # o historico ainda cobre desde a base
    if snap is not None:
        if len(fotos) > 200:
            fotos.clear()
        fotos[fk] = (base, snap)
        if not any(n > base and c != client for n, c, _j in h):
            return posted, False   # so' esta aba mexeu desde a base: o que ela mandou ja' tem tudo
    if base < _mesa['barreira'] and not _fora():
        return None, False
    if snap is None:   # o historico ja' passou da base: a foto que esta aba guardou (a mesma base) ou 409
        f = fotos.get(fk)
        if not f or f[0] != base:
            return None, False
        snap = f[1]
    snap = json.loads(snap)
    if isinstance(getattr(_req, 'bases', None), dict):   # a base desta aba, pro dash_data.um_movimento depois da mescla
        _req.bases[key] = snap
    return dash_data.merge3(snap, posted, current), True


# INVARIANTES depois de cada mudanca (dash_data.invariants), so' com PRISMA_CHECK=1 (testes/depuracao): avisa ALTO no log e guarda
# em _inv['hits'] (os gestos conferem depois de cada teste). Ao vivo, sem a variavel, nada roda (custo zero no show).
_inv = _fica('_inv', {'on': bool(os.environ.get('PRISMA_CHECK')), 'hits': []})


def _check_inv(why=''):
    try:
        st = {'overlays': _current_layers('overlays', 'OVERLAYS'), 'bindings': _current_bindings()}
        if _tuning is not None:
            st.update(scenes=[sc.get('name') for sc in getattr(_tuning, 'SCENES', None) or []])
        bad = dash_data.invariants(st)
        if 'SCENES' in why and _tuning is not None:   # gravou as cenas: o grafo de CADA cena guardada tambem tem que fechar
            for sc in getattr(_tuning, 'SCENES', None) or []:
                bad += [(c_, f"cena {sc.get('name')}: {d_}") for c_, d_ in
                        dash_data.invariants({'overlays': sc.get('sources') or [], 'bindings': sc.get('bindings') or {}})]
    except Exception as e:  # noqa: BLE001 — a checagem nunca derruba o servidor
        bad = [('erro_na_checagem', repr(e))]
    if bad:
        _inv['hits'].append((why, bad))
        print('invariantes ->', why or '?', bad[:6], flush=True)


def _assign_spans(src):
    """{NOME: [(ini, fim)]}: os bytes (UTF-8) do VALOR de cada atribuicao de topo `NOME = valor` (o 'NOME = ' e o comentario da
    linha ficam de fora). O col_offset do ast conta BYTES."""
    b, starts = src.encode('utf-8'), [0]
    for ln in b.split(b'\n'):
        starts.append(starts[-1] + len(ln) + 1)
    out = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            v = n.value
            out.setdefault(n.targets[0].id, []).append((starts[v.lineno - 1] + v.col_offset, starts[v.end_lineno - 1] + v.end_col_offset))
    return out


def _jnorm(v):
    return json.loads(json.dumps(v, sort_keys=True))


_spans_cache = _fica('_spans_cache', {'text': None, 'spans': None})   # as posicoes do ULTIMO arquivo que o _tx gravou (o caso normal: ninguem mais mexeu)


def _spans_of(src):
    """as posicoes dos valores: as guardadas se o arquivo e' o MESMO texto que o _tx acabou de gravar (sem reler 100 KB a cada
    gravacao: 30 ms no tuning de um show grande); senao (editado a mao, outra versao) o ast do arquivo inteiro."""
    if _spans_cache['text'] == src:
        return _spans_cache['spans']
    sp = _assign_spans(src)
    _spans_cache.update(text=src, spans=sp)
    return sp


def _no_json_only(x, name):
    """true/false/null/NaN do JSON NAO sao Python: no tuning.py viram NameError e o app nao abre"""
    if x is None or isinstance(x, bool):
        raise ValueError(f'tuning.py: {name} teria true/false/null (JSON) — nada gravado')
    for y in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()):
        _no_json_only(y, name)


def _reread(name, text):
    """o valor que o tuning.py LERIA desse texto. Quase todo texto vem do json.dumps: le com o json (C, ~1 ms em 80 KB; o ast levava
    30) e recusa o que so' o JSON aceita; o resto (numero com comentario, repr) = o literal do Python."""
    t = text.strip()
    if t[:2] in ('[\n', '{\n') and t[-2:] in ('\n]', '\n}'):   # bloco UM ITEM POR LINHA com virgula no fim (SCENES, BINDINGS...):
        body = [ln.strip() for ln in t[2:-2].split('\n') if ln.strip()]   # tira 1 virgula por linha e junta de volta = o mesmo JSON
        if all(ln.endswith(',') for ln in body):                           # (string do JSON nunca tem quebra de linha crua)
            t = t[0] + ','.join(ln[:-1] for ln in body) + t[-1]
    try:
        x = json.loads(t, parse_constant=lambda c: _no_json_only(None, name))
    except json.JSONDecodeError:
        return ast.literal_eval(text.strip())
    _no_json_only(x, name)
    return x


def _tx(path, vals, add=None):
    """O UM CAMINHO de gravacao do tuning.py. vals = {NOME: (texto_do_valor, valor)}; add = {NOME: comentario} pros que podem NASCER
    no fim do arquivo (tuning.py de versao velha; '' = sem comentario) — fora dele, NOME que nao existe = KeyError.
    Trava -> le -> troca SO' o valor de cada `NOME = ...` pela posicao do AST (o 'NOME = ', o comentario da linha e o resto ficam;
    antes cada setter tinha a sua regex, que dependia da formatacao: '}' na coluna 0, o valor numa linha so') -> CONFERE (o texto
    novo de cada valor e' um literal Python que rele IGUAL ao valor; senao NADA e' gravado: ValueError/SyntaxError — ex. o true/null
    do JSON, que quebrava o import) -> grava atomico (+ fsync da pasta) -> patcha o modulo tuning na hora (o reload do native pode
    atrasar) -> revisao + 1. Teste de ARQUITETURA (self-check): _write_atomic e a trava do tuning so' aqui."""
    path = path or _cfg['tuning_path']
    for name, (text, v) in vals.items():   # confere ANTES de tocar no arquivo (o valor sozinho)
        if _jnorm(_reread(name, text)) != _jnorm(v):
            raise ValueError(f'tuning.py: {name} nao rele igual ao que ia gravar — nada gravado')
    with _knob_lock:
        src = open(path, encoding='utf-8').read()
        spans, b, tail, edits = _spans_of(src), src.encode('utf-8'), [], []
        for name, (text, _v) in vals.items():
            if name in spans:
                edits += [(a, z, name, text.encode('utf-8')) for a, z in spans[name]]
            elif add is not None and name in add:
                tail.append((add[name], name, text))
            else:
                raise KeyError(f'tuning.py: {name} nao existe')
        out, pos, nsp, shift = [], 0, {}, 0   # o arquivo novo + as POSICOES novas (sem reler): cada troca empurra o que vem depois
        cuts = sorted(edits)
        moved = []
        for a, z, name, tb in cuts:
            out.append(b[pos:a])
            out.append(tb)
            moved.append((a, z, shift, name, len(tb)))
            shift += len(tb) - (z - a)
            pos = z
        out.append(b[pos:])
        nb = b''.join(out)
        for name, sp in spans.items():
            nsp[name] = []
            for a, z in sp:
                d = sum(L - (z_ - a_) for a_, z_, _s, _n, L in moved if z_ <= a)
                hit = next((m for m in moved if m[0] == a and m[1] == z), None)
                nsp[name].append((a + d, a + d + hit[4]) if hit else (a + d, z + d))
        for com, name, text in tail:
            nb = nb.rstrip(b'\n') + ((f'\n\n# {com}\n' if com else '\n').encode('utf-8'))
            head = f'{name} = '.encode('utf-8')
            nsp[name] = [(len(nb) + len(head), len(nb) + len(head) + len(text.encode('utf-8')))]
            nb += head + text.encode('utf-8') + b'\n'
        new = nb.decode('utf-8')
        meu = src == _meu['disco']   # (por cima de uma edicao de fora que o motor ainda nao leu: ele tem que reler)
        if meu:
            _meu['indo'] = new
        try:
            _write_atomic(path, new)
            if meu:
                _meu['disco'] = new
        finally:
            _meu['indo'] = None
        _spans_cache.update(text=new, spans=nsp)
        if _tuning is not None:
            for name, (_t, v) in vals.items():
                setattr(_tuning, name, copy.deepcopy(v))
    rev_bump('grava ' + ','.join(vals))
    return new


def _linhas(itens, ascii=True):
    """o TEXTO do valor de um bloco LISTA do tuning.py, um item por linha (le-se bem num diff; o _reread junta de volta)"""
    return '[\n' + ''.join('    ' + json.dumps(x, ensure_ascii=ascii) + ',\n' for x in itens) + ']' if itens else '[\n]'


def _linhas_dict(d, val=lambda v: json.dumps(v, ensure_ascii=False), ascii=False):
    """o TEXTO do valor de um bloco DICT do tuning.py, uma chave por linha (val = como escrever o valor)"""
    return '{\n' + ''.join(f'    {json.dumps(k, ensure_ascii=ascii)}: {val(v)},\n' for k, v in d.items()) + '}' if d else '{\n}'


def _tx1(name, value, path=None, add=None, text=None):
    """atalho: UMA atribuicao; texto padrao = JSON numa linha (sem bool/None: tem que ser Python valido)"""
    _tx(path, {name: (json.dumps(value, ensure_ascii=False) if text is None else text, value)},
        add={name: add} if add is not None else None)
    return value


def set_knob(name, value, tuning_path=None):
    """Reescreve `NAME = <numero>` em tuning.py preservando o comentario da linha. Devolve o
    valor efetivamente gravado (ja clampado ao [min,max] do spec). Levanta KeyError se o nome
    nao for um knob conhecido ou nao existir no arquivo."""
    spec = _SPEC.get(name)
    if spec is None:
        raise KeyError(name)
    value = max(spec['min'], min(spec['max'], float(value)))
    literal = str(int(round(value))) if spec.get('int') else str(round(value, 4))
    _tx(tuning_path, {name: (literal, int(round(value)) if spec.get('int') else round(value, 4))})   # o comentario da linha fica
    return value


def _clamp_ranges(overlap, ranges):
    """8 pares [lo, hi] -> versao consistente. Sempre: int, dentro de [20, 20000], lo < hi.
    overlap=1: cada faixa independente (podem se sobrepor). overlap=0 (crossover): SEM
    sobreposicao, na ordem do ESPECTRO (por lo) e nao do indice — o dash troca faixas de lugar
    (Treble no grave, Sub-bass no agudo). BURACOS sao permitidos (lo de uma > hi da anterior
    -> essas frequencias nao entram em nenhuma faixa)."""
    r = [[int(round(float(lo))), int(round(float(hi)))] for lo, hi in ranges[:8]]
    r = [[max(_HZ_MIN, min(_HZ_MAX, lo)), max(_HZ_MIN, min(_HZ_MAX, hi))] for lo, hi in r]
    if overlap:
        return [[lo, max(lo + 1, min(_HZ_MAX, hi))] for lo, hi in r]
    out, prev_hi = [None] * len(r), _HZ_MIN
    for k in sorted(range(len(r)), key=lambda k: (r[k][0], k)):   # grave -> agudo, empate = indice
        lo, hi = r[k]
        lo = max(lo, prev_hi)               # nao invade a faixa anterior no espectro (buraco ok)
        hi = min(max(hi, lo + 1), _HZ_MAX)  # lo < hi, dentro do teto
        lo = min(lo, hi - 1)
        out[k] = [lo, hi]
        prev_hi = hi
    return out


def set_band_ranges(overlap, ranges, tuning_path=None, enabled=None):
    """Reescreve HZ_OVERLAP e o bloco FREQ_BAND_HZ inteiro em tuning.py; se `enabled` nao for
    None, tambem reescreve BANDS_ENABLED (checkbox "ativar" no dash — 0 silencia u_subbass..
    u_air no shader, sem apagar as ranges). Devolve {'overlap','ranges','enabled'} ja normalizado."""
    overlap = 1 if overlap else 0
    ranges = _clamp_ranges(overlap, ranges)
    body = '\n'.join(f'    [{lo}, {hi}],  # {name}' for (lo, hi), name in zip(ranges, _BAND_NAMES))
    vals = {'HZ_OVERLAP': (str(overlap), overlap), 'FREQ_BAND_HZ': (f'[\n{body}\n]', [list(x) for x in ranges])}
    if enabled is not None:
        enabled = 1 if enabled else 0
        vals['BANDS_ENABLED'] = (str(enabled), enabled)
    _tx(tuning_path, vals)
    out = {'overlap': overlap, 'ranges': ranges}
    if enabled is not None:
        out['enabled'] = enabled
    return out


def _write_var(name, value, comment, tuning_path=None):
    """`NAME = <literal JSON>` numa linha do tuning.py (+ patch do modulo na hora). tuning.py sem a linha
    (pasta de dados de versao velha) ganha ela no fim com o comentario. So' str/numero/lista/dict (sem
    bool/None: o literal sai via json.dumps e tem que ser Python valido)."""
    _tx1(name, json.loads(json.dumps(value)), tuning_path, add=comment)
    return value


def set_bands_off(names, tuning_path=None):
    """Reescreve BANDS_OFF em tuning.py = faixas DESLIGADAS (botao na coluna da aba Audio): nomes de
    _BAND_NAMES + 'kick', valem 0 pro shader e pro ♪ (native audio_thread). tuning.py sem a linha
    (pasta de dados velha) ganha ela no fim. Devolve a lista normalizada (ordem: kick, grave -> agudo)."""
    ok = ['kick'] + list(_BAND_NAMES)
    off = [n for n in ok if n in set(names or [])]
    return _write_var('BANDS_OFF', off, 'faixas desligadas (dash: botao na coluna da aba Audio) — 0 pro shader/♪', tuning_path)


def set_band_gate(d, tuning_path=None):
    """Reescreve BAND_GATE em tuning.py = LIMIAR por faixa (coluna do mixer de audio): {nome: {th, m}}, m 'ativa' (gate:
    abaixo vale 0) | 'teto' (limite: nunca passa dele). Faixas = _BAND_NAMES + 'amp' (o kick tem o KICK_THRESHOLD);
    neutro sai (dash_data.norm_band_gate). Devolve o dict normalizado."""
    return _write_var('BAND_GATE', dash_data.norm_band_gate(d, list(_BAND_NAMES) + ['amp']),
                      'limiar por faixa (dash: coluna do mixer de audio) — ativa = gate, teto = limite', tuning_path)


def save_silencio(res, tuning_path=None):
    """CALIBRAR SILENCIO: grava o piso de ruido medido pelo native (audio_thread, dash_data.norm_silencio) em tuning.SILENCIO.
    {} = limpar (volta aos pisos fixos). Chamado de uma thread do native no fim da medicao."""
    return _write_var('SILENCIO', dash_data.norm_silencio(res),
                      'piso de ruido (dash: calibrar silencio) — o chiado medido; o native ignora numa fonte de audio diferente', tuning_path)


def calibrar_silencio(op, tuning_path=None):
    """POST /silencio: 'medir' = o native ouve SIL_SEGUNDOS (state['cal_req'] -> audio_thread) | 'limpar' = sem calibracao."""
    if op == 'medir':
        if _state is not None:
            _state['cal_req'] = 1
            _state['cal'] = {'on': 1, 'left': dash_data.SIL_SEGUNDOS}
        return {'on': 1}
    if op == 'limpar':
        save_silencio({}, tuning_path)
        if _state is not None:
            _state['cal'] = {'on': 0, 'ok': 1, 'msg': 'sem calibração (pisos fixos)'}
        return {'on': 0}
    raise ValueError('op: medir | limpar')


# LUGAR (2026-12-17, desenho em design/refatora/EQUIPAMENTO.md): um nome guarda tudo o que muda de um lugar pro outro — telao (telas, sinal, cor,
# monitor), som (a entrada, o silencio medido nela, faixas, limiares, dinamica), camera (pelo nome) e luzes — em tuning.LUGARES; abrir = reaplica
# pelos setters de sempre. Junta as duas listas de antes, que seguem LIDAS: uma casa (CASAS) abre como lugar que so' tem telao, um perfil de
# entrada (AUDIO_PERFIS) como lugar que so' tem som, e os dois com o mesmo nome viram um lugar so'.
AUDIO_PERFIL_KNOBS = ('AMP_SCALE', 'AMP_SMOOTHING', 'AMP_ATTACK_RATIO', 'KICK_THRESHOLD', 'KICK_DECAY_FRACTION', 'KICK_FADE_FLOOR',
                      'KICK_DECAY_MIN', 'KICK_DECAY_MAX')


def _som_retrato(ns):
    return {'gate': ns.get('BAND_GATE') or {}, 'off': list(ns.get('BANDS_OFF') or []),
            'ranges': [list(r) for r in ns.get('FREQ_BAND_HZ') or []], 'overlap': int(ns.get('HZ_OVERLAP') or 0),
            'enabled': int(ns.get('BANDS_ENABLED', 1)),
            'tweaks': {k: list(ns[k]) for k in ('BAND_SMOOTHING', 'BAND_ATTACK', 'BAND_PEAK_DECAY') if isinstance(ns.get(k), list)},
            'knobs': {k: ns[k] for k in AUDIO_PERFIL_KNOBS if isinstance(ns.get(k), (int, float))},
            'silencio': ns.get('SILENCIO') or {}, 'fonte': str((_state or {}).get('audio_source') or '')}


def _som_aplica(q, path):
    """-> [avisos]"""
    set_band_gate(q.get('gate') or {}, path)
    set_bands_off(q.get('off') or [], path)
    if q.get('ranges'):
        set_band_ranges(q.get('overlap', 0), q['ranges'], path, enabled=q.get('enabled', 1))
    if q.get('tweaks'):
        set_band_tweaks(q['tweaks'], path)
    for k, v in (q.get('knobs') or {}).items():
        if k in AUDIO_PERFIL_KNOBS:
            set_knob(k, v, path)
    if 'silencio' in q:   # (perfil de antes nao tinha: o medido fica como esta')
        save_silencio(q['silencio'], path)
    fonte, agora = q.get('fonte'), (_state or {}).get('audio_source')
    if not fonte or fonte == agora:
        return []
    fn, lista = _cfg.get('on_set_input'), _cfg.get('on_inputs')
    ligadas = {x.get('id') for x in ((lista() if lista else {}) or {}).get('audio') or []}
    if not fn or fonte not in ligadas:
        return ['a entrada de som deste lugar não está ligada']
    fn('audio', fonte)
    return []


def _telao_retrato(ns):
    o = (_state or {}).get('output') or {}
    return {'screens': ns.get('SCREENS') or [], 'pixel_map': ns.get('PIXEL_MAP') or {}, 'grade': ns.get('OUTPUT_GRADE') or {}, 'monitor': str(o.get('monitor') or '')}


def _telao_aplica(q, path):
    set_screens(q.get('screens') or [], True, path)
    if q.get('pixel_map'):
        set_pixel_map(q['pixel_map'], path)
    if q.get('grade'):   # a cor e' do lugar; o master, os efeitos e o teste sao de AGORA (abrir um lugar nao apaga nem acende a tela)
        viva = _current_output_grade()
        g = {k: v for k, v in q['grade'].items() if k not in ('master', 'fxamt', 'test')}
        set_output_grade(dict(g, **{k: viva[k] for k in ('master', 'fxamt', 'test') if k in viva}), True, path)


def _lugares(ns):
    """{nome: {telao?, som?, camera?, luzes?}} dos LUGARES + as listas de antes."""
    out = {}
    for chave, parte in (('CASAS', 'telao'), ('AUDIO_PERFIS', 'som')):
        for n, q in (ns.get(chave) or {}).items():
            if isinstance(q, dict):
                out.setdefault(n, {})[parte] = q
    for n, q in (ns.get('LUGARES') or {}).items():
        if isinstance(q, dict):
            out[n] = q
    return out


def lugar(op, nome='', tuning_path=None):
    """POST /lugar {op: listar | salvar | abrir | apagar, nome} -> {lugares: [{nome, partes}], atual} (+ monitor e avisos no abrir)."""
    path = tuning_path or _cfg['tuning_path']
    ns = {}
    with open(path, encoding='utf-8') as f:
        exec(f.read(), ns)
    todos, nome, extra = _lugares(ns), str(nome or '').strip()[:40], {}
    atual = str(ns.get('LUGAR') or '')
    if op != 'listar' and not nome:
        raise ValueError('falta o nome do lugar')
    if op in ('abrir', 'apagar') and nome not in todos:
        raise ValueError('não existe esse lugar: ' + nome)
    if op == 'salvar':
        novos = dict(ns.get('LUGARES') or {})
        novos[nome] = todos[nome] = {'telao': _telao_retrato(ns), 'som': _som_retrato(ns), 'camera': {'nome': ns.get('CAM_NAME') or {}},
                                     'luzes': _norm_lights(ns.get('LIGHTS'))}
        _write_var('LUGARES', novos, 'LUGARES (dash: Equipamento, embaixo da lista): telao, som, camera e luzes de cada lugar', path)
        atual = nome
    elif op == 'abrir':
        q = todos[nome]
        if q.get('telao'):
            _telao_aplica(q['telao'], path)
            extra['monitor'] = q['telao'].get('monitor') or ''
        extra['avisos'] = _som_aplica(q['som'], path) if q.get('som') else []
        if 'camera' in q:
            _write_var('CAM_NAME', q['camera'].get('nome') or {}, _CAM_DIZ, path)
        if 'luzes' in q:
            set_lights(q['luzes'], path)
        atual = nome
    elif op == 'apagar':
        del todos[nome]
        for chave in ('LUGARES', 'CASAS', 'AUDIO_PERFIS'):   # nas tres: senao o lugar apagado voltava pela casa de antes
            if nome in (ns.get(chave) or {}):
                _write_var(chave, {k: v for k, v in ns[chave].items() if k != nome}, 'lugares', path)
        atual = '' if atual == nome else atual
    elif op != 'listar':
        raise ValueError('op: listar | salvar | abrir | apagar')
    if op != 'listar' and atual != str(ns.get('LUGAR') or ''):
        _write_var('LUGAR', atual, 'o lugar aberto por ultimo', path)
    return dict({'lugares': [{'nome': n, 'partes': [p for p in ('telao', 'som', 'camera', 'luzes') if p in todos[n]]} for n in sorted(todos)], 'atual': atual}, **extra)


_CAM_DIZ = "CAMERA PELO NOME: {'/dev/video0': 'C922'} = a fonte que a cena chama de /dev/video0 abre a camera com esse nome, onde ela estiver"


_cam_modo = {}   # device -> [w, h, fps]: a sonda abre um ffmpeg; uma vez por camera basta (a camera nao muda de modo)


def cameras(tuning_path=None):
    """GET /camera: {ligadas: [{id, nome}], fontes: [{id, nome, acha, cenas, modo}]}. `fontes` = cada camera que as CENAS pedem (o que vem depois
    de 'webcam:'; nenhuma = a padrao), com o nome escolhido (CAM_NAME), onde ela esta' agora (acha, None = nao esta' ligada) e em quantas cenas."""
    ligadas = [{'id': d, 'nome': plat.cam_name(d) or d} for d in plat.list_cams()]
    uso = {}
    for sc in _read_scenes():
        for f in {str(o.get('file') or '') for o in sc.get('sources') or []}:
            if f.startswith('webcam:'):
                uso[f[7:]] = uso.get(f[7:], 0) + 1
    for o in _current_overlays():   # a mesa viva (cena ainda sem gravar)
        if str(o.get('file') or '').startswith('webcam:'):
            uso.setdefault(o['file'][7:], 1)
    m = getattr(_tuning, 'CAM_NAME', None) or {}
    m = m if isinstance(m, dict) else {plat.default_cam(): str(m)}
    for d in m:
        uso.setdefault(d, 0)
    if not uso:
        uso[plat.default_cam()] = 0
    fontes = []
    for d in sorted(uso, key=lambda k: (-uso[k], k)):
        nome, ids = str(m.get(d) or ''), [x['id'] for x in ligadas]
        acha = plat.pick_cam(nome, [(x['id'], x['nome']) for x in ligadas]) if nome else (d if d in ids else None)
        if acha and acha not in _cam_modo:
            modos = plat.cam_modes(acha)
            w, h = getattr(_tuning, 'CONTENT_RES', None) or (1280, 720)
            _cam_modo[acha] = list(plat.pick_cam_mode(modos, w, h)) if modos else None
        fontes.append({'id': d, 'nome': nome, 'acha': acha, 'cenas': uso[d], 'modo': _cam_modo.get(acha) if acha else None})
    return {'ligadas': ligadas, 'fontes': fontes}


def set_camera(ident, nome, tuning_path=None):
    """POST /camera {id, nome}: a fonte `id` das cenas passa a abrir a camera com esse nome, onde ela estiver ('' = a que estiver em `id`).
    O native reabre sozinho (_watch_readers)."""
    m = getattr(_tuning, 'CAM_NAME', None) or {}
    m = dict(m) if isinstance(m, dict) else {plat.default_cam(): str(m)}
    ident, nome = str(ident or '').strip(), str(nome or '').strip()[:60]
    if not ident:
        raise ValueError('falta dizer qual fonte')
    if nome:
        m[ident] = nome
    else:
        m.pop(ident, None)
    _write_var('CAM_NAME', m, _CAM_DIZ, tuning_path)
    return m


MAP_TEST_S = 300   # o PADRAO DE TESTE por bloco desliga sozinho (o dash renova enquanto a aba Telao esta' aberta): nunca fica esquecido no ar


def map_test(d):
    """POST /map-test {test: 0|1, ident: <indice do bloco>}: liga o padrao de teste POR BLOCO na saida real (native OUTPUT_MAP_SRC) e/ou
    faz um bloco PISCAR 3 s (identificar). So' estado vivo (nada grava)."""
    if _state is None:
        return {}
    if 'test' in d:
        _state['map_test'] = time.time() + MAP_TEST_S if d.get('test') else 0
    if d.get('ident') is not None:
        _state['map_ident'] = [int(d['ident']), time.time() + 3.0]
    return {'test': 1 if (_state.get('map_test') or 0) > time.time() else 0}


TEMPO_QUANTS = ('', 'beat', 'bar', 'phrase')   # GRADE de toda acao discreta: na hora / batida / "1" do compasso / "1" da frase
KEY_COLOR_MODES = ('quintas', 'scriabin')  # cor do tom: circulo das quintas / tabela do Scriabin (ritmo.key_rgb)


def set_macros(v, save=False, tuning_path=None):
    """MACROS: 4 faders 0..1 (Palco) -> state['m1'..'m4'] (o native le no _mod_value, como uma faixa de
    som). save=True grava tuning.MACROS (soltar o fader). Devolve a lista normalizada."""
    vals = [round(max(0.0, min(1.0, float(x))), 3) for x in (list(v) + [0, 0, 0, 0])[:4]]
    if _state is not None:
        for i, x in enumerate(vals):
            _state[f'm{i + 1}'] = x
    if save:
        _vivo.discard('MACROS')
        with _se_falhar('MACROS'):
            _write_var('MACROS', vals, 'MACROS m1..m4 (faders no Palco; fonte do ♪ nos knobs/luzes)', tuning_path)
    elif _tuning is not None:
        _tuning.MACROS = vals
        _vivo.add('MACROS')
    return vals


def _limits_cfg():
    """PROTECAO DA SAIDA (native Limiter). forca/limiar = o ANTI-ESTROBO (fase 0B, 2026-12-03: suaviza no tempo em vez de
    baixar o master — 'flash' 1 de antes vale o mesmo)."""
    g = getattr(_tuning, 'LIMITS', None) or {}
    return {'on': int(bool(g.get('on', 1))), 'flash': int(bool(g.get('flash', 1))),
            'forca': round(max(0.0, min(1.0, float(g.get('forca', 0.8)))), 2),
            'limiar': max(2, min(6, int(g.get('limiar', 3) or 3))),
            'bright': round(max(0.2, min(1.0, float(g.get('bright', 1.0)))), 2)}


def set_limits(cfg, tuning_path=None):
    """PROTECAO DA SAIDA (native Limiter): {'on', 'flash' (anti-estrobo, WCAG 2.3.1), 'forca' (0..1: quanto o filtro no
    tempo segura o flash), 'limiar' (flashes/s que disparam, 2..6; WCAG = 3), 'bright' (teto da luminancia media 0.2..1;
    1 = sem teto)} -> tuning.LIMITS. So' muda o que vier."""
    cur = _limits_cfg()
    for k in ('on', 'flash'):
        if k in cfg:
            cur[k] = int(bool(cfg[k]))
    if 'forca' in cfg:
        cur['forca'] = round(max(0.0, min(1.0, float(cfg['forca']))), 2)
    if 'limiar' in cfg:
        cur['limiar'] = max(2, min(6, int(cfg['limiar'])))
    if 'bright' in cfg:
        cur['bright'] = round(max(0.2, min(1.0, float(cfg['bright']))), 2)
    return _write_var('LIMITS', cur, 'PROTECAO da saida: anti-estrobo (flash, forca, limiar flashes/s) + teto de brilho medio (bright, 1 = sem)', tuning_path)


def set_vcam(cfg, tuning_path=None):
    """WEBCAM VIRTUAL (native vcam_thread): {'on', 'w', 'fps'} -> tuning.VCAM (dash_data.vcam_cfg). So' muda o que vier."""
    cur = dash_data.vcam_cfg(getattr(_tuning, 'VCAM', None))
    cur = dash_data.vcam_cfg(dict(cur, **{k: cfg[k] for k in ('on', 'w', 'fps') if k in cfg}))
    cur.pop('h')
    _write_var('VCAM', cur, 'WEBCAM VIRTUAL: a saida como camera (v4l2loopback | OBS); w x 16:9 @ fps', tuning_path)
    return dash_data.vcam_cfg(cur)


def set_tempo_cfg(cfg, tuning_path=None):
    """Ritmo/tom (dash): {'quant': '' | 'beat' | 'bar', 'beats': 0..32 (duracao da transicao em batidas;
    0 = o ms do .glsl), 'colors': 'quintas' | 'scriabin'} -> SCENE_QUANT / TRANS_BEATS / KEY_COLORS. So'
    grava o que vier no dict. Devolve o estado atual dos tres."""
    if 'quant' in cfg:
        q = str(cfg['quant'] or '')
        if q not in TEMPO_QUANTS:
            raise ValueError(f'quantizacao desconhecida: {q!r}')
        _write_var('SCENE_QUANT', q, 'troca de cena quantizada: "" na hora | "beat" proxima batida | "bar" proximo compasso', tuning_path)
    if 'beats' in cfg:
        _write_var('TRANS_BEATS', max(0, min(32, int(cfg['beats']))), 'duracao da transicao em batidas (0 = o ms do .glsl)', tuning_path)
    if 'bars' in cfg:   # FRASE = N compassos (padrao 8)
        _write_var('PHRASE_BARS', max(1, min(64, int(cfg['bars']))), 'frase da musica em compassos (grade "phrase", evento frase)', tuning_path)
    if 'colors' in cfg:
        c = str(cfg['colors'])
        if c not in KEY_COLOR_MODES:
            raise ValueError(f'mapa de cor desconhecido: {c!r}')
        _write_var('KEY_COLORS', c, 'cor do tom da musica: "quintas" (circulo das quintas) | "scriabin"', tuning_path)
    return _tempo_cfg()


def _tempo_cfg():
    return {'quant': str(getattr(_tuning, 'SCENE_QUANT', '') or ''), 'beats': int(getattr(_tuning, 'TRANS_BEATS', 0) or 0),
            'colors': str(getattr(_tuning, 'KEY_COLORS', 'quintas') or 'quintas'),
            'bars': int(getattr(_tuning, 'PHRASE_BARS', 8) or 8)}


# dinamica por faixa (release/attack/auto-gain das 8 finas): 3 listas de 8 floats em
# tuning.py. Endpoint proprio /tweaks reescreve so as listas que vierem no corpo (mirror de
# set_band_ranges). O clamp casa com os trilhos dos sliders no popup da faixa.
_BAND_TWEAK_CLAMP = {'BAND_SMOOTHING': (0.5, 0.99), 'BAND_ATTACK': (0.05, 1.0),
                     'BAND_PEAK_DECAY': (0.9, 0.9999)}


def set_band_tweaks(tweaks, tuning_path=None):
    """Reescreve as listas BAND_SMOOTHING / BAND_ATTACK / BAND_PEAK_DECAY em tuning.py (8
    floats cada, ordem de FREQ_BAND_HZ), preservando alinhamento e comentario da linha.
    `tweaks`: {NOME_DA_LISTA: [8 numeros]} — lista ausente do dict fica intocada. Devolve o
    dict do que foi escrito, ja clampado."""
    out = {}
    for key, (lo, hi) in _BAND_TWEAK_CLAMP.items():
        if key not in tweaks:
            continue
        vals = [round(max(lo, min(hi, float(v))), 4) for v in list(tweaks[key])]
        if len(vals) != 8:
            raise ValueError(f'{key}: esperava 8 valores, veio {len(vals)}')
        out[key] = vals
    if out:
        _tx(tuning_path, {k: (repr(v), list(v)) for k, v in out.items()})
    return out


def _slugify(name):
    """<texto livre> -> nome seguro em [A-Za-z0-9_-]. ValueError se sobrar vazio."""
    slug = re.sub(r'[^A-Za-z0-9_-]', '', name.strip()).strip('.-')
    if not slug:
        raise ValueError(f'nome invalido: {name!r}')
    return slug


# ---------------- SETS de shader = subpastas em shaders/presets/ ----------------
# TODO set (inclusive "default") = presets/<set>/. "default" e' so o fallback: sempre existe,
# nao pode sumir (apagar = esvaziar). _migrate_default_to_folder move os .frag que ficavam
# soltos em presets/ pra presets/default/.
def _list_shader_sets():
    os.makedirs(os.path.join(_SHADERS, 'presets', 'default'), exist_ok=True)
    subs = sorted(os.path.basename(p) for p in glob.glob(os.path.join(_SHADERS, 'presets', '*'))
                  if os.path.isdir(p))
    return ['default'] + [s for s in subs if s != 'default']


def _shader_set_dir(setname):
    return os.path.join(_SHADERS, 'presets', setname)


def _active_shader_set():
    return getattr(_tuning, 'SHADER_SET', 'default') or 'default'



def _shader_manifests(names, defaults=False):
    """{caminho: [nomes do cabecalho // fx:]} — os sliders de forca de cada shader.
    defaults=True -> {caminho: {nome: padrao}} (o "nome=0.5" do cabecalho)."""
    out = {}
    for rel in names:
        try:
            with open(os.path.join(_SHADERS, rel), encoding='utf-8', errors='replace') as f:
                d = dash_data.parse_fx_defaults(f.read(4000))
        except OSError:
            d = {}
        out[rel] = d if defaults else list(d)
    return out


def _shader_meta(names):
    """{caminho: {cat, ins, desc}} — o modulo na v3 (dash_data.parse_meta)."""
    out = {}
    for rel in names:
        try:
            with open(os.path.join(_SHADERS, rel), encoding='utf-8', errors='replace') as f:
                src = f.read()
            m = dict(dash_data.parse_meta(src[:4000]))
            if dash_data.is_atom_path(rel):   # DECLARAR, NAO PROIBIR (PLANO_CONVERSA §9.3): so' QUEBRA tira da biblioteca
                ck = dash_data.atom_check(src)
                m['atom'] = not ck['quebra']
                for k in ('quebra', 'avisos', 'ouve', 've'):
                    if ck[k]:
                        m[k] = ck[k]
                m['marca'] = dash_data.atom_marca(rel, src)
                if hasattr(dash_data, 'atom_quanto') and (q := dash_data.atom_quanto(rel, src)):
                    m['quanto'] = q   # o fader do modulo = a forca (sem isto = a opacidade)
            else:
                m['atom'] = False
            out[rel] = m
        except OSError:
            out[rel] = dash_data.parse_meta('')
    return out


def _all_shaders():
    """image.frag + TODOS os .frag sob presets/ (qualquer set) — pra validar set_shader."""
    out = ['image.frag'] if os.path.isfile(os.path.join(_SHADERS, 'image.frag')) else []
    out += sorted(os.path.relpath(p, _SHADERS).replace(os.sep, '/')
                  for p in glob.glob(os.path.join(_SHADERS, 'presets', '**', '*.frag'), recursive=True))
    return out


def set_shader(name, tuning_path=None):
    """Reescreve SHADER = "<name>" em tuning.py. `name` tem que ser um shader conhecido
    (barra path traversal). Aplica na hora patchando o modulo tuning."""
    if name not in _all_shaders():
        raise KeyError(f'shader desconhecido: {name!r}')
    _tx1('SHADER', name, tuning_path)
    return name


def set_active_shader_set(name, tuning_path=None):
    """Reescreve SHADER_SET. `name` tem que ser um set existente (pasta em presets/)."""
    if name not in _list_shader_sets():
        raise ValueError(f'set de shader desconhecido: {name!r}')
    _tx1('SHADER_SET', name, tuning_path)
    return name


def create_shader_set(name):
    """mkdir shaders/presets/<slug>. ValueError se ja existir."""
    slug = _slugify(name)
    if slug == 'default':
        raise ValueError('"default" sempre existe')
    d = os.path.join(_SHADERS, 'presets', slug)
    if os.path.isdir(d):
        raise ValueError(f'set ja existe: {slug}')
    os.makedirs(d)
    return slug


def delete_shader_set(name, tuning_path=None):
    """"default": apaga os .frag do set e recria a pasta vazia (default sempre existe, e o
    fallback). Set nomeado: move os .frag pro default e apaga a pasta. Nos dois casos tira o
    set de SHADER_KEYS e ajusta SHADER_SET/SHADER se apontavam pra ele."""
    d = os.path.join(_SHADERS, 'presets', name)
    if not os.path.isdir(d):
        raise ValueError(f'set nao existe: {name}')
    path = tuning_path or _cfg['tuning_path']
    if name == 'default':
        for f in glob.glob(os.path.join(d, '*.frag')):
            os.remove(f)
    else:
        dest_dir = os.path.join(_SHADERS, 'presets', 'default')
        os.makedirs(dest_dir, exist_ok=True)
        for f in glob.glob(os.path.join(d, '*.frag')):
            dest = os.path.join(dest_dir, os.path.basename(f))
            os.remove(f) if os.path.exists(dest) else os.rename(f, dest)
        shutil.rmtree(d)
    os.makedirs(os.path.join(_SHADERS, 'presets', 'default'), exist_ok=True)
    keys = _read_keys('SHADER_KEYS')
    if name in keys:
        del keys[name]
        _write_keys('SHADER_KEYS', keys, path)
    if _active_shader_set() == name and name != 'default':
        set_active_shader_set('default', path)
    pre = f'presets/{name}/'
    _remap_shader_layers({o['file']: (None if name == 'default' or
                                      'presets/default/' + o['file'][len(pre):] not in _all_shaders()
                                      else 'presets/default/' + o['file'][len(pre):])
                          for o in _current_shader_layers() if o['file'].startswith(pre)}, path)
    cur = getattr(_tuning, 'SHADER', '')
    if name == 'default' and cur.startswith('presets/default/'):
        set_shader('image.frag', path)
    elif name != 'default' and cur.startswith(f'presets/{name}/'):
        moved = 'presets/default/' + os.path.basename(cur)
        set_shader(moved if moved in _all_shaders() else 'image.frag', path)
    return name


def _shader_dir_of(rel):
    """diretorio absoluto de presets/<...>/x.frag (mantem o set do caminho)."""
    return os.path.dirname(os.path.join(_SHADERS, rel))


def rename_shader(name, newname, tuning_path=None, presets_dir=None):
    """Renomeia um preset DENTRO do mesmo set. Ajusta SHADER e a tecla (em qualquer set)."""
    if not name.startswith('presets/'):
        raise ValueError('so da pra renomear preset (image.frag e a base)')
    d = presets_dir or _shader_dir_of(name)
    old_p = os.path.join(d, os.path.basename(name))
    if not os.path.isfile(old_p):
        raise ValueError(f'nao existe: {name}')
    new_rel = os.path.dirname(name).replace(os.sep, '/') + '/' + _slugify(newname) + '.frag'
    new_p = os.path.join(d, os.path.basename(new_rel))
    if os.path.exists(new_p) and new_p != old_p:
        raise ValueError(f'ja existe: {new_rel}')
    os.rename(old_p, new_p)
    if presets_dir is None:
        path = tuning_path or _cfg['tuning_path']
        if getattr(_tuning, 'SHADER', '') == name:
            set_shader(new_rel, path)
        _rekey('SHADER_KEYS', name, new_rel, path)
        _remap_shader_layers({name: new_rel}, path)
        _remap_scenes(shaders={name: new_rel}, tuning_path=path)
    return new_rel


def delete_shader(name, tuning_path=None, presets_dir=None):
    """Apaga um preset. Se era o ativo, volta pra image.frag; tira a tecla."""
    if not name.startswith('presets/'):
        raise ValueError('so da pra apagar preset (image.frag e a base)')
    d = presets_dir or _shader_dir_of(name)
    p = os.path.join(d, os.path.basename(name))
    if not os.path.isfile(p):
        raise ValueError(f'nao existe: {name}')
    os.remove(p)
    if presets_dir is None:
        path = tuning_path or _cfg['tuning_path']
        if getattr(_tuning, 'SHADER', '') == name:
            set_shader('image.frag', path)
        _rekey('SHADER_KEYS', name, None, path)
        _remap_shader_layers({name: None}, path)
        _remap_scenes(shaders={name: None}, tuning_path=path)
    return name


# --- mapas de tecla POR SET: {set: {alvo: tecla}} no mesmo bloco `NOME = {...}` do tuning.py.
# So valem as teclas do set ativo. Migra sozinho um mapa flat antigo pra {"default": flat}. ---
def _read_keys(block):
    raw = dict(getattr(_tuning, block, {}) or {})
    if raw and all(isinstance(v, dict) for v in raw.values()):
        return {str(s): {str(k): str(x) for k, x in dict(mp).items()} for s, mp in raw.items()}
    if raw:  # formato antigo flat -> vira o set "default"
        return {'default': {str(k): str(v) for k, v in raw.items()}}
    return {}


def _read_keys_for(block, setname):
    return _read_keys(block).get(setname, {})


def _write_keys(block, nested, tuning_path=None):
    """Reescreve o bloco `<block> = {set: {alvo: tecla}}` inteiro. Dentro de cada set: tecla
    vazia dropa; tecla repetida -> so a 1a fica (uma tecla -> um alvo POR SET)."""
    clean = {}
    for setname, mp in dict(nested).items():
        inner, seen = {}, set()
        for k, v in dict(mp).items():
            k, v = str(k), str(v).strip().lower()
            if v and k not in inner and v not in seen:
                inner[k] = v
                seen.add(v)
        clean[str(setname)] = inner
    _tx(tuning_path, {block: (json.dumps(clean, indent=4), {s: dict(mp) for s, mp in clean.items()})})
    return clean


def _rekey(block, old, new, tuning_path=None):
    """Renomeia (new) ou tira (new=None) `old` de qualquer set em que ele tenha tecla."""
    keys = _read_keys(block)
    hit = False
    for mp in keys.values():
        if old in mp:
            if new:
                mp[new] = mp.pop(old)
            else:
                del mp[old]
            hit = True
    if hit:
        _write_keys(block, keys, tuning_path)


def _bind_key(block, setname, valid, name, key, tuning_path=None):
    """Vincula/desvincula (key='') `name` a uma tecla DENTRO de `setname`. A tecla sai de
    qualquer outro alvo do mesmo set."""
    if name not in valid:
        raise KeyError(f'alvo desconhecido pra {block}[{setname}]: {name!r}')
    key = str(key).strip().lower()
    keys = _read_keys(block)
    mp = {k: v for k, v in keys.get(setname, {}).items() if v != key}
    if key:
        mp[name] = key
    else:
        mp.pop(name, None)
    keys[setname] = mp
    return _write_keys(block, keys, tuning_path)


def bind_shader_key(name, key, tuning_path=None):
    """POST /shader-key — tecla (no set de shader ativo) que troca o shader."""
    s = _active_shader_set()
    return _bind_key('SHADER_KEYS', s, _all_shaders(), name, key, tuning_path)


# ---------------- galeria de midia (aba Visuais): MEDIA + MEDIA_KEYS ----------------
# espelhado no accept= do <input id="media-file"> do dash5.html — manter os dois iguais
_MEDIA_EXT = {'image': {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp'},
              'video': {'.mp4', '.mov', '.mkv', '.webm', '.avi', '.m4v'}}
_MEDIA_CHUNK = 1024 * 1024       # upload vai do socket pro disco em blocos (memoria constante)
_MEDIA_FREE_MIN = 256 * 1024 * 1024  # folga que sobra no disco depois do upload


def _media_dir(override=None):
    return override or _MEDIA


_gif_cache = {}


def _gif_animado(path):
    """GIF com 2+ quadros? (cache por mtime) — o animado entra como VIDEO (toca em laco, com o knob de velocidade);
    o parado segue imagem (com a transparencia). Le so' a estrutura de blocos, sem decodificar."""
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return False
    hit = _gif_cache.get(path)
    if hit and hit[0] == mt:
        return hit[1]
    n = 0
    try:
        with open(path, 'rb') as f:
            b = f.read(8 << 20)
        if b[:3] == b'GIF' and len(b) > 13:
            i = 13 + (3 * 2 ** ((b[10] & 7) + 1) if b[10] & 0x80 else 0)
            while i < len(b) and n < 2:
                t = b[i]
                if t == 0x21:                    # extensao: rotulo + sub-blocos
                    i += 2
                elif t == 0x2C:                  # quadro: descritor (+ tabela local) + LZW min + sub-blocos
                    n += 1
                    fl = b[i + 9] if i + 9 < len(b) else 0
                    i += 10 + (3 * 2 ** ((fl & 7) + 1) if fl & 0x80 else 0) + 1
                else:
                    break
                while i < len(b) and b[i]:
                    i += b[i] + 1
                i += 1
    except OSError:
        pass
    _gif_cache[path] = (mt, n >= 2)
    return n >= 2


def _kind_of(d, file, kind):
    """o kind de verdade de um item: GIF animado = video (mesmo gravado como imagem)."""
    if kind != 'video' and str(file).lower().endswith('.gif') and _gif_animado(os.path.join(d, file)):
        return 'video'
    return 'video' if kind == 'video' else 'image'


def _media_kind_for(ext):
    """extensao (.png, .mp4, ...) -> 'image' | 'video' | None. Um botao de upload so: o kind
    sai daqui, nao de qual botao o usuario clicou."""
    for k, exts in _MEDIA_EXT.items():
        if ext in exts:
            return k
    return None


# SETS de midia = subpastas em media/ (espelho de shaders/presets/<set>/). "default" = os
# arquivos direto em media/. O 'set' de um item SAI do caminho em 'file' ('x.png' -> default,
# '<set>/x.png' -> <set>). Nao ha bloco MEDIA_SETS: a lista de sets vem do disco.
def _active_media_set():
    return getattr(_tuning, 'MEDIA_SET', 'default') or 'default'


def _list_media_sets(media_dir=None):
    d = _media_dir(media_dir)
    os.makedirs(os.path.join(d, 'default'), exist_ok=True)
    subs = sorted(os.path.basename(p) for p in glob.glob(os.path.join(d, '*')) if os.path.isdir(p))
    return ['default'] + [s for s in subs if s != 'default']


def _media_set_dir(setname, media_dir=None):
    return os.path.join(_media_dir(media_dir), setname)


def _media_set_of(file):
    """set a partir do 'file' relativo a media/ ('a/b.png' -> 'a'; 'b.png' -> 'default' —
    fallback pra entrada antiga sem prefixo, antes de _migrate_default_to_folder)."""
    head = os.path.dirname(str(file).replace('\\', '/'))
    return head.split('/')[0] if head else 'default'


def _media_rel(setname, fname):
    return f'{setname}/{fname}'


def _read_media(setname=None, media_dir=None):
    """tuning.MEDIA normalizado (dropa item cujo arquivo sumiu). setname != None filtra."""
    d = _media_dir(media_dir)
    out = []
    for m in getattr(_tuning, 'MEDIA', []):
        name = str(m.get('name', ''))
        file = str(m.get('file', '')).replace('\\', '/').lstrip('/')
        mset = _media_set_of(file)
        if not name or '..' in file or not os.path.isfile(os.path.join(d, file)):
            continue
        if setname is not None and mset != setname:
            continue
        out.append({'name': name, 'file': file, 'set': mset,
                    'kind': _kind_of(d, file, m.get('kind')),
                    'fit': 'fit' if m.get('fit') == 'fit' else 'fill',
                    'transition': str(m.get('transition', '') or ''),
                    **_bounce_field(m)})
    # arquivo na pasta do set mas fora de MEDIA (tuning.py trocado/limpo, copiado a mao): entra
    # com o padrao — senao some da galeria e o upload dele acusa "ja existe"
    have = {m['file'] for m in out} | {str(m.get('file', '')).replace('\\', '/') for m in getattr(_tuning, 'MEDIA', [])}
    names = {(m['set'], m['name']) for m in out}
    for s in [setname] if setname is not None else _list_media_sets(media_dir):
        for p in sorted(glob.glob(os.path.join(d, s, '*'))):
            fname = os.path.basename(p)
            stem, ext = os.path.splitext(fname)
            kind = _media_kind_for(ext.lower())
            if kind and _media_rel(s, fname) not in have and (s, stem) not in names and os.path.isfile(p):
                out.append({'name': stem, 'file': _media_rel(s, fname), 'set': s, 'kind': _kind_of(d, _media_rel(s, fname), kind),
                            'fit': 'fill', 'transition': ''})
    return out


def _bounce_field(m):
    """{'bounce': True} so em video com rebate ligado — ausente = desligado (nao suja os itens
    antigos do tuning.py nem as comparacoes dos testes)."""
    return {'bounce': True} if m.get('kind') == 'video' and m.get('bounce') else {}


def _write_media(allm, tuning_path=None):
    """Reescreve o bloco MEDIA inteiro (lista ja normalizada: name, file (relativo a media/,
    pode ter subpasta do set), kind, fit)."""
    clean = [{'name': m['name'], 'file': m['file'],
              'kind': 'video' if m.get('kind') == 'video' else 'image',
              'fit': 'fit' if m.get('fit') == 'fit' else 'fill',
              'transition': str(m.get('transition', '') or ''),
              # 1, nao True: o bloco sai via json.dumps e `true` nao e Python valido no tuning.py
              **({'bounce': 1} if _bounce_field(m) else {})} for m in allm]
    _tx(tuning_path, {'MEDIA': (_linhas(clean), [dict(m) for m in clean])})
    return clean


def set_media(items, setname=None, tuning_path=None, media_dir=None):
    """Substitui os itens do set `setname` (ativo se None), mantendo os outros sets. Cada item
    de `items` e casado com o gravado pelo campo `file` (estavel); `name`/`fit` podem mudar —
    renomear move o arquivo tambem. Nome unico dentro do set. Devolve os itens do set."""
    if setname is None:
        setname = _active_media_set()
    d = _media_dir(media_dir)
    cur = {m['file']: m for m in _read_media(setname, media_dir)}
    keep = [m for m in _read_media(None, media_dir) if _media_set_of(m['file']) != setname]
    clean, seen = [], set()
    for m in items:
        src_item = cur.get(str(m.get('file', '')))
        if src_item is None:
            raise ValueError(f'midia desconhecida no set {setname!r}: {m.get("file")!r}')
        nm = _slugify(str(m.get('name', '')))
        if nm in seen:
            raise ValueError(f'nome repetido no set {setname!r}: {nm!r}')
        seen.add(nm)
        file = _media_rel(setname, nm + os.path.splitext(src_item['file'])[1])
        if file != src_item['file'] and not os.path.exists(os.path.join(d, file)):
            os.rename(os.path.join(d, src_item['file']), os.path.join(d, file))
        kind = m.get('kind') or src_item['kind']
        clean.append({'name': nm, 'file': file, 'kind': kind,
                      'fit': 'fit' if m.get('fit') == 'fit' else 'fill',
                      'transition': str(m.get('transition', '') or ''),
                      **_bounce_field(dict(m, kind=kind))})
    _write_media(keep + clean, tuning_path)
    moved = {old: m['file'] for old, m in zip([str(it.get('file', '')) for it in items], clean) if old != m['file']}
    renamed = {cur[str(it.get('file', ''))]['name']: m['name'] for it, m in zip(items, clean)
               if cur[str(it.get('file', ''))]['name'] != m['name']}
    if moved:
        _remap_overlays(moved, tuning_path)
    if moved or renamed:
        _remap_scenes(files=moved, names=renamed, tuning_path=tuning_path)
    return [dict(m, set=setname) for m in clean]


class _Body:
    """Body do POST lido aos poucos, contando o que falta (pra `drain` se o upload for recusado)."""
    def __init__(self, rfile, length):
        self.rfile, self.left = rfile, length

    def read(self, n):
        buf = self.rfile.read(min(n, self.left)) if self.left > 0 else b''
        self.left -= len(buf)
        return buf

    def drain(self):
        while self.left > 0 and self.read(_MEDIA_CHUNK):
            pass


def add_media(orig_name, kind=None, data=b'', setname=None, tuning_path=None, media_dir=None,
              stream=None, length=0, fit='fill'):
    """Grava `data` (ou `length` bytes lidos de `stream`, em blocos) em media/<set>/<slug><ext> e
    adiciona a MEDIA no set `setname` (ativo se None). `kind` opcional — sai da extensao."""
    if setname is None:
        setname = _active_media_set()
    ext = os.path.splitext(str(orig_name))[1].lower()
    if kind not in ('image', 'video'):
        kind = _media_kind_for(ext)
    if kind is None or ext not in _MEDIA_EXT[kind]:
        aceitas = _MEDIA_EXT['image'] | _MEDIA_EXT['video']
        raise ValueError(f'extensao {ext or "?"} nao suportada ({", ".join(sorted(aceitas))})')
    slug = _slugify(os.path.splitext(os.path.basename(str(orig_name)))[0])
    sd = _media_set_dir(setname, media_dir)
    os.makedirs(sd, exist_ok=True)
    fname = slug + ext
    fpath = os.path.join(sd, fname)
    if os.path.exists(fpath):
        raise ValueError(f'ja existe: media/{_media_rel(setname, fname)}')
    if any(m['name'] == slug for m in _read_media(setname, media_dir)):
        raise ValueError(f'ja existe midia {slug!r} no set {setname!r}')
    if stream is not None and shutil.disk_usage(sd).free < length + _MEDIA_FREE_MIN:
        raise ValueError(f'sem espaco em disco pra {length // (1024 * 1024)} MB')
    entry = {'name': slug, 'file': _media_rel(setname, fname), 'kind': kind, 'fit': 'fit' if fit == 'fit' else 'fill', 'transition': ''}
    part = fpath + '.part'   # so vira o arquivo de verdade se chegou inteiro
    try:
        with open(part, 'wb') as f:
            if stream is None:
                f.write(data)
            else:
                left = length
                while left > 0:
                    buf = stream.read(min(_MEDIA_CHUNK, left))
                    if not buf:
                        raise ValueError(f'upload interrompido ({length - left} de {length} bytes)')
                    f.write(buf)
                    left -= len(buf)
        os.replace(part, fpath)
    except BaseException:
        if os.path.exists(part):
            os.remove(part)
        raise
    # sem o proprio arquivo: _read_media ja o adota da pasta (gravado logo acima)
    _write_media([m for m in _read_media(None, media_dir) if m['file'] != entry['file']] + [entry], tuning_path)
    return dict(entry, set=setname)


def delete_media(name, setname=None, tuning_path=None, media_dir=None):
    """Tira (name, setname) de MEDIA, apaga o arquivo, dropa a tecla. Se era o input ativo,
    volta pra webcam."""
    if setname is None:
        setname = _active_media_set()
    path = tuning_path or _cfg['tuning_path']
    hit = next((m for m in _read_media(setname, media_dir) if m['name'] == name), None)
    if hit is None:
        raise ValueError(f'nao existe midia {name!r} no set {setname!r}')
    _write_media([m for m in _read_media(None, media_dir)
                  if not (m['name'] == name and _media_set_of(m['file']) == setname)], path)
    fpath = os.path.join(_media_dir(media_dir), hit['file'])
    if os.path.isfile(fpath):
        os.remove(fpath)
    _rekey('MEDIA_KEYS', name, None, path)
    _remap_overlays({hit['file']: None}, path)
    _remap_scenes(files={hit['file']: None}, names={name: None}, tuning_path=path)
    fn = _cfg.get('on_set_input')
    if fn and (_state.get('video') or {}).get('mode') == 'media' \
            and (_state.get('video') or {}).get('name') == name:
        fn('video', 'webcam:')   # camera padrao do sistema (plat.default_cam)
    return name


# ---------------- miniatura dos canais da mesa (GET /thumb?src=) ----------------
_thumb_cache = {}   # caminho da midia -> (mtime, jpeg)


def _jpeg(args, data=None, vf='scale=240:-2'):
    try:
        r = subprocess.run(['ffmpeg', '-loglevel', 'error', *args, '-frames:v', '1', '-vf', vf,
                            '-q:v', '6', '-f', 'image2pipe', '-vcodec', 'mjpeg', '-'],
                           input=data, capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout or None


def thumb(src):
    """JPEG pequeno pro card do canal: midia = 1 frame do arquivo (cache por mtime); camera/tela =
    o frame que o native esta capturando agora (on_thumb). None = sem imagem (fonte parada)."""
    src = _base_key(src)
    if src.startswith(('webcam:', 'screen:')):
        fn = _cfg.get('on_thumb')
        got = fn(src) if fn else None
        if not got:
            return None
        data, w, h = got
        return _jpeg(['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-i', '-'], data)
    if not src or '..' in src:
        return None
    path = os.path.join(_media_dir(), src)
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return None
    hit = _thumb_cache.get(path)
    if hit and hit[0] == mt:
        return hit[1]
    jpg = None
    if os.path.splitext(path)[1].lower() in _MEDIA_EXT['video']:
        jpg = _jpeg(['-ss', '1', '-i', path])       # 1s adentro: evita o 1o frame preto
    jpg = jpg or _jpeg(['-i', path], vf='format=rgba,premultiply=inplace=1,scale=240:-2')  # transparente -> preto
    if jpg:
        _thumb_cache[path] = (mt, jpg)
    return jpg


# ---------------- camadas (overlay) de midia: OVERLAYS = [{file, opacity}] ----------------
# Ordem = de baixo pra cima, na ordem em que foram marcadas (a ultima marcada fica por cima).
# Vivo em _state['overlays'] (o native_synth compoe por frame em cima da fonte atual); gravado
# em tuning.OVERLAYS so quando save=True (soltar o slider / marcar/desmarcar) — igual o FX.
# modos de mistura das camadas de SHADER (camada de midia ignora). A ordem e' o indice que o
# native_synth passa pro shader de mistura (u_mode) — nao reordenar.
LAYER_BLENDS = ['normal', 'soma', 'tela', 'multiplicar', 'clarear']


def _chkey(o):
    """chave do CANAL da mesa: a mesma fonte pode estar 2x+ (item com 'dup': N >= 2) -> 'file#N'.
    BINDINGS e a selecao usam essa chave; o frame vem da fonte (_base_key). Staging/saida = '+<id>'."""
    return dash_data.node_key(o)


def _base_key(key):
    """'file#N' -> 'file' (a fonte de verdade de um canal repetido)."""
    b, sep, n = str(key or '').rpartition('#')
    return b if sep and n.isdigit() else str(key or '')


def _remap_key(key, files):
    """renomear/apagar na Biblioteca numa chave de canal ('file' ou 'file#N'). None = apagada."""
    b = _base_key(key)
    if b not in files:
        return key
    return files[b] + key[len(b):] if files[b] else None


def _norm_fx(lv):
    return {str(n): round(max(0.0, min(1.0, float(x))), 4) for n, x in dict(lv or {}).items()}


def _norm_rect(r):
    """[x, y, w, h] de um canal no canvas (0..1, origem em cima a esquerda; pode sair um pouco do
    canvas, o que sobra e' cortado). None = canvas inteiro (o padrao nao vai pro tuning.py)."""
    try:
        x, y, w, h = (float(v) for v in r)
    except (TypeError, ValueError):
        return None
    w, h = (round(max(0.02, min(4.0, v)), 4) for v in (w, h))
    x, y = (round(max(-2.0, min(2.0, v)), 4) for v in (x, y))
    return None if [x, y, w, h] == [0, 0, 1, 1] else [x, y, w, h]


# fontes de som de um knob com ♪ (= chaves do state no native: as 8 faixas + o kick), ordem do espectro
MOD_SOURCES = ('grave', 'medio', 'agudo',   # GRUPOS (dash_data.SOUND_GROUPS): a mais forte das faixas finas de cada um
               'subbass', 'lowmid', 'midrange', 'highmid', 'presence', 'treble_hi', 'brilho', 'air', 'kick',
               'm1', 'm2', 'm3', 'm4',   # m1..m4 = MACROS (faders no Palco): a mesma faixa lo->hi, movida a mao/MIDI
               'luz', 'mov',              # IMAGEM de entrada: brilho e movimento (dash_data.img_mod_levels)
               'lfo',                     # OSCILADOR no tempo da musica (dash v4: modulador como peca); forma em 'lfo'
               'energia', 'build', 'key_hue') + dash_data.TRACK_SIGNALS + dash_data.TRACK_GATES   # musica longa (+ TOM: cor do tom 0..1) + RASTREIO


NO_SRC = re.compile(r'no:[A-Za-z0-9_-]{1,24}')   # ATOMO v2 §8: brilho medio da saida do no' <id> (native grab_no)


def _norm_mod1(v, extra=True):
    """Um MOVIMENTO num knob -> {b, lo?, hi?, lfo?, modo?, ev?, env?, seg?, q?, id?, nome?, mais?} | None (dash_data: MOV_MODES).
    Lista solta = formato velho (so' b). 'disparo' pode vir sem b (a fonte e' o evento). mais = OUTROS ativadores no mesmo
    knob (cada um normalizado igual, sem 'mais' dentro; ate' 7): o motor soma (native _mod_total)."""
    v = {'b': v} if isinstance(v, list) else v
    if not isinstance(v, dict) or not isinstance(v.get('b', []), list):
        return None
    d = {'b': [b for b in MOD_SOURCES if b in (v.get('b') or [])] +
         [b for b in v.get('b') or () if isinstance(b, str) and NO_SRC.fullmatch(b)][:4]}   # no:<id> = o SINAL de um no'
    num = lambda q, k, lo, hi, df: round(max(lo, min(hi, float(q[k]))), 4) if isinstance(q.get(k), (int, float)) else df
    for k in ('lo', 'hi'):
        try:
            d[k] = round(max(0.0, min(1.0, float(v[k]))), 3)
        except (KeyError, TypeError, ValueError):
            pass
    if 'lfo' in d['b']:   # forma do LFO (dash_data.lfo): f, r = batidas por ciclo (1/16..64), ph = fase 0..1, st = passos
        q = v.get('lfo') if isinstance(v.get('lfo'), dict) else {}
        d['lfo'] = {'f': q.get('f') if q.get('f') in dash_data.LFO_SHAPES else 'sin',
                    'r': num(q, 'r', 1 / 16, 64.0, 4.0), 'ph': num(q, 'ph', 0.0, 1.0, 0.0)}
        st = [round(max(0.0, min(1.0, float(x))), 3) for x in q.get('st') or () if isinstance(x, (int, float))][:16] \
            if isinstance(q.get('st'), list) else []
        if isinstance(q.get('hz'), (int, float)) and q['hz'] > 0:   # FREQUENCIA em Hz: vale no lugar do r (dash_data.periodo)
            d['lfo']['hz'] = num(q, 'hz', dash_data.HZ_MIN, dash_data.HZ_MAX, 1.0)
        if d['lfo']['f'] == 'passos' and len(st) >= 2:
            d['lfo']['st'] = st
    if v.get('modo') in dash_data.MOV_MODES:
        d['modo'] = v['modo']
    e = v.get('ev') if isinstance(v.get('ev'), dict) else None
    if d.get('modo') == 'disparo' and e and _ev_ok(e.get('src')):
        ev = {'src': e['src']}
        if e.get('rel') and e['src'] in dash_data.SOUND_EVENTS:   # "sem som: segue o relogio" (native: contador kick~/golpe~)
            ev['rel'] = 1
        c = e.get('cond') if isinstance(e.get('cond'), dict) else {}
        if c.get('first'):
            ev['cond'] = {'first': 1}
        elif isinstance(c.get('b'), int) and 1 <= c['b'] <= 64:
            ev['cond'] = {'a': max(1, min(c['b'], int(c.get('a') or 1))), 'b': c['b']}
        elif isinstance(c.get('n'), int) and 2 <= c['n'] <= 64:
            ev['cond'] = {'n': c['n']}
        elif isinstance(c.get('p'), (int, float)) and 0 < c['p'] < 1:
            ev['cond'] = {'p': round(float(c['p']), 3)}
        d['ev'] = ev
        q = v.get('env') if isinstance(v.get('env'), dict) else {}
        d['env'] = {'a': num(q, 'a', 0.0, 16.0, 0.0), 'd': num(q, 'd', 1 / 16, 64.0, 0.5)}
        if isinstance(q.get('h'), (int, float)) and q['h'] > 0:   # SEGURA (2026-12-06): batidas no topo antes de cair
            d['env']['h'] = num(q, 'h', 0.0, 16.0, 0.0)
        if q.get('r') is not None:   # FREQUENCIA (envelope de relogio vira LFO; dash_data.env_ciclo): batidas por ciclo
            d['env']['r'] = num(q, 'r', 1 / 16, 64.0, 1.0)
        if isinstance(q.get('hz'), (int, float)) and q['hz'] > 0:
            d['env']['hz'] = num(q, 'hz', dash_data.HZ_MIN, dash_data.HZ_MAX, 1.0)
    elif d.get('modo') == 'disparo':
        del d['modo']                                   # disparo sem evento valido = movimento comum
    if d.get('modo') == 'botao':   # ENVELOPE DE BOTAO (dash_data.btn_step): g = segurar(1)/disparar(0), a/r = knobs de tempo, q = quanto mexe
        q = v.get('btn') if isinstance(v.get('btn'), dict) else {}
        d['btn'] = {'g': 0 if q.get('g') == 0 else 1, **{k: num(q, k, 0.0, 1.0, dash_data.BTN_PADRAO[k]) for k in ('a', 'd', 's', 'r', 'q')}}
    if d.get('modo') == 'adsr':   # ADSR NO FIO (dash_data.adsr_step): ent = o alterador cujo sinal abre o gate; a/d/s/r = knobs 0..1
        q = v.get('adsr') if isinstance(v.get('adsr'), dict) else {}
        d['adsr'] = {k: num(q, k, 0.0, 1.0, dash_data.ADSR_PADRAO[k]) for k in ('a', 'd', 's', 'r')}
        if re.fullmatch(r'[A-Za-z0-9_-]{1,24}', str(v.get('ent') or '')):
            d['ent'] = str(v['ent'])
    if d.get('modo') == 'segue':
        q = v.get('seg') if isinstance(v.get('seg'), dict) else {}
        d['seg'] = {'a': num(q, 'a', 0.0, 5000.0, 10.0), 'r': num(q, 'r', 0.0, 10000.0, 200.0)}
    if (v.get('q') in MOD_SOURCES and v['q'] != 'lfo') or NO_SRC.fullmatch(str(v.get('q') or '')):   # quantidade movida por outro sinal
        d['q'] = v['q']
    if re.fullmatch(r'[A-Za-z0-9_-]{1,24}', str(v.get('id') or '')):   # MESMO id = o mesmo movimento em varios knobs
        d['id'] = str(v['id'])
    if isinstance(v.get('nome'), str) and v['nome'].strip():
        d['nome'] = v['nome'].strip()[:24]
    if v.get('pausa'):   # PAUSADO nesta ligacao (REC ARM do MIDI Mix, 2026-12-06): o knob/fader manda, o alterador nao
        d['pausa'] = 1
    if v.get('gira'):   # SEM FIM nesta ligacao (2026-12-18): o sinal e' a VELOCIDADE e o knob da' a volta (native _mod_total; so' em knob // volta:)
        d['gira'] = 1
    if extra and isinstance(v.get('mais'), list):
        mais = [x for x in (_norm_mod1(e, False) for e in v['mais'][:7]) if x]
        if mais:
            d['mais'] = mais
    return d if d['b'] or 'ev' in d or 'btn' in d or 'adsr' in d else None


LISTA_MAX = 32   # (12-20) arquivos na lista de uma fonte


def _lista_da_fonte(v):
    """(12-20, pedido: "lista por fonte") a LISTA de arquivos de uma fonte, limpa: caminhos de midia sem '..', sem repetir, ate' LISTA_MAX.
    Camera/tela nao entram (a lista e' de imagens e videos)."""
    out = []
    for f in v if isinstance(v, list) else ():
        f = str(f or '').replace('\\', '/').lstrip('/')
        if f and '..' not in f and not f.startswith(('webcam:', 'screen:', '@')) and f not in out:
            out.append(f)
    return out[:LISTA_MAX]


def _ev_ok(v):   # nome de EVENTO valido: o vocabulario + o COMPARADOR de um alterador (fase 3: 'cmp:<id>' sobe quando o sinal dele passa de 0,5)
    return isinstance(v, str) and (v in dash_data.EVENTS or bool(re.fullmatch(r'cmp:[A-Za-z0-9_-]{1,24}', v)))


def _acao_verb(k):   # (fase 3: EVENTO VIRA CABO) o que um evento faz no destino (proxima = 12-20: a fonte passa pro proximo da LISTA dela)
    return k in ('liga', 'desliga', 'alterna', 'tocar', 'proxima') or bool(re.fullmatch(r'opcao:\w{1,32}', str(k)))




def _mp(v):
    """(rodada 6b) o lugar escolhido de uma caixa no MAPA: [x, y] em px (zoom 1), 0..1e5 (o mapa comeca em 0) | None."""
    try:
        if not isinstance(v, (list, tuple)) or len(v) != 2 or any(isinstance(x, bool) for x in v):
            return None
        xy = [round(max(0, min(1e5, float(x)))) for x in v]
        return xy if all(x == x for x in xy) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _norm_overlays(items, dedupe=True):
    """dedupe=False na pilha de shaders: o mesmo .frag pode entrar 2x na mesma fonte (cada entrada
    com as suas forcas em 'fx')."""
    out, seen, aud = [], set(), False
    for it in items or []:
        if dedupe and isinstance(it, dict) and it.get('kind') in dash_data.NODE_KINDS:   # STAGING / SAIDA (grafo v5)
            n = _norm_node(it)
            if n and _chkey(n) not in seen:
                seen.add(_chkey(n))
                out.append(n)
            continue
        f = str((it or {}).get('file', '')).replace('\\', '/').lstrip('/')
        dup = int(it.get('dup') or 0) if str(it.get('dup') or '').isdigit() else 0
        ck = f'{f}#{dup}' if dup >= 2 else f
        if not f or '..' in f or (dedupe and ck in seen):
            continue
        seen.add(ck)
        o = {'file': f, 'opacity': round(max(0.0, min(1.0, float(it.get('opacity', 1.0)))), 3)}
        if dup >= 2:        # 2a+ vez da mesma fonte na mesa (canal proprio: pilha/modo/opacidade)
            o['dup'] = dup
        if it.get('blend') in LAYER_BLENDS[1:]:   # 'normal' (padrao) nao vai pro tuning.py
            o['blend'] = it['blend']
        if it.get('off'):   # desligada: fica na lista (posicao/opacidade lembradas), fora da saida
            o['off'] = 1
        if it.get('region') in ('subject', 'bg'):   # item da pilha so' no ASSUNTO / no FUNDO (ausente = tudo)
            o['region'] = it['region']
        if it.get('kick'):  # item da pilha so' na batida: opacidade x kick (native; kick 0 = nem desenha)
            o['kick'] = 1
        if it.get('in') in ('chain', 'src'):   # 'src' = le a fonte crua; ausente/'chain' = le o resultado dos de antes
            o['in'] = it['in']
        ins = [str(r) for r in it.get('ins') or () if r and '..' not in str(r)][:2] if isinstance(it.get('ins'), list) else []
        if ins:             # outras raias -> u_texture_1/2 ('fb' = a propria, 1 frame atras; '@id' = saida do modulo id)
            o['ins'] = ins
        if re.fullmatch(r'[A-Za-z0-9_-]{1,24}', str(it.get('id') or '')):   # id ESTAVEL do modulo (dash v4): ramo e entrada '@id'
            o['id'] = str(it['id'])
        if re.fullmatch(r'[A-Za-z0-9_-]{1,24}', str(it.get('espelho') or '')):   # ESPELHO: knobs/movimento do atomo <id>
            o['espelho'] = str(it['espelho'])
        pub = [n for n in it.get('pub') or () if isinstance(n, str) and re.fullmatch(r'[A-Za-z0-9_]{1,32}', n)][:16] \
            if isinstance(it.get('pub'), list) else []
        if pub:             # knobs PUBLICADOS (dash v4): o modo Show so mostra estes
            o['pub'] = pub
        post = [x for x in it.get('post') or () if isinstance(x, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,24}', x)][:8] \
            if isinstance(it.get('post'), list) else []
        if post:            # MODIFICADORES PARALELOS (ids na pilha POST_KEY): agem so' na saida DESTA peca
            o['post'] = list(dict.fromkeys(post))
        if re.fullmatch(r'[A-Za-z0-9_-]{1,24}', str(it.get('grp') or '')):   # GRUPO (atomo composto): itens seguidos
            o['grp'] = str(it['grp'])                                         # com o mesmo grp = 1 peca no dash
            if it.get('gname'):
                o['gname'] = str(it['gname'])[:40]
        if it.get('auto'):  # fonte com AUTO-NIVEL (native _auto_levels: faixa estavel na troca de camera/luz)
            o['auto'] = 1
        if it.get('fundo') in ('claro', 'escuro'):   # FUNDO da imagem transparente (logo, SVG); ausente = transparente (native _still_fundo)
            o['fundo'] = it['fundo']
        if it.get('audio') and not aud:   # 🔊 video = fonte de audio no lugar do PulseAudio (so' 1)
            o['audio'], aud = 1, True
        try:                # TOCAR DO PONTO (2026-12-08; a VELOCIDADE saiu): ini = a marca na barra do video (0..1 da duracao); 0 = ausente
            ini = round(max(0.0, min(1.0, float(it['ini']))), 4)
            if ini > 0:
                o['ini'] = ini
        except (KeyError, TypeError, ValueError):
            pass
        if it.get('rev'):   # INVERTER (toggle): o video toca de tras pra frente (native: o arquivo invertido em cache)
            o['rev'] = 1
        if it.get('pausa'):   # PAUSA (2026-12-08, toggle): o video congela no quadro de agora (native: o leitor para; com 🔊 o som tambem)
            o['pausa'] = 1
        lista = _lista_da_fonte(it.get('lista'))
        if lista:           # (12-20) LISTA da fonte: o que a tecla ▶▶ / o evento 'proxima' poe no lugar, um de cada vez (src_next). So' o file e' aberto
            o['lista'] = lista
        if isinstance(it.get('fx'), dict):   # forcas desta entrada da pilha (ausente = fx[shader] da fonte)
            o['fx'] = _norm_fx(it['fx'])
        if isinstance(it.get('mod'), dict):  # ♪ knob -> {b: faixas, lo, hi}: o som anda de lo a hi (native set_uniforms)
            m = {str(n): d for n, v in it['mod'].items() if (d := _norm_mod1(v))}
            if m:
                o['mod'] = m
        r = _norm_rect(it.get('rect'))
        if r:               # objeto no CANVAS (posicao/tamanho); ausente = canvas inteiro
            o['rect'] = r
        try:                # CAIXA no canvas do dash v5 (px do canvas; o native ignora); ausente = arrumada
            o['xy'] = [round(max(-1e5, min(1e5, float(v)))) for v in it['xy']][:2]
            if len(o['xy']) != 2:
                del o['xy']
        except (KeyError, TypeError, ValueError):
            pass
        if (mp := _mp(it.get('mp'))):   # (rodada 6b) o LUGAR que ele escolheu no MAPA (px, zoom 1); ausente = o lugar automatico; o native ignora
            o['mp'] = mp
        ac = {k: v for k, v in (it.get('acao') or {}).items() if isinstance(it.get('acao'), dict) and _acao_verb(k) and _ev_ok(v)
              and not v.endswith('.on')}
        if ac:              # ACAO por EVENTO (native): {liga|desliga|alterna: ev} = o LIGA; {tocar: ev} = o ▶ do video; {'opcao:<knob>': ev} = o seletor
            o['acao'] = ac
        est = {k: it['estado'][k] for k in ('semear', 'limpar') if isinstance(it.get('estado'), dict)
               and it['estado'].get(k) in dash_data.EVENTS and not it['estado'][k].endswith('.on')}
        if est:             # ATOMO COM ESTADO (v2 §6): evento que semeia / zera a memoria dele
            o['estado'] = est
        if isinstance(it.get('filhos'), dict):   # MODULOS FILHO (dash v5): lugar de cada escolha/chave, [dx, dy] RELATIVO ao no' (so' desenho)
            fi = {}
            for n, v in list(it['filhos'].items())[:12]:
                if re.fullmatch(r'[A-Za-z0-9_]{1,32}', str(n)) and isinstance(v, (list, tuple)) and len(v) == 2 \
                        and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
                    fi[str(n)] = [round(max(-1e4, min(1e4, float(x)))) for x in v]
            if fi:
                o['filhos'] = fi
        if it.get('fold'):  # caixa dobrada (so' o cabecalho, dash v5)
            o['fold'] = 1
        if it.get('semsaida'):   # (2026-12-05) a ULTIMA saida foi apagada: a cena nao migra (dash_data.migrate_graph); nada vai pro ar
            o['semsaida'] = 1
        if isinstance(it.get('n'), int) and 1 <= it['n'] <= 999:   # numero ESTAVEL da caixa (dash v5; a ordem e' a da SAIDA)
            o['n'] = it['n']
        out.append(o)
    return out


_ID = re.compile(r'[A-Za-z0-9_-]{1,24}')


def _norm_layer(L):
    """Camada de um staging/saida: {from: '@<id>', opacity, blend, off, mod: {opacity}, acao, rect} | None."""
    if not isinstance(L, dict) or not (str(L.get('from') or '').startswith('@') and _ID.fullmatch(str(L['from'])[1:])):
        return None
    o = {'from': str(L['from'])}
    try:
        a = round(max(0.0, min(1.0, float(L.get('opacity', 1.0)))), 3)
    except (TypeError, ValueError):
        a = 1.0
    if a != 1.0:
        o['opacity'] = a
    if L.get('blend') in LAYER_BLENDS[1:]:
        o['blend'] = L['blend']
    if L.get('off'):
        o['off'] = 1
    if isinstance(L.get('slot'), int) and L['slot'] >= 0:   # MIXER (mini TV): em qual jack o cabo esta' (0 = o de cima = na frente)
        o['slot'] = L['slot']
    if isinstance(L.get('mod'), dict):   # so' a opacidade da camada aceita movimento
        m = {'opacity': d for n, v in L['mod'].items() if n == 'opacity' and (d := _norm_mod1(v))}
        if m:
            o['mod'] = m
    ac = {k: L['acao'][k] for k in ('liga', 'desliga', 'alterna') if isinstance(L.get('acao'), dict) and _ev_ok(L['acao'].get(k))
          and not L['acao'][k].endswith('.on')}
    if ac:
        o['acao'] = ac
    r = _norm_rect(L.get('rect'))
    if r:
        o['rect'] = r
    return o


def _norm_node(it):
    """STAGING (kind 'mix') / SAIDA (kind 'out') do grafo v5 (dash_data: NODE_KINDS) -> dict limpo | None."""
    if not _ID.fullmatch(str(it.get('id') or '')):
        return None
    o = {'kind': it['kind'], 'id': str(it['id'])}
    if isinstance(it.get('n'), int) and 1 <= it['n'] <= 999:
        o['n'] = it['n']
    if isinstance(it.get('nome'), str) and it['nome'].strip():
        o['nome'] = it['nome'].strip()[:32]
    try:
        o['xy'] = [round(max(-1e5, min(1e5, float(v)))) for v in it['xy']][:2]
        if len(o['xy']) != 2:
            del o['xy']
    except (KeyError, TypeError, ValueError):
        pass
    if (mp := _mp(it.get('mp'))):   # (rodada 6b) o lugar escolhido no MAPA (= o das fileiras)
        o['mp'] = mp
    if it.get('fold'):
        o['fold'] = 1
    if it['kind'] == 'mix' and isinstance(it.get('jacks'), int) and 2 <= it['jacks'] <= 16:   # MARCA de mixer (entradas por `slot`); o numero nao limita nada (12-25)
        o['jacks'] = it['jacks']
    if it['kind'] == 'out':   # lugar da saida no PALCO (0..1, origem em cima); ausente = o palco inteiro
        r = _norm_rect(it.get('rect'))
        if r:
            o['rect'] = r
    o['layers'] = [x for x in (_norm_layer(L) for L in it.get('layers') or []) if x]
    return o


def state_cmd(b, state=None):
    """Botao semear/limpar de um atomo com ESTADO: sobe o contador manual {id: {op: n}} (o native compara com o que viu)."""
    state = _state if state is None else state
    if b.get('op') not in ('semear', 'limpar') or not re.fullmatch(r'[A-Za-z0-9_-]{1,24}', str(b.get('id') or '')):
        raise ValueError('id/op invalido')
    c = state.setdefault('st_cmd', {}).setdefault(str(b['id']), {})
    c[b['op']] = c.get(b['op'], 0) + 1
    return {'id': b['id'], b['op']: c[b['op']]}


def _foto_fora(cena):
    """a mesa de uma cena FORA DO AR nos campos do scene_capture (nao gravada ainda = a de _persist['sai'])"""
    cap = _persist['sai'].get(cena)
    todas = getattr(_tuning, 'SCENES', None)
    c = _foto_fora.cache
    if c and c[0] == cena and c[1] is todas and c[2] is cap:   # (o SSE pergunta 30x por segundo; _tx troca a lista a cada gravacao)
        return c[3]
    sc = cap or _find_scene(cena)
    out = {'selected': sc.get('selected') or '', 'sources': _norm_overlays(sc.get('sources') or []), 'bindings': _norm_bindings(sc.get('bindings') or {}),
           'pool': None, 'grade': sc.get('grade')}
    _foto_fora.cache = (cena, todas, cap, out)
    return out


_foto_fora.cache = None


def _poe_fora(cena, **campos):
    """muda a mesa de uma cena fora do ar (so' memoria); se ela e' a PROXIMA, a previa ja' ve"""
    with _GRID_LOCK:
        antes = _foto_fora(cena)
        cap = _persist['sai'][cena] = dict(antes, **campos)
        if _state is not None and _state.get('scene_cue') == cena:
            _state['scene_cue_sc'] = {'overlays': cap['sources'], 'bindings': cap['bindings'], 'grade': cap['grade'] or {}}
            fontes = lambda c: {(o.get('file'), o.get('audio')) for o in c['sources'] if not o.get('kind')}
            if fontes(cap) != fontes(antes):
                _state['scene_cue_t'] = time.monotonic() - 1.0   # fonte nova na PROXIMA: o native confere os leitores ja' (chave nova, sem o PROX_S)


def _grava_fora(cena):
    """o disco da cena fora do ar (_SHOW_LOCK antes da _GRID_LOCK)"""
    with _trava_show():
        cap = _persist['sai'].get(cena)
        if cap is None:
            return
        _write_scenes(_read_scenes())
        with _GRID_LOCK:   # (mexeram de novo no meio: a foto nova espera a gravacao dela)
            if _persist['sai'].get(cena) is cap:
                _persist['sai'].pop(cena, None)


def _fora_sync(cena):
    """o historico da mescla termina SEMPRE na mesa de agora: 1a vez, ou mudou por outro caminho (midia renomeada, passou pelo ar) = entra a versao nova"""
    f = _foto_fora(cena)
    for key, v in (('overlays', f['sources']), ('bindings', f['bindings'])):
        h, j = _hist(key, cena), json.dumps(v)
        if not h or (h[-1][2] != j and json.loads(h[-1][2]) != v):
            h.append((rev_bump('fora'), '', j))
    return f


def _set_layers(key, var, items, save, tuning_path, comment, live=True):
    """Mecanica comum das camadas (midia e shader): _state[key] ao vivo; save=True reescreve o
    bloco `var = [...]` do tuning.py (acrescenta no fim se o tuning.py ainda nao tem o bloco).
    live=False = so' grava (troca de cena em segundo plano: o estado vivo ja' foi posto)."""
    clean = _norm_overlays(items)
    if _fora() and live and key == 'overlays':
        _poe_fora(_fora(), sources=clean)
        _mesa_log('overlays', rev_bump(key), clean)
        if save:
            _grava_fora(_fora())
        return clean
    if _state is not None and live:
        _state[key] = clean
        if key == 'overlays':
            _vivo.add('OVERLAYS')
        n_ = rev_bump(key)   # (fase 3) mudanca VIVA da mesa = revisao nova (mesmo sem gravar)
        if key == 'overlays':
            _mesa_log('overlays', n_, clean)
    if save:
        if _state is not None and live and key == 'overlays':
            _grava_mesa(tuning_path)   # (fase 5) a mesa VIVA inteira, depois de quem mudou por ultimo (nunca uma foto mais velha)
        else:
            with _trava_show():
                _tx(tuning_path, {var: (_linhas(clean), [dict(o) for o in clean])}, add={var: comment})
    return clean


_ADD_MESA = {'OVERLAYS': 'camadas de midia por cima da fonte (dash, aba Visuals)',
             'BINDINGS': 'fonte/midia -> shaders dela (+ forca dos efeitos), dash aba Visuals > Sets'}


def _grava_mesa(tuning_path=None):
    """(fase 5) GRAVA a mesa viva (OVERLAYS + BINDINGS) numa gravacao so': a foto e' tirada DENTRO da trava do show (quem grava por
    ultimo grava a mesa mais nova — antes cada pedido gravava a SUA lista e dois pedidos cruzados deixavam no disco a mais velha)."""
    if _fora():
        return _grava_fora(_fora())
    with _trava_show():
        with _GRID_LOCK:
            ov, bd = _norm_overlays(_current_layers('overlays', 'OVERLAYS')), _norm_bindings(_current_bindings())
            _vivo.difference_update(('OVERLAYS', 'BINDINGS'))   # (na foto: o que mexerem depois dela volta a marcar)
        with _se_falhar('OVERLAYS', 'BINDINGS'):
            _tx(tuning_path, {'OVERLAYS': (_linhas(ov), [dict(o) for o in ov]), 'BINDINGS': (_linhas_dict(bd), json.loads(json.dumps(bd)))},
                add=_ADD_MESA)


class _se_falhar:
    """gravou = nada; deu erro = os nomes continuam "so' ao vivo" (o fechar tenta de novo)"""
    def __init__(self, *nomes):
        self.nomes = nomes

    def __enter__(self):
        return self

    def __exit__(self, tipo, *_):
        if tipo is not None:
            _vivo.update(self.nomes)


def _current_layers(key, var):
    if _fora() and key == 'overlays':
        return list(_foto_fora(_fora())['sources'])
    ov = _state.get(key) if _state is not None else None
    return list(ov) if ov is not None else _norm_overlays(getattr(_tuning, var, []))


def _remap_layers(key, var, setter, mapping, tuning_path=None):
    """{file_antigo: file_novo | None} -> atualiza as camadas (renomear move, apagar tira)."""
    cur = _current_layers(key, var)
    if not any(o.get('file') in mapping for o in cur):
        return
    new = [dict(o, file=mapping[o['file']]) if o.get('file') in mapping else o for o in cur]
    setter([o for o in new if o.get('file') or o.get('kind')], save=True, tuning_path=tuning_path)


def set_overlays(items, save=False, tuning_path=None, live=True):
    return _set_layers('overlays', 'OVERLAYS', items, save, tuning_path, live=live, comment=
                       'camadas de midia por cima da fonte (dash, aba Visuals)')


def _current_overlays():
    return _current_layers('overlays', 'OVERLAYS')


def _remap_overlays(mapping, tuning_path=None):
    _remap_layers('overlays', 'OVERLAYS', set_overlays, mapping, tuning_path)


# ---------------- camadas de SHADER: SHADER_LAYERS = [{file, opacity}] ----------------
# Mesmo esquema das camadas de midia, so que `file` e' um caminho de shader (igual SHADER:
# 'image.frag' | 'presets/<set>/x.frag'). O native_synth desenha o SHADER ativo e depois cada
# camada, com a MESMA imagem de entrada e os mesmos uniforms, por cima (alpha = opacidade).
def set_shader_layers(items, save=False, tuning_path=None):
    return _set_layers('shader_layers', 'SHADER_LAYERS', items, save, tuning_path,
                       'camadas de shader por cima do shader ativo (dash, aba Visuals)')


def _current_shader_layers():
    return _current_layers('shader_layers', 'SHADER_LAYERS')


def _remap_shader_layers(mapping, tuning_path=None):
    _remap_layers('shader_layers', 'SHADER_LAYERS', set_shader_layers, mapping, tuning_path)


# ---------------- LIGAÇÕES fonte -> shaders: BINDINGS = {fonte: {shaders, fx}} ----------------
# A saida e' SO o que esta marcado em OVERLAYS (fontes vivas + midias, de baixo pra cima). Cada
# fonte passa pela SUA pilha: BINDINGS[fonte]['shaders'] = [{file, opacity, blend?}] (mesmo
# formato das camadas; ordem = de baixo pra cima) e BINDINGS[fonte]['fx'] = {shader: {nome: 0..1}}
# (forca de cada efeito DAQUELE shader NAQUELA fonte). Chave da fonte = a mesma de OVERLAYS:
# 'webcam:/dev/videoN' | 'screen:<monitor>' | arquivo de midia ('default/x.mp4'). Fica lembrado
# mesmo com a fonte desmarcada. Vivo em _state['bindings'].
POST_KEY = '~post'   # pilha dos modificadores paralelos da cena (fora da mistura; itens com id, lidos por 'post')


def _norm_bindings(b):
    out = {}
    for key, v in dict(b or {}).items():
        key = str(key).replace('\\', '/').lstrip('/')
        if not key or '..' in key or not isinstance(v, dict):
            continue
        fx = {}
        for sh, lv in dict(v.get('fx') or {}).items():
            if '..' in str(sh) or not isinstance(lv, dict):
                continue
            fx[str(sh)] = _norm_fx(lv)
        out[key] = {'shaders': _norm_overlays(v.get('shaders'), dedupe=False), 'fx': fx}
        mk = v.get('mask')   # mascara do ASSUNTO do canal: limiar + borda 0..1 (native SUBJECT_TH/SOFT)
        if isinstance(mk, dict):
            mk = {n: round(max(0.0, min(1.0, float(mk[n]))), 3) for n in ('th', 'soft') if n in mk}
            if mk:
                out[key]['mask'] = mk
        mt = v.get('matte')   # MASCARA DA CAIXA (dash v5): atomos de mascara; 'e' (padrao) = multiplica, 'ou' = o mais claro;
        if isinstance(mt, dict):   # cut = recortar (fora fica transparente) em vez de passar a entrada da caixa
            items = _norm_overlays(mt.get('items'), dedupe=False)
            if items:
                out[key]['matte'] = dict({'items': items}, **({'op': 'ou'} if mt.get('op') == 'ou' else {}),
                                         **({'cut': 1} if mt.get('cut') else {}))
    return out


def set_bindings(b, save=False, tuning_path=None, live=True):
    """Aplica as ligacoes ao vivo; save=True reescreve o bloco BINDINGS (acrescenta se nao tem)."""
    clean = _norm_bindings(b)
    if _fora() and live:
        _poe_fora(_fora(), bindings=clean)
        _mesa_log('bindings', rev_bump('bindings'), clean)
        if save:
            _grava_fora(_fora())
        return clean
    if _state is not None and live:
        _state['bindings'] = clean
        _vivo.add('BINDINGS')
        _mesa_log('bindings', rev_bump('bindings'), clean)
    if save:
        if _state is not None and live:
            _grava_mesa(tuning_path)
        else:
            with _trava_show():
                _tx(tuning_path, {'BINDINGS': (_linhas_dict(clean), json.loads(json.dumps(clean)))}, add={'BINDINGS': _ADD_MESA['BINDINGS']})
    return clean


def _current_bindings():
    if _fora():
        return json.loads(json.dumps(_foto_fora(_fora())['bindings']))
    b = _state.get('bindings') if _state is not None else None
    return json.loads(json.dumps(b)) if b is not None else _norm_bindings(getattr(_tuning, 'BINDINGS', {}))


def _remap_bindings(bindings, files=None, shaders=None):
    """Renomear/apagar na Biblioteca dentro de um dict de ligacoes (devolve um novo)."""
    files, shaders = files or {}, shaders or {}
    out = {}
    for key, v in bindings.items():
        nk = _remap_key(key, files)
        if not nk:
            continue
        ren = lambda xs: [dict(o, file=shaders[o['file']]) if o['file'] in shaders else o
                          for o in xs if shaders.get(o['file'], 1)]
        out[nk] = dict(v, shaders=ren(v.get('shaders', [])),   # o resto (mask, matte) segue junto
                       fx={shaders.get(sh, sh): lv for sh, lv in v.get('fx', {}).items() if shaders.get(sh, 1)})
        if v.get('matte'):
            out[nk]['matte'] = dict(v['matte'], items=ren(v['matte'].get('items') or []))
            if not out[nk]['matte']['items']:
                del out[nk]['matte']
    return out


def _remap_live_bindings(files=None, shaders=None, tuning_path=None):
    cur = _current_bindings()
    new = _remap_bindings(cur, files, shaders)
    if new != cur:
        set_bindings(new, save=True, tuning_path=tuning_path)


_media_cache = {'t': 0.0, 'of': None, 'dir': None, 'v': []}


def media_items(media_dir=None):
    """A biblioteca como o dash a mostra: tuning.MEDIA + arquivo solto na pasta de um set (_read_media).
    Native e selecao usam ESTA lista — com a crua, midia solta posta na mesa sumia da mistura e nao
    selecionava. Cache 1 s (o native chama varias vezes por frame); MEDIA regravado invalida na hora."""
    cur, now = getattr(_tuning, 'MEDIA', []), time.monotonic()
    if _media_cache['of'] is not cur or _media_cache['dir'] != media_dir or now - _media_cache['t'] > 1.0:
        _media_cache.update(t=now, of=cur, dir=media_dir, v=_read_media(media_dir=media_dir))
    return _media_cache['v']


def _media_by(field, value):
    return next((m for m in media_items() if m.get(field) == value), None)


def _source_key_of_input(ident):
    """id de /input ('media:<nome>' | 'webcam:..' | 'screen:..') -> chave de fonte (OVERLAYS)."""
    ident = str(ident or '')
    if ident.startswith('media:'):
        m = _media_by('name', ident[6:])
        return m['file'] if m else ''
    return '' if ident == 'media' else ident


def _input_of_source_key(key):
    """chave de fonte -> id de /input (pra a captura/analise seguir a fonte SELECIONADA)."""
    key = str(key or '')
    if key.startswith(('webcam:', 'screen:')) or not key:
        return key
    m = _media_by('file', key)
    return 'media:' + m['name'] if m else ''


def _current_selected():
    """fonte SELECIONADA (a que a lista de efeitos mostra; nao mexe na saida)."""
    sel = (_state or {}).get('selected')
    if sel:
        return sel
    v = (_state or {}).get('video') or {}
    if v.get('mode') == 'media' and v.get('name'):
        return _source_key_of_input('media:' + v['name'])
    return (_state or {}).get('video_id', '') or ''


def set_source_fit(key, fit, tuning_path=None):
    """preencher ('fill' = estica pra cobrir a saida) / encaixar ('fit' = inteira, com margens) de
    uma CAMERA/TELA -> bloco SOURCE_FIT (so guarda os 'fit'; ausente = 'fill'). Midia guarda o
    dela no item de MEDIA (POST /media). Vale em todos os sets, igual o da midia."""
    key = str(key or '')
    if not key.startswith(('webcam:', 'screen:')):
        raise ValueError(f'nao e camera/tela: {key!r}')
    cur = dict(getattr(_tuning, 'SOURCE_FIT', None) or {})
    if fit == 'fit':
        cur[key] = 'fit'
    else:
        cur.pop(key, None)
    _tx(tuning_path, {'SOURCE_FIT': (_linhas_dict({k: cur[k] for k in sorted(cur)}, val=lambda v: '"fit"', ascii=True), cur)},
        add={'SOURCE_FIT': 'camera/tela: "fit" = encaixa com margens (ausente = estica pra preencher), dash aba Visuals > Sets'})
    fn = _cfg.get('on_set_input')     # a capturada (selecionada) respawna com o -vf novo
    if fn and (_state or {}).get('video_id') == key:
        fn('video', key)
    return 'fit' if fit == 'fit' else 'fill'


def select_source(key):
    """Seleciona a fonte (clique no nome): a lista de efeitos passa a ser a dela, e a captura/
    analise (aba Source Image) segue ela. NAO muda a saida — so o que esta marcado conta."""
    key = str(key or '')
    if _fora():   # (a captura e a analise seguem na cena no ar)
        _poe_fora(_fora(), selected=key)
        return key
    if key.startswith('@'):   # fileira que nasce da saida de um modulo (dash v4): nada pra capturar
        if _state is not None:
            _state['selected'] = key
        return key
    ident = _input_of_source_key(_base_key(key))   # canal repetido ('file#2') captura a fonte dele
    if not ident:
        raise ValueError(f'fonte desconhecida: {key!r}')
    if _state is not None:
        _state['selected'] = key
    fn = _cfg.get('on_set_input')
    if fn:
        fn('video', ident)
    return key


# O 'pool' SAIU (2026-12-18, "desconfigurou uma cena sozinha"): cada cena tinha uma lista do que estava DISPONIVEL (resto da bandeja, que
# ja' nao tinha tela) e o motor escondia, calado, o efeito ou a fonte da mesa que nao estivesse nela. O dash gravou a lista da cena ANTERIOR
# na nova e a Bandeira, o Brilhar e as Linhas pararam com o cabo no lugar. Regra: O QUE ESTA' NA MESA FUNCIONA. Cena antiga que ainda traz o
# campo: ninguem le, e ele some na proxima gravacao dela (scene_capture: 'pool' None).
# ---------------- SETS (cenas): SCENES = [{...}], SCENE = "<nome do ativo>" ----------------
# Um set guarda TUDO que o Visuals mostra: 'sources' (as fontes/midias MARCADAS = a saida, igual
# OVERLAYS), 'bindings' (os shaders + forcas de cada fonte, igual BINDINGS) e 'selected' (a fonte
# selecionada na lista). O set ATIVO e' o estado ao vivo: toda edicao auto-salva nele
# (save_active_scene). Set no formato antigo (fonte principal + shader global) e' convertido na
# leitura (_upgrade_scene). Trocar de set = apply_scene (o native_synth
# chama no fim de um frame, pra capturar a imagem que sai e rodar a transicao de ENTRADA do set
# — campo 'transition': '' = TRANSITION_DEFAULT, 'none' = corte seco, '<x>.glsl').
# Tecla (campo 'key') troca de set na janela do native_synth ou no dash.
_persist = _fica('_persist', {'gen': 0, 'lock': threading.Lock()})   # gravacao da troca de cena em segundo plano
# 'sai' = {cena: a mesa dela no instante em que SAIU do ar}, ate' o disco ter (_read_scenes ja' le com ela). Sem isto o gesto que ainda
# nao tinha gravado (o fader do MIDI grava 0,3 s depois de parar) se perdia na troca: a cena voltava diferente de como foi deixada.
_persist.setdefault('sai', {})
_applying = _fica('_applying', [False])   # dentro do apply_scene: os setters nao auto-salvam (o set ja e' a fonte)


def _upgrade_scene(sc):
    """Formato antigo -> novo: a fonte principal vira uma fonte MARCADA (embaixo, 100%) e a pilha
    antiga (shader principal + camadas de shader, com o FX global) vira a pilha de CADA fonte
    marcada — o visual fica o mais proximo possivel do que era."""
    if 'sources' in sc:
        return sc
    sources = _norm_overlays(sc.get('overlays'))
    main = _source_key_of_input(sc.get('video', ''))
    if main and not any(o['file'] == main for o in sources):
        sources.insert(0, {'file': main, 'opacity': 1.0})
    stack = ([{'file': sc['shader'], 'opacity': 1.0}] if sc.get('shader') else []) + \
        _norm_overlays(sc.get('shader_layers'))
    fx = {o['file']: dict(sc.get('fx') or {}) for o in stack} if sc.get('fx') else {}
    return {'name': sc.get('name', ''), 'key': sc.get('key', ''), 'transition': sc.get('transition', ''),
            'selected': main or (sources[0]['file'] if sources else ''), 'sources': sources,
            'bindings': _norm_bindings({o['file']: {'shaders': stack, 'fx': fx} for o in sources})}


def _read_scenes():
    sai = dict(_persist['sai'])   # (lido ANTES do SCENES: quem sai daqui ja' esta' gravado la')
    out = [_upgrade_scene(dict(sc)) for sc in (getattr(_tuning, 'SCENES', None) or [])]
    return [_scene_with(sc, sai[sc.get('name')]) if sc.get('name') in sai else sc for sc in out]


def _active_scene_name():
    return str(getattr(_tuning, 'SCENE', '') or '')


_ADD_SHOW = {'SCENES': 'CENAS do show, NA ORDEM (◀ ▶, PROXIMA, GO e os REC ARM andam nela): fontes + camadas + shaders + forcas',
             'SCENE': ''}


def _write_show(scenes=None, active=None, tuning_path=None):
    """Cenas (SCENES) e a no ar (SCENE) numa GRAVACAO SO'. Acrescenta os blocos se o tuning.py e' antigo. json.dumps serve de
    literal Python (so' str/numero/lista/dict)."""
    vals = {}
    if scenes is not None:
        vals['SCENES'] = (_linhas(scenes, ascii=False), [dict(sc) for sc in scenes])
    if active is not None:
        vals['SCENE'] = (json.dumps(active, ensure_ascii=False), active)
    _tx(tuning_path, vals, add=_ADD_SHOW)


def _write_scenes(scenes, active=None, tuning_path=None):
    """Reescreve SCENES (e SCENE se `active`)."""
    _write_show(scenes, active, tuning_path=tuning_path)
    return scenes


# SO' CENAS (2026-12-05, pedido: "esquecer a ideia de sets e usar so' cenas — o tonebank nao tem sets"): os BANCOS DE CENAS
# (playlists montadas: SHOW_SETS/SHOW_SET, /set-cmd, desde 2026-12-02) SAIRAM. UMA lista, na ordem do SCENES: ◀ ▶, PROXIMA, GO e os
# REC ARM andam nela; o BANK do MIDI Mix so' troca a PAGINA de 8 (como num sintetizador: banco = o LUGAR, nao uma lista a montar).
def _scene_order():
    """Os nomes das cenas, na ordem (o que ◀ ▶ / PROXIMA / GO percorrem)."""
    return [sc.get('name') for sc in _read_scenes()]


@_no_show
def move_scene(name, to, tuning_path=None):
    """/scene-move {name, to}: arrastar na lista = a ordem das cenas (SCENES). Devolve a posicao final."""
    scenes = _read_scenes()
    sc = _find_scene(name, scenes)
    rest = [x for x in scenes if x is not sc]
    at = max(0, min(len(rest), int(to or 0)))
    _write_scenes(rest[:at] + [sc] + rest[at:], tuning_path=tuning_path)
    return at


@_no_show
def _migrate_banks(tuning_path=None):
    """(2026-12-05) tuning.py com BANCOS (SHOW_SETS): as cenas ficam na ordem dos bancos (o 1o banco primeiro; repetida = o 1o
    lugar; as de fora no fim) e SHOW_SETS vira [] (o _tx nao apaga variavel; vazio = nada a migrar). Idempotente."""
    raw = getattr(_tuning, 'SHOW_SETS', None) if _tuning is not None else None
    if not raw:
        return False
    order = []
    for s in raw:
        order += [n for n in (s.get('scenes') or []) if n not in order]
    pos = {n: i for i, n in enumerate(order)}
    scenes = sorted(_read_scenes(), key=lambda sc: pos.get(sc.get('name'), len(order)))   # sorted e' estavel: as de fora na mesma ordem
    _tx(tuning_path, {'SCENES': (_linhas(scenes, ascii=False), [dict(sc) for sc in scenes]), 'SHOW_SETS': ('[]', [])})
    return True


def scene_capture():
    """O estado ao vivo, nos campos de um set ('pool' None = o campo velho sai da cena). Um momento so' (a trava da grade)."""
    with _GRID_LOCK:
        g = _current_scene_grade()
        return {'selected': _current_selected(), 'sources': _current_overlays(), 'bindings': _current_bindings(),
                'pool': None, 'grade': g if (g['fx'] or not g['on']) else None}


def _scene_with(sc, cap):
    """sc atualizado com o capturado; campo None sai (json 'null' nao e' Python no tuning.py)."""
    new = dict(sc, **cap)
    return {k: v for k, v in new.items() if v is not None}


@_no_show
def save_active_scene(tuning_path=None):
    """Auto-save: copia o estado ao vivo pro set ativo (chamado depois de cada edicao)."""
    if _fora():
        return _grava_fora(_fora())
    if _applying[0] or _tuning is None or _state is None:
        return
    with _GRID_LOCK:   # (fase 5) QUAL cena esta' no ar e a MESA dela no mesmo instante: a troca de cena no motor muda os dois sob esta
        name, cap = _active_scene_name(), scene_capture()   # trava (antes dava pra gravar a mesa da cena NOVA dentro da VELHA)
        _persist['sai'].pop(name, None)   # (voltou pro ar antes de gravar: o vivo e' mais novo)
    scenes = _read_scenes()
    for sc in scenes:
        if sc.get('name') == name:
            new = _scene_with(sc, cap)
            if new != sc:
                sc.clear()          # substitui (update manteria campo que voltou a None: pool, grade)
                sc.update(new)
                _write_scenes(scenes, tuning_path=tuning_path)
            return


def _find_scene(name, scenes=None):
    sc = next((x for x in (scenes if scenes is not None else _read_scenes()) if x.get('name') == name), None)
    if sc is None:
        raise ValueError(f'scene desconhecida: {name!r}')
    return sc




def apply_scene(name, tuning_path=None, defer=False):
    """Carrega o set `name` no estado ao vivo e marca como ativo. Devolve o set.
    defer=True (loop GL): o estado vivo muda JA' e o tuning.py e' gravado numa thread — gravar
    (4 blocos + fsync) levava 10-17 ms DENTRO do frame da transicao = 1 frame perdido bem na troca.
    Trocas seguidas: so' a ultima grava (gen). Sem defer: com a trava do show (ninguem grava cena no meio)."""
    if defer:
        return _apply_scene(name, tuning_path, True)
    with _trava_show():
        return _apply_scene(name, tuning_path, False)


def _apply_scene(name, tuning_path, defer):
    scenes = _read_scenes()
    sc = _find_scene(name, scenes)
    path = tuning_path or _cfg['tuning_path']
    _applying[0] = True
    try:
        with lote_da_mesa('troca de cena'):   # (fase 5) a cena nova entra INTEIRA: nome, camadas, pilhas e imagem de uma vez (o motor, o SSE
            sai = _active_scene_name()        # e o auto-save veem a velha ou a nova, nunca camadas novas com pilhas velhas)
            if _state is not None and sai and sai != name:
                _persist['sai'][sai] = scene_capture()   # a que SAI fica como foi deixada (memoria; o disco grava junto com a troca)
            if _tuning is not None:
                _tuning.SCENE = name
            set_overlays(sc.get('sources') or [], tuning_path=path)
            set_bindings(sc.get('bindings') or {}, tuning_path=path)
            set_scene_grade(sc.get('grade') or {}, save=False)   # sem campo = neutra
            _mesa['fora'].pop(name, None)   # entrou no ar: a mescla dela passa a ser a da mesa viva
            _mesa['barreira'] = rev_now()   # (fase 3) um gesto calculado na cena ANTERIOR nao mescla na nova (409: a aba adota)
        if not defer:
            _grava_troca(name, sc, path)
        if sc.get('selected'):
            try:
                select_source(sc['selected'])
            except ValueError:
                pass                                    # fonte sumiu (camera desplugada, midia apagada)
    finally:
        _applying[0] = False
    if defer:
        _persist['gen'] += 1
        _persist['thr'] = threading.Thread(target=_persist_scene, args=(name, sc, path, _persist['gen']), daemon=True)
        _persist['thr'].start()
    return sc


def _grava_troca(name, sc, path):
    """O disco da troca (com a trava do show): a lista com a cena que saiu como foi deixada, a mesa VIVA e a imagem da cena."""
    foi = dict(_persist['sai'])
    _write_scenes(_read_scenes(), active=name, tuning_path=path)
    for n, cap in foi.items():   # gravadas; a que saiu DE NOVO no meio (outra mesa) espera a gravacao dela
        if _persist['sai'].get(n) is cap:
            _persist['sai'].pop(n, None)
    _grava_mesa(path)   # (fase 5) a mesa VIVA (se uma aba ja' mexeu depois da troca, e' a dela)
    set_scene_grade(sc.get('grade') or {}, save=True, tuning_path=path, autosave=False)


def _persist_scene(name, sc, path, gen):
    """So' GRAVA a troca de cena (o estado vivo ja' foi posto pelo apply_scene(defer=True))."""
    with _persist['lock'], _trava_show():
        if gen != _persist['gen']:      # trocou de novo enquanto esperava: a mais nova grava
            return
        try:
            _grava_troca(name, sc, path)
        except (OSError, KeyError) as e:
            print('cena: troca nao gravou no tuning.py, tento de novo ->', e, flush=True)
            t = threading.Timer(3, _persist_scene, (name, sc, path, gen))   # (disco cheio/sem permissao; trocou de cena no meio = a mais nova grava)
            t.daemon = True
            t.start()


def _cena_fora_do_ar(name):
    """a cena `name` como o native le uma que nao esta' na mesa: {overlays, bindings, grade}"""
    sc = _find_scene(name)
    return {'overlays': _norm_overlays(sc.get('sources') or []), 'bindings': _norm_bindings(sc.get('bindings') or {}),
            'grade': sc.get('grade') or {}}


def set_cue(name=None, step=0):
    """PROXIMA cena (preview, sem ir pro ar): por nome, ou step +-1 na ordem da lista (encoder MIDI; parte
    da proxima ou, sem ela, da ativa). '' = limpa. O native abre os VIDEOS dela, parados no 1o quadro, e desenha a
    previa quando pedida (state['scene_cue_sc']). Devolve o nome (ou '')."""
    names = _scene_order()
    _mesa['eco'] += 1
    if step and names:
        cur = _state.get('scene_cue') or _active_scene_name()
        i = names.index(cur) if cur in names else -1
        name = names[(i + (1 if step > 0 else -1)) % len(names)]
        if name == _active_scene_name():   # (BANK do MIDI, 2026-12-06: "ao voltar pra cena atual some o que esta' de proxima") = sem PROXIMA
            name = ''
    if not name:
        _state.pop('scene_cue', None)
        _state.pop('scene_cue_sc', None)
        return ''
    _state['scene_cue_sc'] = _cena_fora_do_ar(name)
    _state['scene_cue_t'] = time.monotonic()   # (o native abre os videos dela so' se ela ficar marcada um instante)
    _state['scene_cue'] = name
    return name


GO_GUARD_S = 0.5   # GO DUPLO (2026-12-02, como o "double GO protection" do QLab): 2 GO em menos que isso = o 2o nao conta


@_no_show
def take_cue():
    """GO: a proxima vai pro ar (transicao + quantizacao de sempre) e fica SEM proxima (o BANK / um clique escolhe
    a outra). Devolve a que entrou ('' = GO duplo ignorado)."""
    name = _state.get('scene_cue')
    if not name:
        raise ValueError('nenhuma cena marcada como proxima')
    t = time.monotonic()
    if t - _state.get('go_t', -1e9) < GO_GUARD_S:   # botao que quica / 2 toques sem querer: nao pula uma cena
        return ''
    _state['go_t'] = t
    request_scene(name)
    set_cue('')   # (2026-12-06, pedido: "que nao tenha proxima cena ate' usar o bank") o GO nao marca a seguinte: sem PROXIMA
    return name


def request_scene(name):
    """Pedido de troca vindo do dash / tecla: valida e deixa pro loop GL aplicar no fim do
    frame (ele captura a imagem que sai pra transicao). Sem loop GL (testes): aplica direto."""
    _find_scene(name)
    grid_flush()   # a acao por evento da cena que SAI vai pro disco antes da troca (F2)
    if _state is not None and _state.get('gl_running'):
        _state['scene_pending'] = {'name': name, 'transition': True, 'sc': _cena_fora_do_ar(name)}   # (sc: esperando a batida, os videos ja' abrem)
    else:
        apply_scene(name)
    return name


@_no_show
def create_scene(name, tuning_path=None):
    """Set novo = copia do estado ao vivo; vira o ativo (sem transicao: a imagem e' a mesma)."""
    name = str(name).strip()
    if not name:
        raise ValueError('nome vazio')
    scenes = _read_scenes()
    if any(sc.get('name') == name for sc in scenes):
        raise ValueError(f'scene ja existe: {name}')
    scenes.append(_scene_with({'name': name, 'key': '', 'transition': ''}, scene_capture()))
    _write_show(scenes, name, tuning_path=tuning_path)
    return name


@_no_show
def rename_scene(name, newname, tuning_path=None):
    newname = str(newname).strip()
    scenes = _read_scenes()
    sc = _find_scene(name, scenes)
    if not newname:
        raise ValueError('nome vazio')
    if newname != name and any(x.get('name') == newname for x in scenes):
        raise ValueError(f'scene ja existe: {newname}')
    sc['name'] = newname
    active = newname if _active_scene_name() == name else None
    _write_show(scenes, active, tuning_path=tuning_path)
    _persist['sai'].pop(name, None)   # (o _read_scenes de cima ja' trouxe a foto: esta' gravada com o nome novo)
    _mesa['fora'].pop(name, None)
    if _state is not None:   # (fase 5) a PROXIMA e a troca pendente seguem o nome (antes: a PROXIMA ficava com o velho e o GO dava 400)
        if _state.get('scene_cue') == name:
            _state['scene_cue'] = newname
        pend = _state.get('scene_pending')
        if isinstance(pend, dict) and pend.get('name') == name:
            pend['name'] = newname
    return newname


@_no_show
def delete_scene(name, tuning_path=None):
    """Apaga um set (tem que sobrar pelo menos 1). Se era o ativo, vai pro primeiro que sobrou."""
    scenes = _read_scenes()
    _find_scene(name, scenes)
    if len(scenes) <= 1:
        raise ValueError('precisa sobrar pelo menos uma scene')
    scenes = [x for x in scenes if x.get('name') != name]
    was_active = _active_scene_name() == name
    _write_show(scenes, None, tuning_path=tuning_path)
    _persist['sai'].pop(name, None)
    _mesa['fora'].pop(name, None)
    if _state is not None and _state.get('scene_cue') == name:   # (fase 5) a PROXIMA apagada sai (antes apontava pra cena que nao existe)
        set_cue('')
    if was_active:
        request_scene(scenes[0]['name'])
    return name


@_no_show
def set_scene_key(name, key, tuning_path=None):
    """Tecla (a-z/0-9) do set; '' desvincula. Tecla e' unica: sai de outro set que a tinha."""
    key = str(key or '').lower()
    if key and not re.fullmatch(r'[a-z0-9]', key):
        raise ValueError(f'tecla invalida: {key!r}')
    scenes = _read_scenes()
    sc = _find_scene(name, scenes)
    for x in scenes:
        if key and x.get('key') == key:
            x['key'] = ''
    sc['key'] = key
    _write_scenes(scenes, tuning_path=tuning_path)
    return key


@_no_show
def set_scene_transition(name, tn, tuning_path=None):
    """Transicao de ENTRADA do set: '' (padrao), 'none' (corte seco) ou um .glsl existente."""
    tn = str(tn or '')
    if tn not in ('', 'none') and tn not in _list_transitions():
        raise ValueError(f'transicao desconhecida: {tn!r}')
    scenes = _read_scenes()
    _find_scene(name, scenes)['transition'] = tn
    _write_scenes(scenes, tuning_path=tuning_path)
    return tn


def scene_transition_name(name):
    """Nome do .glsl de entrada do set (resolvendo o padrao), ou 'none'."""
    try:
        tn = str(_find_scene(name).get('transition', '') or '')
    except ValueError:
        return 'none'
    return tn or str(getattr(_tuning, 'TRANSITION_DEFAULT', 'none') or 'none')


@_no_show
def _remap_scenes(files=None, shaders=None, names=None, trans=None, tuning_path=None):
    """Renomear/apagar na Biblioteca -> atualiza as referencias em TODOS os sets e nas ligacoes
    vivas. files: {file de midia: novo | None}; shaders: {caminho: novo | None};
    trans: {x.glsl: novo | ''}. (`names` sobrou do formato antigo: midia agora e' chave por file.)"""
    files, shaders, trans = files or {}, shaders or {}, trans or {}
    if files or shaders:
        _remap_live_bindings(files, shaders, tuning_path)
    scenes = _read_scenes()
    changed = False
    for sc in scenes:
        before = json.dumps(sc, sort_keys=True)
        sc['sources'] = [dict(o, file=files[o['file']]) if o.get('file') in files else o
                         for o in sc.get('sources') or [] if files.get(o.get('file'), 1)]
        sc['bindings'] = _remap_bindings(sc.get('bindings') or {}, files, shaders)
        if sc.get('selected') and _base_key(sc['selected']) in files:
            sc['selected'] = _remap_key(sc['selected'], files) or ''
        if sc.get('transition') in trans:
            sc['transition'] = trans[sc['transition']]
        changed |= json.dumps(sc, sort_keys=True) != before
    if changed:
        _write_scenes(scenes, tuning_path=tuning_path)


# ---------------- ARQUIVO DE CENAS (2026-12-17): todas as cenas num .prisma (arquivo_cenas.py = o zip; aqui = as cenas de verdade) ----------------
# E' COPIA: o show vivo segue no tuning.py. Os arquivos moram em <raiz>/cenas/; antes de abrir um, a pasta cenas/copias/ ganha as cenas de agora
# (um .prisma sem midia + o tuning.py inteiro). O que e' da MAQUINA (camera, telao, silencio, lugares) nunca vai.
_CENAS = os.path.join(_ROOT, 'cenas')
_COPIAS_N = 20   # quantas copias automaticas ficam
_arq_job = _fica('_arq_job', {'lock': threading.Lock(), 'que': '', 'feito': 0, 'total': 0})
_arq_cache = {}


def _pastas():
    return {'media': _MEDIA, 'shaders': _SHADERS, 'transitions': _TRANS}


def _versao():
    """A versao do app empacotado (o arquivo VERSION ao lado do binario); rodando do repositorio = ''."""
    try:
        with open(os.path.join(os.path.dirname(os.path.realpath(sys.executable)), 'VERSION'), encoding='utf-8') as f:
            return f.read(60).strip() if getattr(sys, 'frozen', False) else ''
    except OSError:
        return ''


def _entregues():
    """{'shaders/x.frag': sha1} do que o app entregou (updater.sync_data) | None (repositorio: nao da' pra saber o que e' do usuario)."""
    try:
        with open(os.path.join(_ROOT, '.entregue.json'), encoding='utf-8') as f:
            return {k.replace('\\', '/'): v for k, v in json.load(f).items()}
    except (OSError, ValueError, AttributeError):
        return None


def _arq_path(arq):
    """'show.prisma' | 'copias/x.prisma' -> o caminho; so' dentro de cenas/."""
    arq = str(arq or '')
    pasta, _, nome = arq.rpartition('/')
    if pasta not in ('', 'copias') or not nome.endswith(arquivo_cenas.EXT) or nome.startswith('.') or re.search(r'[\\:\x00]', nome):
        raise ValueError(f'arquivo de cenas desconhecido: {arq!r}')
    p = os.path.join(_CENAS, pasta, nome)
    if not os.path.isfile(p):
        raise ValueError(f'não achei {nome!r} na pasta das cenas')
    return p


class _Arq:
    """Um trabalho de arquivo por vez (salvar, abrir, enviar), com o andamento pro painel."""
    def __init__(self, que):
        self.que = que

    def __enter__(self):
        if not _arq_job['lock'].acquire(blocking=False):
            raise ValueError(f"espere: {_arq_job['que'] or 'outro arquivo'}")
        _arq_job.update(que=self.que, feito=0, total=0)
        return lambda a, b: _arq_job.update(feito=a, total=b)

    def __exit__(self, *_):
        _arq_job.update(que='', feito=0, total=0)
        _arq_job['lock'].release()


def _arq_resumo(p, arq):
    st = os.stat(p)
    k = (st.st_mtime_ns, st.st_size)
    if _arq_cache.get(p, (None,))[0] != k:
        try:
            i = arquivo_cenas.ler(p)
            d = {'cenas': [sc['name'] for sc in i['cenas']], 'midias': len(i['midia']), 'dentro': sum(m['dentro'] for m in i['midia']),
                 'midi': len(i['midi']['map']) + sum(len(m) for m in i['midi']['scenes'].values() if isinstance(m, dict))}
        except (ValueError, OSError) as e:
            d = {'ruim': str(e)}
        _arq_cache[p] = (k, d)
    return dict(_arq_cache[p][1], arq=arq, nome=os.path.basename(p)[:-len(arquivo_cenas.EXT)], tam=st.st_size, t=st.st_mtime)


def arquivos_de_cenas():
    """GET /cenas-arq: os .prisma guardados, as copias automaticas e quanto pesa a midia das cenas de agora."""
    def lista(sub):
        ps = glob.glob(os.path.join(glob.escape(os.path.join(_CENAS, sub)), '*' + arquivo_cenas.EXT))
        return sorted((_arq_resumo(p, (sub + '/' if sub else '') + os.path.basename(p)) for p in ps), key=lambda d: -d['t'])
    cenas = _read_scenes()
    md = [os.path.join(_MEDIA, f) for f in arquivo_cenas.usados(cenas)[0]]
    tem = [p for p in md if os.path.isfile(p)]
    return {'lista': lista(''), 'copias': lista('copias'), 'cenas': len(cenas), 'midias': len(tem), 'faltam': len(md) - len(tem),
            'peso': sum(os.path.getsize(p) for p in tem), 'que': _arq_job['que'], 'feito': _arq_job['feito'], 'total': _arq_job['total']}


def _cenas_agora():
    """(cenas, ativa) com a mesa viva ja' dentro da cena no ar. Com a trava do show."""
    grid_flush()
    save_active_scene()
    return _read_scenes(), _active_scene_name()


def salva_cenas(nome, com_midia=True, midi=None, sobre=False):
    """/cenas-salvar: todas as cenas num arquivo de cenas/. `sobre` = pode trocar um com o mesmo nome."""
    nome = arquivo_cenas.nome_de_arquivo(nome)
    if not nome:
        raise ValueError('dê um nome ao arquivo')
    dst = os.path.join(_CENAS, nome + arquivo_cenas.EXT)
    if os.path.exists(dst) and not sobre:
        raise ValueError(f'já existe um arquivo com o nome “{nome}”')
    with _Arq('salvando') as conta:
        with _trava_show():
            cenas, ativa = _cenas_agora()
        out = arquivo_cenas.salvar(dst, cenas, _pastas(), ativa, _read_media(), com_midia, midi, str(getattr(_tuning, 'TRANSITION_DEFAULT', '') or ''),
                                   _versao(), _entregues(), conta)
    return dict(out, arq=os.path.basename(dst), nome=nome)


def _copia_antes(midi, tuning_path=None):
    """As cenas de agora em cenas/copias/ (um .prisma sem midia: nada e' apagado da midia) + o tuning.py como esta'. -> 'copias/<nome>.prisma'"""
    d = os.path.join(_CENAS, 'copias')
    os.makedirs(d, exist_ok=True)
    base = time.strftime('%Y-%m-%d %Hh%Mm%S')
    n, nome = 2, base
    while os.path.exists(os.path.join(d, nome + arquivo_cenas.EXT)):
        n, nome = n + 1, f'{base} {n}'
    cenas, ativa = _cenas_agora()
    arquivo_cenas.salvar(os.path.join(d, nome + arquivo_cenas.EXT), cenas, _pastas(), ativa, _read_media(), False, midi,
                         str(getattr(_tuning, 'TRANSITION_DEFAULT', '') or ''), _versao(), _entregues())
    shutil.copyfile(tuning_path or _cfg['tuning_path'], os.path.join(d, nome + '.tuning.py'))
    for velho in sorted(glob.glob(os.path.join(glob.escape(d), '*' + arquivo_cenas.EXT)), key=os.path.getmtime)[:-_COPIAS_N]:
        for p in (velho, velho[:-len(arquivo_cenas.EXT)] + '.tuning.py'):
            if os.path.exists(p):
                os.remove(p)
    return f'copias/{nome}{arquivo_cenas.EXT}'


def _cena_de_fora(sc):
    """Uma cena que veio de um arquivo, pela mesma peneira das nossas (camadas, pilhas, tecla, transicao que existe)."""
    sc = _upgrade_scene(dict(sc))
    tn = str(sc.get('transition') or '')
    key = str(sc.get('key') or '').lower()
    out = dict(sc, sources=_norm_overlays(sc.get('sources') or []), bindings=_norm_bindings(sc.get('bindings') or {}),
               key=key if re.fullmatch(r'[a-z0-9]', key) else '', transition=tn if tn == 'none' or tn in _list_transitions() else '',
               selected=str(sc.get('selected') or ''))
    return arquivo_cenas.limpa({k: v for k, v in out.items() if k != 'pool' and not (k == 'grade' and not isinstance(v, dict))})


def abre_cenas(arq, modo='somar', midi=None, tuning_path=None):
    """/cenas-abrir: 'somar' = as cenas do arquivo depois das de agora (nada do que esta' no ar muda) | 'trocar' = so' as do arquivo, e a que
    estava no ar nele entra. Antes: a copia. Falhou = as cenas de agora ficam como estavam."""
    if modo not in ('somar', 'trocar'):
        raise ValueError(f'modo desconhecido: {modo!r}')
    path, pastas = _arq_path(arq), _pastas()
    with _Arq('abrindo') as conta:
        ind, troca, criados, faltam = arquivo_cenas.instalar(path, pastas, conta)   # (demora: fora da trava)
        try:
            novas = [_cena_de_fora(sc) for sc in arquivo_cenas.remapeia(ind['cenas'], troca)]
            with _trava_show():
                copia = _copia_antes(midi, tuning_path)
                _poe_midia(ind['midia'], troca['midia'], criados, tuning_path)
                if modo == 'somar':
                    lista, vira = arquivo_cenas.soma(_read_scenes(), novas)
                    _write_show(lista, None, tuning_path=tuning_path)
                else:
                    lista, vira = novas, {}
                    if _state is not None:
                        set_cue('')
                        _state.pop('scene_pending', None)
                    # SCENE '' ate' a nova entrar: com uma cena de MESMO nome nas duas listas, o auto-save gravaria a mesa velha dentro da nova
                    _write_show(lista, '', tuning_path=tuning_path)
        except BaseException:
            arquivo_cenas.desfaz(criados, pastas)
            raise
        ativa = ''
        if modo == 'trocar':
            td = troca['transicoes'].get(ind['transicao'], ind['transicao'])
            if td == 'none' or td in _list_transitions():
                set_transition_default(td, tuning_path)
            ativa = ind['ativa'] if any(sc['name'] == ind['ativa'] for sc in lista) else lista[0]['name']
            if tuning_path:
                apply_scene(ativa, tuning_path)
            else:
                request_scene(ativa)
    return {'modo': modo, 'cenas': [vira.get(sc['name'], sc['name']) for sc in novas], 'vira': {a: b for a, b in vira.items() if a != b}, 'ativa': ativa,
            'midi': arquivo_cenas.remapeia_midi(ind['midi'], vira), 'faltam': faltam, 'novos': len(criados),
            'renomeados': {a: b for t in troca.values() for a, b in t.items()}, 'copia': copia}


def _poe_midia(itens, troca, criados, tuning_path=None):
    """As midias que chegaram entram na biblioteca com o jeito delas (preencher, rebater); as que ja' eram daqui ficam como estao."""
    chegou = {rel for pasta, rel in criados if pasta == 'media'}
    atuais = [m for m in _read_media() if m['file'] not in chegou]
    nomes = {(_media_set_of(m['file']), m['name']) for m in atuais}
    for m in itens:
        f = troca.get(m['file'], m['file'])
        if f not in chegou:
            continue
        stem = os.path.splitext(os.path.basename(f))[0]
        nome = str(m.get('name') or stem) if f == m['file'] else stem
        nome, n, base = nome, 2, nome
        while (_media_set_of(f), nome) in nomes:
            nome, n = f'{base}-{n}', n + 1
        nomes.add((_media_set_of(f), nome))
        atuais.append({'name': nome, 'file': f, 'kind': _media_kind_for(os.path.splitext(f)[1].lower()) if m.get('kind') not in ('image', 'video') else m['kind'],
                       'fit': m.get('fit'), 'transition': m.get('transition'), 'bounce': m.get('bounce')})
    if chegou:
        _write_media(atuais, tuning_path)


def recebe_cenas(nome, stream, length):
    """/cenas-enviar: um .prisma de fora (pendrive, outro PC) -> cenas/. So' fica se for mesmo um arquivo de cenas."""
    nome = arquivo_cenas.nome_de_arquivo(os.path.basename(str(nome).replace('\\', '/')))
    if not nome:
        raise ValueError('arquivo sem nome')
    os.makedirs(_CENAS, exist_ok=True)
    if shutil.disk_usage(_CENAS).free < length + _MEDIA_FREE_MIN:
        raise ValueError(f'sem espaço em disco pra {length // 1000000} MB')
    with _Arq('recebendo') as conta:
        part, left = os.path.join(_CENAS, '.chegando.part'), length
        try:
            with open(part, 'wb') as f:
                while left > 0:
                    b = stream.read(min(_MEDIA_CHUNK, left))
                    if not b:
                        raise ValueError('o envio parou no meio')
                    f.write(b)
                    left -= len(b)
                    conta(length - left, length)
            arquivo_cenas.ler(part)
            n, livre = 2, nome
            while os.path.exists(os.path.join(_CENAS, livre + arquivo_cenas.EXT)):
                n, livre = n + 1, f'{nome} {n}'
            os.replace(part, os.path.join(_CENAS, livre + arquivo_cenas.EXT))
        finally:
            if os.path.exists(part):
                os.remove(part)
    return {'arq': livre + arquivo_cenas.EXT, 'nome': livre}


def uso_dos_arquivos():
    """GET /uso: {arquivo: [nomes das cenas que usam]} — midia (file), efeito (caminho do .frag, em qualquer profundidade: pilha, mascara,
    paralelo) e transicao. E' o "em 2 cenas" da peca em Equipamento > Arquivos, pra apagar sabendo o que cai."""
    def anda(x, out):
        if isinstance(x, dict):
            f = x.get('file')
            if isinstance(f, str) and f and not f.startswith('@'):
                out.add(f)
            for v in x.values():
                anda(v, out)
        elif isinstance(x, (list, tuple)):
            for v in x:
                anda(v, out)
    uso = {}
    for sc in _read_scenes():
        usa = set()
        anda([sc.get('sources'), sc.get('bindings')], usa)
        if sc.get('transition') not in (None, '', 'none'):
            usa.add(sc['transition'])
        for f in usa:
            uso.setdefault(f, []).append(sc.get('name', ''))
    return uso


def _scenes_payload():
    return {'list': [{'name': sc.get('name', ''), 'key': sc.get('key', ''),
                      'transition': sc.get('transition', '')} for sc in _read_scenes()],
            'active': _active_scene_name()}


def set_active_media_set(name, tuning_path=None, media_dir=None):
    if name not in _list_media_sets(media_dir):
        raise ValueError(f'set de midia desconhecido: {name!r}')
    _tx1('MEDIA_SET', name, tuning_path)
    return name


def create_media_set(name, media_dir=None):
    """mkdir media/<slug>."""
    slug = _slugify(name)
    if slug == 'default':
        raise ValueError('"default" sempre existe')
    sd = _media_set_dir(slug, media_dir)
    if os.path.isdir(sd):
        raise ValueError(f'set ja existe: {slug}')
    os.makedirs(sd)
    return slug


def delete_media_set(name, tuning_path=None, media_dir=None):
    """"default": apaga os arquivos e as entradas de MEDIA do set, recria a pasta vazia
    (default sempre existe, e o fallback). Set nomeado: move os arquivos pro default, reescreve
    o 'file' das entradas, apaga a pasta. Nos dois casos dropa a tecla e ajusta MEDIA_SET."""
    dd = _media_set_dir('default', media_dir)
    sd = _media_set_dir(name, media_dir)
    if not os.path.isdir(sd):
        raise ValueError(f'set nao existe: {name}')
    path = tuning_path or _cfg['tuning_path']
    raw = [dict(m) for m in getattr(_tuning, 'MEDIA', [])]
    if name == 'default':
        raw = [m for m in raw if _media_set_of(m.get('file', '')) != 'default']
        for f in glob.glob(os.path.join(sd, '*')):
            if os.path.isfile(f):
                os.remove(f)
    else:
        os.makedirs(dd, exist_ok=True)
        for m in raw:   # itens do set: file passa a apontar pra media/default/
            if _media_set_of(m.get('file', '')) == name:
                m['file'] = 'default/' + os.path.basename(str(m['file']).replace('\\', '/'))
        for f in glob.glob(os.path.join(sd, '*')):
            if os.path.isfile(f):
                dest = os.path.join(dd, os.path.basename(f))
                os.remove(f) if os.path.exists(dest) else os.rename(f, dest)
        shutil.rmtree(sd)
    os.makedirs(dd, exist_ok=True)
    _write_media(raw, path)
    keys = _read_keys('MEDIA_KEYS')
    if name in keys:
        del keys[name]
        _write_keys('MEDIA_KEYS', keys, path)
    if _active_media_set() == name and name != 'default':
        set_active_media_set('default', path, media_dir)
    return name


def bind_media_key(name, key, tuning_path=None, media_dir=None):
    """POST /media-key — tecla (no set de midia ativo) que troca o input de imagem."""
    s = _active_media_set()
    return _bind_key('MEDIA_KEYS', s, [m['name'] for m in _read_media(s, media_dir)], name, key, tuning_path)


# ---------------- galeria de TRANSIÇÕES (aba Visuais): transitions/*.glsl + TRANSITION_DEFAULT
# Espelho enxuto da galeria de shader: por enquanto SEM sets nem teclas (pasta unica). O arquivo
# e' uma func `vec4 transition(vec2 uv)` estilo gl-transitions; native_synth embrulha num
# harness com getFromColor/getToColor/progress e roda num passe FBO na troca de midia. ----
_NEW_TRANS = """\
// ms: 400
// cat: misturar
// Uma frase do que ela faz (aparece no painel). cat = misturar | cortina | mover | desmanchar
// A = imagem que sai (getFromColor), B = a que entra (getToColor), progress 0..1.
vec4 transition(vec2 uv) {
    return mix(getFromColor(uv), getToColor(uv), progress);
}
"""


def _list_transitions(trans_dir=None):
    d = trans_dir or _TRANS
    os.makedirs(d, exist_ok=True)
    return sorted(os.path.basename(p) for p in glob.glob(os.path.join(d, '*.glsl')))


def _transitions_payload(trans_dir=None):
    src = {}   # o codigo de cada uma: a peca do painel RODA a transicao (dash5 transAnda)
    for f in _list_transitions(trans_dir):
        try:
            with open(os.path.join(trans_dir or _TRANS, f), encoding='utf-8', errors='replace') as fh:
                src[f] = fh.read(20000)
        except OSError:
            pass
    return {'list': _list_transitions(trans_dir), 'src': src,
            'default': str(getattr(_tuning, 'TRANSITION_DEFAULT', 'none') or 'none')}


def set_transition_default(name, tuning_path=None, trans_dir=None):
    """Reescreve TRANSITION_DEFAULT. `name` = 'none' (corte seco) ou um .glsl existente."""
    name = str(name).strip() or 'none'
    if name != 'none' and name not in _list_transitions(trans_dir):
        raise ValueError(f'transicao desconhecida: {name!r}')
    _tx1('TRANSITION_DEFAULT', name, tuning_path)
    return name


def new_transition(name, trans_dir=None):
    """Cria transitions/<slug>.glsl (template crossfade). ValueError se vazio ou ja existir."""
    d = trans_dir or _TRANS
    os.makedirs(d, exist_ok=True)
    fname = _slugify(name) + '.glsl'
    p = os.path.join(d, fname)
    if os.path.exists(p):
        raise ValueError(f'ja existe: {fname}')
    open(p, 'w', encoding='utf-8').write(_NEW_TRANS)
    return fname


def rename_transition(name, newname, tuning_path=None, trans_dir=None):
    d = trans_dir or _TRANS
    old_p = os.path.join(d, os.path.basename(str(name)))
    if not os.path.isfile(old_p) or not str(name).endswith('.glsl'):
        raise ValueError(f'nao existe: {name}')
    new_f = _slugify(newname) + '.glsl'
    new_p = os.path.join(d, new_f)
    if os.path.exists(new_p) and new_p != old_p:
        raise ValueError(f'ja existe: {new_f}')
    os.rename(old_p, new_p)
    _rename_transition_refs(os.path.basename(str(name)), new_f, tuning_path)
    return new_f


def delete_transition(name, tuning_path=None, trans_dir=None):
    d = trans_dir or _TRANS
    p = os.path.join(d, os.path.basename(str(name)))
    if not os.path.isfile(p) or not str(name).endswith('.glsl'):
        raise ValueError(f'nao existe: {name}')
    os.remove(p)
    _rename_transition_refs(os.path.basename(str(name)), '', tuning_path)  # '' -> volta pro default
    return name


def _rename_transition_refs(old, new, tuning_path=None):
    """Troca `old` por `new` em TRANSITION_DEFAULT, nos itens de MEDIA e nos sets (apagar -> '')."""
    path = tuning_path or _cfg['tuning_path']
    _remap_scenes(trans={old: new}, tuning_path=path)
    if str(getattr(_tuning, 'TRANSITION_DEFAULT', '')) == old:
        set_transition_default(new or 'none', path)
    media = [dict(m) for m in getattr(_tuning, 'MEDIA', [])]
    if any(m.get('transition') == old for m in media):
        for m in media:
            if m.get('transition') == old:
                m['transition'] = new
        _write_media(media, path)


_NEW_FRAG = """\
// fx: tint
#ifdef GL_ES
precision mediump float;
#endif
uniform vec2 u_resolution;
uniform float u_time;
uniform sampler2D u_texture_0;
uniform float u_fx_tint;

void main() {
    vec2 uv = gl_FragCoord.xy / u_resolution.xy;
    vec3 cam = texture2D(u_texture_0, uv).rgb;
    vec3 tint = 0.5 + 0.5 * cos(u_time + uv.xyx + vec3(0.0, 2.0, 4.0));
    gl_FragColor = vec4(mix(cam, cam * tint, u_fx_tint), 1.0);
}
"""


def new_shader(name, tuning_path=None, presets_dir=None):
    """Cria um .frag (template minimo, efeito 'tint') NO SET de shader ativo e ja o deixa
    tocando. `name` vira slug [A-Za-z0-9_-]. ValueError se vazio ou o arquivo ja existir."""
    slug = _slugify(name)
    setname = _active_shader_set()
    d = presets_dir or _shader_set_dir(setname)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, slug + '.frag')
    if os.path.exists(path):
        raise ValueError(f'ja existe: {slug}.frag nesse set')
    open(path, 'w', encoding='utf-8').write(_NEW_FRAG)
    rel = ('presets/' if presets_dir else f'presets/{setname}/') + slug + '.frag'
    if presets_dir is None:
        set_shader(rel, tuning_path)
    return rel


def set_fx(fx, tuning_path=None):
    """Reescreve o bloco FX = { ... } inteiro em tuning.py. `fx`: {nome: nivel}, nivel
    clampado 0..1. Mirror de set_channels (POST reescreve o bloco todo). Devolve o dict
    normalizado."""
    clean = {str(k): max(0.0, min(1.0, float(v))) for k, v in dict(fx).items()}
    _tx(tuning_path, {'FX': (_linhas_dict(clean, val=lambda v: str(round(v, 4)), ascii=True), {k: round(v, 4) for k, v in clean.items()})})
    return clean


OUTPUT_FPS_CHOICES = (24, 30, 50, 60)


def set_output_fps(fps, tuning_path=None):
    """fps da janela de saida (dash v2, aba Saida): patcha tuning.OUTPUT_FPS na hora (o loop GL
    le a cada frame) e grava `OUTPUT_FPS = N` no tuning.py (acrescenta a linha se nao houver)."""
    fps = int(fps)
    if fps not in OUTPUT_FPS_CHOICES:
        raise ValueError(f'fps {fps} fora de {OUTPUT_FPS_CHOICES}')
    if _tuning is not None:
        _tuning.OUTPUT_FPS = fps
    _tx1('OUTPUT_FPS', fps, tuning_path, add='fps da janela de saida (dash v2 > Saida). A 60 o movimento dos shaders fica liso;'
                                             ' camera/video continuam no fps deles')
    return fps


def _norm_screens(items):
    """TELAS do palco fisico: [{name, x, y, w, h (metros, origem em cima a esquerda), pw, ph (pixels
    do painel), ox, oy (opcional: canto da tela no raster do PIXEL_MAP, px), orot (opcional: 90/180/270
    = o painel entra GIRADO no raster, gabinete deitado na processadora), rot (opcional: graus,
    horario, em volta do centro), poly (opcional: [[u, v], ...] 0..1 no painel sem giro = a forma
    acesa; ver dash_data.screen_axes)}]. O canvas da saida e' o contorno delas (native_synth._stage).
    Ate 16. rot 0 / poly invalido = sem o campo."""
    out = []
    for i, t in enumerate(items or []):
        try:
            x, y = (round(max(-100.0, min(100.0, float(t[k]))), 3) for k in ('x', 'y'))
            w, h = (round(max(0.05, min(100.0, float(t[k]))), 3) for k in ('w', 'h'))
            pw, ph = (max(1, min(16384, int(t[k]))) for k in ('pw', 'ph'))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        name = str(t.get('name') or f'tela {i + 1}')[:24]
        d = {'name': name, 'x': x, 'y': y, 'w': w, 'h': h, 'pw': pw, 'ph': ph}
        try:
            if t.get('ox') is not None and t.get('oy') is not None:   # fora do raster = sem campo
                d['ox'], d['oy'] = (max(0, min(16384, int(t[k]))) for k in ('ox', 'oy'))
                orot = int(round(float(t.get('orot') or 0) / 90.0)) % 4 * 90
                if orot:
                    d['orot'] = orot
        except (TypeError, ValueError):
            pass
        try:
            rot = round((float(t.get('rot') or 0) + 180) % 360 - 180, 1)
            if rot:
                d['rot'] = rot
        except (TypeError, ValueError):
            pass
        poly = dash_data.screen_poly(t)
        if poly:
            d['poly'] = [[round(u, 4), round(v, 4)] for u, v in poly]
        try:   # calibracao SO' desta tela (knobs do calibrar.frag; padrao = omitido) — antes da do telao
            g = _grade_fx({'fx': t.get('grade') or {}})
        except (TypeError, ValueError, AttributeError):
            g = {}
        if g:
            d['grade'] = g
        out.append(d)
    return out[:16]


def set_screens(items, save=True, tuning_path=None):
    """Telas do palco (dash v2, aba Saida): patcha tuning.SCREENS na hora (o loop GL le a cada
    frame); save=True grava o bloco `SCREENS = [...]` no tuning.py (acrescenta se nao houver).
    Global (o palco fisico e' o mesmo em todas as scenes)."""
    clean = _norm_screens(items)
    if _tuning is not None:
        _tuning.SCREENS = clean
        _vivo.add('SCREENS')
    if save:
        _vivo.discard('SCREENS')
        with _se_falhar('SCREENS'):
            _tx(tuning_path, {'SCREENS': (_linhas(clean, ascii=False), [dict(t) for t in clean])},
                add={'SCREENS': "telas do palco fisico (dash v2 > Saida): metros (x, y, w, h; origem em cima a esquerda) + pixels (pw, ph)."
                            " O canvas e' o contorno delas"})
    return clean


def set_pixel_map(pm, tuning_path=None):
    """PIXEL MAP da saida (dash v2 > Saida): {'on': 0|1, 'w', 'h'} = o raster que o telao recebe (a
    resolucao que a processadora anuncia; a janela deve ter esse tamanho). Ligado, o canvas E' esse
    raster e as telas sao blocos dele (ox/oy/pw/ph; x/y/w/h = so' preview — native_synth._stage).
    Patcha tuning.PIXEL_MAP e grava a linha no tuning.py (acrescenta se nao houver)."""
    out = {'on': int(bool(pm.get('on', 0))),
           'w': max(16, min(16384, int(pm.get('w') or 1920))), 'h': max(16, min(16384, int(pm.get('h') or 1080)))}
    if _tuning is not None:
        _tuning.PIXEL_MAP = out
    _tx1('PIXEL_MAP', out, tuning_path, add="pixel map da saida (dash v2 > Saida): o canvas vira o raster w x h do telao; cada tela"
                                            " com ox/oy (SCREENS) e' um bloco dele", text=json.dumps(out))
    return out


def _outputs_now(run=subprocess.run, probe=False):
    """Saidas conectadas agora: xrandr (probe=True = --query, sonda EDID/hotplug; False = --current,
    barato pra consulta periodica) + o telao virtual do simulador (dash_data.virtual_outputs)."""
    txt = plat.outputs_text(probe) if run is subprocess.run else \
        run(['xrandr', '--query' if probe else '--current'], capture_output=True, text=True, timeout=5).stdout
    return dash_data.parse_xrandr(txt) + dash_data.virtual_outputs(dash_data.xrandr_screen_w(txt))


def _nome_do_monitor(saida):   # o que o telao DECLARA ("Grecko LED") diz mais que "DP-1". (o app aberto recarrega este arquivo com o plat velho: hasattr)
    try:
        return (plat.monitor_names() if hasattr(plat, 'monitor_names') else {}).get(saida, '')
    except (OSError, ValueError):
        return ''


def _mon(o):
    return {'name': o['name'], 'w': o['w'], 'h': o['h'], 'x': o['x'], 'y': o['y'],
            'virtual': bool(o.get('virtual')), 'label': o.get('label') or _nome_do_monitor(o['name'])}


def _publish_monitors(outs):
    mons = [dict({k: x.get(k, False) for k in ('name', 'w', 'h', 'x', 'y', 'primary', 'virtual')}, label=x.get('label') or _nome_do_monitor(x['name'])) for x in outs if x['active']]
    if isinstance(_state, dict) and isinstance(_state.get('output'), dict):
        _state['output']['monitors'] = mons      # a barra "saida" (v1/v2) passa a listar
    return mons


def list_outputs(run=subprocess.run):
    """GET /outputs (o dash consulta a cada ~2 s pra RECONHECER telao novo / formato trocado):
    {'outputs': [...], 'led': a que seria o telao | None}. Atualiza state.output.monitors."""
    outs = _outputs_now(run)
    led = dash_data.pick_led_output(outs)
    return {'outputs': _publish_monitors(outs), 'apagadas': [o['name'] for o in outs if not o['active']],   # no cabo, mas desligada no sistema: o cartao oferece ligar
            'led': _mon(led) if led and led['active'] else None}


def detect_led_output(run=subprocess.run):
    """Botao "detectar telao" (dash v2 > Saida > Telas do palco): le o xrandr NA HORA (o native so'
    lista os monitores ao abrir — telao/processadora/dummy plugado depois nao aparece) + o telao
    virtual do simulador, escolhe a saida (dash_data.pick_led_output: real > virtual) e, se ela
    esta conectada mas desligada, liga com `xrandr --auto` a direita da principal. Atualiza
    state.output.monitors. -> {'monitor': {name, w, h, x, y, virtual}, 'monitors': [...]};
    LookupError = nao achou/nao ligou. Quem ajusta raster/telas/saida e' o dash."""
    outs = _outputs_now(run, probe=True)
    o = dash_data.pick_led_output(outs)
    if not o:
        raise LookupError('nenhuma saída de vídeo além da principal — ligue o cabo da processadora/telão, '
                          'um plug HDMI dummy, ou abra o simulador (src/telao_sim.py)')
    if not o['active']:                           # (Windows so' lista saida ligada: nunca cai aqui)
        anchor = next((x for x in outs if x['primary']), None) or next((x for x in outs if x['active']), None)
        run(['xrandr', '--output', o['name'], '--auto'] + (['--right-of', anchor['name']] if anchor else []),
            capture_output=True, text=True, timeout=10)
        o = next((x for x in _outputs_now(run, probe=True) if x['name'] == o['name']), None)
        if not o or not o['active']:
            raise LookupError(f"{(o or {}).get('name', 'saída')} conectada mas não ligou (xrandr --auto falhou)")
        outs = _outputs_now(run)
    return {'monitor': _mon(o),
            'monitors': _publish_monitors(outs)}

def _norm_lights(c):
    """tuning.LIGHTS valido (formato em luzes.py). Campo torto cai no padrao; aparelho sem dict some."""
    c = c if isinstance(c, dict) else {}
    num = lambda v, lo, hi, d, t=float: max(lo, min(hi, t(v))) if isinstance(v, (int, float, str)) and str(v).strip() else d
    try:
        fps = int(num(c.get('fps', 40), 1, 60, 40, int))
    except ValueError:
        fps = 40
    out = {'on': 1 if c.get('on') else 0, 'host': str(c.get('host') or '255.255.255.255')[:64], 'fps': fps, 'fixtures': []}
    for f in c.get('fixtures') or []:
        if not isinstance(f, dict):
            continue
        try:
            o = {'name': str(f.get('name') or f"luz {len(out['fixtures']) + 1}")[:40],
                 'ch': ''.join(x for x in str(f.get('ch', 'rgb')).lower() if x in 'rgbwdx')[:32] or 'rgb',
                 'uni': int(num(f.get('uni', 0), 0, 32767, 0, int)), 'addr': int(num(f.get('addr', 1), 1, 512, 1, int))}
            if int(num(f.get('count', 1), 1, 2000, 1, int)) > 1:
                o['count'] = int(num(f['count'], 1, 2000, 1, int))
            for k, n in (('zone', 4), ('pos', 2)):
                if isinstance(f.get(k), list) and len(f[k]) == n:
                    o[k] = [round(num(v, 0.0, 1.0, 0.0), 3) for v in f[k]]
            if isinstance(f.get('color'), list) and len(f['color']) >= 3:
                o['color'] = [int(num(v, 0, 255, 0, int)) for v in f['color'][:3]]
            if (m := _norm_mod1(f.get('mod'))):
                o['mod'] = m
            if f.get('smooth') is not None:
                o['smooth'] = round(num(f['smooth'], 0.0, 0.95, 0.5), 2)
            if f.get('rev'):
                o['rev'] = 1
            if f.get('tom'):   # cor do TOM da musica (ritmo.key_rgb) no lugar da cor da zona
                o['tom'] = 1
            if f.get('host'):
                o['host'] = str(f['host'])[:64]
        except (TypeError, ValueError):
            continue
        out['fixtures'].append(o)
    return out


def set_lights(cfg, tuning_path=None):
    """Grava tuning.LIGHTS (normalizado) — tuning.py sem a linha ganha ela no fim. Devolve o gravado."""
    return _write_var('LIGHTS', _norm_lights(cfg), 'LUZES (Art-Net) — formato em src/luzes.py', tuning_path)


GRADE_FRAG = 'calibrar.frag'   # shaders/calibrar.frag — calibracao da SAIDA (ultimo passe do loop GL)


def output_grade_defaults():
    """{knob: padrao} do cabecalho // fx: do calibrar.frag (o dash monta os knobs disso)."""
    try:
        with open(os.path.join(_SHADERS, GRADE_FRAG), encoding='utf-8', errors='replace') as f:
            return dash_data.parse_fx_defaults(f.read(4000))
    except OSError:
        return {}


def _current_output_grade():
    g = getattr(_tuning, 'OUTPUT_GRADE', None) or {}
    out = {'on': int(bool(g.get('on', 1))), 'test': int(bool(g.get('test', 0))),
           'fx': dict(g.get('fx') or {})}
    for k in ('master', 'fxamt'):
        if k in g:
            out[k] = g[k]
    return out


def _grade_fx(grade):
    """{knob: 0..1} valido, so' o que foge do padrao do calibrar.frag (padrao = omitido)."""
    dflt = output_grade_defaults()
    fx = {}
    for n, v in dict((grade or {}).get('fx') or {}).items():
        n = str(n)
        if not re.fullmatch(r'[A-Za-z0-9_]+', n):
            raise ValueError(f'knob invalido: {n!r}')
        v = round(min(1.0, max(0.0, float(v))), 3)
        if n in dflt and v == dflt[n]:
            continue
        fx[n] = v
    return fx


def _current_scene_grade():
    g = (_foto_fora(_fora())['grade'] if _fora() else getattr(_tuning, 'SCENE_GRADE', None)) or {}
    return {'on': int(bool(g.get('on', 1))), 'fx': dict(g.get('fx') or {})}


def set_scene_grade(grade, save=True, tuning_path=None, autosave=True):
    """IMAGEM DA CENA (dash v2, Palco): mesmos knobs do calibrar.frag, aplicados na mistura da
    cena ANTES da transicao e da calibracao do telao. {'on': 0|1, 'fx': {knob: 0..1}} ->
    tuning.SCENE_GRADE (ao vivo) e, com save, no set ativo (campo 'grade'; neutro = sem campo).
    save=False = arrasto de knob (so' o modulo)."""
    out = {'on': int(bool((grade or {}).get('on', 1))), 'fx': _grade_fx(grade)}
    if _fora():
        _poe_fora(_fora(), grade=out if out['fx'] or not out['on'] else None)
        if save:
            _grava_fora(_fora())
        return out
    if _tuning is not None:
        _tuning.SCENE_GRADE = out
        _vivo.add('SCENE_GRADE')
    if save:
        _vivo.discard('SCENE_GRADE')
        with _se_falhar('SCENE_GRADE'):
            _tx(tuning_path, {'SCENE_GRADE': (json.dumps(out, indent=4, sort_keys=True), out)},
                add={'SCENE_GRADE': 'imagem da CENA ativa (calibrar.frag na mistura, antes da transicao); copia do campo "grade" do set ativo'})
        if autosave:   # troca de cena em segundo plano: so' grava o bloco (o set ja' tem essa grade)
            save_active_scene(tuning_path)
    return out


def set_output_grade(grade, save=True, tuning_path=None):
    """Calibracao da saida (aba Output Image): {'on': 0|1, 'test': 0|1 (padrao de teste no
    lugar da imagem), 'fx': {knob: 0..1}} -> tuning.OUTPUT_GRADE (patch na hora; o native le
    a cada frame). save=False = arrasto de knob (so' o modulo, sem gravar o tuning.py). So'
    guarda knob fora do padrao do calibrar.frag; ints, nao bools (o bloco sai via json.dumps)."""
    out = {'on': int(bool(grade.get('on', 1))), 'test': int(bool(grade.get('test', 0))), 'fx': _grade_fx(grade)}
    # master (dash v2: fader + blackout): 0..1, vale mesmo com a calibracao desligada; 1 = omitido
    master = round(min(1.0, max(0.0, float(grade.get('master', 1.0)))), 3)
    if master < 1.0:
        out['master'] = master
    fxamt = round(min(1.0, max(0.0, float(grade.get('fxamt', 1.0)))), 3)   # INTENSIDADE dos efeitos (fader EFEITOS)
    if fxamt < 1.0:
        out['fxamt'] = fxamt
    if _tuning is not None:
        _tuning.OUTPUT_GRADE = out
        _vivo.add('OUTPUT_GRADE')
    if save:
        _vivo.discard('OUTPUT_GRADE')
        with _se_falhar('OUTPUT_GRADE'):
            _tx(tuning_path, {'OUTPUT_GRADE': (json.dumps(out, indent=4, sort_keys=True), out)},
                add={'OUTPUT_GRADE': 'calibracao da saida (telao): shaders/calibrar.frag, knobs na aba Output Image. fx ausente = padrao do .frag'})
    return out


def set_channels(channels, tuning_path=None):
    """Reescreve o bloco CHANNELS inteiro em tuning.py. `channels`: 0.._MAX_CHAN
    {"name","src","output"} — lista de TAMANHO LIVRE (add/remove pelo dash, sem slot fixo).
    "src": id de source do PulseAudio ou "" (canal ocioso). "output": nome de uma variavel
    existente (kick/amp/bass/mid/treble/subbass/.../air) que esse canal passa a alimentar
    ENQUANTO tiver src bound, ou "" (so aparece no array u_chan/u_chan_hit). Devolve a lista
    normalizada, no tamanho que veio (ate o teto)."""
    ch = [{'name': str(c.get('name', ''))[:24], 'src': str(c.get('src', '')),
           'output': str(c.get('output', ''))} for c in channels[:_MAX_CHAN]]
    _tx(tuning_path, {'CHANNELS': (_linhas(ch), [dict(c) for c in ch])})
    return ch


def _read_knobs():
    return {k['name']: getattr(_tuning, k['name']) for k in KNOBS}


def set_try(key, variants):
    """PREVIA FORA DO AR (dash v4: soltar com previa, mutacao): ate 4 versoes da pilha de UM canal, que o
    native desenha alternando (lt['cue']) e devolve em /frame?which=try&src=<i>. A saida nao muda. [] = para."""
    vs = [_norm_bindings({'k': v}).get('k') for v in variants or () if isinstance(v, dict)][:4]
    if _state is not None:
        _state['try'] = {'key': str(key or ''), 'v': vs, 't': time.time()} if vs and key else None
    return len(vs)



def _list_recipes(rdir=None):
    """RECEITAS (2026-11-04): os presets CLASSICOS (sortidos/, default/) refeitos como corrente de ATOMOS, com o som/giro
    que era de dentro deles virando MOVIMENTO no knob (= um CONTROLADOR no canvas). [{name, nome, desc, de, items}];
    de = os .frag antigos que ela substitui (continuam rodando nas cenas antigas, fora da biblioteca)."""
    out = []
    for f in sorted(glob.glob(os.path.join(rdir or _RECIPES, '*.json'))):
        try:
            with open(f, encoding='utf-8') as fh:
                r = json.load(fh)
            items = []
            for raw in r.get('items') or ():   # 'paralelo' = atomos EM CIMA deste (so' na saida dele: o Tingir pinta so' a linha)
                n = _norm_overlays([raw], dedupe=False)
                if n:
                    par = _norm_overlays(raw.get('paralelo'), dedupe=False) if isinstance(raw.get('paralelo'), list) else []
                    items.append(dict(n[0], paralelo=par) if par else n[0])
        except (OSError, ValueError, TypeError, AttributeError):
            continue
        if items:
            out.append({'name': os.path.splitext(os.path.basename(f))[0], 'nome': str(r.get('nome') or '')[:40],
                        'desc': str(r.get('desc') or '')[:200], 'de': [str(x) for x in r.get('de') or () if isinstance(x, str)][:8], 'items': items})
    return out




GRID_OPS = ('fx_off', 'box_off', 'layer_off', 'ev', 'src_set', 'src_next', 'opt_next')   # src_set: trocar o arquivo de uma fonte; src_next: o proximo da LISTA dela (12-20); opt_next: o seletor (fase 3)


def grid_request(g):
    """Acao discreta do dash (/grid): {op: 'fx_off', key, j, file, off} | {op: 'box_off', key, off} | {op: 'ev', name}.
    now=1 (Shift) ou grade '' = aplica ja'; senao entra na fila que o native solta na proxima fronteira
    (tuning.SCENE_QUANT: batida/compasso/frase). Devolve o pedido normalizado."""
    if not isinstance(g, dict) or g.get('op') not in GRID_OPS:
        raise ValueError('op desconhecida')
    q = {k: g[k] for k in ('op', 'key', 'j', 'file', 'off', 'name', 'node', 'from', 'dir', 'id', 'n') if k in g}
    q['unit'] = '' if g.get('now') else str(getattr(_tuning, 'SCENE_QUANT', '') or '')
    q['t'] = time.time()
    if not q['unit'] or _state is None or _fora():   # (PRE: fora do ar nao espera a batida)
        grid_apply(q)
    else:
        _state.setdefault('grid_q', []).append(q)
    return q


# A GRADE NAO GRAVA A CADA EVENTO (revisao geral F2, 2026-11-27): um kick com acao chamava set_*(save=True) + save_active_scene() a cada
# disparo (~4 regravacoes de 20 KB/s, threads concorrentes perdiam atualizacao). Agora a acao muda SO' o estado vivo (sob _GRID_LOCK) e o
# disco espera GRID_SAVE_S parado (_grid_persist_later); trocar de cena / sair grava antes (grid_flush).
_GRID_LOCK = _fica('_GRID_LOCK', threading.RLock())


# O QUE O PAINEL GUARDA (2026-12-18, "corrige o mapa MIDI"): mapa MIDI, LEDs, pele, limites… so' moravam no localStorage do navegador do app,
# que so' vai pro disco uns 5 s depois e nao tinha copia nenhuma. Agora moram TAMBEM aqui, do lado do tuning.py (entra nas copias.py):
# {chave: {v: valor, t: quando mudou (ms)}}. O painel manda a chave que mudou, na hora; ao abrir vale a mais nova de cada chave.
_painel_lock = _fica('_painel_lock', threading.Lock())


def le_painel():
    try:
        with open(copias.painel_de(_cfg['tuning_path']), encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: x for k, x in d.items() if isinstance(x, dict) and 'v' in x and isinstance(x.get('t'), int)} if isinstance(d, dict) else {}


def grava_painel(ks):
    """junta as chaves mandadas (so' a mais nova de cada uma vale) e grava de uma vez. -> quantas entraram"""
    if not isinstance(ks, dict) or not all(re.fullmatch(r'\w{1,40}', k) and isinstance(x, dict) and 'v' in x and type(x.get('t')) is int for k, x in ks.items()):
        raise ValueError('painel: chaves invalidas')
    with _painel_lock:
        d = le_painel()
        novas = {k: {'v': x['v'], 't': x['t']} for k, x in ks.items() if k not in d or x['t'] > d[k]['t']}
        if novas:
            d.update(novas)
            _write_atomic(copias.painel_de(_cfg['tuning_path']), json.dumps(d, ensure_ascii=False, indent=1))
    return len(novas)


_grid_save_t = _fica('_grid_save_t', None)
GRID_SAVE_S = 1.5


def _grid_persist_later():
    if _fora():   # (o grid_apply grava a cena dela)
        return
    global _grid_save_t
    with _GRID_LOCK:
        if _grid_save_t is not None:
            _grid_save_t.cancel()
        _grid_save_t = threading.Timer(GRID_SAVE_S, _grid_timer)
        _grid_save_t.daemon = True
        _grid_save_t.start()


def _grid_timer():
    try:
        grid_flush()
    except OSError as e:   # (disco cheio) o timer morria calado e a mudanca so' ficava na memoria
        print('mesa: nao gravou, tento de novo ->', e, flush=True)
        _grid_persist_later()


def grid_flush():
    """Grava no tuning.py o que as acoes da grade mudaram (se ha' algo pendente)."""
    global _grid_save_t
    with _GRID_LOCK:
        t, _grid_save_t = _grid_save_t, None
    if t is None:
        return False
    t.cancel()
    if _state is None or not _cfg.get('tuning_path'):
        return False
    _grava_mesa()   # (fase 5) fora da trava da grade: o disco nao segura o motor
    save_active_scene()
    return True


atexit.register(grid_flush)


def grava_ao_fechar():
    """TODO jeito de fechar passa aqui (finally do native): grava o que estava SO' ao vivo (_vivo: fechar no meio de um arrasto, o fader do
    MIDI que grava 0,3 s depois de parar, a troca de cena ainda indo pro disco). So' o app que tem o painel (srv): um 2o aberto por engano
    nao passa a mesa dele por cima. Nada pendente = nao toca no arquivo."""
    if _cfg.get('srv') is None or _state is None or _tuning is None:
        return grid_flush()
    thr = _persist.get('thr')
    if thr is not None:
        thr.join(3)
    grid_flush()
    falta = set(_vivo)
    if _persist['sai'] or falta & {'OVERLAYS', 'BINDINGS'}:
        with _trava_show():
            _write_show(_read_scenes(), _active_scene_name())
            _persist['sai'].clear()
            _grava_mesa()
            save_active_scene()
    if 'SCENE_GRADE' in falta:
        set_scene_grade(_tuning.SCENE_GRADE)
    if 'OUTPUT_GRADE' in falta:
        set_output_grade(_tuning.OUTPUT_GRADE)
    if 'MACROS' in falta:
        set_macros(_tuning.MACROS, save=True)
    if 'SCREENS' in falta:
        set_screens(_tuning.SCREENS)
    return bool(falta)


def grid_apply(g):
    """Aplica UMA acao da grade (chamado pelo native na fronteira, numa thread; ou na hora). So' o estado vivo: o disco = grid_flush."""
    with lote_da_mesa('grade ' + str(g.get('op'))):   # trocar a fonte (src_swap) mexe em pilhas E camadas: as duas juntas
        out = _grid_apply(g)
    if _fora():
        _grava_fora(_fora())   # (fora da trava da grade)
    return out


def _grid_apply(g):
    op = g.get('op')
    if op == 'ev':
        if g.get('name') in dash_data.EVENTS and _state is not None:
            man = (_state.setdefault('pre_lv', {}) if _fora() else _state).setdefault('ev_man', {})
            man[g['name']] = man.get(g['name'], 0) + 1
        return
    if op == 'fx_off':
        b = _current_bindings()
        it = ((b.get(g.get('key')) or {}).get('shaders') or [])
        j = g.get('j')
        if not isinstance(j, int) or not 0 <= j < len(it) or (g.get('file') and it[j].get('file') != g['file']):
            return
        if g.get('off'):
            it[j]['off'] = 1
        else:
            it[j].pop('off', None)
        set_bindings(b, save=False)
    elif op == 'opt_next':   # SELETOR (fase 3): a proxima opcao do knob de escolha n do atomo key[j] (o valor da opcao i = (i + 0.5) / N)
        b = _current_bindings()
        bb = b.get(g.get('key')) or {}
        it, j, n = bb.get('shaders') or [], g.get('j'), str(g.get('n') or '')
        if not isinstance(j, int) or not 0 <= j < len(it) or (g.get('file') and it[j].get('file') != g['file']):
            return
        try:
            with open(os.path.join(_SHADERS, it[j]['file']), encoding='utf-8', errors='replace') as f:
                src = f.read()
        except OSError:
            return
        N = len(dash_data.knob_choices(src).get(n) or [])
        if N < 2:
            return
        own = isinstance(it[j].get('fx'), dict)
        fx = it[j]['fx'] if own else bb.setdefault('fx', {}).setdefault(it[j]['file'], {})
        v = fx.get(n, dash_data.parse_fx_defaults(src).get(n, 0.0))
        i = min(N - 1, max(0, int(float(v) * N)))
        fx[n] = round(((i + 1) % N + 0.5) / N, 4)
        set_bindings(b, save=False)
    elif op == 'src_set':   # a fonte {key | id} passa a ler file; a corrente que le ela fica (os atomos leem '@<id>', nao o arquivo)
        src_swap(g)
        _grid_persist_later()
        return
    elif op == 'src_next':   # (12-20) a fonte {key | id} passa pro PROXIMO da lista dela (o.lista; fora dela = o 1o): a mesma troca do src_set
        o = _fonte_de(g)
        nxt = lista_proxima(o) if o else None
        if nxt:
            src_swap({'id': o.get('id'), 'key': _chkey(o), 'file': nxt})
            _grid_persist_later()
        return
    elif op in ('box_off', 'layer_off'):   # layer_off = CAMADA de um staging/saida: {node: '+<id>', from: '@<id>', off}
        cur = [dict(o) for o in _current_layers('overlays', 'OVERLAYS')]
        for o in cur:
            if op == 'box_off' and _chkey(o) == g.get('key'):
                if g.get('off'):
                    o['off'] = 1
                else:
                    o.pop('off', None)
            elif op == 'layer_off' and o.get('kind') and _chkey(o) == g.get('node'):
                o['layers'] = [dict(L, off=1) if L.get('from') == g.get('from') and g.get('off') else
                               {k: v for k, v in L.items() if k != 'off' or L.get('from') != g.get('from')} for L in o['layers']]
        set_overlays(cur, save=False)
    _grid_persist_later()


def _fonte_de(g, cur=None):
    """a FONTE (camada de arquivo) pelo id do pedido ou, sem ele, pela chave"""
    cur = cur if cur is not None else _current_layers('overlays', 'OVERLAYS')
    return next((x for x in cur if not x.get('kind') and g.get('id') and x.get('id') == g.get('id')), None) or \
        next((x for x in cur if not x.get('kind') and _chkey(x) == g.get('key')), None)


def lista_proxima(o):
    """(12-20) o arquivo que vem DEPOIS do de agora na lista da fonte o (da' a volta; o de agora fora da lista = o 1o); None = nada a trocar"""
    L = [f for f in (o or {}).get('lista') or () if isinstance(f, str)]
    if not L:
        return None
    f = L[(L.index(o['file']) + 1) % len(L)] if o.get('file') in L else L[0]
    return f if f != o.get('file') else None


def src_swap(g):
    """Troca o ARQUIVO de uma fonte (grid_apply; uma fonte = um arquivo): acha a fonte pela chave (ou pelo id, se ela ja' trocou desde o
    pedido), muda o file (dup igual ao renameRowKey do dash), move a pilha/mascara dela pra chave nova."""
    cur = [dict(o) for o in _current_layers('overlays', 'OVERLAYS')]
    o = _fonte_de(g, cur)
    if not o or str(o.get('file', '')).startswith('@'):
        return None
    f = str(g.get('file') or '').replace('\\', '/').lstrip('/')
    if not f or '..' in f or f == o['file']:
        return None
    old = _chkey(o)
    same = [x for x in cur if x is not o and not x.get('kind') and x.get('file') == f]
    o['file'] = f
    if same:
        o['dup'] = max(int(x.get('dup') or 1) for x in same) + 1
    else:
        o.pop('dup', None)
    new = _chkey(o)
    if new != old:
        b = _current_bindings()
        if old in b:
            b[new] = b.pop(old)
            for x in b.values():
                for it in x.get('shaders') or []:
                    if (it.get('ins') or [None])[0] == old:
                        it['ins'] = [new]
            set_bindings(b, save=False)
    set_overlays(cur, save=False)
    return new


_EVC = ('kick', 'caixa', 'chimbal', 'golpe', 'batida', 'compasso', 'frase')


_acesa = _fica('_acesa', {})   # 's' = a conexao que segura a tela acesa (plat.segura_acesa); sobrevive ao hot-reload, morre com o processo


def tela(segurar=None):
    """GET /tela | POST /tela {segurar: 1|0}: a tela vai apagar sozinha? {s: segundos (0 = nao apaga), inibida, segura: o PRISMA segurando} |
    {} = nao da' pra saber (Windows). O inibidor vale enquanto o PRISMA esta' aberto: nada fica mudado no sistema."""
    if not hasattr(plat, 'tela_apaga'):
        return {}
    if segurar is not None:
        velho = _acesa.pop('s', None)
        if velho:
            velho.close()
        if segurar:
            s = plat.segura_acesa()
            if not s:
                raise ValueError('o sistema não deixou segurar a tela acesa: ponha “nunca” nas configurações de proteção de tela e de energia')
            _acesa['s'] = s
        if int(bool(segurar)) != int(getattr(_tuning, 'TELA_ACESA', 0) or 0):
            _write_var('TELA_ACESA', int(bool(segurar)), 'segurar a tela acesa enquanto o PRISMA esta aberto (Equipamento > Telao): volta ao reabrir')
        if segurar:
            time.sleep(0.2)   # o gerenciador de sessao registra o pedido: a resposta ja' conta com ele
    r = plat.tela_apaga()
    return dict(r, segura=int(bool(_acesa.get('s')))) if r else {}


def _tela_ao_abrir():
    try:
        tela(1)
    except (OSError, ValueError) as e:
        print('tela acesa: nao deu pra segurar ao abrir:', e)


def _payload():
    with _GRID_LOCK:   # (fase 5) camadas, pilhas e a revisao de UM momento (a /mesa troca as duas sob esta trava)
        pre = _state.get('scene_cue') or (_state.get('scene_pending') or {}).get('name') or ''   # (o GO espera a batida: segue sendo a do PRE ate' entrar)
        try:
            fora = _fora_sync(pre) if pre and pre != _active_scene_name() else None
        except ValueError:   # apagada neste instante
            fora = None
        mesa_viva, rev, cena = (_current_overlays(), _current_bindings()), rev_now(), _active_scene_name()
    return {
        'rev': rev,   # (fase 3) revisao da mesa (so' sobe): a aba descarta estado mais velho do que o que ela mesma mandou
        'audio': _state.get('audio_dash', {}),   # kick / bands / spectrum — ver dash_data.audio_dash_data
        # da analise da imagem o dash so' usa LUZ e MOVIMENTO (fontes de knob): os mapas e histogramas sairam da tela em 2026-12-17 (~4 KB por mensagem)
        'image': {'grids': [{'name': g.get('name'), 'total': g.get('total')} for g in (_state.get('image') or {}).get('grids') or [] if g.get('name') in ('BRILHO', 'MOVIMENTO')]},
        'output_grade': _current_output_grade(),   # calibracao da saida (knobs em /output-grade)
        'scene_grade': _current_scene_grade(),     # imagem da cena ativa (knobs no Palco, /scene-grade)
        'lights': {'cfg': getattr(_tuning, 'LIGHTS', None) or {'on': 0, 'fixtures': []},   # luzes.py (painel: depois)
                   'live': _state.get('lights_live', []),
                   'scan': {k: v for k, v in (_state.get('light_scan') or {}).items()}},   # mapeamento pela camera
        'tempo': dict(_state.get('tempo') or {}, cfg=_tempo_cfg(), sub=int(_state.get('ev_sub') or 0), bar=round(_state.get('bar', 0.0), 3), phrase=round(_state.get('phrase', 0.0), 3)),   # sub = sem som: kick~/golpe~ no relogio
        'macros': [_state.get(f'm{i}', 0.0) for i in range(1, 5)],   # faders M1..M4 (set_macros)
        'mv': {k: round(v, 3) for k, v in list((_state.get('mv') or {}).items())},   # sinal VIVO de cada movimento (id)
        'mv_t': round(time.monotonic() * 1000, 1),   # QUANDO o sinal foi lido (ms): o osciloscopio do dash espaca pelo servidor, nao pela chegada (rajadas)
        'mv_freeze': int(_state.get('mv_freeze') or 0),
        'vpos': dict(_state.get('vpos') or {}),   # (12-08) onde cada video esta': file -> [t s, duracao s, invertido, preparando o inverso]
        'evc': {k: int(v) for k, v in (_state.get('ev') or {}).items() if k in _EVC},   # (fase 3) contadores dos EVENTOS: o modulo relogio e som pisca
        'grid': [{k: g.get(k) for k in ('op', 'key', 'j', 'off', 'name', 'unit')} for g in list(_state.get('grid_q') or [])],
        'cue': _state.get('scene_cue') or '',                         # PROXIMA cena (preview/GO)
        'pre_cena': pre if fora else '',   # (12-21) PRE: a mesa da PROXIMA, ao lado da do ar; a aba no PRE troca uma pela outra
        'pre': {'overlays': fora['sources'], 'bindings': fora['bindings'], 'selected': fora['selected'],
                'scene_grade': dict({'on': 1, 'fx': {}}, **(fora['grade'] or {}))} if fora else None,
        'pre_mv': {k: round(v, 3) for k, v in list((_state.get('pre_mv') or {}).items())} if fora else {},   # os movimentos dela (o native desenha a previa)
        'limit': dict(_state.get('limit') or {}, cfg=_limits_cfg()),
        'escureceu': _state.get('escureceu'),   # (fase 0B) CAIXA-PRETA: o ultimo "a saida escureceu por: ..." (n sobe a cada novo)
        'silencio': {'cfg': {k: v for k, v in (getattr(_tuning, 'SILENCIO', None) or {}).items() if k in ('quando', 'amp', 'fonte')},
                     'cal': _state.get('cal') or {}},   # CALIBRAR SILENCIO: quando/ruido + a medicao em andamento (left) ou o resultado (msg)
        'vcam': dict(_state.get('vcam') or {}, cfg=dash_data.vcam_cfg(getattr(_tuning, 'VCAM', None))),   # webcam virtual    # protecao: ganho agora + motivo   # ritmo.py: BPM, TAP, tom, compasso
        'dominant': [round(c, 3) for c in _state.get('dominant', (0.0, 0.0, 0.0))],
        'knobs': _read_knobs(),
        'audio_source': _state.get('audio_source') or _cfg['audio_source'],  # muda ao vivo via set_input
        'audio_media': os.path.relpath(_state['audio_media'], _media_dir()).replace(os.sep, '/')
                       if _state.get('audio_media') else '',   # video 🔊 da mesa no lugar do PulseAudio
        'video_mode': _state.get('video_label') or _cfg['video_mode'],
        # ids no formato das opcoes dos <select> — pro dash sincronizar os dropdowns entre abas
        'inputs': {'audio': _state.get('audio_source', ''), 'video': _state.get('video_id', '')},
        'output': _state.get('output', {}),   # geometria/fps da janela de saida (imagem sintetizada)
        'health': _state.get('health', {}),   # audio_age (s sem chunk) + stale (fontes paradas) — saude v2
        'output_fps': int(getattr(_tuning, 'OUTPUT_FPS', 60) or 60),   # escolhido no dash v2 (Saida)
        'screens': list(getattr(_tuning, 'SCREENS', None) or []),   # telas do palco (dash v2, Saida)
        'pixel_map': getattr(_tuning, 'PIXEL_MAP', None) or {'on': 0, 'w': 1920, 'h': 1080},
        'bands_hz': {'overlap': int(getattr(_tuning, 'HZ_OVERLAP', 0)),
                     'enabled': int(getattr(_tuning, 'BANDS_ENABLED', 1)),
                     'off': list(getattr(_tuning, 'BANDS_OFF', None) or []),   # botao por coluna (set_bands_off)
                     'gate': dict(getattr(_tuning, 'BAND_GATE', None) or {}),   # limiar por coluna (set_band_gate)
                     'ranges': [list(x) for x in getattr(_tuning, 'FREQ_BAND_HZ', [])],
                     'names': _BAND_NAMES},
        # dinamica por faixa (popup "engrenagem" de cada faixa) — 3 listas de 8, ordem de bands_hz
        'band_tweaks': {'names': _BAND_NAMES,
                        'smoothing': list(getattr(_tuning, 'BAND_SMOOTHING', [])),
                        'attack': list(getattr(_tuning, 'BAND_ATTACK', [])),
                        'peak_decay': list(getattr(_tuning, 'BAND_PEAK_DECAY', []))},
        # canais por instrumento (lista de tamanho livre, ver tuning.CHANNELS) — paralelo as
        # bands_hz acima. levels/hits vem de state['chan'/'chan_hit'] (tamanho fixo _MAX_CHAN
        # no Python) cortado pro tamanho de CHANNELS de verdade.
        'channels': {
            'names': [c.get('name', '') for c in getattr(_tuning, 'CHANNELS', [])],
            'srcs': [c.get('src', '') for c in getattr(_tuning, 'CHANNELS', [])],
            'outputs': [c.get('output', '') for c in getattr(_tuning, 'CHANNELS', [])],
            'levels': [round(v, 3) for v in _state.get('chan', [])[:len(getattr(_tuning, 'CHANNELS', []))]],
            'hits': [round(v, 3) for v in _state.get('chan_hit', [])[:len(getattr(_tuning, 'CHANNELS', []))]],
        },
        # galeria de midia (aba Visuals): so o item ATIVO vai no stream (pro highlight seguir
        # tecla/dropdown); a lista em si o dash busca em /media (init + apos cada edicao) — assim
        # o objeto que um <input> de renomear referencia nao e trocado embaixo dele a 20 Hz.
        'media_active': _media_active_name(),
        # videos com rebate sendo pre-renderizados agora (file relativo a media/, igual MEDIA)
        'overlays': mesa_viva[0],   # camadas vivas (sincroniza abas/janelas do dash)
        'bindings': mesa_viva[1],  # shaders + forcas por fonte (sincroniza abas do dash)
        'selected': _current_selected(),  # fonte selecionada (lista de efeitos mostra a dela)
        'source_fit': dict(getattr(_tuning, 'SOURCE_FIT', None) or {}),   # camera/tela em 'fit'
        'scene': cena,   # set ativo, do MESMO momento da mesa (a lista vem de /scenes)
        'bounce_busy': [os.path.relpath(p, _media_dir()).replace(os.sep, '/')
                        for p in _state.get('bounce_busy', [])],
        'html5_mtime': os.path.getmtime(_HTML5) if os.path.exists(_HTML5) else 0,   # cliente recarrega a aba quando o dash5 muda
    }


def _media_active_name():
    """nome do item de midia tocando agora ('' se o input e webcam/tela). O video_id colapsa
    pra 'media' generico, entao o nome vem do dict state['video']."""
    v = _state.get('video') or {}
    return v.get('name', '') if v.get('mode') == 'media' else ''


# ===== ROTAS POST (revisao de design 4c, 2026-12-05): uma TABELA rota -> funcao, no lugar de 50 `if path == ...` com o mesmo
# try/responde/except copiado em cada um. A funcao recebe (raw, path, base) e DEVOLVE a resposta: dict/list = JSON 200; bytes = 200
# com esse corpo; tupla (codigo, tipo, corpo[, cabecalhos]) = a resposta inteira. Erro de pedido (corpo que nao e' JSON, campo
# faltando, tipo errado, lista no lugar de objeto) ou de disco = 400 com a mensagem — o mesmo pra todas (antes cada rota tinha o seu
# conjunto: corpo `[]` ou um OSError derrubavam a conexao em 11 delas). Rota nova = uma funcao com @rota.
_POST = {}
_OK = b'{"ok":true}'
_ERRO_PEDIDO = (KeyError, ValueError, TypeError, AttributeError, IndexError, OSError)


def rota(*paths):
    def reg(f):
        for p in paths:
            _POST[p] = f
        return f
    return reg


def _j(raw, vazio=False):
    """o corpo JSON do pedido (vazio=True: corpo vazio = {})"""
    return json.loads(raw.decode() or ('{}' if vazio else ''))


@rota('/bands')
def _r_bands(raw, path, base):
    b = _j(raw)
    return set_band_ranges(b.get('overlap'), b['ranges'], enabled=b.get('enabled'))


@rota('/cue')   # {name} marca | {step: +-1} encoder | {take: 1} GO | {name: ''} limpa
def _r_cue(raw, path, base):
    b = _j(raw, vazio=True)
    out = take_cue() if b.get('take') else set_cue(b.get('name'), int(b.get('step') or 0))
    return {'cue': _state.get('scene_cue') or '', 'went': out if b.get('take') else ''}


# as rotas que editam UMA cena: com X-Prisma-Cena vao pra ela | as que valem pra TODAS (mexeriam no ar): recusadas no PRE
_PRE_ROTAS = {'/mesa', '/overlays', '/bindings', '/scene-grade', '/select', '/grid', '/btn'}
_PRE_NAO = {'/macros', '/source-fit', '/vid', '/state-cmd', '/try'}


@rota('/pre')   # {on: 1|0}: a aba vai trocar de mesa (a do ar <-> a da PROXIMA). Sem PROXIMA = marca a seguinte da lista. -> {cue}
def _r_pre(raw, path, base):
    if _j(raw).get('on') and not _state.get('scene_cue') and not set_cue(step=1):
        raise ValueError('não há outra cena pra preparar: crie uma segunda')
    if _vivo & {'OVERLAYS', 'BINDINGS'}:   # o gesto que ainda estava so' ao vivo (o fader do MIDI grava 0,3 s depois): o dash corta os envios na troca
        with _trava_show():
            _grava_mesa()
            save_active_scene()
    if _state.get('scene_cue'):
        _grava_fora(_state['scene_cue'])
    _state['pre_lv'] = {'btn': {}, 'btn_n': {}, 'ev_man': {}}   # nenhum botao apertado
    _mesa['eco'] += 1
    return {'cue': _state.get('scene_cue') or ''}


@rota('/try')   # {key, variants: [{shaders}]} — previa fora do ar; variants [] para
def _r_try(raw, path, base):
    b = _j(raw)
    return {'n': set_try(b.get('key'), b.get('variants'))}


@rota('/vcam')   # {on, w, fps}
def _r_vcam(raw, path, base):
    return set_vcam(_j(raw))


@rota('/limits')   # {on, flash, forca, limiar, bright}
def _r_limits(raw, path, base):
    return set_limits(_j(raw))


@rota('/macros')   # {v: [4 x 0..1], save}
def _r_macros(raw, path, base):
    b = _j(raw)
    return set_macros(b['v'], save=bool(b.get('save')))


@rota('/grid')   # acao discreta na GRADE (liga/desliga atomo ou caixa, disparar evento): grid_request
def _r_grid(raw, path, base):
    return grid_request(_j(raw))


@rota('/btn')   # ENVELOPE DE BOTAO: {id, on: 1|0} = apertou/soltou (na hora, sem grade) -> state['btn'][id], state['btn_n'][id] (apertos)
def _r_btn(raw, path, base):
    b, st = _j(raw), _state.setdefault('pre_lv', {}) if _fora() else _state   # (PRE: cenas duplicadas tem os mesmos ids; o aperto e' so' da previa)
    mid = str(b.get('id') or '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,24}', mid):
        raise ValueError('id do alterador invalido')
    on = 1 if b.get('on') else 0
    if on:
        n = st.setdefault('btn_n', {})
        n[mid] = n.get(mid, 0) + 1
    st.setdefault('btn', {})[mid] = on
    return b'{}'


@rota('/vid')   # TOCAR DO PONTO (2026-12-08): {file} = o video recomeca na marca (OVERLAYS[].ini) -> state['vgo'][file] += 1 (o native ve a mudanca)
def _r_vid(raw, path, base):   # (12-09) {file, t: 0..1} = o LUGAR ATUAL vai pra t (arrastar a agulha / knob MIDI): state['vseek'][file] = [n, t]
    b = _j(raw)
    f = str(b.get('file') or '').replace('\\', '/')
    if not f or '..' in f or f.startswith('/') or ':' in f:
        raise ValueError('video invalido')
    if b.get('t') is not None:
        t = float(b['t'])
        if not 0.0 <= t <= 1.0:
            raise ValueError('t fora de 0..1')
        sk = _state.setdefault('vseek', {})
        sk[f] = [(sk.get(f) or [0])[0] + 1, t]
        return b'{}'
    n = _state.setdefault('vgo', {})
    n[f] = n.get(f, 0) + 1
    return b'{}'


@rota('/warp')   # knob: ARRASTO INFINITO — {x, y} px fisicos da tela -> o cursor volta pra la' (plat)
def _r_warp(raw, path, base):
    b = _j(raw)
    if b.get('get'):   # {get: 1} = onde o cursor esta' agora (px fisicos; Windows) -> {ok, x, y} | {ok: false}
        pos = plat.pointer_pos()
        return {'ok': True, 'x': pos[0], 'y': pos[1]} if pos else {'ok': False}
    return {'ok': plat.warp_pointer(int(b['x']), int(b['y']))}


@rota('/tempo-cmd')   # bloco da musica: {cmd: x2|d2|one|nudge|frase1|secao, arg?} -> native audio_thread
def _r_tempo_cmd(raw, path, base):
    b = _j(raw)
    if b.get('cmd') not in ('x2', 'd2', 'one', 'nudge', 'frase1', 'secao'):
        raise ValueError('cmd desconhecido')
    arg = max(-0.25, min(0.25, float(b.get('arg') or 0))) if b['cmd'] == 'nudge' else b.get('arg')
    if b['cmd'] == 'secao' and arg not in dash_data.SECOES:
        raise ValueError('secao desconhecida')
    _state.setdefault('tempo_cmd', []).append((b['cmd'], arg, time.monotonic()))
    return b'{}'


@rota('/state-cmd')   # {id, op: semear|limpar} -> o atomo com estado <id> semeia / zera JA' (native run_state)
def _r_state_cmd(raw, path, base):
    return state_cmd(_j(raw))


@rota('/mv-freeze')   # SOCORRO: {on: 0|1} congela todos os movimentos onde estao (native _mod_value)
def _r_mv_freeze(raw, path, base):
    _state['mv_freeze'] = int(bool(_j(raw, vazio=True).get('on')))
    return {'on': _state['mv_freeze']}


@rota('/tap')   # toque do TAP (botao/MIDI): o relogio do servidor marca (native audio_thread consome)
def _r_tap(raw, path, base):
    _state.setdefault('tap_q', []).append(time.monotonic())
    return b'{}'


@rota('/tempo')   # {auto: 1} volta pro BPM detectado | {quant, beats, colors} config
def _r_tempo(raw, path, base):
    b = _j(raw, vazio=True)
    if b.get('auto'):
        _state['tempo_auto'] = True
    return set_tempo_cfg({k: b[k] for k in ('quant', 'beats', 'colors', 'bars') if k in b})


@rota('/lights')   # {cfg} -> tuning.LIGHTS (aba Luzes)
def _r_lights(raw, path, base):
    return set_lights(_j(raw))


@rota('/lights/discover')   # quem responde na rede (ArtPoll + WLED), ~2 s
def _r_lights_discover(raw, path, base):
    return luzes.discover()


@rota('/lights/scan')   # {src, unis, n, settle, host} comeca | {stop: 1} para (native light_scan_thread); corpo ruim = {}
def _r_lights_scan(raw, path, base):
    try:
        b = _j(raw, vazio=True)
    except ValueError:
        b = {}
    if not isinstance(b, dict):
        b = {}
    if b.get('stop'):
        _state['light_scan_stop'] = True
    else:
        _state['light_scan_req'] = b
    return b'{}'


@rota('/bands-off')   # {off: ['kick', 'Sub-bass', ...]}
def _r_bands_off(raw, path, base):
    return {'off': set_bands_off(_j(raw)['off'])}


@rota('/lugar')   # {op: listar | salvar | abrir | apagar, nome}
def _r_lugar(raw, path, base):
    b = _j(raw)
    return lugar(b.get('op', 'listar'), b.get('nome', ''))


@rota('/camera')   # {id: '/dev/video0', nome: 'C922 Pro Stream Webcam' | ''}
def _r_camera(raw, path, base):
    b = _j(raw)
    set_camera(b.get('id'), b.get('nome'))
    return cameras()


@rota('/map-test')   # padrao de teste por painel / identificar (P2)
def _r_map_test(raw, path, base):
    return map_test(_j(raw))


@rota('/silencio')   # {op: 'medir' | 'limpar'} — CALIBRAR SILENCIO
def _r_silencio(raw, path, base):
    return calibrar_silencio(_j(raw).get('op'))


@rota('/band-gate')   # {gate: {'Sub-bass': {th: 0.3, m: 'ativa'|'teto'}, 'amp': ...}}
def _r_band_gate(raw, path, base):
    return {'gate': set_band_gate(_j(raw)['gate'])}


@rota('/tweaks')
def _r_tweaks(raw, path, base):
    return set_band_tweaks(_j(raw))


@rota('/channels')
def _r_channels(raw, path, base):
    return set_channels(_j(raw)['channels'])


@rota('/new-shader')
def _r_new_shader(raw, path, base):
    rel = new_shader(_j(raw)['name'])
    return {'shader': rel}


@rota('/rename-shader')
def _r_rename_shader(raw, path, base):
    b = _j(raw)
    return {'shader': rename_shader(b['name'], b['newname'])}


@rota('/delete-shader')
def _r_delete_shader(raw, path, base):
    delete_shader(_j(raw)['name'])
    return _OK


@rota('/shader-key')
def _r_shader_key(raw, path, base):
    b = _j(raw)
    return bind_shader_key(b['name'], b.get('key', ''))


@rota('/transition-default', '/new-transition', '/rename-transition', '/delete-transition')
def _r_transition(raw, path, base):
    b = _j(raw)
    if path == '/transition-default':
        set_transition_default(b['name'])
    elif path == '/new-transition':
        new_transition(b['name'])
    elif path == '/rename-transition':
        rename_transition(b['name'], b['newname'])
    else:
        delete_transition(b['name'])
    return _transitions_payload()


@rota('/shader-set', '/shader-set-new', '/shader-set-del', '/media-set', '/media-set-new', '/media-set-del')
def _r_sets_de_arquivos(raw, path, base):
    name = _j(raw)['name']
    fn = {'/shader-set': set_active_shader_set, '/shader-set-new': create_shader_set,
          '/shader-set-del': delete_shader_set, '/media-set': set_active_media_set,
          '/media-set-new': create_media_set, '/media-set-del': delete_media_set}[path]
    out = fn(name)
    # trocar/apagar o set de midia ativo pode mudar o que toca -> reaplica
    if path.startswith('/media-set') and _cfg.get('on_set_input') and (_state.get('video') or {}).get('mode') == 'media':
        _cfg['on_set_input']('video', 'media')
    return {'name': out}


@rota('/media')   # reescreve os itens do set ativo em MEDIA (fit toggle, rename)
def _r_media(raw, path, base):
    b = _j(raw)
    out = set_media(b['media'], b.get('set'))
    # se o item TOCANDO agora mudou (fit sobretudo), reaplica pro ffmpeg respawnar — set_media so mexe no tuning.py, nao no
    # state['video'] que o video_thread observa
    fn = _cfg.get('on_set_input')
    if fn and (_state.get('video') or {}).get('mode') == 'media':
        fn('video', 'media')
    return out


@rota('/media-del')
def _r_media_del(raw, path, base):
    b = _j(raw)
    delete_media(b['name'], b.get('set'))
    return _OK


@rota('/media-key')
def _r_media_key(raw, path, base):
    b = _j(raw)
    return bind_media_key(b['name'], b.get('key', ''))


_MESA_K = {'overlays': 'ov', 'bindings': 'b'}   # o nome curto de cada lista (o dash: revBase.ov / revBase.b; header X-Prisma-Merged)


def _mesa_post(pedido, save):
    """A MESA que a aba mandou: pedido = {'overlays' | 'bindings': (lista inteira, base)}. Cada lista com a MESCLA (fase 3); as duas
    trocadas JUNTAS num lote (fase 5). 409 = alguma base velha ou de antes da troca de cena: NADA aplicado. Mesclou -> os cabos que
    apontam pra no' que o outro apagou soltam (dash_data.solta_fios). -> (lido, {lista: o que ficou}, [listas mescladas])"""
    with lote_da_mesa('mesa'):
        if _fora():
            if _fora() == _active_scene_name():   # entrou no ar entre a chegada do pedido e a trava
                return 409, {'conflito': 'cena', 'rev': rev_now()}, []
            _fora_sync(_fora())
        cur = {'overlays': _current_layers('overlays', 'OVERLAYS'), 'bindings': _current_bindings()}
        novo, mescl = {}, []
        _req.bases = {}
        for key, (val, base) in pedido.items():
            mine, merged = mesa_merge(key, (_norm_overlays if key == 'overlays' else _norm_bindings)(val), base, _req.client, cur[key])
            if mine is None:
                return 409, {'conflito': key, 'rev': rev_now()}, []
            novo[key] = mine
            if merged:
                mescl.append(key)
        if mescl:   # a mescla pode juntar o que nenhuma das abas tinha: chave repetida (as duas criaram a mesma fonte), cabo pro apagado
            ov, bd = novo.get('overlays', cur['overlays']), novo.get('bindings', cur['bindings'])
            ov, bd, n1 = dash_data.chaves_unicas(ov, bd, cur['overlays'], cur['bindings'],
                                                 _norm_bindings(pedido['bindings'][0]) if 'bindings' in pedido else None,
                                                 _norm_overlays(pedido['overlays'][0]) if 'overlays' in pedido else None)
            ov, bd, n2 = dash_data.solta_fios(ov, bd)
            mine_ = {k: _norm_overlays(pedido[k][0]) if k == 'overlays' else _norm_bindings(pedido[k][0]) for k in pedido}
            ov, bd, n3 = dash_data.um_movimento(ov, bd, (_req.bases.get('overlays', cur['overlays']), _req.bases.get('bindings', cur['bindings'])),
                                                (mine_.get('overlays', cur['overlays']), mine_.get('bindings', cur['bindings'])),
                                                (cur['overlays'], cur['bindings']))
            if n1 or n2 or n3:
                novo.update(overlays=ov, bindings=bd)
                mescl = ['overlays', 'bindings']
        out = {}
        for key in ('overlays', 'bindings'):   # (camadas antes: e' a ordem de sempre do dash)
            if key in novo:
                out[key] = (set_overlays if key == 'overlays' else set_bindings)(novo[key])
    if save:   # o disco FORA da trava da grade (fase 5)
        _grava_mesa()
        save_active_scene()
    return 200, out, mescl


def _mesa_resp(code, out, mescl, so=None):
    body = out if so is None or code != 200 else out[so]
    return code, 'application/json', json.dumps(body).encode(), {'X-Prisma-Merged': ','.join(_MESA_K[k] for k in mescl)} if mescl else None


@rota('/mesa')   # (fase 5) {overlays?, bindings?, save, base: {ov, b}}: camadas e pilhas do MESMO gesto num pedido so' (o dash5 junta)
def _r_mesa(raw, path, base):
    b = _j(raw)
    bs = b.get('base') if isinstance(b.get('base'), dict) else {}
    ped = {k: (b[k], bs.get(_MESA_K[k]) if isinstance(bs.get(_MESA_K[k]), int) else None) for k in ('overlays', 'bindings') if k in b}
    if not ped:
        raise ValueError('mesa vazia: mande overlays e/ou bindings')
    return _mesa_resp(*_mesa_post(ped, bool(b.get('save'))))


@rota('/overlays')   # {overlays: [{file, opacity}], save: bool} — ao vivo; save grava (scripts e testes; o dash5 usa a /mesa)
def _r_overlays(raw, path, base):
    b = _j(raw)
    return _mesa_resp(*_mesa_post({'overlays': (b['overlays'], base)}, bool(b.get('save'))), so='overlays')


@rota('/bindings')   # {bindings: {fonte: {shaders, fx}}, save: bool} — igual /overlays
def _r_bindings(raw, path, base):
    b = _j(raw)
    return _mesa_resp(*_mesa_post({'bindings': (b['bindings'], base)}, bool(b.get('save'))), so='bindings')


@rota('/scene', '/scene-new', '/scene-rename', '/scene-del', '/scene-key', '/scene-transition', '/scene-move')
def _r_scene(raw, path, base):
    b = _j(raw)
    if path == '/scene':
        request_scene(b['name'])
    elif path == '/scene-new':
        create_scene(b['name'])
    elif path == '/scene-rename':
        rename_scene(b['name'], b['newname'])
    elif path == '/scene-del':
        delete_scene(b['name'])
    elif path == '/scene-key':
        set_scene_key(b['name'], b.get('key', ''))
    elif path == '/scene-move':   # arrastar na lista = a ordem
        move_scene(b['name'], b.get('to', 0))
    else:
        set_scene_transition(b['name'], b.get('transition', ''))
    return _scenes_payload()


@rota('/source-fit')   # {src: 'webcam:..' | 'screen:..', fit: 'fill' | 'fit'}
def _r_source_fit(raw, path, base):
    b = _j(raw)
    return {'fit': set_source_fit(b['src'], b.get('fit'))}


@rota('/select')   # {src: chave da fonte} — so a selecao (lista de efeitos + captura)
def _r_select(raw, path, base):
    out = select_source(_j(raw)['src'])
    save_active_scene()
    return {'selected': out}


@rota('/cenas-salvar', '/cenas-abrir', '/cenas-apagar', '/cenas-pasta')   # o arquivo .prisma (todas as cenas)
def _r_cenas(raw, path, base):
    b = _j(raw)
    if path == '/cenas-salvar':   # {nome, midia: 0|1, sobre: 0|1, midi: {map, scenes}}
        return salva_cenas(b.get('nome'), bool(b.get('midia', 1)), b.get('midi') or {}, bool(b.get('sobre')))
    if path == '/cenas-abrir':    # {arq, modo: somar|trocar, midi}
        return abre_cenas(b.get('arq'), b.get('modo') or 'somar', b.get('midi') or {})
    if path == '/cenas-apagar':
        p = _arq_path(b.get('arq'))
        os.remove(p)
        if os.path.exists(p[:-len(arquivo_cenas.EXT)] + '.tuning.py'):
            os.remove(p[:-len(arquivo_cenas.EXT)] + '.tuning.py')
        return _OK
    os.makedirs(_CENAS, exist_ok=True)
    if not hasattr(plat, 'abre_pasta') or not plat.abre_pasta(_CENAS):
        raise ValueError('não consegui abrir a pasta: ' + _CENAS)
    return _OK


@rota('/scene-grade')   # {grade: {on, fx: {knob: 0..1}}, save}
def _r_scene_grade(raw, path, base):
    b = _j(raw)
    return {'grade': set_scene_grade(b['grade'], save=bool(b.get('save', True)))}


@rota('/output-grade')   # {grade: {on, test, fx: {knob: 0..1}}, save}
def _r_output_grade(raw, path, base):
    b = _j(raw)
    return {'grade': set_output_grade(b['grade'], save=bool(b.get('save', True)))}


@rota('/screens')   # {screens: [{name, x, y, w, h, pw, ph}], save: bool}
def _r_screens(raw, path, base):
    b = _j(raw)
    return {'screens': set_screens(b['screens'], save=bool(b.get('save', True)))}


@rota('/pixelmap')   # {on, w, h}
def _r_pixelmap(raw, path, base):
    return {'pixel_map': set_pixel_map(_j(raw))}


@rota('/detect-output')   # -> {monitor, monitors} | 404 {error}
def _r_detect_output(raw, path, base):
    try:
        return detect_led_output()
    except (LookupError, OSError, subprocess.SubprocessError) as e:
        return 404, 'application/json', json.dumps({'error': str(e)}).encode()


@rota('/tela')   # {segurar: 1|0}: segura a tela acesa enquanto o PRISMA esta' aberto
def _r_tela(raw, path, base):
    return tela(int(bool(_j(raw).get('segurar'))))


@rota('/output-fps')   # {fps: 24|30|50|60}
def _r_output_fps(raw, path, base):
    return {'fps': set_output_fps(_j(raw)['fps'])}


# DESPEDIDA DAS LUZES DO MIDI (12-06, pedido: "faca o prisma fechar instantaneo e sem esperar a animacao, mas continue a animacao"): o
# dash registra a animacao de fechar (quadros das 16 luzes + ms) ao ligar o controlador; ao FECHAR (qualquer jeito, no finally do
# native) luzes_fim() entrega pro plat.midi_despedida, que toca num processo solto depois que o navegador solta a porta.
_LUZES = _fica('_LUZES', {})


@rota('/luzes-fim')   # {nome: 'MIDI Mix', notas: [16], quadros: [[16 bools, ms], ...]} | {} = esquece
def _r_luzes_fim(raw, path, base):
    d = _j(raw, vazio=True) or {}
    _LUZES.clear()
    if d.get('quadros') and d.get('notas'):
        _LUZES.update(nome=str(d.get('nome') or 'MIDI Mix'), notas=[int(n) for n in d['notas']][:64],
                      quadros=[[[bool(x) for x in q][:64], max(0, min(5000, int(ms)))] for q, ms in d['quadros']][:400])
    return {'ok': bool(_LUZES) and hasattr(plat, 'midi_porta') and bool(plat.midi_porta(_LUZES['nome']))}


def luzes_fim():
    """chamado UMA vez ao fechar (finally do native): toca a despedida registrada. True = tocando."""
    L = dict(_LUZES)
    _LUZES.clear()
    return bool(L) and hasattr(plat, 'midi_despedida') and plat.midi_despedida(L['nome'], L['notas'], L['quadros'])


@rota('/painel')   # {ks: {chave: {v, t}}, save: 1}
def _r_painel(raw, path, base):
    return {'n': grava_painel(_j(raw)['ks'])}


@rota('/quit')   # Esc segurado 2 s = Alt+F4 em tudo: SIGTERM no proprio processo -> o handle_sigterm do native zera running (sai pelo
def _r_quit(raw, path, base):   # fluxo normal) e o atexit fecha o navegador do dash
    grid_flush()   # o que a grade mudou e ainda nao foi pro disco (F2)
    threading.Timer(0.1, plat.quit_self).start()
    return _OK


@rota('/output')
def _r_output(raw, path, base):
    _cfg.get('on_set_output')(_j(raw))
    return _OK


@rota('/knob')   # formulario: name=...&value=...
def _r_knob(raw, path, base):
    q = urllib.parse.parse_qs(raw.decode())
    return {'value': set_knob(q['name'][0], q['value'][0])}


@rota('/input')   # formulario: kind=...&id=...
def _r_input(raw, path, base):
    q = urllib.parse.parse_qs(raw.decode())
    _cfg.get('on_set_input')(q['kind'][0], q['id'][0])
    return _OK


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass  # sem spam de request no stdout do synth

    def _send(self, code, ctype, body, extra=None):
        self.send_response(code)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('X-Prisma-Rev', str(rev_now()))   # (fase 3) a revisao DEPOIS deste pedido: a aba ignora SSE mais velho
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split('?')[0]
        _req.pre = ''
        if path in ('/', '/v5', '/dash5.html', '/v6'):   # o dash = dash5 (o canvas dos modulos como jogo); v1-v4 apagados (2026-11-26, plano fase 1)
            self._send(200, 'text/html; charset=utf-8', open(_HTML5, 'rb').read())
        elif path == '/receitas':   # classicos refeitos em atomos (dash v5)
            self._send(200, 'application/json', json.dumps({'list': _list_recipes()}).encode())
        elif path in ('/favicon.png', '/favicon.ico'):  # navegador tambem sonda /favicon.ico
            try:
                self._send(200, 'image/png', open(_FAVICON, 'rb').read())
            except FileNotFoundError:
                self._send(404, 'text/plain', b'nope')
        elif path == '/painel':
            self._send(200, 'application/json', json.dumps(le_painel()).encode())
        elif path == '/knobs':
            self._send(200, 'application/json', json.dumps(KNOBS).encode())
        elif path == '/thumb':
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            jpg = thumb((q.get('src') or [''])[0])
            if jpg:
                self._send(200, 'image/jpeg', jpg)
            else:
                self._send(404, 'text/plain', b'sem imagem')
        elif path == '/frame':   # dash v2: pixels crus reduzidos (rgb24) pra canvas, ~15 fps — ver native _preview_frame
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            fn = _cfg.get('on_frame')
            got = fn((q.get('which') or ['src'])[0], (q.get('src') or [''])[0]) if fn else None
            if not got:
                self._send(204, 'text/plain', b'')
            else:
                data, w, h = got
                # (fase 1, 2026-11-26) ?w= a largura que a previa OCUPA na tela (o modulo de longe pede menos: passo inteiro, sem
                # interpolar) e ?fmt=rgba (o dash poe direto num ImageData, sem o laco rgb->rgba no JS a cada quadro)
                want = int((q.get('w') or ['0'])[0] or 0)
                rgba = (q.get('fmt') or [''])[0] == 'rgba'
                if (0 < want < w) or rgba:
                    try:
                        import numpy as np
                        a = np.frombuffer(data, np.uint8).reshape(h, w, 3)
                        if 0 < want < w:
                            k = max(1, w // want)
                            a = a[::k, ::k]
                        if rgba:
                            a = np.concatenate([a, np.full(a.shape[:2] + (1,), 255, np.uint8)], 2)
                        h, w = a.shape[:2]
                        data = np.ascontiguousarray(a).tobytes()
                    except (ImportError, ValueError):
                        pass
                self.send_response(200)
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-W', str(w))
                self.send_header('X-H', str(h))
                self.end_headers()
                self.wfile.write(data)
        elif path == '/outputs':   # consulta periodica do dash v2 (reconhecer telao novo/formato trocado)
            try:
                self._send(200, 'application/json', json.dumps(list_outputs()).encode())
            except (OSError, subprocess.SubprocessError) as e:
                self._send(500, 'text/plain', str(e).encode())
        elif path == '/inputs':
            fn = _cfg.get('on_inputs')
            self._send(200, 'application/json', json.dumps(fn() if fn else {}).encode())
        elif path == '/output-grade':
            self._send(200, 'application/json', json.dumps(
                {'grade': _current_output_grade(), 'defaults': output_grade_defaults()}).encode())
        elif path == '/shaders':  # glob aqui, nao no _payload de 20 Hz (igual /inputs)
            s = _active_shader_set()
            al = _all_shaders()   # todos os sets (nao ha seletor de SHADER_SET no dash); atalhos = so' o ativo
            self._send(200, 'application/json', json.dumps(
                {'list': al, 'manifests': _shader_manifests(al),
                 'fxDefaults': _shader_manifests(al, defaults=True),
                 'meta': _shader_meta(al),
                 'keys': _read_keys_for('SHADER_KEYS', s),
                 'set': s, 'sets': _list_shader_sets()}).encode())
        elif path == '/escureceu':   # (fase 0B) CAIXA-PRETA: todos os retratos guardados (culpados + os 5 s antes)
            self._send(200, 'application/json', json.dumps({'retratos': list(_state.get('escureceu_todos') or [])}).encode())
        elif path == '/vocab':   # vocabulario do MOVIMENTO (dash: presets, eventos, fontes) — dash_data
            self._send(200, 'application/json', json.dumps(
                {'presets': dash_data.MOV_PRESETS, 'events': dash_data.EVENTS, 'modes': dash_data.MOV_MODES,
                 'sources': MOD_SOURCES, 'shapes': dash_data.LFO_SHAPES, 'secoes': dash_data.SECOES,
                 'modules': dash_data.MODULES, 'ctrl_menu': dash_data.MODULE_CTRL_MENU}).encode())   # (fase 3) o CONTRATO dos modulos
        elif path == '/media':
            s = _active_media_set()
            self._send(200, 'application/json', json.dumps(
                {'list': _read_media(s), 'keys': _read_keys_for('MEDIA_KEYS', s),
                 'current': _media_active_name(), 'overlays': _current_overlays(),
                 'set': s, 'sets': _list_media_sets()}).encode())
        elif path == '/camera':   # idem: a cada 5 s, so' com o Equipamento aberto
            self._send(200, 'application/json', json.dumps(cameras()).encode())
        elif path == '/tela':   # o painel pergunta a cada 5 s, so' com o Equipamento aberto
            self._send(200, 'application/json', json.dumps(tela()).encode())
        elif path == '/uso':
            self._send(200, 'application/json', json.dumps(uso_dos_arquivos()).encode())
        elif path == '/cenas-arq':
            self._send(200, 'application/json', json.dumps(arquivos_de_cenas()).encode())
        elif path == '/transitions':
            self._send(200, 'application/json', json.dumps(_transitions_payload()).encode())
        elif path == '/scenes':
            self._send(200, 'application/json', json.dumps(_scenes_payload()).encode())
        elif path == '/events':
            self._sse()
        else:
            self._send(404, 'text/plain', b'nope')

    _SSE_DIFF = ('overlays', 'bindings', 'source_fit', 'pre')   # so' quando mudam (+ refresco a cada 1 s)

    def _sse(self):
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        try:
            # `self.server is _cfg['srv']` deixa de bater quando um hot-reload troca o servidor
            # -> este loop sai, o EventSource do browser cai e reconecta sozinho no novo.
            # ESTADO POR DIFERENCA (plano, fase 1, 2026-11-26): o patch (overlays/bindings/fit) so' vai quando MUDA (+ 1x por
            # segundo de refresco): antes ia inteiro 30x/s e o dash trocava os objetos dos nos no meio dos gestos (boxDrag, TOUCH_MS)
            last, tick, cena, ate = {}, 0, None, 0
            while _cfg['is_running']() and self.server is _cfg.get('srv'):
                p, tick = _payload(), tick + 1
                if (p['scene'], p['pre_cena'], _mesa['eco']) != cena:   # trocou a cena: a mesa vai em TODA mensagem por 0,5 s (a aba le so' a ultima por quadro e podia perder
                    cena, ate = (p['scene'], p['pre_cena'], _mesa['eco']), tick + 15   # a unica que a trazia: ficava ate' 1 s com os modulos da cena velha)
                for k in self._SSE_DIFF:
                    if k in p:
                        sk = json.dumps(p[k], sort_keys=True)
                        if sk == last.get(k) and tick % 30 and tick > ate:
                            del p[k]
                        else:
                            last[k] = sk
                self.wfile.write(b'data: ' + json.dumps(p).encode() + b'\n\n')
                self.wfile.flush()
                time.sleep(1 / 30)  # 30 Hz — audio novo a ~43 Hz
        except (BrokenPipeError, ConnectionResetError):
            pass  # aba fechou

    def do_POST(self):
        path = self.path.split('?')[0]
        length = int(self.headers.get('Content-Length', 0))
        _req.client = str(self.headers.get('X-Prisma-Client') or '')[:40]   # (fase 3) a aba que pediu (a mesa lembra quem mexeu)
        bs = str(self.headers.get('X-Prisma-Base') or '')
        base = int(bs) if bs.isdigit() else None
        pre = urllib.parse.unquote(str(self.headers.get('X-Prisma-Cena') or ''))   # (PRE) a cena da mesa que a aba tem na mao; a do ar = o caminho de sempre
        pre = '' if pre == _active_scene_name() else pre
        _req.pre = pre if path in _PRE_ROTAS else ''
        if path == '/cenas-enviar':   # body = um .prisma; ?name=<orig>
            body = _Body(self.rfile, length)
            try:
                out = recebe_cenas(urllib.parse.parse_qs(self.path.partition('?')[2]).get('name', [''])[0], body, length)
                self._send(200, 'application/json', json.dumps(out).encode())
            except _ERRO_PEDIDO as e:
                body.drain()
                self._send(400, 'text/plain', str(e).encode())
            return
        if path == '/media-add':  # body = bytes do arquivo; ?name=<orig> — vai direto pro disco
            body = _Body(self.rfile, length)
            try:
                q = urllib.parse.parse_qs(self.path.partition('?')[2])
                entry = add_media(q.get('name', [''])[0], stream=body, length=length, fit=q.get('fit', [''])[0])
                self._send(200, 'application/json', json.dumps(entry).encode())
            except (KeyError, ValueError, TypeError, OSError) as e:
                body.drain()   # recusou antes de ler tudo: esvazia o socket pro navegador ver o erro
                self._send(400, 'text/plain', str(e).encode())
            return
        raw = self.rfile.read(length)
        if pre and path in _PRE_NAO:
            return self._send(400, 'text/plain', 'vale pra todas as cenas e mexeria no ar: saia do PRÉ'.encode())
        f = _POST.get(path)   # (4c) a TABELA de rotas: a funcao devolve a resposta; erro do pedido = 400 com a mensagem
        if f is None:
            return self._send(404, 'text/plain', b'nope')
        try:
            out = f(raw, path, base)
        except _ERRO_PEDIDO as e:
            return self._send(400, 'text/plain', str(e).encode())
        if isinstance(out, tuple):
            return self._send(*out)
        self._send(200, 'application/json', out if isinstance(out, bytes) else json.dumps(out).encode())


def stop():
    """Derruba o servidor atual (usado antes de um hot-reload). shutdown() precisa vir de
    outro thread que nao o do serve_forever — e o caso: quem chama e o audio_thread."""
    srv = _cfg.pop('srv', None)
    if srv is not None:
        srv.shutdown()
        srv.server_close()


def _migrate_default_to_folder(tuning_path=None):
    """One-shot idempotente: "default" era .frag/arquivo solto em presets/ e media/; virou
    pasta real (presets/default/, media/default/) como qualquer set. Move os soltos pra dentro
    e reescreve os caminhos em tuning.py (SHADER, SHADER_KEYS["default"], MEDIA)."""
    path = tuning_path or _cfg['tuning_path']
    sh_def = os.path.join(_SHADERS, 'presets', 'default')
    md_def = os.path.join(_MEDIA, 'default')
    os.makedirs(sh_def, exist_ok=True)
    os.makedirs(md_def, exist_ok=True)
    for f in glob.glob(os.path.join(_SHADERS, 'presets', '*.frag')):      # glob nao entra em subdir
        dest = os.path.join(sh_def, os.path.basename(f))
        os.remove(f) if os.path.exists(dest) else os.rename(f, dest)
    for f in glob.glob(os.path.join(_MEDIA, '*')):
        if os.path.isfile(f):
            dest = os.path.join(md_def, os.path.basename(f))
            os.remove(f) if os.path.exists(dest) else os.rename(f, dest)
    if _tuning is None:
        return
    cur = getattr(_tuning, 'SHADER', '')
    if re.fullmatch(r'presets/[^/]+\.frag', cur):
        set_shader('presets/default/' + os.path.basename(cur), path)
    keys = _read_keys('SHADER_KEYS')
    dflt = keys.get('default') or {}
    if any(re.fullmatch(r'presets/[^/]+\.frag', t) for t in dflt):
        keys['default'] = {('presets/default/' + os.path.basename(t)
                            if re.fullmatch(r'presets/[^/]+\.frag', t) else t): k
                           for t, k in dflt.items()}
        _write_keys('SHADER_KEYS', keys, path)
    media = [dict(m) for m in getattr(_tuning, 'MEDIA', [])]
    if any(m.get('file') and '/' not in str(m['file']).lstrip('/') for m in media):
        for m in media:
            f = str(m.get('file', '')).replace('\\', '/').lstrip('/')
            if f and '/' not in f:
                m['file'] = 'default/' + f
        _write_media(media, path)


def _migrate_to_scenes(tuning_path=None, media_dir=None, shaders_dir=None):
    """One-shot (roda se o tuning.py ainda nao tem SCENES): 'set' deixou de ser PASTA e virou
    CENA. 1) junta as pastas media/<x>/ e presets/<x>/ na default (Biblioteca unica; mesmo nome
    de arquivo = mesmo item, fica 1; .frag de mesmo nome com outro conteudo ganha sufixo -<x>) e
    reescreve MEDIA / SHADER / camadas; 2) cria os sets: 'default' = estado atual e um set por
    pasta de midia antiga (fonte = a midia tocando se era dela, senao a 1a dela)."""
    if _tuning is None or hasattr(_tuning, 'SCENES'):
        return
    path = tuning_path or _cfg['tuning_path']
    md = _media_dir(media_dir)
    sh = shaders_dir or _SHADERS
    was_set = getattr(_tuning, 'MEDIA_SET', 'default')   # antes de voltar pro 'default' la embaixo
    # --- midia
    folders = sorted(d for d in os.listdir(md) if os.path.isdir(os.path.join(md, d)) and d != 'default') \
        if os.path.isdir(md) else []
    os.makedirs(os.path.join(md, 'default'), exist_ok=True)
    fmap = {}                                       # file antigo -> file novo
    for d in folders:
        for f in sorted(os.listdir(os.path.join(md, d))):
            src = os.path.join(md, d, f)
            if not os.path.isfile(src):
                continue
            dest = os.path.join(md, 'default', f)
            os.remove(src) if os.path.exists(dest) else os.rename(src, dest)
            fmap[f'{d}/{f}'] = f'default/{f}'
        shutil.rmtree(os.path.join(md, d), ignore_errors=True)
    old_media = [dict(m) for m in getattr(_tuning, 'MEDIA', [])]
    new_media, by_file, nmap, taken = [], {}, {}, set()
    folder_first = {}                               # pasta antiga -> nome (novo) da 1a midia dela
    for m in old_media:
        f = str(m.get('file', '')).replace('\\', '/').lstrip('/')
        nf = fmap.get(f, f)
        folder = f.split('/')[0] if '/' in f else 'default'
        if nf in by_file:                           # duplicata: vira o item que ja existe
            nmap[m.get('name', '')] = by_file[nf]['name']
        else:
            nm = base = str(m.get('name', '')) or os.path.splitext(os.path.basename(nf))[0]
            i = 2
            while nm in taken:
                nm, i = f'{base}-{i}', i + 1
            taken.add(nm)
            nmap[m.get('name', '')] = nm
            by_file[nf] = dict(m, name=nm, file=nf)
            new_media.append(by_file[nf])
        folder_first.setdefault(folder, by_file[nf]['name'])
    if fmap or len(new_media) != len(old_media):
        _write_media(new_media, path)
    # --- shaders
    pdir = os.path.join(sh, 'presets')
    smap = {}
    for d in sorted(os.listdir(pdir)) if os.path.isdir(pdir) else []:
        if d == 'default' or not os.path.isdir(os.path.join(pdir, d)):
            continue
        os.makedirs(os.path.join(pdir, 'default'), exist_ok=True)
        for f in sorted(glob.glob(os.path.join(pdir, d, '*.frag'))):
            b = os.path.basename(f)
            dest = os.path.join(pdir, 'default', b)
            if os.path.exists(dest) and open(dest, encoding='utf-8').read() == open(f, encoding='utf-8').read():
                os.remove(f)
            else:
                if os.path.exists(dest):
                    b = f'{os.path.splitext(b)[0]}-{d}.frag'
                    dest = os.path.join(pdir, 'default', b)
                os.rename(f, dest)
            smap[f'presets/{d}/{os.path.basename(f)}'] = f'presets/default/{b}'
        shutil.rmtree(os.path.join(pdir, d), ignore_errors=True)
    if getattr(_tuning, 'SHADER', '') in smap:
        set_shader(smap[_tuning.SHADER], path)
    _remap_overlays(fmap, path)
    _remap_shader_layers(smap, path)
    for setter, var in ((set_active_media_set, 'MEDIA_SET'), (set_active_shader_set, 'SHADER_SET')):
        if getattr(_tuning, var, 'default') != 'default':
            try:
                setter('default', path)
            except (KeyError, ValueError):
                pass
    # --- sets
    v = (_state or {}).get('video') or {}
    main = 'media:' + nmap.get(v['name'], v['name']) if v.get('mode') == 'media' and v.get('name') \
        else ((_state or {}).get('video_id') or 'webcam:/dev/video0')
    old = {'overlays': _current_overlays(), 'shader': getattr(_tuning, 'SHADER', 'image.frag'),
           'shader_layers': _current_shader_layers(),
           'fx': {str(k): round(float(x), 4) for k, x in ((_state or {}).get('fx') or {}).items()}}
    scenes = [_upgrade_scene({'name': 'default', 'key': '', 'transition': '', 'video': main, **old})]
    for d in folders:
        vid = main if d == was_set and main.startswith('media:') else \
            ('media:' + folder_first[d] if d in folder_first else main)
        scenes.append(_upgrade_scene({'name': d, 'key': '', 'transition': '', 'video': vid, **old}))
    active = was_set if was_set in folders else 'default'
    _write_scenes(scenes, active=active, tuning_path=path)
    sc0 = next(sc for sc in scenes if sc['name'] == active)
    set_overlays(sc0['sources'], save=True, tuning_path=path)      # o vivo = o set ativo
    set_bindings(sc0['bindings'], save=True, tuning_path=path)
    print(f'dash: sets -> cenas ({", ".join(sc["name"] for sc in scenes)}); ativo: {active}')


def start(state, tuning_mod, tuning_path, is_running, audio_source='', video_mode='',
          port=8765, open_browser=True, on_inputs=None, on_set_input=None, on_set_output=None,
          on_thumb=None, on_frame=None):
    """Sobe o servidor num thread daemon. Degrada sem travar o synth se a porta estiver ocupada.
    open_browser=False num hot-reload pra nao reabrir as abas. on_inputs/on_set_input = callbacks
    do native_synth pra listar/trocar entrada de audio e video. on_set_output = pedido de troca
    da janela de SAIDA (monitor/tela cheia/dimensao — barra "saida" no topo do dash). on_thumb(chave)
    = frame atual de uma fonte viva (bytes rgb24, w, h) | None, pra miniatura da mesa."""
    global _state, _tuning
    _state, _tuning = state, tuning_mod
    state.pop('pool', None)   # (12-18) native aberto antes da retirada ainda filtra por ele: sem a lista, tudo que esta' na mesa volta ja'
    _mesa_log('overlays', rev_now(), _current_layers('overlays', 'OVERLAYS'))   # (fase 3) a 1a base da mescla = a mesa que abriu
    _mesa_log('bindings', rev_now(), _current_bindings())
    port = int(os.environ.get('PRISMA_PORT') or port)   # testes do motor inteiro (fase 0B/5): porta propria, longe do app aberto
    _cfg.update(is_running=is_running, audio_source=audio_source, video_mode=video_mode,
                tuning_path=tuning_path, on_inputs=on_inputs, on_set_input=on_set_input,
                on_set_output=on_set_output, on_thumb=on_thumb, on_frame=on_frame)
    if _limpa_tmp(tuning_path) + _limpa_tmp(copias.painel_de(tuning_path)):
        print('dash: temporario(s) do tuning.py de um processo que morreu no meio da gravacao: apagado(s)')
    try:
        _migrate_default_to_folder()
    except (OSError, KeyError, ValueError) as e:
        print(f'dash: migracao default->pasta pulada ({e})')
    try:
        _migrate_to_scenes()
    except (OSError, KeyError, ValueError) as e:
        print(f'dash: migracao pastas->sets pulada ({e})')
    try:
        if _migrate_banks():
            print('dash: bancos de cenas sairam (2026-12-05): as cenas ficaram na ordem dos bancos')
    except (OSError, KeyError, ValueError) as e:
        print(f'dash: migracao bancos->lista pulada ({e})')
    try:
        srv = ThreadingHTTPServer(('127.0.0.1', port), _Handler)
    except OSError as e:
        print(f'dash desligado (porta {port}: {e})')
        return
    srv.daemon_threads = True
    _cfg['srv'] = srv  # o handler do SSE compara com isso pra sair quando um reload troca o srv
    # poll_interval curto: stop() (shutdown) volta em ~0.1s em vez de 0.5s -> hot-reload sem glitch
    threading.Thread(target=lambda: srv.serve_forever(poll_interval=0.1), daemon=True).start()
    if getattr(_tuning, 'TELA_ACESA', 0) and not _acesa.get('s'):   # estava segurando a tela acesa ao fechar
        threading.Thread(target=_tela_ao_abrir, daemon=True).start()
    url = f'http://127.0.0.1:{port}'
    print(f'dash: {url}/v6')
    if open_browser:
        _open_dash_window(url + '/v6')   # o dash: dash5 com o canvas de JOGO


# navegadores com --app/--user-data-dir (familia Chromium), na ordem de preferencia
_APP_BROWSERS = ('brave-browser', 'google-chrome', 'chromium', 'chromium-browser', 'microsoft-edge')


def _no_translate(prof, origin=None):
    """Prepara o perfil do dash. Grava no Preferences ANTES de abrir: com o navegador aberto ele
    sobrescreve o arquivo.
    - desliga a oferta de traducao (o Brave ignora --disable-features=Translate e o notranslate);
    - (2026-12-02) LIBERA O MIDI pro dash: no Chromium/Brave/Edge de hoje ate' o Web MIDI simples
      exige a permissao "controlar dispositivos MIDI" (content setting midi_sysex); sem ela o
      requestMIDIAccess falha calado e o controlador "nao funciona". O dash so' fala com 127.0.0.1."""
    path = os.path.join(prof, 'Default', 'Preferences')
    try:
        with open(path, encoding='utf-8') as f:
            prefs = json.load(f)
    except (OSError, ValueError):
        prefs = {}
    changed = False
    if prefs.get('translate', {}).get('enabled') is not False:
        prefs.setdefault('translate', {})['enabled'] = False
        changed = True
    if origin:
        ex = prefs.setdefault('profile', {}).setdefault('content_settings', {}).setdefault('exceptions', {})
        stamp = str(int((time.time() + 11644473600) * 1e6))   # relogio do Chromium (microssegundos desde 1601)
        for kind in ('midi_sysex', 'midi'):
            d = ex.setdefault(kind, {})
            pat = origin + ',*'
            if (d.get(pat) or {}).get('setting') != 1:
                d[pat] = {'last_modified': stamp, 'setting': 1}
                changed = True
    if not changed:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(prefs, f)
    except OSError:
        pass


def _raise_output_over_dash():
    """O Brave aparece ~1-2 s DEPOIS da saida e rouba o foco. Espera a janela do dash surgir e
    traz a saida (WM_CLASS prisma.prisma; o dash e' 127.0.0.1__v2.prisma) pra frente: dash fica
    de fundo, no monitor onde ja' abriu. Saida em tela cheia + com foco = barra escondida."""
    t0 = time.monotonic()
    while time.monotonic() - t0 < 15:
        try:
            out = subprocess.run(['wmctrl', '-lx'], capture_output=True, text=True, timeout=2).stdout
        except (OSError, subprocess.TimeoutExpired):
            return
        if any('.prisma ' in l and not l.split()[2].startswith('prisma.') for l in out.splitlines()):
            time.sleep(0.6)   # deixa o Brave terminar de entrar em tela cheia
            subprocess.run(['wmctrl', '-x', '-a', 'prisma.prisma'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
            return
        time.sleep(0.25)


def _open_dash_window(url):
    """Abre o dash numa janela PROPRIA (--app, perfil separado = processo separado) e a fecha ao
    sair do programa: aba aberta pelo SO o navegador nao deixa o window.close() do JS fechar.
    O perfil fica em ~/.config/prisma/dash-browser (localStorage/permissao de MIDI persistem la).
    atexit (e nao _cfg) porque o hot-reload troca este modulo. Sem Chromium -> aba comum.
    PRISMA_NO_BROWSER=1 = nao abre nada (testes do app inteiro)."""
    if os.environ.get('PRISMA_NO_BROWSER'):
        return
    exe = plat.app_browser(_APP_BROWSERS)
    if exe:
        prof = os.path.join(plat.config_dir(), 'dash-browser')
        try:
            os.makedirs(prof, exist_ok=True)
            _no_translate(prof, '/'.join(url.split('/')[:3]))   # origem do dash (http://127.0.0.1:PORTA)
            # --start-maximized (nao --kiosk): janela normal ocupando a tela, com barra de titulo pra
            # arrastar pra outro monitor (maximiza de novo ao soltar no topo / Super+Shift+seta);
            # o perfil lembra o monitor na proxima abertura. --class=prisma = mesmo WM_CLASS da janela
            # de saida (SDL_VIDEO_X11_WMCLASS no native) -> as duas empilham como UM app na barra
            p = subprocess.Popen([exe, '--app=' + url, '--user-data-dir=' + prof, '--start-maximized', '--class=prisma',
                                  # (2026-12-05, "talvez o brave esteja forcando o prisma a ficar versao escura"): o painel ja' e'
                                  # escuro e as cores SIGNIFICAM (imagem/sinal/evento, peles): o "forcar modo escuro" do navegador
                                  # (WebContentsForceDark / forceDarkModeEnabled) nao entra nesta janela
                                  '--disable-features=Translate,WebContentsForceDark', '--blink-settings=forceDarkModeEnabled=false',
                                  '--no-first-run',
                                  '--no-default-browser-check'],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)   # grupo proprio: mata o wrapper e os filhos
        except OSError:
            pass
        else:
            def _close():
                plat.kill_tree(p)
                plat.kill_by_arg('--user-data-dir=' + prof)   # (2026-12-05) a janela da instancia que JA estava aberta (perfil so' do PRISMA)
            atexit.register(_close)
            if not plat.IS_WIN:   # wmctrl
                threading.Thread(target=_raise_output_over_dash, daemon=True).start()
            return
    try:  # uma aba so; audio/image trocam por tab no header (botoes de popup continuam disponiveis)
        webbrowser.open(url, new=2)
    except webbrowser.Error:
        pass


if __name__ == '__main__':  # self-check do parser de linha (roda: python dash_server.py)
    import tempfile
    p = tempfile.mktemp(suffix='.py')
    open(p, 'w', encoding='utf-8').write('KICK_THRESHOLD = 1.5      # grave cru passa X vezes a media\n'
                       'MID_TREBLE_HZ = 4000\n')
    assert set_knob('KICK_THRESHOLD', 2.0, p) == 2.0
    assert _norm_overlays([{'file': 'a.png'}, {'file': 'a.png', 'dup': 2}, {'file': 'a.png'}]) == \
        [{'file': 'a.png', 'opacity': 1.0}, {'file': 'a.png', 'opacity': 1.0, 'dup': 2}], 'mesma fonte 2x (dup)'
    assert _base_key('d/a.mp4#2') == 'd/a.mp4' and _base_key('screen:HDMI#x') == 'screen:HDMI#x'
    assert _remap_bindings({'d/a.png#2': {'shaders': []}}, files={'d/a.png': 'd/b.png'}) == \
        {'d/b.png#2': {'shaders': [], 'fx': {}}}
    two = _norm_bindings({'cam': {'shaders': [{'file': 'x.frag', 'fx': {'a': 0.2}}, {'file': 'x.frag'}]}})
    assert [o.get('fx') for o in two['cam']['shaders']] == [{'a': 0.2}, None], 'mesmo shader 2x na pilha'
    rg = _norm_bindings({'cam': {'shaders': [{'file': 'x.frag', 'region': 'subject'}, {'file': 'y.frag', 'region': 'xyz'}],
                                 'mask': {'th': 1.7, 'soft': 0.1, 'lixo': 3}}})
    assert [o.get('region') for o in rg['cam']['shaders']] == ['subject', None], 'region do item da pilha'
    assert [o.get('kick') for o in _norm_overlays([{'file': 'x.frag', 'kick': True}, {'file': 'y.frag', 'kick': 0}],
                                                 dedupe=False)] == [1, None], 'kick do item da pilha = 1 ou ausente'
    assert rg['cam']['mask'] == {'th': 1.0, 'soft': 0.1}, 'mascara do assunto: so th/soft, 0..1'
    pb = _norm_bindings({POST_KEY: {'shaders': [{'file': 'presets/atomos/Matiz.frag', 'id': 'm1'}]},
                         'cam': {'shaders': [{'file': 'a.frag', 'post': ['m1', 'm1', 'x y', 3, 'm2']}]}})
    assert pb[POST_KEY]['shaders'][0]['id'] == 'm1' and pb['cam']['shaders'][0]['post'] == ['m1', 'm2'], pb
    rc = _list_recipes()
    assert rc and all(x['items'] and all(i['file'].startswith('presets/atomos/') for i in x['items']) for x in rc), 'receitas: so\' atomos'
    cb = _norm_bindings({'~ctl': {'shaders': [{'file': 'ctl', 'id': 'v1', 'xy': [10, 20], 'mod': {'sinal': {'b': ['lfo'], 'id': 'v1'}}}]}})
    assert cb['~ctl']['shaders'][0]['xy'] == [10, 20] and cb['~ctl']['shaders'][0]['mod']['sinal']['id'] == 'v1', \
        'CONTROLADOR (dash v5, pilha ~ctl): lugar e receita passam'
    ch = _norm_overlays([{'file': 'x.frag', 'in': 'chain', 'ins': ['fb', 'cam#2', '../x', 'a', 'b']},
                         {'file': 'y.frag', 'in': 'src', 'ins': 'fb'}], dedupe=False)
    assert [(o.get('in'), o.get('ins')) for o in ch] == [('chain', ['fb', 'cam#2']), ('src', None)], 'entradas do modulo'
    v4 = _norm_overlays([{'file': 'x.frag', 'id': 'k7', 'pub': ['forca', 'x y', 3, 'matiz'], 'grp': 'g1', 'gname': 'Neon',
                          'ins': ['@k2'], 'mod': {'forca': {'b': ['lfo', 'kick'], 'lfo': {'f': 'tri', 'r': 999, 'ph': '0.5'}}}},
                         {'file': 'y.frag', 'id': 'bad id!', 'grp': '../g', 'pub': 'forca'}], dedupe=False)
    assert (v4[0]['id'], v4[0]['pub'], v4[0]['grp'], v4[0]['gname'], v4[0]['ins']) == ('k7', ['forca', 'matiz'], 'g1', 'Neon', ['@k2']), v4[0]
    assert v4[0]['mod']['forca'] == {'b': ['kick', 'lfo'], 'lfo': {'f': 'tri', 'r': 64.0, 'ph': 0.0}}, 'lfo: forma valida, r no teto, fase texto = padrao'
    mv = _norm_mod1({'b': [], 'modo': 'disparo', 'ev': {'src': 'kick', 'cond': {'n': 2}}, 'env': {'d': 999}, 'lo': 0, 'hi': 1, 'id': 'm1x', 'nome': 'pulsa'})
    assert mv == {'b': [], 'lo': 0.0, 'hi': 1.0, 'modo': 'disparo', 'ev': {'src': 'kick', 'cond': {'n': 2}}, 'env': {'a': 0.0, 'd': 64.0},
                  'id': 'm1x', 'nome': 'pulsa'}, mv
    assert _norm_mod1({'b': [], 'modo': 'disparo', 'ev': {'src': 'lixo'}}) is None, 'disparo sem evento valido e sem fonte = nada'
    assert _norm_mod1({'b': ['subbass'], 'modo': 'segue'})['seg'] == {'a': 10.0, 'r': 200.0}
    assert _norm_mod1({'b': ['no:k1', 'no:../x', 'kick']})['b'] == ['kick', 'no:k1'], 'no:<id> = sinal de um no\' (ATOMO v2)'
    assert _norm_mod1({'b': ['kick'], 'q': 'no:k2'})['q'] == 'no:k2'
    assert _norm_overlays([{'file': 'a.frag', 'estado': {'semear': 'frase', 'limpar': 'secao:drop', 'x': 'kick'}}], dedupe=False)[0]['estado'] == \
        {'semear': 'frase', 'limpar': 'secao:drop'}
    assert 'estado' not in _norm_overlays([{'file': 'a.frag', 'estado': {'semear': 'lixo'}}], dedupe=False)[0]
    st_ = {}
    assert state_cmd({'id': 'r1', 'op': 'limpar'}, st_) == {'id': 'r1', 'limpar': 1} and state_cmd({'id': 'r1', 'op': 'limpar'}, st_)['limpar'] == 2
    try:
        state_cmd({'id': 'r1', 'op': 'apaga'}, st_)
        raise AssertionError('op invalido passou')
    except ValueError:
        pass
    assert _norm_mod1({'b': ['lfo'], 'lfo': {'f': 'sin', 'hz': 99}})['lfo']['hz'] == 15.0 and 'hz' not in _norm_mod1({'b': ['lfo'], 'lfo': {'hz': 0}})['lfo']
    assert _norm_mod1({'b': ['lfo'], 'lfo': {'f': 'passos', 'st': [1, 0, 2, 'x']}})['lfo']['st'] == [1.0, 0.0, 1.0]
    assert _norm_mod1({'b': ['mao.y', 'rosto.on'], 'q': 'energia'}) == {'b': ['mao.y', 'rosto.on'], 'q': 'energia'}
    assert _norm_mod1({'b': [], 'modo': 'disparo', 'ev': {'src': 'compasso', 'cond': {'a': 9, 'b': 4}}})['ev']['cond'] == {'a': 4, 'b': 4}
    assert _norm_mod1({'b': [], 'modo': 'disparo', 'ev': {'src': 'kick', 'rel': True}})['ev'] == {'src': 'kick', 'rel': 1}, 'sem som: relogio'
    assert 'rel' not in _norm_mod1({'b': [], 'modo': 'disparo', 'ev': {'src': 'batida', 'rel': 1}})['ev'], 'rel so' + "'" + ' nos eventos do som'
    assert _norm_mod1({'b': [], 'modo': 'disparo', 'ev': {'src': 'chimbal', 'rel': 1}})['ev'] == {'src': 'chimbal', 'rel': 1}
    assert _norm_mod1({'b': ['grave', 'agudo'], 'modo': 'segue'})['b'] == ['grave', 'agudo'], 'grupos de faixas = fontes'
    ac = _norm_overlays([{'file': 'x.mp4', 'acao': {'liga': 'secao:drop', 'desliga': 'mao.on', 'x': 'kick'}}])[0]
    assert ac['acao'] == {'liga': 'secao:drop'}, ac
    assert not ({'id', 'grp', 'pub', 'gname'} & set(v4[1])), 'id/grp invalidos e pub que nao e lista somem'
    fl = _norm_overlays([{'file': 'x.frag', 'filhos': {'fundo': [-200.4, 30], 'x y': [1, 2], 'modo': [True, 1], 'sentido': [1e9, -5]}}], dedupe=False)[0]
    assert fl['filhos'] == {'fundo': [-200, 30], 'sentido': [10000, -5]}, fl
    bm = _norm_mod1({'b': [], 'modo': 'botao', 'btn': {'g': 0, 'a': 2, 'r': 'x', 'q': 0.3}, 'id': 'v1'})
    assert bm == {'b': [], 'modo': 'botao', 'btn': {'g': 0, 'a': 1.0, 'd': 0.0, 's': 1.0, 'r': 0.0, 'q': 0.3}, 'id': 'v1'}, bm   # envelope de botao: limites e padrao (gate)
    assert _norm_mod1({'b': ['lfo'], 'gira': True})['gira'] == 1 and 'gira' not in _norm_mod1({'b': ['lfo'], 'gira': 0}), 'sem fim: a marca da ligacao passa'
    am = _norm_mod1({'b': [], 'modo': 'adsr', 'adsr': {'a': 3, 's': 0.5}, 'ent': 'v2', 'id': 'v3', 'lo': 0.1})
    assert am == {'b': [], 'lo': 0.1, 'modo': 'adsr', 'adsr': {'a': 1.0, 'd': 0.3, 's': 0.5, 'r': 0.4}, 'ent': 'v2', 'id': 'v3'}, am   # ADSR no fio
    assert _norm_mod1({'b': [], 'modo': 'adsr', 'ent': 'x y'}) == {'b': [], 'modo': 'adsr', 'adsr': dict(dash_data.ADSR_PADRAO)}, 'ADSR sem entrada valida: fica (sem ent)'
    mp6 = _norm_overlays([{'file': 'a.png', 'id': 'c1', 'mp': [310.6, '40']}, {'file': '@c1', 'mp': [1, 2, 3]}, {'file': 'b.png', 'mp': 'x'},
                          {'kind': 'mix', 'id': 'm1', 'mp': [-5, 9]}, {'kind': 'out', 'id': 'o1', 'mp': [True, 1]}])
    assert (mp6[0]['mp'], mp6[3]['mp']) == ([311, 40], [0, 9]) and not any('mp' in x for x in (mp6[1], mp6[2], mp6[4])), mp6
    mb6 = _norm_bindings({'@c1': {'shaders': [{'file': 'blur.frag', 'id': 'a1', 'mp': [12, 34]}]}})
    assert mb6['@c1']['shaders'][0]['mp'] == [12, 34], mb6   # (o atomo da pilha guarda o lugar dele: vai junto nas bindings)
    v5 = _norm_overlays([{'file': 'webcam:/dev/video0', 'id': 'c1', 'xy': [12.4, '30'], 'fold': 1, 'n': 3}, {'file': '@c1', 'xy': 'x', 'n': '2'}])
    assert (v5[0]['xy'], v5[0]['fold'], v5[0]['id'], v5[0]['n']) == ([12, 30], 1, 'c1', 3) and not {'xy', 'n'} & set(v5[1]), v5
    gn = _norm_overlays([{'file': 'a.png', 'id': 'c1'}, {'kind': 'out', 'id': 'o1', 'nome': ' saída 1 ', 'rect': [0.5, 0, 0.5, 1], 'xy': [9, 9],
                          'layers': [{'from': '@c1', 'opacity': 0.4, 'blend': 'soma', 'mod': {'opacity': ['kick'], 'x': ['kick']}},
                                     {'from': 'c1'}, {'from': '@m1', 'off': True, 'opacity': 1}]},
                         {'kind': 'mix', 'id': 'm1', 'layers': []}, {'kind': 'mix', 'id': 'x y'}, {'kind': 'mix', 'id': 'm1'}])
    assert gn[1] == {'kind': 'out', 'id': 'o1', 'nome': 'saída 1', 'xy': [9, 9], 'rect': [0.5, 0, 0.5, 1],
                     'layers': [{'from': '@c1', 'opacity': 0.4, 'blend': 'soma', 'mod': {'opacity': {'b': ['kick']}}}, {'from': '@m1', 'off': 1}]}, gn[1]
    assert [_chkey(o) for o in gn] == ['a.png', '+o1', '+m1'], 'staging/saida = +<id>; id invalido ou repetido sai'
    mx = _norm_overlays([{'kind': 'mix', 'id': 'm2', 'jacks': 4, 'layers': [{'from': '@c1', 'slot': 2}, {'from': '@c1', 'slot': 'x'}]},
                         {'kind': 'mix', 'id': 'm3', 'jacks': 99}, {'kind': 'out', 'id': 'o2', 'jacks': 4}])
    assert mx[0]['jacks'] == 4 and mx[0]['layers'] == [{'from': '@c1', 'slot': 2}, {'from': '@c1'}] and 'jacks' not in mx[1] and 'jacks' not in mx[2], mx
    mx = _norm_overlays([{'kind': 'mix', 'id': 'm2', 'jacks': 8, 'layers': [{'from': f'@c{i}', 'slot': i} for i in range(50)]}])[0]['layers']
    assert len(mx) == 50 and mx[49] == {'from': '@c49', 'slot': 49}, 'o mixer nao tem limite de entradas'
    assert _norm_overlays([{'file': 'M.frag', 'id': 'h2', 'espelho': 'h1'}], dedupe=False)[0]['espelho'] == 'h1'
    mb = _norm_bindings({'cam': {'shaders': [], 'matte': {'items': [{'file': 'presets/atomos/Assunto.frag', 'fx': {'limiar': 0.4}}],
                                                         'op': 'ou', 'cut': 1}},
                         'v': {'shaders': [], 'matte': {'items': [], 'op': 'ou'}}})
    assert mb['cam']['matte'] == {'items': [{'file': 'presets/atomos/Assunto.frag', 'opacity': 1.0, 'fx': {'limiar': 0.4}}],
                                  'op': 'ou', 'cut': 1} and 'matte' not in mb['v'], mb
    rm = _remap_bindings(mb, shaders={'presets/atomos/Assunto.frag': 'presets/atomos/Pessoa.frag'})
    assert rm['cam']['matte']['items'][0]['file'] == 'presets/atomos/Pessoa.frag' and rm['cam']['matte']['cut'] == 1, rm
    assert 'matte' not in _remap_bindings(mb, shaders={'presets/atomos/Assunto.frag': None})['cam'], 'mascara apagada some'
    assert _norm_overlays([{'file': '@k7', 'opacity': 0.5}, {'file': '@k7', 'dup': 2}]) == \
        [{'file': '@k7', 'opacity': 0.5}, {'file': '@k7', 'opacity': 1.0, 'dup': 2}], 'fileira que nasce de um modulo (ramo)'
    _st0 = _state
    _state = {}
    assert set_try('cam', [{'shaders': [{'file': 'x.frag', 'fx': {'a': 2}}]}, 'lixo', {'shaders': []}] * 3) == 4
    assert _state['try']['key'] == 'cam' and _state['try']['v'][0]['shaders'][0]['fx'] == {'a': 1.0} and len(_state['try']['v']) == 4
    assert set_try('cam', []) == 0 and _state['try'] is None, 'lista vazia para a previa'
    assert select_source('@k7') == '@k7' and _state['selected'] == '@k7', 'ramo: selecionar nao abre captura'
    _state = _st0
    assert _norm_overlays([{'file': 'a.png', 'opacity': 1, 'off': True}, {'file': 'b.png', 'off': 0}]) == \
        [{'file': 'a.png', 'opacity': 1.0, 'off': 1}, {'file': 'b.png', 'opacity': 1.0}], 'off (desligada) se perdeu'
    assert [o.get('audio') for o in _norm_overlays([{'file': 'a.mp4', 'audio': 1}, {'file': 'b.mp4', 'audio': True},
                                                   {'file': 'c.mp4'}])] == [1, None, None], '🔊 e so 1 por mesa'
    assert _norm_overlays([{'file': 'x.frag', 'mod': {'matiz': ['kick', 'lixo', 'subbass'], 'vazio': [],
                                                       'luz': {'b': ['air'], 'lo': -1, 'hi': '0.4'}}}], dedupe=False)[0]['mod'] \
        == {'matiz': {'b': ['subbass', 'kick']}, 'luz': {'b': ['air'], 'lo': 0.0, 'hi': 0.4}}, \
        '♪ knob: faixas validas na ordem do espectro, lista velha vira {b}, lo/hi 0..1, vazio some'
    sg = _norm_screens([{'name': 'a', 'x': 0, 'y': 0, 'w': 1, 'h': 1, 'pw': 10, 'ph': 10, 'grade': {'gama': 0.7, 'x y': 1}},
                        {'name': 'b', 'x': 0, 'y': 0, 'w': 1, 'h': 1, 'pw': 10, 'ph': 10, 'grade': {'gama': 0.7}}])
    assert 'grade' not in sg[0] and sg[1]['grade'].get('gama') == 0.7, 'calibracao por tela: knob invalido zera, valido passa'
    txt = open(p, encoding='utf-8').read()
    assert 'KICK_THRESHOLD = 2.0 ' in txt, txt
    assert '# grave cru passa X vezes a media' in txt, 'comentario perdido'
    assert set_knob('KICK_THRESHOLD', 99, p) == _SPEC['KICK_THRESHOLD']['max'], 'sem clamp'
    set_knob('MID_TREBLE_HZ', 3000.4, p)
    assert 'MID_TREBLE_HZ = 3000\n' in open(p, encoding='utf-8').read(), 'int knob deve ficar inteiro'
    try:
        set_knob('NOPE', 1, p)
        assert False, 'aceitou nome desconhecido'
    except KeyError:
        pass

    # --- band ranges ---
    default = [[20, 250], [250, 500], [500, 2000], [2000, 4000],
              [4000, 6000], [6000, 10000], [10000, 16000], [16000, 20000]]
    # crossover: sem sobreposicao (empurra o lo do vizinho), mas mantem o buraco
    fixed = _clamp_ranges(0, [[20, 469], [90, 800]] + default[2:])
    assert fixed[0] == [20, 469], fixed                                  # respeitado
    assert fixed[1][0] == 469, fixed                                     # lo empurrado (nao invade)
    assert fixed[1] == [469, 800], fixed
    assert all(fixed[i][1] <= fixed[i + 1][0] for i in range(7)), fixed  # nao sobrepoe
    assert all(fixed[i][0] < fixed[i][1] for i in range(8)), fixed       # lo<hi
    gap = _clamp_ranges(0, [[20, 100], [300, 500]] + default[2:])
    assert gap[0] == [20, 100] and gap[1] == [300, 500], gap             # BURACO 100..300 preservado
    # faixas trocadas de lugar (Air no grave, Sub-bass no agudo): aceitas como vieram
    sw = [[20, 250] if i == 7 else [16000, 20000] if i == 0 else x for i, x in enumerate(default)]
    assert _clamp_ranges(0, sw) == sw, _clamp_ranges(0, sw)
    # overlap: mantem sobreposicao
    ov = _clamp_ranges(1, [[39, 469], [200, 500]] + default[2:])
    assert ov[0] == [39, 469] and ov[1] == [200, 500], ov
    # escrita no arquivo
    open(p, 'w', encoding='utf-8').write('HZ_OVERLAP = 0\nBANDS_ENABLED = 1\nFREQ_BAND_HZ = [\n    [20, 250],  # Sub-bass\n]\n')
    out = set_band_ranges(1, [[39, 469], [200, 500]] + default[2:], p, enabled=0)
    txt = open(p, encoding='utf-8').read()
    assert out['overlap'] == 1 and out['enabled'] == 0 and 'HZ_OVERLAP = 1' in txt, txt
    assert 'BANDS_ENABLED = 0' in txt, txt
    assert '[39, 469],  # Sub-bass' in txt and '[200, 500],  # Low-mid' in txt, txt
    assert txt.count('FREQ_BAND_HZ = [') == 1 and txt.rstrip().endswith(']'), txt
    out2 = set_band_ranges(1, default, p)  # enabled=None (default) -> nao mexe na linha
    assert 'enabled' not in out2 and 'BANDS_ENABLED = 0' in open(p, encoding='utf-8').read(), out2
    lg = _norm_lights({'on': True, 'fps': 999, 'fixtures': [{'ch': 'DRGB?', 'addr': 0, 'count': 60, 'mod': {'b': ['air', 'x']},
                                                            'zone': [0, 0, 2, 1], 'color': [300, 1, 2]}, 'lixo', {'addr': 'x'}]})
    assert lg == {'on': 1, 'host': '255.255.255.255', 'fps': 60, 'fixtures': [
        {'name': 'luz 1', 'ch': 'drgb', 'uni': 0, 'addr': 1, 'count': 60, 'zone': [0.0, 0.0, 1.0, 1.0],
         'color': [255, 1, 2], 'mod': {'b': ['air']}}]}, lg
    assert set_lights(lg, p)['fps'] == 60 and open(p, encoding='utf-8').read().count('LIGHTS = ') == 1
    assert set_lights({'on': 0}, p)['fixtures'] == [] and open(p, encoding='utf-8').read().count('LIGHTS = ') == 1
    assert set_macros([2, -1, '0.5'], save=True, tuning_path=p) == [1.0, 0.0, 0.5, 0.0]
    ns = {}; exec(open(p, encoding='utf-8').read(), ns); assert ns['MACROS'] == [1.0, 0.0, 0.5, 0.0], 'macros gravados'
    assert _norm_mod1({'b': ['m2', 'air', 'nada']}) == {'b': ['air', 'm2']}, 'macro = fonte do ♪'
    assert set_vcam({'on': 1, 'w': 640}, p) == {'on': 1, 'w': 640, 'h': 360, 'fps': 30}
    assert set_limits({'bright': 0.05, 'flash': 0}, p) == {'on': 1, 'flash': 0, 'forca': 0.8, 'limiar': 3, 'bright': 0.2}, 'teto minimo 0.2'
    lm_ = set_limits({'forca': 7, 'limiar': 1}, p)
    assert (lm_['forca'], lm_['limiar']) == (1.0, 2) and set_limits({'limiar': 9}, p)['limiar'] == 6, ('forca 0..1, limiar 2..6', lm_)
    st_cue = globals()['_state']
    globals()['_state'] = {}
    ns_ = [sc['name'] for sc in _read_scenes()]
    if len(ns_) >= 2:
        a0 = _active_scene_name()
        nxt = ns_[(ns_.index(a0) + 1) % len(ns_)] if a0 in ns_ else ns_[0]
        assert set_cue(step=1) == nxt and 'overlays' in _state['scene_cue_sc'], 'encoder: anda a partir da ativa'
        assert set_cue('') == '' and 'scene_cue' not in _state, 'limpar'
    globals()['_state'] = st_cue
    set_tempo_cfg({'quant': 'bar', 'beats': 99, 'colors': 'scriabin'}, p)
    ns = {}; exec(open(p, encoding='utf-8').read(), ns)
    assert (ns['SCENE_QUANT'], ns['TRANS_BEATS'], ns['KEY_COLORS']) == ('bar', 32, 'scriabin'), 'tempo: gravado no tuning.py'
    try:
        set_tempo_cfg({'quant': 'compasso'}, p); raise AssertionError('quant invalido devia falhar')
    except ValueError:
        pass
    assert set_bands_off(['Air', 'lixo', 'kick'], p) == ['kick', 'Air'], 'faixas desligadas: validas, ordem fixa'
    assert save_silencio({'amp': 0.01, 'bass': 0.002, 'bands': {'Air': 0.001}, 'fonte': 'mic'}, p)['bands'] == {'Air': 0.001} \
        and save_silencio({}, p) == {} and open(p, encoding='utf-8').read().count('SILENCIO = ') == 1, 'silencio: grava e limpa ({} e\' valido)'
    assert set_band_gate({'Air': {'th': 0.4, 'm': 'teto'}, 'amp': {'th': 0}}, p) == {'Air': {'th': 0.4, 'm': 'teto'}} \
        and open(p, encoding='utf-8').read().count('BAND_GATE = ') == 1, 'limiar por faixa: grava so\' o que nao e\' neutro'
    assert set_bands_off(['Sub-bass'], p) == ['Sub-bass'] and open(p, encoding='utf-8').read().count('BANDS_OFF = ') == 1, \
        'sem a linha: cria no fim; com ela: reescreve'
    # CAMERA pelo nome: o que as cenas pedem, onde a escolhida esta' agora, e trocar so' mexe naquela fonte
    real = plat.list_cams, plat.cam_name, plat.cam_modes
    plat.list_cams, plat.cam_name = (lambda: ['/dev/video0', '/dev/video2']), (lambda d: {'/dev/video0': 'Webcam interna', '/dev/video2': 'C922 Pro Stream'}.get(d, ''))
    plat.cam_modes = lambda d: [(1280, 720, 0.0), (1920, 1080, 0.0)] if d == '/dev/video2' else []
    guarda = globals()['_tuning'], globals()['_state']
    try:
        import types as _tc
        globals()['_tuning'] = _tc.SimpleNamespace(SCENES=[{'name': 'a', 'sources': [{'file': 'webcam:/dev/video0'}]}, {'name': 'b', 'sources': [{'file': 'webcam:/dev/video0'}, {'file': 'webcam:/dev/video4'}]}])
        globals()['_state'] = {}
        r = cameras()
        assert [(f['id'], f['nome'], f['acha'], f['cenas'], f['modo']) for f in r['fontes']] == [('/dev/video0', '', '/dev/video0', 2, None), ('/dev/video4', '', None, 1, None)], r
        assert set_camera('/dev/video0', 'C922 Pro Stream', p) == {'/dev/video0': 'C922 Pro Stream'}
        f = cameras()['fontes'][0]
        assert (f['acha'], f['modo']) == ('/dev/video2', [1280, 720, 0.0]), f
        set_camera('/dev/video0', 'Brio', p)
        assert cameras()['fontes'][0]['acha'] is None and set_camera('/dev/video0', '', p) == {}, 'a escolhida sumiu: nao abre outra no lugar'
    finally:
        plat.list_cams, plat.cam_name, plat.cam_modes = real
        globals()['_tuning'], globals()['_state'] = guarda
    # LUGAR: salvar retrata telao + som + camera + luzes; mudar; abrir volta; a casa e o perfil de ANTES abrem como lugar
    ler = lambda: (lambda n: (exec(open(p, encoding='utf-8').read(), n), n)[1])({})
    set_screens([{'name': 'esq', 'x': 0, 'y': 0, 'w': 2, 'h': 1, 'pw': 400, 'ph': 200}], True, p); set_pixel_map({'on': 1, 'w': 800, 'h': 600}, p)
    _write_var('CAM_NAME', {'/dev/video0': 'C922'}, 'x', p); set_lights({'on': 1, 'fixtures': [{'name': 'par', 'ch': 'rgb', 'uni': 0, 'addr': 1}]}, p)
    r = lugar('salvar', 'galpão', p)
    assert r == {'lugares': [{'nome': 'galpão', 'partes': ['telao', 'som', 'camera', 'luzes']}], 'atual': 'galpão'}, r
    set_screens([], True, p); set_pixel_map({'on': 0, 'w': 1920, 'h': 1080}, p); set_bands_off(['Air'], p); set_band_gate({'Air': {'th': 0.7, 'm': 'ativa'}}, p)
    _write_var('CAM_NAME', {}, 'x', p); set_lights({'on': 0, 'fixtures': []}, p)
    assert lugar('abrir', 'galpão', p)['avisos'] == []
    ns = ler()
    assert [t['name'] for t in ns['SCREENS']] == ['esq'] and ns['PIXEL_MAP'] == {'on': 1, 'w': 800, 'h': 600}, ('o telao nao voltou', ns['SCREENS'], ns['PIXEL_MAP'])
    assert ns['BANDS_OFF'] == ['Sub-bass'] and ns['BAND_GATE'] == {'Air': {'th': 0.4, 'm': 'teto'}}, ('o som nao voltou', ns['BANDS_OFF'], ns['BAND_GATE'])
    assert ns['CAM_NAME'] == {'/dev/video0': 'C922'} and len(ns['LIGHTS']['fixtures']) == 1 and ns['LUGAR'] == 'galpão', 'camera e luzes'
    _write_var('CASAS', {'praça': {'screens': [], 'pixel_map': {'on': 0, 'w': 640, 'h': 480}, 'grade': {}}}, 'x', p)
    _write_var('AUDIO_PERFIS', {'praça': {'gate': {}, 'off': ['kick'], 'ranges': [], 'knobs': {}}, 'mic': {'gate': {}, 'off': []}}, 'x', p)
    assert [(x['nome'], x['partes']) for x in lugar('listar', '', p)['lugares']] == [('galpão', ['telao', 'som', 'camera', 'luzes']), ('mic', ['som']), ('praça', ['telao', 'som'])], lugar('listar', '', p)
    lugar('abrir', 'mic', p)
    ns = ler()
    assert ns['BANDS_OFF'] == [] and ns['PIXEL_MAP']['w'] == 800 and ns['CAM_NAME'], 'um perfil de antes so\' mexe no som'
    lugar('abrir', 'praça', p)
    ns = ler()
    assert ns['BANDS_OFF'] == ['kick'] and ns['PIXEL_MAP']['w'] == 640 and len(ns['LIGHTS']['fixtures']) == 1, 'casa + perfil do mesmo nome = um lugar; as luzes ficam'
    assert [x['nome'] for x in lugar('apagar', 'praça', p)['lugares']] == ['galpão', 'mic'] and lugar('listar', '', p)['atual'] == '', 'apagar tira das listas de antes tambem'
    lugar('apagar', 'mic', p); lugar('apagar', 'galpão', p)
    try:
        lugar('abrir', 'nao existe', p); raise AssertionError('abrir lugar inexistente devia falhar')
    except ValueError:
        pass

    # --- channels: lista de tamanho livre, sem slot fixo ---
    open(p, 'w', encoding='utf-8').write('CHANNELS = [\n    {"name": "kick", "src": "", "output": ""},\n]\n')
    outc = set_channels([{'name': 'bumbo', 'src': 'alsa_input.foo.monitor', 'output': 'kick'}], p)
    txt = open(p, encoding='utf-8').read()
    assert outc == [{'name': 'bumbo', 'src': 'alsa_input.foo.monitor', 'output': 'kick'}], outc
    assert '"bumbo"' in txt and '"alsa_input.foo.monitor"' in txt and '"output": "kick"' in txt, txt
    assert txt.count('CHANNELS = [') == 1 and txt.rstrip().endswith(']'), txt
    outc2 = set_channels([], p)  # lista vazia -> volta a nao ter canal nenhum, sem erro
    assert outc2 == [] and 'CHANNELS = [\n]' in open(p, encoding='utf-8').read(), (outc2, open(p, encoding='utf-8').read())
    outc3 = set_channels([{'name': 'a', 'src': '', 'output': ''}], p)  # reescreve de novo, sem sobra
    assert len(outc3) == 1, outc3

    # --- shader select + potenciometros de efeito ---
    open(p, 'w', encoding='utf-8').write('SHADER = "image.frag"\nFX = {\n}\n')
    assert set_shader('image.frag', p) == 'image.frag' and 'SHADER = "image.frag"' in open(p, encoding='utf-8').read()
    try:
        set_shader('../tuning.py', p); assert False, 'aceitou path traversal / nome desconhecido'
    except KeyError:
        pass
    outf = set_fx({'grain': 0.5, 'wave': 2.0, 'vig': -1.0}, p)  # clamp 0..1
    assert outf == {'grain': 0.5, 'wave': 1.0, 'vig': 0.0}, outf
    txt = open(p, encoding='utf-8').read()
    assert '"grain": 0.5' in txt and txt.count('FX = {') == 1 and txt.rstrip().endswith('}'), txt
    assert set_fx({}, p) == {} and 'FX = {\n}' in open(p, encoding='utf-8').read()  # vazio -> bloco vazio, sem erro

    # --- new_shader: slug sanitizado, template, sem duplicar (dir temp) ---
    import shutil
    pd = tempfile.mkdtemp()
    assert new_shader('  My Cool FX!! ', p, pd) == 'presets/MyCoolFX.frag'
    assert '// fx: tint' in open(os.path.join(pd, 'MyCoolFX.frag'), encoding='utf-8').read()
    assert new_shader('../../etc/x', p, pd) == 'presets/etcx.frag'  # traversal -> so o basename
    try:
        new_shader('MyCoolFX', p, pd); assert False, 'aceitou nome duplicado'
    except ValueError:
        pass
    try:
        new_shader('  !! ', p, pd); assert False, 'aceitou slug vazio'
    except ValueError:
        pass

    # --- rename / delete (dir temp, sem tocar SHADER/keys reais) ---
    assert rename_shader('presets/MyCoolFX.frag', ' novo nome ', p, pd) == 'presets/novonome.frag'
    assert os.path.isfile(os.path.join(pd, 'novonome.frag')) and not os.path.isfile(os.path.join(pd, 'MyCoolFX.frag'))
    try:
        rename_shader('presets/novonome.frag', 'etcx', p, pd); assert False, 'renomeou por cima de outro'
    except ValueError:
        pass
    try:
        rename_shader('image.frag', 'x', p, pd); assert False, 'deixou renomear a base'
    except ValueError:
        pass
    delete_shader('presets/etcx.frag', p, pd)
    assert not os.path.isfile(os.path.join(pd, 'etcx.frag'))
    try:
        delete_shader('image.frag', p, pd); assert False, 'deixou apagar a base'
    except ValueError:
        pass
    shutil.rmtree(pd)

    # --- *_KEYS por set: {set: {alvo: tecla}}, dedup POR set, migra flat antigo ---
    import types as _t
    globals()['_tuning'] = _t.SimpleNamespace(SHADER_KEYS={})
    open(p, 'w', encoding='utf-8').write('SHADER_KEYS = {\n}\n')
    k = _write_keys('SHADER_KEYS', {'default': {'image.frag': 'J', 'a': 'j', 'b': 'k'},
                                    'show1': {'c': 'j'}}, p)
    assert k == {'default': {'image.frag': 'j', 'b': 'k'}, 'show1': {'c': 'j'}}, k  # 'a'='j' dup DENTRO do default; 'j' de novo ok em show1
    _tuning.SHADER_KEYS = k
    assert _read_keys_for('SHADER_KEYS', 'show1') == {'c': 'j'}
    # migracao: um dict flat antigo vira {"default": flat}
    _tuning.SHADER_KEYS = {'image.frag': '1', 'x': '2'}
    assert _read_keys('SHADER_KEYS') == {'default': {'image.frag': '1', 'x': '2'}}
    txt = open(p, encoding='utf-8').read()
    assert txt.count('SHADER_KEYS = {') == 1 and '"show1"' in txt and txt.rstrip().endswith('}'), txt
    globals()['_tuning'] = None

    # --- band tweaks: 3 listas de 8, clamp, lista ausente intocada, alinhamento+comentario ---
    open(p, 'w', encoding='utf-8').write(
        'BAND_SMOOTHING  = [0.95, 0.95, 0.95, 0.95, 0.95, 0.95, 0.95, 0.95]  # RELEASE por faixa\n'
        'BAND_ATTACK     = [0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4]\n'
        'BAND_PEAK_DECAY = [0.999, 0.999, 0.999, 0.999, 0.999, 0.999, 0.999, 0.999]\n')
    outt = set_band_tweaks({'BAND_SMOOTHING': [2.0] + [0.7] * 7, 'BAND_ATTACK': [0.5] * 8}, p)
    assert outt['BAND_SMOOTHING'][0] == 0.99 and outt['BAND_SMOOTHING'][1] == 0.7, outt   # clamp no teto
    txt = open(p, encoding='utf-8').read()
    assert 'BAND_SMOOTHING  = [0.99, 0.7,' in txt and '# RELEASE por faixa' in txt, txt   # alinhamento + comentario
    assert 'BAND_ATTACK     = [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]' in txt, txt
    assert 'BAND_PEAK_DECAY = [0.999,' in txt, 'lista ausente do dict foi mexida'
    try:
        set_band_tweaks({'BAND_ATTACK': [0.5] * 3}, p); assert False, 'aceitou != 8 valores'
    except ValueError:
        pass

    # --- "default" como PASTA real: _migrate_default_to_folder (idempotente) + wipe do default ---
    import types
    _SH0, _MD0 = _SHADERS, _MEDIA
    shd, mdd = tempfile.mkdtemp(), tempfile.mkdtemp()
    globals()['_SHADERS'], globals()['_MEDIA'] = shd, mdd
    os.makedirs(os.path.join(shd, 'presets'))
    open(os.path.join(shd, 'image.frag'), 'w', encoding='utf-8').write('void main(){}')
    open(os.path.join(shd, 'presets', 'Loose.frag'), 'w', encoding='utf-8').write('// fx: a\n')   # solto = era "default"
    open(os.path.join(mdd, 'pic.png'), 'wb').write(b'x')                        # solto = era "default"
    open(p, 'w', encoding='utf-8').write('SHADER = "presets/Loose.frag"\nSHADER_SET = "default"\n'
                       'SHADER_KEYS = {\n    "default": {\n        "presets/Loose.frag": "2"\n    }\n}\n'
                       'MEDIA = [\n    {"name": "pic", "file": "pic.png", "kind": "image", "fit": "fill"},\n]\n'
                       'MEDIA_SET = "default"\nMEDIA_KEYS = {\n}\n')
    _tuning = types.SimpleNamespace()
    def _sync():
        ns = {}
        exec(compile(open(p, encoding='utf-8').read(), p, 'exec'), ns)
        for a in ('SHADER', 'SHADER_SET', 'SHADER_KEYS', 'MEDIA', 'MEDIA_SET', 'MEDIA_KEYS'):
            if a in ns:
                setattr(_tuning, a, ns[a])
    _sync(); globals()['_tuning'] = _tuning

    _migrate_default_to_folder(p); _sync()
    assert os.path.isfile(os.path.join(shd, 'presets', 'default', 'Loose.frag')), 'shader solto nao migrou'
    assert not os.path.isfile(os.path.join(shd, 'presets', 'Loose.frag'))
    assert os.path.isfile(os.path.join(mdd, 'default', 'pic.png')), 'midia solta nao migrou'
    assert _tuning.SHADER == 'presets/default/Loose.frag', _tuning.SHADER
    assert _read_keys('SHADER_KEYS')['default'] == {'presets/default/Loose.frag': '2'}, _tuning.SHADER_KEYS
    assert _tuning.MEDIA[0]['file'] == 'default/pic.png', _tuning.MEDIA
    _migrate_default_to_folder(p)   # idempotente: 2a vez nao muda nada nem explode
    assert _tuning.SHADER == 'presets/default/Loose.frag'

    open(os.path.join(shd, 'presets', 'default', 'S.frag'), 'w', encoding='utf-8').write('// x\n')
    delete_shader_set('default', p); _sync()          # esvazia; a pasta fica, segue ativo
    assert os.path.isdir(os.path.join(shd, 'presets', 'default'))
    assert not glob.glob(os.path.join(shd, 'presets', 'default', '*.frag')), 'default nao esvaziou'
    assert _tuning.SHADER == 'image.frag' and _tuning.SHADER_SET == 'default', _tuning.SHADER

    globals()['_SHADERS'], globals()['_MEDIA'] = _SH0, _MD0
    shutil.rmtree(shd); shutil.rmtree(mdd); globals()['_tuning'] = None

    # --- galeria de midia com SETS: add / set_media (fit) / key / delete-nomeado / wipe-default ---
    _tuning = types.SimpleNamespace(MEDIA=[], MEDIA_KEYS={}, MEDIA_SET='default')
    def _sync():
        ns = {}
        exec(compile(open(p, encoding='utf-8').read(), p, 'exec'), ns)
        for a in ('MEDIA', 'MEDIA_KEYS', 'MEDIA_SET'):
            if a in ns:
                setattr(_tuning, a, ns[a])
    globals()['_tuning'] = _tuning
    md = tempfile.mkdtemp()   # faz as vezes de media/
    open(p, 'w', encoding='utf-8').write('MEDIA = [\n]\nMEDIA_SET = "default"\nMEDIA_KEYS = {\n}\n')
    e1 = add_media('Minha Foto.PNG', data=b'x', tuning_path=p, media_dir=md); _sync()
    assert e1 == {'name': 'MinhaFoto', 'file': 'default/MinhaFoto.png', 'kind': 'image', 'fit': 'fill',
                  'transition': '', 'set': 'default'}, e1
    assert os.path.isfile(os.path.join(md, 'default', 'MinhaFoto.png'))   # default agora e' pasta
    add_media('clip.mp4', data=b'y', tuning_path=p, media_dir=md); _sync()
    import io   # upload em stream: blocos, sem sobrar .part; stream curto = erro e nada gravado
    big = os.urandom(_MEDIA_CHUNK * 2 + 7)
    add_media('big.webm', stream=_Body(io.BytesIO(big), len(big)), length=len(big), tuning_path=p, media_dir=md); _sync()
    assert open(os.path.join(md, 'default', 'big.webm'), 'rb').read() == big
    try:
        add_media('cut.webm', stream=_Body(io.BytesIO(b'abc'), 10), length=10, tuning_path=p, media_dir=md)
        assert False, 'stream curto'
    except ValueError:
        pass
    assert not [f for f in os.listdir(os.path.join(md, 'default')) if f.startswith('cut')]
    delete_media('big', tuning_path=p, media_dir=md); _sync()
    assert len(_read_media('default', md)) == 2 and _read_media('Show1', md) == []
    try:
        add_media('x.txt', data=b'', tuning_path=p, media_dir=md); assert False, 'extensao ruim'
    except ValueError:
        pass
    # novo set = subpasta; ativa; adiciona nela -> arquivo em md/Show1/, nao mistura com default
    assert create_media_set('  Show 1 ', md) == 'Show1' and os.path.isdir(os.path.join(md, 'Show1'))
    assert _list_media_sets(md) == ['default', 'Show1']
    set_active_media_set('Show1', p, md); _sync()
    add_media('other.png', data=b'z', tuning_path=p, media_dir=md); _sync()
    assert os.path.isfile(os.path.join(md, 'Show1', 'other.png'))
    assert [m['name'] for m in _read_media('Show1', md)] == ['other']
    assert len(_read_media('default', md)) == 2, 'add vazou pro default'
    # set_media casa por 'file'; renomear (name novo, file antigo) move o arquivo tambem
    out = set_media([{'name': 'outro', 'file': 'Show1/other.png', 'fit': 'fit', 'transition': 'wipe.glsl'}], None, p, md); _sync()
    assert out[0] == {'name': 'outro', 'file': 'Show1/outro.png', 'kind': 'image', 'fit': 'fit',
                      'transition': 'wipe.glsl', 'set': 'Show1'}, out
    assert os.path.isfile(os.path.join(md, 'Show1', 'outro.png')) and len(_read_media('default', md)) == 2
    # rebate: so em video, liga/desliga, e o tuning.py gravado continua sendo Python valido
    add_media('clip.mov', data=b'v', tuning_path=p, media_dir=md); _sync()
    out = set_media([{'name': 'outro', 'file': 'Show1/outro.png', 'bounce': True},
                     {'name': 'clip', 'file': 'Show1/clip.mov', 'bounce': True}], None, p, md); _sync()
    assert 'bounce' not in out[0] and out[1]['bounce'], out
    ns = {}; exec(open(p, encoding='utf-8').read(), ns)
    assert [m.get('bounce') for m in ns['MEDIA'] if m['file'].startswith('Show1/')] == [None, 1], ns['MEDIA']
    assert _read_media('Show1', md)[1]['bounce'] is True
    set_media([{'name': 'outro', 'file': 'Show1/outro.png'}, {'name': 'clip', 'file': 'Show1/clip.mov'}], None, p, md); _sync()
    assert all('bounce' not in m for m in _read_media('Show1', md))
    # camadas: normaliza (clamp, sem duplicata), grava (acrescenta o bloco se o tuning.py e antigo),
    # segue o arquivo ao renomear e some ao apagar
    assert 'OVERLAYS' not in open(p, encoding='utf-8').read()
    set_overlays([{'file': 'Show1/outro.png', 'opacity': 2}, {'file': 'Show1/clip.mov', 'opacity': 0.3},
                  {'file': 'Show1/outro.png'}], save=True, tuning_path=p); _sync()
    ns = {}; exec(open(p, encoding='utf-8').read(), ns)
    assert ns['OVERLAYS'] == [{'file': 'Show1/outro.png', 'opacity': 1.0},
                              {'file': 'Show1/clip.mov', 'opacity': 0.3}], ns['OVERLAYS']
    set_overlays([{'file': 'Show1/clip.mov', 'opacity': 0.5}], tuning_path=p)   # so ao vivo
    assert _state['overlays'] == [{'file': 'Show1/clip.mov', 'opacity': 0.5}]
    assert 'Show1/outro.png' in open(p, encoding='utf-8').read(), 'ao vivo nao devia gravar'
    set_overlays(ns['OVERLAYS'], save=True, tuning_path=p); _sync()
    set_media([{'name': 'outro', 'file': 'Show1/outro.png'}, {'name': 'clip2', 'file': 'Show1/clip.mov'}], None, p, md); _sync()
    assert [o['file'] for o in _current_overlays()] == ['Show1/outro.png', 'Show1/clip2.mov'], _current_overlays()
    delete_media('clip2', None, p, md); _sync()
    assert [o['file'] for o in _current_overlays()] == ['Show1/outro.png']
    assert 'clip2' not in open(p, encoding='utf-8').read().split('OVERLAYS = [')[1]
    set_overlays([], save=True, tuning_path=p); _sync(); _state.pop('overlays', None)
    # camadas de SHADER: mesmo mecanismo, bloco proprio (SHADER_LAYERS); remap renomeia/tira
    set_shader_layers([{'file': 'presets/default/a.frag', 'opacity': 0.4},
                       {'file': '../x.frag'}, {'file': 'image.frag', 'opacity': -1}], save=True, tuning_path=p); _sync()
    ns = {}; exec(open(p, encoding='utf-8').read(), ns)
    assert ns['SHADER_LAYERS'] == [{'file': 'presets/default/a.frag', 'opacity': 0.4},
                                   {'file': 'image.frag', 'opacity': 0.0}], ns['SHADER_LAYERS']
    assert ns['OVERLAYS'] == [], 'camada de shader nao pode mexer nas de midia'
    set_shader_layers([{'file': 'image.frag', 'opacity': 0.5, 'blend': 'tela'},
                       {'file': 'presets/default/a.frag', 'blend': 'xyz'}], tuning_path=p)
    assert _state['shader_layers'] == [{'file': 'image.frag', 'opacity': 0.5, 'blend': 'tela'},
                                       {'file': 'presets/default/a.frag', 'opacity': 1.0}], _state['shader_layers']
    set_shader_layers(ns['SHADER_LAYERS'], tuning_path=p)
    _remap_shader_layers({'presets/default/a.frag': 'presets/default/b.frag', 'image.frag': None}, p); _sync()
    assert _current_shader_layers() == [{'file': 'presets/default/b.frag', 'opacity': 0.4}], _current_shader_layers()
    set_shader_layers([], save=True, tuning_path=p); _sync(); _state.pop('shader_layers', None)
    # tecla no set ativo (Show1)
    _tuning.MEDIA_SET = 'Show1'
    assert bind_media_key('outro', 'n', p, md) == {'Show1': {'outro': 'n'}}; _sync()
    # apaga o set Show1 -> arquivos vao pra md/default/, tecla some, MEDIA_SET volta pra default
    delete_media_set('Show1', p, md); _sync()
    assert _tuning.MEDIA_SET == 'default' and not os.path.isdir(os.path.join(md, 'Show1'))
    assert os.path.isfile(os.path.join(md, 'default', 'outro.png'))
    assert any(m['name'] == 'outro' and m['file'] == 'default/outro.png' for m in _read_media(None, md)), _tuning.MEDIA
    assert 'Show1' not in _read_keys('MEDIA_KEYS')
    # apaga o set default -> esvazia (arquivos + entradas de MEDIA); a pasta fica, segue ativo
    delete_media_set('default', p, md); _sync()
    assert os.path.isdir(os.path.join(md, 'default')) and not glob.glob(os.path.join(md, 'default', '*'))
    assert _tuning.MEDIA == [] and _tuning.MEDIA_SET == 'default', _tuning.MEDIA
    shutil.rmtree(md)
    globals()['_tuning'] = None

    # --- galeria de transicoes: list / new / rename / default / delete (dir temp) ---
    import types as _tt
    td = tempfile.mkdtemp()
    globals()['_tuning'] = _tt.SimpleNamespace(MEDIA=[
        {'name': 'v', 'file': 'default/v.mp4', 'kind': 'video', 'fit': 'fill', 'transition': 'fx.glsl'}])
    open(p, 'w', encoding='utf-8').write('TRANSITION_DEFAULT = "none"\nMEDIA = [\n]\n')
    assert new_transition(' My Fade!! ', td) == 'MyFade.glsl' and os.path.isfile(os.path.join(td, 'MyFade.glsl'))
    open(os.path.join(td, 'fx.glsl'), 'w', encoding='utf-8').write('// x\n')
    assert _list_transitions(td) == ['MyFade.glsl', 'fx.glsl'] and _transitions_payload(td)['src']['fx.glsl'] == '// x\n'
    assert set_transition_default('MyFade.glsl', p, td) == 'MyFade.glsl'
    assert 'TRANSITION_DEFAULT = "MyFade.glsl"' in open(p, encoding='utf-8').read()
    try:
        set_transition_default('nope.glsl', p, td); assert False, 'aceitou transicao inexistente'
    except ValueError:
        pass
    # renomear 'fx.glsl' -> ajusta o item de MEDIA que aponta pra ela
    rename_transition('fx.glsl', 'glow', p, td)
    assert _tuning.MEDIA[0]['transition'] == 'glow.glsl', _tuning.MEDIA
    # apagar a que e' o default -> volta pra 'none'
    delete_transition('MyFade.glsl', p, td)
    assert not os.path.isfile(os.path.join(td, 'MyFade.glsl'))
    assert str(_tuning.TRANSITION_DEFAULT) == 'none', _tuning.TRANSITION_DEFAULT
    shutil.rmtree(td)
    globals()['_tuning'] = None

    # --- SETS (cenas): migracao pastas->sets, auto-save, apply, teclas, transicao, remap ---
    import types as _ts
    root = tempfile.mkdtemp()
    _g0 = (_SHADERS, _MEDIA, _TRANS, _cfg.get('on_set_input'))
    globals().update(_SHADERS=os.path.join(root, 'shaders'), _MEDIA=os.path.join(root, 'media'),
                     _TRANS=os.path.join(root, 'transitions'))
    for d in ('shaders/presets/default', 'shaders/presets/show', 'media/default', 'media/prn', 'transitions'):
        os.makedirs(os.path.join(root, d))
    for rel, txt in (('shaders/image.frag', 'i'), ('shaders/presets/default/a.frag', 'A'),
                     ('shaders/presets/show/a.frag', 'B'), ('shaders/presets/show/b.frag', 'b'),
                     ('media/default/v.mp4', 'v'), ('media/prn/v.mp4', 'v'), ('media/prn/w.png', 'w'),
                     ('transitions/fade.glsl', 'f')):
        open(os.path.join(root, rel), 'w', encoding='utf-8').write(txt)
    p2 = tempfile.mktemp(suffix='.py')
    open(p2, 'w', encoding='utf-8').write('SHADER = "presets/show/b.frag"\nSHADER_SET = "show"\nMEDIA_SET = "prn"\n'
                        'TRANSITION_DEFAULT = "none"\nFX = {\n}\nMEDIA = [\n]\n')
    globals()['_tuning'] = _ts.SimpleNamespace(
        SHADER='presets/show/b.frag', SHADER_SET='show', MEDIA_SET='prn', TRANSITION_DEFAULT='none', FX={},
        MEDIA=[{'name': 'v', 'file': 'default/v.mp4', 'kind': 'video'},
               {'name': 'v2', 'file': 'prn/v.mp4', 'kind': 'video'},
               {'name': 'w', 'file': 'prn/w.png', 'kind': 'image'}],
        OVERLAYS=[{'file': 'prn/w.png', 'opacity': 0.5}],
        SHADER_LAYERS=[{'file': 'presets/show/a.frag', 'opacity': 0.3}])
    st = {'video': {'mode': 'media', 'name': 'w'}, 'video_id': 'media', 'fx': {'tint': 0.5}}
    globals()['_state'] = st
    calls = []
    _cfg['on_set_input'] = lambda k, i: calls.append(i)
    _tp0, _cfg['tuning_path'] = _cfg['tuning_path'], p2   # setters sem tuning_path -> temp
    _migrate_to_scenes(p2)
    assert sorted(os.listdir(_MEDIA)) == ['default'] and sorted(os.listdir(os.path.join(_MEDIA, 'default'))) == ['v.mp4', 'w.png']
    assert sorted(os.listdir(os.path.join(_SHADERS, 'presets'))) == ['default']
    assert sorted(os.listdir(os.path.join(_SHADERS, 'presets', 'default'))) == ['a-show.frag', 'a.frag', 'b.frag']
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns)
    assert [(m['name'], m['file']) for m in ns['MEDIA']] == [('v', 'default/v.mp4'), ('w', 'default/w.png')], ns['MEDIA']
    assert ns['SHADER'] == 'presets/default/b.frag' and ns['SHADER_SET'] == 'default' and ns['MEDIA_SET'] == 'default'
    assert ns['OVERLAYS'] == [{'file': 'default/w.png', 'opacity': 0.5}], ns['OVERLAYS']
    assert ns['SHADER_LAYERS'] == [{'file': 'presets/default/a-show.frag', 'opacity': 0.3}], ns['SHADER_LAYERS']
    assert [sc['name'] for sc in ns['SCENES']] == ['default', 'prn'] and ns['SCENE'] == 'prn', (ns['SCENES'], ns['SCENE'])
    # formato novo: a principal antiga (w) vira fonte marcada; a pilha antiga vai pra cada fonte
    prn = ns['SCENES'][1]
    assert prn['selected'] == 'default/w.png' and prn['sources'] == [{'file': 'default/w.png', 'opacity': 0.5}], prn
    stack = prn['bindings']['default/w.png']['shaders']
    assert stack == [{'file': 'presets/default/b.frag', 'opacity': 1.0},
                     {'file': 'presets/default/a-show.frag', 'opacity': 0.3}], stack
    assert prn['bindings']['default/w.png']['fx']['presets/default/b.frag'] == {'tint': 0.5}, prn['bindings']
    assert ns['OVERLAYS'] == prn['sources'] and ns['BINDINGS'] == prn['bindings'], 'o vivo devia ser o set ativo'
    _migrate_to_scenes(p2)                                  # idempotente: ja tem SCENES
    assert len(_tuning.SCENES) == 2
    # set no formato ANTIGO no tuning (sem 'sources') e' convertido na leitura
    legacy = _upgrade_scene({'name': 'L', 'video': 'webcam:/dev/video4', 'overlays': [],
                             'shader': 'image.frag', 'shader_layers': [], 'fx': {}})
    assert legacy['sources'] == [{'file': 'webcam:/dev/video4', 'opacity': 1.0}] and legacy['selected'] == 'webcam:/dev/video4'
    assert legacy['bindings'] == {'webcam:/dev/video4': {'shaders': [{'file': 'image.frag', 'opacity': 1.0}], 'fx': {}}}
    # auto-save so no ativo (prn): troca a pilha da fonte e a forca de um efeito
    bnd = _current_bindings()
    bnd['default/w.png']['fx']['presets/default/b.frag']['tint'] = 0.9
    bnd['webcam:/dev/video0'] = {'shaders': [{'file': 'presets/default/a.frag', 'opacity': 0.7, 'blend': 'tela'}], 'fx': {}}
    set_bindings(bnd, save=True, tuning_path=p2)
    save_active_scene(p2)
    assert _find_scene('prn')['bindings']['default/w.png']['fx']['presets/default/b.frag'] == {'tint': 0.9}
    assert 'webcam:/dev/video0' in _find_scene('prn')['bindings'], 'relacao de fonte desmarcada devia ser lembrada'
    assert _find_scene('default')['bindings']['default/w.png']['fx']['presets/default/b.frag'] == {'tint': 0.5}
    # calibracao da saida: so' knob fora do padrao vai pro bloco; save=False nao grava
    open(os.path.join(_SHADERS, GRADE_FRAG), 'w', encoding='utf-8').write('// fx: gama=0.5, vermelho=0.5, x\n')
    assert output_grade_defaults() == {'gama': 0.5, 'vermelho': 0.5, 'x': 1.0}
    g = set_output_grade({'on': 1, 'test': 1, 'fx': {'gama': 0.7, 'vermelho': 0.5}}, tuning_path=p2)
    assert g == {'on': 1, 'test': 1, 'fx': {'gama': 0.7}}, g
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns); assert ns['OUTPUT_GRADE'] == g, ns['OUTPUT_GRADE']
    set_output_grade({'on': 0, 'fx': {'gama': 0.2}}, save=False, tuning_path=p2)
    assert _tuning.OUTPUT_GRADE['fx'] == {'gama': 0.2}
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns); assert ns['OUTPUT_GRADE'] == g
    set_output_grade({'on': 1, 'fx': {}}, tuning_path=p2)
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns); assert ns['OUTPUT_GRADE'] == {'on': 1, 'test': 0, 'fx': {}}
    assert set_output_fps(60, tuning_path=p2) == 60 and _tuning.OUTPUT_FPS == 60   # fps da saida (v2)
    set_output_fps(30, tuning_path=p2); assert open(p2, encoding='utf-8').read().count('OUTPUT_FPS = 30') == 1
    # telas do palco: normaliza, grava o bloco 1x, save=False so' patcha
    t = set_screens([{'name': 'coluna', 'x': 0, 'y': 1, 'w': 1, 'h': 4, 'pw': 256, 'ph': 1024},
                     {'x': 'ruim'}, {'x': 3, 'y': 1, 'w': 0, 'h': 4, 'pw': 0, 'ph': 1024}], tuning_path=p2)
    assert t == [{'name': 'coluna', 'x': 0.0, 'y': 1.0, 'w': 1.0, 'h': 4.0, 'pw': 256, 'ph': 1024},
                 {'name': 'tela 3', 'x': 3.0, 'y': 1.0, 'w': 0.05, 'h': 4.0, 'pw': 1, 'ph': 1024}] == _tuning.SCREENS, t
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns); assert ns['SCREENS'] == t
    set_screens(t[:1], save=False, tuning_path=p2); assert len(_tuning.SCREENS) == 1
    set_screens([], tuning_path=p2)
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns); assert ns['SCREENS'] == [] and open(p2, encoding='utf-8').read().count('SCREENS =') == 1
    t = set_screens([{'x': 0, 'y': 0, 'w': 1, 'h': 1, 'pw': 9, 'ph': 9, 'ox': 5, 'oy': -3},
                     {'x': 0, 'y': 0, 'w': 1, 'h': 1, 'pw': 9, 'ph': 9, 'ox': 5, 'oy': None}], save=False)
    assert (t[0]['ox'], t[0]['oy']) == (5, 0) and 'ox' not in t[1], t   # ox/oy: os 2 ou nenhum
    t = set_screens([{'x': 0, 'y': 0, 'w': 1, 'h': 1, 'pw': 9, 'ph': 9, 'ox': 0, 'oy': 0, 'orot': -90},
                     {'x': 0, 'y': 0, 'w': 1, 'h': 1, 'pw': 9, 'ph': 9, 'ox': 0, 'oy': 0, 'orot': 360},
                     {'x': 0, 'y': 0, 'w': 1, 'h': 1, 'pw': 9, 'ph': 9, 'orot': 90}], save=False)
    assert t[0]['orot'] == 270 and 'orot' not in t[1] and 'orot' not in t[2], t   # giro no raster: so' com bloco
    t = set_screens([{'x': 0, 'y': 0, 'w': 1, 'h': 1, 'pw': 9, 'ph': 9, 'rot': 270, 'poly': [[0, 0], [1, 0], [0.33333, 2]]},
                     {'x': 0, 'y': 0, 'w': 1, 'h': 1, 'pw': 9, 'ph': 9, 'rot': 0, 'poly': [[0, 0]]}], save=False)
    assert t[0]['rot'] == -90.0 and t[0]['poly'] == [[0, 0], [1, 0], [0.3333, 1]], t   # forma livre
    assert 'rot' not in t[1] and 'poly' not in t[1], t
    assert set_pixel_map({'on': True, 'w': 3840, 'h': '2160'}, tuning_path=p2) == {'on': 1, 'w': 3840, 'h': 2160}
    set_pixel_map({'on': 0, 'w': 1920, 'h': 1080}, tuning_path=p2)
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns); assert ns['PIXEL_MAP'] == {'on': 0, 'w': 1920, 'h': 1080}
    assert open(p2, encoding='utf-8').read().count('PIXEL_MAP =') == 1 and _tuning.PIXEL_MAP['on'] == 0
    # detectar telao: liga a saida conectada-desligada a direita da principal; so' a principal = erro
    vo0, dash_data.VIRTUAL_OUTPUTS = dash_data.VIRTUAL_OUTPUTS, os.path.join(os.path.dirname(p2), 'sem-simulador.json')   # simulador aberto nao conta
    xr = {'q': 'HDMI-0 connected primary 1366x768+0+0 (x) 1mm x 1mm\n   1366x768 60.00*+\n'
                'HDMI-1 connected (x)\n   3840x2160 30.00 +\n'}
    xcalls, st0 = [], _state
    def fake(cmd, **kw):
        xcalls.append(cmd)
        if '--auto' in cmd:
            xr['q'] = xr['q'].replace('HDMI-1 connected (x)', 'HDMI-1 connected 3840x2160+1366+0 (x)')
        return subprocess.CompletedProcess(cmd, 0, xr['q'], '')
    globals()['_state'] = {'output': {'monitors': []}}
    r = detect_led_output(run=fake)
    assert r['monitor'] == {'name': 'HDMI-1', 'w': 3840, 'h': 2160, 'x': 1366, 'y': 0, 'virtual': False, 'label': ''}, r
    assert list_outputs(run=fake)['led']['name'] == 'HDMI-1'
    assert ['xrandr', '--output', 'HDMI-1', '--auto', '--right-of', 'HDMI-0'] in xcalls, xcalls
    assert [m['name'] for m in _state['output']['monitors']] == ['HDMI-0', 'HDMI-1']
    xr['q'] = 'HDMI-0 connected primary 1366x768+0+0 (x)\n   1366x768 60.00*+\n'
    try:
        detect_led_output(run=fake); assert False, 'achou telao com uma tela so'
    except LookupError:
        pass
    globals()['_state'] = st0
    dash_data.VIRTUAL_OUTPUTS = vo0
    # objeto no canvas: rect normalizado; canvas inteiro = sem campo
    r = _norm_overlays([{'file': 'a.png', 'rect': [0.1, 0.2, 0.5, 0.5]}, {'file': 'b.png', 'rect': [0, 0, 1, 1]},
                        {'file': 'c.png', 'rect': [9, 0, 0, 1]}, {'file': 'd.png', 'rect': 'x'}])
    assert [o.get('rect') for o in r] == [[0.1, 0.2, 0.5, 0.5], None, [2.0, 0.0, 0.02, 1.0], None], r
    try:
        set_output_fps(33, tuning_path=p2); raise AssertionError('33 fps devia falhar')
    except ValueError:
        pass
    g = set_output_grade({'on': 0, 'master': 0.25, 'fx': {}}, tuning_path=p2)   # master (v2)
    assert g == {'on': 0, 'test': 0, 'fx': {}, 'master': 0.25} and _current_output_grade() == g, g
    assert set_output_grade({'on': 1, 'master': 1, 'fx': {}}, tuning_path=p2) == {'on': 1, 'test': 0, 'fx': {}}
    assert open(p2, encoding='utf-8').read().count('OUTPUT_GRADE =') == 1
    # imagem da CENA: vai pro set ativo (campo grade), volta ao trocar de set, neutra = sem campo
    act = _active_scene_name()
    other = next(sc['name'] for sc in _read_scenes() if sc['name'] != act)
    g = set_scene_grade({'on': 1, 'fx': {'gama': 0.8, 'vermelho': 0.5}}, tuning_path=p2)
    assert g == {'on': 1, 'fx': {'gama': 0.8}} and _find_scene(act)['grade'] == g, _find_scene(act)
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns); assert ns['SCENE_GRADE'] == g
    apply_scene(other, tuning_path=p2)
    assert _current_scene_grade() == {'on': 1, 'fx': {}} and 'grade' not in _find_scene(other)
    apply_scene(act, tuning_path=p2)
    assert _current_scene_grade() == g, _current_scene_grade()
    # troca ADIADA (loop GL): o vivo muda na hora, o arquivo depois (thread); a ultima troca vence
    apply_scene(other, tuning_path=p2, defer=True)
    apply_scene(act, tuning_path=p2, defer=True)
    assert _active_scene_name() == act and _current_scene_grade() == g, 'defer: estado vivo ja trocado'
    _persist['thr'].join(5)
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns)
    assert ns['SCENE'] == act and ns['SCENE_GRADE'] == g, 'defer: a ultima troca e a que fica gravada'
    # A CENA QUE SAI FICA COMO FOI DEIXADA (2026-12-18): mexida ao vivo, ainda sem gravar, e troca — ida e volta, e com a troca gravada
    ov0_, outra_ = _current_overlays(), json.dumps(_find_scene(other), sort_keys=True)
    set_overlays([dict(o, opacity=0.37) for o in ov0_])
    apply_scene(other, tuning_path=p2, defer=True)
    assert all(o['opacity'] == 0.37 for o in _find_scene(act)['sources']) and ov0_, 'a cena que saiu perdeu a mexida que ainda nao tinha gravado'
    apply_scene(act, tuning_path=p2, defer=True)   # (volta antes de o disco gravar)
    assert all(o['opacity'] == 0.37 for o in _current_overlays()), 'voltou sem a mexida'
    _persist['thr'].join(5)
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns)
    assert not _persist['sai'] and all(o['opacity'] == 0.37 for sc in ns['SCENES'] if sc['name'] == act for o in sc['sources']), 'a mexida nao foi pro disco'
    assert json.dumps(_find_scene(other), sort_keys=True) == outra_, 'a outra cena mudou sem ninguem mexer nela'
    set_overlays(ov0_, save=True, tuning_path=p2); save_active_scene(p2)
    # UMA CENA GRAVADA COM A MESA DE OUTRA (2026-12-18): o motor via uma gravacao NOSSA, relia o arquivo no meio da troca e a cena no ar
    # voltava ao nome velho com a mesa nova. Nosso = nao rele; de fora (a mao), mesmo com uma gravacao nossa por cima = rele
    tuning_e_meu(p2)
    def _rele():   # (o importlib.reload do motor)
        ns_ = {}; exec(open(p2, encoding='utf-8').read(), ns_)
        for k_ in ('SCENE', 'SCENES'):
            setattr(_tuning, k_, ns_[k_])
    antes_, ant_set = {n_: json.dumps(_find_scene(n_)['sources'], sort_keys=True) for n_ in (act, other)}, globals()['_grava_troca']
    set_overlays([dict(o, opacity=0.41) for o in ov0_], save=True, tuning_path=p2); save_active_scene(p2)
    antes_[act] = json.dumps(_find_scene(act)['sources'], sort_keys=True)
    portao_ = threading.Event()
    globals()['_grava_troca'] = lambda *a: (portao_.wait(5), ant_set(*a))
    apply_scene(other, tuning_path=p2, defer=True)
    assert not le_tuning(p2, _rele) and _active_scene_name() == other, 'releu a propria gravacao no meio da troca'
    portao_.set(); _persist['thr'].join(5); globals()['_grava_troca'] = ant_set
    save_active_scene(p2)
    assert {n_: json.dumps(_find_scene(n_)['sources'], sort_keys=True) for n_ in (act, other)} == antes_, 'uma cena ficou com a mesa da outra'
    open(p2, 'a', encoding='utf-8').write('DE_FORA = 1\n')
    _tx(p2, {'DE_FORA': ('2', 2)})
    assert le_tuning(p2, _rele) and not le_tuning(p2, _rele), 'edicao de fora tem que ser relida (uma vez)'
    velho_ = open(p2, encoding='utf-8').read(); _tx(p2, {'DE_FORA': ('3', 3)}); open(p2, 'w', encoding='utf-8').write(velho_)
    assert le_tuning(p2, _rele), 'voltar o arquivo pro texto de uma gravacao nossa anterior (backup) tambem e\' de fora'
    apply_scene(act, tuning_path=p2)
    # FECHAR NO MEIO DO GESTO (2026-12-18): o que so' estava ao vivo vai pro disco; sem nada pendente nao grava. Disco recusando = continua pendente
    _tp1, _cfg['tuning_path'], _srv1, _cfg['srv'] = _cfg['tuning_path'], p2, _cfg.get('srv'), 1
    grava_ao_fechar(); m_ = os.stat(p2).st_mtime_ns
    assert not _vivo and not grava_ao_fechar() and os.stat(p2).st_mtime_ns == m_, f'sem nada pendente gravou: {_vivo}'
    set_overlays([dict(o, opacity=0.29) for o in ov0_]); set_output_grade({'on': 1, 'master': 0.6}, save=False); set_macros([0, .3, 0, 0])
    w_ = globals()['_write_atomic']
    def _cheio(*a): raise OSError(28, 'disco cheio')
    globals()['_write_atomic'] = _cheio
    try:
        _grava_mesa(); assert False, 'o disco cheio tinha que aparecer'
    except OSError:
        pass
    globals()['_write_atomic'] = w_
    assert {'OVERLAYS', 'BINDINGS', 'OUTPUT_GRADE', 'MACROS'} <= _vivo, _vivo
    assert grava_ao_fechar() and not _vivo
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns)
    assert all(o['opacity'] == 0.29 for o in ns['OVERLAYS']) and ns['OUTPUT_GRADE']['master'] == 0.6 and ns['MACROS'][1] == 0.3
    assert all(o['opacity'] == 0.29 for sc in ns['SCENES'] if sc['name'] == act for o in sc['sources']), 'fechou e a cena ficou com o valor velho'
    _cfg['srv'] = None; set_overlays([dict(o, opacity=0.5) for o in ov0_]); grava_ao_fechar()
    assert all(o['opacity'] == 0.29 for o in _tuning.OVERLAYS), 'um 2o app sem painel passou a mesa dele por cima'
    _cfg.update(tuning_path=_tp1, srv=_srv1); set_macros([0, 0, 0, 0], save=True, tuning_path=p2)
    set_overlays(ov0_, save=True, tuning_path=p2); save_active_scene(p2)
    g2 = set_output_grade({'on': 1, 'fxamt': 0.4, 'fx': {}}, tuning_path=p2)
    assert g2['fxamt'] == 0.4 and 'fxamt' not in set_output_grade({'on': 1, 'fxamt': 1, 'fx': {}}, tuning_path=p2)
    set_scene_grade({'on': 1, 'fx': {}}, tuning_path=p2)
    assert 'grade' not in _find_scene(act) and open(p2, encoding='utf-8').read().count('SCENE_GRADE =') == 1
    # preencher/encaixar de camera/tela: bloco SOURCE_FIT so com os 'fit'; a capturada respawna
    st['video_id'] = 'webcam:/dev/video0'
    assert set_source_fit('webcam:/dev/video0', 'fit', p2) == 'fit' and calls[-1] == 'webcam:/dev/video0'
    set_source_fit('screen:HDMI-1', 'fit', p2)
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns)
    assert ns['SOURCE_FIT'] == {'screen:HDMI-1': 'fit', 'webcam:/dev/video0': 'fit'}, ns['SOURCE_FIT']
    set_source_fit('screen:HDMI-1', 'fill', p2)
    assert _tuning.SOURCE_FIT == {'webcam:/dev/video0': 'fit'}
    try:
        set_source_fit('default/w.png', 'fit', p2); assert False, 'midia nao usa SOURCE_FIT'
    except ValueError:
        pass
    # selecionar: so a lista/captura (on_set_input), nao a saida
    select_source('webcam:/dev/video0')
    assert calls[-1] == 'webcam:/dev/video0' and _current_overlays() == prn['sources']
    try:
        select_source('default/nao-existe.png'); assert False, 'selecionou fonte inexistente'
    except ValueError:
        pass
    save_active_scene(p2)
    assert _find_scene('prn')['selected'] == 'webcam:/dev/video0'
    # (12-18) cena antiga com a lista de disponiveis ('pool'): a lista nao chega no motor (nem no ar, nem fora dele) e sai ao gravar
    _scs = _read_scenes(); _find_scene('prn', _scs)['pool'] = {'sources': [], 'shaders': ['presets/default/a-show.frag']}
    _write_scenes(_scs, tuning_path=p2)
    assert 'pool' not in _cena_fora_do_ar('prn') and 'pool' in _find_scene('prn')
    assert 'pool' not in _cena_de_fora(_find_scene('prn')), 'cena de arquivo trouxe a lista de disponiveis'
    save_active_scene(p2)
    assert 'pool' not in _find_scene('prn'), 'a lista de disponiveis ficou na cena'
    # criar = copia do vivo e vira ativo; tecla unica
    create_scene('B', p2)
    assert _active_scene_name() == 'B' and _find_scene('B')['bindings'] == _find_scene('prn')['bindings']
    set_scene_key('B', 'x', p2); set_scene_key('prn', 'X', p2)
    assert _find_scene('B')['key'] == '' and _find_scene('prn')['key'] == 'x'
    set_scene_transition('prn', 'fade.glsl', p2)
    assert scene_transition_name('prn') == 'fade.glsl' and scene_transition_name('B') == 'none'
    try:
        set_scene_transition('prn', 'nope.glsl', p2); assert False, 'aceitou transicao inexistente'
    except ValueError:
        pass
    # aplicar: fontes marcadas + ligacoes + selecao; o apply NAO auto-salva no caminho
    apply_scene('default', p2)
    assert 'pool' not in _state
    assert calls[-1] == 'media:w' and _active_scene_name() == 'default', calls
    assert _current_bindings() == _find_scene('default')['bindings'] and _current_overlays() == _find_scene('default')['sources']
    assert _find_scene('B')['selected'] == 'webcam:/dev/video0', 'apply nao devia gravar em outro set'
    # Biblioteca renomeia/apaga -> sets E ligacoes vivas seguem
    _remap_scenes(files={'default/w.png': 'default/w2.png'}, tuning_path=p2)
    sc = _find_scene('prn')
    assert sc['sources'][0]['file'] == 'default/w2.png' and 'default/w2.png' in sc['bindings'], sc
    assert 'default/w2.png' in _current_bindings()
    _remap_scenes(shaders={'presets/default/b.frag': None}, tuning_path=p2)
    assert [o['file'] for o in _find_scene('prn')['bindings']['default/w2.png']['shaders']] == ['presets/default/a-show.frag']
    assert 'presets/default/b.frag' not in _find_scene('prn')['bindings']['default/w2.png']['fx']
    rename_transition('fade.glsl', 'glow', p2, _TRANS)
    assert _find_scene('prn')['transition'] == 'glow.glsl'
    # SO' CENAS (2026-12-05): UMA lista na ordem do SCENES; ◀ ▶ / PROXIMA / GO andam nela; arrastar = /scene-move
    assert sorted(_scene_order()) == ['B', 'default', 'prn'], _scene_order()
    st_s = globals()['_state']; globals()['_state'] = {}
    move_scene('B', 0, p2); move_scene('default', 99, p2)
    assert _scene_order() == ['B', 'prn', 'default'], ('arrastar = a ordem', _scene_order())
    try:
        move_scene('nao existe', 0, p2); assert False, 'mover cena que nao existe'
    except ValueError:
        pass
    assert _active_scene_name() == 'default'
    assert set_cue(step=1) == 'B' and set_cue(step=1) == 'prn', 'o encoder anda na ordem da lista (parte da no ar, da a volta)'
    assert set_cue(step=1) == '' and not _state.get('scene_cue') and set_cue(step=-1) == 'prn', 'voltar pra NO AR (default) = sem PROXIMA'
    _nv = _norm_overlays([{'file': 'a.mp4', 'ini': 9, 'rev': True, 'vel': 2}, {'file': 'b.mp4', 'ini': 0}, {'file': 'c.mp4', 'ini': 'x', 'rev': 0}])
    assert [o.get('fundo') for o in _norm_overlays([{'file': 'a.png', 'fundo': 'claro'}, {'file': 'b.png', 'fundo': 'escuro'},
                                                    {'file': 'c.png', 'fundo': 'roxo'}, {'file': 'd.png'}])] == ['claro', 'escuro', None, None]
    _np = _norm_overlays([{'file': 'a.mp4', 'pausa': True, 'acao': {'tocar': 'kick'}}])[0]
    assert _np.get('pausa') == 1 and _np.get('acao') == {'tocar': 'kick'}, ('pausa e o evento no ▶ (tocar) do video', _np)
    assert _nv[0]['ini'] == 1.0 and _nv[0]['rev'] == 1 and 'vel' not in _nv[0] and all('ini' not in o and 'rev' not in o for o in _nv[1:]), \
        ('marca do video: teto 1, 0 some; inverter = 1; a velocidade saiu', _nv)
    _vs = globals()['_state']; globals()['_state'] = {}
    _r_vid(b'{"file": "a.mp4"}', '/vid', None); _r_vid(b'{"file": "a.mp4"}', '/vid', None)
    assert _state['vgo'] == {'a.mp4': 2}, ('/vid = um disparo a mais', _state)
    _r_vid(b'{"file": "a.mp4", "t": 0.25}', '/vid', None); _r_vid(b'{"file": "a.mp4", "t": 0.5}', '/vid', None)
    assert _state['vseek'] == {'a.mp4': [2, 0.5]} and _state['vgo'] == {'a.mp4': 2}, ('/vid {t} = o LUGAR (nao o ▶)', _state)
    try:
        _r_vid(b'{"file": "a.mp4", "t": 1.5}', '/vid', None); assert False, '/vid: t fora de 0..1'
    except ValueError:
        pass
    try:
        _r_vid(b'{"file": "../x"}', '/vid', None); assert False, '/vid: caminho de fora'
    except ValueError:
        pass
    globals()['_state'] = _vs
    set_cue('B'); _state.pop('go_t', None)
    assert take_cue() == 'B' and not _state.get('scene_cue'), 'GO: fica SEM proxima (12-06: so o BANK / um clique marca)'
    set_cue('prn')
    assert take_cue() == '' and _state.get('scene_cue') == 'prn', 'GO duplo (< GO_GUARD_S) nao pula cena'
    _state['go_t'] = -1e9
    assert take_cue() == 'prn' and not _state.get('scene_cue'), 'GO de novo: a marcada vai'
    _state['go_t'] = -1e9
    set_cue('default'); assert take_cue() == 'default'
    _state.pop('go_t', None); set_cue('')
    # PRE (12-21): editar a PROXIMA nao toca na mesa no ar; duas abas mesclam; grade, botao e imagem vao pra ela; o GO leva editada
    foto_ar = lambda: json.dumps([_state['overlays'], _state['bindings'], getattr(_tuning, 'SCENE_GRADE', None), _state.get('btn'), _state.get('selected')], sort_keys=True)
    salvo_ = lambda n: next(x for x in _tuning.SCENES if x['name'] == n)
    ord_ = _scene_order(); seg_ = ord_[(ord_.index(_active_scene_name()) + 1) % len(ord_)]
    assert _active_scene_name() == 'default' and _r_pre(b'{"on": 1}', '/pre', None)['cue'] == seg_, ('PRE sem PROXIMA: marca a seguinte da lista', ord_, _active_scene_name())
    set_cue('B'); ar_ = foto_ar()
    with _GRID_LOCK:
        f0_ = _fora_sync('B')
    b0_, v_ = rev_now(), {'file': 'default/pre.mp4', 'opacity': 0.5, 'id': 'zpre'}
    try:
        _req.pre, _req.client = 'B', 'A'
        assert _mesa_post({'overlays': (f0_['sources'] + [v_], b0_)}, False)[0] == 200
        assert foto_ar() == ar_, 'PRE: a mesa no ar mudou'
        assert any(o.get('id') == 'zpre' for o in _state['scene_cue_sc']['overlays']), 'a previa ve na hora'
        assert not any(o.get('id') == 'zpre' for o in salvo_('B')['sources']) and any(o.get('id') == 'zpre' for o in _find_scene('B')['sources']), 'so ao vivo: na foto, ainda nao no disco'
        _req.client = 'C'   # a outra aba, da mesma base: mexeu na imagem dos shaders, nao apaga a fonte da A
        code_, out_, mg_ = _mesa_post({'overlays': (f0_['sources'], b0_), 'bindings': (dict(f0_['bindings'], **{'default/pre.mp4': {'shaders': [], 'fx': {}}}), b0_)}, True)
        assert code_ == 200 and 'overlays' in mg_ and any(o.get('id') == 'zpre' for o in out_['overlays']), ('PRE: duas abas mesclam', mg_)
        assert any(o.get('id') == 'zpre' for o in salvo_('B')['sources']) and 'B' not in _persist['sai'], 'save grava a cena e solta a foto'
        grid_request({'op': 'box_off', 'key': 'default/pre.mp4', 'off': 1}); set_scene_grade({'fx': {'sat': 0.9}}); select_source('default/pre.mp4')
        save_active_scene(); _r_btn(b'{"id": "bx", "on": 1}', '/btn', None)
        assert next(o for o in salvo_('B')['sources'] if o.get('id') == 'zpre')['off'] == 1 and salvo_('B')['grade']['fx'] and salvo_('B')['selected'] == 'default/pre.mp4', salvo_('B')
        assert _state['pre_lv']['btn'] == {'bx': 1} and foto_ar() == ar_, 'PRE: /grid, imagem da cena, selecao e botao: nada no ar'
        assert salvo_('default') == _find_scene('default'), 'a cena no ar nao foi regravada com a outra mesa'
    finally:
        _req.pre = _req.client = ''
    _state.pop('go_t', None); assert take_cue() == 'B' and _active_scene_name() == 'B'
    assert any(o.get('id') == 'zpre' and o.get('off') for o in _state['overlays']) and _current_scene_grade()['fx'], 'o GO leva editada'
    try:
        _req.pre, _req.client = 'B', 'A'
        assert _mesa_post({'overlays': (f0_['sources'], b0_)}, True)[0] == 409 and any(o.get('id') == 'zpre' for o in _state['overlays']), 'pedido do PRE que chega com a cena ja no ar: 409'
    finally:
        _req.pre = _req.client = ''
    apply_scene('default'); set_cue('')
    rename_scene('prn', 'Show 1', p2)
    assert _find_scene('Show 1')['key'] == 'x'
    assert _scene_order() == ['B', 'Show 1', 'default'], 'renomear fica no mesmo lugar'
    # tuning.py com BANCOS (antes de 2026-12-05): as cenas ficam na ordem dos bancos e SHOW_SETS esvazia
    _ss = [{'name': 's1', 'scenes': ['default']}, {'name': 's2', 'scenes': ['Show 1', 'default', 'sumiu']}]
    _tx(p2, {'SHOW_SETS': (json.dumps(_ss), _ss)}, add={'SHOW_SETS': ''})
    assert _migrate_banks(p2) and _scene_order() == ['default', 'Show 1', 'B'], ('bancos -> ordem', _scene_order())
    assert not _migrate_banks(p2), 'migrar de novo nao faz nada'
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns)
    assert ns['SHOW_SETS'] == [] and [sc['name'] for sc in ns['SCENES']] == ['default', 'Show 1', 'B'], ns.get('SHOW_SETS')
    globals()['_state'] = st_s
    # ARQUIVO DE CENAS: salvar -> mexer -> abrir somando / trocando, com a copia antes e nada sobrescrito
    _g = globals(); _c0, _g['_CENAS'] = _CENAS, tempfile.mkdtemp()
    _tp_, _cfg['tuning_path'] = _cfg['tuning_path'], p2
    _s1 = salva_cenas('Meu show: 1', True, {'map': {'note/1/4': 'scene:B'}, 'scenes': {'B': {'cc/1/2': 'bar:x:y'}}})
    assert _s1['arq'] == 'Meu show 1.prisma' and _s1['cenas'] == 3, _s1
    _antes = json.dumps(_read_scenes(), sort_keys=True)   # (salvar poe a mesa viva na cena no ar antes)
    try:
        salva_cenas('Meu show 1'); assert False, 'salvou por cima sem perguntar'
    except ValueError as e:
        assert 'já existe' in str(e)
    _a1 = abre_cenas(_s1['arq'], 'somar', {}, p2)
    assert _scene_order() == ['default', 'Show 1', 'B', 'default 2', 'Show 1 2', 'B 2'] and _a1['vira']['B'] == 'B 2', (_scene_order(), _a1)
    assert _find_scene('Show 1 2')['bindings'] == _find_scene('Show 1')['bindings'] and _find_scene('Show 1 2')['key'] == '' != _find_scene('Show 1')['key']
    assert _a1['midi'] == {'map': {'note/1/4': 'scene:B 2'}, 'scenes': {'B 2': {'cc/1/2': 'bar:x:y'}}} and _a1['novos'] == 0, _a1
    assert _active_scene_name() == 'default', 'somar nao mexe no que esta no ar'
    _a2 = abre_cenas(_s1['arq'], 'trocar', {}, p2)
    assert _scene_order() == ['default', 'Show 1', 'B'] and _active_scene_name() == _a2['ativa'] == 'default', (_scene_order(), _a2)
    _dep = _read_scenes()
    assert [(x['name'], x['bindings'], [o.get('file') or o.get('id') for o in x['sources']]) for x in _dep] == \
        [(x['name'], x['bindings'], [o.get('file') or o.get('id') for o in x['sources']]) for x in json.loads(_antes)], 'trocar pelo arquivo = as cenas como foram salvas'
    _l = arquivos_de_cenas()
    assert len(_l['copias']) == 2 and len(_l['copias'][0]['cenas']) == 6 and _l['lista'][0]['cenas'] == ['default', 'Show 1', 'B'], _l
    assert len([f for f in os.listdir(os.path.join(_CENAS, 'copias')) if f.endswith('.tuning.py')]) == 2, 'a copia leva o tuning.py tambem'
    abre_cenas(_l['copias'][0]['arq'], 'trocar', {}, p2)   # a copia automatica abre como qualquer arquivo
    assert len(_scene_order()) == 6
    for x in ('default 2', 'Show 1 2', 'B 2'):
        delete_scene(x, p2)
    for _r in ('../tuning.prisma', '/etc/passwd', 'copias/../../x.prisma', 'nao tem.prisma', 'x.py'):
        try:
            abre_cenas(_r, 'trocar', {}, p2); assert False, 'abriu ' + _r
        except ValueError:
            pass
    _b = open(os.path.join(_CENAS, _s1['arq']), 'rb').read()
    assert recebe_cenas('C:\\\\x\\\\Meu show 1.prisma', __import__('io').BytesIO(_b), len(_b))['nome'] == 'Meu show 1 2', 'receber com nome repetido'
    try:
        recebe_cenas('foto.prisma', __import__('io').BytesIO(b'nada'), 4); assert False, 'recebeu o que nao e arquivo de cenas'
    except ValueError:
        pass
    assert not [f for f in os.listdir(_CENAS) if f.endswith('.part')] and not _arq_job['lock'].locked()
    shutil.rmtree(_CENAS); _cfg['tuning_path'] = _tp_; _g['_CENAS'] = _c0
    delete_scene('B', p2); delete_scene('Show 1', p2)
    assert _scene_order() == ['default']
    try:
        delete_scene('default', p2); assert False, 'apagou o ultimo set'
    except ValueError:
        pass
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns)               # o tuning.py continua Python valido
    assert [sc['name'] for sc in ns['SCENES']] == ['default'] and ns['SCENE'] == 'default'
    # GRAFO: SAIDA com nome acentuado grava (o json vira \u00ed: nao pode ser lido como escape de regex) e a GRADE liga/desliga
    # UMA camada (layer_off: o que a acao por evento e a tecla 1-9 mandam)
    _o0 = _state.get('overlays')
    set_overlays([{'file': 'default/w.png', 'id': 'c1'}, {'kind': 'out', 'id': 'o1', 'nome': 'saída 1', 'layers': [{'from': '@c1'}, {'from': '@c1', 'blend': 'soma'}]}],
                 save=True, tuning_path=p2)
    ns = {}; exec(open(p2, encoding='utf-8').read(), ns)
    assert ns['OVERLAYS'][1]['nome'] == 'saída 1' and len(ns['OVERLAYS'][1]['layers']) == 2, ns['OVERLAYS']
    _cfg0 = _cfg.get('tuning_path'); _cfg['tuning_path'] = p2   # a GRADE grava (com atraso, F2) no tuning do CFG: no teste, o temporario
    grid_apply({'op': 'layer_off', 'node': '+o1', 'from': '@c1', 'off': 1})
    assert [L.get('off') for L in _current_overlays()[1]['layers']] == [1, 1], _current_overlays()
    grid_apply({'op': 'layer_off', 'node': '+o1', 'from': '@c1', 'off': 0})
    assert [L.get('off') for L in _current_overlays()[1]['layers']] == [None, None]
    grid_flush(); _m0 = os.path.getmtime(p2); time.sleep(0.02)
    grid_apply({'op': 'layer_off', 'node': '+o1', 'from': '@c1', 'off': 1})   # F2: a grade muda o estado vivo, o disco ESPERA
    assert os.path.getmtime(p2) == _m0, 'a grade gravou o tuning.py na hora (devia esperar GRID_SAVE_S)'
    assert grid_flush() and os.path.getmtime(p2) > _m0, 'o grid_flush nao gravou o que estava pendente'
    _ns = {}; exec(open(p2, encoding='utf-8').read(), _ns)
    assert [L.get('off') for L in _ns['OVERLAYS'][1]['layers']] == [1, 1], _ns['OVERLAYS']
    assert not grid_flush(), 'sem nada pendente o flush nao grava'
    grid_apply({'op': 'layer_off', 'node': '+o1', 'from': '@c1', 'off': 0})
    # UMA FONTE = UM ARQUIVO (2026-12-16): a bandeja de uma cena antiga e' largada (fica o que toca); src_set troca o arquivo
    set_overlays([{'file': 'default/a.mp4', 'id': 's1', 'tray': ['default/a.mp4', 'default/b.mp4'], 'acao': {'proximo': 'kick'}}], save=True, tuning_path=p2)
    assert _current_overlays()[0]['file'] == 'default/a.mp4' and not {'tray', 'acao'} & set(_current_overlays()[0]), _current_overlays()
    grid_apply({'op': 'src_set', 'key': 'default/a.mp4', 'file': 'default/b.mp4'})
    assert _current_overlays()[0]['file'] == 'default/b.mp4'
    grid_apply({'op': 'src_set', 'id': 's1', 'key': 'velha', 'file': 'default/c.png'})   # chave velha: acha pelo id
    assert _current_overlays()[0]['file'] == 'default/c.png'
    # LISTA DA FONTE (12-20): a tecla ▶▶ / o evento 'proxima' = o proximo da lista (da' a volta; fora dela = o 1o); limpa e gravada na fonte
    set_overlays([{'file': 'default/c.png', 'id': 's1', 'lista': ['default/a.mp4', '/default/b.mp4', 'default/a.mp4', '../x.png', 'webcam:/dev/video0'],
                   'acao': {'proxima': 'kick'}}], save=True, tuning_path=p2)
    assert _current_overlays()[0]['lista'] == ['default/a.mp4', 'default/b.mp4'] and _current_overlays()[0]['acao'] == {'proxima': 'kick'}, _current_overlays()
    vistos_ = []
    for _ in range(3):
        grid_apply({'op': 'src_next', 'id': 's1', 'key': 'velha'})
        vistos_.append(_current_overlays()[0]['file'])
    assert vistos_ == ['default/a.mp4', 'default/b.mp4', 'default/a.mp4'], ('a proxima da lista, dando a volta', vistos_)
    assert lista_proxima({'file': 'x', 'lista': ['x']}) is None and lista_proxima({'file': 'x'}) is None, 'lista de 1 (o de agora) ou vazia = nada'
    assert grid_flush() or True
    _ns = {}; exec(open(p2, encoding='utf-8').read(), _ns)
    assert _ns['OVERLAYS'][0]['lista'] == ['default/a.mp4', 'default/b.mp4'] and _ns['OVERLAYS'][0]['file'] == 'default/a.mp4', ('a lista e o de agora no disco', _ns['OVERLAYS'])
    # FRONTEIRA DO QUADRO (fase 3, ARQUITETURA.md §6): o quadro desenha uma FOTOGRAFIA da mesa (o render_mix recebe overlays e bindings
    # UMA vez por quadro). Toda mudanca TROCA a lista por uma nova: nenhuma (grade, leitor, setters, mescla) mexe por DENTRO da que o
    # quadro esta' desenhando — senao ele ve a mesa mudar no meio. E, com o GL rodando, troca de cena e acao quantizada ESPERAM a fronteira.
    set_overlays([{'file': 'default/a.mp4', 'id': 's1'},
                  {'kind': 'out', 'id': 'o1', 'layers': [{'from': '@s1', 'mod': {'opacity': {'b': ['lfo'], 'id': 'm1', 'lo': 0, 'hi': 1}}}]}])
    set_bindings({'default/a.mp4': {'shaders': [{'file': 'x.frag', 'id': 'k1', 'mod': {'a': {'b': ['kick'], 'id': 'm2'}}}], 'fx': {'x.frag': {'a': 0.5}}}})
    foto_ = (_state['overlays'], _state['bindings'])
    copia_ = json.dumps(foto_, sort_keys=True)
    for g_ in ({'op': 'layer_off', 'node': '+o1', 'from': '@s1', 'off': 1}, {'op': 'box_off', 'key': 'default/a.mp4', 'off': 1},
               {'op': 'fx_off', 'key': 'default/a.mp4', 'j': 0, 'off': 1}, {'op': 'src_set', 'key': 'default/a.mp4', 'file': 'default/b.mp4'},
               {'op': 'layer_off', 'node': '+o1', 'from': '@s1', 'off': 0}):
        grid_apply(g_)
    set_bindings(dash_data.merge3(foto_[1], {'default/b.mp4': {'shaders': []}}, _current_bindings()))
    set_overlays([dict(o, opacity=0.3) for o in _current_overlays()])
    assert json.dumps(foto_, sort_keys=True) == copia_, 'uma mudanca mexeu POR DENTRO da fotografia que o quadro esta\' desenhando'
    _state['gl_running'] = True
    ov_, q0_ = json.dumps(_state['overlays']), getattr(_tuning, 'SCENE_QUANT', '')
    request_scene('default')
    assert json.dumps(_state['overlays']) == ov_ and _state.pop('scene_pending')['name'] == 'default', 'com o GL rodando a troca de cena espera o fim do quadro'
    _tuning.SCENE_QUANT = 'bar'
    grid_request({'op': 'box_off', 'key': 'default/b.mp4', 'off': 1})
    assert json.dumps(_state['overlays']) == ov_ and _state.pop('grid_q')[0]['unit'] == 'bar', 'acao quantizada da grade espera a fronteira (fila do native)'
    _tuning.SCENE_QUANT = q0_
    _state['gl_running'] = False
    grid_flush(); _cfg['tuning_path'] = _cfg0   # nada pendente pode sobrar pro tuning de verdade
    ac = _norm_overlays([{'file': 'x.frag', 'acao': {'alterna': 'kick', 'opcao:modo': 'compasso', 'tocar': 'frase', 'proximo': 'kick', 'opcao:a b': 'kick', 'x': 'kick'}}], dedupe=False)[0]
    assert ac['acao'] == {'alterna': 'kick', 'opcao:modo': 'compasso', 'tocar': 'frase'}, ac   # (fase 3) os verbos do evento-cabo
    assert _norm_overlays([{'file': 'x.frag', 'acao': {'alterna': 'cmp:v12', 'tocar': 'cmp:a b'}}], dedupe=False)[0]['acao'] == {'alterna': 'cmp:v12'}   # o comparador
    set_overlays(_o0 or [], save=True, tuning_path=p2)
    globals().update(_SHADERS=_g0[0], _MEDIA=_g0[1], _TRANS=_g0[2], _tuning=None, _state={})
    _cfg['on_set_input'] = _g0[3]
    _cfg['tuning_path'] = _tp0
    shutil.rmtree(root); os.remove(p2)

    os.remove(p)
    # (fase 3) O CAMINHO UNICO de gravacao (_tx): so' o VALOR muda (nome, comentario e formatacao do resto ficam), qualquer formatacao,
    # acento antes (o ast conta BYTES), recusa o que nao rele igual (sem gravar nada), nasce no fim so' com `add`, revisao sobe
    p = tempfile.mktemp(suffix='.py')
    open(p, 'w', encoding='utf-8').write('# ção: acento antes de tudo\nA = 1  # comentário fica\nB = {"x": [1,\n  2]\n    }\nC = "ç"; D = 2\n')
    _pl = plat
    class _PlatFalso:   # SEGURAR ACESA volta ao reabrir: a escolha vai pro arquivo (nada de mexer no protetor de tela de verdade aqui)
        segura_acesa = staticmethod(lambda: open(os.devnull))
        tela_apaga = staticmethod(lambda: {'s': 0, 'inibida': 0})
    _tp1, _cfg['tuning_path'], globals()['plat'] = _cfg['tuning_path'], p, _PlatFalso
    antes_ = open(p, encoding='utf-8').read()
    assert tela(1)['segura'] == 1 and 'TELA_ACESA = 1' in open(p, encoding='utf-8').read()
    _tuning = types.SimpleNamespace(TELA_ACESA=1)
    assert tela(0)['segura'] == 0 and 'TELA_ACESA = 0' in open(p, encoding='utf-8').read()
    _tuning, _cfg['tuning_path'], plat = None, _tp1, _pl
    open(p, 'w', encoding='utf-8').write(antes_)
    r0 = rev_now()
    _tx(p, {'A': ('7', 7), 'B': ('{"x": [3]}', {'x': [3]}), 'C': ('"ão"', 'ão')})
    got = open(p, encoding='utf-8').read()
    assert got == '# ção: acento antes de tudo\nA = 7  # comentário fica\nB = {"x": [3]}\nC = "ão"; D = 2\n', got
    assert rev_now() == r0 + 1, 'gravar = revisao nova'
    assert _spans_cache['spans'] == _assign_spans(got), 'as posicoes GUARDADAS (sem reler) != as do arquivo relido'
    _tx(p, {'B': ('[\n  1,\n  "ç"\n]', [1, 'ç']), 'A': ('12345', 12345)})   # 2a gravacao em cima das posicoes guardadas
    got = open(p, encoding='utf-8').read()
    assert got == '# ção: acento antes de tudo\nA = 12345  # comentário fica\nB = [\n  1,\n  "ç"\n]\nC = "ão"; D = 2\n', got
    assert _spans_cache['spans'] == _assign_spans(got), 'posicoes guardadas erradas depois da 2a gravacao'
    r0 = rev_now() - 1
    for bad_ in ({'A': ('null', None)}, {'A': ('true', 1)}, {'A': ('8', 9)}, {'A': ('[1,', [1])}):   # JSON que nao e' Python, valor errado, quebrado
        try:
            _tx(p, bad_)
            raise AssertionError(f'_tx devia recusar {bad_}')
        except (ValueError, SyntaxError):
            pass
    assert open(p, encoding='utf-8').read() == got and rev_now() == r0 + 1, 'recusado = NADA gravado e a revisao nao sobe'
    try:
        _tx(p, {'NOVO': ('1', 1)})
        raise AssertionError('nome que nao existe sem add devia dar KeyError')
    except KeyError:
        pass
    _tx1('NOVO', [1, 'é'], p, add='nasce no fim')
    assert open(p, encoding='utf-8').read().endswith('\n\n# nasce no fim\nNOVO = [1, "é"]\n')
    assert _spans_cache['spans'] == _assign_spans(open(p, encoding='utf-8').read()), 'posicoes guardadas erradas depois de nascer'
    open(p, 'a', encoding='utf-8').write('E = 1\n')   # mexeram POR FORA: o texto nao bate com o guardado -> rele tudo
    _tx1('E', 2, p)
    assert open(p, encoding='utf-8').read().endswith('E = 2\n')
    os.remove(p)
    # MESCLA com historico (fase 3): B mandou a mesa da revisao 1, A mexeu depois -> junta; so' B mexeu -> como veio; antes da
    # troca de cena ou mais velha que o historico -> 409 (None)
    _mesa['overlays'].clear()
    _mesa['barreira'] = 0   # (as trocas de cena de antes, neste self-check)
    r1_, r2_ = {'file': 'a.png', 'id': 'r1', 'opacity': 1.0}, {'file': 'b.png', 'id': 'r2', 'opacity': 1.0}
    _mesa['overlays'].extend([(1, '', json.dumps([r1_, r2_])), (2, 'A', json.dumps([dict(r1_, opacity=0.2), r2_]))])
    cur_ = [dict(r1_, opacity=0.2), r2_]
    got_, mg_ = mesa_merge('overlays', [r1_, dict(r2_, opacity=0.7)], 1, 'B', cur_)
    assert mg_ and got_ == [dict(r1_, opacity=0.2), dict(r2_, opacity=0.7)], got_
    assert mesa_merge('overlays', [r1_], 2, 'B', cur_) == ([r1_], False), 'nada de outro depois da base: como veio'
    assert mesa_merge('overlays', [r1_], 1, 'A', cur_) == ([r1_], False), 'so\' a propria aba mexeu depois da base: como veio'
    assert mesa_merge('overlays', [r1_], None, 'B', cur_) == ([r1_], False), 'sem base (script/teste): como veio'
    assert mesa_merge('overlays', [r1_], 0, 'B', cur_) == (None, False), 'base mais velha que o historico: 409'
    _mesa['barreira'] = 2
    assert mesa_merge('overlays', [r1_], 1, 'B', cur_) == (None, False), 'base de antes da troca de cena: 409'
    _mesa['barreira'] = 0
    # (fase 6) o historico PASSOU da base de B (arrastando sem parar, B nao adota o SSE): a foto que B guardou da base 1 ainda mescla
    _mesa['overlays'].popleft()
    _mesa['overlays'].append((3, 'A', json.dumps([dict(r1_, opacity=0.3), r2_])))
    cur_ = [dict(r1_, opacity=0.3), r2_]
    got_, mg_ = mesa_merge('overlays', [r1_, dict(r2_, opacity=0.9)], 1, 'B', cur_)
    assert mg_ and got_ == [dict(r1_, opacity=0.3), dict(r2_, opacity=0.9)], ('historico passou da base: a foto da aba mescla', got_)
    assert mesa_merge('overlays', [r1_], 1, 'C', cur_) == (None, False), 'sem a foto (outra aba): 409'
    _mesa['fotos'].clear()
    _mesa['overlays'].clear()
    # O QUE O PAINEL GUARDA: vale a mais nova de cada chave; chave torta = nada gravado; arquivo estragado = vazio (o painel manda de novo)
    _tp9, _cfg['tuning_path'] = _cfg['tuning_path'], os.path.join(tempfile.mkdtemp(), 'tuning.py')
    assert le_painel() == {} and grava_painel({'v2midiMap': {'v': {'cc/1/7': 'master'}, 't': 5}, 'v6skin': {'v': 'ção', 't': 5}}) == 2
    assert grava_painel({'v2midiMap': {'v': {}, 't': 4}}) == 0 and grava_painel({'v6skin': {'v': 'b', 't': 6}}) == 1
    assert le_painel() == {'v2midiMap': {'v': {'cc/1/7': 'master'}, 't': 5}, 'v6skin': {'v': 'b', 't': 6}}, le_painel()
    for r_ in ({'a b': {'v': 1, 't': 1}}, {'a': 1}, {'a': {'v': 1}}, {'a': {'v': 1, 't': True}}, []):
        try:
            grava_painel(r_); assert False, r_
        except ValueError:
            pass
    open(copias.painel_de(_cfg['tuning_path']), 'w').write('{"v2'); assert le_painel() == {} and grava_painel({'a': {'v': None, 't': 1}}) == 1
    _cfg['tuning_path'] = _tp9
    # ARQUITETURA (fase 3): o tuning.py so' e' gravado pelo _tx — _write_atomic e a trava do tuning em nenhum outro lugar
    me = open(os.path.abspath(__file__), encoding='utf-8').read()
    fns = {n.name: (n.lineno, n.end_lineno) for n in ast.parse(me).body if isinstance(n, ast.FunctionDef)}
    lines_ = me.split('\n')
    lines_ = lines_[:next(i for i, ln in enumerate(lines_) if ln.startswith("if __name__ == '__main__'"))]   # o codigo, nao este teste
    for tok, home in (('_write_atomic(', ('_write_atomic', '_tx', 'grava_painel')), ('with _knob_lock', ('_tx',))):
        for i, ln in enumerate(lines_, 1):
            if tok in ln and not ln.lstrip().startswith('#') and not any(fns[h][0] <= i <= fns[h][1] for h in home if h in fns):
                raise AssertionError(f'ARQUITETURA: {tok} fora do caminho unico (_tx), linha {i}: {ln.strip()}')
    # ARQUITETURA (fase 3), o DASH: todo POST passa pela camada de comandos (post/postForm: id da aba, base, revisao, mescla, 409);
    # fora dela so' o upload de midia (o corpo e' o arquivo) e o /quit (o app esta' fechando)
    for i, ln in enumerate(open(_HTML5, encoding='utf-8').read().split('\n'), 1):
        if "method: 'POST'" in ln and not re.match(r'\s*(const post = |const postForm = |return fetch\(url, \{ method)', ln) \
                and '/media-add' not in ln and '/cenas-enviar' not in ln and "'/quit'" not in ln:
            raise AssertionError(f'ARQUITETURA: POST fora da camada de comandos no dash5.html, linha {i}: {ln.strip()[:120]}')
    # CSS do dash5 (fase 6): um corte que leva so' a 1a linha de uma regra deixa a 2a solta ('...; }' no nivel de cima) e o navegador
    # ENGOLE a regra seguinte inteira, calado (a 4a tirou assim o estilo dos titulos da lista da roda, '.pgt')
    for css in re.findall(r'<style[^>]*>(.*?)</style>', open(_HTML5, encoding='utf-8').read(), re.S):
        fundo = 0
        sem = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
        for k, ch in enumerate(sem):
            fundo += (ch == '{') - (ch == '}')
            assert fundo >= 0, f'CSS do dash5.html: chave }} sobrando (regra cortada pela metade?) perto de: {sem[max(0, k - 120):k + 1]!r}'
        assert fundo == 0, 'CSS do dash5.html: chave aberta sem fechar'
    # despedida das luzes (12-06: "a animacao de fechar nao funciona"): o que o dash registra chega INTEIRO ao plat no fechar, uma vez so'
    _pd, _pp, _vistos = plat.midi_despedida, plat.midi_porta, []
    plat.midi_despedida = lambda n, ns, qs: _vistos.append((n, ns, qs)) or True
    plat.midi_porta = lambda n: '/dev/snd/midiC9D0'
    try:
        r = _r_luzes_fim(json.dumps({'nome': 'MIDI Mix', 'notas': [1, 4], 'quadros': [[[1, 0], 100], [[0, 1], 9999]]}).encode(), '', '')
        assert r == {'ok': True}, r
        assert luzes_fim() and not luzes_fim(), 'luzes_fim: toca UMA vez'
        assert _vistos == [('MIDI Mix', [1, 4], [[[True, False], 100], [[False, True], 5000]])], _vistos
        _r_luzes_fim(b'{}', '', ''); assert not luzes_fim(), 'registro vazio = sem despedida'
    finally:
        plat.midi_despedida, plat.midi_porta = _pd, _pp
    print('dash_server self-check ok')
