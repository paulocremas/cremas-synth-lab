"""padroes que faltam no Groove: eletronica, trap, funk carioca, reggaeton, rock reto"""
import numpy as np, banco as B
PAD={'house':('x...x...x...x...','....x.......x...','..x...x...x...x.'),'techno':('x...x...x...x...','................','x.x.x.x.x.x.x.x.'),'rock':('x.....x.x.......','....x.......x...','x.x.x.x.x.x.x.x.'),
 'rock2':('x.......x.x.....','....x.......x...','x.x.x.x.x.x.x.x.'),'funkc':('x..x..x...x.x...','...x..x....x..x.','x.x.x.x.x.x.x.x.'),'funkc2':('x.......x..x....','...x..x....x..x.','................'),
 'regga':('x...x...x...x...','...x..x....x..x.','x.x.x.x.x.x.x.x.'),'trap':('x......x..x.....','........x.......','x.x.x.x.xxx.x.x.'),'pop':('x..x....x..x....','....x.......x..x','x.x.x.x.x.x.x.x.'),'disco':('x...x...x...x...','....x.......x...','x.xxx.xxx.xxx.xx')}
FA={'house':(118,130),'techno':(124,145),'rock':(84,160),'rock2':(84,160),'funkc':(125,150),'funkc2':(125,150),'regga':(86,104),'trap':(120,155),'pop':(84,130),'disco':(108,128)}
def clip(nm,bpm,seed,seg=32,v=1,crash=True):
    r=np.random.default_rng(seed); S=B.sons(r); R=B.R; y=r.normal(0,.001,(seg+1)*R); s16=R*15/bpm; k_,s_,h_=PAD[nm]; off=int(r.uniform(0,2)*R) if v else 0
    g=dict(k=r.uniform(.7,1),s=r.uniform(.5,1),h=r.uniform(.3,1)); prog=r.choice([0,3,5,7,8,10],4); n=int((seg*R-off)/s16)
    for i in range(n):
        a=int(off+i*s16)+500
        for q,p in(('k',k_),('s',s_),('h',h_)):
            if p[i%16]=='x' and not (q=='k' and i%128>=124 and r.random()<.5):
                z=S[q]*g[q]*r.uniform(.8,1); y[a:a+len(z)]+=z[:len(y)-a]
        if crash and i%128==0: z=S['c']; y[a:a+len(z)]+=z[:len(y)-a]
        if v and i%16==0:
            m=int(16*s16); t=np.arange(m)/R; f=220*2**(prog[i//16%4]/12); z=r.uniform(.02,.06)*sum(np.sin(2*np.pi*f*q*t) for q in(1,1.26,1.5))*np.minimum(1,np.arange(m)/600); y[a:a+m]+=z[:len(y)-a]
        if v and k_[i%16]=='x':
            t=np.arange(int(R*.2))/R; z=.25*np.sin(2*np.pi*55*2**(prog[i//16%4]/12)*t)*np.minimum(1,(.2-t)*60); y[a:a+len(z)]+=z[:len(y)-a]
    y=np.tanh(y*.6); N=B.N
    return np.abs(np.fft.rfft(np.stack([y[(j-1)*N:j*N]*B.W for j in range(1,seg*R//N)]),axis=1)),(off+500)/R
