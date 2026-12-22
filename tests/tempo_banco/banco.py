"""BANCO DO TEMPO: bateristas de verdade com BPM, batida e "1" conhecidos. Groove MIDI Dataset (Magenta/Google, CC-BY 4.0; 3 MB, fora do git)
tocado por uma bateria simples, sozinha ou com baixo e acorde, -> espectros por chunk em cache. A batida k cai em k*60/bpm; o "1", em k%4 == 0.

    curl -O https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0-midionly.zip   (e descompactar em ~/.cache/prisma-tempo/)
    .venv/bin/python tests/tempo_banco/banco.py        # ~25 s, 1,2 GB de cache em ~/.cache/prisma-tempo/ (PRISMA_TEMPO muda a pasta)"""
import csv,os,struct,sys,numpy as np
from multiprocessing import Pool
A=os.environ.get('PRISMA_TEMPO') or os.path.expanduser('~/.cache/prisma-tempo'); G=A+'/groove/'; N,R=1024,44100; W=np.hanning(N); SEG=48
def midi(p):
    b=open(p,'rb').read(); n,div=struct.unpack('>HH',b[10:14]); i=14; ev=[]; tempo=500000
    for _ in range(n):
        ln=struct.unpack('>I',b[i+4:i+8])[0]; i+=8; e=i+ln; t=0; st=0
        def var(i):
            v=0
            while True:
                c=b[i]; i+=1; v=v<<7|c&127
                if c<128: return v,i
        while i<e:
            d,i=var(i); t+=d
            if b[i]>=128: st=b[i]; i+=1
            if st==255:
                ty=b[i]; l,i=var(i+1)
                if ty==81: tempo=int.from_bytes(b[i:i+3],'big')
                i+=l
            elif st in(240,247): l,i=var(i); i+=l
            else:
                k=st>>4
                if k in(12,13): i+=1
                else:
                    if k==9 and b[i+1]>0: ev.append((t/div,b[i],b[i+1]/127))
                    i+=2
        i=e
    return ev,60e6/tempo
def sons(r):
    t=np.arange(int(R*.5))/R; n=lambda: r.normal(0,1,len(t)); hp=lambda x: np.diff(x,prepend=0)
    sw=lambda f,a,d: np.sin(2*np.pi*(f*t+a*(1-np.exp(-t*30))/30*1.))*np.exp(-t/d)
    br=np.convolve(n(),np.ones(6)/6,'same')
    return {'k':.9*sw(52,90,.12)+.15*hp(n())*np.exp(-t/.004),'s':.35*sw(185,60,.07)+.5*br*np.exp(-t/.08),'h':.22*hp(hp(n()))*np.exp(-t/.025)/2,'o':.2*hp(hp(n()))*np.exp(-t/.18)/2,
            'c':.3*hp(n())*np.exp(-t/.4),'r':.16*hp(hp(n()))*np.exp(-t/.12)/2+.03*np.sin(2*np.pi*3400*t)*np.exp(-t/.15),'t':.6*sw(100,70,.14),'x':.2*br*np.exp(-t/.02)}
MAP={36:'k',35:'k',38:'s',40:'s',37:'x',42:'h',22:'h',44:'h',46:'o',26:'o',49:'c',55:'c',57:'c',52:'c',51:'r',59:'r',53:'r',43:'t',58:'t',45:'t',47:'t',48:'t',50:'t',41:'t'}
def lista():
    return [x for x in csv.DictReader(open(G+'info.csv')) if x['beat_type']=='beat' and x['time_signature']=='4-4' and float(x['duration'])>=40 and 55<=int(x['bpm'])<=215]
def faz(a):
    i,x,v=a; out=f'{A}/cache/{i}_{v}.npy'
    if os.path.exists(out): return
    r=np.random.default_rng(i); ev,bpm=midi(G+x['midi_filename']); S=sons(r); y=r.normal(0,.001,(SEG+1)*R)
    for b,p,ve in ev:
        a0=int(b*60/bpm*R)+500
        if a0<SEG*R:
            s=S[MAP.get(p,'x')]*ve**1.3; y[a0:a0+len(s)]+=s[:len(y)-a0]
    if v:   # baixo e acorde: progressao de 4 compassos (1 acorde por compasso), 1 em 5 trocas antecipada em meia batida; baixo no bumbo
        prog=r.choice([0,3,5,7,8,10],4,replace=False); beat=60/bpm*R; T=np.arange(len(y))/R; nb=int(SEG*R/beat)
        ini=[max(0,int((4*k-(.5 if r.random()<.2 and k else 0))*beat)+500) for k in range(nb//4+2)]
        for k in range(len(ini)-1):
            a0,a1=ini[k],min(ini[k+1],len(y))
            if a0>=len(y): break
            t=T[a0:a1]; f=110*2**(prog[k%4]/12)*2
            y[a0:a1]+=.035*sum(np.sin(2*np.pi*f*m*q*t)/m for m in(1,2,3) for q in(1,1.26,1.498))*np.minimum(1,np.arange(a1-a0)/900)
        for b,p,ve in ev:
            if MAP.get(p)=='k' and r.random()<.8:
                a0=int(b*60/bpm*R)+500; k=np.searchsorted(ini,a0+50)-1; t=np.arange(int(R*.22))/R
                s=.3*np.sin(2*np.pi*55*2**(prog[max(0,k)%4]/12)*t)*np.minimum(1,t*300)*np.minimum(1,(.22-t)*60)
                if a0<SEG*R: y[a0:a0+len(s)]+=s[:len(y)-a0]
    y=np.tanh(y*.6)
    np.save(out,np.abs(np.fft.rfft(np.stack([y[(j-1)*N:j*N]*W for j in range(1,SEG*R//N)]),axis=1)).astype(np.float16))
if __name__=='__main__':
    os.makedirs(A+'/cache',exist_ok=True); L=lista()
    with Pool(8) as p: p.map(faz,[(i,x,v) for i,x in enumerate(L) for v in(0,1)],chunksize=4)
    print(len(L),'levadas x 2 no cache')
