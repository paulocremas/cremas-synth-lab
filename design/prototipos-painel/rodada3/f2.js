/* FUSÃO 2 · o mapa da C com as caixas da A. As caixas ficam soltas nas zonas, a mistura fica NO MEIO das duas faixas e quem mexe é um plugue do
   lado de fora, com um fio curto até o controle. A lente abre embaixo, na largura toda, e o mapa inteiro continua em cima. */
function fusao2(){
 const abre=L||AD,tr=TR?112:0,hl=abre?286:0,hu=HM-(tr?tr+6:0)-(hl?hl+8:0),mini=abre?'mini':'';
 const pl=abre?0:62,cor=abre?26:12,bw=abre?(W-16-6*cor-46)/6:(W-16-6*pl-5*cor-60)/6,bs1=bw+(abre?46:60),X=[0,1,2,3,4,5].map(i=>pl+i*(bw+pl+cor)+(abre?4:0)),wi=i=>i==5?bs1:bw;
 const tw=bw*9/16*(abre?.86:1),r=TR?27:Math.min(36,Math.floor((hu-22-8-2*(20+tw+9)-24-22)/8));
 const at=(i,x='')=>`left:${X[i]}px;width:${wi(i)}px;top:0;${x}`,o=(i,x={})=>({m:mini,s:at(i),...x}),mb=TR?'mini':mini;
 const z=[['1','FONTE',0,1],['2','EFEITOS DA FAIXA',1,3],['3','MIX',3,4],['4','EFEITOS GERAIS',4,5],['5','SAÍDA',5,6]].map(([n,t,a,b])=>{const l=X[a]-pl-(a?cor/2:0),d=b<6?X[b]-pl-cor/2:W-16;return `<div class="zona" style="left:${l}px;width:${d-l}px;${a?'':'border:0'}">${NV(n,t,'','height:22px;padding-left:'+(a?6:0)+'px')}</div>`}).join('');
 const mix=`<section class="bx ${mini}" data-id="MX" style="${at(3)}"><h3><b>M</b><span>MIX</span><span class="lg">■</span></h3>${th('mix','MX')}${MX.en.map(e=>en({...e,pos:''},mini)).map(t=>t.replace(' · ','')).join('')}</section>`;
 let baixo='';
 if(L)baixo=`<div style="position:absolute;left:0;right:0;bottom:0;height:${hl}px" class="lt">${(()=>{const s=S.A3,iw=Math.round((hl-34)*16/9);return `<section class="bx big foco" style="position:static;height:100%;--rb:${Math.floor((hl-34)/5)}px"><h3><b>A3</b><span>neon</span><span class="lg">Z volta · ← → anda pelo mapa</span></h3><div style="display:flex;gap:16px;padding:7px 9px"><div style="width:${iw}px;flex:none">${th('neon','')}</div><div style="flex:1">${s.cs.map((k,i)=>row(k,i==1,1)).join('')}</div><div style="font-size:12px;line-height:1.55;white-space:nowrap;width:104px"><span class="dim">recebe</span><br><b>A2 limiar</b><br><span class="dim">manda pro</span><br><b>MIX, em cima</b><br><span class="dim">onde</span><br><b>tudo</b><br><span class="dim">estado</span><br><b>■ ligado</b></div></div></section>`})()}</div>`;
 if(AD){const gw=Math.round((W-16)*.52),a=adBig(gw,hl-22-26-34-24-12,0);baixo=`<div style="position:absolute;left:0;right:0;bottom:0;height:${hl}px"><section class="ad tocando" style="position:static;height:100%;box-shadow:inset 0 0 0 2px var(--sel)">${a.head}<div style="display:flex;gap:20px;padding:2px 10px;flex:1">${a.graf}<div class="big" style="flex:1;--rb:${Math.floor((hl-22-28)/5)}px">${KN.map((k,i)=>row(k,i==3,1)).join('')}</div></div>${a.pra}</section></div>`}
 pinta(`<div class="mapa" style="position:absolute;left:0;right:0;top:0;height:${hu}px;--r:${r}px;--rm:15px">${z}
 ${bx('A1',o(0))}${bx('A2',o(1))}${bx('A3',o(2,{foco:!AD,cf:AD?-1:1}))}${bx('B1',o(0,{m:mb}))}${bx('B2',o(1,{m:mb}))}${mix}${bx('G1',o(4,{cf:AD?0:-1}))}${bx('S1',o(5,{fim:abre||TR?'':saidaInf}))}
 ${abre?'':adMini({s:at(4),h:TR?26:44})}${abre?'':cenas(at(5),6)}</div>${baixo}${TR?trilho2(tr):''}`);
 for(const t of document.querySelectorAll('.mapa .tg'))if(/\+1/.test(t.textContent))t.textContent=t.textContent.replace(/ /g,'');
 const el=id=>document.querySelector(`.mapa [data-id="${id}"]`),pos=(e,y)=>e.style.top=y+'px',hh=e=>e.getBoundingClientRect().height/U;
 if(abre)document.querySelectorAll('.mapa .th').forEach(t=>t.style.aspectRatio='16/6.4');
 const y0=30;for(const i of ['A1','A2','A3'])pos(el(i),y0);
 const hB=Math.max(hh(el('B1')),hh(el('B2'))),yB=hu-hB-1;pos(el('B1'),yB);pos(el('B2'),yB);
 const p=id=>{const q=por(id),k=R(el(id));return {xi:k.x-1,xo:k.r+1,y:q.y+q.h/2,k}};
 const meio=(p('A3').y+p('B2').y)/2-(abre?14:22);for(const i of ['MX','G1','S1']){const q=p(i);pos(el(i),Math.max(30,meio-(q.y-q.k.y)))}
 const ad=el('J'),ce=[...document.querySelectorAll('.mapa .bx')].find(e=>/CENAS/.test(e.textContent)&&!e.dataset.id);
 if(ad){pos(ad,p('G1').k.b+12)}if(ce){const t=p('S1').k.b+10;pos(ce,t);ce.style.height=Math.min(170,hu-t-2)+'px';if(hu-t<110)ce.remove()}
 const v=(a,b)=>{const A=p(a),B=p(b);if(Math.abs(A.y-B.y)<4)B.y=A.y;fio(A.xo,A.y,B.xi,A.y==B.y?B.y:B.y,(A.xo+B.xi)/2)};
 v('A1','A2');v('A2','A3');v('B1','B2');v('MX','G1');v('G1','S1');
 const e1=ent('A3'),e2=ent('B2'),A=p('A3'),B=p('B2'),M0=p('MX'),xm=A.xo+(abre?cor/2:cor/2-1);
 fio(A.xo,A.y,M0.xi,e1.y+13,xm);fio(B.xo,Math.abs(B.y-e2.y-13)<8?e2.y+13:B.y,M0.xi,e2.y+13,xm);
 if(!abre)for(const [t,y] of [['em cima',e1.y],['embaixo',e2.y]])SV+=`<text x="${xm+7}" y="${y+7}" fill="#fff" font-size="11">${t}</text>`;
 // o fio do botão ADSR até o plugue da força
 if(!abre&&!TR){const q=document.querySelector('.mapa [data-id="G1"] .r .q .tg'),t=R(q),J=R(ad),t2=R(document.querySelector('.mapa [data-id="G1"] .r+.r .q .tg')),x=t2.x-7;SV+=`<path d="M${J.x} ${J.y+10}H${x}V${t.y+t.h/2}H${t.x}" fill="none" stroke="var(--tec)" stroke-width="2"/>`}
 if(AD){const q=R(document.querySelector('.mapa [data-id="G1"] .r')),J=R(document.querySelector('.ad.tocando')),x=q.x-14;SV+=`<path d="M${x} ${J.y}V${q.y+q.h/2}H${q.x-3}" fill="none" stroke="var(--tec)" stroke-width="3"/>`}
 if(L){const q=p('A3').k,J=R(document.querySelector('.lt section'));SV+=`<path d="M${q.x+q.w/2} ${q.b}V${J.y}" fill="none" stroke="var(--sel)" stroke-width="3"/>`}
 if(TR){const n=R(document.querySelector('.nq.pk')),alv=[...document.querySelectorAll('.mapa .r.ac .q .tg')].map(R),yc=hu+3;for(const t of alv){const x=t.x-7;SV+=`<path d="M${n.x+n.w/2} ${n.y}V${yc}H${x}V${t.y+t.h/2}H${t.x}" fill="none" stroke="var(--alt)" stroke-width="3"/>`}}
 poeSV()}
const onda=(t,q)=>{const P={sin:'M0 9 Q7 -5 14 9 T28 9 T42 9 T56 9',saw:'M0 16L18 2V16L36 2V16L54 2V16',kick:'M0 16V3L10 16H20V3L30 16H40V3L50 16H56',niv:'M2 16V10M8 16V5M14 16V8M20 16V3M26 16V7M32 16V11M38 16V4M44 16V9M50 16V12',fad:'M0 10H56'}[t];return `<svg width="58" height="18"><path d="${P}" fill="none" stroke="var(--c)" stroke-width="${t=='niv'?4:2}"/></svg>`};
function trilho2(h){const N=[['midi','F3 ●','80','fad',1],['midi','F7 ↑','31↑62','fad',1],['midi','K5 ●','44','fad',1],['midi','MASTER ●','99','fad',1],['alt','LFO1 ∿','4 bat.','sin',2],['alt','LFO2 ∞','16 bat.','saw',2],['som','KICK !','','kick',1],['som','CAIXA !','','kick',1],['som','GRAVE ∿','72','niv',2],['tec','J ⌒','FLASH','fad',1]];
 const w=(W-16-9*8)/10;return `<div style="position:absolute;left:0;right:0;bottom:0;height:${h}px">${N.map(([q,n,v,t,k],i)=>`<div class="nq ${q} ${i==4?'pk':''}" style="left:${i*(w+8)}px;width:${w}px;top:16px;height:${h-18}px;${i==4?'outline:2px solid var(--sel);outline-offset:1px':''}"><span class="tg ${q} ${/↑/.test(n)?'oco':''}">${n}</span><div style="height:20px;margin:6px 0 2px">${q=='tec'?curva(58,18,16,null).svg.replace('<svg','<svg width="58"'):t=='fad'?`<span class="bar" style="margin-top:6px"><i class="fx" style="width:${parseInt(v)}%"></i></span>`:onda(t)}</div><div>${v||'&nbsp;'}</div><div class="d">move ${k}</div></div>`).join('')}</div>`}
