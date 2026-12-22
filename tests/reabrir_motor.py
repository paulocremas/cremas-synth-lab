"""(2026-12-18, pedido: "tudo deve manter as configuracoes que estavam ao reabrir") FECHAR E REABRIR NO MOTOR DE VERDADE.

O native numa COPIA (modelo: tests/escurece_motor.py: porta propria, janela oculta, --screen, NUNCA a webcam, sem navegador):
  1. escolhe monitor em tela cheia, outra entrada de som, MASTER e M2, e fecha LOGO em seguida (SIGTERM, o mesmo fim do /quit)
  2. reabre: tudo como estava
  3. reabre com o monitor e a entrada guardados FORA do cabo: janela comum e o som do sistema, e o guardado continua no arquivo
  4. --fullscreen na linha de comando (show.sh) manda no guardado
Roda: .venv/bin/python tests/reabrir_motor.py      (~40 s; entra no tests/tudo.sh --lento)"""
import ast
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escurece_motor as M   # noqa: E402

PORT = 8791
M.URL = f'http://127.0.0.1:{PORT}'


def tun(tmp):
    t = ast.parse(open(os.path.join(tmp, 'src', 'tuning.py'), encoding='utf-8').read())
    return {n.targets[0].id: n.value for n in t.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}


def val(tmp, k):
    v = tun(tmp).get(k)
    return ast.literal_eval(v) if v is not None else None


def abre(tmp, *args):
    env = dict(os.environ, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PRISMA_NO_BROWSER='1', PRISMA_CHECK='1')
    log = open(os.path.join(tmp, 'native.log'), 'a')
    p = subprocess.Popen([M.PY, 'src/native_synth.py', '--screen', *args], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT,
                         start_new_session=True)
    t0 = time.time()
    while time.time() - t0 < 40 and p.poll() is None:
        try:
            d = M.sse()
            if (d.get('output') or {}).get('fps'):   # o laco ja' desenha
                return p, d
        except OSError:
            pass
        time.sleep(0.3)
    raise RuntimeError('o motor nao subiu: ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])


def fecha(p):
    os.kill(p.pid, signal.SIGTERM)
    p.wait(15)


def main():
    with socket.socket() as s_:
        if s_.connect_ex(('127.0.0.1', PORT)) == 0:
            sys.exit(f'porta {PORT} ocupada (outro teste do motor rodando?)')
    fails = []

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + msg)
        if not ok:
            fails.append(msg)

    tmp, p = M.make_copy(), None
    try:
        p, d = abre(tmp)
        mon = next((m for m in d['output']['monitors'] if not m.get('primary')), d['output']['monitors'][0])
        sons = [l.split('\t')[1] for l in subprocess.run(['pactl', 'list', 'short', 'sources'], capture_output=True, text=True).stdout.splitlines()]
        som = next((s for s in sons if s != d['audio_source']), d['audio_source'])
        M.post('/output-grade', {'grade': {'on': 1, 'fx': {}, 'master': 0.4}, 'save': True})
        M.post('/macros', {'v': [0, 0.6, 0, 0], 'save': True})
        urllib.request.urlopen(urllib.request.Request(M.URL + '/input', data=urllib.parse.urlencode({'kind': 'audio', 'id': som}).encode(), method='POST'), timeout=3).read()
        M.post('/output', {'monitor': mon['name'], 'fullscreen': True, 'w': mon['w'], 'h': mon['h']})
        fecha(p)

        p, d = abre(tmp)
        o = d['output']
        check((o['monitor'], bool(o['fullscreen']), o['window_w'], o['window_h']) == (mon['name'], True, mon['w'], mon['h']),
              f"a saida volta no monitor, em tela cheia: {o['monitor']} {o['window_w']}x{o['window_h']}")
        check(d['audio_source'] == som, f"a entrada de som volta: {d['audio_source']} (era {som}; {len(sons)} no sistema)")
        check(val(tmp, 'OUTPUT_GRADE').get('master') == 0.4 and val(tmp, 'MACROS')[1] == 0.6, 'master e M2 voltam')
        M.post('/output', {'monitor': '', 'fullscreen': False, 'w': 800, 'h': 450})
        fecha(p)
        p, d = abre(tmp)
        o = d['output']
        check((o['monitor'], bool(o['fullscreen']), o['window_w'], o['window_h']) == ('', False, 800, 450), 'numa janela: volta no tamanho de antes')
        fecha(p)

        # FECHAR NO MEIO DO GESTO: so' ao vivo (save: False = arrasto / fader do MIDI antes do "soltou") e fecha logo em seguida
        p, d = abre(tmp)
        ov = d['overlays']
        i = next(k for k, x in enumerate(ov) if not x.get('kind'))
        ov[i]['opacity'] = 0.37
        M.post('/mesa', {'overlays': ov, 'save': False})
        M.post('/output-grade', {'grade': {'on': 1, 'fx': {}, 'master': 0.7}, 'save': False})
        fecha(p)
        cena = next(x for x in val(tmp, 'SCENES') if x['name'] == val(tmp, 'SCENE'))
        check(val(tmp, 'OVERLAYS')[i]['opacity'] == 0.37 and cena['sources'][i]['opacity'] == 0.37 and val(tmp, 'OUTPUT_GRADE').get('master') == 0.7,
              'fechar no meio do gesto: o valor da tela foi pro disco, na mesa e na cena')

        f = os.path.join(tmp, 'src', 'tuning.py')
        s = open(f, encoding='utf-8').read()
        for k, v in (('SAIDA', {'monitor': 'SUMIU-9', 'fullscreen': 1, 'w': 640, 'h': 360}), ('SOM_ENTRADA', 'sumiu.monitor')):
            n = next((x for x in ast.parse(s).body if isinstance(x, ast.Assign) and getattr(x.targets[0], 'id', '') == k), None)
            ls = s.split('\n')
            if n:
                ls[n.lineno - 1:n.end_lineno] = [f'{k} = {v!r}']
            else:
                ls.append(f'{k} = {v!r}')
            s = '\n'.join(ls)
        open(f, 'w', encoding='utf-8').write(s + '\n')
        p, d = abre(tmp)
        check(not d['output']['monitor'] and not d['output']['fullscreen'], 'monitor fora do cabo: abre numa janela comum')
        check(d['audio_source'] and d['audio_source'] != 'sumiu.monitor', f"entrada desligada: o som do sistema ({d['audio_source']})")
        fecha(p)
        check(val(tmp, 'SAIDA')['monitor'] == 'SUMIU-9' and val(tmp, 'SOM_ENTRADA') == 'sumiu.monitor', 'o guardado continua no arquivo')

        p, d = abre(tmp, '--fullscreen')
        check(bool(d['output']['fullscreen']) and not d['output']['monitor'], '--fullscreen manda no guardado')
        fecha(p)
        # COPIA DE SEGURANCA: o tuning.py vazio (o .bom do launcher tambem passaria) volta da copia, com as cenas e o arquivo do painel
        cenas = val(tmp, 'SCENES')
        p, d = abre(tmp)
        M.post('/painel', {'ks': {'v2midiMap': {'v': {'cc/1/7': 'master'}, 't': int(time.time() * 1000)}}, 'save': 1})   # a hora de agora: o painel.json do repo (fora do git) pode ter a chave mais nova
        fecha(p)
        p, d = abre(tmp)   # (a copia nasce ao abrir)
        fecha(p)
        pn = os.path.join(tmp, 'src', 'tuning.painel.json')
        open(f, 'w').close()
        open(pn, 'w').write('{"v2mi')
        p, d = abre(tmp)
        fecha(p)
        check(val(tmp, 'SCENES') == cenas and 'cc/1/7' in open(pn, encoding='utf-8').read() and os.path.getsize(f + '.quebrado') == 0,
              f"arquivos estragados: voltaram da copia ({len(os.listdir(os.path.join(tmp, 'copias')))} em copias/)")
        ruim = [l for l in open(os.path.join(tmp, 'native.log')).read().splitlines() if 'Traceback' in l or 'invariantes ->' in l or 'nao gravou' in l]
        check(not ruim, f'sem erro no log do motor ({ruim[:2]})')
    finally:
        if p and p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait(5)
        shutil.rmtree(tmp, ignore_errors=True)
    print('reabrir_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
