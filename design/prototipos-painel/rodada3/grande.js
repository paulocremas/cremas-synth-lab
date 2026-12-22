/* A CENA GRANDE: 25 etapas ligadas + 4 soltas. Nomes, valores e movimentos = os das 28 pilhas da `default`; ligações refeitas (ver quadros.py).
   Tem: fonte em 2 caminhos (A1) e efeito em 2 caminhos (B2), mix dentro de mix (M1 entra no M), mix com 4 entradas, efeito só na MARCA de outro (F2 ← A2),
   laço (D2 lê o quadro anterior de D4), gerador sem fonte (F1), duas saídas, 4 módulos soltos. Faixa em foco = B, aberta; as outras DOBRADAS. */
const GS={
A1:['câmera','cam',[]],A2:['contornar','gA2',[c('limiar',12)]],A3:['paleta','gA3',[c('matiz',68,'alt','LFO1',{g:'∿',lo:40,hi:90,vivo:68})]],A4:['brilhar','gA4',[c('força',60,'midi','K1',{p:1})]],
B2:['paleta','gB2',[c('força',100),c('matiz',68,'alt','LFO1',{g:'∿',lo:40,hi:90,vivo:68}),c('paleta',0,M,'',{op:'arco',ns:4})]],
B3:['onda','gB3',[c('força',44),c('tamanho',59,'midi','F2',{p:1}),c('velocidade',100)]],B4:['desfocar','gB4',[c('tamanho',25,'som','KICK',{g:'!',lo:5,hi:60,vivo:25})]],
C3:['contornar','gC3',[c('borda',43)]],C4:['lente','gC4',[c('onde',50,'midi','F5',{fis:20})]],
M1:['MIX 1','gM1',[]],R1:['polar','gN2',[c('força',25),c('giro',31,'alt','LFO2',{g:'∞',lo:0,hi:100,vivo:31}),c('sentido',0,M,'',{op:'desenr.',ns:2})]],
D1:['trampolim','vid',[c('lista',30,'som','CAIXA',{g:'!',tx:'3/8'})]],D2:['níveis','gD2',[c('força',70)],'↺ D4'],D3:['onda','gD3',[c('força',55,'som','GRAVE',{g:'∿',lo:20,hi:70,vivo:55})]],D4:['feedback','gD4',[c('rastro',80,'midi','F6',{p:1})]],
E1:['câmera 2','cam',[]],E2:['fatias','gE2',[c('giro',50,'alt','LFO2',{g:'∞',lo:0,hi:100,vivo:50})]],E3:['matiz','gE3',[c('giro',98,'alt','LFO2',{g:'∞',lo:0,hi:100,vivo:98})]],
F1:['rampa','gF1',[c('quantos',12)]],F2:['paleta','gF2',[c('matiz',10,'alt','LFO1',{g:'∿',lo:0,hi:60,vivo:10})],'▒ A2'],
M:['MIX','gM2',[]],G1:['vinheta','gP1',[c('força',60),c('tamanho',50),c('borda',50)]],G2:['grão','gP2',[c('força',12,'tec','J',{g:'⌒',lo:12,hi:85,vivo:12}),c('tamanho',30)]],
S1:['SAÍDA 1','gP2',[c('master',99,'midi','MASTER',{p:1})]],S2:['SAÍDA 2','gN2',[]]};
const IN1=[['A','soma',c('',100)],['B','tela',c('',80,'midi','F1',{p:1})],['C','tela',c('',80)]],
 IN2=[['M1','soma',c('',90)],['D','tela',c('',50,'midi','F3',{p:1})],['E','tela',c('',50,'midi','F4',{fis:70})],['F','soma',c('',30,'som','GRAVE',{g:'∿',lo:0,hi:60,vivo:30})]];
const SOL=['revelar','ciclo de cor','ondular','contorno'];
for(const k in GS){const [nm,im,cs,inf]=GS[k];S['g'+k]={nm,im,cs,ref:inf}}
/* caixa DOBRADA: imagem pequena + quem mexe e quanto (só a mão = nada escrito) */
function dob(id,o={}){const [nm,im,cs,ref]=GS[id],k=cs.find(x=>x.q!=M);return `<section class="bx dob ${o.k||''}" data-id="${id}" style="${o.s||''}"><h3>${o.pre||''}<b>${id}</b><span>${nm}</span>${o.fio||''}</h3><div class="dl"><div class="th" data-p="${id}"><img src="img/${im}.jpg" alt=""></div><div class="dq">${k?`${tag(k,0,1)}<span>${k.tx||(k.lo!=null?k.vivo:k.v)}</span>`:cs.length?`<span class="dim">mão</span>`:''}${ref?`<span style="color:#fff">${ref}</span>`:''}</div></div></section>`}
function cheia(id,o={}){const [nm,im,cs,ref]=GS[id];return `<section class="bx est ${o.foco?'foco':''} ${id[0]=='S'?'noar':''}" data-id="${id}" style="${o.s||''}"><h3>${o.pre||''}${id[0]=='S'?'':`<b>${id}</b>`}<span>${nm}</span>${o.fio||''}${id[0]=='S'?'<span class="lg">● NO AR</span>':''}</h3>${th(im,id)}<div class="cs">${cs.map((k,i)=>row(k,o.cf==i,0,1)).join('')}${o.inf?`<div class="info">${o.inf}</div>`:''}</div></section>`}
const ln=([n,md,k],x='')=>`<div class="r ${k.q} ${k.fis!=null?'wt':''}" style="--r:31px" data-e="${x}${n}"><span class="n"><b>${n}</b> <span class="dim">${md}</span></span><span class="v">${k.lo!=null?k.vivo:k.v}</span>${bar(k)}<span class="q">${tag(k,0,1)}</span></div>`;
const LN=['A','B','C','D','E','F'],FNT={A:'câmera',B:'= A1',C:'= B2',D:'trampolim',E:'câmera 2',F:'gerador'};
const solto=h=>`<div style="height:${h}px;display:flex;align-items:center;gap:12px;border-top:1px solid var(--ln);font-size:12px;white-space:nowrap"><b>SOLTOS 4</b><span class="dim">sem ligação, não vão pro ar</span>${SOL.map(x=>`<span class="bt" style="border-style:dashed">${x}</span>`).join('')}<span class="dim">Enter liga onde o foco está</span></div>`;
function grande(f){return [g1,g2,g3][f-1]()}
function g3(){
 const hs=26,hu=HM-hs,cols=[20,'1fr','1fr','1fr','1fr','1.02fr','1fr','1.02fr','1fr','1fr','1.25fr'],un=(W-16-20)/10.29,ha=22+un*9/16+3*29+12,hd=Math.floor((hu-24-ha)/5),st=(c,r,x='')=>`grid-column:${c};grid-row:${r};${x}`;
 const f0={fio:FIO},f1={pre:PTA,fio:FIO},rl={A:2,B:3,C:4,D:5,E:6,F:7};
 const eco=(id,c,l)=>`<div class="oca" style="${st(c,rl[l])}"><h3><i style="width:4px"></i><span style="color:#fff">┗</span><span class="dim">vem de</span> <b>${id}</b>${FIO}</h3></div>`;
 const passa=(c,l)=>`<div class="oca" style="${st(c,rl[l])}"><h3>${FIO}</h3></div>`,oco=(c,l)=>`<div class="oca" style="${st(c,rl[l])}"></div>`;
 const ent=(e,c,l,x='',id='')=>`<div class="oca" data-id="${id}" style="${st(c,rl[l])}"><h3>${PTA}<b>${e[0]}</b><span class="dim">${e[1]}</span>${FIO}</h3><div class="en est" style="padding:0 5px">${row({...e[2],n:'opac.'},0,0,1)}</div>${x}</div>`;
 const img=(id,t)=>`${th(GS[id][1],id)}<div class="info" style="padding:0 6px"><b>= ${GS[id][0]}</b>${t}</div>`;
 pinta(`<div class="cola" style="display:grid;height:${hu}px;grid-template-columns:${cols.map(x=>typeof x=='number'?x+'px':x).join(' ')};grid-template-rows:24px ${hd}px ${ha}px repeat(4,1fr);--hd:${hd}px">
 ${NV(1,'FONTE','',st(2,1))}${NV(2,'EFEITOS DA FAIXA',' só a imagem da faixa',st('3/6',1))}${NV(3,'MIX',' o MIX 1 entra no MIX como mais uma faixa',st('6/9',1))}${NV(4,'EFEITOS GERAIS','',st('9/11',1))}${NV(5,'SAÍDA','',st(11,1))}
 ${LN.map(l=>`<div class="fxa ${l=='B'?'on':''}" style="${st(1,rl[l])};font-size:13px"><b>${l}</b></div>`).join('')}
 ${dob('A1',{...f0,pre:'<i style="width:4px"></i>',s:st(2,2)})}${dob('A2',{...f1,s:st(3,2)})}${dob('A3',{...f1,s:st(4,2)})}${dob('A4',{...f1,s:st(5,2)})}
 ${eco('A1',2,'B')}${cheia('B2',{...f1,s:st(3,3)})}${cheia('B3',{...f1,foco:1,cf:2,s:st(4,3)})}${cheia('B4',{...f1,s:st(5,3)})}
 ${oco(2,'C')}${eco('B2',3,'C')}${dob('C3',{...f1,s:st(4,4)})}${dob('C4',{...f1,s:st(5,4)})}
 ${ent(IN1[0],6,'A','','a1')}${ent(IN1[1],6,'B',img('M1',''))}${ent(IN1[2],6,'C','','c1')}
 ${dob('R1',{...f1,s:st(7,2)})}${oco(7,'B')}${oco(7,'C')}
 ${['D','E','F'].map(l=>passa(6,l)+passa(7,l)).join('')}
 ${dob('D1',{...f0,pre:'<i style="width:4px"></i>',s:st(2,5)})}${dob('D2',{...f1,s:st(3,5)})}${dob('D3',{...f1,s:st(4,5)})}${dob('D4',{...f1,s:st(5,5)})}
 ${dob('E1',{...f0,pre:'<i style="width:4px"></i>',s:st(2,6)})}${dob('E2',{...f1,s:st(3,6)})}${dob('E3',{...f1,s:st(4,6)})}${passa(5,'E')}
 ${dob('F1',{...f0,pre:'<i style="width:4px"></i>',s:st(2,7)})}${dob('F2',{...f1,s:st(3,7)})}${passa(4,'F')}${passa(5,'F')}
 ${ent(IN2[0],8,'A','','a2')}<div class="oca" style="${st(8,3)};padding-top:22px">${img('M',' 4 entradas')}</div>${oco(8,'C')}${ent(IN2[1],8,'D')}${ent(IN2[2],8,'E')}${ent(IN2[3],8,'F','','f2')}
 ${dob('G1',{...f1,s:st(9,2)})}${dob('G2',{...f1,s:st(10,2)})}
 ${cheia('S1',{pre:PTA,s:st(11,'2/4'),inf:'telão 1 <b>HDMI</b>'})}${cheia('S2',{pre:'<i style="width:4px"></i><span style="color:#fff">┗</span><b>R1</b>',s:st(11,'4/6')}).replace('SAÍDA 2','SAÍDA 2')}
 <div style="${st('9/11','3/8')};padding:14px 14px 0;display:flex;flex-direction:column;gap:14px">${adMini({h:60})}</div>${cenas(st(11,'6/8'),4)}</div>${solto(hs)}`);
 const m=(a,b)=>{const p=R(document.querySelector(`[data-id="${a}"]`)),q=R(document.querySelector(`[data-id="${b}"]`));document.querySelector('.main').insertAdjacentHTML('beforeend',`<div class="bus" style="left:${p.r-3}px;top:${p.y+9}px;height:${q.y-p.y+6}px"></div>`)};m('a1','c1');m('a2','f2')}
function g1(){
 const hs=26,g=18,hu=HM-hs,un=(W-16-18-10*g)/10.3,ha=20+un*9/16+3*29+12,hd=Math.floor((hu-22-ha-6*6)/5),st=(c,r,x='')=>`grid-column:${c};grid-row:${r};${x}`,rl={A:2,B:3,C:4,D:5,E:6,F:7};
 const mx=(id,en,s,x)=>`<section class="bx est" data-id="${id}" style="${s};align-self:start"><h3><b>${id}</b><span>${GS[id][0]}</span></h3>${th(GS[id][1],id)}<div class="cs">${en.map(e=>ln(e,x)).join('')}</div></section>`;
 const eco=(id,c,l)=>`<div class="vz" style="${st(c,rl[l])};align-self:start;height:36px">= ${id} ${GS[id][0]}</div>`;
 pinta(`<div style="display:grid;height:${hu}px;column-gap:${g}px;row-gap:6px;grid-template-columns:18px repeat(9,1fr) 1.3fr;grid-template-rows:22px ${hd}px ${ha}px repeat(4,1fr)">
 ${NV(1,'FONTE','',st(2,1))}${NV(2,'EFEITOS DA FAIXA',' só a imagem da faixa',st('3/6',1))}${NV(3,'MIX',' o MIX 1 entra no MIX',st('6/9',1))}${NV(4,'EFEITOS GERAIS','',st('9/11',1))}${NV(5,'SAÍDA','',st(11,1))}
 ${LN.map(l=>`<div class="fxa ${l=='B'?'on':''}" style="${st(1,rl[l])};font-size:13px;margin-right:-6px"><b>${l}</b></div>`).join('')}
 ${dob('A1',{s:st(2,2)})}${dob('A2',{s:st(3,2)})}${dob('A3',{s:st(4,2)})}${dob('A4',{s:st(5,2)})}${eco('A1',2,'B').replace('align-self:start','align-self:end')}${cheia('B2',{s:st(3,3)})}${cheia('B3',{foco:1,cf:2,s:st(4,3)})}${cheia('B4',{s:st(5,3)+';align-self:start'})}
 ${dob('C3',{s:st(4,4)})}${dob('C4',{s:st(5,4)})}${mx('M1',IN1,st(6,'2/5'),'1')}${dob('R1',{s:st(7,2)})}${dob('D1',{s:st(2,5)})}${dob('D2',{s:st(3,5)})}${dob('D3',{s:st(4,5)})}${dob('D4',{s:st(5,5)})}
 ${dob('E1',{s:st(2,6)})}${dob('E2',{s:st(3,6)})}${dob('E3',{s:st(4,6)})}${dob('F1',{s:st(2,7)})}${dob('F2',{s:st(3,7)})}${mx('M',IN2,st(8,'2/6'),'2')}${dob('G1',{s:st(9,2)})}${dob('G2',{s:st(10,2)})}
 ${cheia('S1',{s:st(11,'2/4')+';align-self:start'})}${cheia('S2',{s:st(11,'4/6')+';align-self:start',inf:'vem de <b>R1 polar</b>'})}<div style="${st('9/11','3/7')};padding-top:4px">${adMini({h:60})}</div>${cenas(st(11,'6/8'),4)}</div>${solto(hs)}`);
 const p=id=>{const q=por(id),k=R(document.querySelector(`[data-id="${id}"]`));return {xi:k.x-1,xo:k.r+1,y:q.y+q.h/2}},v=(a,b,dx=0)=>{const A=p(a),B=p(b);if(Math.abs(A.y-B.y)<30)B.y=A.y;fio(A.xo,A.y,B.xi,B.y,(A.xo+B.xi)/2+dx,'var(--fio)',2)};
 const li=['A','D','E','F'];v('A1','A2');v('A2','A3');v('A3','A4');v('B2','B3');v('B3','B4');v('C3','C4');v('D1','D2');v('D2','D3');v('D3','D4');v('E1','E2');v('E2','E3');v('F1','F2');v('M1','R1');v('M','G1');v('G1','G2');v('G2','S1');
 const A=p('A1');no((A.xo+p('A2').xi)/2,A.y);v('A1','B2');const B=p('B2');no((B.xo+p('B3').xi)/2,B.y);v('B2','C3');
 const e=(a,q,dx)=>{const s=p(a),t=ent(q);fio(s.xo,s.y,t.x-6,t.y+8,t.x-6-g+dx,'var(--fio)',2)};e('A4','1A',5);e('B4','1B',5);e('C4','1C',9);
 e('R1','2M1',4);e('D4','2D',3);e('E3','2E',7);e('F2','2F',11);
 poeSV()}
function g2(){
 const hs=26,hu=HM-hs,cor=20,bw=(W-16-9*cor-24)/10,X=i=>i*(bw+cor),st=(i,y,w=bw)=>`position:absolute;left:${X(i)}px;top:${y}px;width:${w}px`,hd=Math.floor((hu-26-5*7)/6),Y=l=>26+LN.indexOf(l)*(hd+7);
 const z=[['1','FONTE',0,1],['2','EFEITOS DA FAIXA',1,4],['3','MIX',4,7],['4','EFEITOS GERAIS',7,9],['5','SAÍDA',9,10]].map(([n,t,a,b])=>`<div class="zona" style="left:${X(a)-(a?cor/2:0)}px;width:${(b<10?X(b)-cor/2:W-16)-X(a)+(a?cor/2:0)}px;${a?'':'border:0'}">${NV(n,t,'','height:21px;padding-left:'+(a?6:0)+'px')}</div>`).join('');
 const mx=(id,en,i,y,x)=>`<section class="bx est" data-id="${id}" style="${st(i,y)}"><h3><b>${id}</b><span>${GS[id][0]}</span></h3>${th(GS[id][1],id)}<div class="cs">${en.map(e=>ln(e,x)).join('')}</div></section>`;
 const d=(id,i,l)=>dob(id,{s:st(i,Y(l))+`;height:${hd}px`,k:id=='B3'?'foco':''});
 pinta(`<div class="mapa" style="position:absolute;inset:0;height:${hu}px">${z}${d('A1',0,'A')}${d('A2',1,'A')}${d('A3',2,'A')}${d('A4',3,'A')}${d('B2',1,'B')}${d('B3',2,'B')}${d('B4',3,'B')}${d('C3',2,'C')}${d('C4',3,'C')}
 ${d('D1',0,'D')}${d('D2',1,'D')}${d('D3',2,'D')}${d('D4',3,'D')}${d('E1',0,'E')}${d('E2',1,'E')}${d('E3',2,'E')}${d('F1',0,'F')}${d('F2',1,'F')}
 ${mx('M1',IN1,4,Y('A')+34,'1')}${dob('R1',{s:st(5,Y('B')-34)+`;height:${hd}px`})}${mx('M',IN2,6,Y('C')+10,'2')}${dob('G1',{s:st(7,Y('C')+10)+`;height:${hd}px`})}${dob('G2',{s:st(8,Y('C')+10)+`;height:${hd}px`})}
 ${cheia('S2',{s:st(9,Y('A')+2,bw+24)})}${cheia('S1',{s:st(9,Y('C')+3,bw+24)})}${adMini({s:st(8,Y('D')+24),h:44})}</div><div style="position:absolute;left:0;right:0;bottom:0">${solto(hs)}</div>`);
 const p=id=>{const q=por(id),k=R(document.querySelector(`[data-id="${id}"]`));return {xi:k.x-1,xo:k.r+1,y:q.y+q.h/2}},v=(a,b,dx=0)=>{const A=p(a),B=p(b);if(Math.abs(A.y-B.y)<22)B.y=A.y;fio(A.xo,A.y,B.xi,B.y,B.xi-cor/2+dx,'var(--fio)',2)};
 for(const t of ['A1 A2','A2 A3','A3 A4','B2 B3','B3 B4','C3 C4','D1 D2','D2 D3','D3 D4','E1 E2','E2 E3','F1 F2','M1 R1','M G1','G1 G2','G2 S1','A1 B2','B2 C3'])v(...t.split(' '));
 no(p('A1').xo+cor/2+1,p('A1').y);no(p('B2').xo+cor/2+1,p('B2').y);
 const e=(a,q,dx)=>{const s=p(a),t=ent(q);fio(s.xo,s.y,t.x-6,t.y+8,t.x-6-cor+dx,'var(--fio)',2)};e('A4','1A',10);e('B4','1B',6);e('C4','1C',10);e('R1','2M1',10);e('D4','2D',4);e('E3','2E',8);e('F2','2F',12);
 const r=p('R1');no(r.xo+8,r.y);const s=p('S2');fio(r.xo+8,r.y,s.xi,s.y,r.xo+8,'var(--fio)',2);
 poeSV()}

/* FOLHA DO ADSR: o mesmo botão nos três lugares, em cinco momentos. A conta é a do btn_step (segurar). */
function folhaAdsr(){
 const FA=[['parado',null,0,'solto'],['sobe',.09,.68,'J apertou'],['assenta',.24,.84,'segurando'],['nível',.55,.70,'segurando'],['cai',.90,.32,'J soltou']];
 const w=(W-16-4*12)/5;
 const col=FA.map(([t,at,y,q],i)=>{const v=Math.round(12+73*y),toca=at!=null;
  const mini=curva(60,14,15,at).svg.replace('<svg','<svg width="60"');
  return `<div style="width:${w}px"><div style="height:24px;font-size:13px;display:flex;justify-content:space-between"><b>${t}</b><span class="dim">${q}</span></div>
  <div class="bx" style="padding:6px 8px;--r:38px">${row(c('força',v,'tec','J',{g:'⌒',lo:12,hi:85,vivo:v}),0)}<div style="display:flex;align-items:center;gap:8px;height:20px;font-size:11px"><span class="dim">forma</span>${mini}</div></div>
  <section class="ad ${toca?'tocando':''}" style="margin-top:12px"><h3><kbd style="margin:0;border-color:currentColor;color:inherit">J</kbd><b>FLASH</b><span class="lg">${toca?Math.round(y*100):'⌒'}</span></h3><div style="padding:6px 8px 0">${curva(w-18,70,34,at).svg}</div><div class="vals"><span>quanto</span><span>100</span><span>sobe</span><span>${seg(A.a)}</span><span>assenta</span><span>${seg(A.d)}</span><span>nível</span><span>70</span><span>cai</span><span>${seg(A.r)}</span></div><div class="pra">▸ <span style="color:var(--tec)">G1 · força</span> <b>${v}</b></div></section></div>`}).join('');
 const gw=Math.round((W-16)*.5),a=adBig(gw,H>800?210:178,0);
 pinta(`<div style="font-size:12px;line-height:22px"><b>a · na linha do controle</b> <span class="dim">(em cima) a barra anda com o valor, a forma fica do lado da etiqueta</span>  <b>b · o módulo na grade</b> <span class="dim">(embaixo) a curva e os cinco valores</span></div><div style="display:flex;gap:12px">${col}</div>
 <div style="font-size:12px;line-height:22px;margin-top:8px"><b>c · aberto na lente</b> <span class="dim">os cinco controles editáveis; o quadrado branco anda na curva enquanto o J está apertado</span></div>
 <section class="ad tocando" style="box-shadow:inset 0 0 0 2px var(--sel)">${a.head}<div style="display:flex;gap:20px;padding:0 10px 4px">${a.graf}<div class="big" style="flex:1;--rb:46px">${KN.map((k,i)=>row(k,i==3,1)).join('')}</div></div></section>`)}
