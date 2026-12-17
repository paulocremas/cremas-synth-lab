"""TREINA o ritmo.Tempo.MOLDE (82 numeros, ~1 min): pra cada janela de 10 s, 7 andamentos candidatos x 48 posicoes do "1"; o molde aprende a
dar a maior nota pra certa (regressao softmax, sem rede). Usa as contas do proprio Tempo (_perfil, env). Imprime a tabela pra colar no ritmo.py.

    .venv/bin/python tests/tempo_banco/treina.py            # so' os bateristas do treino + os ritmos eletronicos do sint.py
"""
import os,sys,numpy as np; from multiprocessing import Pool
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import banco as B, sint; from nota import DEV,RAIZ
sys.path.insert(0,RAIZ+'/src'); from ritmo import Tempo
L=B.lista()
def pente(s,E):   # = a 1a metade do Tempo._estimate
    x=E@(.5,.15,.15,.2,0.); k=int(s.fps*.6)|1; x=np.maximum(0,x-np.convolve(np.pad(x,k//2,'edge'),np.ones(k)/k,'valid')); n=len(x)
    ac=np.fft.irfft(abs(np.fft.rfft(x,4*n))**2)[:n]/np.maximum(np.arange(n,0,-1),n*.3); ac/=ac[0]+1e-9; l=60*s.fps/s.bpms
    return s.peso*sum(q*np.interp(m*l,np.arange(n),ac) for m,q in((1,1.),(2,.7),(3,.5),(4,.7),(8,.3)))
def ex(sp,bpm,t0,fim):
    s=Tempo(); s._estimate=lambda *a: None; out=[]
    while bpm<70: bpm*=2
    if bpm>=179: return out
    for j in range(len(sp)):
        t=(j+1)*1024/44100; s.update(t,sp[j].astype(np.float32))
        if j%86 or not 9<t<fim: continue
        E=np.asarray(s.env); nt=pente(s,E); pk=np.where((nt[1:-1]>=nt[:-2])&(nt[1:-1]>nt[2:]))[0]+1; bs=[s.bpms[i] for i in pk[np.argsort(-nt[pk])][:7]]
        if not any(abs(b/bpm-1)<.025 for b in bs): bs[-1]=bpm
        bs=np.array((bs+[bs[0]]*7)[:7]); T=(t-t0+.012)*bpm/60%4
        out.append((np.stack([s._perfil(E,b).transpose(1,0,2).reshape(48,80) for b in bs]).astype(np.float32),np.interp(bs,s.bpms,nt),np.log2(bs/120),(-T*12)%48,abs(bs/bpm-1)<.025))
    return out
def job(a):
    if a[0]=='g': x=L[a[1]]; return ex(np.load(f'{B.A}/cache/{a[1]}_{a[2]}.npy'),float(x['bpm']),500/44100,min(float(x['duration']),B.SEG))
    sp,t0=sint.clip(a[1],a[2],a[3],v=a[3]%3>0,crash=a[3]%2>0); return ex(sp,a[2],t0,32)
if __name__=='__main__':
    r=np.random.default_rng(0); J=[('g',i,v) for i,x in enumerate(L) if x['drummer'] in DEV for v in(0,1)]
    J+=[('s',nm,float(r.uniform(*sint.FA[nm])),k*100+q) for k,nm in enumerate(sint.PAD) for q in range(10)]
    with Pool(10) as p: R=p.map(job,J,chunksize=3)
    D=[q for o in R for q in o]; pes=np.array([1. if a[0]=='g' else .6 for a,o in zip(J,R) for _ in o]); X,n,l,s,ok=(np.stack([q[k] for q in D]) for k in range(5)); N=len(X)
    d=np.abs((np.arange(48)[None]-s[:,None]+24)%48-24); alvo=((d<=1.6)[:,None]*ok[:,:,None]).astype(float)
    w=np.zeros(82); m=np.zeros(82); v=np.zeros(82); it=900
    nota=lambda I: X[I].astype(float)@w[:80]+(w[80]*n[I]*10+w[81]*l[I]**2)[:,:,None]
    for k in range(1,it+1):
        I=r.choice(N,384); z=nota(I).reshape(384,-1); p=np.exp(z-z.max(1,keepdims=True)); p/=p.sum(1,keepdims=True); pa=p*alvo[I].reshape(384,-1); pa/=pa.sum(1,keepdims=True)+1e-12
        e=((p-pa)*pes[I][:,None]).reshape(384,7,48); es=e.sum(2); g=np.r_[np.einsum('ncs,ncsf->f',e,X[I])/384+.01*w[:80],(es*n[I]*10).mean(0).sum(),(es*l[I]**2).mean(0).sum()]
        m=.9*m+.1*g; v=.99*v+.01*g*g; w-=.05*(.5 if k>it*.6 else 1)*(.3 if k>it*.85 else 1)*(m/(1-.9**k))/(np.sqrt(v/(1-.99**k))+1e-8)
    I=np.arange(0,N,3); b=np.concatenate([nota(I[k:k+300]).reshape(-1,336).argmax(1) for k in range(0,len(I),300)]); c,h=b//48,b%48; o=ok[I,c]; di=(h-s[I]+24)%48-24
    print(N,'janelas | no treino, uma janela so: andamento %.0f%%, batida %.0f%%, "1" %.0f%%'%tuple(100*q.mean() for q in(o,o&(abs((di+6)%12-6)<=2),o&(abs(di)<=2))))
    print('    MOLDE = np.array((\n'+',\n'.join('        ('+', '.join(f'{q+0.:.1f}' for q in f)+')' for f in w[:80].reshape(5,16))+'))'); print(f'    P_NOTA, P_BPM = {w[80]*10:.1f}, {w[81]:.1f}')
