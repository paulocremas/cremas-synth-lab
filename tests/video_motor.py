"""(2026-12-08, handoff item 3: "EVENTO ligado no ▶ do video (a cada kick recomeca na marca); pausa; marca/inverter no video com 🔊")
O EVENTO NO ▶ NO MOTOR DE VERDADE.

Sobe o native numa COPIA (modelo: tests/escurece_motor.py — porta propria, janela oculta, --screen, NUNCA a webcam) com um video de 6 s
na saida, a MARCA em 50% (OVERLAYS[].ini = 0.5 -> 3,0 s) e o cabo de evento no ▶ (acao.tocar = 'pad:1'). Dispara o pad pela GRADE
(/grid {op: 'ev'}, como o MIDI) e confere pelo SSE (vpos = onde o video esta') que ele pulou pra marca. Dois casos: sem som e com 🔊
(o video vira a fonte de audio: o ffmpeg dele busca o ponto com o som junto).
Roda: .venv/bin/python tests/video_motor.py      (~40 s; entra no tests/tudo.sh --lento)"""
import ast
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escurece_motor as M   # noqa: E402 — a copia, o PY

PORT = 8795
URL = f'http://127.0.0.1:{PORT}'
VID = 'default/num.mp4'


def up():
    try:
        urllib.request.urlopen(URL + '/vocab', timeout=1).read()
        return True
    except OSError:
        return False


def post(path, obj):
    req = urllib.request.Request(URL + path, data=json.dumps(obj).encode(), method='POST')
    return urllib.request.urlopen(req, timeout=3).read()


def vpos_stream(secs, on_pkt=None):
    """[(t_rel, [t, dur, rev, preparando, pausado])] do SSE por `secs` s; on_pkt(t_rel) a cada pacote (pode disparar algo)"""
    out, t0 = [], time.time()
    with urllib.request.urlopen(URL + '/events', timeout=5) as r:
        for raw in r:
            ln = raw.decode('utf-8', 'replace').strip()
            if ln.startswith('data:'):
                q = (json.loads(ln[5:]).get('vpos') or {}).get(VID)
                if q:
                    out.append((time.time() - t0, q))
                if on_pkt:
                    on_pkt(time.time() - t0)
            if time.time() - t0 > secs:
                break
    return out


def copy_with_video(audio):
    tmp = M.make_copy()
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=30:d=6', '-f', 'lavfi', '-i', 'sine=f=440:d=6',
                    '-c:v', 'libx264', '-g', '15', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', os.path.join(tmp, 'media', VID)], check=True)
    src = [{'kind': 'out', 'id': 'o1', 'n': 1, 'nome': 'saída 1', 'layers': [{'from': '@v1', 'opacity': 1.0}]},
           dict({'file': VID, 'opacity': 1.0, 'id': 'v1', 'n': 2, 'ini': 0.5, 'acao': {'tocar': 'pad:1'}}, **({'audio': 1} if audio else {}))]
    sc = {'name': 'video', 'key': '', 'transition': '', 'selected': VID, 'sources': src, 'overlays': src, 'bindings': {VID: {'shaders': [], 'fx': {}}}}
    new = {'SCENES': [sc], 'SCENE': 'video', 'OVERLAYS': src, 'BINDINGS': sc['bindings']}
    p = os.path.join(tmp, 'src', 'tuning.py')
    s = open(p, encoding='utf-8').read()
    lines = s.split('\n')
    spans = {n.targets[0].id: (n.lineno - 1, n.end_lineno) for n in ast.parse(s).body
             if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id in new}
    for k, (a, b) in sorted(spans.items(), key=lambda kv: -kv[1][0]):
        lines[a:b] = [f'{k} = {json.dumps(new[k], ensure_ascii=False)}']
    open(p, 'w', encoding='utf-8').write('\n'.join(lines))
    compile(open(p, encoding='utf-8').read(), p, 'exec')
    return tmp


def run(audio, fails):
    tag = 'com 🔊' if audio else 'sem som'

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + f'[{tag}] ' + msg, flush=True)
        if not ok:
            fails.append(msg)

    tmp = copy_with_video(audio)
    home = os.path.join(tmp, 'home')
    os.makedirs(home)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PRISMA_NO_BROWSER='1', PRISMA_CHECK='1')
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))
    log = open(os.path.join(tmp, 'native.log'), 'w')
    proc = subprocess.Popen([M.PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT,
                            start_new_session=True)
    try:
        t0 = time.time()
        while time.time() - t0 < 40 and not up() and proc.poll() is None:
            time.sleep(0.3)
        if not up():
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        # espera o video TOCANDO (0,5..2 s: o leitor ja' e' o definitivo — um leitor novo nao dispara o que ja' foi contado) e LONGE da
        # marca, entao dispara o pad
        fired = []

        def fire(t_rel):
            if not fired and q_now and 0.5 < q_now[0] < 2.0:
                post('/grid', {'op': 'ev', 'name': 'pad:1', 'now': 1})
                fired.append((t_rel, q_now[0]))
        q_now = None
        pts = []
        with urllib.request.urlopen(URL + '/events', timeout=5) as r:
            ts = time.time()
            for raw in r:
                ln = raw.decode('utf-8', 'replace').strip()
                if ln.startswith('data:'):
                    q = (json.loads(ln[5:]).get('vpos') or {}).get(VID)
                    if q:
                        q_now = q
                        pts.append((time.time() - ts, q[0]))
                    fire(time.time() - ts)
                if time.time() - ts > 20 or (fired and time.time() - ts > fired[0][0] + 2.0):
                    break
        check(len(pts) > 5 and pts[-1][1] != pts[0][1], f'o video toca (vpos anda no SSE: {len(pts)} pacotes)')
        check(bool(fired), f'deu pra disparar o pad longe da marca (posicao antes: {fired and round(fired[0][1], 2)})')
        if fired:
            tf = fired[0][0]
            depois = [t for tr, t in pts if tf + 0.5 < tr < tf + 2.0]
            check(bool(depois) and all(2.9 <= t <= 5.2 for t in depois) and depois[-1] > depois[0] + 0.5,
                  f'o EVENTO no ▶ levou o video pra marca (3,0 s) e ele segue tocando dali: depois do pad {[round(t, 2) for t in depois[::6]]}')
        # (12-09) o LUGAR ATUAL (agulha / knob MIDI): /vid {t} leva pra la' e SEGUE TOCANDO (a marca nao muda)
        post('/vid', {'file': VID, 't': 0.75})
        ts = time.time()
        sk = [q[0] for _, q in vpos_stream(0.85)]   # (clipe de 6 s e o -re adianta 0,5 s ao abrir: mais que isso da' a volta)
        tard = [t for t in sk[len(sk) // 2:]]
        check(bool(tard) and all(4.4 <= t <= 6.0 for t in tard) and tard[-1] > tard[0] + 0.3,
              f'/vid {{t: 0.75}} leva o video pra 4,5 s e ele segue tocando: {[round(t, 2) for t in sk[::6]]}')
        bad = [ln for ln in open(os.path.join(tmp, 'native.log'), encoding='utf-8', errors='replace') if 'invariantes ->' in ln or 'Traceback' in ln]
        check(not bad, f'sem erro/invariante no log do motor: {bad[:2]}')
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            os.killpg(proc.pid, signal.SIGKILL)
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    fails = []
    for audio in (0, 1):
        run(audio, fails)
    print(f'video_motor: {len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
