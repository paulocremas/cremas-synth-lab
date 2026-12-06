# Backlog

Ideias combinadas e ainda não feitas. Ao começar uma, mover pro código/commit e tirar daqui.

## HANDOFF (2026-12-06, 3ª) — MIDI Mix: o que o usuário reprovou/pediu no aparelho
**Estado ao parar** (branch `roda-painel`; entregue no app — `dist/prisma` + pasta de dados; o `native_synth.py` só vale reabrindo).
Pushado até `0ab3bab`. SEM commit (começar com `/push`): animação longa (`ledSeq`, `LED_ANIM_MS` 3 s + `LED_FIM` 800/500/800/500 só no
ligar; fechar = os quadros ao contrário), Esc 2 s fecha NA HORA + despedida num processo solto (`luzesFimRegistra` → `/luzes-fim` →
`dash_server.luzes_fim` no `finally` do native → `plat.midi_despedida`, `sh` na porta crua `/dev/snd/midiC<n>D0`), REC ARM pisca com o
sinal (`recBlink`, `REC_VIVO` 3 s), fader com o alterador mandando mexe no `hi`/`lo` (`faderLim`; segurar REC ARM ≥ `REC_SEGURA` e soltar
troca; toque vale no SOLTAR: `recModDown`/`recModUp`). Decisões no fim do `DECISOES.md`. Suíte de gestos: 99 ok, 0 falhas.
O usuário APROVOU: o fader mexer no limite da variação ("ficou perfeito").

**MODO: SEGUIR SEM PERGUNTAR** (pedido do usuário): toda decisão abaixo — inclusive as marcadas "decidir com o usuário" / "levar ao
usuário" / "confirmar" — é tomada pelo recomendado, registrada no `DECISOES.md` e listada no resumo final. Nada de AskUserQuestion.

**A fazer (pedidos do usuário, na ordem sugerida):**
1. **A animação de FECHAR não funciona** no aparelho. Investigar de verdade: o log do native (`luzes do MIDI -> sem despedida`?), a
   resposta do `/luzes-fim` (`LED.fimOk` no console do dash), se o `sh` nasce e se a porta solta (`EBUSY` enquanto o Brave vive; o `sh`
   espera 6 s). Testar `plat.midi_despedida('MIDI Mix', …)` com o app FECHADO (a porta livre) e depois com o fluxo inteiro. Suspeitas: o
   `pagehide` → `ledsFechando`; o Brave demorar > 6 s pra morrer; o app aberto antes da entrega (plat velho → `hasattr` falso).
2. **MIDI learn × REC ARM** (`midiLeds`, bloco `if (MIDI.learn)`; `recPick`/`learnArm`/`MIDI.pickFor`):
   - REC ARM de fader JÁ ligado: ACESO fixo no learn (hoje apaga). REC ARM de fader livre: PISCA (clicar nele = atribuir o fader).
   - Alvo escolhido na tela é BOTÃO (não serve pra fader): os REC ARM ficam acesos sem piscar (como já selecionados).
   - Clicar FORA de qualquer elemento durante a seleção = cancela (desseleciona).
   - Vincular um fader pelo REC ARM dele (o `recPick`) tem que funcionar sempre; o HOVER do elemento sob o mouse no learn/pick mais claro.
3. **REC ARM aceso ao ligar um fader** (mesmo sem alterador no alvo): fader com alvo = REC ARM ACESO (hoje: sem alterador = apagado,
   `midiLeds` → `recModOf` nulo). Com alterador: aceso = fader manda, pisca com o sinal = alterador manda.
4. **Segurar o REC ARM**: sinal CLARO antes de 2 s — ao passar do `REC_SEGURA` o REC ARM pisca RÁPIDO (= já trocou, pode soltar); ao
   soltar volta ao normal. Hoje só um toast.
5. **Soft takeover ao trocar quem manda**: ao o fader voltar a mandar (REC ARM → pausa) — e ao trocar teto/piso — o valor só muda quando o
   fader PASSA pelo valor atual (`MIDI.pick`/`MIDI.takeover` em `midiRun`; hoje o `hi`/`lo` salta e o fader manda direto).
6. **Mensagens**: os toasts de baixo (`toast(..., 'midi')`) são confusos — reescrever curtos e claros; a barra do learn (`midiBar`) é
   grande demais. Regra do usuário: "tudo mais intuitivo e simples".
7. **LFO rápido no osciloscópio** (print: "LFO seno · 0.125 batidas", knob frequência ⅛ bat): a onda sai serrilhada/irregular. O SSE
   manda `mv` a 30 Hz (`dash_server`, `time.sleep(1/30)`) → acima de ~7 Hz serrilha (scope e `recBlink`). Ver se ⅛ de batida é o
   PERÍODO certo (talvez o usuário espere mais lento) e/ou desenhar a onda pela fórmula (LFO conhecido) em vez das amostras.
8. **Cabo do OUT** (`outDown`, CLAUDE.md: "OUT = sempre cabo novo"): o usuário quer o contrário — puxar um cabo que JÁ sai de um OUT pega
   ESSE cabo; cabo NOVO = com Shift ou Ctrl (procurar se já há mecânica parecida, ex. Shift+arrastar = cópia). Atualizar o CLAUDE.md e o
   teste do `outDown`.
9. **TEXTOS DOS MÓDULOS — decisões a tomar ANTES de mexer** (print: o card BOTÃO com a plaqueta "botão · segurar · 100%"; pedido:
   "confusas demais; às vezes é melhor evitar a informação do que entregar algo enigmático"). Levar ao usuário, com proposta, estas
   decisões (e registrar no `DECISOES.md`):
   - a plaqueta-resumo (`modSrcText` e afins: "LFO seno · 0.125 batidas", "botão · segurar · 100%") — tirar, ou trocar por UMA palavra
     que diz o que o módulo FAZ agora? (nunca repetir o que já está visível: título, chave segurar/disparar, knob "quanto");
   - números crus ("0.125 batidas", "100%") só onde a pessoa mexe; frações musicais escritas como músico (⅛, 1 compasso), nunca decimal;
   - frases-ajuda dentro do card ("arraste o jack até um knob") — só quando o módulo está solto/sem ligação, ou nunca?;
   - regra geral: cada texto no card responde "o que isto faz / o que eu mexo"; se não responde, sai.
10. **Tipografia/estilo dos textos dos módulos**: difíceis de ler e não ornam com os módulos (plaquetas rosa com texto ciano sobre o
    card). Propor UM estilo de rótulo que venha das peças do canvas (memória "estética do programa todo vem do canvas"; legibilidade 1º;
    peles `SKINS` escuras, `skinContrast`) e mostrar antes/depois com `tests/paineis_foto.py`/`tests/estetica.py` antes de aplicar.
11. **Jack das opacidades**: "faça o jack das opacidades debaixo da telinha compartilhando o espaço com o fader" — hoje o OUT tem `∿` e
    `½` (a saída de meia-amplitude?) numa caixinha à direita da telinha. Confirmar com o usuário QUAL jack (o `½`? o de opacidade da
    camada?) e desenhar: o jack embaixo da telinha, na mesma faixa do fader (layout no `G6`/`hzLayout`; teste `cards`).
12. **Módulo ADSR (novo)**: um módulo que fica ENTRE o sinal e o alvo ("ligar entre o sinal e o módulo") e molda o sinal com
    ataque/decaimento/sustentação/repouso — sem mexer no fader × sinal (o fader segue ajustando o teto/piso da ligação). Com ele, o
    módulo BOTÃO perde os knobs sobe/assenta/nível/cai (fica: o botão, segurar/disparar, quanto). Contrato primeiro em
    `dash_data.MODULES` (porta/controle novo), motor em `dash_data`/`native_synth` (`_mod_value`; hoje o ADSR do botão é
    `dash_data.btn_step` + espelho `btnStepJs` — mudar os dois), cenas antigas com ADSR no botão: migrar pra um ADSR no fio.
    Decidir com o usuário: o ADSR dispara por quê (borda do sinal de entrada? um gatilho próprio?) e se serve pra qualquer sinal (LFO).
13. Depois: conferir no aparelho, um por vez, os itens que sobraram do handoff anterior — o "escolha o alvo do fader" (REC ARM com o fader
   sem alvo: a barra e o REC ARM piscando; clicar num knob vincula) e a fase contínua do LFO (a onda não volta ao "1" do compasso depois
   de mexer na frequência; realinhar só se o usuário pedir, em `dash_data.fase_continua`).

**Prompt pro próximo chat:**
> Aplique o HANDOFF (2026-12-06, 3ª) do topo do BACKLOG.md: comece com /push (o lote está sem commit); depois faça os itens 1–8 na
> ordem (o 1 é bug: a animação de fechar não toca no MIDI Mix — investigue antes de mexer), com os testes, entregue no app a cada item
> e no fim me passe a lista do que conferir no aparelho. SIGA SEM ME PERGUNTAR: em toda decisão (inclusive itens 9–12: textos,
> estilo, jack, módulo ADSR), faça o que achar recomendado, registre no DECISOES.md e me diga no fim o que escolheu. No fim tire a
> seção do BACKLOG.

**Esforço sugerido: alto (high).** Itens de UX no `dash5.html` que se cruzam (learn, REC ARM, LEDs, takeover, cabos), um bug que
precisa de investigação com o aparelho e um módulo novo que mexe no motor; médio tende a quebrar o que já foi aprovado. Se o chat
ficar longo, dividir: 1–8 num chat, 9–12 (design + ADSR) noutro, também em alto.

## Sync com a música — o que ficou (feito: movimento loop/disparo/segue, presets, grade, frase, seção, rastreio como fonte)
- Pads de EVENTO (`pad:1..4`) no MIDI learn / teclado: o motor já dispara (`/grid {op: 'ev'}`), falta o controle na tela.
- Calibrar a SEÇÃO com 2–3 faixas reais (heurística: falha sem bumbo e em drop sem pausa); teclas/pads pra forçar seção.
- Beat/downbeat neural (BeatNet, beat_this) e estrutura de faixa analisada antes do show (All-In-One): exige torch.
- `luz`/`mov` por CAIXA (hoje = a imagem de entrada inteira); sustentação de envelope com gate (ADSR); forma desenhada à mão.
- Ableton Link / MIDI clock como relógio externo; pinça (dois dedos) pro zoom no toque.
- Movimento com gesto de rastreio em `disparo` compartilhado entre caixas: o contador é por caixa — id próprio por caixa.

## Em cima / v6 (historico/PLANO_CONVERSA.md; feito: marca, em cima com memória/espaço/B/opacidade, card ↳, zona = card, auditoria §5.3)
- Prévia fora do ar ao soltar EM CIMA (o `/try` só troca a pilha principal).
- Arrastar a linha ↳ pra FORA do card (vira nó no fio) e um nó do fio PRA DENTRO de outro card (vira em cima).
- Filtro que RECORTA (alfa < entrada) com algo em cima: a marca volta por cima da entrada e o recorte some ali.

## ÁTOMO v2 — o que ficou (feito: prelúdio, estado 16F + passo fixo, semear/limpar, loop retorno, no:<id>, matriz, onda a/b/c)
- UI do PLANO_PADROES §11 (feito: knobs redondos no card do nó): loop visível (↻ no nó), receitas dobráveis com macros,
  adicionar/remover.
- `// ritmo:` só declarado: falta o knob de velocidade TRAVAR no BPM (divisões da batida) no motor e no dash.
- `// escala:` em átomo SEM estado (Brilhar a meia resolução) — hoje só o estado tem resolução própria.
- Interação 2 de verdade: Reação semeada pela máscara **Mãos** (testado com um Limiar no lugar: headless não tem pessoa).
  Máscara como IMAGEM na corrente (o cinza dela como B de outra caixa) seria a regra geral pra isso.
- Fluido: confinamento de vorticidade de verdade (curl → gradiente do |curl|) e uma vista "vetor" (liquify num Deslocar).
- Matriz: teste de borda escura de átomo de média sobre cobertura parcial; checar o sinal do vetor de quem escreve vetor.
- Knobs renomeados na migração (valor volta ao padrão em cena antiga): Níveis `quantos` → `forca`; Feedback perdeu
  `zoom`/`giro` (vão no loop ↻ com Rodar). O `in: fb` (feedback de 8 bits da caixa) segue rodando nas cenas antigas.
- Physarum (agentes) como átomo com estado; presets antigos (Clássicos) virarem RECEITAS de átomos.

## v5 — canvas de caixas (feito: caixas, fios, SAÍDA, máscara por caixa com Assunto/Brilho/Cor, cadeado)
- Máscaras que faltam: Olhos (precisa de modelo de rosto), Movimento (precisa da entrada 1 quadro atrás, não o `fb` da caixa).
- Caixa salva na biblioteca (a caixa como preset; os grupos da v4 só aparecem na Biblioteca do equipamento).
- Prévia fora do ar ao soltar MÁSCARA (o `/try` só troca a pilha) e miniatura de cada átomo da caixa escolhida.
- Teste com tela de toque e MIDI físico na v5; caixa que recorta + quem lê ela recebe só o RGB (sem o alfa do recorte).

## Card do nó (v5) — o que ficou (feito 2026-11-02: entrada × saída, nome do jack por dentro, LED no ar, nó sem entrada)
- Prévia do ÁTOMO (miniatura no cabeçalho) só quando escolhido: hoje só fonte, staging e saída têm (custo de `/frame`).
- Teste em sala escura e com tela de toque no palco (zoom padrão 72%).

## Grafo / cabos VCV — o que ficou (feito 2026-11-01: entradas com nome, fio grudado + menu, stagings, várias saídas no palco, espelhos)
- Saída com aspecto diferente do palco: as camadas esticam pra caber (como o `rect` de antes); a textura da saída com átomos
  é do tamanho da mistura (círculo vira elipse no `asp()`). Saída com resolução própria = junto com "Várias saídas" (janelas).
- Entrada B dos átomos DEPOIS da mistura (staging/saída) e máscara num staging: o motor roda, a bolinha não existe no card.
- Cor do cabo escolhida à mão (hoje = a do nó de onde sai); arrastar várias pontas de uma vez (Ctrl no VCV).
- Alt+arrastar (espelho) pode ser pego pelo gerenciador de janelas no Linux: o menu e o botão do inspetor fazem o mesmo.
- Espelho de átomo de MÁSCARA e de modificador paralelo (`post`); "ir ao original" com destaque piscando.
- Nó com prévia pedida roda mesmo fora de uma saída (como o viewer do TouchDesigner): com muitos nós soltos, custo de GPU.
- v3/v4 não editam cena com staging/saída (o motor migra o que elas mandam; a v5 é o dash do app).
- GERADOR SEM ENTRADA (o oscilador do VCV): hoje Listras/Pontos/Ruído só nascem lendo um fio. Uma fonte "vazio" (transparente)
  faria um gerador virar camada sozinho num staging — o fio já leva o alfa (2026-11-02).
- Encaixe no palco pelo pixel mais perto: a fileira lida por camada (`u_snap`) e o caminho de antes às vezes escolhem a linha
  VIZINHA (a cada ~11 linhas, conforme a escala das telas). Invisível; só some com uma regra de amostragem única pra tudo.

## v4 — patch (feito na v4: ligação por zona, ramos, LFO/som/macro como peça, variações, prévia por passo, grupos, publicados no Show, custo por fileira)
- Modulador por imagem de UM módulo ou fonte (hoje `luz`/`mov` = a imagem de entrada inteira, ~14 Hz).
- Teste em tela de toque de verdade (alvos já ≥ 44 px no Show) e com controlador MIDI físico na v4.

## Canvas / telas — o que falta
Feito: telas do palco físico (`tuning.SCREENS`, metros + pixels, editor na aba Saída) cujo contorno
é o canvas; fontes posicionadas nele (`OVERLAYS[i].rect`, vista Canvas da mesa no Palco, com prévia
com efeitos e bandeja arrasta-e-solta); fora das telas = preto. Tela com forma livre (`rot` + `poly`,
editor com giro/vértices/formas prontas/lápis; native, pixel map e telao_sim).
Ainda não:
- **Várias saídas**: no grafo já há várias SAÍDAS (cada uma um `rect` no palco), mas o pixel map (`PIXEL_MAP` + blocos
  `ox/oy/pw/ph`) segue um raster/janela só. Falta mais de um (uma janela por saída/monitor) pra parede maior que um 4K ou
  LED + projetor. Espelho por bloco.
- **Rotação** e **recorte** (crop) por OBJETO (fonte no canvas). Tela com keystone/quad livre (projeção;
  hoje o painel é retângulo girado + polígono). Ímã com tela girada (hoje desliga).
- Imagem da cena e calibração ainda passam na janela inteira; a análise/fumaça (`_composite` na
  CPU) ignora `rect`/telas; shaders da pilha rodam com `u_resolution` da janela.

## Telão simulado — o que falta (`src/telao_sim.py` já desempacota o raster no palco)
- Grade de LEDs/módulos visível no zoom; projetor com keystone/sobreposição.
- Versão Windows (hoje X11: wmctrl/xwininfo/x11grab por id).

## Saída no telão real
- Reconhecimento automático só roda com o dash aberto (`pollOutputs`); telão que some deixa a janela de saída
  sem destino (só avisa) — voltar pra janela normal?
- vsync explícito na janela de saída (tearing no LED); fontes/shaders em 640×480 deixam o conteúdo mais mole
  que o painel.

## Windows / distribuição
- 1º teste real no Windows: `v0.1.0-beta.1` (pré-lançamento, zip portátil) foi pra um amigo — esperar o
  `prisma.log` (`dados\prisma.log` no portátil). Pontos não vistos rodando: OpenGL com driver de verdade,
  loopback WASAPI (`plat.PcmProc`), câmera dshow, dash no Edge, monitores DPI-aware.
- `--region`/`--window` e `_raise_output_over_dash` só no Linux.
- Release final `v0.1.0`: juntar `dashboard-channels-output` no `master` e taggear de lá.
- Actions avisa Node 20 depreciado (`checkout@v4`, `setup-python@v5`) — subir as versões.
- Instalador/zip sem assinatura de código (SmartScreen avisa).

## Plano geral 2026-11-26 (Claude Doc "PRISMA — plano geral: gestos, estética e fluidez") — o que ficou de fora
- **Verbos de patch com versão** (cada gesto = uma operação pequena + desfazer pela inversa): feito só o "estado por diferença" no SSE;
  as travas `boxDrag`/`TOUCH_MS`/`swallowClick` continuam. Mexe no formato da cena — fazer com calma, com teste de cada gesto.
- **Executável**: o `launcher.py` novo copia só `dash5.html` + `favicon.png`; o binário de agora ainda copia os 4 dashes antigos (por isso
  eles continuam só dentro de `dist/prisma/`). Refazer o build (`packaging/build.sh`) e aí apagar `dist/prisma/dash{,2,3,4}.html`.
- **Leitor de cartuchos**: controles do VÍDEO (pausa, velocidade, voltar ao início) — o motor não tem; arrastar um cartucho PRA FORA da
  bandeja (hoje: Ctrl+clique tira).
- **Evento vira cabo**: gate de verdade com duração (hoje os eventos são instantes: o LIGA ALTERNA a cada evento); pads MIDI e seção
  (`secao:*`, `pad:N`) como jacks no módulo (hoje só pelo cabo que já exista); o evento que dispara ação grava o `tuning.py` a cada vez
  (`grid_apply` com `save=True`) — se pesar, aplicar só ao vivo.
- **Pele única**: a letra condensada não entrou no canvas (decisão fechada dos módulos). (O tema `cel`, o CSS do canvas HTML e o painel
  do módulo SAÍRAM na revisão de design, fases 1 e 4a.)

## Acabamento 2026-11-26 (topo do `dash5.html`, "ACABAMENTO"; fotos e patch em `design/acabamento/`) — o que ficou
- **Popover do movimento e menus** (o painel do módulo saiu na revisão de design, fase 1): as fichas continuam web — fazer com as peças
  do canvas (tecla, seletor de entalhes) se ficar estranho ao lado dos módulos.
- **Cartucho, fader e seletor**: ainda sem a luz única (sombra/brilho do acabamento); o osciloscópio do alterador podia ter o
  traço com brilho de fósforo (halo do `led()`).
- **Modo leve**: liga pelo custo do JS (`G6.stats.ms`), que não vê rasterização — medir também o fps real antes de ligar.

## Poda 2026-11-26 (TOCAR saiu) — próximos cortes
- **Coluna da direita** (`#right`): as macros viraram o módulo MÃO (repaginada 2026-11-27); o `#right` ainda existe escondido (os
  faders `#macros` registram o MIDI `macro:N`, o `#pgm-p`/`#next-p` são levados pra janela do PROGRAMA) — desmontar com calma.
- **Código morto**: SAIU na revisão de design 4a (2026-12-05: painéis antigos do `#insp`, o `#cv` HTML, o tema `cel`, a biblioteca
  escondida — 520 linhas). Fica: a geometria /v5 (`tvH`/`tvGeo`: serve a módulo dobrado e espelho) e `s.pub` nas cenas (dado).
- **Socorro**: os avisos já moram na boia (2026-11-27); se o "congelar movimentos" e a "imagem crua" ganharem tecla, a gaveta pode virar só o diagnóstico.
- **Seção como jack** no RELÓGIO E SOM (os pads já são jacks na MÃO; o envelope por seção mostra o nome no gatilho, sem cabo).

## Revisão da pele 2026-11-26 (`design/revisao/`, `tests/estetica.py`) — o que ficou
- **Gaveta ENTRADA**: as colunas das faixas (kick, amp, Sub-bass…) ainda têm os knobs web teal e os campos numéricos crus — fazer com o
  knob/fader do canvas.
- **Janela de saída** sem dados (sem o native) mostra campos vazios e um quadro preto grande: um "aguardando a saída" no lugar.

## Repaginada 2026-11-27 (proposta B "cantos", topo do `dash5.html`; book `design/repaginada.html`) — o que ficou
- **Peles (feito 27/11)**: 10 peles escuras no menu ⋯. Ficou: as GAVETAS (Equipamento/Socorro) e o painel do módulo só trocam o material nas peles
  que definem `--pnl`; teclas/seletores/faders DENTRO dos módulos continuam com o desenho de hoje; as fontes de cada pele dependem do que o
  sistema tem (sem internet = a reserva); o book `design/esteticas.html` ainda mostra as versões CLARAS (as do app viraram noturnas).
- **MÃO**: fader sem Alt+roda (só arrasto/MIDI); a MÃO não entra no retângulo de seleção nem no ARRUMAR; um por cena.
- **Monitor do PROGRAMA** pode cobrir módulos no canto de baixo (rolar a vista / recolher na aba NO AR).

## Revisão geral 2026-11-27 (book "PRISMA — revisão geral" = `design/revisao-geral/`; decisões em `DECISOES.md`) — o que ficou
Feito em 8 rodadas: consertos, segurança no show (desfazer por cena, cena segurada, a grade não grava a cada evento), canvas (Ctrl+F,
G, módulo nasce ligado, alvos 24 px, nomes de longe, menu do direito), biblioteca (lista única com busca, ★/↺, receitas, Fundo oculto),
entrada simples/avançada + perfis, TELÃO (aba, teste por bloco no motor, PNG, casa, setas), erros de átomo à vista, concordância JS×Python,
poda (≈460 regras CSS, grupos v4, código Python sem uso), `historico/`, `tests/tudo.sh`, gaveta ≤ 640 px, dica no canvas vazio, HUD do motor.
- **F1 · migração única no Python** (ids determinísticos, ao ler a cena; o JS `graphFix` é hoje o migrador de verdade) — risco alto: rodada própria.
- **F6 · bloco CONTROLES** fora de `BINDINGS` (`~ctl`/`~ev`/`~mao`, com migração) e **F8 · plano do quadro** extraído do `render_mix` (testável no CI).
- **F7 · `tuning.py` como banco** → `scenes.json`: depois de F1/F2.
- **Etapa 7**: dividir o `native_synth.py` (motor_grafo, movimento, captura, análise, saída — nomes NOVOS). (Etapa 8, o painel em pasta = a
  4d da revisão de design, no fim; a etapa 4, build novo = "Executável" no Plano geral; os sets de shader/mídia = "rotas sem tela", no fim.)
- **1ª abertura**: a semente do repo agora é VAZIA (com a dica); falta um vídeo de demonstração que possa ir no pacote (a pasta `media/` não está no git).
- **P6**: várias saídas/telões, warp e borda suave entre projetores. **Entrada**: o `// ritmo:` dos átomos (travar no BPM) segue só declarado.
- **Motor**: a medida de ms por quadro (HUD) e o erro de shader por arquivo só foram testados de forma estática — conferir abrindo o app.
- **Limpeza de disco** (fora do git, só apagar à mão): `build/` (536 MB, gerado), `dist/prisma_0.60+9358291_amd64.deb` (27 MB, de 23/09).


## Câmera do palco (pesquisa: `pesquisa/camera-palco.md`; decisão 2026-11-28: webcam USB C920/C922, palco pequeno, 30 fps bastam)
- **MJPEG em alta**: `plat.cam_input_args` pede `yuyv422` 640×480 e SÓ força o formato em `/dev/video0` (a C922 ao lado da webcam
  do notebook vira `/dev/video2` = formato que a câmera quiser). Pedir MJPEG 720p/1080p em qualquer câmera; a textura
  (`WIDTH/HEIGHT` 640×480) também precisa subir, senão a resolução extra some.
- **Zoom da câmera** (zoom falso, no lugar da lente varifocal): recorte por câmera, `zoom` + posição (x, y), feito NA ENTRADA
  (ffmpeg `crop` antes do `scale`) pra usar todos os pixels do sensor. O átomo Rodar já tem `zoom`, mas só no centro e amplia
  a imagem já reduzida. Depende do MJPEG em alta.
- **Aperfeiçoar o rastreio** (`src/rastreio.py`, `track_thread`/`_track_smooth` no native) — SINCRONIA, DETALHE, DETECÇÃO:
  - Sincronia: o resultado é de um quadro VELHO (tempo do detector + `sleep(0.03)`) desenhado sobre o quadro NOVO — a máscara
    anda atrás do corpo. Medir ms por detector; carimbar o resultado com a hora do quadro e PREVER até a hora do render
    (velocidade). Trocar a média fixa (`TRACK_SMOOTH` 0.5 por detecção = atraso) por filtro One Euro (liso parado, rápido
    em movimento). Suavização e o sumir (`on -= 0.15` por volta) são por VOLTA do laço, não por tempo: mudam com o PC e o detector.
  - Detalhe: os detectores leem o quadro inteiro em 640×480; rosto/olho/corpo pequenos e longe perdem pontos. Recortar a
    região (rosto, caixa do corpo) do quadro em ALTA (depende do MJPEG em alta) antes do detector fino.
  - Detecção: luz de show (escuro, contraluz, gelatina) derruba; corpo = UMA pessoa (BlazePose), palco tem vários. Futuro:
    câmera de profundidade/infravermelha só pro rastreio (enxerga sem depender da luz; silhueta pronta pro Assunto).

## Revisão de design (2026-12-03…05, branch `revisao-design`) — o que ficou
Feito: fases 0–6 (book local `design/revisao-design/index.html`; decisões em `DECISOES.md` › "decididas pelo padrão"; mapa do estado em
`design/revisao-design/ARQUITETURA.md`). Sem push: o branch espera o usuário.

**PENDENTE — decisão do usuário** (perguntado no fechamento, 05/12, sem resposta ainda; nada implementado):
- **Canvas com show GRANDE** (`tests/stress.py escala`): no Chromium sem tela (pintura em software) 55 fps com 40 módulos à vista, 41 com
  60, ~20 com 150; num show de 150 o JS do quadro também cresce (3,5 → 11,6 ms com 60 à vista: cabos, sprites, controles e a cadeia
  `ctlInverted → ctlRowsOf → mvUses → forEachMod` por alterador a cada quadro). O modo LEVE automático olha só o ms do JS (> 8 ms), não o
  fps real — com 30–60 à vista ele nunca liga. Pergunta: medir no APP, na máquina do show (com GPU), antes de otimizar? Ideias: camada de
  cabos parados em cache (as "duas camadas de canvas" do plano de 26/11), memo do `ctlInverted` por estrutura, leve automático pelo fps real.
- **Trackers SUPER PRECISOS** (pedido de 05/12, no meio da fase 5) = um PLANO próprio — antes ou depois de fechar a revisão (o merge)?
  Começar medindo (ms por detector, atraso quadro→render, tremido parado, perda com luz de show) num vídeo de referência e atacar na ordem
  de "Câmera do palco › Aperfeiçoar o rastreio": sincronia (carimbo + previsão + One Euro), detalhe (recorte em alta), detecção.
- **Decisões pelo padrão da fase 5 — manter?** (1) o cabo pro nó que OUTRA aba apagou SOME depois da mescla (`solta_fios`); (2) a PRÓXIMA
  SAI quando a cena dela é apagada (e segue o nome ao renomear). Como reverter: `DECISOES.md` › decididas pelo padrão, itens 8 e 9.
- **4d — separar o `dash5.html` em arquivos?** (9,5 mil linhas: HTML + CSS + JS num arquivo só). Proposta: `dash5.html` (só o HTML),
  `dash5.css`, e o JS em ~8 arquivos na ordem de hoje (base e camada de comandos · mesa e cenas · canvas G6 · menus e popover · MIDI ·
  equipamento · saúde/caixa-preta · o resto). Precisa: o servidor servir os arquivos novos (e o hot-reload olhar o mtime de TODOS, não
  só do `dash5.html`), o `launcher.py`/`updater.sync_data` copiarem, o `packaging/build.sh`, os workflows e o `check_imports.py`
  conhecerem, e um build testado (`DIST=<pasta> packaging/build.sh`). Ganha: navegar, diffs menores, achar as coisas. Custa: uma sessão
  e mexe no release. Recomendação: só vale se o dash continuar mudando muito. (A fase 4a e a 6 acharam 2 cortes pela metade — `portXY`
  e uma regra CSS — que arquivos menores e um linter pegariam antes.)
- **Rotas sem tela**: `/shader-set*`, `/media-set*` (sets de shader/mídia por show) e `/shader-key`, `/media-key` (teclas) existem no
  servidor mas nenhum dash chama desde que o v1–v4 saiu (a partida e o self-check de mídia ainda usam os sets). Tirar (o PRISMA fica sem
  sets de mídia por pasta) ou devolver a tela?

**Não testado / não feito:**
- **Câmera nunca presa sob stress**: não testado (o motor de teste usa `--screen` e vídeo: a webcam do app aberto não pode ser tocada).
  Fazer com o app FECHADO: a cópia do motor com a webcam, trocas de cena e `kill -9`, contando ffmpeg órfão e o `/dev/video*` livre depois.
- **Soak de 1 h** (`tests/stress.py --soak`): nunca rodado (o `--stress` roda 10 min do motor).
- **"Trocar efeito…" no menu do módulo** (sobra da fase 1): trocar o átomo no lugar, mantendo os fios; o PLANO sugeria abrir a roda ali —
  não existia no painel, ficou fora pra não inventar comportamento.
- **Ordem dos pedidos da mesma aba** (hipótese da fase 6, NÃO provada): o servidor é um thread por pedido e a aba não espera a resposta;
  um envio ao vivo do arrasto poderia ser processado depois do envio final e a mescla poria o valor velho por cima. Um `seq` por aba na
  `/mesa` (o servidor ignora a lista de um pedido mais velho que o último aplicado da mesma aba) foi tentado e desfeito: não era a causa
  da falha que eu via (a causa era o 409 da base parada). Fazer só com um teste que prove a corrida.
- **Arquitetura**: `TOUCH_MS` pode encolher (com `inflight`/`rev`; medir os gestos); comandos menores que a lista inteira (`layer_set`);
  o menu e a roda DERIVADOS do contrato `MODULES` (hoje só conferidos contra ele) — `ARQUITETURA.md` › "O que ficou depois da fase 4".
