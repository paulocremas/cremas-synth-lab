"""(2026-12-09, pedido: "o botao de reverse nao funciona" — os videos de 3, 5 e 27 min passavam do limite antigo de 120 s)
MEDE o INVERTER EM PEDACOS com videos de verdade: quanto demora ate' o pedaco do ponto ficar pronto (o ◀ ja' toca dali), ate' o
video inteiro, quanto disco o cache ocupa e o pico de RAM dos ffmpeg do reverse. Grava no cache DE VERDADE (~/.cache/prisma/reverso:
o app aproveita) — `--limpo` apaga o invertido de cada um antes (mede do zero).
Roda: .venv/bin/python tests/medir_inverso.py [--limpo] [video ...]     (sem video = os da galeria do app; minutos)"""
import glob
import os
import shutil
import sys
import threading
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'src'))
os.environ['PRISMA_HIDDEN'] = '1'
import native_synth as N  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith('--')]
limpo = '--limpo' in sys.argv
vids = args or sorted(p for p in glob.glob(os.path.expanduser('~/.local/share/prisma/media/**/*'), recursive=True)
                      if p.lower().endswith(('.mp4', '.mov', '.mkv', '.webm')))


def rss_ffmpeg_reverse():
    tot = 0
    for pid in os.listdir('/proc'):
        if not pid.isdigit():
            continue
        try:
            cmd = open(f'/proc/{pid}/cmdline', 'rb').read()
            if b'ffmpeg' not in cmd or b'reverse' not in cmd:
                continue
            for ln in open(f'/proc/{pid}/status'):
                if ln.startswith('VmRSS:'):
                    tot += int(ln.split()[1]) * 1024
        except OSError:
            pass
    return tot


for v in vids:
    dur = N._probe_dur(v)
    d = N._rev_path(v)
    if limpo:
        shutil.rmtree(d, ignore_errors=True)
    T = (dur or 0) * 0.6   # o ponto: 60% do video
    pico, fim = [0], [False]

    def mede():
        while not fim[0]:
            pico[0] = max(pico[0], rss_ffmpeg_reverse())
            time.sleep(0.2)
    threading.Thread(target=mede, daemon=True).start()
    t0 = time.monotonic()
    ok, pct, why = N._rev_state(v, T)
    t_ponto = None
    while True:
        ok, pct, why = N._rev_state(v, T)
        if ok and t_ponto is None:
            t_ponto = time.monotonic() - t0
        if why or N._rev_job(v) is None:
            break
        time.sleep(0.1)
    t_tudo = time.monotonic() - t0
    fim[0] = True
    disco = sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d)) if os.path.isdir(d) else 0
    print(f'{os.path.basename(v)[:50]:50s} {dur / 60:5.1f} min | ponto pronto em {t_ponto if t_ponto is not None else -1:5.1f} s | '
          f'tudo em {t_tudo:6.1f} s ({dur / max(t_tudo, 0.01):4.1f}x tempo real) | disco {disco / 1e9:.2f} GB | '
          f'RAM pico {pico[0] / 1e9:.2f} GB' + (f' | FALHOU: {why}' if why else ''), flush=True)
