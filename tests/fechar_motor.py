"""(2026-12-05, bug: "segurar Esc pra fechar na tela de saida buga o dash, nao fecha tudo junto") FECHAR NO MOTOR DE VERDADE.

Sobe o native numa COPIA (modelo: tests/escurece_motor.py — porta propria, janela oculta, --screen, NUNCA a webcam) com um HOME
proprio: o perfil do dash (~/.config/prisma/dash-browser) e' o da copia, e o "navegador" e' de MENTIRA (brave-browser no PATH que
so' dorme, com os argumentos). Nada encosta no dash de verdade. Confere:
  1. Esc SEGURADO na janela de saida (injetado no loop de eventos da COPIA: aperto + repeticoes, sem soltar): o SSE manda
     output.esc subindo (o anel do dash), em ~2 s o motor fecha, o servidor cai e os DOIS navegadores morrem — o que o motor
     abriu e uma instancia que JA estava aberta com o mesmo perfil (antes ficava: o fechar so' alcancava o processo que ele abriu)
  2. SIGTERM (o mesmo fim do /quit) logo depois de uma acao da GRADE: o que a grade mudou vai pro tuning.py ao fechar
     (antes so' o /quit gravava; a gravacao da grade espera 1,5 s)
  3. (25/12/2026, A10) o SDL nao abre saida de som: a placa ocupada por outra sessao travava o fechar
Roda: .venv/bin/python tests/fechar_motor.py      (~40 s; entra no tests/tudo.sh --lento)"""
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escurece_motor as M   # noqa: E402 — a copia, o tuning pelo AST, o PY

PORT = 8797
URL = f'http://127.0.0.1:{PORT}'
ESC_AT = 6.0   # o Esc comeca a ser segurado 6 s depois do loop comecar


def inject_esc(tmp):
    """so' na COPIA: segura o Esc (KEYDOWN + repeticoes a cada 50 ms, sem KEYUP) a partir de ESC_AT s, se T_ESC=1"""
    p = os.path.join(tmp, 'src', 'native_synth.py')
    s = open(p, encoding='utf-8').read()
    old = "            for event in pygame.event.get():\n                if event.type == pygame.QUIT:"
    assert s.count(old) == 1, 'o loop de eventos do native mudou: ajustar o teste'
    inj = ("            if os.environ.get('T_ESC') and time.monotonic() - _t0_esc > %s and time.monotonic() - _t_rep[0] > 0.05:\n"
           "                _t_rep[0] = time.monotonic(); pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode='\\x1b', scancode=41))\n") % ESC_AT
    s = s.replace(old, inj + old)
    old2 = "    esc_down = None   #"
    assert s.count(old2) == 1
    s = s.replace(old2, "    _t0_esc = time.monotonic(); _t_rep = [0.0]\n" + old2)
    open(p, 'w', encoding='utf-8').write(s)


def fake_browser(bindir):
    """brave-browser de MENTIRA: fica vivo COM os argumentos (o perfil) como o Brave"""
    f = os.path.join(bindir, 'brave-browser')
    open(f, 'w').write(f'#!/bin/bash\nexec {sys.executable} -c "import time; time.sleep(1000)" "$@"\n')
    os.chmod(f, 0o755)
    return f


def alive(tok):
    out = subprocess.run(['pgrep', '-f', '--', tok], capture_output=True, text=True).stdout.split()
    return [p for p in out if int(p) != os.getpid()]


def up():
    try:
        urllib.request.urlopen(URL + '/vocab', timeout=1).read()
        return True
    except OSError:
        return False


def sse_esc(secs):
    """os valores de output.esc no SSE ate' o stream cair (o motor fechou) ou `secs` s; e quando caiu"""
    vals, t0 = [], time.time()
    try:
        with urllib.request.urlopen(URL + '/events', timeout=3) as r:
            for raw in r:
                ln = raw.decode('utf-8', 'replace').strip()
                if ln.startswith('data:'):
                    vals.append(((json.loads(ln[5:]).get('output') or {}).get('esc') or 0))
                if time.time() - t0 > secs:
                    break
    except (OSError, ValueError):
        pass
    return vals


def run(case, fails):
    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + f'[{case}] ' + msg)
        if not ok:
            fails.append(msg)

    tmp = M.make_copy()
    inject_esc(tmp)
    home = os.path.join(tmp, 'home')
    os.makedirs(home)
    bindir = os.path.join(tmp, 'bin')
    os.makedirs(bindir)
    fake = fake_browser(bindir)
    prof = '--user-data-dir=' + os.path.join(home, '.config', 'prisma', 'dash-browser')
    old = subprocess.Popen([fake, '--app=http://velho', prof], start_new_session=True)   # o dash que JA estava aberto (outra execucao)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PATH=bindir + os.pathsep + os.environ['PATH'],
               PRISMA_CHECK='1')   # (fase 3) o servidor confere as invariantes
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))   # o X continua achando a chave
    env.pop('PRISMA_NO_BROWSER', None)
    som = os.path.join(tmp, 'som.raw')
    env.update(SDL_AUDIODRIVER='disk', SDL_DISKAUDIOFILE=som)   # (A10) se o motor abrir uma saida de som, o SDL cria este arquivo (nao depende da placa do PC)
    if case == 'esc':
        env['T_ESC'] = '1'
    log = open(os.path.join(tmp, 'native.log'), 'w')
    proc = subprocess.Popen([M.PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT,
                            start_new_session=True)
    t_start = time.time()
    try:
        while time.time() - t_start < 40 and not up() and proc.poll() is None:
            time.sleep(0.3)
        if not up():
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        time.sleep(1.0)
        check(len(alive(prof)) >= 2, f'o motor abriu o dash (de mentira) com o perfil da copia ({len(alive(prof))} com o perfil)')
        check(not os.path.exists(som), 'o SDL nao abriu saida de som')
        if case == 'esc':
            vals = sse_esc(ESC_AT + 8)
            tq = time.time()   # o SSE caiu = o motor esta' fechando
            mid = [v for v in vals if v > 0]
            check(len(mid) > 10 and mid == sorted(mid) and max(mid) >= 0.85,
                  f'SSE: output.esc sobe ate perto de 1 enquanto segura (o anel do dash): {mid[:2]}…{mid[-2:]} ({len(mid)} pacotes)')
        else:
            ov = M.scene('estrobo', strobe=True)['overlays']
            node = '+' + next(o['id'] for o in ov if o.get('kind') == 'out')
            req = urllib.request.Request(URL + '/grid', data=json.dumps({'op': 'layer_off', 'node': node, 'from': '@v1', 'off': 1, 'now': 1}).encode(),
                                         method='POST')
            urllib.request.urlopen(req, timeout=3).read()
            tq = time.time()
            os.kill(proc.pid, signal.SIGTERM)
        gone = down = None
        while time.time() - tq < 15:
            if down is None and not up():
                down = time.time() - tq
            if proc.poll() is not None:
                gone = time.time() - tq
                break
            time.sleep(0.1)
        lim = 1.5 if case == 'esc' else 3.0   # esc: contando de quando o SSE caiu
        check(gone is not None and gone < lim, f'o motor fechou (em {gone and round(gone, 1)} s; servidor caiu em {down and round(down, 1)} s)')
        time.sleep(0.6)
        left = alive(prof)
        check(not left, f'o dash fechou junto — o que o motor abriu E o que ja estava aberto (vivos: {left})')
        if case == 'term':
            import ast
            t = ast.parse(open(os.path.join(tmp, 'src', 'tuning.py'), encoding='utf-8').read())
            ovs = next((ast.literal_eval(n.value) for n in t.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'OVERLAYS'), [])
            offs = [L.get('off') for o in ovs if o.get('kind') == 'out' for L in o.get('layers', [])]
            check(offs == [1], f'a acao da GRADE de antes do fechar foi pro tuning.py (a camada da saida desligada: {offs})')
        err = [ln for ln in open(os.path.join(tmp, 'native.log')).read().splitlines() if 'Traceback' in ln or 'invariantes ->' in ln or 'nao gravou ao fechar' in ln]
        check(not err, f'sem erro no log do motor ({err[:2]})')
    finally:
        for p_ in (proc, old):
            try:
                os.killpg(p_.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        for pid in alive(prof):
            try:
                os.kill(int(pid), signal.SIGKILL)
            except (ProcessLookupError, ValueError):
                pass
        log.close()
        old.wait(3)
        time.sleep(0.5)
        if alive(tmp):
            fails.append(f'processo da copia ficou vivo: {alive(tmp)}')
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    with socket.socket() as s_:
        if s_.connect_ex(('127.0.0.1', PORT)) == 0:
            sys.exit(f'porta {PORT} ocupada (outro teste do motor rodando?)')
    fails = []
    for case in ('esc', 'term'):
        run(case, fails)
    print('fechar_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
