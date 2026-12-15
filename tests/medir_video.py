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
# o invertido com som, EM PEDACOS (12-09): clipe de 12 s com o NUMERO do quadro em binario (9 listras: imune a compressao; o brilho
# 1 nivel por quadro nao separa o crf 21 de um quadro repetido) = 3 pedacos de 5 s; a lista anda 359, 358, ... 0 sem pular nem repetir
binc = D + '/bin.mp4'
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', "color=c=black:s=144x32:r=30:d=12,format=gray,geq=lum='255*mod(floor(N/pow(2,floor(X/16))),2)'",
                '-f', 'lavfi', '-i', 'sine=f=440:d=12', '-c:v', 'libx264', '-g', '15', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', binc], check=True)
def dec(lst, ss=0.0):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', f'{ss:.3f}', '-f', 'concat', '-safe', '0', '-i', lst, '-vf', 'format=gray',
                          '-f', 'rawvideo', '-'], capture_output=True).stdout
    n, out = 144 * 32, []
    for i in range(0, len(raw) - n + 1, n):
        a_ = np.frombuffer(raw[i:i + n], np.uint8).reshape(32, 144)
        out.append(sum(1 << k for k in range(9) if a_[:, k * 16 + 4:k * 16 + 12].mean() > 128))
    return out
d = N._rev_path(binc)
shutil.rmtree(d, ignore_errors=True)
_orig_piece = N._rev_render_piece
def _devagar(path, j, k):   # os outros pedacos atrasam: a lista PARCIAL (so' o do ponto pronto) fica visivel pro teste
    if k != 2:
        time.sleep(1.5)
    _orig_piece(path, j, k)
N._rev_render_piece = _devagar
t0 = time.monotonic()
N._rev_job(binc, 11.5)   # o ponto 11,5 s = o ultimo pedaco primeiro
while N._rev_pick(binc, 0.5) is None and time.monotonic() - t0 < 30:
    time.sleep(0.05)
pk = N._rev_pick(binc, 0.5)
ok(pk is not None and abs(pk[1] - 0.5) < 0.01, f'o pedaco do ponto fica pronto e ja\' toca: {pk and pk[1:]} em {time.monotonic() - t0:.1f} s')
ok(pk is not None and pk[2], 'so\' o pedaco do ponto pronto = lista PARCIAL')
if pk and pk[2]:
    qp = dec(pk[0], pk[1])
    ok(qp[:2] == [344, 343], f'lista parcial no ponto: {qp[:2]} (esperado 344, 343)')
while N._rev_job(binc) is not None and time.monotonic() - t0 < 30:
    time.sleep(0.05)
N._rev_render_piece = _orig_piece
full = os.path.join(d, 'todos.txt')
ok(os.path.isfile(full), 'todos os pedacos prontos -> todos.txt')
qs_ = dec(full)
ok(qs_ == list(range(359, -1, -1)), f'invertido inteiro = os 360 quadros de tras pra frente, emendas inclusive ({len(qs_)}; {qs_[:2]}..{qs_[148:152]}..{qs_[-2:]})')
pr = subprocess.run(['ffprobe', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', full, '-show_entries', 'stream=codec_type', '-of', 'csv=p=0'], capture_output=True, text=True).stdout.split()
ok('audio' in pr and 'video' in pr, f'invertido tem video E som: {pr}')
q2 = dec(full, 6.0)   # busca no tempo invertido 6,0 s = quadro 359 - 180 (no meio do 2o pedaco)
ok(q2[:1] == [179], f'busca na lista: 6,0 s do invertido = quadro 179 ({q2[:1]})')
# falha chega com MOTIVO (arquivo que nao e' video)
bad = D + '/ruim.mp4'
open(bad, 'wb').write(b'nada')
jb = N._rev_job(bad)
ok(jb is not None and jb['st'] == 'fail' and jb['why'], f'falha com motivo: {jb and jb.get("why")}')
st = N._rev_state(bad, 0.0)
ok(st[0] is False and st[2], f'_rev_state da falha: {st}')
N._rev_forget(bad)
ok(bad not in N._rev_jobs, 'apagar o ◀ esquece a falha (apertar de novo tenta de novo)')
print('falhas:', len(falhas))
shutil.rmtree(D, ignore_errors=True)
sys.exit(1 if falhas else 0)
