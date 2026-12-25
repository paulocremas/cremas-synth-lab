"""AUDITORIA VISUAL do painel numa largura: alvos < 24 px, contraste, tamanho de fonte e texto cortado, por superfície e por pele.
Sobe o dash isolado dos gestos (tuning temporário, portas de GESTOS_SLOT). Só mede: não grava nada fora da SAIDA.
    GESTOS_SLOT=1 .venv/bin/python design/revisao-mapa/ferramentas/audita.py 1280 720 /tmp/a1280.json     (~20 s; até 3 larguras juntas, um slot cada)
Limites: não vê texto dentro de svg; onde o fundo é imagem (prévia) o contraste não conta; o corte só pega elemento com overflow escondido."""
import json, os, sys, time, shutil
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tests'))
W, H, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
sys.argv = sys.argv[:1]
import dash_gestos as T
MEDE = r"""
const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
const rgba = s => { cv.clearRect(0,0,1,1); cv.fillStyle='#000'; cv.fillStyle=s; cv.fillRect(0,0,1,1); const d=cv.getImageData(0,0,1,1).data; return [d[0],d[1],d[2],d[3]/255]; };
const pai = e => e.parentElement || (e.getRootNode() && e.getRootNode().host) || null;
const fundo = e => { const ps=[]; let img=false; for (let x=e; x; x=pai(x)){ const s=getComputedStyle(x); if (s.backgroundImage!=='none') img=true; const c=rgba(s.backgroundColor); if (c[3]>0) ps.push(c); if (c[3]>=.99) break; }
  let b=[0,0,0]; for (const c of ps.reverse()) b=b.map((v,i)=>v*(1-c[3])+c[i]*c[3]); return [b,img]; };
const lum = c => { const f=c.map(v=>{v/=255; return v<=.03928?v/12.92:((v+.055)/1.055)**2.4}); return .2126*f[0]+.7152*f[1]+.0722*f[2]; };
const opac = e => { let o=1; for (let x=e; x; x=pai(x)) o*=+getComputedStyle(x).opacity; return o; };
const medir = (raiz) => { const T=[], A=[]; if (!raiz) return null;
  const vis = r => r.width>0 && r.height>0 && r.right>0 && r.bottom>0 && r.left<innerWidth && r.top<innerHeight;
  for (const e of raiz.querySelectorAll('*')){
    if (e.closest('svg')) continue;
    const r=e.getBoundingClientRect(); if (!vis(r)) continue; const s=getComputedStyle(e); if (s.visibility==='hidden') continue;
    const tx=[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent.trim()).join(' ').trim();
    if (tx){ const [b,img]=fundo(e), c0=rgba(s.color), o=c0[3]*opac(e), c=c0.slice(0,3).map((v,i)=>v*o+b[i]*(1-o)); const a=lum(c), d=lum(b);
      T.push({t:tx.slice(0,40), cl:(e.className&&e.className.baseVal===undefined?e.className:'')||e.tagName, px:Math.round(parseFloat(s.fontSize)*10)/10, k:Math.round((Math.max(a,d)+.05)/(Math.min(a,d)+.05)*100)/100, img,
        corta: s.overflowX!=='visible' && e.scrollWidth>e.clientWidth+1 }); }
    if (e.matches('button, select, input, [data-k], [data-x], [data-q], [data-a], [data-pi], [data-mv], [data-cena], [data-solto], .bar, h3')) A.push({cl:(e.className||e.tagName)+'', t:(e.textContent||e.title||'').trim().slice(0,24), w:Math.round(r.width), h:Math.round(r.height)});
  }
  const ks=T.filter(x=>!x.img); const px={}; for (const x of T) px[x.px]=(px[x.px]||0)+1;
  return {textos:T.length, px, k45:ks.filter(x=>x.k<4.5).length, k3:ks.filter(x=>x.k<3).length, piores:ks.sort((a,b)=>a.k-b.k).slice(0,8), cortados:T.filter(x=>x.corta).map(x=>x.t).slice(0,14), nCort:T.filter(x=>x.corta).length,
    alvos:A.length, a24:A.filter(x=>Math.min(x.w,x.h)<24).length, menores:Object.values(A.filter(x=>Math.min(x.w,x.h)<24).reduce((m,x)=>{ const k=x.cl.split(' ')[0]; if(!m[k]) m[k]={...x,n:0}; m[k].n++; m[k].h=Math.min(m[k].h,x.h); m[k].w=Math.min(m[k].w,x.w); return m; },{})).slice(0,16)}; };
"""
R = {}
c, br, tmp, _ = T.boot()
try:
    c.send('Emulation.setDeviceMetricsOverride', width=W, height=H, deviceScaleFactor=1, mobile=False)
    T.v6_open(c); time.sleep(.6)
    c.js(f"const k = {T.KX('Contornar')}; applyPreset(k, 0, knobsOf(stackOf(k)[0].file)[1], 'drop'); return 1"); time.sleep(.6)   # um movimento: o Q e os plugues aparecem
    def m(nome, raiz):
        R[nome] = c.js(MEDE + f"return medir({raiz})")
    def limpa():
        c.js("document.querySelectorAll('.nmenu').forEach(x => x.remove()); if (drawer) openDrawer(drawer); document.body.classList.remove('cn-open'); return 1"); T.tecm(c, 'Escape'); time.sleep(.25)
    m('topo', "document.querySelector('#top')"); m('mapa', "MAPAV.sh")
    T.foca(c, T.RX('Contornar'), 0, 'lente'); time.sleep(.4); m('lente', "MAPAV.sh.querySelector('.painel')"); limpa()
    T.foca(c, T.RX('Contornar'), 0, 'qm'); time.sleep(.4); m('q', "MAPAV.sh.querySelector('.painel')"); limpa()
    T.tecm(c, 'k', mods=2); time.sleep(.4); m('paleta', "MAPAV.sh.querySelector('.pal')"); limpa()
    T.foca(c, T.RX('Contornar'), 1); T.tecm(c, 'l'); time.sleep(.4); m('lista-L', "MAPAV.sh.querySelector('.pal')"); limpa()
    T.foca(c, T.RX('Contornar'), 0); T.tecm(c, 'Enter'); time.sleep(.4); m('lista-ligar', "MAPAV.sh.querySelector('.pal')"); limpa()
    c.js(f"menuOf({T.KX('Contornar')}, 0); return 1"); time.sleep(.4); m('menu', "document.querySelector('.nmenu')"); limpa()
    c.js("abreCenas(true); return 1"); time.sleep(.4); m('cenas', "document.querySelector('#left')"); limpa()
    c.js("openDrawer('eq', 'entrada'); return 1"); time.sleep(.5); m('equipamento', "document.querySelector('#eq')"); limpa()
    # peles: contraste do mapa e do topo, e se as cores mudam
    P = {}
    for sk in c.js("return Object.keys(SKINS)"):
        c.js(f"setSkin({json.dumps(sk)}); return 1"); time.sleep(.3)
        P[sk] = c.js(MEDE + """const m = medir(MAPAV.sh), t = medir(document.querySelector('#top')), g = s => { const e = MAPAV.sh.querySelector(s); return e ? [getComputedStyle(e).backgroundColor, getComputedStyle(e).borderColor, getComputedStyle(e).color].join(' | ') : null; };
          abreCenas(true); const cn = medir(document.querySelector('#left')); document.body.classList.remove('cn-open');
          return {mapa_k45: m.k45, mapa_pior: (m.piores[0] || {}).k, topo_k45: t.k45, cenas_k45: cn && cn.k45, cenas_pior: cn && (cn.piores[0] || {}).k, caixa: g('.bx'), titulo: g('.bx h3'), fundo: getComputedStyle(document.querySelector('#mapa')).backgroundColor, rola: g('.rola')}""")
    c.js("setSkin('atual'); return 1"); R['peles'] = P
    R['scrollx'] = c.js("return [document.documentElement.scrollWidth, innerWidth]")
finally:
    T.kill_browser(br); shutil.rmtree(tmp, ignore_errors=True)
json.dump(R, open(out, 'w'), ensure_ascii=False, indent=1)
