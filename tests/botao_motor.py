"""(2026-12-20, pedido: "UM modulo: o botao abre o gate e o proprio modulo tem os knobs A, D, S e R") O BOTAO ADSR NO MOTOR DE VERDADE.

Numa copia do native (modelo: tests/gira_motor.py: porta propria, janela oculta, --screen, NUNCA a webcam): imagem clara com o Inverter,
a OPACIDADE dele ligada no botao. Aperta (/btn), segura, solta: o sinal do motor (SSE `mv`) e a saida seguem a curva — sobe em A, assenta
no nivel S, fica, cai em R; DISPARAR = a forma inteira de um aperto. Os dois modos de antes (botao gate e ADSR no fio lendo ele) seguem iguais.
Roda: .venv/bin/python tests/botao_motor.py      (~30 s; entra no tests/tudo.sh --lento)"""
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escurece_motor as M   # noqa: E402

PORT = 8788
M.PORT, M.URL = PORT, f'http://127.0.0.1:{PORT}'
URL = M.URL
INV = 'presets/atomos/Inverter.frag'


def up():
    try:
        urllib.request.urlopen(URL + '/vocab', timeout=1).read()
        return True
    except OSError:
        return False


class Sinal:
    """le o SSE numa thread: (t, mv[id]) de cada pacote"""
    def __init__(self):
        self.pts, self.vai = [], True
        threading.Thread(target=self._le, daemon=True).start()

    def _le(self):
        with urllib.request.urlopen(URL + '/events', timeout=5) as r:
            for raw in r:
                if not self.vai:
                    return
                ln = raw.decode('utf-8', 'replace').strip()
                if ln.startswith('data:'):
                    self.pts.append((time.time(), json.loads(ln[5:]).get('mv') or {}))

    def janela(self, mid, t0, a, b):
        """os valores de mv[mid] entre t0 + a e t0 + b (s)"""
        return [p[1].get(mid, 0.0) for p in list(self.pts) if t0 + a <= p[0] <= t0 + b]


def main():
    fails = []

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + msg, flush=True)
        if not ok:
            fails.append(msg)

    tmp = M.make_copy()
    home = os.path.join(tmp, 'home')
    os.makedirs(home)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PRISMA_NO_BROWSER='1', PRISMA_CHECK='1')
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))
    log = open(os.path.join(tmp, 'native.log'), 'w')
    proc = subprocess.Popen([M.PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)

    def mesa(*ctls, liga):
        """os alteradores na pilha ~ctl; a opacidade do Inverter segue o de id `liga`"""
        rec = next(c for c in ctls if c['id'] == liga)
        it = {'file': INV, 'opacity': 1.0, 'in': 'chain', 'id': 'inv1', 'mod': {'opacity': dict(rec, lo=0.0, hi=1.0)}}
        M.post('/bindings', {'bindings': {M.IMG: {'shaders': [it], 'fx': {}},
                                          '~ctl': {'shaders': [{'file': 'ctl', 'opacity': 1, 'id': c['id'], 'mod': {'sinal': c}} for c in ctls], 'fx': {}}},
                             'save': True})
        time.sleep(0.8)

    def btn(mid, on):
        M.post('/btn', {'id': mid, 'on': on})
        return time.time()

    try:
        t0 = time.time()
        while time.time() - t0 < 40 and not up() and proc.poll() is None:
            time.sleep(0.3)
        if not up():
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        time.sleep(1.5)
        M.post('/overlays', {'overlays': [{'kind': 'out', 'id': 'o1', 'n': 1, 'layers': [{'from': '@p1'}]}, {'file': M.IMG, 'opacity': 1.0, 'id': 'p1'}], 'save': True})
        S = Sinal()
        # A = 0,65 s · D = 1,01 s · S = 50% · R = 1,01 s (btn_s: 0,01 + 4 k^2)
        ba = {'b': [], 'modo': 'botao', 'id': 'ba', 'btn': {'g': 1, 'q': 1, 'a': 0.4, 'd': 0.5, 's': 0.5, 'r': 0.5, 'adsr': 1}}
        mesa(ba, liga='ba')
        claro = M.out_luma()
        tp = btn('ba', 1)
        time.sleep(1.2)
        meio = M.out_luma()   # (na descida do topo ao nivel: o Inverter mais forte = mais ESCURO que no nivel)
        time.sleep(1.4)
        segura = M.out_luma()
        tr = btn('ba', 0)
        time.sleep(1.6)
        fim = M.out_luma()
        sobe = S.janela('ba', tp, 0.0, 0.5)
        topo = max(S.janela('ba', tp, 0.4, 1.0) or [0])
        nivel = S.janela('ba', tp, 2.0, 2.55)
        cai = S.janela('ba', tr, 0.35, 0.65)
        zero = S.janela('ba', tr, 1.3, 1.6)
        check(len(S.pts) > 40, f'o SSE trouxe o sinal ({len(S.pts)} pacotes)')
        check(sobe and min(sobe) < 0.3 and max(sobe) < 0.95, f'apertou: sobe (A = 0,65 s), nao pula: {[round(v, 2) for v in sobe[:8]]}')
        check(topo > 0.93, f'chega ao topo: {topo:.2f}')
        check(nivel and all(abs(v - 0.5) < 0.05 for v in nivel), f'segurando: assenta e fica no nivel 50%: {[round(v, 2) for v in nivel[:6]]}')
        check(cai and all(0.05 < v < 0.45 for v in cai), f'soltou: cai do nivel (R = 1 s): {[round(v, 2) for v in cai[:6]]}')
        check(zero and max(zero) < 0.03, f'e chega a zero: {[round(v, 2) for v in zero[:4]]}')
        check(None not in (claro, meio, segura, fim) and claro > 0.8 and fim > 0.8 and 0.3 < segura < 0.7 and meio < segura - 0.05,
              f'a SAIDA segue: claro {claro} -> descendo {meio} -> no nivel {segura} -> claro {fim}')
        # DISPARAR: um toque = a forma inteira (sobe, assenta, cai sozinho), quanto tempo segura nao importa
        bd = dict(ba, id='bd', btn=dict(ba['btn'], g=0))
        mesa(bd, liga='bd')
        tp = btn('bd', 1)
        btn('bd', 0)
        time.sleep(3.2)
        dsp = S.janela('bd', tp, 0.0, 3.2)
        check(dsp and max(dsp) > 0.93 and dsp[-1] < 0.03, f'disparar: um toque sobe ao topo e volta a zero sozinho (max {max(dsp or [0]):.2f}, fim {(dsp or [1])[-1]:.2f})')
        # OS MODOS DE ANTES: o botao GATE (sem forma) e o ADSR no fio lendo ele
        gt = {'b': [], 'modo': 'botao', 'id': 'gt', 'btn': {'g': 1, 'q': 1, 'a': 0, 'd': 0, 's': 1, 'r': 0}}
        af = {'b': [], 'modo': 'adsr', 'id': 'af', 'ent': 'gt', 'adsr': {'a': 0.4, 'd': 0.5, 's': 0.5, 'r': 0.5}}
        mesa(gt, af, liga='af')
        tp = btn('gt', 1)
        time.sleep(2.6)
        tr = btn('gt', 0)
        time.sleep(1.6)
        g_on, g_off = S.janela('gt', tp, 0.15, 2.5), S.janela('gt', tr, 0.15, 1.5)
        check(g_on and min(g_on) > 0.95 and g_off and max(g_off) < 0.05, 'o botao gate de antes: aberto enquanto segura, fechado ao soltar')
        a_top, a_niv = max(S.janela('af', tp, 0.4, 1.0) or [0]), S.janela('af', tp, 2.0, 2.55)
        check(a_top > 0.93 and a_niv and all(abs(v - 0.5) < 0.05 for v in a_niv) and max(S.janela('af', tr, 1.3, 1.6) or [1]) < 0.03,
              f'o ADSR no fio lendo o botao gate segue igual (topo {a_top:.2f})')
        S.vai = False
        bad = [ln for ln in open(os.path.join(tmp, 'native.log'), encoding='utf-8', errors='replace') if 'invariantes ->' in ln or 'Traceback' in ln or 'erro no shader' in ln]
        check(not bad, f'sem erro no log do motor: {bad[:2]}')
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
    print('botao_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
