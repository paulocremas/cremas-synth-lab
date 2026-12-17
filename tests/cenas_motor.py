"""(2026-12-17, pedido: "um arquivo com todas as cenas") O ARQUIVO DE CENAS NO MOTOR DE VERDADE.

Sobe o native numa COPIA (modelo: tests/video_motor.py — porta propria, janela oculta, --screen, NUNCA a webcam) com um video e um efeito no ar.
Salva as cenas com o video dentro; muda a mesa (a cena no ar fica com o MESMO nome e outro conteudo: o caso em que o auto-save poderia gravar a
mesa velha dentro da cena nova); apaga o video da pasta, como num outro PC; abre TROCANDO: a cena volta como foi salva, o video volta e toca, o
tuning.py fica certo. Depois abre SOMANDO: o que esta' no ar nao muda.
Roda: .venv/bin/python tests/cenas_motor.py      (~30 s; entra no tests/tudo.sh --lento)"""
import json
import os
import runpy
import shutil
import signal
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escurece_motor as M   # noqa: E402
import video_motor as V      # noqa: E402 — a copia com o video

PORT = 8794
V.PORT, V.URL = PORT, f'http://127.0.0.1:{PORT}'
FX = 'presets/atomos/Matiz.frag'


def post(path, obj):
    req = urllib.request.Request(V.URL + path, data=json.dumps(obj).encode(), method='POST')
    return json.loads(urllib.request.urlopen(req, timeout=20).read() or b'{}')


def estado(secs=0.2):
    """o 1o pacote do SSE com a mesa inteira, depois de `secs` s"""
    d, t0 = {}, time.time()
    with urllib.request.urlopen(V.URL + '/events', timeout=5) as r:
        for raw in r:
            ln = raw.decode('utf-8', 'replace').strip()
            if ln.startswith('data:'):
                d.update(json.loads(ln[5:]))
            if time.time() - t0 > secs and 'overlays' in d and 'bindings' in d:
                return d


def efeitos(b):
    return sorted(s['file'] for v in (b or {}).values() for s in v.get('shaders') or [])


def main():
    fails = []

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + msg, flush=True)
        if not ok:
            fails.append(msg)

    tmp = V.copy_with_video(False)
    home = os.path.join(tmp, 'home')
    os.makedirs(home)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PRISMA_NO_BROWSER='1', PRISMA_CHECK='1')
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))
    log = open(os.path.join(tmp, 'native.log'), 'w')
    proc = subprocess.Popen([M.PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    disco = lambda: runpy.run_path(os.path.join(tmp, 'src', 'tuning.py'))
    vid = os.path.join(tmp, 'media', V.VID)
    try:
        t0 = time.time()
        while time.time() - t0 < 40 and not V.up() and proc.poll() is None:
            time.sleep(0.3)
        if not V.up():
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        time.sleep(2)
        com = {V.VID: {'shaders': [{'file': FX, 'opacity': 1.0, 'in': 'chain', 'id': 'm1', 'fx': {'giro': 0.4}}], 'fx': {}}}
        post('/bindings', {'bindings': com, 'save': True})
        time.sleep(0.5)
        s = post('/cenas-salvar', {'nome': 'show', 'midia': 1, 'midi': {'map': {'note/1/4': 'scene:video'}, 'scenes': {}}})
        check(s['cenas'] == 1 and s['bytes'] > os.path.getsize(vid) and not s['faltam'], f'salvou com o video dentro: {s}')
        post('/bindings', {'bindings': {V.VID: {'shaders': [], 'fx': {}}}, 'save': True})
        time.sleep(0.5)
        check(efeitos(estado()['bindings']) == [], 'a mesa mudou (o efeito saiu), com o mesmo nome de cena')
        os.remove(vid)
        t1 = time.time()
        r = post('/cenas-abrir', {'arq': s['arq'], 'modo': 'trocar', 'midi': {}})
        check(r['novos'] == 1 and not r['faltam'] and os.path.isfile(vid) and r['midi']['map'] == {'note/1/4': 'scene:video'}, f'o video voltou pra pasta ({(time.time() - t1) * 1000:.0f} ms): {r}')
        e = estado(2.5)
        check(e['scene'] == 'video' and efeitos(e['bindings']) == [FX], f"a cena voltou como foi salva: {e['scene']} {efeitos(e['bindings'])}")
        d = disco()
        check(d['SCENE'] == 'video' and [efeitos(x['bindings']) for x in d['SCENES']] == [[FX]], f"o tuning.py tambem: {d['SCENE']!r} {[efeitos(x['bindings']) for x in d['SCENES']]}")
        p = [q[0] for _, q in V.vpos_stream(2.0)]
        check(len(set(p)) > 5, f'o video toca depois de voltar: {len(set(p))} posicoes em 2 s')
        c = json.loads(urllib.request.urlopen(V.URL + '/cenas-arq', timeout=5).read())
        check(len(c['copias']) == 1 and c['copias'][0]['cenas'] == ['video'], f"a copia de antes ficou guardada: {c['copias']}")
        r = post('/cenas-abrir', {'arq': s['arq'], 'modo': 'somar', 'midi': {}})
        e = estado(1.0)
        check(r['cenas'] == ['video 2'] and e['scene'] == 'video' and [x['name'] for x in disco()['SCENES']] == ['video', 'video 2'], f"somar nao mexe no que esta' no ar: {r['cenas']} {e['scene']}")
        post('/scene', {'name': 'video 2'})
        e = estado(2.5)
        check(e['scene'] == 'video 2' and efeitos(e['bindings']) == [FX], 'a cena que entrou vai pro ar')
        bad = [ln for ln in open(os.path.join(tmp, 'native.log'), encoding='utf-8', errors='replace') if 'invariantes ->' in ln or 'Traceback' in ln or 'travas' in ln]
        check(not bad, f'sem erro/invariante no log do motor: {bad[:2]}')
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
    print('cenas_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
