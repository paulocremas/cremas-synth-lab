"""QUANTO O RELOGIO ACERTA no banco (banco.py primeiro), ~6 s por ritmo.py:

    .venv/bin/python tests/tempo_banco/nota.py [--prova] [commit ou caminho de um ritmo.py ...]      # sem nada = src/ritmo.py de agora

Padrao = os bateristas do TREINO (pra mexer e ajustar). --prova = os 6 que o MOLDE nunca viu: so' pra conferencia final, nunca pra ajustar.
certo/dobro/metade/outro = o BPM; fase = na batida (contando dobro/metade); contra = no contratempo; um = o "1" certo (acaso ~15%)."""
import sys,os,collections,importlib.util,numpy as np
from multiprocessing import Pool
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import banco as B; A=B.A
RAIZ=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
L=B.lista(); DEV={'drummer1','drummer5','drummer3','drummer6'}
def mod(p):
    s=importlib.util.spec_from_file_location('m'+str(abs(hash(p))),p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def um(a):
    p,i,v=a[:3]; m=mod(p)
    for k,w in (a[3] if len(a)>3 else {}).items(): setattr(m.Tempo,k,w)
    tb=tp=0; ub=up=None; x=L[i]; bpm=float(x['bpm']); sp=np.load(f'{A}/cache/{i}_{v}.npy').astype(np.float32); s=m.Tempo(); o=[]
    fim=min(float(x['duration']),B.SEG)
    for j in range(len(sp)):
        t=(j+1)*1024/44100; s.update(t,sp[j])
        if t>20 and s.bpm:
            if ub and abs(s.bpm/ub-1)>.04: tb+=1
            if up is not None and s.p0!=up: tp+=1
            ub,up=s.bpm,s.p0
        if 20<t<fim and j%20==0 and s.bpm:
            T=(t-500/44100+.012)*bpm/60       # batida verdadeira neste instante (o ataque e' visto ~meio chunk depois)
            po=s.pos(t); ba=s.phase(t)[1]*4; o.append((s.bpm,T,po,ba,getattr(s,'conf1',1),getattr(s,'conf_b',s.conf)))
    if not o: return None
    o=np.array(o,float); rz=np.log2(o[:,0]/bpm); niv=np.round(rz); ok=abs(rz-niv)<.05
    k=2.**niv; e=(o[:,2]-o[:,1]*k+.5)%1-.5                    # fase contra a grade da verdade no nivel dele
    # nivel dobro: a batida dele cai em batida OU contratempo verdadeiros (sempre na grade). nivel metade: idem se cair em batida
    cla=np.where(~ok,'outro',np.where(niv==0,'certo',np.where(niv>0,'dobro','metade')))
    c=collections.Counter(cla); n=len(o); f=ok&(abs(e)<.17); contra=ok&(abs(abs(e)-.5)<.17)
    eb=(o[:,3]-o[:,1]+2)%4-2; um_=(niv==0)&ok&(abs(eb)<.2)
    return dict(i=i,v=v,st=x['style'].split('/')[0],bpm=bpm,**{q:c[q]/n for q in('certo','dobro','metade','outro')},fase=f.mean(),contra=contra.mean(),um=um_.mean(),conf=np.median(o[:,5]),firme1=np.mean(o[:,4]>0),um_f=(um_&(o[:,4]>0)).mean(),med=np.median(o[:,0]),tb=tb*60/max(1,fim-20),tp=tp*60/max(1,fim-20),amostras=np.c_[f,um_,o[:,5],o[:,4],ok])
def roda(p,grupo='dev',vs=(0,1),par={}):
    I=[i for i,x in enumerate(L) if (x['drummer'] in DEV)==(grupo=='dev')]
    with Pool(10) as P: r=[q for q in P.map(um,[(p,i,v,par) for v in vs for i in I],chunksize=3) if q]
    return r
def linha(n,r):
    for v in(0,1):
        q=[x for x in r if x['v']==v]
        if q: print(f'{n:12}{"banda" if v else "bateria":8}n={len(q):3} '+' '.join(f'{k} {100*np.mean([x[k] for x in q]):3.0f}%' for k in('certo','dobro','metade','outro','fase','contra','um',))+f' | trocas/min bpm {np.mean([x["tb"] for x in q]):.2f} um {np.mean([x["tp"] for x in q]):.2f}',flush=True)
if __name__=='__main__':
    import subprocess,tempfile
    a=sys.argv[1:]; g='prova' if '--prova' in a else 'dev'
    for p in [x for x in a if x!='--prova'] or [RAIZ+'/src/ritmo.py']:
        nome=p[:12] if not os.path.exists(p) else os.path.basename(p)[:12]
        if not os.path.exists(p):
            f=tempfile.NamedTemporaryFile('w',suffix='.py',delete=False); f.write(subprocess.run(['git','-C',RAIZ,'show',p+':src/ritmo.py'],capture_output=True,text=True,check=True).stdout); f.close(); p=f.name
        linha(nome,roda(p,g))
