"""(revisão de design, fase 5, 2026-12-05) TESTES DE STRESS do PRISMA: cada um falha com NÚMERO (o que mediu × o limite).

Níveis:
    .venv/bin/python tests/stress.py              RÁPIDO (≤ 2 min; entra no tests/tudo.sh): só Python, sem janela nem navegador
    .venv/bin/python tests/stress.py --stress     STRESS (≤ 15 min; tests/tudo.sh --stress): + navegador (CDP 9333) e o motor (cópia)
    .venv/bin/python tests/stress.py --soak       SOAK (~1 h, opcional): o mesmo, mais longo
    ... [palavra ...]                              só os testes com essas palavras no nome;  --semente N = outra semente

O que cada um cobre (o detalhe está na docstring de cada função t_*):
  RÁPIDO (só Python, ~20 s)
  estado        Hypothesis RuleBasedStateMachine contra as funções do dash_server (tuning.py temporário): cenas e bancos
                (criar, renomear, apagar, pôr/tirar/mover), PRÓXIMA/GO (incl. GO duplo), duas abas + a grade mexendo no grafo
                (nó, cabo, laço, apagar com cabos, movimento, evento) com a MESCLA; invariantes e tuning.py relido a cada passo
  disco         kill -9 no meio do _tx: o tuning.py é o velho OU o novo inteiro; .tmp limpo ao abrir; estragado volta o .bom
  servidor_concorrente   8 threads (cenas, bancos, GO, 2 abas, o motor, a grade): nada some, nada trava, invariantes fecham
  recarga       hot-reload do dash_server: revisão, histórico da mescla, travas e gravação pendente sobrevivem
  STRESS (+ navegador na 9333 e o motor numa cópia na 8795; ~15 min)
  monkey        gestos aleatórios com semente: erro de JS, fps real, memória/DOM/ouvintes, arrasto que põe cena no ar
  abas          5 abas arrastando juntas + rede caindo + hot-reload no meio de um arrasto: convergem, nada se perde
  midi          1000 CC/s, rajadas de SEND ALL, BANK e REC ARM martelados: pedidos/s, LEDs/s, GO por rajada, valor final
  escala        150 nós, 40 alteradores, 200 cenas, 50 bancos: abrir, fps parado/andando/arrastando, trocar, painel de cenas
  motor         o native de verdade trocando de cena a cada 100 ms por 10 min: fps, memória, ffmpeg, caixa-preta, órfãos
Precisa do hypothesis no .venv (só pros testes): uv pip install --python .venv/bin/python hypothesis
"""
import ast
import importlib.util
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
sys.path.insert(0, SRC)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(ROOT, '.venv', 'bin', 'python')
PY = PY if os.path.exists(PY) else sys.executable

NIVEL = 'rapido'
SEMENTE = 20261205
RESULT = []   # (teste, métrica, valor, limite, ok)


def medida(teste, metrica, valor, limite, ok):
    RESULT.append((teste, metrica, valor, limite, ok))
    print(f"{'ok   ' if ok else 'FALHA'} {teste}: {metrica} = {valor} (limite {limite})", flush=True)
    return ok


# ======================================================================== o dash_server EM PROCESSO, num tuning temporário
SRC_CAM, SRC_TELA, SRC_IMG = 'webcam:/dev/video0', 'screen:HDMI-1', 'default/claro.png'
MATIZ, CONTORNAR, LUMA = 'presets/atomos/Matiz.frag', 'presets/atomos/Contornar.frag', 'presets/atomos/Luma.frag'


def mesa0():
    """a mesa FIXA do começo: câmera -> Matiz -> saída 1"""
    ov = [{'kind': 'out', 'id': 'o1', 'n': 1, 'nome': 'saída 1', 'layers': [{'from': '@r1'}]},
          {'file': SRC_CAM, 'opacity': 1.0, 'id': 's1'},
          {'file': '@s1', 'opacity': 1.0, 'id': 'r1'}]
    bd = {SRC_CAM: {'shaders': [], 'fx': {}}, '@s1': {'shaders': [{'file': MATIZ, 'opacity': 1.0, 'in': 'chain', 'id': 'k1'}], 'fx': {}}}
    return ov, bd


def server_fresh(tmp):
    """dash_server limpo (os globais que o start() poria), tuning.py = cópia do do repo com cena/mesa/bancos FIXOS. -> (D, caminho)"""
    import dash_server as D
    tpath = os.path.join(tmp, 'tuning.py')
    shutil.copy(os.path.join(SRC, 'tuning.py'), tpath)
    spec = importlib.util.spec_from_file_location('tuning', tpath)
    tun = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tun)
    sys.modules['tuning'] = tun
    if D._grid_save_t is not None:
        D._grid_save_t.cancel()
    D._grid_save_t = None
    D.GRID_SAVE_S = 1e6   # a grade grava SÓ no grid_flush explícito (o timer de 1,5 s rodando no meio de um passo = não determinístico)
    D._tuning, D._state = tun, {}
    D._cfg.update(tuning_path=tpath, on_set_input=None, on_inputs=None, on_set_output=None, on_frame=None, on_thumb=None)
    D._rev['n'] = 0
    D._mesa['overlays'].clear()
    D._mesa['bindings'].clear()
    D._mesa['barreira'] = 0
    D._spans_cache.update(text=None, spans=None)
    D._persist['gen'] = 0
    D._inv['on'] = True
    D._inv['hits'].clear()
    D._req.client = ''
    ov, bd = mesa0()
    D._write_scenes([{'name': 'A', 'key': '', 'transition': '', 'selected': SRC_CAM, 'sources': ov, 'bindings': bd}], active='A')
    D._write_sets([], active='todas')
    D.set_overlays(ov, save=True)
    D.set_bindings(bd, save=True)
    D._mesa_log('overlays', D.rev_now(), D._current_layers('overlays', 'OVERLAYS'))
    D._mesa_log('bindings', D.rev_now(), D._current_bindings())
    D._inv['hits'].clear()
    return D, tpath


def post(D, path, body, client='', base=None):
    """um POST pela TABELA de rotas (= o do_POST, sem o socket): -> (código, corpo)"""
    D._req.client = client
    try:
        out = D._POST[path](json.dumps(body).encode(), path, base)
    except D._ERRO_PEDIDO as e:
        return 400, str(e)
    finally:
        D._req.client = ''
    if isinstance(out, tuple):
        return out[0], json.loads(out[2]) if out[1] == 'application/json' else out[2]
    return 200, out


def reler(tpath):
    ns = {}
    exec(compile(open(tpath, encoding='utf-8').read(), tpath, 'exec'), ns)
    return ns


BLOCOS = ('SCENES', 'SCENE', 'SHOW_SETS', 'SHOW_SET', 'OVERLAYS', 'BINDINGS', 'SCENE_GRADE')


def estado_ruim(D, tpath):
    """[(código, detalhe)]: invariantes da mesa viva + de CADA cena guardada + o tuning.py relido = o módulo"""
    import dash_data
    bad = list(dash_data.invariants({'overlays': D._current_layers('overlays', 'OVERLAYS'), 'bindings': D._current_bindings(),
                                     'scenes': [sc.get('name') for sc in D._read_scenes()],
                                     'sets': getattr(D._tuning, 'SHOW_SETS', None), 'active_set': getattr(D._tuning, 'SHOW_SET', None)}))
    for sc in D._read_scenes():
        bad += [(c, f"cena {sc.get('name')}: {d}") for c, d in
                dash_data.invariants({'overlays': sc.get('sources') or [], 'bindings': sc.get('bindings') or {}})]
    ns = reler(tpath)
    for k in BLOCOS:
        if hasattr(D._tuning, k) and D._jnorm(ns.get(k)) != D._jnorm(getattr(D._tuning, k)):
            bad.append(('tuning_relido_diferente', k))
    keys = [dash_data.node_key(o) for o in D._current_layers('overlays', 'OVERLAYS')]
    order, _late = dash_data.graph_order(D._current_layers('overlays', 'OVERLAYS'), D._current_bindings())
    if sorted(order) != sorted(keys):
        bad.append(('ordem_do_grafo', f'{len(order)} de {len(keys)} nós'))
    return bad


# ======================================================================== a ABA (o que o dash5 faz com a mesa, em Python)
class Aba:
    """Uma aba do dash: a cópia DELA da mesa, a base (revisão) e os gestos que o dash5 faz (newNode, newMix, plug, unplug,
    removeRow/healRemove, movimento, evento). Cada gesto deixa a mesa DELA válida; o servidor recebe a lista inteira (post)."""

    def __init__(self, cid, D):
        self.cid, self.n = cid, 0
        self.adota(D)

    def adota(self, D):   # a foto do SSE (a mesa do servidor) + a base
        self.ov = json.loads(json.dumps(D._current_layers('overlays', 'OVERLAYS')))
        self.bd = json.loads(json.dumps(D._current_bindings()))
        self.base = D.rev_now()

    def rid(self, p=''):
        self.n += 1
        return f'{self.cid}{p}{self.n}'

    # ---- consultas
    def rows(self):
        return [o for o in self.ov if not o.get('kind')]

    def nodes(self):
        return [o for o in self.ov if o.get('kind')]

    def refs(self):
        import dash_data
        return sorted(dash_data.graph_index(self.ov, self.bd))

    def items(self):
        """(chave, j, item) de cada átomo das fileiras vivas"""
        import dash_data
        out = []
        for o in self.rows():
            k = dash_data.node_key(o)
            for j, it in enumerate((self.bd.get(k) or {}).get('shaders') or []):
                out.append((k, j, it))
        return out

    @staticmethod
    def pick(xs, i):
        return xs[i % len(xs)] if xs else None

    # ---- gestos
    def set_input(self, o, ref):
        """renameRowKey: a fileira passa a ler ref (a pilha vai junto pra chave nova; repetido = dup)"""
        import dash_data
        old = dash_data.node_key(o)
        o['file'] = ref
        same = [r for r in self.rows() if r is not o and r.get('file') == ref]
        if same:
            o['dup'] = max(int(r.get('dup') or 1) for r in same) + 1
        else:
            o.pop('dup', None)
        new = dash_data.node_key(o)
        if new != old:
            self.bd[new] = self.bd.pop(old, {'shaders': [], 'fx': {}})

    def g_fonte(self, f):
        o = {'file': f, 'opacity': 1.0, 'id': self.rid('s')}
        same = [r for r in self.rows() if r.get('file') == f]
        if same:
            o['dup'] = max(int(r.get('dup') or 1) for r in same) + 1
        self.ov.append(o)
        import dash_data
        self.bd.setdefault(dash_data.node_key(o), {'shaders': [], 'fx': {}})
        return f'fonte {f}'

    def g_atomo(self, i, frag):
        ref = self.pick(self.refs(), i)
        f = '@' + ref if ref else '@-'
        o = {'file': f, 'opacity': 1.0, 'id': self.rid('r')}   # (nasce lendo ref: com '@-' provisório ele roubava a pilha de outra '@-')
        same = [r for r in self.rows() if r.get('file') == f]
        if same:
            o['dup'] = max(int(r.get('dup') or 1) for r in same) + 1
        self.ov.append(o)
        import dash_data
        self.bd[dash_data.node_key(o)] = {'shaders': [{'file': frag, 'opacity': 1.0, 'in': 'chain', 'id': self.rid('k')}], 'fx': {}}
        return f'átomo lendo {ref}'

    def g_mistura(self, kind, i):
        ref = self.pick(self.refs(), i)
        self.ov.append({'kind': kind, 'id': self.rid('m'), 'layers': [{'from': '@' + ref}] if ref else []})
        return f'{kind} lendo {ref}'

    def g_cabo_camada(self, i, j):
        m, ref = self.pick(self.nodes(), i), self.pick(self.refs(), j)
        if not m or not ref:
            return None
        if m['kind'] == 'out':
            m['layers'] = [dict((m['layers'] or [{}])[0], **{'from': '@' + ref})]   # saída = UMA entrada (o cabo novo troca)
        elif not any(L['from'] == '@' + ref for L in m['layers']):
            m['layers'].append({'from': '@' + ref})
        return f"cabo {ref} -> {m['id']}"

    def g_cabo_a(self, i, j):   # pode fechar LAÇO (o fio lê o quadro anterior)
        o = self.pick([r for r in self.rows() if str(r['file']).startswith('@')], i)
        ref = self.pick(self.refs(), j)
        if not o or not ref:
            return None
        self.set_input(o, '@' + ref)
        return f"A de {o['id']} <- {ref}"

    def g_cabo_b(self, i, j):
        it, ref = self.pick(self.items(), i), self.pick(self.refs(), j)
        if not it or not ref:
            return None
        it[2]['ins'] = ['@' + ref]
        return f"B de {it[2]['id']} <- {ref}"

    def g_tira_cabo(self, i):
        alvos = [('L', m, x) for m in self.nodes() for x in range(len(m['layers']))] + \
                [('A', o, 0) for o in self.rows() if str(o['file']).startswith('@') and o['file'] != '@-'] + \
                [('B', it, 0) for _k, _j, it in self.items() if it.get('ins')]
        t = self.pick(alvos, i)
        if not t:
            return None
        if t[0] == 'L':
            t[1]['layers'].pop(t[2])
        elif t[0] == 'A':
            self.set_input(t[1], '@-')
        else:
            t[1].pop('ins')
        return f'tira cabo {t[0]}'

    def g_apaga(self, i):
        """removeRow/healRemove: quem lia o nó passa a ler a entrada dele (ou fica sem entrada); camadas dele saem; B solto"""
        import dash_data
        o = self.pick(self.ov, i)
        if not o:
            return None
        k = dash_data.node_key(o)
        gone = {o.get('id')} | {it.get('id') for it in dash_data._stack_items(self.bd.get(k))}
        heal = o['file'] if not o.get('kind') and str(o['file']).startswith('@') and o['file'][1:] not in gone else '@-'
        self.ov.remove(o)
        self.bd.pop(k, None)
        for m in self.nodes():
            m['layers'] = [L for L in m['layers'] if L['from'][1:] not in gone]
        for r in self.rows():
            if str(r['file']).startswith('@') and r['file'][1:] in gone:
                self.set_input(r, heal)
        for b in self.bd.values():
            for it in b.get('shaders') or []:
                if any(str(x)[1:] in gone for x in it.get('ins') or ()):
                    it.pop('ins')
            if b.get('matte'):
                b['matte']['items'] = [x for x in b['matte']['items'] if not any(str(y)[1:] in gone for y in x.get('ins') or ())]
                if not b['matte']['items']:
                    b.pop('matte')
        return f"apaga {o.get('id')} ({len(gone)} ids)"

    def mods(self):
        import dash_data
        return list(dash_data._mods(self.ov, self.bd))

    def g_movimento(self, i, fonte):   # movimento NOVO num knob de um átomo
        it = self.pick(self.items(), i)
        if not it:
            return None
        it[2].setdefault('mod', {})['giro'] = {'b': [fonte], 'lo': 0.0, 'hi': 1.0, 'id': self.rid('v')}
        return f"movimento {fonte} em {it[2]['id']}"

    def g_liga_movimento(self, i, j):   # o MESMO movimento (mesmo id = mesma receita) em outro knob
        ms = [m for m, _w in self.mods() if m.get('id')]
        m, it = self.pick(ms, i), self.pick(self.items(), j)
        if not m or not it:
            return None
        it[2].setdefault('mod', {})['forca'] = dict(json.loads(json.dumps(m)), lo=0.2, hi=0.8)
        return f"liga movimento {m['id']} em {it[2]['id']}"

    def g_muda_receita(self, i, fonte):   # mudar a receita = em TODO lugar com o mesmo id (forEachMod)
        ms = sorted({m['id'] for m, _w in self.mods() if m.get('id')})
        mid = self.pick(ms, i)
        if not mid:
            return None
        for m, _w in self.mods():
            if m.get('id') == mid:
                m['b'] = [fonte]
        return f'receita {mid} -> {fonte}'

    def g_alterador(self, i):   # ALTERADOR (~ctl) + um knob seguindo ele
        cid = self.rid('c')
        sig = {'b': ['lfo'], 'lfo': {'f': 'sin', 'r': 4.0, 'ph': 0.0}, 'modo': 'loop', 'id': cid}
        self.bd.setdefault('~ctl', {'shaders': [], 'fx': {}})['shaders'].append({'file': 'ctl', 'opacity': 1.0, 'id': cid, 'mod': {'sinal': sig}})
        it = self.pick(self.items(), i)
        if it:
            it[2].setdefault('mod', {})['giro'] = dict(sig, lo=0.1, hi=0.9)
        return f'alterador {cid}'

    def g_evento(self, i, ev):   # EVENTO VIRA CABO: o cabo mora no destino (camada: acao alterna)
        cams = [(m, L) for m in self.nodes() for L in m['layers']]
        t = self.pick(cams, i)
        if not t:
            return None
        t[1]['acao'] = {'alterna': ev}
        return f"evento {ev} -> camada {t[1]['from']} de {t[0]['id']}"

    def g_valor(self, i, v):   # knob/fader: opacidade de uma camada ou força de um átomo (o que mais se mexe ao vivo)
        alvos = [('L', L) for m in self.nodes() for L in m['layers']] + [('K', it) for _k, _j, it in self.items()]
        t = self.pick(alvos, i)
        if not t:
            return None
        if t[0] == 'L':
            t[1]['opacity'] = v
        else:
            t[1].setdefault('fx', {})['forca'] = v
        return f'valor {t[0]} = {v}'

    def manda(self, D, save):
        """o gesto inteiro num pedido (/mesa, como o dash5 junta as duas listas); 409 = adota a mesa do servidor (barreira / base
        velha). -> o código"""
        c, _b = post(D, '/mesa', {'overlays': self.ov, 'bindings': self.bd, 'save': save, 'base': {'ov': self.base, 'b': self.base}},
                     client=self.cid)
        if c == 409:
            self.adota(D)
        return c


# ======================================================================== 1. ESTADO (Hypothesis)
def t_estado():
    """Máquina de estados (Hypothesis RuleBasedStateMachine) contra as funções do dash_server, em processo, num tuning.py
    temporário. O MODELO (o que tem que ser) é pequeno: nomes das cenas na ordem, a cena no ar, os bancos, o banco ativo e a
    PRÓXIMA. Regras: criar/renomear/apagar cena e banco (inclusive nomes repetidos, vazios e o 'todas'), pôr/tirar/mover cena no
    banco, ◀ ▶ do banco, PRÓXIMA (nome e passo ±1), GO e GO DUPLO (relógio de mentira); duas ABAS (cópia da mesa + base) fazendo
    gestos no grafo (nó, cabo, laço, apagar com cabos, movimento, alterador, evento, valor) e mandando a lista inteira (MESCLA /
    409); a GRADE (pad do MIDI) desligando caixa/camada/átomo. Depois de CADA passo: invariantes da mesa e de cada cena, o
    tuning.py relido = o módulo, o modelo = o servidor, e nenhuma invariante acusada no servidor (PRISMA_CHECK) no meio."""
    from hypothesis import HealthCheck, settings, strategies as stt
    from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, rule, run_state_machine_as_test
    import hypothesis
    import dash_data

    n_ex, n_passos = {'rapido': (40, 30), 'stress': (120, 50), 'soak': (3000, 80)}[NIVEL]
    tmp_root = tempfile.mkdtemp(prefix='prisma-stress-estado-')
    conta = {'passos': 0, 'casos': 0, '409': 0, 'go_duplo': 0, 'go': 0}

    class Relogio:   # o GO_GUARD (0,5 s) com tempo de mentira: GO duplo de verdade, sem dormir
        t = 1000.0

        def monotonic(self):
            return self.t

        def __getattr__(self, k):
            return getattr(time, k)

    nomes = stt.sampled_from(['A', 'B', 'C', 'abertura', 'drop', 'fim', 'todas', '', '  ', 'Ação 2'])
    fontes = stt.sampled_from(['kick', 'lfo', 'subbass', 'caixa'])
    evs = stt.sampled_from(['kick', 'batida', 'compasso', 'caixa'])
    ix = stt.integers(0, 10_000)

    class Show(RuleBasedStateMachine):
        @initialize()
        def comeca(self):
            conta['casos'] += 1
            self.tmp = tempfile.mkdtemp(dir=tmp_root)
            self.D, self.tpath = server_fresh(self.tmp)
            self.rel = Relogio()
            self.D.time = self.rel
            # o MODELO
            self.cenas, self.no_ar, self.bancos, self.banco, self.prox = ['A'], 'A', [], 'todas', ''
            self.abas = {c: Aba(c, self.D) for c in ('a', 'b')}
            self.ult = ''

        def teardown(self):
            if getattr(self, 'D', None) is not None:
                self.D.time = time
                if self.D._grid_save_t is not None:   # nada pendente pro tuning de outro caso (nem pro atexit)
                    self.D._grid_save_t.cancel()
                    self.D._grid_save_t = None
                shutil.rmtree(self.tmp, ignore_errors=True)

        # ---- o modelo
        def ordem(self):
            if self.banco == 'todas':
                return list(self.cenas)
            return next(s for n, s in self.bancos if n == self.banco)

        def chama(self, path, body, ok):
            """ok = o modelo diz que vale (200) ou não (400 e NADA muda no disco)"""
            antes = open(self.tpath, 'rb').read()
            c, out = post(self.D, path, body)
            self.ult = f'{path} {body} -> {c}'
            assert (c == 200) == ok, f'{path} {body}: o servidor respondeu {c} ({str(out)[:200]}), o modelo esperava {"200" if ok else "400"}'
            if not ok:
                assert open(self.tpath, 'rb').read() == antes, f'{path} {body}: recusou ({c}) mas MUDOU o tuning.py'
            return out

        # ---- cenas
        @rule(n=nomes)
        def cria_cena(self, n):
            ok = bool(n.strip()) and n.strip() not in self.cenas
            self.chama('/scene-new', {'name': n}, ok)
            if ok:
                n = n.strip()
                self.cenas.append(n)
                self.no_ar = n
                if self.banco != 'todas':
                    s = self.ordem()
                    if n not in s:
                        s.append(n)

        @rule(i=ix, n=nomes)
        def renomeia_cena(self, i, n):
            old = self.cenas[i % len(self.cenas)]
            new = n.strip()
            ok = bool(new) and (new == old or new not in self.cenas)
            self.chama('/scene-rename', {'name': old, 'newname': n}, ok)
            if ok:
                self.cenas[self.cenas.index(old)] = new
                self.no_ar = new if self.no_ar == old else self.no_ar
                for _b, s in self.bancos:
                    s[:] = [new if x == old else x for x in s]
                if self.prox == old:   # a PRÓXIMA segue o nome (antes ficava o nome velho e o GO dava 400)
                    self.prox = new

        @rule(i=ix)
        def apaga_cena(self, i):
            n = self.cenas[i % len(self.cenas)]
            ok = len(self.cenas) > 1
            self.chama('/scene-del', {'name': n}, ok)
            if ok:
                self.cenas.remove(n)
                for _b, s in self.bancos:
                    s[:] = [x for x in s if x != n]
                if self.prox == n:   # a PRÓXIMA apagada sai (antes ficava apontando pra cena que não existe)
                    self.prox = ''
                if self.no_ar == n:
                    self.no_ar = self.cenas[0]

        @rule(i=ix)
        def poe_no_ar(self, i):   # /scene (tecla, duplo clique)
            n = self.cenas[i % len(self.cenas)]
            self.chama('/scene', {'name': n}, True)
            self.no_ar = n

        # ---- bancos
        def acha(self, n):
            return next((s for b, s in self.bancos if b == n), None)

        @rule(n=nomes)
        def cria_banco(self, n):
            new = n.strip()
            ok = bool(new) and new != 'todas' and self.acha(new) is None
            self.chama('/set-cmd', {'op': 'new', 'name': n}, ok)
            if ok:
                self.bancos.append((new, [self.no_ar]))
                self.banco = new

        @rule(i=ix, n=nomes)
        def renomeia_banco(self, i, n):
            todos = ['todas'] + [b for b, _s in self.bancos]
            old = todos[i % len(todos)]
            new = n.strip()
            ok = old != 'todas' and bool(new) and (new == old or (new != 'todas' and self.acha(new) is None))
            self.chama('/set-cmd', {'op': 'rename', 'name': old, 'newname': n}, ok)
            if ok:
                k = [b for b, _s in self.bancos].index(old)
                self.bancos[k] = (new, self.bancos[k][1])
                self.banco = new if self.banco == old else self.banco

        @rule(i=ix)
        def apaga_banco(self, i):
            todos = ['todas'] + [b for b, _s in self.bancos]
            n = todos[i % len(todos)]
            self.chama('/set-cmd', {'op': 'del', 'name': n}, n != 'todas')
            if n != 'todas':
                self.bancos = [(b, s) for b, s in self.bancos if b != n]
                self.banco = 'todas' if self.banco == n else self.banco

        @rule(i=ix, d=stt.sampled_from([1, -1]), passo=stt.booleans())
        def escolhe_banco(self, i, d, passo):
            todos = ['todas'] + [b for b, _s in self.bancos]
            if passo:
                new = todos[(todos.index(self.banco) + d) % len(todos)]
                self.chama('/set-cmd', {'op': 'step', 'd': d}, True)
            else:
                new = todos[i % len(todos)]
                self.chama('/set-cmd', {'op': 'select', 'name': new}, True)
            if new != self.banco:   # trocar de banco NÃO corta: a 1a cena dele (que não está no ar) vira a PRÓXIMA
                self.banco = new
                self.prox = next((x for x in self.ordem() if x != self.no_ar), '')

        @rule(i=ix, j=ix, op=stt.sampled_from(['add', 'remove', 'move']), to=stt.integers(-2, 9))
        def mexe_no_banco(self, i, j, op, to):
            todos = ['todas'] + [b for b, _s in self.bancos]
            b, sc = todos[i % len(todos)], self.cenas[j % len(self.cenas)]
            if b == 'todas':
                ok = op == 'move'
                self.chama('/set-cmd', {'op': op, 'name': b, 'scene': sc, 'to': to}, ok)
                if ok:
                    rest = [x for x in self.cenas if x != sc]
                    at = max(0, min(len(rest), to))
                    self.cenas = rest[:at] + [sc] + rest[at:]
                return
            self.chama('/set-cmd', {'op': op, 'name': b, 'scene': sc, 'to': to}, True)
            s = self.acha(b)
            if op == 'remove':
                s[:] = [x for x in s if x != sc]
            else:
                rest = [x for x in s if x != sc]
                at = len(rest) if op == 'add' else max(0, min(len(rest), to))
                if op == 'add':   # (o dash manda 'to' também no add: o servidor usa to se veio)
                    at = max(0, min(len(rest), to))
                s[:] = rest[:at] + [sc] + rest[at:]

        # ---- PRÓXIMA e GO
        @rule(i=ix, limpa=stt.booleans())
        def marca_proxima(self, i, limpa):
            n = '' if limpa else self.cenas[i % len(self.cenas)]
            self.chama('/cue', {'name': n}, True)
            self.prox = n

        @rule(d=stt.sampled_from([1, -1]))
        def passo_proxima(self, d):   # o encoder do MIDI
            self.chama('/cue', {'step': d}, True)
            o = self.ordem()
            if o:
                cur = self.prox or self.no_ar
                k = o.index(cur) if cur in o else -1
                self.prox = o[(k + d) % len(o)]
            else:
                self.prox = ''

        @rule(duplo=stt.booleans())
        def go(self, duplo):
            self.rel.t += 1.0
            n = self.prox
            out = self.chama('/cue', {'take': 1}, bool(n))
            if not n:
                return
            conta['go'] += 1
            assert out['went'] == n, f"GO levou {out['went']!r}, a PRÓXIMA era {n!r}"
            self.no_ar = n
            o = self.ordem()
            nxt = o[(o.index(n) + 1) % len(o)] if n in o else ''
            self.prox = nxt if nxt != n else ''
            if duplo and self.prox:   # 2o GO 0,1 s depois = NÃO conta (double GO protection)
                self.rel.t += 0.1
                out = self.chama('/cue', {'take': 1}, True)
                conta['go_duplo'] += 1
                assert out['went'] == '', f"GO DUPLO levou {out['went']!r} (devia ignorar)"
            # no ar = a mesa da cena
            sc = self.D._find_scene(n)
            assert self.D._jnorm(self.D._current_layers('overlays', 'OVERLAYS')) == self.D._jnorm(self.D._norm_overlays(sc.get('sources') or [])), \
                'depois do GO a mesa viva != a da cena'

        # ---- a MESA (duas abas + a grade)
        @rule(a=stt.sampled_from('ab'), g=stt.sampled_from(['fonte', 'atomo', 'mistura', 'saida', 'cabo_camada', 'cabo_a', 'cabo_b',
                                                             'tira_cabo', 'apaga', 'movimento', 'liga_movimento', 'muda_receita',
                                                             'alterador', 'evento', 'valor']),
              i=ix, j=ix, f=fontes, e=evs, v=stt.sampled_from([0.0, 0.25, 0.5, 1.0]), save=stt.booleans(), sync=stt.booleans())
        def gesto(self, a, g, i, j, f, e, v, save, sync):
            A = self.abas[a]
            if sync:   # a aba adota a foto do SSE (senão manda calculado da base velha -> MESCLA)
                A.adota(self.D)
            fn = {'fonte': lambda: A.g_fonte([SRC_CAM, SRC_TELA, SRC_IMG][i % 3]), 'atomo': lambda: A.g_atomo(i, [MATIZ, CONTORNAR][j % 2]),
                  'mistura': lambda: A.g_mistura('mix', i), 'saida': lambda: A.g_mistura('out', i),
                  'cabo_camada': lambda: A.g_cabo_camada(i, j), 'cabo_a': lambda: A.g_cabo_a(i, j), 'cabo_b': lambda: A.g_cabo_b(i, j),
                  'tira_cabo': lambda: A.g_tira_cabo(i), 'apaga': lambda: A.g_apaga(i), 'movimento': lambda: A.g_movimento(i, f),
                  'liga_movimento': lambda: A.g_liga_movimento(i, j), 'muda_receita': lambda: A.g_muda_receita(i, f),
                  'alterador': lambda: A.g_alterador(i), 'evento': lambda: A.g_evento(i, e), 'valor': lambda: A.g_valor(i, v)}[g]
            d = fn()
            bad = dash_data.invariants({'overlays': A.ov, 'bindings': A.bd})
            assert not bad, f'o MODELO da aba ficou inválido em {d}: {bad}'   # (defeito do teste, não do servidor)
            c = A.manda(self.D, save)
            conta['409'] += c == 409
            self.ult = f'aba {a}: {d} -> {c}'

        @rule(i=ix, op=stt.sampled_from(['box_off', 'layer_off', 'fx_off']), off=stt.booleans(), flush=stt.booleans())
        def grade(self, i, op, off, flush):   # pad do MIDI / evento: muda SÓ a mesa viva (cliente '' = o motor)
            ov, bd = self.D._current_layers('overlays', 'OVERLAYS'), self.D._current_bindings()
            if op == 'box_off':
                rs = [o for o in ov if not o.get('kind')]
                if not rs:
                    return
                g = {'op': op, 'key': dash_data.node_key(rs[i % len(rs)]), 'off': int(off), 'now': 1}
            elif op == 'layer_off':
                ls = [(o, L) for o in ov if o.get('kind') for L in o.get('layers') or []]
                if not ls:
                    return
                o, L = ls[i % len(ls)]
                g = {'op': op, 'node': '+' + o['id'], 'from': L['from'], 'off': int(off), 'now': 1}
            else:
                its = [(k, j) for k, b in bd.items() for j, _it in enumerate(b.get('shaders') or []) if not k.startswith('~')]
                if not its:
                    return
                k, j = its[i % len(its)]
                g = {'op': op, 'key': k, 'j': j, 'off': int(off), 'now': 1}
            self.chama('/grid', g, True)
            if flush:
                self.D.grid_flush()

        # ---- depois de CADA passo
        @invariant()
        def confere(self):
            if getattr(self, 'D', None) is None:
                return
            conta['passos'] += 1
            D = self.D
            bad = estado_ruim(D, self.tpath) + [('servidor_acusou', h) for h in D._inv['hits']]
            assert not bad, f'{len(bad)} problema(s) depois de [{self.ult}]: {bad[:4]}'
            ss = D._scenes_payload()
            got = ([x['name'] for x in ss['list']], ss['active'], [(s['name'], s['scenes']) for s in ss['sets'] if not s.get('all')],
                   ss['set'], D._state.get('scene_cue') or '')
            want = (self.cenas, self.no_ar, [(b, list(s)) for b, s in self.bancos], self.banco, self.prox)
            assert got == want, f'servidor != modelo depois de [{self.ult}]:\n  servidor {got}\n  modelo   {want}'

    cfg = settings(max_examples=n_ex, stateful_step_count=n_passos, deadline=None, database=None,
                   suppress_health_check=list(HealthCheck), print_blob=False)
    t0 = time.time()
    erro = None
    try:
        run_state_machine_as_test(hypothesis.seed(SEMENTE)(Show), settings=cfg)
    except Exception as e:  # noqa: BLE001 — o caso mínimo vem na mensagem do Hypothesis
        erro = e
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
    dt = time.time() - t0
    print(f"      estado: {conta['casos']} casos, {conta['passos']} passos, {conta['go']} GO ({conta['go_duplo']} duplos), "
          f"{conta['409']} x 409, {dt:.0f} s", flush=True)
    erros = list(getattr(erro, 'exceptions', None) or ([erro] if erro is not None else []))
    for e in erros:   # cada falha DISTINTA com o caso mínimo (os passos que o Hypothesis encolheu)
        txt = f'{type(e).__name__}: {e}\n' + '\n'.join(getattr(e, '__notes__', []))
        print('      ' + txt.replace('\n', '\n      ')[:3000], flush=True)
    medida('estado', 'falhas distintas (cada uma com o caso mínimo acima)', len(erros), 0, not erros)


# ======================================================================== 2. DISCO
_GRAVADOR = r'''
import importlib.util, json, sys
sys.path.insert(0, sys.argv[1])
spec = importlib.util.spec_from_file_location('tuning', sys.argv[2]); tun = importlib.util.module_from_spec(spec); spec.loader.exec_module(tun)
sys.modules['tuning'] = tun
import dash_server as D
D._tuning, D._state = tun, {}
D._cfg['tuning_path'] = sys.argv[2]
k = 0
sys.stdout.write('pronto\n'); sys.stdout.flush()
while True:   # grava SEM PARAR, alternando entre as versões (cada uma ~100 KB): o pai mata no meio
    k += 1
    D._write_scenes([{'name': f'v{k}', 'key': '', 'transition': '', 'sources': [], 'bindings': {}, 'pad': 'x' * 2000 + str(i)}
                     for i in range(50)], active=f'v{k}')
'''


def t_disco():
    """kill -9 no processo que grava o tuning.py (o único caminho é o dash_server._tx): depois de cada morte o arquivo tem que
    COMPILAR e o bloco SCENES ser uma versão INTEIRA (as 50 cenas com o mesmo número e a SCENE igual) — nunca meio. Conta também
    os .tmp que sobram (o temporário do _write_atomic de um processo morto). Depois: tuning.py estragado (bytes nulos, como o PC
    que cai no meio) -> o launcher guarda como .quebrado e volta o .bom."""
    n = {'rapido': 15, 'stress': 40, 'soak': 300}[NIVEL]
    tmp = tempfile.mkdtemp(prefix='prisma-stress-disco-')
    tpath = os.path.join(tmp, 'tuning.py')
    shutil.copy(os.path.join(SRC, 'tuning.py'), tpath)
    gpath = os.path.join(tmp, 'gravador.py')
    open(gpath, 'w').write(_GRAVADOR)
    rnd = random.Random(SEMENTE)
    meio, versoes, sobra = 0, set(), 0
    try:
        for _ in range(n):
            p = subprocess.Popen([PY, gpath, SRC, tpath], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=tmp)
            p.stdout.readline()
            time.sleep(rnd.uniform(0.005, 0.25))
            os.kill(p.pid, signal.SIGKILL)
            p.wait()
            try:
                ns = reler(tpath)
                sc = ns.get('SCENES') or []
                tag = {s['name'] for s in sc}
                inteiro = len(sc) in (1, 50) and (len(sc) == 1 or (len({s['name'] for s in sc}) == 1 and ns['SCENE'] in tag))
            except Exception:  # noqa: BLE001
                inteiro = False
            if not inteiro:
                meio += 1
            else:
                versoes.add(ns.get('SCENE'))
        antes = len([f for f in os.listdir(tmp) if f.endswith('.tmp')])
        import dash_server as D
        import inspect
        import plat
        pv = plat.pid_vivo
        try:   # o HOT-RELOAD no app aberto roda o dash_server novo com o plat.py VELHO (só recarrega reabrindo): não pode quebrar
            del plat.pid_vivo
            D._limpa_tmp(tpath + '.nada')
        except AttributeError:
            antes = -1
        finally:
            plat.pid_vivo = pv
        D._limpa_tmp(tpath)   # = o que o start() faz ao abrir (conferido abaixo que ele chama)
        sobra = len([f for f in os.listdir(tmp) if f.endswith('.tmp')]) + ('_limpa_tmp(tuning_path)' not in inspect.getsource(D.start))
        # arquivo ESTRAGADO -> o launcher volta o .bom (as funções DELE, tiradas do launcher.py pelo AST: o módulo roda o app ao importar)
        src = open(os.path.join(ROOT, 'packaging', 'launcher.py'), encoding='utf-8').read()
        fns = [x for x in ast.parse(src).body if isinstance(x, ast.FunctionDef) and x.name in ('_tuning_ok', '_guard_tuning')]
        ns = {'os': os, 'shutil': shutil, 'print': lambda *a, **k: None}
        exec(compile(ast.Module(body=fns, type_ignores=[]), 'launcher.py', 'exec'), ns)
        home = os.path.join(tmp, 'home')
        os.makedirs(os.path.join(home, 'src'))
        t2 = os.path.join(home, 'src', 'tuning.py')
        shutil.copy(tpath, t2)
        ns['_guard_tuning'](tmp, home)   # abriu bem -> vira o .bom
        bom = open(t2, 'rb').read()
        open(t2, 'wb').write(bom[:len(bom) // 2] + b'\0' * 4096)   # PC caiu: tamanho certo, bytes nulos
        ns['_guard_tuning'](tmp, home)
        volta = open(t2, 'rb').read() == bom and os.path.exists(t2 + '.quebrado')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'      disco: {n} mortes, {len(versoes)} versões diferentes vistas no arquivo, {antes} .tmp de processo morto antes de reabrir', flush=True)
    medida('disco', f'tuning.py pela METADE depois de kill -9 ({n} mortes)', meio, 0, meio == 0)
    medida('disco', 'mortes que pegaram a gravação no meio (versões diferentes vistas; precisa > 1 pro teste valer)', len(versoes), '> 1',
           len(versoes) > 1)
    medida('disco', 'temporários .tmp de processo morto que sobram depois de reabrir (start)', sobra, 0, sobra == 0)
    medida('disco', 'limpeza quebra com o plat.py velho do hot-reload (1 = sim)', int(antes == -1), 0, antes != -1)
    medida('disco', 'tuning.py estragado volta o .bom (1 = sim)', int(volta), 1, volta)


# ======================================================================== 3. SERVIDOR CONCORRENTE
def t_servidor_concorrente():
    """Threads de verdade no mesmo dash_server (o ThreadingHTTPServer faz isso: cada pedido numa thread) por alguns segundos:
    (1) cria cenas c0, c1, ... (ninguém apaga: TODAS têm que existir no fim); (2) renomeia a cena R <-> R2 sem parar; (3) duas
    abas mandando a mesa com save (auto-save da cena no ar = lê/escreve SCENES); (4) bancos: cria/põe cena/tira; (5) PRÓXIMA/GO;
    (6) o MOTOR: com o GL rodando a troca fica pendente e entra no "fim do quadro" (apply_scene defer, disco numa thread); (7) a
    GRADE (pad do MIDI) + grid_flush. No fim: as cenas criadas estão lá, o nome da R existe 1 vez, invariantes fecham, tuning.py
    relido = o módulo, nenhuma thread travada (ordem das travas: show -> grade -> arquivo)."""
    secs = {'rapido': 4, 'stress': 15, 'soak': 300}[NIVEL]
    tmp = tempfile.mkdtemp(prefix='prisma-stress-conc-')
    D, tpath = server_fresh(tmp)
    post(D, '/scene-new', {'name': 'R'})
    post(D, '/scene-new', {'name': 'B'})
    criadas, erros, fim = [], [], time.time() + secs
    stop = threading.Event()

    def laco(fn):
        def run():
            k = 0
            while not stop.is_set() and time.time() < fim:
                k += 1
                try:
                    fn(k)
                except Exception as e:  # noqa: BLE001
                    erros.append(f'{fn.__name__}: {e!r}')
            return k
        return run

    def cria(k):
        c, _ = post(D, '/scene-new', {'name': f'c{k}'})
        if c == 200:
            criadas.append(f'c{k}')

    def renomeia(k):
        a, b = ('R', 'R2') if k % 2 else ('R2', 'R')
        post(D, '/scene-rename', {'name': a, 'newname': b})

    def aba(cid):
        A = Aba(cid, D)

        def mexe(k):
            if k % 5 == 0:
                A.adota(D)
            A.g_valor(k, (k % 10) / 10)
            A.manda(D, save=True)
        mexe.__name__ = 'aba_' + cid
        return mexe

    def bancos(k):
        post(D, '/set-cmd', {'op': 'new', 'name': f'b{k}'})
        post(D, '/set-cmd', {'op': 'add', 'name': f'b{k}', 'scene': 'B'})
        if k > 2:
            post(D, '/set-cmd', {'op': 'del', 'name': f'b{k - 2}'})

    def go(k):
        post(D, '/cue', {'name': 'B' if k % 2 else 'A'})
        D._state.pop('go_t', None)   # (o GO duplo tem o teste dele: aqui todo GO vale)
        post(D, '/cue', {'take': 1})

    def motor(k):   # = o laço do GL: a troca pendente entra no fim do quadro (apply_scene defer: memória já, disco numa thread)
        pend = D._state.pop('scene_pending', None)
        if pend:
            try:
                D.apply_scene(pend['name'], defer=True)
            except ValueError:
                pass   # a cena pendente foi renomeada/apagada no meio (o motor também só avisa)
        time.sleep(1 / 60)

    def grade(k):   # pad do MIDI: liga/desliga a caixa; o disco espera (grid_flush de vez em quando)
        ov = [o for o in D._current_layers('overlays', 'OVERLAYS') if not o.get('kind')]
        if ov:
            post(D, '/grid', {'op': 'box_off', 'key': __import__('dash_data').node_key(ov[k % len(ov)]), 'off': k % 2, 'now': 1})
        if k % 7 == 0:
            D.grid_flush()

    D._state['gl_running'] = True
    fns = [cria, renomeia, aba('a'), aba('b'), bancos, go, motor, grade]
    ths = [threading.Thread(target=laco(f), daemon=True) for f in fns]
    for t in ths:
        t.start()
    for t in ths:
        t.join(secs + 20)
    travadas = [f.__name__ for f, t in zip(fns, ths) if t.is_alive()]
    stop.set()
    D._state['gl_running'] = False
    th = D._persist.get('thr')
    if th is not None:
        th.join(10)
    if D._grid_save_t is not None:
        D._grid_save_t.cancel()
        D._grid_save_t = None
    nomes = [sc['name'] for sc in D._read_scenes()]
    perdidas = [c for c in criadas if c not in nomes]
    r = sum(nomes.count(x) for x in ('R', 'R2'))
    bad = estado_ruim(D, tpath) + [('servidor_acusou', h) for h in D._inv['hits']]
    shutil.rmtree(tmp, ignore_errors=True)
    print(f'      servidor_concorrente: {secs} s, {len(criadas)} cenas criadas, {len(nomes)} no fim, {len(erros)} exceções', flush=True)
    for e in erros[:3]:
        print('      ', e[:300])
    if bad:
        print('      ', bad[:4])
    medida('servidor_concorrente', 'cenas criadas que SUMIRAM (escrita perdida)', len(perdidas), 0, not perdidas)
    medida('servidor_concorrente', 'cena renomeada sem parar: quantas existem (R ou R2)', r, 1, r == 1)
    medida('servidor_concorrente', 'problemas de estado no fim (invariantes + tuning relido)', len(bad), 0, not bad)
    medida('servidor_concorrente', 'exceções fora do 400 (derrubariam a conexão)', len(erros), 0, not erros)
    medida('servidor_concorrente', f'threads TRAVADAS no fim (deadlock) {travadas}', len(travadas), 0, not travadas)


def t_recarga():
    """HOT-RELOAD do dash_server (o native faz importlib.reload quando o arquivo muda — toda entrega com o app aberto): a revisão
    continua (não volta a 0: as abas achariam todo SSE velho), o histórico da MESCLA fica (sem ele a lista inteira de uma aba desfaz a
    da outra), as travas são as MESMAS (quem está segurando a velha segura a nova) e a gravação pendente da grade não se perde. Prova
    com duas abas: a A mexe, recarrega, a B (base de antes) manda a sua — as duas mudanças ficam."""
    import importlib
    tmp = tempfile.mkdtemp(prefix='prisma-stress-recarga-')
    D, tpath = server_fresh(tmp)
    try:
        A, B = Aba('a', D), Aba('b', D)
        A.g_valor(0, 0.25)   # a camada da saída
        A.manda(D, False)
        antes = (D.rev_now(), len(D._mesa['overlays']), id(D._GRID_LOCK), id(D._SHOW_LOCK), id(D._knob_lock))
        D.grid_request({'op': 'box_off', 'key': SRC_CAM, 'off': 1, 'now': 1})
        pend = D._grid_save_t is not None
        importlib.reload(D)
        depois = (D.rev_now(), len(D._mesa['overlays']), id(D._GRID_LOCK), id(D._SHOW_LOCK), id(D._knob_lock))
        pend2 = D._grid_save_t is not None
        B.g_valor(1, 0.75)   # o knob do átomo, calculado da base de ANTES do reload
        B.manda(D, False)
        ov, bd = D._current_layers('overlays', 'OVERLAYS'), D._current_bindings()
        cam = (ov[0]['layers'][0].get('opacity'), bd['@s1']['shaders'][0].get('fx', {}).get('forca'))
        D.grid_flush()
    finally:
        if D._grid_save_t is not None:
            D._grid_save_t.cancel()
            D._grid_save_t = None
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'      recarga: (revisão, histórico, ids das travas) antes {antes[:2]} depois {depois[:2]}; as duas abas: {cam}', flush=True)
    medida('recarga', 'revisão que VOLTOU depois do reload', max(0, antes[0] - depois[0]), 0, depois[0] >= antes[0])
    medida('recarga', 'histórico da mescla perdido (entradas)', max(0, antes[1] - depois[1]), 0, depois[1] >= antes[1])
    medida('recarga', 'travas trocadas pelo reload', sum(a != b for a, b in zip(antes[2:], depois[2:])), 0, antes[2:] == depois[2:])
    medida('recarga', 'gravação pendente da grade perdida (1 = sim)', int(pend and not pend2), 0, not (pend and not pend2))
    medida('recarga', f'mudanças das 2 abas no servidor (fader 0,25, knob 0,75) {cam}', int(cam != (0.25, 0.75)), 0, cam == (0.25, 0.75))


# ======================================================================== NAVEGADOR (CDP, sobre o tests/dash_gestos.py: porta 8799, CDP 9333)
_PAGINA = """(() => { let s = %d >>> 0;   // Math.random COM SEMENTE (ids, sorteios do dash): a mesma rodada se repete
  Math.random = () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  let n = 0; window.prompt = () => 'mk' + (++n); window.confirm = () => true; window.alert = () => {}; window.open = () => null;
  window.__fps = []; let c = 0, t0 = performance.now();   // fps REAL: quadros do requestAnimationFrame por segundo
  const tick = t => { c++; if (t - t0 >= 1000){ window.__fps.push(Math.round(c * 1000 / (t - t0) * 10) / 10); c = 0; t0 = t; } requestAnimationFrame(tick); };
  requestAnimationFrame(tick); })()"""


def nav_boot(semente):
    """o dash dos gestos (dash_gestos.boot: servidor na 8799 com tuning temporário + Chromium sem tela na 9333) com o que um teste
    aleatório NÃO pode alcançar desligado: /quit (mataria o teste), /warp (mexeria no mouse de VERDADE), rede das luzes; e shaders,
    mídia e transições = CÓPIAS numa pasta temporária (rotas de apagar/renomear mexem em arquivo). -> (c, br, tmp, D, pasta)"""
    import dash_gestos as T
    c, br, tmp, _tp = T.boot()
    import dash_server as D
    _NAV_ORIG.update(post=dict(D._POST), dirs={a: getattr(D, a) for a in ('_SHADERS', '_TRANS', '_MEDIA', '_RECIPES')})
    pasta = tempfile.mkdtemp(prefix='prisma-stress-pastas-')
    for d, attr in (('shaders', '_SHADERS'), ('transitions', '_TRANS'), ('media', '_MEDIA')):
        shutil.copytree(os.path.join(ROOT, d), os.path.join(pasta, d), ignore=shutil.ignore_patterns('*.mp4', '*.mov', '__pycache__'))
        setattr(D, attr, os.path.join(pasta, d))
    D._RECIPES = os.path.join(pasta, 'shaders', 'receitas')
    for r in ('/quit', '/warp', '/lights/discover', '/lights/scan'):
        D._POST[r] = lambda raw, path, base: {}
    c.send('Page.addScriptToEvaluateOnNewDocument', source=_PAGINA % semente)
    c.send('Page.setInterceptFileChooserDialog', enabled=True)
    c.send('Performance.enable')
    return c, br, tmp, D, pasta


_NAV_ORIG = {}


def nav_fim(c, br, tmp, pasta):
    import dash_gestos as T
    import dash_server as D
    T.kill_browser(br)
    D.stop()
    if D._grid_save_t is not None:
        D._grid_save_t.cancel()
        D._grid_save_t = None
    D._POST.clear()
    D._POST.update(_NAV_ORIG.get('post') or {})
    for a, v in (_NAV_ORIG.get('dirs') or {}).items():
        setattr(D, a, v)
    D._cfg['tuning_path'] = os.path.join(SRC, 'tuning.py') + '.NAO-GRAVAR'   # nada pendente pode cair no tuning do repo
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(pasta, ignore_errors=True)


def memoria(c):
    """depois de um GC: MB de JS, nós do DOM, ouvintes de evento (CDP Performance.getMetrics)"""
    c.send('HeapProfiler.collectGarbage')
    time.sleep(0.3)
    m = {x['name']: x['value'] for x in c.send('Performance.getMetrics')['metrics']}
    return round(m.get('JSHeapUsedSize', 0) / 1e6, 2), int(m.get('Nodes', 0)), int(m.get('JSEventListeners', 0))


def limpa_dash(c, D, cenas, bancos):
    """volta ao MESMO lugar pra medir memória: fecha menus/roda/popover/gaveta/painel de cenas, apaga cenas e bancos que o teste criou
    e refaz a cena fixa"""
    import dash_gestos as T
    for _ in range(3):
        c.key('Escape')
    c.js("""document.querySelectorAll('.nmenu').forEach(x => x.remove()); closeWheel(); closePop(); if (drawer) openDrawer('');
      document.body.classList.remove('cn-open'); escCancel(); return 1""")
    for s_ in [s_['name'] for s_ in D._read_sets() if not s_.get('all') and s_['name'] not in bancos]:
        post(D, '/set-cmd', {'op': 'del', 'name': s_})
    if D._active_scene_name() not in cenas:
        post(D, '/scene', {'name': cenas[0]})
    for n in [sc['name'] for sc in D._read_scenes() if sc['name'] not in cenas]:
        post(D, '/scene-del', {'name': n})
    time.sleep(1.0)
    T.fixture(c)
    c.js("G6.fit(true); return 1")
    time.sleep(1.5)
    return memoria(c)


def js_erros(c):
    out = [e['params']['exceptionDetails'].get('exception', {}).get('description', '?')[:300]
           for e in c.events if e.get('method') == 'Runtime.exceptionThrown']
    c.events[:] = []
    return out


def t_monkey():
    """MONKEY com SEMENTE (gremlins.js à mão, via CDP): N gestos aleatórios no dash de verdade — clique, 2 cliques, direito, arrasto
    curto (tremido de mão < 8 px) e longo, roda, pinça (Ctrl+roda), teclas (h, g, Enter, Delete, setas, letras, Ctrl+Z/Y, espaço = GO)
    e Esc — com ritmo de gente rápida (30–120 ms entre gestos), metade em cima dos módulos. Mede: erros de JS (0), fps REAL do
    requestAnimationFrame (mediana >= 55), memória do JS / nós do DOM / ouvintes depois de um GC com a MESMA cena no começo e no fim
    (sem crescer), cena posta no ar por um ARRASTO (0: o clique sintético depois de arrastar não pode valer), invariantes da mesa (dash
    e servidor) no fim."""
    import dash_gestos as T
    n_gestos = {'rapido': 300, 'stress': 350, 'soak': 10000}[NIVEL]
    rnd = random.Random(SEMENTE)
    c, br, tmp, D, pasta = nav_boot(SEMENTE)
    poe_no_ar = []   # (t, rota) de todo pedido que põe cena no ar
    for rota in ('/scene', '/cue'):
        f0 = D._POST[rota]

        def f(raw, path, base, f0=f0):
            b = json.loads(raw or b'{}')
            if path == '/scene' or b.get('take'):
                poe_no_ar.append((time.monotonic(), path))
            return f0(raw, path, base)
        D._POST[rota] = f
    erros, fps, arrasto_no_ar, fora, gestos = [], [], [], 0, {}
    try:
        T.v6_open(c)
        for nm in ('c1', 'c2', 'c3', 'c4'):   # cenas e um banco: o painel de cenas aberto em parte do tempo (arrastar pra ordenar NÃO põe no ar)
            post(D, '/scene-new', {'name': nm})
        post(D, '/set-cmd', {'op': 'new', 'name': 'mk'})
        for nm in ('c1', 'c2', 'c3'):
            post(D, '/set-cmd', {'op': 'add', 'name': 'mk', 'scene': nm})
        time.sleep(1.0)
        js_erros(c)
        cenas0, bancos0 = [sc['name'] for sc in D._read_scenes()], [s_['name'] for s_ in D._read_sets() if not s_.get('all')]
        m0 = memoria(c)
        cps = []   # pontos de controle: 1/3, 2/3 e o fim, sempre no MESMO lugar (limpa_dash)
        c.js("window.__fps = []; return 1")
        t0 = time.time()
        for k in range(n_gestos):
            g = rnd.choices(['clique', 'duplo', 'direito', 'curto', 'longo', 'roda', 'pinca', 'tecla', 'esc'],
                            [22, 8, 10, 8, 14, 10, 5, 15, 8])[0]
            n0 = len(poe_no_ar)   # (antes do arrasto de cena, que acontece na escolha do alvo)
            if 50 <= k % 100 < 80:   # o painel de cenas aberto em 30 de cada 100 gestos (pelo botão de verdade)
                c.js("if (!document.body.classList.contains('cn-open')) document.getElementById('cn-btn').click(); return 1")
            alvo = c.js("""const r = document.getElementById('gcv').getBoundingClientRect(), ns = (G6 && G6.scene ? G6.scene.nodes : []).map(n => {
                const a = G6.scr(n.x, n.y), b = G6.scr(n.x + n.w, n.y + n.h); return [a[0], a[1], b[0], b[1]]; })
                .filter(q => q[2] > r.left && q[0] < r.right && q[3] > r.top && q[1] < r.bottom);
              const ps = document.body.classList.contains('cn-open') ? [...document.querySelectorAll('.pad[data-sc]')].map(e => e.getBoundingClientRect())
                .filter(b => b.width > 4 && b.height > 4).map(b => [b.left, b.top, b.right, b.bottom]) : [];
              return [r.left, r.top, r.right, r.bottom, innerWidth, innerHeight, ns, ps]""")
            L, Tp, R, B, W, H, ns, ps = alvo
            u = rnd.random()
            if ps and rnd.random() < 0.4:   # numa cena da lista (clique = PRÓXIMA, 2 cliques = no ar, arrastar = ordem)
                q = rnd.choice(ps)
                x, y = rnd.uniform(q[0] + 2, q[2] - 2), rnd.uniform(q[1] + 2, q[3] - 2)
                if g == 'longo':   # arrastar uma cena até outra
                    q2 = rnd.choice(ps)
                    c.drag([(x, y), (x, y + 12), (rnd.uniform(q2[0] + 2, q2[2] - 2), rnd.uniform(q2[1] + 2, q2[3] - 2))])
                    g = 'longo_cena'
            elif u < 0.55 and ns:
                q = rnd.choice(ns)
                x, y = rnd.uniform(max(q[0], L), min(q[2], R)), rnd.uniform(max(q[1], Tp), min(q[3], B))
            elif u < 0.85:
                x, y = rnd.uniform(L + 4, R - 4), rnd.uniform(Tp + 4, B - 4)
            else:
                x, y = rnd.uniform(4, W - 4), rnd.uniform(4, H - 4)
            gestos[g] = gestos.get(g, 0) + 1
            if g == 'longo_cena':
                pass
            elif g == 'clique':
                c.click(x, y)
            elif g == 'duplo':
                c.click(x, y)
                c.click(x, y, clicks=2)
            elif g == 'direito':
                c.click(x, y, button='right')
            elif g == 'curto':
                c.drag([(x, y), (x + rnd.uniform(-6, 6), y + rnd.uniform(-6, 6))])
            elif g == 'longo':
                c.drag([(x, y), (x + rnd.uniform(-300, 300), y + rnd.uniform(-200, 200)), (rnd.uniform(L, R), rnd.uniform(Tp, B))])
            elif g in ('roda', 'pinca'):
                c.send('Input.dispatchMouseEvent', type='mouseWheel', x=x, y=y, deltaX=rnd.uniform(-60, 60), deltaY=rnd.uniform(-240, 240),
                       modifiers=2 if g == 'pinca' else 0)
            elif g == 'tecla':
                kk = rnd.choice(['h', 'g', 'Enter', 'Delete', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', ' ', 'z', 'y', 'a', 'm', '3', 'f'])
                mods = 2 if kk in ('z', 'y', 'f') and rnd.random() < 0.6 else 0
                code = {'Enter': 'Enter', ' ': 'Space', 'ArrowLeft': 'ArrowLeft', 'ArrowRight': 'ArrowRight', 'ArrowUp': 'ArrowUp',
                        'ArrowDown': 'ArrowDown', 'Delete': 'Delete'}.get(kk, ('Digit' if kk.isdigit() else 'Key') + kk.upper())
                vk = {'Enter': 13, ' ': 32, 'ArrowLeft': 37, 'ArrowUp': 38, 'ArrowRight': 39, 'ArrowDown': 40, 'Delete': 46}.get(kk) or ord(kk.upper())
                for tp in ('keyDown', 'keyUp'):
                    c.send('Input.dispatchKeyEvent', type=tp, key=kk, code=code, windowsVirtualKeyCode=vk, modifiers=mods,
                           **({'text': kk} if tp == 'keyDown' and len(kk) == 1 and not mods else {}))
            else:
                c.key('Escape')
            time.sleep(rnd.uniform(0.03, 0.12))
            if g in ('curto', 'longo', 'longo_cena'):
                time.sleep(0.35)   # o clique sintético de depois do arrasto e o pedido que ele faria
                arrasto_no_ar += [(k, g, r_) for _t, r_ in poe_no_ar[n0:]]
            if k + 1 in (n_gestos // 3, 2 * n_gestos // 3):
                fps += c.js("const f = window.__fps; window.__fps = []; return f") or []
                cps.append(limpa_dash(c, D, cenas0, bancos0))
                c.js("window.__fps = []; return 1")
            if k % 50 == 49:
                erros += js_erros(c)
                c.key('Escape')
                c.key('Escape')
                if c.js("return location.pathname") not in ('/v6', '/'):
                    fora += 1
                    T.v6_open(c)
        dt = time.time() - t0
        fps += c.js("return window.__fps") or []
        erros += js_erros(c)
        inv = c.js("return typeof invariants === 'function' ? invariants(invState()) : []")
        hits = list(D._inv['hits'])
        D._inv['hits'][:] = []
        cps.append(limpa_dash(c, D, cenas0, bancos0))
        m1 = cps[-1]
        erros += js_erros(c)
    finally:
        nav_fim(c, br, tmp, pasta)
    fs = sorted(fps)
    med = fs[len(fs) // 2] if fs else 0
    p5 = fs[len(fs) // 20] if fs else 0
    print(f'      monkey: {n_gestos} gestos em {dt:.0f} s ({gestos}), semente {SEMENTE}; fps mediana {med}, p5 {p5}, min {fs[0] if fs else 0}; '
          f'memória no começo {m0}, nos pontos de controle {cps} (MB JS, nós, ouvintes); {len(poe_no_ar)} pedidos de cena no ar; '
          f'{fora} vezes fora do /v6', flush=True)
    m0 = cps[0]   # o 1o ponto de controle (painéis que só nascem na 1a abertura já nasceram): daí pro fim não pode crescer
    for e in erros[:3]:
        print('      erro de JS:', e[:300], flush=True)
    medida('monkey', 'erros de JS', len(erros), 0, not erros)
    medida('monkey', 'fps REAL (rAF), mediana', med, '>= 55', med >= 55)
    medida('monkey', 'memória do JS no fim (MB; limite = 1o ponto de controle +25% +2)', m1[0], f'<= {round(m0[0] * 1.25 + 2, 1)}', m1[0] <= m0[0] * 1.25 + 2)
    medida('monkey', 'nós do DOM no fim (limite = 1o ponto de controle +5% +60)', m1[1], f'<= {int(m0[1] * 1.05 + 60)}', m1[1] <= m0[1] * 1.05 + 60)
    medida('monkey', 'ouvintes de evento no fim (limite = 1o ponto +5% +30)', m1[2], f'<= {int(m0[2] * 1.05 + 30)}', m1[2] <= m0[2] * 1.05 + 30)
    medida('monkey', f'cena posta no AR por um arrasto {arrasto_no_ar[:3]}', len(arrasto_no_ar), 0, not arrasto_no_ar)
    medida('monkey', 'gestos em cima das cenas (precisa > 0 pro teste do arrasto valer)', gestos.get('longo_cena', 0) + len(poe_no_ar), '> 0',
           gestos.get('longo_cena', 0) + len(poe_no_ar) > 0)
    medida('monkey', f'invariantes da mesa no fim (dash {inv[:2]}, servidor {hits[:2]})', len(inv) + len(hits), 0, not inv and not hits)


def _aba_nova(c0, semente):
    """mais uma aba (um alvo novo no mesmo navegador) com o mesmo roteiro de página (Math.random com OUTRA semente = outro TAB_ID)"""
    import dash_gestos as T
    tid = c0.send('Target.createTarget', url='about:blank', newWindow=True)['targetId']   # janela própria: VISÍVEL (aba de fundo processa a cada 200 ms)
    for _ in range(50):
        pg = next((p for p in json.load(__import__('urllib.request').request.urlopen(f'http://127.0.0.1:{T.CDP_PORT}/json/list', timeout=2))
                   if p.get('id') == tid), None)
        if pg and pg.get('webSocketDebuggerUrl'):
            break
        time.sleep(0.1)
    c = T.CDP(pg['webSocketDebuggerUrl'])
    for m in ('Runtime.enable', 'Page.enable', 'Performance.enable', 'Network.enable'):
        c.send(m)
    c.send('Page.addScriptToEvaluateOnNewDocument', source=_PAGINA % semente)
    c.send('Page.navigate', url=f'http://127.0.0.1:{T.PORT}/v6')
    for _ in range(100):
        time.sleep(0.15)
        try:
            if c.js("return !!(G6 && G6.scene && G6.scene.nodes.length && revBase.ov != null)"):
                break
        except RuntimeError:
            pass
    return c


def _recarrega_servidor():
    """= o hot-reload do native (dash_server.py mudou no disco): importlib.reload + derruba o servidor velho + start de novo (o mesmo
    estado e tuning). Devolve o módulo (o mesmo objeto) com os desligados do nav_boot de novo."""
    import importlib
    import dash_server as D
    st, tun, tp, old = D._state, D._tuning, D._cfg['tuning_path'], D._cfg.get('srv')
    dirs = {a: getattr(D, a) for a in ('_SHADERS', '_TRANS', '_MEDIA', '_RECIPES')}
    importlib.reload(D)
    if old is not None:
        old.shutdown()
        old.server_close()
    import dash_gestos as T
    D.start(st, tun, tp, lambda: True, port=T.PORT, open_browser=False)
    for a, v in dirs.items():
        setattr(D, a, v)
    for r in ('/quit', '/warp', '/lights/discover', '/lights/scan'):
        D._POST[r] = lambda raw, path, base: {}
    return D


_ARRASTA = """const S = %s; clearInterval(window.__arr); window.__last = null;
  window.__arr = setInterval(() => { const v = Math.round((0.5 + 0.45 * Math.sin(performance.now() / 1000 * S.w + S.ph)) * 1000) / 1000;
    if (S.t === 'L'){ const o = lastOverlays.find(x => x.id === S.id); if (!o || !o.layers || !o.layers[0]) return; o.layers[0].opacity = v; sendOverlaysLive(); }
    else { const k = Object.keys(lastBindings).find(k => (lastBindings[k].shaders || []).some(x => x.id === S.id)); if (!k) return;
      const it = lastBindings[k].shaders.find(x => x.id === S.id); it.fx = Object.assign({}, it.fx || {}, { [S.n]: v }); sendBindingsLive(); }
    window.__last = v; }, 40); return 1"""
_SOLTA = """clearInterval(window.__arr); const S = %s;   // soltou: o valor FINAL é o último, gravado (commit)
  if (S.t === 'L'){ const o = lastOverlays.find(x => x.id === S.id); if (o) o.layers[0].opacity = window.__last; sendOverlays(true); }
  else { const k = Object.keys(lastBindings).find(k => (lastBindings[k].shaders || []).some(x => x.id === S.id));
    if (k){ const it = lastBindings[k].shaders.find(x => x.id === S.id); it.fx = Object.assign({}, it.fx || {}, { [S.n]: window.__last }); } sendBindings(true); }
  return window.__last"""


def t_abas():
    """CONCORRÊNCIA DE VERDADE: 5 abas do dash no mesmo servidor, cada uma "arrastando" o SEU controle (fader de uma saída, knobs de
    átomos — dois knobs do MESMO átomo em abas diferentes) a 25 envios/s pela camada de comandos (post → /mesa, revisão, MESCLA),
    por alguns segundos. No meio: a aba 2 perde a rede 2 s (SSE e pedidos caem; o EventSource religa) e o SERVIDOR é recarregado
    (hot-reload: dash_server.py mudou no disco) com a aba 1 arrastando um módulo de verdade (mouse). Depois de soltar: todas as abas
    têm que convergir pra mesa do servidor, o valor FINAL de cada uma estar lá (nenhuma desfez a outra), o módulo arrastado no lugar
    novo, zero erro de JS e invariantes ok (dash e servidor)."""
    import dash_gestos as T
    n_abas, secs = {'rapido': (3, 4), 'stress': (5, 8), 'soak': (5, 60)}[NIVEL]
    c, br, tmp, D, pasta = nav_boot(SEMENTE)
    abas, erros, res = [c], [], {}
    try:
        T.v6_open(c)
        time.sleep(1.0)
        ov, bd = D._current_layers('overlays', 'OVERLAYS'), D._current_bindings()
        outs = [o['id'] for o in ov if o.get('kind') == 'out']
        atoms = [(it['id'], it['file']) for k, b in bd.items() for it in b.get('shaders') or [] if it.get('id') and not k.startswith('~')]
        cont = next(i for i, f in atoms if 'Contornar' in f)
        mat = next(i for i, f in atoms if 'Matiz' in f)
        donos = [{'t': 'L', 'id': outs[0]}, {'t': 'K', 'id': cont, 'n': 'limiar'}, {'t': 'K', 'id': cont, 'n': 'borda'},
                 {'t': 'L', 'id': outs[1]}, {'t': 'K', 'id': mat, 'n': 'giro'}][:n_abas]
        for i in range(1, n_abas):
            abas.append(_aba_nova(c, SEMENTE + i))
        tabs = [a.js("return TAB_ID") for a in abas]
        for i, a in enumerate(abas):
            js_erros(a)
            a.js(_ARRASTA % json.dumps(dict(donos[i], w=1.3 + i * 0.4, ph=i)))
        time.sleep(secs / 2)
        # a aba 2 perde a rede no meio do arrasto
        sem = os.environ.get('ABAS_SEM', '')   # (depuração: ABAS_SEM=rede,reload tira um dos sustos)
        if len(abas) > 1 and 'rede' not in sem:
            abas[1].send('Network.emulateNetworkConditions', offline=True, latency=0, downloadThroughput=-1, uploadThroughput=-1)
        # a aba 1 arrasta um MÓDULO de verdade e o servidor recarrega no meio
        c.send('Page.bringToFront')
        no = c.js("const n = G6.scene.nodes.find(n => n.an && /Matiz/.test(n.an.file)); const p = G6.scr(n.x + n.w / 2, n.y + 12); return [n.key, p[0], p[1]]")
        xy0 = c.js(f"return rowOf({json.dumps(no[0])}).xy")
        rec = []
        c.drag([(no[1], no[2]), (no[1] + 60, no[2] + 20), (no[1] + 140, no[2] + 50)],
               check=lambda i: rec.append(_recarrega_servidor()) if i == 0 and 'reload' not in sem else None)
        D = rec[0] if rec else D
        time.sleep(2.0)
        if len(abas) > 1:
            abas[1].send('Network.emulateNetworkConditions', offline=False, latency=0, downloadThroughput=-1, uploadThroughput=-1)
        time.sleep(secs / 2)
        finais = [a.js(_SOLTA % json.dumps(donos[i])) for i, a in enumerate(abas)]
        xy1 = c.js(f"return rowOf({json.dumps(no[0])}).xy")
        # convergência: toda aba = o servidor
        t0, conv = time.time(), []
        while time.time() - t0 < 8:
            sv = (D._jnorm(D._current_layers('overlays', 'OVERLAYS')), D._jnorm(D._current_bindings()))
            conv = [i for i, a in enumerate(abas) if (D._jnorm(a.js("return lastOverlays")), D._jnorm(a.js("return lastBindings"))) != sv]
            if not conv:
                break
            time.sleep(0.4)
        res['conv_s'] = round(time.time() - t0, 1)
        # o valor final de cada aba está no servidor
        ov, bd = D._current_layers('overlays', 'OVERLAYS'), D._current_bindings()
        perdidos = []
        for i, d in enumerate(donos):
            if d['t'] == 'L':
                v = next((o['layers'][0].get('opacity', 1.0) for o in ov if o.get('id') == d['id']), None)
            else:
                it = next((x for b in bd.values() for x in b.get('shaders') or [] if x.get('id') == d['id']), {})
                v = (it.get('fx') or {}).get(d['n'])
            if v is None or abs(v - finais[i]) > 1e-3:
                perdidos.append((i + 1, finais[i], v))
        xy_sv = next((o.get('xy') for o in ov if dash_gestos_key(o) == no[0]), None)
        for a in abas:
            erros += js_erros(a)
        inv = [x for a in abas for x in (a.js("return typeof invariants === 'function' ? invariants(invState()) : []") or [])]
        hits = list(D._inv['hits'])
        D._inv['hits'][:] = []
        res.update(rev=D.rev_now(), revMine=[a.js("return revMine") for a in abas])
    finally:
        for a in abas[1:]:
            try:
                a.s.close()
            except OSError:
                pass
        nav_fim(c, br, tmp, pasta)
    print(f"      abas: {n_abas} abas ({len(set(tabs))} ids), {secs} s arrastando; convergiram em {res.get('conv_s')} s; revisão do servidor "
          f"{res.get('rev')}, a das abas {res.get('revMine')}; módulo {xy0} -> aba {xy1}, servidor {xy_sv}", flush=True)
    for e in erros[:3]:
        print('      erro de JS:', e[:300], flush=True)
    medida('abas', f'abas que NÃO convergiram pra mesa do servidor em 8 s {conv}', len(conv), 0, not conv)
    medida('abas', f'valores finais PERDIDOS (aba, dela, servidor) {perdidos}', len(perdidos), 0, not perdidos)
    medida('abas', 'módulo arrastado durante o hot-reload fora do lugar (1 = sim)', int(xy_sv != xy1 or xy1 == xy0), 0, xy_sv == xy1 and xy1 != xy0)
    medida('abas', 'erros de JS', len(erros), 0, not erros)
    medida('abas', f'invariantes (dash {inv[:2]}, servidor {hits[:2]})', len(inv) + len(hits), 0, not inv and not hits)


_MIDI_FALSO = """window._sent = []; window._posts = []; const F = window.fetch;   // o MIDI Mix de mentira + quem conta os pedidos
  window.fetch = (u, o) => { if (o && o.method === 'POST') window._posts.push([performance.now(), String(u)]); return F(u, o); };
  MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]),
    outputs: new Map([['o', { name: 'MIDI Mix MIDI 1', send: m => window._sent.push([performance.now(), ...m]) }]]), onstatechange: null };
  MIDI.takeover = false; MIDI.pick = {};
  const ks = Object.keys(CTRL).filter(k => CTRL[k].kind === 'cont' && CTRL[k].get && CTRL[k].set && !/master|black|fxamt/.test(k)).slice(0, 8);
  ks.forEach((id, i) => { midiLayerMap(midiLayer(id), true)['cc/1/' + (16 + i)] = id; });
  midiLayerMap('global', true)['sendall/0/0'] = 'cue:go'; midiLayerMap('global', true)['note/1/25'] = 'set:prev'; midiLayerMap('global', true)['note/1/26'] = 'set:next';
  saveMidi(); midiLeds(true); return ks"""


def t_midi():
    """MIDI MARTELADO (o AKAI MIDI Mix de mentira, pela mesma entrada do aparelho: midiMsg): (1) FLOOD de ~1000 CC/s em 8 knobs mapeados
    por alguns segundos (girar tudo ao mesmo tempo); (2) rajadas de SEND ALL (24 CCs em 5 ms = o aparelho despejando) a cada 100–600 ms;
    (3) BANK ◀ ▶ e REC ARM 1–8 martelados (50 toques/s). Mede: erros de JS (0), pedidos ao servidor por segundo (o dash junta: <= 120/s),
    fps real durante o flood, LEDs mandados por segundo (só o que muda: <= 25 por botão mapeado), GO por rajada (<= 1: a rajada vira UM
    botão e o GO duplo segura), o valor FINAL de cada knob = o último CC (no dash e no servidor), banco ativo = o esperado pelos toques,
    o mapa sem lixo e invariantes ok."""
    import dash_gestos as T
    secs = {'rapido': 2, 'stress': 5, 'soak': 60}[NIVEL]
    rnd = random.Random(SEMENTE)
    c, br, tmp, D, pasta = nav_boot(SEMENTE)
    gos = []
    f0 = D._POST['/cue']

    def cue(raw, path, base):
        b = json.loads(raw or b'{}')
        out = f0(raw, path, base)
        if b.get('take'):
            gos.append((time.monotonic(), out.get('went') if isinstance(out, dict) else None))
        return out
    D._POST['/cue'] = cue
    erros, r = [], {}
    try:
        T.v6_open(c)
        for nm in ('m1', 'm2', 'm3'):   # 3 cenas e 2 bancos pro BANK e o REC ARM terem onde andar
            post(D, '/scene-new', {'name': nm})
        post(D, '/set-cmd', {'op': 'new', 'name': 'b1'})
        post(D, '/set-cmd', {'op': 'add', 'name': 'b1', 'scene': 'm2'})
        post(D, '/set-cmd', {'op': 'new', 'name': 'b2'})
        post(D, '/set-cmd', {'op': 'select', 'name': 'todas'})
        time.sleep(1.5)
        js_erros(c)
        ks = c.js(_MIDI_FALSO)
        assert len(ks) >= 4, f'poucos controles pra mapear: {ks}'
        n_map0 = c.js("return JSON.stringify([MIDI.map, MIDI.sets, MIDI.scenes]).length")
        # (1) FLOOD: 10 CCs a cada 10 ms (1000/s), valores andando, nos knobs mapeados
        c.js("window.__fps = []; window._posts = []; window._sent = []; return 1")
        ult = c.js("""const N = %d, S = %d; return new Promise(ok => { let k = 0; const last = {}; const t0 = performance.now();
            const it = setInterval(() => { const want = Math.round((performance.now() - t0) * 1.0) - k;   // 1000/s: alcança o relógio a cada volta
              for (let j = 0; j < want; j++){ const cc = 16 + (k + j) %% N, v = ((k + j) * 7) %% 128; midiMsg({ data: [0xB0, cc, v] }); last[cc] = v; }
              k += Math.max(0, want); if (performance.now() - t0 > S * 1000){ clearInterval(it); ok([k, performance.now() - t0, last]); } }, 20); })""" % (len(ks), secs))
        n_cc, ms, last = ult
        time.sleep(0.8)   # o commit (300 ms parado) e o SSE
        r['cc_s'] = round(n_cc / ms * 1000)
        posts = c.js("return window._posts.map(p => p[0])")
        r['posts_s'] = max([sum(1 for t in posts if a <= t < a + 1000) for a in posts] or [0])
        fps = sorted(c.js("return window.__fps") or [0])
        r['fps_med'] = fps[len(fps) // 2]
        sent = c.js("return window._sent.map(m => m[0])")
        r['led_s'] = max([sum(1 for t in sent if a <= t < a + 1000) for a in sent] or [0])
        n_note = c.js("return Object.keys(midiMap()).filter(k => k.startsWith('note/')).length")
        vals = c.js("return %s.map(id => Math.round(CTRL[id].get() * 127))" % json.dumps(ks))
        r['knob_errado'] = [(ks[i], vals[i], last.get(str(16 + i))) for i in range(len(ks))
                            if last.get(str(16 + i)) is not None and abs(vals[i] - last[str(16 + i)]) > 1]
        # (fase 6) controle com PISO (var:dist: >= 0,05 = 6/127) nao fica no CC 0 — o esperado e' o que o PROPRIO controle faz com o
        # ultimo CC (aplicado e desfeito); diferente disso = CC perdido. (O ultimo CC de cada knob depende do relogio: maquina lenta muda.)
        r['knob_errado'] = [(k, v, cc) for k, v, cc in r['knob_errado'] if c.js(
            "const C = CTRL[%s], g0 = C.get(); C.set(%d / 127); const g = Math.round(C.get() * 127); C.set(g0); return g" % (json.dumps(k), cc)) != v]
        # (2) SEND ALL: rajadas de 24 CCs em ~5 ms, espaçadas 100–600 ms; com uma PRÓXIMA marcada
        post(D, '/cue', {'name': 'm2'})
        espacos = [rnd.choice([0.1, 0.2, 0.6, 0.6]) for _ in range({'rapido': 6, 'stress': 16, 'soak': 100}[NIVEL])]
        gos[:] = []
        t_raj = []
        for e in espacos:
            t_raj.append(time.monotonic())
            c.js("for (let i = 0; i < 24; i++) midiMsg({ data: [0xB0, 16 + i, 64] }); return 1")
            time.sleep(e)
        time.sleep(0.6)
        valem = 1 + sum(1 for a, b in zip(t_raj, t_raj[1:]) if b - a > 0.5) if t_raj else 0   # rajadas a mais de 0,5 s da anterior
        r['go'] = len([g for g in gos if g[1]])
        r['go_esperado'] = valem
        # (3) BANK e REC ARM martelados
        bancos0 = D._active_set_name()
        ordem = [s['name'] for s in D._read_sets()]
        n_dir = c.js("""return new Promise(ok => { let d = 0, k = 0; const it = setInterval(() => { const n = k %% 3 ? 26 : 25; d += n === 26 ? 1 : -1;
            midiMsg({ data: [0x90, n, 127] }); midiMsg({ data: [0x80, n, 0] });
            const rec = [3, 6, 9, 12, 15, 18, 21, 24][k %% 8]; midiMsg({ data: [0x90, rec, 127] }); midiMsg({ data: [0x80, rec, 0] });
            if (++k >= %d){ clearInterval(it); ok(d); } }, 20); })""" % ({'rapido': 60, 'stress': 150, 'soak': 2000}[NIVEL]))
        time.sleep(2.0)
        esperado = ordem[(ordem.index(bancos0) + n_dir) % len(ordem)]
        r['banco'] = (D._active_set_name(), esperado)
        r['banco_dash'] = c.js("return (lastSets.find(s => s.on) || {}).name || activeSet") if c.js("return typeof lastSets !== 'undefined'") else None
        lixo = c.js(r"""const ok = k => /^(cc|note)\/\d+\/\d+$|^sendall\/0\/0$/.test(k); let n = 0;
            for (const L of [MIDI.map, ...Object.values(MIDI.sets), ...Object.values(MIDI.scenes)]) for (const [k, v] of Object.entries(L || {})) if (!ok(k) || typeof v !== 'string' || !v) n++;
            return n""")
        r['mapa'] = (n_map0, c.js("return JSON.stringify([MIDI.map, MIDI.sets, MIDI.scenes]).length"))
        erros += js_erros(c)
        inv = c.js("return typeof invariants === 'function' ? invariants(invState()) : []")
        hits = list(D._inv['hits'])
        D._inv['hits'][:] = []
        sv_ok = D._jnorm(c.js("return lastBindings")) == D._jnorm(D._current_bindings())
    finally:
        nav_fim(c, br, tmp, pasta)
    print(f"      midi: {r.get('cc_s')} CC/s por {secs} s em {len(ks)} knobs; {r.get('posts_s')} pedidos/s no pico; fps mediana {r.get('fps_med')}; "
          f"LEDs {r.get('led_s')}/s no pico ({n_note} botões mapeados); GO {r.get('go')} (esperado {r.get('go_esperado')} de "
          f"{len(espacos)} rajadas); banco {r.get('banco')}; mapa {r.get('mapa')} bytes", flush=True)
    for e in erros[:3]:
        print('      erro de JS:', e[:300], flush=True)
    medida('midi', 'erros de JS', len(erros), 0, not erros)
    medida('midi', 'CC/s processados (o flood, 1000/s pedidos)', r.get('cc_s'), '>= 900', (r.get('cc_s') or 0) >= 900)
    medida('midi', 'pedidos ao servidor por segundo no pico', r.get('posts_s'), '<= 120', (r.get('posts_s') or 0) <= 120)
    medida('midi', 'fps REAL durante o flood (mediana)', r.get('fps_med'), '>= 55', (r.get('fps_med') or 0) >= 55)
    medida('midi', 'LEDs mandados por segundo no pico', r.get('led_s'), f'<= {25 * max(1, n_note)}', (r.get('led_s') or 0) <= 25 * max(1, n_note))
    medida('midi', f"knobs que NÃO ficaram no último CC {r.get('knob_errado')}", len(r.get('knob_errado') or []), 0, not r.get('knob_errado'))
    medida('midi', 'GO a mais que as rajadas de SEND ALL separadas (> 0,5 s)', (r.get('go') or 0) - (r.get('go_esperado') or 0), 0,
           r.get('go') == r.get('go_esperado'))
    medida('midi', f"banco ativo depois de BANK martelado (servidor, esperado) {r.get('banco')}", int(r['banco'][0] != r['banco'][1]), 0,
           r['banco'][0] == r['banco'][1])
    medida('midi', 'entradas com lixo no mapa do MIDI', lixo, 0, lixo == 0)
    medida('midi', 'pilhas do dash = as do servidor no fim (1 = sim)', int(sv_ok), 1, sv_ok)
    medida('midi', f'invariantes (dash {inv[:2]}, servidor {hits[:2]})', len(inv) + len(hits), 0, not inv and not hits)


_ATOMOS_ESCALA = ['Matiz', 'Contornar', 'Desfocar', 'Onda', 'Paleta', 'Polar', 'Brilhar', 'Fatias', 'Niveis', 'Pontos', 'Listras', 'Grao']


def show_grande(rnd, n_nos=150, n_alt=40, n_cenas=200, n_bancos=50):
    """(overlays, bindings, cenas, bancos) de um show GRANDE e válido: fontes, átomos em árvore (cada um lê um anterior), misturas
    com 2–4 entradas, saídas; alteradores (~ctl) cada um seguido por 1–2 knobs (o MESMO movimento: mesmo id e receita); a cena
    'grande' = essa mesa, as outras pequenas (fonte -> 3 átomos -> saída) e bancos com 4–20 cenas."""
    import dash_data
    ov, bd, ids = [], {}, []
    n_src, n_mix, n_out = 20, 15, 5
    n_at = n_nos - n_src - n_mix - n_out
    xy = lambda i: [(i % 15) * 430, (i // 15) * 320]
    srcs = [SRC_CAM, SRC_TELA, 'default/2026-09-2601-34-33.mp4', SRC_IMG]
    for i in range(n_src):
        f = srcs[i % len(srcs)]
        o = {'file': f, 'opacity': 1.0, 'id': f'e{i}', 'xy': xy(len(ov))}
        if i >= len(srcs):
            o['dup'] = i // len(srcs) + 1
        ov.append(o)
        bd[dash_data.node_key(o)] = {'shaders': [], 'fx': {}}
        ids.append(o['id'])
    knobs = []
    for i in range(n_at):
        ref = rnd.choice(ids)
        same = [r for r in ov if r.get('file') == '@' + ref]
        o = {'file': '@' + ref, 'opacity': 1.0, 'id': f'a{i}', 'xy': xy(len(ov))}
        if same:
            o['dup'] = max(int(r.get('dup') or 1) for r in same) + 1
        ov.append(o)
        frag = f'presets/atomos/{rnd.choice(_ATOMOS_ESCALA)}.frag'
        it = {'file': frag, 'opacity': 1.0, 'in': 'chain', 'id': f'k{i}', 'fx': {'forca': round(rnd.random(), 3)}}
        bd[dash_data.node_key(o)] = {'shaders': [it], 'fx': {}}
        knobs.append(it)
        ids.append(o['id'])
    for i in range(n_mix):
        ov.append({'kind': 'mix', 'id': f'm{i}', 'jacks': 4, 'xy': xy(len(ov)),
                   'layers': [{'from': '@' + r, 'slot': j} for j, r in enumerate(rnd.sample(ids, rnd.randint(2, 4)))]})
    for i in range(n_out):
        ov.append({'kind': 'out', 'id': f'o{i}', 'n': i + 1, 'nome': f'saída {i + 1}', 'xy': xy(len(ov)),
                   'layers': [{'from': '@' + rnd.choice([f'm{j}' for j in range(n_mix)])}]})
    ctl = []
    for i in range(n_alt):
        sig = {'b': ['lfo'], 'lfo': {'f': rnd.choice(['sin', 'tri', 'saw']), 'r': rnd.choice([1.0, 2.0, 4.0, 8.0]), 'ph': 0.0}, 'modo': 'loop', 'id': f'c{i}'}
        ctl.append({'file': 'ctl', 'opacity': 1.0, 'id': f'c{i}', 'xy': [i * 200, -400], 'mod': {'sinal': sig}})
        for it in rnd.sample(knobs, rnd.randint(1, 2)):
            it.setdefault('mod', {})['forca'] = dict(sig, lo=0.1, hi=0.9)
    bd['~ctl'] = {'shaders': ctl, 'fx': {}}
    cenas = [{'name': 'grande', 'key': '', 'transition': '', 'selected': SRC_CAM, 'sources': ov, 'bindings': bd}]
    for i in range(n_cenas - 1):
        f = srcs[i % len(srcs)]
        pov = [{'kind': 'out', 'id': 'o1', 'n': 1, 'nome': 'saída 1', 'layers': [{'from': '@p3'}], 'xy': [1700, 100]},
               {'file': f, 'opacity': 1.0, 'id': 'p0', 'xy': [0, 100]}] + \
              [{'file': f'@p{j}', 'opacity': 1.0, 'id': f'p{j + 1}', 'xy': [430 * (j + 1), 100]} for j in range(3)]
        pbd = {f: {'shaders': [], 'fx': {}}}
        for j in range(3):
            pbd[f'@p{j}'] = {'shaders': [{'file': f'presets/atomos/{rnd.choice(_ATOMOS_ESCALA)}.frag', 'opacity': 1.0, 'in': 'chain',
                                          'id': f'q{j}', 'fx': {'forca': round(rnd.random(), 3)}}], 'fx': {}}
        cenas.append({'name': f'cena {i + 1:03d}', 'key': '', 'transition': '', 'selected': f, 'sources': pov, 'bindings': pbd})
    nomes = [c_['name'] for c_ in cenas]
    bancos = [{'name': f'banco {i + 1:02d}', 'scenes': rnd.sample(nomes, rnd.randint(4, 20))} for i in range(n_bancos)]
    bancos[0]['scenes'] = ['grande', 'cena 001'] + [n for n in bancos[0]['scenes'] if n not in ('grande', 'cena 001')]
    return ov, bd, cenas, bancos


def t_escala():
    """ESCALA: um show grande — 150 nós (20 fontes, 110 átomos em árvore, 15 misturas, 5 saídas), 40 alteradores ligados a knobs,
    200 cenas, 50 bancos — montado pelas funções do servidor. Mede no SERVIDOR: tamanho do tuning.py, ms pra gravar as cenas (o
    auto-save), ms pra trocar de cena, KB e ms do pacote do SSE; no DASH (Chromium sem tela, sem GPU): ms pra abrir até o canvas ter os
    150, fps real parado / andando (a câmera) / arrastando um módulo, ms do quadro do canvas, ms pra trocar de cena até o canvas mostrar
    a nova, ms pra abrir o painel de cenas com 200 cenas e 50 bancos, memória do JS, invariantes."""
    import dash_gestos as T
    import medir_dash as M
    rnd = random.Random(SEMENTE)
    c, br, tmp, D, pasta = nav_boot(SEMENTE)
    r = {}
    try:
        ov, bd, cenas, bancos = show_grande(rnd)
        bad = __import__('dash_data').invariants({'overlays': ov, 'bindings': bd})
        assert not bad, f'o show grande do teste nasceu torto: {bad[:3]}'
        with D._trava_show():
            D._write_show(cenas, 'grande', bancos, 'banco 01')
            D.apply_scene('grande')
        tp = D._cfg['tuning_path']
        r['tuning_kb'] = round(os.path.getsize(tp) / 1024)
        t0 = time.perf_counter()
        for k in range(5):   # o AUTO-SAVE da cena no ar (cada gesto que grava): mesa + SCENES (200 cenas)
            D._state['bindings']['~ctl']['shaders'][0]['xy'] = [k, -400]
            D._grava_mesa()
            D.save_active_scene()
        r['gravar_ms'] = round((time.perf_counter() - t0) / 5 * 1000, 1)
        t0 = time.perf_counter()
        D.apply_scene('cena 001')
        D.apply_scene('grande')
        r['trocar_srv_ms'] = round((time.perf_counter() - t0) / 2 * 1000, 1)
        t0 = time.perf_counter()
        pl = json.dumps(D._payload())
        r['sse_ms'], r['sse_kb'] = round((time.perf_counter() - t0) * 1000, 1), round(len(pl) / 1024)
        # o DASH
        c.send('Emulation.setDeviceMetricsOverride', width=1366, height=768, deviceScaleFactor=1, mobile=False)
        t0 = time.time()
        c.send('Page.navigate', url=f'http://127.0.0.1:{T.PORT}/v6')
        for _ in range(400):
            time.sleep(0.05)
            try:
                if c.js("return !!(G6 && G6.scene && G6.scene.nodes.length >= 150)"):
                    break
            except RuntimeError:
                pass
        r['abrir_ms'] = round((time.time() - t0) * 1000)
        r['nos'] = c.js("return G6.scene.nodes.length")
        time.sleep(1.5)
        js_erros(c)
        c.js("G6.fit(true); return 1")
        time.sleep(0.5)
        r['tudo_fps'], r['tudo_ms'] = M.fps_ms(c, 3, False)   # os 150 à vista (de longe)
        c.js("G6.frameBox(0, 0, 9 * 430 - 60, 5 * 320 - 60); return 1")   # a vista de TRABALHO: ~45 módulos (9 x 5 da grade)
        time.sleep(0.8)
        r['vista'] = c.js("return G6.stats ? G6.stats.vista : 0")
        r['parado_fps'], r['parado_ms'] = M.fps_ms(c, 3, False)
        r['andando_fps'], r['andando_ms'] = M.fps_ms(c, 3, True)
        # arrastar um módulo de verdade (mouse), medindo o fps no meio
        c.js("const n = G6.scene.nodes.find(n => n.an); G6.frameBox(n.x - 200, n.y - 200, n.x + n.w + 600, n.y + n.h + 400); return 1")
        time.sleep(0.6)
        p = c.js("const n = G6.scene.nodes.find(n => n.an); const q = G6.scr(n.x + n.w / 2, n.y + 12); return q")
        c.js("window.__fps = []; return 1")
        c.drag([(p[0], p[1])] + [(p[0] + 30 * k, p[1] + 10 * (k % 3)) for k in range(1, 40)])
        time.sleep(1.1)
        fa = c.js("return window.__fps") or [0]
        r['arrastando_fps'] = min(fa) if fa else 0
        # trocar de cena (o GO de verdade) até o canvas mostrar a nova
        r['trocar_ms'] = []
        for alvo, n in (('cena 001', 5), ('grande', 150)):
            ms = c.js("""const t0 = performance.now(); goScene(%s); return new Promise(ok => { const f = () => {
                  if (G6.scene.nodes.length === %d && activeScene === %s) ok(Math.round(performance.now() - t0));
                  else if (performance.now() - t0 > 8000) ok(-1); else requestAnimationFrame(f); }; f(); })""" % (json.dumps(alvo), n, json.dumps(alvo)))
            r['trocar_ms'].append(ms)
            time.sleep(0.8)
        # o painel de cenas com 200 cenas e 50 bancos
        r['painel_ms'] = c.js("""const t0 = performance.now(); document.getElementById('cn-btn').click();
            return new Promise(ok => { const f = () => { if (document.querySelectorAll('.pad[data-sc]').length) ok(Math.round(performance.now() - t0));
              else if (performance.now() - t0 > 5000) ok(-1); else requestAnimationFrame(f); }; f(); })""")
        time.sleep(0.5)
        r['painel_fps'] = M.fps_ms(c, 2, False)[0]
        c.js("document.body.classList.remove('cn-open'); return 1")
        r['heap_mb'] = memoria(c)[0]
        erros = js_erros(c)
        inv = c.js("return typeof invariants === 'function' ? invariants(invState()) : []")
        hits = list(D._inv['hits'])
        D._inv['hits'][:] = []
    finally:
        nav_fim(c, br, tmp, pasta)
    print(f"      escala: {r.get('nos')} nós no canvas, tuning.py {r.get('tuning_kb')} KB; servidor: gravar {r.get('gravar_ms')} ms, trocar "
          f"{r.get('trocar_srv_ms')} ms, SSE {r.get('sse_kb')} KB em {r.get('sse_ms')} ms; dash: abrir {r.get('abrir_ms')} ms, fps com os 150 à "
          f"vista {r.get('tudo_fps')} ({r.get('tudo_ms')} ms de JS), com {r.get('vista')} à vista parado "
          f"{r.get('parado_fps')} ({r.get('parado_ms')} ms), andando {r.get('andando_fps')} ({r.get('andando_ms')} ms), arrastando (mín) "
          f"{r.get('arrastando_fps')}, trocar {r.get('trocar_ms')} ms, painel de cenas {r.get('painel_ms')} ms ({r.get('painel_fps')} fps), "
          f"heap {r.get('heap_mb')} MB", flush=True)
    for e in erros[:3]:
        print('      erro de JS:', e[:300], flush=True)
    medida('escala', 'nós no canvas', r.get('nos'), 150, r.get('nos') == 150)
    medida('escala', 'gravar a cena no ar com 200 cenas (ms, auto-save)', r.get('gravar_ms'), '<= 150', (r.get('gravar_ms') or 1e9) <= 150)
    medida('escala', 'pacote do SSE (KB)', r.get('sse_kb'), '<= 1024', (r.get('sse_kb') or 1e9) <= 1024)
    medida('escala', 'abrir o dash até o canvas ter os 150 (ms)', r.get('abrir_ms'), '<= 6000', (r.get('abrir_ms') or 1e9) <= 6000)
    # (Chromium sem tela = pintura em SOFTWARE: 77% do quadro fica FORA do JS — perfil da fase 5. O fps cai com o que está à vista
    # (um show de 40 módulos: 55 fps; de 60: 41) e, num show de 150, também o JS do quadro cresce (3,5 -> 11,6 ms: cabos, sprites,
    # controles, alteradores; sem um ponto quente só). Estes limites são TRAVA CONTRA PIORA neste navegador (os números de 2026-12-05
    # com margem); o número de verdade se mede no app, com GPU — DECISÃO DO USUÁRIO antes de otimizar.)
    medida('escala', f"fps REAL parado com {r.get('vista')} módulos à vista (trava; era 22,9)", r.get('parado_fps'), '>= 18', (r.get('parado_fps') or 0) >= 18)
    medida('escala', 'ms de JS por quadro na vista de trabalho (a parte do dash; era 11,6)', r.get('parado_ms'), '<= 16', (r.get('parado_ms') or 99) <= 16)
    medida('escala', 'fps REAL com a câmera andando (trava; era 14,7)', r.get('andando_fps'), '>= 10', (r.get('andando_fps') or 0) >= 10)
    medida('escala', 'fps REAL com os 150 à vista (trava; era 20,5)', r.get('tudo_fps'), '>= 15', (r.get('tudo_fps') or 0) >= 15)
    medida('escala', 'fps REAL arrastando um módulo, o pior segundo (trava; era 39,7)', r.get('arrastando_fps'), '>= 30', (r.get('arrastando_fps') or 0) >= 30)
    medida('escala', 'trocar de cena até o canvas mostrar (ms, pior)', max(r.get('trocar_ms') or [1e9]), '<= 1500',
           -1 not in (r.get('trocar_ms') or [-1]) and max(r.get('trocar_ms') or [1e9]) <= 1500)
    medida('escala', 'abrir o painel de cenas com 200 cenas / 50 bancos (ms)', r.get('painel_ms'), '<= 500', 0 <= (r.get('painel_ms') or -1) <= 500)
    medida('escala', 'erros de JS', len(erros), 0, not erros)
    medida('escala', f'invariantes (dash {inv[:2]}, servidor {hits[:2]})', len(inv) + len(hits), 0, not inv and not hits)


# ======================================================================== MOTOR (o native numa CÓPIA: o modelo é o tests/escurece_motor.py)
MOTOR_PORT = 8795


def _cena_motor(nome, fonte, atomo, trans):
    src = [{'kind': 'out', 'id': 'o1', 'n': 1, 'nome': 'saída 1', 'layers': [{'from': '@r1' if atomo else '@v1'}]},
           {'file': fonte, 'opacity': 1.0, 'id': 'v1', 'n': 2}]
    bd = {fonte: {'shaders': [], 'fx': {}}}
    if atomo:
        src.append({'file': '@v1', 'opacity': 1.0, 'id': 'r1', 'n': 3})
        bd['@v1'] = {'shaders': [{'file': f'presets/atomos/{atomo}.frag', 'opacity': 1.0, 'in': 'chain', 'id': 'k1'}], 'fx': {}}
    return {'name': nome, 'key': '', 'transition': trans, 'selected': fonte, 'sources': src, 'overlays': src, 'bindings': bd}


def copia_motor():
    """a cópia do app (src, shaders, transitions, dash) numa pasta temporária com 4 cenas: imagem clara, VÍDEO (ffmpeg), outra imagem
    e o vídeo direto; transições dip_black / padrão / corte seco; o tuning.py trocado pelo AST (= escurece_motor.make_copy)"""
    import escurece_motor as M
    import cv2
    import numpy as np
    tmp = tempfile.mkdtemp(prefix='prisma-stress-motor-')
    shutil.copytree(SRC, os.path.join(tmp, 'src'), ignore=shutil.ignore_patterns('__pycache__'))
    for d in ('shaders', 'transitions'):
        shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d), ignore=shutil.ignore_patterns('__pycache__'))
    for f in ('dash5.html', 'favicon.png'):
        if os.path.exists(os.path.join(ROOT, f)):
            shutil.copy(os.path.join(ROOT, f), tmp)
    md = os.path.join(tmp, 'media', 'default')
    os.makedirs(md)
    cv2.imwrite(os.path.join(md, 'claro.png'), np.full((180, 320, 3), 235, np.uint8))
    g = np.zeros((180, 320, 3), np.uint8)
    g[:, :, 1] = np.linspace(40, 220, 320, dtype=np.uint8)[None, :]
    cv2.imwrite(os.path.join(md, 'verde.png'), g)
    vids = sorted(f for f in os.listdir(os.path.join(ROOT, 'media', 'default')) if f.endswith('.mp4'))
    vid = 'default/' + vids[0] if vids else 'default/verde.png'
    if vids:
        shutil.copy(os.path.join(ROOT, 'media', vid), md)
    cenas = [_cena_motor('A', 'default/claro.png', 'Matiz', 'dip_black.glsl'), _cena_motor('B', vid, 'Contornar', ''),
             _cena_motor('C', 'default/verde.png', 'Desfocar', 'none'), _cena_motor('D', vid, None, 'dip_black.glsl')]
    media = [{'name': 'claro', 'file': 'default/claro.png', 'kind': 'image', 'fit': 'fill', 'transition': ''},
             {'name': 'verde', 'file': 'default/verde.png', 'kind': 'image', 'fit': 'fill', 'transition': ''}]
    if vids:
        media.append({'name': 'video', 'file': vid, 'kind': 'video', 'fit': 'fill', 'transition': ''})
    new = {'SCENES': cenas, 'SCENE': 'A', 'OVERLAYS': cenas[0]['overlays'], 'BINDINGS': cenas[0]['bindings'], 'MEDIA': media,
           'OUTPUT_GRADE': {'on': 1}, 'LIMITS': {'on': 1, 'flash': 1, 'forca': 0.8, 'limiar': 3, 'bright': 1.0},
           'VCAM': None, 'SCENE_QUANT': '', 'MEDIA_SET': 'default', 'TRANSITION_DEFAULT': 'dip_black.glsl', 'SHOW_SETS': [], 'SHOW_SET': 'todas'}
    p = os.path.join(tmp, 'src', 'tuning.py')
    src = open(p, encoding='utf-8').read()
    lines = src.split('\n')
    spans = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id in new:
            spans[n.targets[0].id] = (n.lineno - 1, n.end_lineno)
    val = lambda k: json.dumps(new[k], ensure_ascii=False) if new[k] is not None else 'None'
    for k, (a, b) in sorted(spans.items(), key=lambda kv: -kv[1][0]):
        lines[a:b] = [f'{k} = {val(k)}']
    lines += [f'{k} = {val(k)}' for k in new if k not in spans]
    open(p, 'w', encoding='utf-8').write('\n'.join(lines))
    compile(open(p, encoding='utf-8').read(), p, 'exec')
    return tmp, bool(vids)


def _rss_mb(pid):
    try:
        for ln in open(f'/proc/{pid}/status'):
            if ln.startswith('VmRSS:'):
                return round(int(ln.split()[1]) / 1024, 1)
    except OSError:
        pass
    return None


def _ffmpegs(tok):
    """pids dos ffmpeg cuja linha de comando tem `tok` (a pasta da cópia) ou que são fonte do prisma (FFMPEG_SIG) com pai = init"""
    out = []
    for d in filter(str.isdigit, os.listdir('/proc')):
        try:
            a = open(f'/proc/{d}/cmdline', 'rb').read().split(b'\0')
            if a and os.path.basename(a[0]) == b'ffmpeg' and any(tok.encode() in x for x in a):
                out.append(int(d))
        except OSError:
            pass
    return out


def t_motor():
    """MOTOR DE VERDADE numa CÓPIA (porta própria, janela oculta, --screen: NUNCA a webcam; HOME próprio, PRISMA_NO_BROWSER e um
    navegador de MENTIRA no PATH: o fim do motor fecha o perfil do dash e nada pode encostar no dash aberto): 4 cenas (imagem, VÍDEO
    com ffmpeg, transição dip_black / padrão / corte) trocando a CADA 100 ms por 10 min (--stress; 60 no --soak). A cada 5 s: fps da
    saída (SSE output.fps), memória (VmRSS) e quantos ffmpeg. Mede: fps no fim vs. no começo (estável), memória (sem crescer),
    ffmpeg vivos no pico (sem acumular), retratos da caixa-preta sem culpado (1o culpado 'imagem' = não sei), erros/invariantes no
    log, e no fim (SIGTERM): nenhum ffmpeg órfão e nenhum processo da cópia vivo."""
    import escurece_motor as M
    secs = float(os.environ.get('PRISMA_MOTOR_S') or {'rapido': 30, 'stress': 600, 'soak': 3600}[NIVEL])
    import socket
    with socket.socket() as s_:
        if s_.connect_ex(('127.0.0.1', MOTOR_PORT)) == 0:
            medida('motor', f'porta {MOTOR_PORT} ocupada (outro teste do motor rodando?)', 1, 0, False)
            return
    tmp, tem_video = copia_motor()
    home, bindir = os.path.join(tmp, 'home'), os.path.join(tmp, 'bin')
    os.makedirs(home)
    os.makedirs(bindir)
    for b in ('brave-browser', 'google-chrome', 'chromium', 'chromium-browser', 'microsoft-edge'):
        f = os.path.join(bindir, b)
        open(f, 'w').write('#!/bin/sh\nexit 0\n')
        os.chmod(f, 0o755)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_NO_BROWSER='1', PRISMA_PORT=str(MOTOR_PORT), PRISMA_CHECK='1',
               PATH=bindir + os.pathsep + os.environ['PATH'])
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))
    url = f'http://127.0.0.1:{MOTOR_PORT}'
    get = lambda pth, to=3: __import__('urllib.request').request.urlopen(url + pth, timeout=to).read()

    def manda(pth, obj):
        rq = __import__('urllib.request').request.Request(url + pth, data=json.dumps(obj).encode(), method='POST')
        return __import__('urllib.request').request.urlopen(rq, timeout=3).read()

    def saida():
        with __import__('urllib.request').request.urlopen(url + '/events', timeout=5) as r_:
            for raw in r_:
                ln = raw.decode('utf-8', 'replace').strip()
                if ln.startswith('data:'):
                    return json.loads(ln[5:]).get('output') or {}
        return {}
    log = open(os.path.join(tmp, 'native.log'), 'w')
    proc = subprocess.Popen([PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT,
                            start_new_session=True)
    amostras, trocas, falhas_troca, orfaos, vivos, alvo = [], 0, 0, [], [], 60
    try:
        t0 = time.time()
        while time.time() - t0 < 60 and proc.poll() is None:
            try:
                o_ = saida()
                if o_.get('fps'):
                    alvo = o_.get('fps_target') or alvo
                    break
            except OSError:
                pass
            time.sleep(0.5)
        if proc.poll() is not None:
            raise RuntimeError('o motor não subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        time.sleep(3)
        t0, prox, nomes = time.time(), 0.0, ['A', 'B', 'C', 'D']
        while time.time() - t0 < secs:
            agora = time.time() - t0
            try:
                manda('/scene', {'name': nomes[trocas % 4]})
                trocas += 1
            except OSError:
                falhas_troca += 1
            if agora >= prox:
                prox += 5
                try:
                    fps = saida().get('fps')
                except OSError:
                    fps = None
                amostras.append((round(agora), fps, _rss_mb(proc.pid), len(_ffmpegs(tmp))))
            time.sleep(max(0.0, 0.1 - (time.time() - t0 - agora)))
        retr = json.loads(get('/escureceu'))['retratos']
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(15)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        log.close()
        time.sleep(1.5)
        orfaos = _ffmpegs(tmp)
        vivos = [p_ for p_ in subprocess.run(['pgrep', '-f', tmp], capture_output=True, text=True).stdout.split() if int(p_) != os.getpid()]
        texto = open(os.path.join(tmp, 'native.log'), encoding='utf-8', errors='replace').read()
        for p_ in orfaos + [int(x) for x in vivos]:
            try:
                os.kill(p_, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        shutil.rmtree(tmp, ignore_errors=True)
    err = [ln for ln in texto.splitlines() if 'Traceback' in ln or 'invariantes ->' in ln]
    ok_ = [a for a in amostras if a[1]]
    meio = len(ok_) // 6
    ini, fim = ok_[:max(1, meio)], ok_[-max(1, meio):]
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else 0
    fps_ini, fps_fim = med([a[1] for a in ini]), med([a[1] for a in fim])
    rss_ini, rss_fim = med([a[2] for a in ini if a[2]]), med([a[2] for a in fim if a[2]])
    ff_max = max([a[3] for a in amostras] or [0])
    sem_culpado = [r_['resumo'] for r_ in retr if (r_.get('culpados') or [{}])[0].get('id') == 'imagem']
    print(f'      motor: {secs:.0f} s, {trocas} trocas de cena ({falhas_troca} pedidos falharam), vídeo={tem_video}; fps começo {fps_ini} -> fim '
          f'{fps_fim}; memória {rss_ini} -> {rss_fim} MB; ffmpeg no pico {ff_max}; retratos da caixa-preta {len(retr)} '
          f'({[r_["culpados"][0]["id"] for r_ in retr][:8]}); amostras {amostras[:3]}…{amostras[-2:]}', flush=True)
    for e in err[:3]:
        print('      log:', e[:300], flush=True)
    medida('motor', 'trocas de cena pedidas por segundo', round(trocas / secs, 1), '>= 8', trocas / secs >= 8)
    medida('motor', 'pedidos de troca que falharam (servidor não respondeu)', falhas_troca, 0, falhas_troca == 0)
    medida('motor', 'fps da saída no fim / no começo', round(fps_fim / fps_ini, 2) if fps_ini else 0, '>= 0.9', fps_ini and fps_fim >= 0.9 * fps_ini)
    medida('motor', f'fps da saída no fim (mediana do último 1/6; alvo {alvo})', fps_fim, f'>= {round(0.9 * alvo, 1)}', fps_fim >= 0.9 * alvo)
    medida('motor', 'memória que cresceu (MB, último 1/6 - primeiro 1/6)', round((rss_fim or 0) - (rss_ini or 0), 1), '<= 80',
           rss_ini and rss_fim - rss_ini <= 80)
    medida('motor', 'ffmpeg vivos no pico (sem acumular)', ff_max, '<= 6', ff_max <= 6)
    medida('motor', f'escurecimentos SEM culpado (caixa-preta: "imagem") {sem_culpado[:2]}', len(sem_culpado), 0, not sem_culpado)
    medida('motor', 'erros/invariantes no log do motor', len(err), 0, not err)
    medida('motor', f'ffmpeg ÓRFÃOS depois de fechar {orfaos}', len(orfaos), 0, not orfaos)
    medida('motor', f'processos da cópia vivos depois de fechar {vivos}', len(vivos), 0, not vivos)


def dash_gestos_key(o):
    import dash_data
    return dash_data.node_key(o)


# ======================================================================== principal
TESTES = [('estado', t_estado, 'rapido'), ('disco', t_disco, 'rapido'), ('servidor_concorrente', t_servidor_concorrente, 'rapido'),
          ('recarga', t_recarga, 'rapido'),
          ('monkey', t_monkey, 'stress'), ('abas', t_abas, 'stress'), ('midi', t_midi, 'stress'), ('escala', t_escala, 'stress'),
          ('motor', t_motor, 'stress')]


def main(argv):
    global NIVEL, SEMENTE
    args = list(argv)
    if '--semente' in args:
        k = args.index('--semente')
        SEMENTE = int(args[k + 1])
        del args[k:k + 2]
    NIVEL = 'soak' if '--soak' in args else 'stress' if '--stress' in args else 'rapido'
    palavras = [a for a in args if not a.startswith('--')]
    os.environ.setdefault('PRISMA_CHECK', '1')
    ordem = ('rapido', 'stress', 'soak')
    t0 = time.time()
    import hashlib
    sha = lambda: hashlib.sha1(open(os.path.join(SRC, 'tuning.py'), 'rb').read()).hexdigest()
    sha0 = sha()   # nenhum teste pode gravar no tuning.py do REPOSITÓRIO (o show de verdade do desenvolvimento)
    print(f'stress: nível {NIVEL}, semente {SEMENTE}', flush=True)
    for nome, fn, desde in TESTES:
        if ordem.index(desde) > ordem.index(NIVEL) or (palavras and not any(p in nome for p in palavras)):
            continue
        print(f'== {nome}', flush=True)
        try:
            fn()
        except Exception as e:  # noqa: BLE001 — um teste que quebra não esconde os outros
            import traceback
            traceback.print_exc()
            medida(nome, 'o teste quebrou (exceção)', 1, 0, False)
    if sha() != sha0:
        medida('guarda', 'um teste MUDOU o src/tuning.py do repositório (1 = sim)', 1, 0, False)
    falhas = [r for r in RESULT if not r[4]]
    print(f'stress: {len(RESULT) - len(falhas)} ok, {len(falhas)} falha(s), {time.time() - t0:.0f} s', flush=True)
    return 1 if falhas else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
