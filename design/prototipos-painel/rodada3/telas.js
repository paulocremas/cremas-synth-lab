/* Uma tela por vez: telas.html?f=1|2|3|adsr&e=normal|lente|trilho|adsr|grande. Rascunho parado (sem clique): a cena é UMA, as três fusões
   só mudam o arranjo. Nomes e knobs = os de shaders/presets/atomos e de dash_data (MODULES, MOV_MODES, EVENTS, LFO_SHAPES). */
const Q=new URLSearchParams(location.search),F=Q.get('f')||'1',E=Q.get('e')||'normal',Z=document.getElementById('z');
const U=Math.max(1,1+(Math.min(innerWidth/1280,innerHeight/720)-1)*.7);   // tela maior: 70% vira letra maior, 30% vira espaço
const W=innerWidth/U,H=innerHeight/U;Z.style.cssText=`width:${W}px;height:${H}px;zoom:${U}`;
const L=E=='lente',TR=E=='trilho',AD=E=='adsr',GR=E=='grande';
/* ── a cena ── controle = [nome, valor, quem, rótulo, extra] ; extra: p pegou · fis posição física (esperando) · lo/hi faixa · vivo agora
   · g tipo (∿ contínuo ! gatilho ⌒ ADSR ∞ sem fim) · mais outro no mesmo knob · off pausado · op/os seletor */
const M='mao',c=(n,v,q=M,r='',o={})=>({n,v,q,r,...o});
const FV=AD||F=='adsr'?63:12;   // grão · força anda de 12 a 85: parado = 12; no nível 70 = 63
const S={
A1:{nm:'câmera',im:'cam',cs:[],inf:['<b>C922</b> 720p 60','<span class=bt>trocar ▾</span>']},
A2:{nm:'limiar',im:'limiar',cs:[c('força',100),c('corte',44,'midi','K5',{p:1}),c('borda',10,'som','KICK',{g:'!',lo:10,hi:45,vivo:22})]},
A3:{nm:'neon',im:'neon',cs:[c('força',80,'midi','F3',{p:1}),c('espessura',62,'midi','F7',{fis:31}),c('limiar',30,'alt','LFO1',{g:'∿',lo:20,hi:45,vivo:38,ac:1}),
  c('cor',0,M,'',{op:'rosa e azul',ns:2,os:['rosa e azul','da imagem']}),c('fundo',0,M,'',{op:'preto',ns:2,os:['preto','imagem']})]},
B1:{nm:'vídeo',im:'vid',cs:[c('posição',38,M,'',{tx:'0:07',marca:12,s:'marca em 0:02 · vídeo de 0:18'}),c('lista',40,'som','CAIXA',{g:'!',tx:'2/5 ▶▶',txm:'2/5',ns:5,on:1,s:'cada caixa passa pro próximo da lista'})],
  inf:['<span class="bt on">▶</span><span class=bt>⏸</span><span class=bt>⇄</span><span class=bt>▶▶</span>'],infm:'▶ ⏸ ⇄ ▶▶'},
B2:{nm:'virar',im:'virar',cs:[c('giro',6,'alt','LFO2',{g:'∞',lo:0,hi:100,vivo:6}),c('ângulo',0,'alt','LFO2',{off:1}),c('fundo',0,M,'',{op:'preto',ns:2})],inf:['onde <b>▒ corpo</b>'],infm:'onde ▒ corpo'},
G1:{nm:'grão',im:AD?'flash':'grao',cs:[c('força',FV,'tec','J',{g:'⌒',lo:12,hi:85,vivo:FV,ad:1}),c('tamanho',30,'alt','LFO1',{g:'∿',lo:15,hi:50,vivo:41,mais:'GRAVE',ac:1})]},
S1:{nm:'SAÍDA 1',im:AD?'flash':'grao',cs:[c('master',99,'midi','MASTER',{p:1})]}};
const MX={nm:'MIX',im:'mix',en:[{f:'A3',nm:'A câmera',md:'soma',pos:'em cima',c:c('opacidade',100)},{f:'B2',nm:'B vídeo',md:'normal',pos:'embaixo',c:c('opacidade',72,'som','GRAVE',{g:'∿',lo:50,hi:100,vivo:72})}]};
/* ── peças ── */
const tag=(k,big,mini)=>{if(k.q==M)return mini&&(k.op||GR)?'':'<span class="tg mao">mão</span>';
  const s=k.off?' ‖':k.fis!=null?(k.fis<k.v?' ↑':' ↓'):k.p?' ●':k.g?' '+k.g:'';
  const nm=big?{midi:'MIDI ',tec:'TECLA ',som:'SOM ',alt:''}[k.q]+k.r:k.r;
  const t=nm+s+(k.mais?' +1':'');return `<span class="tg ${k.q} ${k.off||k.fis!=null?'oco':''}">${mini?t.replace(/ /g,''):t}</span>`};
const bar=k=>{if(k.ns)return `<span class="seg">${Array.from({length:k.ns},(_,i)=>`<i class="${i==(k.on||0)?'on':''}"></i>`).join('')}</span>`;
  if(k.lo!=null)return `<span class="bar"><i class="fa" style="left:${k.lo}%;width:${k.hi-k.lo}%"></i><i class="fx" style="left:${k.lo}%;width:${Math.max(0,k.vivo-k.lo)}%"></i><i class="vv" style="left:${k.vivo}%"></i></span>`;
  return `<span class="bar"><i class="fx" style="width:${k.v}%"></i>${k.fis!=null?`<i class="fi" style="left:${k.fis}%"></i>`:''}${k.marca?`<i class="vv" style="left:${k.marca}%"></i>`:''}</span>`};
const sub=k=>k.s||(k.off?`${k.r} pausado: o valor fica parado em ${k.v}`:k.fis!=null?`fader em ${k.fis} · suba até ${k.v} pra pegar`:k.p?'pegou · manda direto':k.lo!=null?`anda de ${k.lo} a ${k.hi}`+(k.mais?` · junto com ${k.mais}`:'')+(k.g=='∞'?' · gira sem fim':'')+(k.g=='!'?' · a cada batida do bumbo':''):k.op?'← → troca':'só a mão');
const row=(k,cf,big,mini)=>{const os=big&&k.os,val=mini&&k.txm||k.tx||k.op||(k.lo!=null?k.vivo:k.v);
  return `<div class="r ${k.q} ${k.fis!=null?'wt':''} ${cf?'cf':''} ${TR&&k.ac?'ac':''}"><span class="n">${k.n}</span>${os?`<span class="os">${k.os.map(o=>`<span class="${o==k.op?'on':''}">${o}</span>`).join('')}</span>`:`<span class="v">${val}</span>${bar(k)}`}<span class="q">${tag(k,big,mini)}</span>${big?`<span class="sb">${sub(k)}</span>`:''}</div>`};
const th=(im,p)=>`<div class="th" data-p="${p||''}"><img src="img/${im}.jpg" alt=""></div>`;
const alvo=s=>TR&&s.cs.some(k=>k.ac)?'alvo':'';
/* box de etapa. m = '' | 'mini' | 'big' */
function bx(id,o={}){const s=S[id],m=o.m||'',f=o.foco,na=id[0]=='S';
  const cs=s.cs.map((k,i)=>row(k,o.cf==i,m=='big',m=='mini'||m=='est')).join('')+(m=='mini'||m=='est'?(s.infm?`<div class="info" style="--ri:16px">${s.infm}</div>`:s.inf?`<div class="info" style="--ri:16px">${s.inf[0]}</div>`:''):(s.inf||[]).map(x=>`<div class="info" style="--ri:24px">${x}</div>`).join(''));
  return `<section class="bx ${m} ${f?'foco':''} ${na?'noar':''} ${alvo(s)} ${o.k||''}" data-id="${id}" style="${o.s||''}"><h3>${o.pre||''}${na?'':`<b>${id}</b>`}<span>${s.nm}</span>${o.fio||''}<span class="lg">${o.lg??(na?'● NO AR':'■')}</span></h3>${o.corpo?o.corpo(th(s.im,id),cs):th(s.im,id)+`<div class="cs">${cs}</div>${o.fim||''}`}</section>`}
const en=(e,mini)=>`<div class="en ${mini===true?'mini':mini||''}" data-e="${e.f}"><div class="l1"><b>${e.nm}</b><span class="md">${mini?'':e.pos+' · '}${e.md}</span></div>${row(e.c,0,0,mini)}</div>`;
/* ── ADSR ── as contas do btn_step (tempo = 10 ms + 4 s × knob²; segurar = três retas) */
const bs=k=>.01+4*k*k,A={q:100,a:.15,d:.3,s:.7,r:.4},seg=x=>bs(x).toFixed(2).replace('.',',')+' s';
/* curva em blocos: n colunas; sobe/assenta/nível/cai ocupam uma largura que cresce com o knob; at = 0..1 (onde o ponto está) */
function curva(w,h,n,at,o={}){const wa=.10+.22*A.a,wd=.12+.25*A.d,wr=.12+.25*A.r,ws=1-wa-wd-wr,cw=w/n,y=x=>x<wa?x/wa:x<wa+wd?1-(1-A.s)*(x-wa)/wd:x<wa+wd+ws?A.s:A.s*(1-(x-wa-wd-ws)/wr);
  let g='',k=at==null?-1:Math.floor(at*n);for(let i=0;i<n;i++){const v=y((i+.5)/n),bh=Math.max(1,Math.round(v*(h-4)));g+=`<rect x="${(i*cw).toFixed(1)}" y="${h-bh}" width="${(cw-(o.v??1)).toFixed(1)}" height="${bh}" fill="${k<0?'#1f6f6f':i<k?'#2fb5b5':i==k?'#fff':'#174545'}"/><rect x="${(i*cw).toFixed(1)}" y="${h-bh}" width="${(cw-(o.v??1)).toFixed(1)}" height="2" fill="#3ee0e0"/>`}
  if(o.eixo){for(const x of [wa,wa+wd,wa+wd+ws])g+=`<path d="M${(Math.round(x*n)*cw-.5).toFixed(1)} 0V${h}" stroke="#777" stroke-dasharray="2 3"/>`}
  return {svg:`<svg viewBox="0 0 ${w} ${h}" height="${h}" preserveAspectRatio="none">${g}</svg>`,p:[0,wa,wa+wd,wa+wd+ws,1]}}
const PT=.62;
const adMini=(o={})=>`<section class="ad ${AD?'tocando':''}" style="${o.s||''}" data-id="J"><h3><kbd style="margin:0;border-color:currentColor;color:inherit">J</kbd><b>FLASH</b><span class="lg">${AD?'segurando':'⌒'}</span></h3><div style="padding:5px 6px 0">${curva(150,o.h||40,30,AD?PT:null).svg}</div>
 <div class="vals"><span>quanto</span><span>${A.q}</span><span>sobe</span><span>${seg(A.a)}</span><span>assenta</span><span>${seg(A.d)}</span><span>nível</span><span>70</span><span>cai</span><span>${seg(A.r)}</span></div><div class="pra">▸ <span style="color:var(--tec)">${GR?'G2':'G1'} · força</span></div></section>`;
/* o mesmo módulo deitado: curva à esquerda, valores à direita (o canto do que se TOCA) */
const KN=[c('quanto',A.q,'midi','K2',{p:1,s:'até onde vai'}),c('sobe',15,M,'',{tx:seg(A.a),s:'do zero ao topo · 10 ms a 4 s'}),c('assenta',30,M,'',{tx:seg(A.d),s:'do topo até o nível'}),c('nível',70,'midi','K3',{p:1,s:'onde fica enquanto você segura'}),c('cai',40,M,'',{tx:seg(A.r),s:'do nível ao zero, ao soltar'})];
const adLado=(h,o={})=>`<section class="ad" style="${o.s||''}" data-id="J"><h3><kbd style="margin:0;border-color:currentColor;color:inherit">J</kbd><b>FLASH</b><span class="lg">⌒ segurar</span></h3><div style="display:flex;gap:12px;padding:0 8px;flex:1;align-items:center;min-height:0"><div style="flex:1;min-width:0">${curva(170,h,28,null).svg}</div><div class="${o.mini?'mini':''}" style="width:${o.w||172}px;--r:${o.r||38}px;--rm:19px">${KN.map(k=>row(k,0,0,o.mini)).join('')}</div></div><div class="pra">segura J · move <span style="color:var(--tec)">G1 grão · força</span> de 12 a 85</div></section>`;
const cenas=(s='',n=6)=>`<section class="bx" style="${s}"><h3><b>CENAS</b><span class="lg">segure</span></h3><div style="padding:4px 8px;display:flex;flex-direction:column;flex:1;justify-content:space-evenly">${CENAS.slice(0,n).map((x,i)=>`<div style="font-size:13px;white-space:nowrap;color:${i==2?'var(--ar)':'var(--tx)'}"><kbd style="${i==2?'color:inherit;border-color:currentColor':''}">${'TYIORU'[i]}</kbd>${x}${i==2?(GR?' ●':' ● no ar'):''}</div>`).join('')}</div></section>`;
/* o ADSR aberto na lente: curva grande com o ponto, cinco knobs, os dois modos */
function adBig(w,h,lado){const k=curva(w,h,Math.round(w/8),PT,{eixo:1,v:1}),P=k.p,cel=(i,t,v)=>`<span style="position:absolute;left:${P[i]*100}%;width:${(P[i+1]-P[i])*100}%;text-align:center"><span class="dim">${t}</span><br><b>${v}</b></span>`;
  const kn=KN;
  return {head:`<h3><kbd style="margin:0;border-color:currentColor;color:inherit">J</kbd><b>FLASH</b><span>botão com ADSR</span><span class="lg">Z volta</span></h3>`,
  graf:`<div style="width:${w}px"><div style="display:flex;gap:8px;align-items:center;height:26px"><span class="bt on">segurar</span><span class="bt">disparar</span><span style="margin-left:auto;color:var(--tec)">${w>330?'J apertado há 0,9 s':'J 0,9 s'} · <b>70</b></span></div><div style="position:relative">${k.svg}<div style="position:absolute;left:${PT*100}%;top:${h-Math.round(A.s*(h-4))-7}px;width:12px;height:12px;margin-left:-6px;background:#fff;border:2px solid #000;outline:2px solid var(--tec)"></div></div>
  <div style="position:relative;height:32px;border-top:1px solid #777;font-size:${w>330?11:10}px;padding-top:2px;white-space:nowrap">${cel(0,'sobe',seg(A.a))}${cel(1,'assenta',seg(A.d))}${cel(2,w>330?'nível · segurando':'nível','70')}${cel(3,'cai',seg(A.r))}</div></div>`,
  knobs:`<div class="big" style="--rb:${lado||44}px">${kn.map((x,i)=>row(x,i==3,1)).join('')}</div>`,
  pra:`<div class="pra" style="font-size:12px">move <span style="color:var(--tec)">G1 grão · força</span> de 12 a 85 · agora <b>${FV}</b></div>`}}
/* a etapa aberta na lente (neon) */
function lente(h,iw,o={}){const s=S.A3,rb=Math.floor((h-22-8-iw*9/16-14)/5);return `<section class="bx big foco" data-id="A3" style="${o.s||''};--rb:${rb}px"><h3><b>A3</b><span>neon</span><span class="lg">Z volta · ← → anda</span></h3><div style="display:flex;gap:12px;padding:7px 9px 0"><div style="width:${iw}px;flex:none">${th('neon','A3')}</div><div style="font-size:12px;line-height:1.5;white-space:nowrap"><span class="dim">recebe</span><br><b>A2 limiar</b><br><span class="dim">manda pro</span><br><b>MIX, em cima</b><br><span class="dim">onde</span><br><b>tudo</b>${iw>300?'<br><span class="dim">estado</span><br><b>■ ligado</b>':''}</div></div><div class="cs" style="padding:4px 9px">${s.cs.map((k,i)=>row(k,i==1,1)).join('')}</div></section>`}
/* ── trilho de quem mexe ── */
const QM={midi:[['F3','●','A3 neon · força','80'],['F7','↑','A3 neon · espessura','31↑62'],['K5','●','A2 limiar · corte','44'],['MASTER','●','S1 master','99']],
 alt:[['LFO1','∿ 4 batidas','A3 neon · limiar','38'],['','','G1 grão · tamanho','41'],['LFO2','∞ 16 batidas','B2 virar · giro','6'],['','‖ pausado','B2 virar · ângulo','0']],
 som:[['KICK','!','A2 limiar · borda','22'],['CAIXA','!','B1 lista ▶▶','2/5'],['GRAVE','∿','MIX B · opacidade','72'],['GRAVE','∿','G1 grão · tamanho','41']],
 tec:[['J','⌒ FLASH','G1 grão · força','12']]};
const NQ={midi:'MIDI',alt:'ALTERADOR',som:'SOM',tec:'TECLA'};
const itens=(q,f)=>QM[q].map(([a,b,d,v])=>`<div class="it ${q} ${a=='LFO1'?'pk':''}" style="${f||''}">${a?`<span class="tg ${q} ${/↑/.test(b)?'oco':''}">${a} ${b.split(' ')[0]}</span>`:'<span style="width:44px;text-align:right;color:var(--c)">╰</span>'}<span class="pr">${b.split(' ').slice(1).join(' ')} ▸ <b>${d}</b></span><span style="margin-left:auto;padding-left:6px;color:#fff">${v}</span></div>`).join('');
/* o MIDI Mix desenhado como o aparelho */
function akai(){const kn={5:'corte'},fd={3:['força',80],7:['espessura',31,1]};let h='';for(let i=1;i<=9;i++){const f=fd[i]||(i==9?['master',99]:null),k=kn[i];
  h+=`<div style="width:50px;display:flex;flex-direction:column;align-items:center;gap:3px;font-size:10px"><span class="dim">${i<9?i:'M'}</span><span style="width:14px;height:14px;border:1px solid ${k?'var(--midi)':'#555'};background:${k?'var(--midi)':'none'};visibility:${i<9?'visible':'hidden'}"></span><span style="width:14px;height:54px;border:1px solid ${f?'var(--midi)':'#555'};position:relative"><i style="position:absolute;left:-4px;right:-4px;height:6px;bottom:${f?f[1]*.86:4}%;background:${f?(f[2]?'#0a0a0a':'var(--midi)'):'#666'};${f&&f[2]?'border:2px solid var(--midi)':''}"></i></span><span style="color:${f||k?'var(--midi)':'#555'}">${f?f[0]+(f[2]?'↑':''):k||'·'}</span></div>`}return `<div style="display:flex;gap:2px">${h}</div>`}
/* ── moldura ── */
const vis=AD||F=='adsr'?`<span class="tg tec">J ⌒</span> <b>FLASH</b> segurando · <span class="dim">move</span> G1 grão › força <b>${FV}</b> <span class="dim">(12 a 85)</span>`
 :TR?`<span class="tg alt">LFO1 ∿</span> move <b>2</b> controles: <span style="color:var(--alt)">A3 neon › limiar</span> e <span style="color:var(--alt)">G1 grão › tamanho</span> <span class="dim">· Enter vai até ele · X pausa · Del solta</span>`
 :GR&&F=='2'?`<span class="dim">faixa B ›</span> B3 onda › <b>tamanho 59</b> <span class="dim">←</span> <span class="tg midi">MIDI F2 ●</span> <span style="color:var(--midi)">pegou, manda direto</span>`
 :GR?`<span class="dim">faixa B ›</span> B3 onda › <b>velocidade 100</b> <span class="dim">←</span> só a mão`
 :`<span class="dim">faixa A › 2 efeitos da faixa ›</span> <b>neon › espessura 62</b> <span class="dim">←</span> <span class="tg midi oco">MIDI F7 ↑</span> <span style="color:var(--midi)">fader em 31: suba até 62 pra pegar</span>`;
const tk=[['← →','etapa'],['↑ ↓','controle'],['- +','valor'],['Z',L||AD?'fecha a lente':'lente'],['Q',TR?'fecha quem mexe':'quem mexe'],['Enter','ligar'],['M','learn'],['J','FLASH'],['P','próxima'],['segurar letra','cena'],['1–5','nível'],['Ctrl K','tudo'],['?','teclas']];
const topo=`<div class="top"><span class="na">● NO AR</span><b>${GR?'default':'intro'}</b><span class="dim">próxima</span> nenhuma <span class="bpm">♪ 128 <i class="on"></i><i></i><i></i><i></i></span><span style="color:var(--som)">kick ■</span><span class="f">${L?'<span class="flag">Z LENTE · A3 neon</span>':AD?'<span class="flag">Z LENTE · J FLASH</span>':TR?'<span class="flag">Q QUEM MEXE</span>':''}${GR?'<span>25 etapas em 6 faixas · 4 soltas</span>':''}<span class="dim">60 fps</span></span></div>`;
const pe=`<div class="vis">${vis}</div><div class="tk">${tk.map(([a,b])=>`<span><kbd>${a}</kbd>${b}</span>`).join('')}</div>`;
const NV=(n,t,x='',s='')=>`<div class="nv" style="${s}"><kbd>${n}</kbd><b>${t}</b>${x}</div>`;
const CENAS=['abertura','calma',GR?'default':'intro','drop 1','respiro','drop 2'];
const saidaInf=`<div style="padding:3px 6px;border-top:1px solid var(--ln2)"><div class="info">telão 1 <b>HDMI</b></div><div class="info">entra: <b>dissolver 2 bat.</b></div></div>`;
const lista=(n=6)=>`<div style="padding:4px 6px;border-top:1px solid var(--ln2)"><div class="info" style="--ri:18px">telão 1 <b>HDMI</b> · entra com <b>dissolver</b></div>${CENAS.slice(0,n).map((x,i)=>`<div style="height:18px;font-size:12px;white-space:nowrap;color:${i==2?'var(--ar)':'var(--tx)'}"><span style="color:${i==2?'inherit':'#888'}">${i+1}</span> ${x}${i==2?' ● no ar':''}</div>`).join('')}</div>`;
/* fios de imagem: medidos depois do desenho */
const R=e=>{const a=e.getBoundingClientRect(),m=document.querySelector('.main').getBoundingClientRect();return {x:(a.left-m.left)/U,y:(a.top-m.top)/U,w:a.width/U,h:a.height/U,r:(a.right-m.left)/U,b:(a.bottom-m.top)/U}};
const por=id=>R(document.querySelector(`[data-p="${id}"]`)),ent=f=>R(document.querySelector(`[data-e="${f}"]`));
let SV='';const fio=(x1,y1,x2,y2,xm,cor='var(--fio)',l=3)=>{x2-=1;const d=Math.abs(y1-y2)<1?`M${x1} ${y1}H${x2-6}`:`M${x1} ${y1}H${xm}V${y2}H${x2-6}`;SV+=`<path d="${d}" fill="none" stroke="${cor}" stroke-width="${l}"/><path d="M${x2-8} ${y2-5}L${x2} ${y2}L${x2-8} ${y2+5}Z" fill="${cor}"/>`};
const no=(x,y,cor='var(--fio)')=>SV+=`<rect x="${x-4}" y="${y-4}" width="8" height="8" fill="${cor}"/>`;
const pinta=(corpo,extra='')=>{if(GR)document.body.classList.add('gr');Z.innerHTML=topo+`<div class="main ${TR?'esc':''}">${corpo}</div>`+extra+pe};
const poeSV=()=>document.querySelector('.main').insertAdjacentHTML('beforeend',`<svg class="w">${SV}</svg>`);
const HM=H-26-25-21-8;   // altura útil do miolo

/* CONFERE: texto cortado ou fora da caixa, textos encavalados, fio de imagem por cima de texto. Vai pro <pre id=conf> (foto.py --conf lê). */
function confere(){const ruim=[],T=[],w=document.createTreeWalker(Z,NodeFilter.SHOW_TEXT);let n;
 while(n=w.nextNode()){if(!n.textContent.trim())continue;const g=document.createRange();g.selectNodeContents(n);const r=g.getBoundingClientRect();if(r.width<1)continue;const t=n.textContent.trim(),cx=n.parentElement.closest('.bx,.ad,.oca,.nq,.gp,.top,.vis,.tk,.nv'),k=cx&&cx.getBoundingClientRect();
  const plug=n.parentElement.closest('.mapa .r .q');if(k&&!plug&&(r.right>k.right+1||r.left<k.left-1||r.bottom>k.bottom+2))ruim.push('fora da caixa: '+t+' ['+(cx.dataset.id||cx.className)+']');
  if(r.right>innerWidth+1||r.bottom>innerHeight+1||r.left<-1)ruim.push('fora da tela: '+t);T.push([r,t,n])}
 for(let i=0;i<T.length;i++)for(let j=i+1;j<T.length;j++){const a=T[i][0],b=T[j][0],x=Math.min(a.right,b.right)-Math.max(a.left,b.left),y=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);if(x>2&&y>5)ruim.push('encavalado: '+T[i][1]+' × '+T[j][1])}
 const m=document.querySelector('.main').getBoundingClientRect();for(const p of document.querySelectorAll('svg.w path[fill=none]')){const L=p.getTotalLength(),v=new Set;for(let d=0;d<L;d+=3){const q=p.getPointAtLength(d),x=m.left+q.x*U,y=m.top+q.y*U;for(const [r,t] of T)if(x>r.left+1&&x<r.right-1&&y>r.top+3&&y<r.bottom-3)v.add(t)}for(const t of v)ruim.push('fio sobre texto: '+t)}
 for(const t of document.querySelectorAll('.main .tg')){const b=t.closest('.bx,.ad'),r=t.getBoundingClientRect();if(b&&!t.closest('.mapa .r .q')&&r.right>b.getBoundingClientRect().right-1)ruim.push('etiqueta encosta na borda: '+t.textContent)}
 const cx=[...document.querySelectorAll('.main .bx,.main .ad')].map(e=>[e.getBoundingClientRect(),e]);for(const p of document.querySelectorAll('svg.w path[fill=none]')){const L=p.getTotalLength(),v=new Set;for(let d=0;d<L;d+=3){const q=p.getPointAtLength(d),x=m.left+q.x*U,y=m.top+q.y*U;for(const [r,e] of cx)if(x>r.left+6*U&&x<r.right-6*U&&y>r.top+6*U&&y<r.bottom-6*U)v.add(e.dataset.id||e.className)}for(const t of v)ruim.push('fio por dentro da caixa: '+t)}
 const mb=document.querySelector('.main').getBoundingClientRect();for(const e of document.querySelectorAll('.main .bx,.main .ad,.main .oca,.main .tr')){const r=e.getBoundingClientRect();if(r.bottom>mb.bottom+3)ruim.push('caixa passa do pé: '+(e.dataset.id||e.className))}
 const B=[...document.querySelectorAll('.main .bx,.main .ad')].map(e=>[e.getBoundingClientRect(),e]);for(let i=0;i<B.length;i++)for(let j=i+1;j<B.length;j++){const a=B[i][0],b=B[j][0];if(!B[i][1].contains(B[j][1])&&Math.min(a.right,b.right)-Math.max(a.left,b.left)>4&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>4)ruim.push('caixa sobre caixa: '+B[i][1].dataset.id+' × '+B[j][1].dataset.id)}
 document.body.insertAdjacentHTML('beforeend',`<pre id="conf" style="display:none">${ruim.length?ruim.join('\n'):'ok'} | ${innerWidth}x${innerHeight}</pre>`)}
