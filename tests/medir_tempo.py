"""O RELOGIO acerta a batida? (2026-12-17, pedido: "quero saber como fazer uma leitura melhor da musica") Compara o ritmo.Tempo de hoje com
uma PROVA de detector novo (classe Novo, so' aqui: nao esta' no motor), em ritmos sinteticos de BPM conhecido e nas musicas dadas:

    .venv/bin/python tests/medir_tempo.py [musica.mp3 ...]

Nas musicas a referencia sao as subidas fortes do grave (fraca em rock ao vivo e rap). No ACASO: ~25% "na batida", ~32% "na meia"."""
import collections
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))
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


def hoje(x):
    """o Tempo de hoje -> (instantes das batidas do relogio, bpm por segundo)"""
    t_=ritmo.Tempo(); pos=[];bp=[]
    for i in range(1,len(x)//1024):
        t=i*1024/44100; t_.update(t,np.abs(np.fft.rfft(x[(i-1)*1024:i*1024]*W))); p=t_.pos(t); pos.append((t,p if p is not None else np.nan)); bp.append(t_.bpm)
    return np.array(pos),np.array(bp)
class Novo:
    """prova: ataques em 3 faixas (grave pesa mais), hop 512, autocorrelacao em pente 10 s, fase pelo pulso inteiro e troca so' com folga"""
    H=512
    def __init__(s): s.f=44100/s.H; s.env=collections.deque(maxlen=int(s.f*10)); s.low=collections.deque(maxlen=int(s.f*10)); s.prev=None; s.bpm=0.; s.t0=None; s.cand=0; s.m=None
    def up(s,t,w):
        sp=np.log1p(100*np.abs(np.fft.rfft(w*W))); n=len(sp)
        if s.prev is not None:
            d=np.maximum(0,sp-s.prev); v=np.array([d[1:5].mean(),d[5:60].mean(),d[60:].mean()])
            s.m=v if s.m is None else s.m*.998+v*.002; q=v/np.maximum(s.m,1e-3); s.env.append(float(q@[.5,.3,.2])); s.low.append(float(q[0]))
        s.prev=sp; s.n=getattr(s,'n',0)+1
        if s.n%int(s.f)==0 and len(s.env)>s.f*4: s.est(t)
    def est(s,t):
        x=np.array(s.env); k=int(s.f*.6); x=np.maximum(0,x-np.convolve(np.pad(x,k//2,'edge'),np.ones(k)/k,'same')[k//2:k//2+len(x)]); n=len(x)
        F=np.fft.rfft(x,4*n); ac=np.fft.irfft(abs(F)**2)[:n]/np.arange(n,0,-1).clip(n*.3); ac/=ac[0]+1e-9
        B=np.arange(70,180,.25); L=60*s.f/B; g=lambda l: np.interp(l,np.arange(n),ac)
        sc=(g(L)+.7*g(2*L)+.5*g(3*L)+.7*g(4*L)+.3*g(8*L))*np.exp(-.5*(np.log2(B/120)/.8)**2)
        i=int(sc.argmax()); b=B[i]
        if s.bpm:
            j=int(abs(B-s.bpm).argmin()); lo,hi=max(0,j-8),j+9; loc=lo+int(sc[lo:hi].argmax())
            if abs(b/s.bpm-1)>.03:
                s.cand=s.cand+1 if sc[i]>1.15*sc[loc] else 0
                if s.cand<4: b=B[loc]
                else: s.cand=0
            else: s.cand=0
        novo=b if not s.bpm or abs(b/s.bpm-1)>.03 else s.bpm*.7+b*.3
        T=60/novo; ts=t-(n-1-np.arange(n))/s.f; wt=np.exp(-(t-ts)/5)*x     # fase: media circular do ataque, com o grave
        z=(wt*np.exp(2j*np.pi*ts/T)).sum(); 
        ph=np.linspace(0,1,64,endpoint=False); pr=[(wt*np.exp(-.5*((((ts/T-p+.5)%1)-.5)*T/.03)**2)).sum() for p in ph]; alvo=ph[int(np.argmax(pr))]
        if s.t0 is None: s.t0=alvo*T
        else:
            p=(t-s.t0)*s.bpm/60; s.t0=t-p*T; e=((alvo-(s.t0/T)%1+.5)%1)-.5
            s.er=getattr(s,'er',0)+1 if abs(e)>.2 else 0
            if abs(e)<=.2: s.t0+=e*T*.4
            elif s.er>=3: s.t0+=e*T; s.er=0
        s.bpm=novo
def novo(x):
    s=Novo(); pos=[];bp=[]
    for e in range(1024,len(x),512):
        t=e/44100; s.up(t,x[e-1024:e]); pos.append((t,(t-s.t0)*s.bpm/60 if s.t0 is not None else np.nan)); bp.append(s.bpm)
    return np.array(pos),np.array(bp)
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
    for nm, (b, pd, tau) in {'4x4 125': (125, 'x...', .08), 'funk 130': (130, 'x..x..x...x.x...', .1), 'lento 78': (78, 'x.....x.x.......', .2), '170': (170, 'x.xx.x..xx......', .06)}.items():
        x, _ = pista(b, pd, tau, seg=60); on = np.arange(0, 58, 60 / b) + 333 / 44100
        for n, f in (('hoje', hoje), ('novo', novo)): print(f'{nm:16}{n} {nota(*f(x), on)}')
    for p in sys.argv[1:]:
        x = pcm(p, 150); on = ancora(x)
        for n, f in (('hoje', hoje), ('novo', novo)): print(f'{os.path.basename(p)[:16]:16}{n} {nota(*f(x), on)} ({len(on)} ataques)')
