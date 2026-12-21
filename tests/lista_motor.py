"""(2026-12-20, pedido: "trocar a imagem da fonte com um botao — lista por fonte") A LISTA DA FONTE NO MOTOR DE VERDADE.

Numa copia do native (modelo: tests/cenas_motor.py: porta propria, janela oculta, --screen, NUNCA a webcam) uma fonte com a lista
[video A, video B, imagem C] e o evento pad:1 ligado na tecla ▶▶ (acao.proxima). Cada evento passa pra proxima (da' a volta); so' o arquivo
no ar tem leitor (os outros videos da lista ficam FECHADOS: a UMA FONTE = UM ARQUIVO de 12-16 segue); a troca nunca passa pelo preto (o
motor segura o ultimo quadro: _ponte_frame); a lista e o arquivo de agora ficam gravados na cena.
Roda: .venv/bin/python tests/lista_motor.py      (~30 s; entra no tests/tudo.sh --lento)"""
import json
import os
import runpy
import shutil
import signal
import subprocess
import sys
import time
import urllib.request

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escurece_motor as M   # noqa: E402

PORT = 8787
M.PORT, M.URL = PORT, f'http://127.0.0.1:{PORT}'
URL = M.URL
A, B, C = 'default/la.mp4', 'default/lb.mp4', 'default/lc.png'


def up():
    try:
        urllib.request.urlopen(URL + '/vocab', timeout=1).read()
        return True
    except OSError:
        return False


def out_rgb():
    """a cor media (r, g, b em 0..1) da previa da SAIDA | None"""
    for _ in range(20):
        b = M.get('/frame?which=out&w=64&fmt=rgba')
        if b and not len(b) % 4:
            px = np.frombuffer(b, np.uint8).reshape(-1, 4)[:, :3].astype(float) / 255.0
            return px.mean(0)
        time.sleep(0.05)
    return None


def leitores(tmp):
    """os arquivos da lista com um ffmpeg aberto agora"""
    ps = subprocess.run(['pgrep', '-af', 'ffmpeg'], capture_output=True, text=True).stdout
    return sorted(f for f in (A, B, C) if any(os.path.join(tmp, 'media', f) in ln for ln in ps.splitlines()))


def mesa_sse():
    d = {}
    with urllib.request.urlopen(URL + '/events', timeout=5) as r:
        for raw in r:
            ln = raw.decode('utf-8', 'replace').strip()
            if ln.startswith('data:'):
                d.update(json.loads(ln[5:]))
            if 'overlays' in d:
                return d


def fonte():
    return next(o for o in mesa_sse()['overlays'] if o.get('id') == 's1')


def main():
    fails = []

    def check(ok, msg):
        print(('ok    ' if ok else 'FALHA ') + msg, flush=True)
        if not ok:
            fails.append(msg)

    tmp = M.make_copy()
    for f, cor in ((A, '0xc03020'), (B, '0x3060c0')):   # A vermelho, B azul (videos de 6 s em laco)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', f'color=c={cor}:s=320x240:r=30:d=6', '-c:v', 'libx264', '-g', '15',
                        '-pix_fmt', 'yuv420p', os.path.join(tmp, 'media', f)], check=True)
    cv2.imwrite(os.path.join(tmp, 'media', C), np.full((240, 320, 3), (30, 200, 30), np.uint8))   # C verde (BGR)
    home = os.path.join(tmp, 'home')
    os.makedirs(home)
    env = dict(os.environ, HOME=home, PRISMA_HIDDEN='1', PRISMA_PORT=str(PORT), PRISMA_NO_BROWSER='1', PRISMA_CHECK='1')
    env.setdefault('XAUTHORITY', os.path.join(os.path.expanduser('~'), '.Xauthority'))
    log = open(os.path.join(tmp, 'native.log'), 'w')
    proc = subprocess.Popen([M.PY, 'src/native_synth.py', '--screen'], cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    cor = lambda: (lambda c: None if c is None else 'A' if c[0] > c[1] + 0.15 and c[0] > c[2] + 0.15 else 'B' if c[2] > c[0] + 0.15 and c[2] > c[1] + 0.1
                   else 'C' if c[1] > c[0] + 0.2 and c[1] > c[2] + 0.2 else '?')(out_rgb())

    def proxima():
        """dispara o evento e olha a saida ate' a cor mudar: (a nova, o quadro mais escuro no caminho, ms ate' trocar)"""
        antes, t0, minl, nova = cor(), time.time(), 9.0, None
        M.post('/grid', {'op': 'ev', 'name': 'pad:1'})
        while time.time() - t0 < 4.0:
            c = out_rgb()
            if c is not None:
                minl = min(minl, float(c.mean()))
                k = cor()
                if k not in (antes, '?', None):
                    nova = k
                    break
            time.sleep(0.03)
        return nova, minl, (time.time() - t0) * 1000

    try:
        t0 = time.time()
        while time.time() - t0 < 40 and not up() and proc.poll() is None:
            time.sleep(0.3)
        if not up():
            raise RuntimeError('o motor nao subiu — ' + open(os.path.join(tmp, 'native.log')).read()[-1500:])
        time.sleep(1.5)
        M.post('/overlays', {'overlays': [{'kind': 'out', 'id': 'o1', 'n': 1, 'layers': [{'from': '@s1'}]},
                                          {'file': A, 'opacity': 1.0, 'id': 's1', 'n': 2, 'lista': [A, B, C], 'acao': {'proxima': 'pad:1'}}], 'save': True})
        time.sleep(2.5)
        check(cor() == 'A', f'no ar: o 1o da lista (A): {out_rgb()}')
        check(leitores(tmp) == [A], f'so\' o de agora tem leitor (B fica fechado): {leitores(tmp)}')
        vistos = []
        for esperado in ('B', 'C', 'A'):
            nova, minl, ms = proxima()
            vistos.append(nova)
            check(nova == esperado and minl > 0.12, f'evento na ▶▶ -> {nova} (esperado {esperado}) em {ms:.0f} ms, sem preto no caminho (o mais escuro: {minl:.2f})')
            alvo, t1 = [] if esperado == 'C' else [esperado == 'B' and B or A], time.time()   # (o leitor do que saiu fecha em SOLTA_S)
            while leitores(tmp) != alvo and time.time() - t1 < 1.5:
                time.sleep(0.05)
            check(leitores(tmp) == alvo, f'o que saiu fecha em ate\' 1,5 s ({time.time() - t1:.2f} s), aberto so\' o do ar: {leitores(tmp)}')
        f = fonte()
        check(f['file'] == A and f['lista'] == [A, B, C] and f['acao'] == {'proxima': 'pad:1'}, f'a fonte no fim da volta: {f}')
        time.sleep(2.0)   # (a grade grava GRID_SAVE_S depois)
        d = runpy.run_path(os.path.join(tmp, 'src', 'tuning.py'))
        sc = next(s for s in d['SCENES'] if s['name'] == d['SCENE'])
        so = next(o for o in sc['sources'] if o.get('id') == 's1')
        check(so['lista'] == [A, B, C] and so['file'] == A, f'a lista e o arquivo de agora gravados na cena: {so}')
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
    print('lista_motor:', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
