"""(2026-12-08) MEDE o leitor de video (_pool_reader) num clipe em que o BRILHO = o numero do quadro: pausa (para e retoma do ponto),
▶ pausado (mostra o quadro da marca), busca, inverter com som — sem e com 🔊. Base pra medir o "play liso" (HANDOFF 12-09).
Roda: .venv/bin/python tests/medir_video.py      (~30 s; nao abre janela; cache e clipe numa pasta temporaria)"""
import os, sys, time, threading, subprocess, tempfile, shutil, numpy as np
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(REPO, 'src'))
os.environ['PRISMA_HIDDEN'] = '1'
D = tempfile.mkdtemp(prefix='prisma-medir-video-')
os.environ['XDG_CACHE_HOME'] = D + '/cache'   # o invertido em cache de teste (nao no ~/.cache)
import native_synth as N
clip = D + '/num.mp4'
if not os.path.exists(clip):
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', "color=c=black:s=64x48:r=30:d=6,format=gray,geq=lum='N+40'",
                    '-f', 'lavfi', '-i', 'sine=f=440:d=6', '-c:v', 'libx264', '-g', '15', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', clip], check=True)
# tabela brilho -> quadro (decodificado pelo mesmo caminho, sem busca)
raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', clip, '-vf', 'fps=30,' + N._fit_vf('fill', 64, 48), '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'],
                     capture_output=True, check=True).stdout
means = [np.frombuffer(raw[i:i + N.FRAME_SIZE], np.uint8).mean() for i in range(0, len(raw) - N.FRAME_SIZE + 1, N.FRAME_SIZE)]
def quadro(f):
    m = np.frombuffer(f, np.uint8).mean() if not isinstance(f, np.ndarray) else f.mean()
    return int(np.argmin([abs(m - x) for x in means]))
print('clipe:', len(means), 'quadros')
def leitor(audio):
    v = {'mode': 'media', 'media_kind': 'video', 'path': clip, 'fit': 'fill', 'name': 'num', 'audio': int(audio)}
    e = {'v': v, 'proc': N._spawn_ffmpeg(v, paced=True), 'frame': None, 'win': (1, 1), 'run': True, 't': time.monotonic(), 'dur': N._probe_dur(clip)}
    threading.Thread(target=N._pool_reader, args=(e,), daemon=True).start()
    if audio:   # o audio_thread de mentira: esvazia o pipe do som (senao o ffmpeg trava no pipe cheio)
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
falhas = []
def ok(cond, msg):
    print(('ok    ' if cond else 'FALHA ') + msg, flush=True)
    if not cond: falhas.append(msg)
for audio in (0, 1):
    tag = 'com 🔊' if audio else 'sem som'
    e = leitor(audio); time.sleep(1.5)
    q0 = quadro(e['frame']); e['pausa'] = True; time.sleep(0.3); qa = quadro(e['frame']); na = e['n']
    time.sleep(1.2); qb = quadro(e['frame'])
    ok(qa == qb and e['n'] == na, f'{tag}: pausado o quadro nao anda ({qa} -> {qb})')
    ok(time.monotonic() - e['t'] < 0.3, f'{tag}: pausado nao parece travado (e[t] renovado)')
    if audio:
        time.sleep(0.3); ok(e['proc'].poll() is not None, f'{tag}: pausado o ffmpeg morreu (o som para)')
    # ▶ pausado: vai pra marca (2,0 s = quadro 60) e mostra esse quadro, segue pausado
    e['req'] = (False, 2.0); time.sleep(1.0); qm = quadro(e['frame']); time.sleep(0.6); qm2 = quadro(e['frame'])
    ok(abs(qm - 60) <= 1 and qm == qm2, f'{tag}: ▶ pausado mostra o quadro da marca e segue pausado ({qm}, {qm2}; esperado 60)')
    e['pausa'] = False; time.sleep(1.0); qr = quadro(e['frame'])
    ok(65 <= qr <= 100, f'{tag}: soltou a pausa: segue da marca ({qr}; esperado ~90)')
    # pausa e solta SEM ▶: segue de onde parou (com 🔊 o ffmpeg renasce no ponto)
    time.sleep(0.5); e['pausa'] = True; time.sleep(0.5); qp = quadro(e['frame']); e['pausa'] = False; time.sleep(0.7); qd = quadro(e['frame'])
    ok(qp < qd <= qp + 30, f'{tag}: pausa e solta: segue de onde parou ({qp} -> {qd})')
    # busca tocando: 4,0 s = quadro 120
    e['req'] = (False, 4.0); time.sleep(0.5); qs = quadro(e['frame'])
    ok(118 <= qs <= 120 + 20, f'{tag}: busca no 4,0 s ({qs}; esperado ~120-135)')
    e['run'] = False; time.sleep(0.3); N._kill(e['proc'])
# o invertido com som
out = N._rev_path(clip)
if os.path.exists(out): os.unlink(out)
N._render_rev(clip, out)
pr = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,duration', '-of', 'csv=p=0', out], capture_output=True, text=True).stdout.split()
ok(any(x.startswith('audio') for x in pr) and any(x.startswith('video') for x in pr), f'invertido tem video E som: {pr}')
raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', out, '-vf', N._fit_vf('fill', 64, 48), '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True).stdout
qs_ = [quadro(raw[i:i + N.FRAME_SIZE]) for i in range(0, 3 * N.FRAME_SIZE, N.FRAME_SIZE)]
ok(qs_[0] >= 176 and qs_[1] < qs_[0], f'invertido comeca do fim e anda pra tras: {qs_}')
print('falhas:', len(falhas))
shutil.rmtree(D, ignore_errors=True)
sys.exit(1 if falhas else 0)
