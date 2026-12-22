/* FUSÃO 3 · o fio mora no título. Painéis colados (tmux), sem vão: a linha do nome de cada caixa É o fio da imagem. No MIX cada faixa entra
   reta na sua própria altura e bate no BARRAMENTO (a barra branca): a ordem das faixas na tela é a ordem das camadas. */
const FIO='<i class="fio"></i>',PTA='<i class="pt"></i>';
function fusao3(){
 const mini=126,cols=L?[22,mini,mini,'1fr',156,138,186]:[22,'1fr','1fr','1fr','1.08fr','1fr','1.62fr'];
 const tcol=cols.map(x=>typeof x=='number'?x+'px':x).join(' '),tr=TR?122:0,hu=HM-tr-(TR?6:0);
 const fr=cols.filter(x=>typeof x=='string').reduce((a,x)=>a+parseFloat(x),0),fix=cols.filter(x=>typeof x=='number').reduce((a,x)=>a+x,0),un=(W-16-fix)/fr,cw=i=>typeof cols[i]=='number'?cols[i]:un*parseFloat(cols[i]);
 const tw=cw(1)*9/16,r=TR?28:AD?28:Math.min(38,Math.floor((hu-24-2*(22+tw+9)-26)/8)),hB=L?164:0;
 const hA=22+tw+5*r+9,rows=L?`24px 1fr ${hB}px`:`24px ${hA}px 1fr`,st=(c,r,x='')=>`grid-column:${c};grid-row:${r};${x}`;
 const m=L?'est':'',mb=L||TR?'mini':'',ent0=(e,ult,mm)=>`<h3>${PTA}<b>${e.nm[0]}</b><span>${e.nm.slice(2)}</span><span class="dim">${mm?'':e.pos+' · '}${e.md}</span>${FIO}</h3><div class="en ${mm}">${row(e.c,0,0,mm)}</div>`;
 const f=(i=1)=>({pre:i?PTA:'<i style="width:5px"></i>',fio:FIO,lg:''});
 const neon=L?`<div style="${st(4,2)};display:flex;min-width:0;min-height:0">${lente(hu-24-hB,Math.min(cw(3)-128,330),{s:'flex:1'}).replace('<h3><b>A3</b><span>neon</span>',`<h3>${PTA}<b>A3</b><span>neon</span>${FIO}`).replace('Z volta · ← → anda</span>',`Z volta</span>${FIO}`)}</div>`:bx('A3',{...f(),m,foco:!AD,cf:AD?-1:1,s:st(4,2)});
 const mixA=`<div class="oca" data-id="MA" style="${st(5,2)}">${ent0(MX.en[0],0,m)}<div style="border-top:1px solid var(--ln)">${th('mix','MX')}<div class="info" style="padding:0 6px;--ri:22px"><b>= MIX</b> A por cima de B</div></div></div>`;
 const mixB=`<div class="oca" data-id="MB" style="${st(5,3)}">${ent0(MX.en[1],1,mb)}<div class="info" style="padding:0 6px;margin-top:6px"><span class="bt">+ entrada</span></div></div>`;
 const vaz=(c,r2,t='')=>`<div class="oca" style="${st(c,r2)}"><h3>${FIO}</h3><div class="info" style="padding:0 8px;--ri:30px">${t}</div></div>`;
 let baixo;
 if(AD){const w=cw(5)+cw(6)-2,gw=Math.round(w*.56),a=adBig(gw,hu-24-hA-22-26-34-26-14,0);
  baixo=`<section class="ad tocando" style="${st('6/8',3)};box-shadow:inset 0 0 0 2px var(--sel)">${a.head}<div style="display:flex;gap:14px;padding:2px 10px;flex:1">${a.graf}<div style="flex:1;min-width:0;align-self:center;--r:${Math.floor((hu-24-hA-22-30)/5)}px">${KN.map((k,i)=>row(k,i==3)).join('')}</div></div>${a.pra}</section>`}
 else if(L)baixo=`<div style="${st(6,3)}"></div>${cenas(st(7,3),6).replace('font-size:13px','font-size:12px')}`;
 else baixo=`<div style="${st('6/8',3)};display:flex;min-height:0">${adLado(TR?86:128,{s:'flex:1.7;min-width:0',mini:TR,w:TR?120:150,r:Math.floor((hu-24-hA-46)/5)})}${cenas('flex:1')}</div>`;
 const g1=L?`<div style="${st(6,2)};display:flex;flex-direction:column;min-width:0">${bx('G1',{...f(),m})}${adMini({h:34})}</div>`:bx('G1',{...f(),cf:AD?0:-1,s:st(6,2)});
 pinta(`<div class="cola" style="display:grid;height:${hu}px;grid-template-columns:${tcol};grid-template-rows:${rows};--r:${r}px">
 ${NV(1,'FONTE','',st(2,1))}${NV(2,'EFEITOS DA FAIXA',L?'':' só a imagem da faixa',st('3/5',1))}${NV(3,'MIX','',st(5,1))}${NV(4,L?'GERAIS':'EFEITOS GERAIS','',st(6,1))}${NV(5,'SAÍDA','',st(7,1))}
 <div class="fxa ${AD?'':'on'}" style="${st(1,2)}"><b>A</b><span>câmera</span></div><div class="fxa" style="${st(1,3)}"><b>B</b><span>vídeo</span></div>
 ${bx('A1',{...f(0),m,s:st(2,2)})}${bx('A2',{...f(),m,s:st(3,2)})}${neon}${mixA}${g1}${bx('S1',{pre:PTA,m,s:st(7,2),fim:m?'':saidaInf})}
 ${bx('B1',{...f(0),m:mb,s:st(2,3)})}${bx('B2',{...f(),m:mb,s:st(3,3)})}${vaz(4,3,'<span class="bt">+ efeito na faixa B</span>')}${mixB}${baixo}</div>${TR?trilho3(tr):''}`);
 // o barramento: da linha do título de A até a de B, na borda direita do MIX
 const a=R(document.querySelector('[data-id="MA"]')),b=R(document.querySelector('[data-id="MB"]'));
 document.querySelector('.main').insertAdjacentHTML('beforeend',`<div class="bus" style="left:${a.r-3}px;top:${a.y+9}px;height:${b.y-a.y+6}px"></div>`)}
function trilho3(h){const l=q=>`<div class="gp ${q}" style="${q=='tec'?'flex:1':''}"><h4>${NQ[q]}</h4>${itens(q)}</div>`;return `<div class="tr" style="height:${h}px;margin-top:6px">${l('midi')}${l('alt')}${l('som')}${l('tec')}</div>`}
