"""O RELOGIO acerta a batida? (2026-12-17, pedido: "quero saber como fazer uma leitura melhor da musica") Mede o ritmo.Tempo em ritmos
sinteticos de BPM conhecido e nas musicas dadas; --contra compara com o ritmo.py de outro commit (8f5a3e0 = antes do detector novo):

    .venv/bin/python tests/medir_tempo.py [--contra <commit>] [musica.mp3 ...]

Nas musicas a referencia sao as subidas fortes do grave (fraca em rock ao vivo e rap). No ACASO: ~25% "na batida", ~32% "na meia".
"conf" = a chance de a batida estar certa (o antigo media outra coisa); chiado puro da' ~0.4. "passo min" < 0 = o relogio andou pra tras.
A prova que vale pro "1", o contratempo e o dobro/metade = bateristas de verdade: tests/tempo_banco/nota.py."""
import argparse
import os
import subprocess
import sys
import types

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, 'src'))
import ritmo   # noqa: E402

N, rate = 1024, 44100
W = np.hanning(N)


def pcm(p,t=90):
    b=subprocess.run(['ffmpeg','-v','error','-ss','20','-t',str(t),'-i',p,'-vn','-ac','1','-ar','44100','-f','s16le','-'],capture_output=True).stdout
    return np.frombuffer(b,'<i2').astype(np.float32)/32768


def pista(bpm,padrao,tau,f0=55,baixo=0.,seg=40,seed=1):
    r=np.random.default_rng(seed); x=r.normal(0,.002,int(seg*rate)); t=np.arange(int(rate*1.2))/rate
    passo=rate*60/bpm/4; ons=[]
    for i in range(int((seg-2)*rate/passo)):
        if padrao[i%len(padrao)]=='x':
            a=int(i*passo)+333; ph=2*np.pi*(f0*t+ (90/30)*(1-np.exp(-t*30))); g=.8*np.exp(-t/tau)
            at=len(x[a:a+len(t)]); x[a:a+at]+=(g*np.sin(ph))[:at]; ons.append(a)
    if baixo:
        tt=np.arange(len(x))/rate; x+=baixo*np.sin(2*np.pi*(41+14*(np.floor(tt*bpm/60)%3==1))*tt)
    return np.clip(x,-1,1),ons


def clique(bpm, tau, seg=30, seed=3):
    """metronomo seco: cada clique cai num ponto diferente do chunk (um detector linear errava 22% destes)"""
    r = np.random.default_rng(seed); x = r.normal(0, .003, int(seg * rate)); P = 60 / bpm * rate
    for k in range(int(len(x) / P) - 1):
        x[int(k * P):int(k * P) + 3000] += r.normal(0, .5, 3000) * np.exp(-np.arange(3000) / tau)
    return x


def do_commit(commit):
    m = types.ModuleType('ritmo_' + commit)
    exec(subprocess.run(['git', '-C', RAIZ, 'show', commit + ':src/ritmo.py'], capture_output=True, text=True, check=True).stdout, m.__dict__)
    return m


def relogio(mod, x):
    """-> (t, posicao do relogio) por chunk, bpm por chunk, confianca mediana"""
    s = mod.Tempo(rate / N); pos, bp, cf = [], [], []
    for i in range(1, len(x) // N):
        t = i * N / rate; s.update(t, np.abs(np.fft.rfft(x[(i - 1) * N:i * N] * W))); p = s.pos(t)
        pos.append((t, np.nan if p is None else p)); bp.append(s.bpm); cf.append(s.conf)
    return np.array(pos), np.array(bp), float(np.median(cf[430:]))


def firme(bp, bpm):
    """os ultimos 20 s no BPM certo, no dobro ou na metade (erro < 1%)"""
    v = np.maximum(bp[-860:], 1.)
    return (np.abs(np.log2(v / bpm)[:, None] - np.array([-1, 0, 1])).min(1) < .015).mean() > .95


def ancora(x):
    """bumbos: subidas fortes do grave (referencia, sem causalidade)"""
    h=256; y=np.convolve(x,np.ones(200)/200,'same'); e=np.sqrt(np.array([(y[i:i+1024]**2).mean() for i in range(0,len(y)-1024,h)])); d=np.maximum(0,e[4:]-e[:-4]); th=np.percentile(d,97)*.6
    r=[i for i in range(12,len(d)-12) if d[i]==d[i-12:i+13].max() and d[i]>th]; return (np.array(r)+4)*h/44100
def nota(pos,bp,on,ini=12):
    """% dos bumbos a <=60 ms de uma batida OU meia batida do relogio; trocas de BPM >4% por minuto; desvio do bpm"""
    t,p=pos.T; on=on[(on>ini)&(on<t[-1]-.1)]; q=np.interp(on,t,p); T=60/np.interp(on,t,bp); e=abs(((q+.5)%1)-.5)*T; e2=abs(((2*q+.5)%1)-.5)*T/2
    b=bp[t>ini]; m=(t[-1]-ini)/60
    return f'na batida {np.mean(e<.06)*100:3.0f}%  na meia {np.mean(e2<.04)*100:3.0f}%  saltos/min {np.sum(abs(np.diff(b)/b[:-1])>.04)/m:4.1f}  bpm {np.median(b):5.1f} ({np.percentile(b,5):.0f}-{np.percentile(b,95):.0f})'


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--contra'); ap.add_argument('musicas', nargs='*'); arg = ap.parse_args()
    MODS = ([(arg.contra[:7], do_commit(arg.contra))] if arg.contra else []) + [('agora', ritmo)]
    def linha(nome, x, on, extra=''):
        for n, m in MODS:
            pos, bp, cf = relogio(m, x)
            print(f'{nome:16}{n:8}{nota(pos, bp, on)}  conf {cf:.2f}  passo min {np.nanmin(np.diff(pos[:, 1])):+.3f}{extra}', flush=True)
    for nm, (b, pd, tau) in {'4x4 125': (125, 'x...', .08), 'funk 130': (130, 'x..x..x...x.x...', .1), 'lento 78': (78, 'x.....x.x.......', .2), '170': (170, 'x.xx.x..xx......', .06)}.items():
        linha(nm, pista(b, pd, tau, seg=60)[0], np.arange(0, 58, 60 / b) + 333 / 44100)
    cli = [(b, clique(b, tau)) for b in range(72, 180, 4) for tau in (100, 300)]
    bum = [(b, pista(b, pd, .08, seg=32)[0]) for b in range(74, 180, 12)
           for pd in ('x...', 'x..x..x...x.x...', 'x.....x.x.......', 'x.xx.x..xx......', 'x.......x..x....')]
    for n, m in MODS:
        a, d = [firme(relogio(m, x)[1], b) for b, x in cli], [firme(relogio(m, x)[1], b) for b, x in bum]
        print(f'bateria         {n:8}BPM certo (ou dobro/metade): metronomos {sum(a)} de {len(a)}, ritmos de bumbo {sum(d)} de {len(d)}')
    for p in arg.musicas:
        x = pcm(p, 150); on = ancora(x); linha(os.path.basename(p)[:15], x, on, f'  ({len(on)} ataques)')
