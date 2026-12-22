"""(2026-12-09, pedido: "ao dar play no video ele da' uma pequena travada, quero que de' play lisinho") MEDE o ▶: do pedido (e['req'],
o que o /vid vira no _apply_play) ate' o 1o QUADRO NOVO na mao do leitor (_pool_reader) — e quanto tempo a imagem fica parada (o maior
buraco entre dois quadros em volta do ▶). Sem som e com 🔊; num clipe pequeno e nos videos reais da galeria (1080p, decode na GPU), com a
textura do tamanho do app (1280x720).
Roda: .venv/bin/python tests/medir_play.py [video ...]     (sem video = os da galeria; ~1 min)"""
import glob
import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'src'))
os.environ['PRISMA_HIDDEN'] = '1'
import native_synth as N  # noqa: E402

N.WIDTH, N.HEIGHT = 1280, 720
N.FRAME_SIZE = N.WIDTH * N.HEIGHT * 3
REP = 6

args = [a for a in sys.argv[1:] if not a.startswith('--')]
D = tempfile.mkdtemp(prefix='prisma-medir-play-')
clip = D + '/clip.mp4'
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=1920x1080:r=30:d=20', '-f', 'lavfi', '-i', 'sine=f=440:d=20',
                '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '60', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', clip], check=True)
vids = [clip] + (args or sorted(p for p in glob.glob(os.path.expanduser('~/.local/share/prisma/media/**/*'), recursive=True)
                                if p.lower().endswith(('.mp4', '.mov', '.mkv', '.webm'))))


def leitor(path, audio):
    v = {'mode': 'media', 'media_kind': 'video', 'path': path, 'fit': 'fill', 'name': 'x', 'audio': int(audio)}
    e = {'v': v, 'proc': N._spawn_ffmpeg(v, paced=True), 'frame': None, 'win': (1, 1), 'run': True, 't': time.monotonic(),
         'dur': N._probe_dur(path)}
    stamps = []
    e['_stamps'] = stamps
    threading.Thread(target=N._pool_reader, args=(e,), daemon=True).start()

    def olha():   # quando cada quadro novo chega (o leitor troca e['frame'])
        last = None
        while e['run']:
            f = e['frame']
            if f is not None and f is not last:
                stamps.append(time.monotonic())
                last = f
            time.sleep(0.001)
    threading.Thread(target=olha, daemon=True).start()
    if audio:   # o audio_thread de mentira: esvazia o pipe do som
        def drena():
            while e['run']:
                st = getattr(e['proc'], 'audio', None)
                try:
                    if st is None or not st.read(4096):
                        time.sleep(0.02)
                except (ValueError, OSError):
                    time.sleep(0.02)
        threading.Thread(target=drena, daemon=True).start()
    return e


def mede(path, audio):
    e = leitor(path, audio)
    time.sleep(2.0)
    dur = e['dur'] or 10
    lat, gap = [], []
    for i in range(REP):
        T = dur * (0.2 + 0.1 * i)
        if hasattr(N, '_play_prep'):   # (com a PRONTIDAO: a marca e' conhecida antes do ▶)
            N._play_prep(e, (False, T))
            time.sleep(1.5)
        t0 = time.monotonic()
        e['req'] = (False, T)
        while 'req' in e and time.monotonic() - t0 < 5:
            time.sleep(0.001)
        while e.get('n', 0) < 1 and time.monotonic() - t0 < 5:
            time.sleep(0.001)
        t1 = time.monotonic()
        lat.append((t1 - t0) * 1000)
        time.sleep(0.8)
        st = [s for s in e['_stamps'] if t0 - 0.5 < s < t1 + 0.5]
        gap.append(max((b - a for a, b in zip(st, st[1:])), default=0) * 1000)
        time.sleep(0.5)
    e['run'] = False
    time.sleep(0.3)
    N._kill(e['proc'])
    if e.get('prep_proc'):
        N._kill(e['prep_proc'])
    return lat, gap


for v in vids:
    for audio in (0, 1):
        if audio and not N._has_audio(v):
            continue
        lat, gap = mede(v, audio)
        print(f"{os.path.basename(v)[:40]:40s} {'🔊' if audio else '  '} ▶ -> 1o quadro novo: mediana {statistics.median(lat):4.0f} ms, "
              f"pior {max(lat):4.0f} ms | imagem parada: mediana {statistics.median(gap):4.0f} ms, pior {max(gap):4.0f} ms", flush=True)
