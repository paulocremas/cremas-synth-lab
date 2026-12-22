/* FUSÃO 1 · a grade da A com os fios da C nos vãos. Tudo alinhado no alto; a mistura é a caixa em que os fios de A e B entram na linha deles. */
function fusao1(){
 const g=22,mini=116,cols=L?[20,mini,118,'1fr',146,136,162]:AD?[20,mini,116,122,144,'1fr',162]:[20,'1fr','1fr','1fr','1.12fr','1fr','1.45fr'];
 const tcol=cols.map(x=>typeof x=='number'?x+'px':x).join(' '),tr=TR?128:0,hu=HM-tr-(TR?6:0);
 const fr=cols.filter(x=>typeof x=='string').reduce((a,x)=>a+parseFloat(x),0),fix=cols.filter(x=>typeof x=='number').reduce((a,x)=>a+x,0),un=(W-16-fix-g*6)/fr;
 const cw=i=>typeof cols[i]=='number'?cols[i]:un*parseFloat(cols[i]);
 const tw=cw(1)*9/16;
 // altura do controle = o que sobra dividido pelas linhas (nada de preto sobrando embaixo)
 const r=TR?27:Math.min(38,Math.floor((hu-22-16-2*(20+tw+9)-24)/8));
 const hA=L||AD?null:20+tw+5*r+9;
 const rows=L?`22px 1fr 160px`:AD?`22px 1fr 1fr`:`22px ${hA}px 1fr`;
 const st=(c,r,x='')=>`grid-column:${c};grid-row:${r};${x}`,m=L||AD?'est':'',mb=L||TR?'mini':m;
 const mix=`<section class="bx ${m}" data-id="MX" style="${st(5,2,'align-self:start')}"><h3><b>M</b><span>MIX</span><span class="lg">${m?'':'de cima pra baixo'}</span></h3>${th('mix','MX')}${MX.en.map(e=>en(e,m)).join('')}</section>`;
 let neon;
 if(L)neon=lente(hu-22-160-16,Math.min(cw(3)-120,330),{s:st(4,2)});
 else neon=bx('A3',{m,foco:!AD,cf:AD?-1:1,s:st(4,2,m?'align-self:start':'')});
 let ger;
 if(AD){const w=cw(5),a=adBig(w-20,132,43);ger=`<div style="${st(6,'2/4')};display:flex;flex-direction:column;gap:10px;min-width:0">${bx('G1',{cf:0,corpo:(t,cs)=>`<div style="display:flex"><div style="width:52%;flex:none">${t}</div><div class="cs" style="flex:1;--r:46px;font-size:13px">${cs}</div></div>`})}
  <section class="ad tocando" style="outline:2px solid var(--sel)">${a.head}<div style="padding:0 9px">${a.graf}${a.knobs}</div>${a.pra}</section></div>`}
 else ger=`<div style="${st(6,L?'2/4':2,'display:flex;flex-direction:column;gap:10px')}">${bx('G1',{m})}${L?adMini({h:28}):''}</div>`;
 const said=`<div style="${st(7,L||AD?'2/4':2,'display:flex;flex-direction:column;gap:10px')}">${bx('S1',{m,fim:m?'':saidaInf})}${m?cenas():''}</div>`;
 const toca=L||AD?'':`<div style="${st('5/8',3,'display:flex;gap:'+g+'px;min-height:0')}">${adLado(TR?92:130,{s:'flex:1.55;min-width:0',mini:TR,w:TR?126:172,r:Math.floor((hu-22-hA-16-50)/5)})}${cenas('flex:1',6)}</div>`;
 pinta(`<div style="display:grid;height:${hu}px;grid-template-columns:${tcol};grid-template-rows:${rows};column-gap:${g}px;row-gap:8px;--r:${r}px">
 ${NV(1,'FONTE','',st(2,1))}${NV(2,'EFEITOS DA FAIXA',L||AD?'':' só a imagem da faixa',st('3/5',1))}${NV(3,'MIX','',st(5,1))}${NV(4,AD||!L?'EFEITOS GERAIS':'GERAIS','',st(6,1))}${NV(5,'SAÍDA','',st(7,1))}
 <div class="fxa ${AD?'':'on'}" style="${st(1,2,'margin-right:-8px')}"><b>A</b><span>câmera</span></div><div class="fxa" style="${st(1,3,'margin-right:-8px')}"><b>B</b><span>vídeo</span></div>
 ${bx('A1',{m,s:st(2,2,'align-self:start')})}${bx('A2',{m,s:st(3,2,'align-self:start')})}${neon}
 ${bx('B1',{m:mb,s:st(2,3,'align-self:start')})}${bx('B2',{m:mb,s:st(3,3,'align-self:start')})}${L||AD?'':`<div class="vz" style="${st(4,3,'align-self:start;padding-bottom:34px;height:'+Math.round(tw+20)+'px')}">+ efeito na faixa B</div>`}
 ${mix}${ger}${said}${toca}</div>${TR?trilho1(tr):''}`);
 // fios: saída = meio da imagem; no mix, cada um entra na SUA linha
 const p=id=>{const q=por(id),k=R(document.querySelector(`[data-p="${id}"]`).closest('section'));return {xi:k.x-1,xo:k.r+1,y:q.y+q.h/2}},v=(a,b)=>{const A=p(a),B=p(b);fio(A.xo,A.y,B.xi,B.y,(A.xo+B.xi)/2)};
 // na lente a etapa grande tem o meio mais baixo: o fio entra na altura da vizinha
 const y0=p('A2').y,reto=(a,b)=>{const A=p(a),B=p(b);fio(A.xo,y0,B.xi,y0,(A.xo+B.xi)/2)};
 reto('A1','A2');reto('A2','A3');v('B1','B2');reto('MX','G1');reto('G1','S1');
 const e1=ent('A3'),e2=ent('B2'),a=p('A3'),b=p('B2');
 const xm=e1.x-g/2-2;fio(a.xo,y0,e1.x,e1.y+13,xm);
 fio(b.xo,b.y,e2.x,e2.y+13,xm);
 poeSV()}
function trilho1(h){return `<div class="tr" style="height:${h}px;margin-top:6px"><div class="gp midi"><h4>MIDI MIX · ● pegou ↑ esperando</h4>${akai()}</div><div class="gp alt"><h4>ALTERADOR</h4>${itens('alt')}</div><div class="gp som"><h4>SOM</h4>${itens('som')}</div><div class="gp tec"><h4>TECLA</h4>${itens('tec').replace(/>12</,'><')}</div></div>`}
