# PRISMA — decisões do painel (dash5.html)

Antes ficavam num comentário de 330 linhas no topo do `dash5.html`, em ordem de data, uma decisão SUBSTITUINDO a outra. Agora:
**o que vale hoje** aqui em cima (curto, sem histórico) e o **histórico inteiro** embaixo, sem cortes (de onde veio cada escolha, com as fontes).
Decisão nova: acrescente no fim do histórico **e** ajuste "o que vale hoje". O topo do `dash5.html` só aponta pra cá.

## O que vale hoje (2026-12-06)

**Decididas PELO PADRÃO na revisão de design (fases 0B–5, 2026-12-03…05) — reverter se pedido.** Uma linha cada; o detalhe está
onde a linha aponta (o histórico, embaixo, tem a pesquisa e o porquê). Book com fotos antes/depois: `design/revisao-design/index.html`.
1. **Anti-estrobo SUAVIZA no tempo** em vez de baixar o master pra 35%; flash medido em luminância linear (WCAG). → "Proteção da saída",
   histórico 0B. Reverter: o `Limiter` do commit antes de `b06a964` (o modo velho não ficou como opção).
2. **Caixa-preta** acusa só escuro que FICA 2 s (pulso do show não conta) e avisa na boia. → mesma seção. Reverter: `DURA_S`/`MEDIA_N`
   em `src/caixa_preta.py`.
3. **Módulo sem painel**: 2 cliques = enquadrar, direito = menu do módulo, movimento = popover; o `#insp` grande saiu. → "O MÓDULO SEM
   PAINEL", histórico fase 1 e 2b. Reverter: o painel foi apagado na 4a (`c4597b6`) — voltar = recuperar de `c4597b6^`.
4. **Clique na cena = PRÓXIMA** (2 cliques = no ar); UMA lista numerada com o LED do REC ARM (o plano tinha grade de 8
   + lista); saíram engrenagem, "próx", segurar, `<select>` do banco, "R1…R8" (e os bancos inteiros em 12-05, pedido: "SÓ CENAS").
   → "CENAS LEGÍVEIS", histórico fase 2. O usuário
   aprovou nas fotos (2b) e avalia no app. Reverter: `padClick` (o clique simples) em `renderScenes`.
5. **Duas abas (ou aba + MIDI) MESCLAM** em vez de uma recusar a outra; o mesmo campo = o pedido mais novo; gesto da cena anterior =
   409 + aviso. → "Estado atômico", ARQUITETURA §4, histórico fase 3. Reverter: `mesa_merge` devolver 409 sempre que a base é velha.
6. **Contrato dos módulos** `dash_data.MODULES` servido no `/vocab` (sem espelho copiado no JS). → ARQUITETURA §5.
7. **A mesa de um gesto num pedido só** (`/mesa`); `/overlays` e `/bindings` ficam pros scripts. → ARQUITETURA §4, histórico 5a.
8. **Cabo pro nó que OUTRA aba apagou SOME** depois da mescla (`solta_fios`); duas abas criando a mesma fonte não colidem
   (`chaves_unicas`). → histórico 5a. PENDENTE com o usuário (BACKLOG › fase 6). Reverter: a mescla recusar (409) em vez de soltar.
9. **A PRÓXIMA segue o nome** ao renomear a cena e **SAI** ao apagar a cena dela. → histórico 5a. PENDENTE com o usuário. Reverter: em
   `rename_scene`/`delete_scene` do `dash_server`.
10. **Consertos sem escolha de gosto** (ficam, salvo pedido): cenas numa gravação só e uma de cada vez (`_SHOW_LOCK`, ordem fixa);
   `.tmp` de gravação morta apagado ao abrir; estado do servidor sobrevive ao hot-reload (`_fica`); MIDI/roda/teclado = toque
   (`io.touch`); o laço do dash não morre num erro; a foto da base de cada aba mantém a mescla quando o histórico passa dela (fase 6).
   → ARQUITETURA §2, §4 e "O dash não congela", histórico 5a, 5b/5c e 6.

**Um modo só, o canvas é o palco e a bancada** (como o VCV). Barra de cima = o que se TOCA: música (TAP dentro dela), a cena (◀ cena ▾ ▶, PRÓXIMA, GO),
EQUIPAMENTO, EFEITOS, MASTER, a boia do SOCORRO (os avisos de saúde moram nela) e BLACKOUT (tampa no botão; tecla `.` direta).
A vista = a pílula no canto de baixo (desfazer · − % + · caber · ⋯ = arrumar, cabos, programa, pele). PROGRAMA = monitor no canto.

**Canvas (o "jogo" G6, desenhado num `<canvas>`):**
- **AO VIVO** (2026-12-16): o painel manda o 1º movimento na hora e os seguintes a cada 25 ms; o knob chega ao valor em 80 ms (`PARAM_SMOOTH_MS`).
- **UMA FONTE = UM ARQUIVO** (2026-12-16, pedido: "não quero selecionar mais de um vídeo"; 12-17: **mais fontes = cada uma ligada num MIXER,
  antes da cadeia de efeitos**): a bandeja, o ▶▶ e o evento "próximo" saíram
  (o ▶▶ voltou em 12-20 como LISTA DA FONTE: abaixo);
  a tecla **trocar a fonte ▾** embaixo da tela substitui o arquivo (cabos e módulos ficam).
- **LISTA DA FONTE** (2026-12-20): direito na fonte › "lista da fonte" marca os arquivos; com lista a fonte ganha a tecla **▶▶** (clique, MIDI,
  cabo de evento) que troca pelo seguinte e dá a volta. Continua UM arquivo aberto por vez.
- Módulo horizontal (`hzLayout`): tela na largura toda, jacks de imagem à esquerda (in, B, másc, opac), OUT à direita, knob-jack (a tampa
  do knob é a porca do jack), seletores (tecla / entalhes / rotativo). Família = material e cor do gabinete.
- Cabo = CLIQUE PEGA, CLIQUE SOLTA (ou arrastar); `CLICK_PX` 8 px de tremido; direito/Esc cancela. Mouse num cabo = o resto apaga DEVAGAR e ele ganha brilho (2026-12-04). Cor do cabo = o TIPO (imagem azul,
  sinal âmbar, evento verde), tom estável pela identidade. Módulo solto num fio entra no meio; sacudir tira da corrente.
- Roda (2 cliques no vazio, Enter, ou cabo solto no vazio) = UM PAINEL de duas colunas no lugar do clique (2026-12-05, pedido: "não gosto
  de como ela é e acho ela feia"; os círculos em volta do ponteiro saíram): esquerda = "tudo" + as famílias com a amostra do material do
  gabinete e quantos têm (IMAGEM em cima, SINAL embaixo; SAÍDA é família própria), direita = a BUSCA em foco (digitar procura em TUDO) e
  a lista (nome + 2 linhas do que faz; ★ só no hover ou marcada; ★ favoritos e ↺ recentes no topo). Com um módulo escolhido, o novo entra
  DEPOIS dele. Cabo no vazio = "depois de X", só o que lê o cabo. Cena sem saída = a saída no topo da lista.
- SAÍDA FÁCIL (2026-12-05): cena sem saída = aviso "nada vai pro ar · + saída" em cima do canvas (cria uma lendo o escolhido ou a ponta);
  direito num módulo › "mandar pra uma saída"; direito na saída › "copiar saída" (= o ⧉ em Telão › Saídas no palco: a mesma imagem
  numa tela livre). Apagar a ÚLTIMA saída marca as fileiras `semsaida` (a cena não "migra" mais como antiga).
- Efeitos de antes dos átomos (`image.frag`, `presets/default|sortidos`) SAEM de toda pilha ao abrir a cena (`dropLegacy`).
- Navegar: touchpad rola, pinça = zoom, roda do mouse = zoom; knob só gira com Alt. H = caber tudo, G = enquadra o escolhido (de novo
  = volta), Ctrl+F = ir até um módulo. De longe (< 42%) o nome numa plaqueta de tamanho fixo. Alvos ≥ 24 px na tela.
- **O MÓDULO SEM PAINEL** (revisão de design, fase 1, 2026-12-04; **decidido pelo padrão — reverter se pedido**): o painel grande que
  abria ao lado (`#insp` com tudo) SAIU. 2 cliques no módulo = ENQUADRAR (= G; de novo, sem ter mexido a vista, volta) em TODO tipo.
  Direito parado no módulo = MENU DO MÓDULO (`moduleMenu`/`nodeMenuItems`): título + 1 linha, cada item = verbo + 1 linha do que faz,
  ✓ = estado, ▸ = escolha (submenu NO LUGAR, com "‹ voltar" — touchpad: nada de flyout no hover). Direito num controle = movimento
  (o POPOVER pequeno `openPop`, ao lado do módulo: presets à vista + "abrir…") + aprender MIDI + "o módulo ▸"; no fader de uma
  entrada: "movimento e eventos" (abaixa/pulsa/respira + entra em/sai em) e "mistura desta entrada". Alterador: direito › sinal.
  No fio = ir à origem / destino / tirar. O que já está NO módulo (fader, olho, liga, knobs, teclas) não se repete em lugar nenhum.
  Cena antiga (lê a fonte crua, "só na batida", região v4) = um item de conserto que só aparece quando a cena tem.
  REVISÃO 2b (2026-12-05, pedido do usuário na revisão das fotos): NADA cortado com "…" nos menus — rótulo e explicação quebram em até
  2 linhas (título: 3); o título do átomo = a categoria + a 1ª FRASE da descrição (`firstSentence`/`atomHead`; o "knob = …" já está nos
  knobs). No popover, "seguir" = "ou andar junto com um da cena": cada ficha diz DE ONDE vem (módulo alterador + a cor do cabo dele |
  "já move: giro de Matiz"), borda tracejada ≠ preset (`mvWhere`, `.chip.mvlink`). O popover abre do lado que cobre MENOS módulos
  (`G6.boxRects`), e o lado fica enquanto couber.
- **SÓ CENAS** (2026-12-05, pedido: "esquecer a ideia de sets e usar só cenas — o tonebank não tem sets"): os BANCOS DE CENAS saíram.
  UMA lista, na ordem do `SCENES`; ◀ ▶, PRÓXIMA, GO e os REC ARM andam nela (dá a volta no fim). "Banco" agora é como num
  sintetizador: a PÁGINA de 8 pela posição (nada a montar). Uma ou duas cenas por banda = nomear a cena pela banda e pôr na ordem da noite.
- **CENAS LEGÍVEIS** (revisão de design, fase 2, 2026-12-04; **decidido pelo padrão — reverter se pedido**; os bancos saíram em 12-05):
  barra de cima = ◀ [CENA NO AR, inteira] ▶ · PRÓXIMA nome · GO. O "cena ▾" de cima pra baixo: as CENAS numeradas pela POSIÇÃO (1, 2…
  = o lugar na lista = o REC ARM) com o LED do aparelho na frente (cinza = tem · verde = NO AR · laranja = PRÓXIMA; piscando como o LED
  configurado em Controle) e, com mais de 8, a faixa "1–8 · nos REC ARM ‹ ›" de cada página · "+ cena nova" (entra no fim) ·
  TRANSIÇÃO (grade, dura, entra com; o resumo na linha) RECOLHIDA embaixo.
  **CLIQUE numa cena = PRÓXIMA** (standby, nada corta: Ableton "escolher ≠ disparar", QLab standby/GO); a PRÓXIMA ganha **GO ▶** na
  própria linha; **2 cliques = no ar** (por tempo, 450 ms: a lista é recriada no 1º); **direito = MENU DA CENA** (pôr no ar agora,
  marcar/desmarcar PRÓXIMA, renomear, tecla, transição de entrada DELA, apagar). Arrastar = ordem (`/scene-move`).
  SAÍRAM: a engrenagem de cada cena (virou o menu), o "próx" de cada linha (o clique faz), o SEGURAR (o clique faz), o ☀ e o + só-ícone
  do cabeçalho ("+ cena nova" e "cor da cena" com texto), "R1…R8" (o número da posição já é o REC ARM; com o MIDI Mix o número fica
  azul); em 12-05 as fichas de banco, "todas as cenas" e "tirar do banco". Teclado e MIDI iguais (letra segurada, 1–9, Espaço = GO,
  REC ARM, BANK = página, SEND ALL).
- **PRÉ** (2026-12-21): P, o botão PRÉ ou o MUTE 8 do MIDI Mix = o painel mostra e EDITA a PRÓXIMA; o telão segue. Violeta = PRÉ (moldura, faixa,
  monitor com a miniatura do NO AR). O MIDI só mexe nela (e GO, BANK, learn, BLACKOUT). O GO leva editada e o PRÉ desliga. → histórico 12-21.
- **MIDI LEARN em dois jeitos** (2026-12-21): SESSÃO (Shift+M, SOLO do MIDI Mix ou "aprender"; vários seguidos, até sair) e UM TIRO (M com o mouse no
  controle, ou direito › aprender MIDI; atribuiu, saiu). Todo alvo mostra a tecla que já tem. → histórico 12-21.
- MIDI (2026-12-02): o perfil do dash já nasce com a permissão de MIDI (`_no_translate` → `midi_sysex`; sem ela o Brave/Chrome recusa
  calado). Learn = BARRA fixa no topo (`midiBar`: o passo + o alvo + a última mensagem que chegou); no canvas o alvo pulsa e o
  mapeado mostra o CC. LEDs: botão mapeado acende (nota de volta; chave = estado, cena = a no ar). 1º Esc no learn só sai dele (sem anel).
  Learn só aceita o TIPO certo (ação = botão; valor = knob/fader; encoder = os dois, botão = +1).
- ORDEM DAS CENAS (2026-12-02; os bancos de 12-02 saíram em 12-05): ARRASTAR a cena na lista (o ↑ ↓ saiu): vira arrasto só depois
  de 8 px, passar da metade da vizinha já troca, o clique de depois é engolido (nunca põe no ar), Esc cancela; grava a ordem do
  `SCENES` (`/scene-move`). `tuning.py` velho com `SHOW_SETS`: as cenas ficam na ordem dos bancos e `SHOW_SETS` vira `[]` (`_migrate_banks`).
  MIDI em 2 camadas (localStorage): global (inclui os botões EXTRAS de cena, pelo nome) · POR CENA (knobs dos módulos); cena > global.
  Os mapas que eram POR BANCO viraram globais uma vez (`midiSemBancos`, sem tirar um global); `set:prev|next` virou `page:prev|next`.
  **MIDI Mix: BANK ◀ ▶ = escolhe a PRÓXIMA (`cue:prev|next`; cair na NO AR = sem PRÓXIMA; 2026-12-06, migra uma vez `bankCena`); SEND ALL leva.** A página
  dos REC ARM ficou em `page:prev|next` (learn) e no ‹ › da lista. SOLO = liga/desliga o learn, se estiver livre (12-21); MUTE 8 = PRÉ, fixo (12-21).
  SEND ALL do MIDI Mix = a RAJADA de CCs vira o botão virtual `sendall/0/0` (= GO, automático uma vez).
  **REC ARM LIVRE (2026-12-05, pedido: "quero usar como um pulse"): o que segue agora é OPÇÃO, desligada por padrão
  (Controle › "REC ARM 1–8 = as cenas 1–8", LS `v6recCenas`, `recOn()`); desligada = os REC ARM aceitam learn.**
  REC ARM 1–8 (notas 3, 6 … 24) = as cenas 1–8 da página POR POSIÇÃO (camada automática `recAuto`, ids `rec:N`; sem learn, o learn recusa
  essas notas; mapa velho nelas sai uma vez). Apertar = PRÓXIMA (de novo = desmarca; a que está no ar só avisa); GO / SEND ALL leva.
  LED (uma cor): apagado = vazio · aceso = tem cena · pisca LENTO (1 Hz) = NO AR · pisca RÁPIDO (~3 Hz) = PRÓXIMA. Mais de 8 = páginas
  de 8 que seguem a cena no ar; o ‹ › na faixa da página troca a página. Na lista, o NÚMERO azul = o REC ARM da cena (fase 2).
  **GO NÃO AVANÇA mais (2026-12-06, pedido: "que não tenha próxima cena até usar o bank"): depois do GO fica SEM PRÓXIMA (`take_cue`).** GO DUPLO: 2 GO em < 0,5 s (`GO_GUARD_S`) = o 2º não conta (como no QLab).
  DESENHO DO MIDI MIX (Equipamento › MIDI, clicável, só com o MIDI Mix ligado): o aparelho com o alvo de cada controle no mapa de agora
  (REC ARM = o nome da cena), os LEDs iguais aos do aparelho e o controle mexido piscando. CCs = o padrão de fábrica.
  Fiel ao aparelho (2026-12-03, foto): 9 colunas — knobs ×3 com SEND ALL / BANK LEFT / BANK RIGHT à direita, MUTE + SOLO, REC ARM,
  1–8 + MASTER, faders; rótulos impressos; cores da mesa (MUTE laranja, REC ARM vermelho, BANK laranja, SEND ALL/SOLO brancos).
  PEÇA FÍSICA (`hwOf`/`hwName`/`hwImg`): toda mensagem do MIDI Mix vira o nome da peça ("fader 1", "knob 5 do meio", "REC ARM 3") e um
  SELO = número da coluna + a peça desenhada na cor da mesa (knob: 3 bolinhas com a da fileira acesa). Nas listas, na barra do learn,
  no learn do canvas e DE LONGE (< 42%): embaixo da plaqueta de cada módulo os selos do que está ligado nele nesta cena + anel azul
  no controle (`farMidi`). LEDs CONFIGURÁVEIS (Controle › "LEDs do controlador", LS `v6recLed`; 2026-12-05 valem pra TODO botão
  mapeado): cena no ar / PRÓXIMA / na lista, chave ligada / desligada, botão de ação = pisca lento, pisca rápido, aceso ou apagado
  (padrão: lento / rápido / aceso / aceso / apagado / aceso); velocidades em ms (lento 1000, rápido 320; a lista de cenas pisca igual);
  piscar ao apertar (liga/desliga).
  DIGITAL = FÍSICO (2026-12-03): no desenho, ponteiro/tampa = a POSIÇÃO do aparelho (último valor que chegou, LS `v6midiPhys`;
  apagadinho = ainda não lido; SEND ALL lê todos); ponto azul = o VALOR DO APP no alvo; longe (soft takeover esperando) = anel
  laranja + "↻ pegar" / "↑ pegar" e o lado pra passar (`mixPhys`).
- Envelope: INVERTER de cima vira todas as ligações; a teclinha ↗/↘ de CADA linha inverte só aquela (`ctlInvert(id, i)`).
- Desfazer guardado POR CENA + refazer (Ctrl+Shift+Z / Ctrl+Y). Cena por letra = SEGURAR a letra (tocar só avisa).

**Movimento:** o que mexe no knob é um ALTERADOR (o corpo no canvas, pilha `~ctl`) e o que ele faz é o MOVIMENTO (`mod[knob]`). BOTÃO
(2026-12-20, um módulo só): alterador da família Mão com botão grande + tecla SEGURAR (sobe, assenta, fica no nível, cai ao soltar) |
DISPARAR (a forma inteira) + knobs quanto / sobe / assenta / nível / cai (10 ms–4 s), tudo em `btn` com a marca `adsr`; aperto direto pelo
`/btn` (sem grade), MIDI solta na nota off, B segurado com ele escolhido; sem gatilho de evento. O botão gate (sem forma) e o ADSR no fio
de antes seguem valendo.
Eventos (relógio e som, `~ev`) viram cabo verde até um LIGA, seletor, ▶▶ de fonte, alterador ou knob. MÃO (`~mao`) = M1–M4 + pads.

**Equipamento** (2026-12-17; gaveta ≤ 640 px, o canvas fica à vista): LISTA à esquerda, cada parte do lugar com uma luz e uma frase (`EQ_LUZ`):
Telão (Saída + Telão: cartões de monitor, conferido, cor, um padrão de teste; painéis, proteção, fps e webcam virtual dobrados) · Som (5 colunas;
as 8 faixas uma por vez e o kick dobrados) · Câmera (pelo nome) · MIDI (desenho clicável) · Luzes; e o resto: Arquivos (peças por família) · Teclas.
No pé, o LUGAR. Linha dobrada diz o valor de agora. Detalhe e reverter: a entrada de 12-17 do histórico.

**Estado atômico** (revisão de design, fase 3, 2026-12-05; **decidido pelo padrão — reverter se pedido**; mapa em
`design/revisao-design/ARQUITETURA.md`): o `tuning.py` só é gravado pelo `_tx` (troca só o valor, confere antes, recusa o que não
relê igual); invariantes da mesa conferidas depois de cada mudança nos testes; o dash manda tudo pela camada de comandos (`post`),
com revisão; DUAS ABAS (ou a aba e o pad do MIDI) mexendo na mesma lista = o servidor MESCLA (cada uma fica com a sua; o mesmo campo
= o pedido mais novo); um gesto da cena ANTERIOR não vaza pra nova (409 + aviso "a mesa mudou em outro lugar"); contrato dos módulos
`dash_data.MODULES` (porta/controle/menu novo entra lá primeiro).
FASE 5 (stress, 2026-12-05; **decidido pelo padrão — reverter se pedido**): a mesa de um gesto vai num pedido só (`/mesa`: camadas +
pilhas juntas; em dois pedidos o motor, o SSE e as outras abas viam a mesa pela metade); depois de uma MESCLA o cabo que aponta pra nó
que a outra aba apagou SOLTA, a chave do nó (`file`+`dup`) mescla junta e duas abas criando a mesma fonte não colidem; cenas e bancos
gravam numa gravação só e um de cada vez (trava do show); a PRÓXIMA segue o nome ao renomear e sai ao apagar; o temporário de uma
gravação que morreu no meio (`kill -9`) é apagado ao abrir; o hot-reload do servidor (toda entrega com o app aberto) não zera a revisão
nem o histórico da mescla; mexer num controle pelo MIDI, roda ou teclado conta como TOQUE (o SSE não devolve o valor velho no meio); o
laço do dash agenda o próximo quadro antes de tudo (um erro num quadro não congela mais o painel).

**Proteção da saída e "a tela escurece"** (fase 0B, 2026-12-04; **decidido pelo padrão — reverter se pedido**): o ANTI-ESTROBO
SUAVIZA o que pisca (filtro no tempo; o brilho médio fica; força na Proteção) em vez de baixar o MASTER
pra 35% — era isso o "escurece do nada". Flash = luminância LINEAR (a do WCAG), lado escuro < 0,80. Só o TETO DE BRILHO ainda baixa
o master. CAIXA-PRETA (`src/caixa_preta.py`): a saída caiu à metade em 1,5 s e FICOU escura 2 s → a boia acende "a saída escureceu
por: …" com os culpados em ordem; pulso do próprio show (kick, estrobo, dip_black normal) não conta.

**Pele e acabamento:** 10 peles, todas escuras (menu ⋯ › pele); uma luz de cima, sombra em camadas no sprite, LED com halo, cabo
aceso mostra o sinal andando; nada que encha a tela é pintado a cada quadro (medir o fps, não só o ms). Legibilidade antes de tudo.

**Cores:** imagem azul, sinal âmbar, evento verde; no ar verde, escolhido laranja, perigo vermelho.

**Câmera pelo nome (2026-12-15; no painel desde 12-17, Equipamento › Câmera):** `CAM_NAME = {'/dev/video0': 'C922'}` = a fonte que a cena chama de
`webcam:/dev/video0` abre a câmera cujo nome contém "C922", no `/dev/videoN` em que ela estiver, a cada abertura (depois de uma queda
do USB ela volta com outro número e é reencontrada). A identidade da fonte NÃO muda (cena, pilha, `SOURCE_FIT` seguem com
`webcam:/dev/video0`). Só a fonte listada é redirecionada: uma 2ª câmera na mesma cena segue pelo caminho dela. Câmera com nome e
AUSENTE = não abre outra no lugar (fica parada na saúde e tenta de novo com backoff). `CAM_NAME = 'C922'` = atalho pra fonte padrão.

**↻ reabrir (2026-12-15, Equipamento › Telão, embaixo dos monitores):** reabre a janela de saída no monitor escolhido mesmo com o
pedido IGUAL ao de antes — o HDMI caiu e voltou e a imagem não está lá. Motivo do controle: o native só reabria quando o pedido
MUDAVA, e depois da queda o pedido é o mesmo (antes o jeito era trocar de monitor e voltar). Mexer em monitor/tamanho/tela cheia segue
sem reabrir à toa.

## Histórico (o comentário original do topo do dash5.html, inteiro)

```
  PRISMA v5 — CANVAS DE CAIXAS DE ATOMOS. Servido em /v5 (v4 em /v4, v3 em /v3...). A tela principal (canvas, caixas,
  fios, no SAIDA, biblioteca, inspetor) foi escrita do zero; a infraestrutura provada da v4 veio junto (stream, knob,
  fader, MIDI learn + soft takeover, saude, socorro, cenas/PROXIMA/GO, variacoes, editores de equipamento).
  2026-11-17 (pedido do usuario, vibe VCV/Eurorack): ESCOLHER != ABRIR — clique so' escolhe (mover/apagar); o painel abre com o
    DIREITO parado ou 2 cliques no no' (setSel mantem o painel como estava, openInsp abre). Bolinha verde do no' de atomo = liga/
    desliga. MASCARA = NO' (maskNode: le a mesma entrada, fio na 'másc' = Luma macio). Knob com ativador = ALCANCE (atenuversor:
    base = lo, girar = hi - lo, centro = nada, esquerda = inverte; anel de fora = faixa + valor vivo). Rotulos curtos, sem frase.
    O NOME do no' so' escolhe (trocar = ↻, fonte tambem). 2 cliques contados por tempo + no' (lastTap): o 1o clique redesenha o no'
    e o dblclick do navegador se perdia; Shift+2 cliques no titulo dobra. Gestos com teste em tests/dash_gestos.py.
  2026-11-17 MINI TV (aprovado: design/mini-tv.html, historico/PROMPT_ESTETICA.md, artefato "PRISMA — plano da mini TV + inventário"; substitui
    o "NO' = CARD PLANO" abaixo): no' de ATOMO = mini TV de plastico (.bx.tv, TV_W fixo; mais de 3 knobs alarga), gabinete = a FAMILIA
    (fam-<cat>: decoracao em .skin + halo/eco/VU), tela em cima (.win > .crt > canvas.lv) na proporcao da imagem do no' (= a do PALCO,
    tvAR: o motor entrega cada no' no tamanho do palco; a fonte crua nao chega ao dash), IN/(B)/MASC empilhados na borda esquerda, OUT
    na direita, FADER de opacidade no meio (tvConn, id bar:...:opacity de sempre; com movimento volta a ser knob), knobs numa fileira
    rente ao pe' (nodeKnobs 'row', corpo fisico .kb por CSS girado por --ka; com movimento a TAMPA brilha na cor do controlador) e o
    jack de CV de cada knob (.kj) sai por BAIXO. Altura = tvH (o card recebe ela como height). Liga = esfera de vidro (cor: roda girando).
    Jack FLAT (::before = a porca; ligado = o plugue na cor do cabo); cabo = cableD (sai na direcao do jack e cai com o peso) + sombra e
    brilho como tracos (sem filtro). FONTE/MISTURA/SAIDA = prata (a tela no lugar da miniatura). CONTROLADOR = caixinha do envelope:
    osciloscopio (SCOPE, sinal vivo) + a faixa de/ate de ate' 2 knobs ligados (ctlRange = rangeCtl, a faixa continua MORANDO NO KNOB);
    jack de CV em cima; nasce EMBAIXO do no' com o jack sob o knob (ctlSpot). Clicar no NOME so' escolhe; trocar = ↻ (aparece no mouse).
    TEMA (botao "visual" do canvas): foto-real | cel (body.cel: desenho chapado proprio de cada peca, contorno, 3 tons, recorte frio,
    sombra roxa, reticula; a IMAGEM das telas nunca muda com o tema — 2026-11-17, pedido) + LEVE (body.leve: sem grao, decoracao, sombra grande, animacao; cabo = 1 traco).
    Fica no localStorage v5tema (preferencia desta tela, como zoom/cabos/MIDI; o tuning e' o show). Animacao so' em modulo LIGADO.
    DESEMPENHO: texturas = PNG gerado uma vez (texturas() -> --t-*), nenhum filtro SVG ao vivo por no'; rolar a vista NAO refaz os fios
    (so' reposiciona o inspetor). Medido no teste "desempenho" (tests/dash_gestos.py).
  2026-11-17 (2a rodada, pedidos do usuario no app): JACK VISTO DE CIMA (porca + furo no painel, um pouco pra dentro da borda; ligado ou
    nao e' o MESMO jack) e CABOS COMO NO VCV: o cabo pluga no CENTRO do jack, cai reto com o peso (quadratica + caimento, cableD) e o
    PLUGUE redondo na cor do cabo e' desenhado na camada dos cabos — que agora fica POR CIMA dos nos (SUBSTITUI "cabo por baixo dos nos";
    girando um knob os cabos somem como antes; opacidade no "cabos"). O CLIQUE no cabo fica no #cv-hits, POR BAIXO dos nos (um cabo
    passando por cima de um knob nao rouba o clique dele). CLIQUE numa SAIDA com cabo = PEGA o ultimo cabo dela (solto noutra saida =
    vem de la'; no vazio = tira; Esc volta); SHIFT + clique = cabo NOVO. Saida do envelope (controlador) no MEIO do topo. CV do knob =
    jack no pe' do painel (TV_FOOT). SIMPLES: sem "opacidade" escrito, valores so' ao mexer/mouse, sem selos de movimento no no' (a
    tampa acesa diz), modo de mistura das entradas so' no painel, sem reflexo/linhas no vidro. PREVIA: o MESMO canvas sobrevive ao
    renderBoxes (liveCv: nada pisca preto no zoom/clique), so' as que estao na vista sao pedidas (8 qps); o native passou a mandar 360 px
    e a previa do no' SAIDA = a imagem DELA sozinha (antes: o palco ate' ela). Fundo da mesa no #cvw (o PROGRAMA "fundo" aparece).
  2026-11-17 (3a rodada): COR DO CABO = aleatoria por cabo (cableColor: paleta sorteada pela assinatura, estavel; cabos do mesmo no'
    diferentes); a tampa do knob acende na cor do cabo que chega nele. Cabo VCV = contorno escuro da propria cor (.ws) + nucleo; plugue
    = aro escuro + corpo na cor + furo. Mexendo em knob/botao os cabos ficam a 20% (nao somem). Envelope: jack no CANTO SUPERIOR
    DIREITO, compacto (o osciloscopio ocupa a sobra), arrasta por qualquer parte. Mascara ligada por cabo nao aparece escrita no card.
    No' de atomo mais compacto. MIXER (substitui a "mistura" nova): no' kind 'mix' com `jacks` (versoes 2/4/8 no menu/roda), uma linha
    por jack (jack + fader de opacidade + olho), a entrada fica NO JACK (camada.slot; o servidor guarda slot/jacks), jack de CIMA = NA
    FRENTE (a lista vai de tras pra frente: slot alto primeiro), mistura normal (a de tras so' aparece abaixando a da frente). A SAIDA
    tem UMA entrada (o cabo novo troca); saida antiga com varias entradas vira um MIXER na frente dela (outOneInput, no graphFix).
    Mistura antiga sem `jacks` continua como era (camadas + "+ entrada").
  2026-11-17 (4a rodada): cabos ESMAECEM suave (mexendo em knob: 45% em .3 s; hover de no': troca as classes NO LUGAR com transicao, sem
    refazer os fios). MIXER mais comprido (linha de 52 px, MIX_ROW_H; tela igual) com a SAIDA no canto de BAIXO a' direita (MIX_FOOT).
    ENTER no MONTAR = a lista de modulos (a roda) onde o mouse esta' (como o VCV; digitar procura); no TOCAR continua liga/desliga.
    Proximo: historico/PROMPT_VCV_LAYOUT.md (distribuicao inspirada no VCV + modulos "filho").
  2026-11-17 RODADA VCV (historico/PROMPT_VCV_LAYOUT.md; design book "PRISMA — design book: distribuição e filhos" = design/vcv-layout.html, db
    `escolhas`; a rodada 2 do book ficou sem marcas -> usadas as opcoes padrao dele). SUBSTITUI a distribuicao da MINI TV acima (a pele
    nao muda). C COMPACTA (tvGeo): LINHA 1 = liga + FADER de opacidade EM CIMA da tela (.r1); a TELA entre o TRILHO de jacks a' esquerda
    (in, b, másc, rotulo embaixo; TV_RAILX/TV_RAIL0/TV_RAILD) e a ABA escura da saida a' direita (.otab, OUT no pe' dela); o NOME logo
    abaixo da tela (.bh, 16 px, numero a' direita; arrastar continua por ele); os knobs (rotulo 11 px minusculo, nunca cortado; CV
    embaixo de cada um). Sem parafuso. Fonte/mistura/mixer/saida: tela em cima (sem a linha 1), aba a' direita, nome embaixo. VU do
    gerador = na linha 1. TV_W = 252 (COL_W 324).
    MODULOS FILHO (filKids/filSpec/filEl): toda ESCOLHA e toda CHAVE sem movimento sai do card; 2 opcoes = duas TECLAS, 3+ = SELETOR com
    a lista acesa (knob aponta, clique avanca, Shift volta, clique no nome escolhe), chave = uma TECLA. O FILHO e' a ENTRADA e o PAI a
    SAIDA: cabo PRESO (curto, grosso, na cor da familia, plugue com anel de trava; sem alvo de clique) da aba OUT do filho ate' o jack da
    OPCAO no trilho do pai (.port.opj, rotulo em cima, na linha dos CVs). Motor igual: o valor e' o fx do atomo, mesmo id de controle
    (bar:<no>:<id>:<knob>, o MIDI segue). O filho mora DENTRO do elemento do pai (left/top relativos): arrastar o pai/a selecao leva
    junto; arrastar o filho grava s.filhos[knob] = [dx, dy] (servidor: _norm_overlays). Sem lugar = a' esquerda, o OUT na altura do jack.
    A PEGADA do no' (rectOfNode: sem sobrepor, arrumar em colunas que abrem espaco pros filhos, ctlSpot, caber tudo) inclui os filhos.
    ZOOM 2%..200% (CVZ_LIM), SUAVE (zoomFrame em rAF: so' --cvz, tamanho do mundo e rolagem; nada refeito) e centrado no cursor. NIVEIS
    (zlOf): perto >= 130% | normal | longe <= 70% | BLOCO < 28% (no' = bloco liso na cor da familia --blk, nome que encolhe ate' caber
    e some se nem a 8 px couber, a tela PARADA no ultimo quadro) | PONTO < 9% (so' a cor). De longe: pecas display:none, cabos finos
    (2 px na tela via --cvzi = 1/zoom), sem plugue; o cabo vai pra borda do bloco (portXY/cvEnd sem o jack); nenhuma previa pedida.
    CABER TUDO = H (a tecla de cena no H vem antes) ou o botao ⤢: enquadra o patch; de novo = volta pro zoom e o lugar de antes.
  2026-11-18 RODADA 3 (pedidos do usuario sobre a rodada VCV; SUBSTITUI o que contradiz acima):
    FILHO NA CORRENTE: o filho e' a ENTRADA de verdade — a corrente (fio A do pai) chega no IN do filho mais longe (filKids head; o
    IN dele E' o inPort 'a' do pai, dentro do .fil: inPortEl/cableTarget acham), passa filho a filho e chega no IN do pai. Saiu o jack
    da opcao (.port.opj) e o cabo preso: no lugar, a LIGACAO FIXA = trilha rigida (reta, cotovelo reto, sulco no meio, terminais
    QUADRADOS; .lkb/.lkc/.lkg) sem area de clique; as pontas (OUT do filho, IN do filho seguinte, IN do pai .lk) engolem o clique (antes
    pegar a "ponta" arrastava o pai ou o filho). Lugar padrao: em linha, a' esquerda, na altura do IN do pai (TV_RAIL0).
    ZOOM SEM RELAYOUT: a animacao so' mexe no transform do #cv-in (zTf/zoomVis; o zoom do CSS refazia o layout inteiro, ~80 ms por
    quadro, e o dash todo — envelopes, knobs vivos — parava junto). O zoom de verdade entra UMA vez no fim, sem pulo. Arrastando
    algo, o zoom anda do jeito antigo.
    ARRASTO LEVE: drawBoxWires guarda cada cabo em WLIVE (pontas + geometria + elementos); arrastar no'/controlador/filho so' refaz os
    cabos de quem anda (wiresFollow), um passo por quadro (rafMove); wireNear amostra os fios uma vez (wnCache). O cursor de arrasto
    nao usa mais 'body.dragging *' (refazia o estilo da pagina inteira ao pegar, ~60 ms).
    LEITURA: todo texto do gabinete numa ETIQUETA lisa na cor clara do painel (--lbl = --pl1; cel = branco): nome, rotulos e valores
    dos knobs, rotulos dos jacks, entradas do mixer. Fileira dos knobs 82 px (TV_KROW) e pe' 38 (TV_FOOT): o valor nunca embaixo do
    jack de CV. MIXER: jack dentro do gabinete, o NOME da entrada (vazia = "livre") na etiqueta, sem numero (pedido), linhas lisas. NOMES sem o numero do no' no
    canvas (mixShow/visName: "MIXER", nao "mixer 16"; a saida fica com o dela = a tela); o numero continua no canto, avisos e MIDI.
  2026-11-18 RODADA 4 (SUBSTITUI o trilho ao lado da tela): atomo/fonte = TELA NA LARGURA TODA (tvGeo low); os jacks de imagem descem pra
    linha dos knobs (tvJacks): IN/B/MÁSC numa coluna a' ESQUERDA dos knobs, de baixo pra cima (o de baixo na linha dos CVs, o IN na altura
    do knob; RAILD 48), rotulo EM CIMA de cada jack; OUT a' DIREITA na altura do knob, no pe' da aba escura; fonte: másc ... OUT na
    ultima linha. Jacks a' 31 px das bordas (RAILX/OUTX, pe' TV_FOOT 50; mixer/saida: jack a 18 px). Knob SEM porcentagem (o valor so'
    girando, plaqueta solta). ETIQUETAS REALISTAS: plaqueta em relevo (chanfro, sombra curta) e letra gravada (--lbt). ARRASTAR POR
    QUALQUER PARTE (nodeGrab; so' os controles de NODRAG fazem a coisa deles; a tela inclusive). ARRUMAR POR SETOR (tidyPlace): uma
    faixa por RAIZ (fonte/gerador, na ordem de cima pra baixo), cada no' na media dos setores de onde vem (as duas = entre), colunas
    centradas na faixa (a fonte no meio do setor), saidas na ultima coluna.
  Pesquisa e desenhos: Claude Doc "PRISMA v5 — canvas de camadas de átomos". Decisoes aprovadas (2026-10-24):
  - QUATRO PALAVRAS: fonte, CAIXA, ATOMO, SAIDA (a mascara e' parte da caixa). CAIXA = uma fileira do OVERLAYS
    (o Rack do Ableton / um COMP do TouchDesigner): uma entrada (fonte ou o FIM de outra caixa, file '@<id da caixa>')
    -> atomos em pilha vertical (a cadeia) -> mascara -> uma saida, que pode alimentar varias caixas (ramo).
  - CABOS COMO NO VCV RACK (2026-11-01, historico/PROMPT_CABOS.md, aprovado; substitui "fios so' entre caixas", "so' a ponta no ar",
    "SAIDA = um no' fixo" e a lista "entrada B" do inspetor). Pesquisa: manual do VCV ("drag from port to port", "move or
    delete an existing cable by dragging one of its plugs", tensao/opacidade globais no menu View), Advanced Output do
    Resolume (slice com entrada = uma camada), Group/Return do Ableton (summing container com efeitos), clone do
    TouchDesigner e send/receive do Max ("Show others").
    · ENTRADAS com nome na BORDA ESQUERDA do no' (A = a corrente, B = a entrada B do atomo, mascara = Luma, 1..N + "+" nos
      mixers): cada uma aceita UM fio (ligar em cima troca). SAIDA na borda direita: VARIOS fios, puxar sempre cria mais um.
    · CLICAR numa bolinha = o fio GRUDA no cursor (cableStick): o proximo clique numa entrada liga; no VAZIO abre o MENU
      (nodeMenu: atomos com busca, no' vazio, staging, saida, espelho) e o no' nasce ali ja' ligado; Esc cancela. Arrastar
      faz o mesmo. Puxar uma ENTRADA ligada pega a PONTA: outra entrada = mover; vazio/fora = apagar. Entrada vazia = fio ao
      contrario, ate' uma saida. Clique no fio + Delete (ou o x perto da entrada) tira.
    · Nada sai do ar sozinho: um no' alimenta ao mesmo tempo outros nos, stagings e saidas. Juntar imagens = STAGING.
      LACO (A -> B -> A) aceito: o fio que fecha le o QUADRO ANTERIOR (tracejado), como o LocalIn/LocalOut.
    · CABO: cor = a do no' de onde sai (a marca do espelho usa a mesma); POR BAIXO dos nos (no VCV e' por cima: aqui, de
      proposito, nada cobre um knob); a curva sai pra fora do proprio no' (bolinha na borda); girando um knob os fios somem;
      mouse num no' acende os fios dele e apaga os outros; mouse no fio acende ele e as 2 pontas. TENSAO (quanto cai: 0 = reta)
      e OPACIDADE = globais no topo do canvas, por modo (LS v5cable), como o zoom.
  - STAGING = no' mixer (kind 'mix'): N entradas = camadas (opacidade, modo, liga/desliga, ordem pela alca; em cima = na
    frente; movimento e entra/sai por evento no inspetor) + atomos DEPOIS da mistura; o vazio e' transparente (entra como
    UMA camada noutro mixer). SAIDA (kind 'out') = o mesmo mixer sem saida, com lugar no palco: Saida -> "Saidas no palco"
    (retangulos sobre as telas, com o palco ao vivo ao fundo; 2 cliques = entrar e posicionar cada entrada dentro dela).
    Cena antiga: o que estava no ar vira entrada da "saida 1" (migrateGraph = dash_data.migrate_graph).
  - ESPELHO de um atomo: o MESMO atomo (knobs e movimentos do original) agindo em outro lugar (corrente, staging, saida):
    chip com o icone + a marca de cor do original, sem knob nem texto; nome no title; clique leva ao original. Cria: menu do
    vazio ("espelho ·"), botao no inspetor, Alt+Shift+arrastar o atomo. ALT+ARRASTAR (2026-11-16) = COPIA SOLTA (sem fio nenhum); soltar um no' (ou copia) NUM FIO = entra no meio dele. Original tirado = o 1o espelho vira o original.
  - NÓ = ÁTOMO (2026-10-28, aprovado): cada atomo e' um NO' do canvas (estilo TouchDesigner): no' de FONTE (sem atomo) ->
    no' de EFEITO (1 atomo, le o anterior '@id') -> ... -> SAIDA. Todos os knobs do atomo ficam SEMPRE abertos no no'.
    normalizeNodes() mantem a forma: caixa com varios atomos (cena antiga, colar, inserir) vira corrente; a PONTA herda a
    camada no ar (AIR_PROPS) e a mascara; quem lia o fim le a ponta. healRemove(): tirar um no' fecha a corrente e a mae vai
    pro ar se ele era a ponta; no' de efeito sem atomo e sem mascara some (dropEmptyNode). topoOrder(): no' depois de quem
    ele le (render sem atraso). Inserir/mover/recortar atomo = as mesmas operacoes de antes + normalizar. Clique no
    cabecalho = o atomo (inspetor: atomo + "o no'"). Knobs do no' = REDONDOS no card (nodeKnobs, 2026-11-01): principal primeiro
    e maior, azul = tem movimento, escolha/chave numa linha embaixo; ids 'bar:' de sempre (MIDI aprendido continua).
  - CINCO TIPOS DE CONTROLE, um visual cada (2026-10-28): KNOB = valor continuo (knob/barra); CHAVE = liga/desliga (.sw:
    switchCtl/swEl — knob que o shader so' le como step(0.5), on_*, preencher, auto-nivel, rebate, som do video, tom);
    ESCOLHA = um entre N (choiceCtl: ate' 4 chips, mais = lista; knob que o shader le como floor(x * N), nomes em
    "// opcoes:"); CONJUNTO = varios entre N (chips .on: fontes de um movimento, faixas); ACAO = botao. Chave/escolha
    continuam 0..1 no fx (o motor nao muda) e aceitam movimento (o ♪ volta o knob).
  - (2026-10-28, SUBSTITUIDO em 2026-11-01 pelos CABOS VCV) "tudo acumulativo, so' a ponta no ar": fio do FIM tirava a
    caixa da SAIDA. Ficou: a bolinha de saida do ATOMO do meio (port.aout) numa caixa antiga com varios atomos; a mascara de
    outra caixa = atomo Luma com ins ['@id'] (agora pela bolinha "mascara").
  - CAIXAS LIVRES, ima na grade (12 px) e botao ARRUMAR (coluna = quantas caixas antes, esquerda -> SAIDA). Mover nunca
    religa nada (a "ligacao fixa" da v4). Sem lugar guardado (cena da v4) = arrumada sozinha.
  - (2026-10-24 -> 2026-11-01) a SAIDA fixa na direita virou no' do canvas (STAGING/SAIDA, acima); varias JANELAS = BACKLOG.
  - MASCARA = atomos (// cat: mascara: Assunto U2-Net, Brilho, Cor) numa faixa no pe' da caixa (Matte TOP / entrada de
    mascara do Nuke e do Fusion): o resultado da caixa so' aparece dentro; fora passa a ENTRADA da caixa, ou fica
    transparente com RECORTAR (as caixas de tras aparecem). Varias = 'e' (todas) ou 'ou' (qualquer). Sumiu o chip
    tudo/assunto/fundo de cada efeito (region da v4 ainda roda; o inspetor oferece passar pra mascara da caixa).
  - MINIMALISMO: na caixa cada atomo mostra o nome + a barra do knob PRINCIPAL; clicar de novo abre no lugar os ate'
    2 detalhes. Inspetor (direita) = principal grande + detalhes + B + modular + estrela; o raro (modo, le a crua,
    so' na batida) fica em "mais".
  - SEM ABAS SHOW/MONTAR: um CADEADO (F1/F2). Travado = palco: o canvas encolhe e trava (so' tocar escolhe e mexer as
    barras), PROGRAMA/PROXIMA/controles publicados grandes, biblioteca some. Equipamento: 8 abas -> 5 (Entrada = audio +
    imagem, Saida = saida + telas, Luzes, Biblioteca, Controle = MIDI + teclas).
  - Da v4 ficam: cabine escura (saude), SOCORRO + BLACKOUT, cor = estado (verde no ar, laranja escolhido, azul MIDI/
    modulado, roxo mascara, vermelho perigo), icones SVG, previa fora do ar ao arrastar, variacoes, moduladores como peca
    (LFO/som/imagem/macro soltos num atomo ou knob), modificador paralelo (atomo solto EM CIMA de outro), publicar.
    Sairam: fileiras + zonas por fileira, fim de fileira por fileira, grupos (a caixa ja' e' o grupo), regiao por efeito.
  - NO' = CARD PLANO (2026-11-02; historico/PROMPT_VISUAL.md). O "modulo de synth" (parafusos, placa clara, rodape, plugue, fonte condensada
    em caixa alta, larguras em HP) foi feito e REVISTO no mesmo dia: pesado, ocupava espaco e lia pior. Dos mockups A/B/C ficou o A:
    o card de antes + so' o que resolve problema. ENTRADA = anel vazado, SAIDA = circulo cheio com setinha (a' primeira vista); o nome
    do jack fica POR DENTRO do no' (no vao de 24 px a' esquerda), longe do cabo; jack de mascara = anel roxo no canto de baixo, nome no
    hover. LED "no ar" no lugar do selo NO AR (+ LED de estado e de laco). Knob principal 44 px, os outros 32 (coluna 58 + 3 x 53 px:
    nenhum alvo menor que 53 x 67). Escolha ate' 4 no no' = seletor curto em linha (chseg). Linha fina da cor da cat: no topo do no' de
    atomo (CAT_COLOR, tons apagados). SAIDA achada pela cor verde do cabecalho; staging com cabecalho cinza. Cabos finos, sem plugue.
    No palco: some o nome do jack. Desempenho: cvZoom() = cache do applyLayout e o tamanho da vista vem do ResizeObserver (ler os dois
    no meio do renderBoxes forcava estilo + layout), LED de laco por mapa (readsMemo), autoPlace sai cedo quando todos tem lugar.
  - ENTRADA VAZIA (NO_IN = '@-'): apagar a FONTE de um efeito, ou puxar o fio da entrada A pro vazio, deixa o no' "sem entrada" (jack
    A livre; o motor deixa ele de fora). Antes voltava a ler a fonte do comeco e o efeito virava uma fonte nova.
  POR QUE CADA ELEMENTO EXISTE: (P) palco, (S) seguranca, (C) montagem. Topo: TOCAR|MONTAR (S: era o cadeado), musica (P/S), avisos (S),
  equipamento (C), EFEITOS/MASTER (P), SOCORRO + BLACKOUT (S). Esquerda: cenas (P), biblioteca (C). Centro: canvas (P: o
  que esta no ar; C: montar) + SAIDA (P: o fader de cada caixa). Direita: PROGRAMA (S), PROXIMA+GO/PREVIA (P/S),
  CONTROLES (P), MACROS (P). Gavetas: socorro (S), equipamento (C).
  TAMANHOS (2026-10-27): divisorias entre as 3 colunas (arrastar; 2 cliques = padrao) e zoom do canvas (- 100% +, Ctrl+roda),
    guardados POR MODO neste navegador (localStorage v5layout). ARRASTO: todo arrasto do canvas passa por follow() (solta com
    pointercancel/perder foco/Esc) + swallowClick() (so' o clique daquele tique); perto da beira o canvas rola e as zonas
    de soltura sao medidas de novo (placeZones).
  MOVIMENTO (2026-10-27, Claude Doc "PRISMA — sync com a música"; aprovado): 3 tipos (IMAGEM, SINAL 0..1, EVENTO) e 7 regras
    (tudo vira sinal; sinal so' entra pelo KNOB, knob nao mexe knob; knob = FAIXA lo->hi, lo>hi inverte = ducking; movimento =
    fonte -> modo -> forma; evento so' dispara; acao discreta cai na GRADE; mesmo id = o mesmo movimento). Modos loop (LFO) |
    disparo (envelope num evento, com condicao A:B/%/a cada N) | segue (seguidor com ataque/soltura). O movimento MORA NO KNOB
    (nao e' no com fio): o botao do knob abre os PRESETS (1 toque: pulsa, respira, anda, passos, acaso, segue o grave, estoura
    no drop, abaixa no kick; o // mod: do atomo sugere e aparece primeiro); "abrir..." mostra modo/forma/evento/fontes/quantidade.
    (2026-11-04, SUBSTITUI "nao e' no' com fio": pedido "a cor e' mexida por um atomo de cor e a alteracao de valores por OUTRO
    no' que controla ele") todo movimento tem CORPO: um CONTROLADOR no canvas (pilha CTL_KEY '~ctl', id = o do movimento; o
    knob guarda receita + a faixa dele, o motor nao muda) com saida em losango e cabo tracejado ate' a altura do knob. Puxar o
    losango ate' um knob liga; clicar no cabo + Delete solta; tirar o controlador devolve os knobs. Controlador solto = arrastar
    um da biblioteca ("Controladores") pro vazio. Preset tocado num knob cria o controlador dele (syncCtls).
    RECEITAS (2026-11-04): os Classicos sairam da biblioteca (rodam nas cenas antigas) e voltaram como corrente de atomos +
    controladores (shaders/receitas/*.json, /receitas). Ferramenta (padrao de teste) fica em "Ferramentas".
    Painel MOVIMENTOS (era Macros): M1-M4 + cada movimento da cena com o sinal VIVO do motor (SSE mv); passar o mouse acende o que
    ele mexe; arrastar ate' um knob = segue o mesmo. Opacidade (atomo e caixa na SAIDA) aceita movimento. Caixa: entra/sai sozinha
    num evento (acao). GRADE: liga/desliga de atomo/caixa espera batida/compasso/frase (/grid; tracejado piscando = esperando;
    Shift = na hora). Bloco da musica: tracos da FRASE + SECAO; clique = TAP, x2, /2, "1", empurrar, 1 da frase, forcar secao.
    ZOOM SEMANTICO (+ / -, Ctrl+roda; tambem no meio de um arrasto: zonas e caixa remedidas): longe = so' estrutura, perto = o
    movimento de cada knob escrito e vivo. SOCORRO: congelar movimentos.
  TECLADO: 1-9 caixa (segurar = liga/desliga na SAIDA), setas, Enter, Espaco = GO, Delete, '.', Ctrl+Z, letras = cenas,
  + / - zoom, Shift = na hora (com grade), F1 = TOCAR / F2 = MONTAR, Esc fecha.
  RODADA 6 (/v6, 2026-11-18, noturna; diario e PNGs em historico/RODADA6_PROGRESSO.md / design/rodada6): hzLayout = GRADE de colunas centradas
    (OUT no meio da altura) dentro da AREA UTIL (hzUseful: sem invadir o relevo; grade de 4 px; texto >= 10 px em plaqueta). Fader de
    opacidade COMPRIDO colado na tela, jack do alterador embaixo (mixer/saida: jack na ponta do fader da linha). KNOB-JACK (variante A):
    a tampa e' a porca do jack — saia gira, centro = cabo (livre: puxa ao contrario ate' um alterador); ligado so' mostra. A FAIXA
    de/ate' muda NO ALTERADOR (pontas, meio = as duas, roda, 2 cliques = padrao; o knob e o painel dele so' mostram). Roda = familias
    dos gabinetes com o material (G6.swatch). SELETORES: chave = tecla (S3); 2-4 = fader de entalhes (S2); 5+ = rotativo (S1); a
    escolha ligada continua seletor (acende a opcao viva).
  2026-11-26 (pedido: "arrastar os cabos no note e' muito ruim"; plano no Claude Doc "PRISMA — plano geral: gestos, estetica e
    fluidez"): CABO = CLIQUE PEGA, CLIQUE SOLTA em TODO cabo (imagem e controle). Clique sem arrastar (ate' CLICK_PX = 8 px: o clique
    do touchpad anda) = o cabo fica NA MAO; o proximo clique esquerdo decide (knob = liga; Shift = junta mais um knob; vazio = solta
    os juntados / tira a ponta pega), o DIREITO ou Esc cancela, o do MEIO anda a vista, a roda so' faz zoom (nada gira no caminho) e a
    ponta fica sob o ponteiro quando a vista anda. Clique no centro do knob ligado = PEGA a ponta (antes: escolhia o cabo; escolher =
    clicar no proprio cabo). Arrastar continua valendo igual. Teste t6_cabo_clique_clique.
  FASE 0 do plano (2026-11-26, "faca a fase 0 inteira"): FIO RECEBE MODULO — modulo de atomo SOLTO (A vazia, ninguem lendo) arrastado
    sobre um fio de imagem acende o fio; soltar = entra no meio (nodeOnWire) e quem estava em cima abre espaco DESLIZANDO (declutter +
    SLIDE, 220 ms). Modulo LIGADO so' anda. SACUDIR (4 viradas >= 24 px em 0,7 s) = sai da corrente (spliceOut; a A dele fica vazia) e
    pode entrar noutro fio no mesmo arrasto. RODA: girar knob/fader/seletor/faixa SO' COM ALT (quase-modo); sem Alt a roda mexe na vista:
    touchpad (1o evento do gesto com deltaX ou passo < 40) = ROLA, pinca (wheel + ctrlKey) = zoom, roda do mouse = zoom. MOSTRAR EM VEZ
    DE AVISAR: mexer num controle ligado pisca o ALTERADOR dono dele (pointAt; texto so' se ele estiver fora da vista).
    Testes t6_fio_recebe_modulo, t6_sacudir_solta, t6_touchpad_rola.
  ACABAMENTO (2026-11-26, pedido: "cabos expandir pra direita nao tem sentido, manter os botoes parados" + "embelezar tudo, muito mais
    bonito, agradavel e impressionante sem perder simplicidade"; fotos antes/depois em design/acabamento/). Pesquisa: Comeau "designing
    shadows" (uma luz so', sombra em camadas na cor do fundo), Linear "a calmer interface" (a moldura recua, menos borda, cinza menos
    azul), Blender HIG (editor de nos que rola nos 2 eixos = grade de PONTOS), VCV "light bloom" e o modulo Clarity (cabo aceso mostra a
    direcao). REGRAS: (1) UMA LUZ, de cima: sombra cai pra baixo, brilho so' na borda de cima (softShadow/bevelEdge nos sprites, knob,
    plugue, cabo); (2) PROFUNDIDADE MACIA: 3 camadas de sombra (SHADOW_PAD = a margem do sprite); arrastando, o modulo SAI DA MESA
    (liftShadow); (3) A MOLDURA RECUA: barra/cabecalho de menos contraste, HUD discreto (sem "v6 · jogo"), TAMPA = acrilico fume com a
    faixa de aviso so' no pe' (o texto aparece com o mouse); (4) A MESA: luz no meio + vinheta (#cvw) + grade de pontos presa ao mundo
    (drawDots = a camada CSS #gdots, que so' DESLIZA: pintar no canvas a cada quadro custou 60 -> 44 fps; o PROGRAMA de fundo cobre); (5) LUZ QUE BRILHA: LED com halo (led(): liga, no ar, eventos acendem e apagam em 260 ms),
    anel de escolhido com brilho (selRing), knob com o TRILHO do curso e o arco com borda escura (le' no painel claro), cabo aceso
    (mouse no no'/cabo, escolhido) com o SINAL ANDANDO da saida pro destino; (6) NADA ANDA SOZINHO: CABOS abre por cima (cablePop),
    zoom/cenas/desfazer com largura fixa. Leve = sem sombra macia, halo, brilho nem sinal andando. Nada muda a IMAGEM das previas.
  PODA + PEDIDOS (2026-11-26, tarde; SUBSTITUI o que contradiz acima, inclusive "SEM ABAS SHOW/MONTAR: um CADEADO" e o TOCAR|MONTAR do topo):
    UM MODO SO' ("toca nessa tela mesmo, tipo um VCV"): sairam o TOCAR|MONTAR, F1/F2, o layout de palco e os controles PUBLICADOS (a estrela;
    o `pub` antigo fica nas cenas, sem uso); `mode` = 'montar' so' como chave das preferencias por modo. MISTURA saiu da barra (o mixer vem
    da roda, "Mistura e saida"); CABOS = um icone no grupo do zoom; SOCORRO = so' a boia, sem tampa (acende amarelo/vermelho com problema;
    "abrir a v3" saiu). TROCAR A FONTE NO CANVAS: o "+" no fim da bandeja abre ali a lista de fontes (srcPick; escolher = toca e entra na
    bandeja). COR QUE NAO MUDA: a cor do cabo vem da identidade com o ID da fileira (cableKey), a mao leva a cor do proprio cabo e o cabo
    religado fica com ela (CABLE_PIN). INVERTER no alterador (tecla com o desenho do envelope, no fim da linha do "o que segue"): de > ate'
    em todas as ligacoes (ctlInvert; o motor ja' le invertido), a ligacao nova de um invertido nasce invertida, o osciloscopio desenha
    descendo. Evento sem modulo de origem (secao, pad) = o nome numa plaqueta FORA do modulo (evName), nao mais por cima do osciloscopio.
    Testes t6_cabo_cor_fixa, t6_inverter_alterador, t6_trocar_fonte, t6_modo_unico, t6_botoes_parados.
  REVISAO DA PELE (2026-11-26, "revisao completa da estetica"; fotos de TODAS as superficies antes/depois em design/revisao/, tiradas por
    tests/estetica.py): havia DUAS linguagens — a de hardware (canvas, barra) e a "web escura" (gavetas, popups, listas, selects nativos).
    Agora tudo que FLUTUA (gavetas, cenas, tempo, listas da roda, janela do PROGRAMA) tem o MESMO material do painel do modulo (--pnl:
    metal escuro, borda fina, luz em cima, sombra em camadas), titulo em letra de painel; CAMPO = poco afundado (--well), SELECT sem a seta
    do sistema; TECLA = a da barra (sem caixa alta dentro dos paineis); segmentado = poco com a tecla acesa; a escolhida da lista = filete
    laranja (nao bloco); a RODA escurece o resto da tela; os faders EFEITOS/MASTER com o mesmo corpo; o "." do BLACKOUT numa tampinha;
    "CANVAS" escrito saiu; BIBLIOTECA: renomear/apagar so' com o mouse em cima, cartao de grupos legado some vazio; TECLAS: a tecla numa
    tampinha em coluna propria. SINAL = AMBAR tambem no painel (o editor de movimento era azul, a cor do "modulado" da era do cabo sorteado;
    azul = imagem e MIDI). CONSERTO achado na revisao: o onEqShow ainda usava os nomes das 8 abas velhas — CONTROLE abria vazio (MIDI e
    teclas) e as TELAS da SAIDA nao redesenhavam; ajuda das teclas sem TOCAR/MONTAR e com o Esc segurado. Teste t6_equipamento_abas.
  REPAGINADA (2026-11-27; design book "PRISMA — repaginada" = design/repaginada.html + db de escolhas; SUBSTITUI o que contradiz acima): proposta
    B "CANTOS". A BARRA DO CANVAS (#cv-h) SAIU (+48 px de patch). BARRA DE CIMA = o que se TOCA: musica, TAP, a CENA num poco (◀ volta | cena ▾ |
    ▶ vai = a de antes / a seguinte NA LISTA, da' a volta; "próx" = a PROXIMA, clique desmarca; GO acende com proxima), EQUIPAMENTO, EFEITOS,
    MASTER, a BOIA (os avisos de saude moram NELA: o numero de problemas + a lista no titulo; os chips #ann sairam), BLACKOUT. A VISTA = PILULA
    no canto de BAIXO a' direita (#cv-nav: desfazer N | − % + | caber | ⋯); o ⋯ abre POR CIMA dela: ARRUMAR, CABOS (tensao, opacidade) e o
    PROGRAMA (monitor | fundo | recolher). PROGRAMA = MONITOR preso no canto de baixo, EM CIMA da pilula (v6pvw; arrastar solta; "monitor" volta
    pro canto); ▾ recolhe numa ABA "NO AR" no mesmo canto. HUD de fps mais apagado. O botao "visual" (temaPop) saiu (tema unico).
    CENAS NO MIDI (pedido): Equipamento › Controle tem um botao por alvo (◀, ▶, GO e cada cena) que arma o learn sem fechar a gaveta (midiArm).
    MACROS = o modulo MAO (pergunta aberta respondida): da roda (familia Mao), um por cena (pilha MAO_KEY '~mao'); 4 FADERS M1-M4 (macroV,
    /macros, MIDI 'macro:N') com jack REDONDO ambar e 4 PADS (um toque = pad:N na hora, /grid op ev; MIDI 'pad:N') com jack de EVENTO. Cada
    fader = um controlador de id fixo (MAO_IDS mao-m1..4, sinal {b: ['mN'], nome: 'MN'}) que nao se desenha: o jack e as FAIXAS de/ate' moram na
    MAO (os corpos entram em scene.ctls com c.mao; drawRows). Escolher (clique no corpo) + Delete tira tudo. Sairam da roda "macro M1-4" e
    "envelope: pad N". ENVELOPE E2 (pedido "mais realista estilo jack"): o GATILHO na coluna da esquerda com o nome em plaqueta (evento sem
    modulo de origem — secao — vira o NOME: a plaqueta solta "seção · drop" saiu); as DUAS SAIDAS juntas na placa ESCURA "OUT" (∿ sinal
    redondo, ½ comparador); INVERTER subiu pro canto de cima; CTL6.W 236. JACK DE EVENTO = jack de painel de verdade (evJackPaint: flange
    QUADRADA de metal + bucha com anel verde + furo), em todo lugar (relogio e som, envelope, MAO); plugue do cabo verde com corpo e pino
    (evPlug). Testes t6_botoes_parados (refeito), t6_programa_monitor, t6_cena_vai_volta, t6_saude_na_boia, t6_mao, t6_envelope_e2.
  PELES (2026-11-27; book "PRISMA — estéticas" = design/esteticas.html; pedidos: "faça todas podendo mudar", "no vaporwave o risco na tela nao
    pode interferir na leitura e mantenha a identidade dos modulos", "pesquise a fundo... priorizando visibilidade", "faça TUDO ESCURO"). Menu ⋯ ›
    pele (lembrada: v6skin). 10 peles, TODAS ESCURAS: Hoje (o de sempre, intocado), Nanquim, Grafite sobrio, Braun preto, Brinquedo noturno,
    Aero noturno, Vaporwave (cromo escuro), Brutalista escuro, Neon, Terminal. Uma pele = TOKENS (SKINS): o canvas pinta o gabinete (skinBody),
    plaqueta, rotulo, knob, jack, jack de evento, tela e cabo por eles; o HTML le' --k-* (barra, pilula, menu, monitor, mesa); trocar limpa os
    sprites (G6.reskin). PESQUISA (NN/g glassmorphism e neobrutalism, APCA/Myndex, foruns de plugin de audio KVR/FabFilter, kits de UI vaporwave,
    Rams/Braun, OP-1): (1) TEXTO SEMPRE EM SUPERFICIE SOLIDA — plaqueta ou veu, nunca direto no fundo decorado; (2) contraste por LUMINANCIA, nao
    so' por matiz: ponteiro claro em corpo escuro (o mais lido "de relance"), texto >= 4,5:1 e peca >= 3:1 (skinContrast; o teste cobra);
    (3) BRILHO so' em acento (LED, cabo, contorno) — nunca no texto; o halo do cabo e' um traco largo e fraco, sem desfoque (custo);
    (4) VIDRO com base opaca e reflexo so' em cima; (5) brutalista = borda 2-3 px + sombra dura sem desfoque; (6) Braun: acromatico, a cor
    so' na FUNCAO (GO/BLACKOUT laranja); (7) a cor da tampa liga o controle ao lugar (bolso/OP-1). FUNDO DECORADO = camada CSS PARADA (#cvw +
    #cvw::before): a grade do Vaporwave/Neon so' no rodape, fraca (12% de opacidade), em perspectiva e SUMINDO antes da area de trabalho
    (mascara); o sol do Vaporwave sem listras, baixo e apagado. IDENTIDADE: o MATIZ da familia (FAMHUE) tinge o corpo + a TARJA do topo
    (Neon/Brutalista: a BORDA e a sombra na cor da familia). Cabos e jacks continuam dizendo o TIPO em toda pele (o Terminal tambem). Fontes
    com reserva local (o app roda sem internet). Leve = sem sombra/reflexo. Teste t6_peles.
  CABER TUDO VOA (2026-11-27, "faça a animação do H mais suave"; antes PULAVA): flyTo = ease-in-out cubico, zoom em escala LOG, centro
    deslizando; 340-650 ms pelo tamanho do salto; roda/pinca/arrasto/+- cortam; reduzir movimento = pula. fit(true) (abertura/testes) segue
    na hora. Teste t6_barra_zoom (G6.flying).
  REVISAO GERAL (2026-11-27; book "PRISMA — revisão geral" = design/revisao-geral/ + db de escolhas; sem escolhas marcadas = as RECOMENDADAS,
    em rodadas pequenas). RODADA 1 (consertos): rotulo de FADER numa linha so', cortado com reticencias, nunca por cima do valor (o "BRILHO
    MAXIMO" cobria o 100%: o fader encolhia pra 80 px numa caixa de 260). Teste t6_fader_rotulo.
    RODADA 3 (canvas): IR ATE' = Ctrl+F (canvasFind: modulos e alteradores, sem acento; Enter escolhe e a vista VOA ate' ele; a mesma busca de
    novo = o proximo). G = ENQUADRA o escolhido (frameSel; de novo = volta) — o book dizia "H com algo escolhido": ficou H = sempre TUDO e G = o
    escolhido (Houdini), pra o H nao mudar de sentido conforme a escolha. RODA COM MODULO ESCOLHIDO (ou que acabou de deixar de ser: o 1o clique
    do "2 cliques" tira a escolha, selGone): o atomo/receita ENTRA DEPOIS dele — no fio que sai dele, se for um so' (fica no ar), senao lendo
    ele (wheelRef); o meio da roda diz "depois de X". ALVO >= 24 px NA TELA: jack 12/z de raio, centro do knob, teclas e cartuchos, knob
    redondo (WCAG 2.5.8). DE LONGE (< 42%) o NOME de cada modulo e alterador numa plaqueta de tamanho fixo na tela. DIREITO num FIO = menu
    (ir a' origem, ir ao destino, tirar); DIREITO num knob/fader/pad = "aprender MIDI" ali (midiArm) + abrir o painel (ctxMenu). Cenas: "próx"
    em cada cena da lista (antes so' clique direito/segurar). Testes t6_ir_ate, t6_roda_depois_do_escolhido, t6_alvo_24px,
    t6_enquadrar_e_nome_longe, t6_menu_direito, t6_proxima_visivel.
    RODADA 4 (biblioteca): UMA LISTA SO' — a roda abre JA' com a lista "procurar em tudo" e o cursor no campo (busca a' vista; as fatias
    continuam em volta pra quem navega); o CABO NO VAZIO abre a MESMA roda com "depois de <quem>" (nodeMenu = openWheel(ev, {ref, who}); sem
    Fontes nem alteradores, que nao leem o cabo; mixer, saida, no' vazio e ESPELHOS leem o cabo). ★ FAVORITOS (estrela em cada item) e ↺ RECENTES
    (8) no topo com a busca vazia (LS v6fav/v6rec). RECEITAS: das 19 de um atomo so', 18 trazem um MOVIMENTO (o book errou: nao sao o atomo com
    outro nome) — ficam, e a lista diz "+ movimento"; a Espelho (igual ao Espelhar) foi pra shaders/receitas/_arquivo/. MASCARAS: Fundo = o
    Assunto com inverter → "// oculto:" (cabecalho novo do atomo: RODA, cena antiga segue, nao aparece pra montar); Rosto/Olhos (modelos
    diferentes) e Brilho/Cor/Luma (entradas diferentes) nao juntaram. Alterador sem o "segue o grave" 2x. Equipamento › "Biblioteca" virou
    "ARQUIVOS" (gestao: enviar, renomear, apagar). Testes t6_lista_unica, t6_vazio_abre_menu (refeito).
    RODADA 5 (entrada de audio): ENTRADA SIMPLES (padrao; LS v6audio) | AVANCADO (as 8 faixas de sempre). Simples = VOLUME, KICK, GRAVE, MEDIO, AGUDO
    (grupos = dash_data.SOUND_GROUPS), cada um com DOIS medidores (claro = o que ENTRA; cheio = o que o ALTERADOR RECEBE, depois do limiar =
    band_gate) e UM controle: ganho (AMP_SCALE), limiar do kick (KICK_THRESHOLD), limiar do grupo (BAND_GATE das 2-3 faixas dele); AUTO-GANHO
    rapido/normal/lento = a memoria do teto de cada faixa (BAND_PEAK_DECAY 0,997/0,999/0,9999). PERFIL DE ENTRADA (POST /audio-perfil;
    tuning.AUDIO_PERFIS): salvar como / abrir / apagar o ajuste do som de uma casa ou fonte. SELO: musica COMPRIMIDA (volume alto e quase
    parado por ~8 s) = "use os ataques"; som muito baixo = "suba o ganho". NOMES EM PORTUGUES (BAND_PT: sub, grave, medio, medio-agudo,
    presenca, agudo, brilho, ar; amp = volume; rel/atk/mem = solta/ataque/memoria) — as chaves do motor nao mudaram. Teste t6_entrada_simples.
    RODADA 6 (pixel map): TELAO = ABA PROPRIA do Equipamento (as telas sairam da Saida; EQ_GROUP telas -> telao), passos "1 · Palco" (metros),
    "2 · Raster" (px que o telao recebe), "3 · Saidas no palco"; barra de LOAD-IN: TESTE POR BLOCO na saida real (native OUTPUT_MAP_SRC u_test:
    fundo na cor do bloco, grade 8x8, as 2 diagonais, uma diagonal que ANDA = quadro travado, o NUMERO em 7 segmentos e a borda de 1 px; POST
    /map-test; desliga sozinho em 5 min e ao sair da aba), IDENTIFICAR (o bloco da tela escolhida pisca 3 s), EXPORTAR PNG (palco + raster com
    nome/numero/medida: o gabarito do tecnico e de quem faz conteudo), CASA DE SHOW (POST /casa, tuning.CASAS = telas + raster + calibracao do
    telao), SETAS = 1 px no raster / 1 cm no palco, Shift = x10. Varias saidas/warp/borda suave = depois (P6). Teste t6_telao; selfcheck native.
    RODADA 7 (framework): ERRO DE ATOMO A' VISTA — o motor guarda o erro de compilacao POR ARQUIVO (output.shader_errors; antes o proximo que
    compilava apagava o aviso do quebrado, que seguia fora do ar) e o SOCORRO lista todos; na aba Arquivos o atomo que NAO RODA (quebra) e o que
    foge do padrao (⚠) aparecem com o motivo (antes sumiam calados); atom_check avisa "// opcoes:" com numero de nomes != o K do floor(). UM
    NOME: ALTERADOR (o corpo) e MOVIMENTO (o que ele faz) — "controlador"/"ativador" sairam do texto da tela ("controlador MIDI" = o aparelho
    fica). CONCORDANCIA JS x PYTHON (t6_js_python_concordam): stableId, migrateGraph, shapeAxes, faixas, eventos, formas de LFO, presets,
    modos de mistura e grupos grave/medio/agudo — um par que divergir quebra o teste.
    RODADA 2 (seguranca no show): DESFAZER POR CENA — trocar de cena guarda a pilha dela (UNDO_BY) e traz a da cena nova (antes zerava); REFAZER
    = Ctrl+Shift+Z / Ctrl+Y (limpa a cada mudanca nova). CENA POR LETRA = SEGURAR (HOLD_MS, como 1-9); tocar so' avisa no visor ("segure Q").
    Recomendado no book era Shift+letra, trocado por SEGURAR porque Shift ja' e' "na hora" na grade. No servidor: a acao da GRADE (evento ->
    liga/opcao/proximo) muda so' o estado vivo e grava com atraso (dash_server.grid_flush, GRID_SAVE_S 1,5 s; troca de cena e /quit gravam
    antes) — antes cada kick com acao regravava o tuning.py. Testes t6_desfazer_por_cena, t6_cena_segurar; selfcheck do dash_server.
```
    2026-12-02 (bancos de cenas + REC ARM): pedido "facilitar a navegacao e a atribuicao de botoes a sets e cenas; REC ARM 1..8 = as cenas
    1..8 do set na ordem do navegador, automatico; ordem com arrasta e solta; sem o (N); set vira BANCO DE CENAS". Pesquisa: Ableton
    (Session View + APC: o "anel" de 8 que anda com BANK; LED apagado = vazio, cor = tem clip, outra = tocando, piscando = na fila), Resolume
    (atalho "by position" = o LUGAR, vs "this clip" = a cena), grandMA (paginas de executores), sintetizador (banco de 8 programas). Escolha:
    REC ARM = POR POSICAO (automatico, segue criar/por/arrastar) e o learn por banco fica pra botoes EXTRAS POR NOME; como o LED do MIDI Mix
    tem uma cor so', o estado vai no RITMO (fixo / lento / rapido) — fixo pro caso comum (tem cena) pra nao virar arvore de natal. Mais de 8 =
    paginas que seguem a cena no ar (o banco de 8 e' o tamanho "natural"); SOLO = SHIFT (SOLO + BANK = pagina). Teste t6_rec_arm_e_banco;
    selfcheck do dash_server (arrastar em "todas").
    2026-12-02 (proposta aprovada: 1 e 3): "GO avanca sozinho" JA' existia (take_cue, desde a PROXIMA) — faltava aparecer: o visor diz a
    PROXIMA nova; banco de 1 cena nao deixa a do ar como PROXIMA; GO DUPLO protegido (GO_GUARD_S 0,5 s; pedal/botao que quica ou 2 toques
    nao pulam cena). Desenho do MIDI Mix em HTML (mixDraw; LEDs = os mesmos de midiLeds via mixDrawLeds; mixHit = o controle mexido).
    Recusadas por ora: MUTE 1-8 = banco direto (tiraria o MUTE do learn livre) e "aprender uma fileira" (so' se trocar de controlador).
    2026-12-03 (pedido com a foto do MIDI Mix: "identificar pra qual knob ou parte do MIDI a atribuicao se refere; no zoom-out simplificado
    mostrar quais knobs/faders/botoes estao atribuidos na cena; por cor, baseado na mesa; reproduzir o MIDI certo; ele fica piscando,
    da' pra configurar?"): desenho refeito pela foto; identificacao = nome da peca + SELO (coluna + a peca na cor da mesa — nao 8 cores
    por coluna: brigaria com "cor = significado" do canvas; a cor que entra e' a da PROPRIA mesa: MUTE laranja, REC ARM vermelho);
    de longe os selos embaixo do modulo + anel no controle; LEDs do REC ARM por estado (4 jeitos cada). Conserto achado pelo teste: as 3
    celulas da direita eram criadas em toda fileira e o LED/piscada ia pra uma copia fora do desenho.
    2026-12-04 (pedido: "ao inves dos cabos adjacentes ficarem instantaneamente transparentes ao dar hover num cabo, quero que eles vao
    perdendo o brilho devagar e a corda do hover ganhe um brilho, esta' muito subito"): HOVER GRADUAL. Cada cabo tem o proprio nivel
    (`cabLv`/`cabEase`: apagado 0..1 + brilho 0..1) que DESLIZA (exponencial, `CAB_DIM_S` 0,22 s pra apagar, `CAB_BACK_S` 0,14 s pra voltar,
    `CAB_GLOW_S` 0,12 s pro brilho); o cabo em foco (o do mouse, ou os do modulo embaixo dele) ganha HALO na propria cor (2 tracos largos e
    fracos, sem desfoque: custo de 2 strokes so' nele), o tubo mais claro e o sinal andando acende junto. Leve = na hora. Teste:
    `t6_cabo_hover_devagar`.
    2026-12-03/04 (revisao de design, FASE 0B — pedido: "as vezes a tela de saida simplesmente escurece"; decidido pelo padrao,
    reverter se pedido): CAUSA PROVADA em simulacao e no motor de teste — o anti-estrobo (WCAG 2.3.1, ligado por padrao) baixava o
    MASTER pra 0,35 com > 3 flashes/s; kick + chimbal ou pulso em colcheia = a saida a 35% o TEMPO TODO (a pista "dividir pelo ganho
    de um quadro atrasado" foi DERRUBADA: com ou sem o atraso da o mesmo). E media o flash no valor com gama: chimbal de +0,11 sRGB
    sobre fundo 0,25 = +0,056 linear, abaixo do WCAG, e mesmo assim disparava. Conserto (pesquisa: Kdenlive Photosensitivity e as
    patentes de correcao de flash baixam a VARIACAO, nao o nivel; nenhum software grande de VJ tem limitador): (1) o Limiter mede a
    MISTURA (antes de master/transicao: blackout e dip_black nao contam como flash) em luminancia LINEAR, so' conta o par com o lado
    escuro < 0,80; (2) agindo, SUAVIZA NO TEMPO (ANTIFLASH_SRC; `forca` 0,8 = o estrobo 8/s preto/branco varia < 10%; mais fraco
    deixava acima do degrau do WCAG; `limiar` 2..6 flashes/s); (3) o aviso diz o que faz ("ANTI-ESTROBO suavizando · N piscadas/s").
    CAIXA-PRETA (src/caixa_preta.py, puro): anel de 30 s a 10 Hz com o brilho da saida (media dos quadros entre amostras), da
    mistura, das fontes e cada multiplicador que escurece (protecao, master, efeitos, transicao, camadas, fonte travada, auto-nivel);
    queda > 50% em 1,5 s (na media de 0,5 s) que FICA 2 s sem a fonte ter escurecido = retrato com os CULPADOS do instante da queda
    -> SSE `escureceu` (boia + SOCORRO com o conserto) e GET /escureceu. Pulso nao conta (sem isso um visual no kick dava 80
    "escureceu" por minuto). Teste no motor INTEIRO: tests/escurece_motor.py (copia, PRISMA_PORT 8796, --screen: nunca a webcam).

### 2026-12-04 — revisão de design, fase 1: o módulo sem "aba abrindo" (decidido pelo padrão — reverter se pedido)
Pedido: "não gosto dessa aba abrindo e tem muito botão lá que eu nem sei como usar". Pesquisa (`design/revisao-design/PESQUISA.md`):
VCV Rack (menu do módulo, sem inspetor), Blender/Figma (popover/painel só com o essencial), NN/g *progressive disclosure*.
Inventário (`design/revisao-design/INVENTARIO.md`): o painel REPETIA o módulo (fader, olho, liga, lixo), tinha 2 cabeçalhos no átomo,
ícones sem texto e botões de cena antiga. O que mudou:
- 2 cliques = ENQUADRAR (antes: o painel; no RELÓGIO E SOM e na MÃO não faziam nada). De novo sem mexer a vista = volta.
- Direito parado = MENU DO MÓDULO (antes: o painel). Itens por tipo = a coluna "destino" do inventário.
- O movimento de UM controle = POPOVER de 300 px ao lado do módulo (mora no `#insp`; fora dele o `#insp` nunca abre).
- SAÍRAM (duplicavam outra coisa): o fader/olho/liga/lixo repetidos; "vem de / vai para" e os chips de ir até (o fio já faz, direito no
  fio › ir à origem/destino); a lista de knobs → movimento (o direito no knob); o texto longo do alterador e da saída; "átomos depois da
  mistura" (dica); a declaração ♪/vê (o pictograma diz).
- FICOU SEM MUDAR: o dado (`acao`, `estado`, `ins`, `blend`, `rect`…) — só o lugar de mexer mudou.
- Testes: `t6_painel` (uma das 2 falhas antigas) virou `t6_menu_modulo`; `t6_menu_nada_sem_caminho` prova cada ação do painel velho
  no menu (e os consertos de cena antiga só quando a cena tem).


### 2026-12-04 — revisão de design, fase 2: cenas e bancos legíveis (decidido pelo padrão — reverter se pedido)
Pedido: "revisão do design das cenas e bancos, que está confuso de visualizar". Pesquisa (`PESQUISA.md` §2): Ableton Session View
(escolher ≠ disparar; cena = fileira), QLab (standby + GO, a próxima sempre à vista), grandMA (páginas de executores), Elektron/Prophet
(banco de 8–16 programas com LED por estado), Resolume (by position). Inventário: `INVENTARIO.md` §G. O que mudou (e o que saiu) está em
"O que vale hoje" › CENAS E BANCOS LEGÍVEIS. Divergência do PLANO: a "grade de 8 + lista" virou UMA lista numerada com o LED (a grade
repetia a lista num painel de 300 px; o número da posição já diz o REC ARM — preferir tirar). O clique que punha NO AR virou PRÓXIMA:
era o gesto mais perigoso do show (um clique errado cortava a imagem). Testes: `t6_proxima_visivel` virou `t6_cenas_bancos` (fichas,
LED por posição, clique = PRÓXIMA com GO na linha, menu da cena, todas as cenas, transição recolhida, barra com banco e cena inteiros a
1366 px); `t6_rec_arm_e_banco` (o tremido de 5 px agora marca a PRÓXIMA; 2 cliques = no ar). Fotos: `design/revisao-design/depois/p8–p10`.

### 2026-12-05 — revisão de design, 2b: os ajustes da revisão das fases 1 e 2 (pedido do usuário)
O usuário revisou as fotos `depois/` e aprovou as fases 1 e 2 (clique na cena = PRÓXIMA fica; ele avalia no app). Ajustes, feitos
via chat (o autopiloto foi cancelado): (1) menus sem texto cortado (`t6_menus_sem_corte` abre o menu de TODO tipo, submenus, knob,
entrada, cena, banco e o título de CADA átomo, e mede o texto); (2) o "seguir" do popover parecia repetir os presets (os mesmos
nomes) — eram os movimentos que JÁ EXISTEM na cena: ficou com título próprio, origem e desenho diferente; o popover escolhe o lado
que cobre menos módulos (`t6_popover_seguir`). "O que vale hoje" › O MÓDULO SEM PAINEL › REVISÃO 2b.

### 2026-12-05 — bug: segurar Esc na saída não fechava tudo (pedido do usuário)
"segurar esc para fechar na tela de saída buga o dash, não fecha tudo junto". Causa: com a saída em TELA CHEIA, o 1º Esc já tirava
da tela cheia no APERTO = a janela era reaberta no meio do segurar; a velha perdia o foco, o SDL mandava o Esc SOLTO (zerava a conta)
e o resto do Esc segurado caía no dash, que só conta aperto novo (a repetição não) — nada fechava e o dash levava uma rajada de Esc.
Agora: Esc TOCADO (solto antes de 2 s, com a saída em foco) sai da tela cheia ao SOLTAR; segurado 2 s fecha; o dash mostra o MESMO
anel (`output.esc` no SSE; a saída é do público, nada aparece lá). De quebra: (1) todo fim (Esc na saída, `/quit`, SIGTERM) grava a
grade pendente no `finally` (antes só o `/quit`); (2) fechar mata também a instância do navegador do dash que JÁ estava aberta com o
perfil do PRISMA (o Popen novo só entrega a URL pra ela: o `kill_tree` não alcançava a janela). Testes: `tests/fechar_motor.py`
(motor de verdade numa cópia, HOME e navegador de mentira) e `t6_esc_na_saida_anel`. O caso do foco (SDL soltando a tecla) não dá
pra reproduzir sem tela: a prova é o caminho — a janela não é mais reaberta enquanto o Esc está apertado.

### 2026-12-05 — revisão de design, fase 3: estado atômico (via chat; decidido pelo padrão — reverter se pedido)
Plano §Fase 3 + pesquisa §3 (Redux/Elm, event sourcing, CQRS otimista, SSE com id, escrita atômica). Em 5 passos com commit: 3a
invariantes (Python + JS, mesmos casos, conferidas depois de cada gesto); 3b `_tx` (24 gravações por regex viraram 1 caminho pelo AST;
conferência rápida pelo leitor de JSON; posições guardadas = 4 ms/12 ms num show de 96 KB; fsync da pasta; módulo tuning patchado em
todos — o `set_fx`, `set_screens` e `set_output_grade` esqueciam); 3c camada de comandos + MESCLA (divergência do plano: o plano dizia
"a aba descarta estado mais velho"; só recusar (409) deixaria o fader MORTO enquanto o pad do MIDI mexe na mesma saída — a mescla junta
os dois); 3d contrato `MODULES` servido no /vocab (divergência: sem espelho copiado à mão no JS — uma fonte só, e o teste confere o
CANVAS contra ela); 3e fronteira do quadro (a fotografia que o quadro desenha nunca muda por dentro). Achados no caminho: a página
recém-aberta mandava base 0 (mesclava contra a mesa de quando o app abriu → cena guardada com fio solto — pego pela invariante das
cenas); a aba adotava foto do meio da fila de pedidos (`inflight`); o 1º aviso de conflito sumia nos 4 s depois de abrir a página.

### 2026-12-05 — revisão de design, fase 4: refatoração (via chat; comportamento igual)
4a código morto do dash pela ANÁLISE DE ALCANCE (função que só é citada dentro de função morta, repetida até estabilizar) + o que nunca
roda (o rabo do `renderCtl` depois do `return`, o `#cv` HTML com `pointer-events: none`, o tema `cel` fixado em `foto`, a biblioteca com
`display: none !important`): 10 063 → 9 541 linhas. 4b "a mesa mudou"/"as cenas mudaram" num lugar só (`mesa()`, `cenasMudaram()`; só as
formas EXATAMENTE iguais — 3 que estavam sob `if` sem chaves foram consertadas à mão). 4c rotas POST numa tabela (`@rota`) com um erro só
(provado contra 319 pedidos gravados: 308 iguais, 11 que derrubavam a conexão agora respondem 400) + blocos do `tuning.py` num formato só
(o arquivo sai byte a byte igual). Medido a cada passo (`tests/medir_dash.py`): 60 fps, ~0,75 ms parado / ~1,1 ms andando, 7 MB — igual.
Ficou com o usuário (BACKLOG): a 4d (dash em arquivos) e as rotas de sets/teclas de shader e mídia que não têm mais tela.

### 2026-12-05 — revisão de design, fase 5a: stress do ESTADO e do DISCO (via chat; decidido pelo padrão — reverter se pedido)
`tests/stress.py` (rápido no `tudo.sh`, `--stress`, `--soak`). Hypothesis `RuleBasedStateMachine` contra o `dash_server` (cenas, bancos,
PRÓXIMA/GO, 2 abas + a grade no grafo), `kill -9` na gravação e threads de verdade no servidor. Cada achado virou conserto + teste:
(1) PRÓXIMA com o nome velho depois de renomear (o GO dava 400) e apontando pra cena apagada → segue o nome / sai; (2) renomear/apagar/
criar cena gravava SCENES e SHOW_SETS em duas vezes (o banco apontava pra cena que não existia entre elas; o PC caindo ali tirava a cena
do banco) → `_write_show`, uma gravação; (3) a mesa em DOIS pedidos (`/overlays` + `/bindings`) → `/mesa`, o dash junta numa microtarefa
(`mesaEnvia`), o servidor troca as duas num LOTE (`lote_da_mesa`) e o SSE lê as duas sob a mesma trava; (4) MESCLA: a aba A apaga um nó
enquanto a B liga um cabo nele → fio solto gravado → `dash_data.solta_fios` depois da mescla; o `file` de uma aba com o `dup` da outra
(pilha órfã) → `file`+`dup` mesclam juntos; as duas abas criam a mesma fonte (mesmo `dup`) e o servidor descartava uma → `chaves_unicas`;
(5) ler-mudar-gravar das cenas/bancos sem trava comum: duas abas (ou aba + MIDI + auto-save) apagavam o que a outra gravou (banco criado
que sumia, banco ativo apontando pra nada — 450 acusações em 4 s) → `_SHOW_LOCK` (ordem: show → grade → arquivo; a da grade sem disco,
o motor não espera fsync) e o auto-save lê "qual cena" + "a mesa" no mesmo instante (podia gravar a mesa da cena nova DENTRO da velha);
(6) `.tmp` do processo morto ficava na pasta → `_limpa_tmp` no `start()` (`plat.pid_vivo`; Windows: pela idade).

### 2026-12-05 — revisão de design, fase 5b/5c: stress do NAVEGADOR, do MIDI e da ESCALA (via chat; decidido pelo padrão — reverter se pedido)
Monkey com semente, 5 abas com rede caindo e hot-reload, MIDI a 1000 CC/s, show de 150 nós/200 cenas/50 bancos. Achados e consertos:
(1) HOT-RELOAD do `dash_server` (o native recarrega o arquivo quando ele muda — TODA entrega com o app aberto): a revisão voltava a 0 e o
histórico da mescla sumia → as abas achavam todo SSE "velho" e a lista inteira de uma aba desfazia a da outra (fader e módulo arrastado
voltavam); as travas novas não seguravam quem tinha a velha; a gravação pendente da grade se perdia → `_fica(...)`: o estado do módulo
sobrevive ao `importlib.reload` (`_cfg` também: sem ele um teste meu gravou no `src/tuning.py` do repo — restaurado do git; o `stress.py`
agora falha se o tuning do repo mudar); (2) MIDI/roda/teclado mexiam no controle SEM marcar o toque: nos faders da Proteção (`live()`
vazio) o SSE devolvia o valor do servidor a cada quadro e o fader brigava com o MIDI (o commit gravava o valor errado) → `io.touch()` no
`set` do MIDI e no `nudge`; (3) o "a cena fixa chega sem átomos" da `_pele_unica` era o dash CONGELADO: em `drawEvCables` o código da
plaqueta de um cabo de evento SEM módulo de origem (evento de seção/pad, ou o RELÓGIO E SOM fora da cena) tinha ido parar dentro de um
comentário (desde `4924d75`, revisão geral E2) → `ReferenceError` a cada quadro e o laço do dash morria (nada mais redesenhava nem lia o
SSE) → o código de volta + o laço agenda o próximo quadro ANTES de tudo + gesto `t6_evento_sem_modulo`. A `_pele_unica` passa.
ESCALA (não consertado — decisão do usuário): no Chromium sem tela (pintura em software) o canvas faz 55 fps com 40 módulos à vista,
41 com 60, ~20 com 150; num show de 150 o JS do quadro também cresce (3,5 → 11,6 ms com 60 à vista). O resto (abrir 0,5 s, trocar de cena
0,2 s, painel de cenas 20 ms, gravar com 200 cenas 80 ms) está folgado. Os limites do `escala` ficaram como TRAVA CONTRA PIORA.

### 2026-12-05 — revisão de design, fase 5d: o MOTOR sob stress (via chat)
`tests/stress.py motor`: o native de verdade numa cópia (porta 8795, janela oculta, `--screen`, HOME próprio + PRISMA_NO_BROWSER +
navegador de mentira: nada encosta no dash aberto nem na webcam), 4 cenas (imagem, VÍDEO com ffmpeg, dip_black / padrão / corte) trocando
a cada 100 ms por 10 min: 5 994 trocas, 0 pedido perdido, fps 30 → 30, memória 305,8 → 306,3 MB depois do aquecimento, 1 ffmpeg no pico,
2 retratos da caixa-preta (ambos COM culpado: transição, cena), 0 erro/invariante no log, 0 ffmpeg órfão e 0 processo vivo depois de
fechar. Nada a consertar no motor. Achado na entrega: o `start()` novo chamava `plat.pid_vivo`, que o app aberto não tem até reabrir (o
`plat.py` não recarrega) — o hot-reload derrubaria o servidor do dash; `_limpa_tmp` agora decide pela idade quando não tem (teste `disco`).

### 2026-12-05 — revisão de design, fase 6: fechamento (via chat)
CLAUDE.md, este arquivo ("decididas pelo padrão" numa lista em cima), BACKLOG (o que ficou, sem duplicata), memória e o book local
`design/revisao-design/index.html` (antes/depois, o que saiu, o que mudou, como reverter, números da fase 5). Achado ao refazer as fotos:
a 4a tinha cortado só a 1ª linha da regra CSS `#pal-cats button` — a 2ª ficou solta (`…; }` no nível de cima) e o navegador ENGOLIA a
regra seguinte, a `.pgt`: os títulos da lista da roda ("FONTES", "COR") viravam texto comum. Os testes não viam (nenhum mede estilo; só a
comparação das fotos com as de antes). Conserto: a linha órfã saiu; o self-check do `dash_server` confere as chaves do CSS do dash5.
Foto trocada em `depois/`: só a `06-popover-movimento` (o título "ou andar junto com um da cena" da 2b veio depois das fotos); as outras
batem com as atuais (< 1,5% dos pixels, telas animadas).
A suíte longa com a MÁQUINA CARREGADA (o app aberto a ~60% de CPU, load 11–14 em 12 núcleos; na fase 5 ela estava livre) achou 2 coisas:
(1) DEFEITO: duas abas arrastando sem parar → a base de cada uma fica PARADA (mesclada = `revHold`, e com pedido sempre no ar ela não
adota o SSE); quando o histórico da mescla (256 revisões por lista) passava da base, TODO pedido virava 409 — o do soltar também, e o
valor final sumia (81 × 409 numa rodada; com o histórico de 4096, zero e passa). Conserto: a FOTO da base de cada aba fica guardada
(`_mesa['fotos']`) enquanto ela usar aquela base; sem a foto continua 409. Self-check + `stress.py abas` 3/3 com load 14.
(2) TESTE: o `midi` cobrava o último CC num controle com PISO (`var:dist` ≥ 0,05 = 6/127; o último CC dele calhou 0 porque a sequência
depende do relógio) → o esperado passou a ser o que o próprio controle faz com aquele CC. O limite (0 knobs errados) é o mesmo.
Hipótese NÃO provada (BACKLOG): pedidos da mesma aba chegando fora de ordem (o servidor é um thread por pedido).

### 2026-12-05 — só cenas: os bancos de cenas saíram (pedido do usuário)
Pedido: "faz sentido esquecer a ideia de sets e usar só cenas? o tonebank não tem sets". Num sintetizador o "banco" é a PÁGINA de uma
lista única (o LUGAR), não uma playlist montada; o PRISMA já tinha as páginas de 8 dos REC ARM. O usuário vai usar 1–2 cenas por
banda ("é só montar direitinho") e ainda vai decidir o que os botões extras do MIDI fazem (gate etc.): a camada global e a por cena
bastam. SAIU: `SHOW_SETS`/`SHOW_SET`, `/set-cmd`, `set_cmd`/`_read_sets`, o "todas" virtual, as fichas, "todas as cenas", "tirar do
banco", o nome do banco na barra, a camada MIDI por banco, `set:prev|next`, o SOLO como SHIFT, as invariantes `banco_sem_cena` e
`banco_ativo_sumiu`. ENTROU: `/scene-move` (arrastar), `_migrate_banks` (tuning.py velho), `midiSemBancos` (localStorage velho),
`page:prev|next` (BANK do MIDI Mix). Testes: `t6_sets_e_midi_por_set` → `t6_midi_cenas`, `t6_rec_arm_e_banco` → `t6_rec_arm`,
`t6_cenas_bancos` → `t6_cenas_lista`; `stress.py` (estado: regra `move_cena`; concorrente: `ordem`; midi: a PÁGINA depois do BANK
martelado; escala: o painel abre com as 200 cenas na lista, não com um banco de 4–20 — o limite de 500 ms ficou).

### 2026-12-05 — roda em painel, saída fácil, REC ARM livre, LEDs, efeitos antigos (pedidos do usuário, via chat)
Pedidos: "vamos otimizar a roda de escolhas, não gosto de como ela é e acho ela feia" · "depois de deletar a saída não consegui adicionar
de novo → quero um jeito mais fácil" · "na edição do telão quero poder copiar saídas" · "o botão de rec arm ainda está interagindo com o
prisma… quero usar como um pulse" · "podemos controlar o que significa a piscada dos botões / velocidade?" · "abri uma fonte e veio com
isso conectado em nada; o que é antigo de efeito pode remover" · "talvez o brave esteja forçando o prisma a ficar versão escura".
- RODA → PAINEL (padrão de module browser: VCV, Shift+A do Blender, OP Create do TouchDesigner — categorias à esquerda, busca + lista
  à direita). Os 16 círculos cortavam na borda, a lista cobria os módulos e a ★ quebrava linha. Mesma API (`openWheel`, `.wheel`,
  `.wh-s`, `.wh-mid`, `.wh-list`), a lista é o `listCtl` (o mesmo do "trocar fonte"). Família = clique (touchpad: nada no hover).
- BUG da saída: apagar a última saída deixava a cena igual a uma cena antiga; `migrateGraph` (e o `migrate_graph` do motor) criava na
  hora uma "saída 1" com TODAS as fileiras num mixer em [0, 0], fora da vista — e a roda dizia "já tem saída". Conserto: marca `semsaida`
  nas fileiras (aceita pelo `_norm_overlays`; some quando há saída); + o aviso "+ saída", o "mandar pra uma saída" e a família saída.
- Efeitos antigos: a pilha lembrada pela FONTE (chave = arquivo) ainda tinha `image.frag`/`presets/default`; ao abrir a fonte,
  `normalizeNodes` virava cada um num nó solto. `dropLegacy` (no `graphFix`) tira todo item não-átomo; nó que ficou vazio some (`healRemove`).
- Brave: `<meta name="color-scheme" content="dark">` + a janela do dash com `WebContentsForceDark` desligado e `forceDarkModeEnabled=false`.
Testes: `t6_roda_categorias` (reescrito: grupos em vez de anéis), `t6_sem_saida_mais_saida`, `t6_copiar_saida`, `t6_efeito_antigo_sai`,
`t6_leds_configuraveis`; `t6_rec_arm` liga a opção; `t6_lista_arrasta_pro_card` confere já em cima do card (o meio do arrasto cruzava um cabo).

### 2026-12-05 — envelope de botão; o "embaçado sem nada na cena" (pedidos do usuário, via chat)
Pedidos: "quero ter o botão envelope de botão, que ativa no ratio que eu definir conforme aperto o botão" (respostas: "os dois (escolho
no módulo)"; ratio = "quanto mexe, mas queria definir através de um knob também a velocidade") · "às vezes parece que efeitos são
aplicados incorretamente como slow e embaçamento… coisas que não estão na cena" · "ainda não entendo o gatilho e o ½".
- ENVELOPE DE BOTÃO = `modo: 'botao'` com `btn = {g, a, r, q}` (knobs 0..1; tempo = `btn_s`, 10 ms–4 s, curva quadrada). Conta em
  `dash_data.btn_step` (motor) e `btnStepJs` (a tela do alterador sem ligação: o motor só calcula quem move um knob). SEGURAR: sobe
  linear, um toque mais curto que um quadro ainda sobe (no mínimo o tempo de subir). Aperto: `POST /btn {id, on}` → `state['btn']`,
  `state['btn_n']` (contador). Soltar pelo ponteiro = pointerup/cancel/blur na JANELA (nunca fica preso). MIDI: `btn:<id>` (trig com
  `up`, nota off ou CC 0) e `bk:<id>:q|a|r`. Teste `t6_envelope_de_botao`.
- EMBAÇADO: duas causas achadas. (1) as pilhas lembradas pela fonte com efeitos antigos (Fumaça, Líquido, Campo de Fluido, Partículas,
  Silhueta no vídeo do Rolling Loud) viravam nós ao abrir a fonte — resolvido pelo `dropLegacy` (entregue antes; o estado vivo já está
  limpo). (2) o ANTI-ESTROBO (decisão 1 acima, pelo padrão): com > 3 piscadas/s mistura cada quadro com os anteriores e segura 1 s =
  rastro. Não mudei o padrão (é proteção de saúde); o wiki (Segurança) explica e a barra já diz "ANTI-ESTROBO suavizando".
- Gatilho / ½: o wiki (Alteradores › O envelope de perto) ganhou o QUANDO e um exemplo de encadear pelo ½.

### 2026-12-06 — velocidade nas fontes de vídeo/GIF; BANK escolhe a cena (pedidos do usuário, via chat)
Pedidos: "quero knob de slow e speed nas fontes de gifs e videos (menos camera ao vivo)" · "o que eu quero é simples, apenas bank left
e right muda a cena e send all envia cena selecionada" (o print: o aviso "as cenas cabem nos 8 REC ARM (só uma página)").
- VELOCIDADE = o knob `vel` no módulo de fonte (só vídeo/GIF animado; câmera/tela/foto não têm). `OVERLAYS[].vel` 0,1×–3× (1× =
  ausente; o teto era 4×, baixou pra 3× a pedido). Curva: metade de baixo 0,1–1×, de cima 1–3× (log), o meio prende em 1×. O ffmpeg do leitor roda SEM `-re` e o
  `_pool_reader` marca o ritmo (medido: 0,25× = 7,5 q/s, 3× = 90 q/s). É por ARQUIVO (o leitor é um só): `file#2` toca na do 1º
  canal. Sem jack de alterador (não pega cabo; MIDI `vel:<id>`). O vídeo com 🔊 trava em 1× (o som não estica). Teste
  `t6_velocidade_da_fonte`.
- GIF ANIMADO passa a ser VÍDEO (`dash_server._gif_animado`: 2+ quadros; antes só o 1º quadro aparecia). Perde a transparência; o GIF
  parado segue foto. Decodifica na CPU.
- BANK ◀ ▶ do MIDI Mix = `cue:prev`/`cue:next`: a PRÓXIMA anda na lista, PULANDO a que está no ar (`set_cue` com step); nada vai pro
  ar. SEND ALL = GO (já era). O mapa velho (BANK = página dos REC ARM) migra UMA vez (`bankCena`, LS `v6midiBankCena`). A página dos REC
  ARM continua em `page:prev/next` (learn) e no ‹ › da lista. Teste `t6_bank_escolhe_cena`.

### 2026-12-06 — FREQUÊNCIA nos alteradores de relógio; velocidade máxima 3× (pedidos do usuário, via chat)
Pedidos: "no envelope de tempo quero fazer algo mais tipo lfo, podendo controlar a frequência por knob" · "faça o máximo 3x" (o knob
de velocidade da fonte; "não funciona" era o app aberto antes da entrega — o motor só troca reabrindo).
- Knob FREQUÊNCIA embaixo da tela dos alteradores de RELÓGIO (envelope de batida/compasso e LFOs). Paradas = divisões do compasso
  (`FRQ`: 8 compassos … ⅛ de batida; decidido pelo padrão: sincronizado, sem Hz livre — reverter se pedido); mostra também em Hz pelo BPM.
  LFO: `lfo.r`. Envelope: `env.r` → `dash_data.env_ciclo` (repete sozinho a cada r batidas, preso ao `bpos`, a forma escala r/natural;
  sem `env.r` segue o evento como antes; 2 cliques = tira). Vale em toda ligação (mesmo id). MIDI `frq:<id>`. Teste `t6_frequencia_do_tempo`.
- Velocidade da fonte: teto 4× → 3× (`VEL_MAX` no dash e no servidor).

### 2026-12-06 — PRÓXIMA só pelo BANK; SEND ALL pisca; LEDs = mapeado aceso; learn pisca duplo (pedidos do usuário, via chat)
Pedidos: "o botão do midi ficar ligado quando tem algo mapeado, se não tiver fica desligado" · "que não tenha próxima cena até usar o
bank, quando uma próxima é selecionada o send all fica piscando" · "ao voltar para a cena atual pelo bank deve sumir o que está de
próxima e o send all para de piscar" · "todos os botões selecionáveis brilhem num ritmo diferente quando abrir o mapeamento".
- GO (`take_cue`) não marca mais a seguinte: fica SEM PRÓXIMA (revoga o "GO AVANÇA" de 2026-12-02). BANK (`set_cue` step) que cai na
  cena NO AR = limpa a PRÓXIMA (antes pulava ela).
- LED de botão mapeado a `cue:go` (o SEND ALL) pisca no jeito da PRÓXIMA enquanto há PRÓXIMA. O SEND ALL e o BANK do MIDI Mix não têm
  LED (só MUTE e REC ARM): o pisca aparece no desenho (`MXD`, célula `sendall/0/0` virou `.mxled`) e no GO da barra.
- `LED_PADRAO.off` = aceso (mapeado = aceso; migra o config salvo uma vez, LS `v6ledMapAceso`); no MIDI Mix os 16 LEDs (`MIX_LEDS`) são
  sempre mandados (sem mapa = apagado, inclusive o que ficou aceso de antes).
- Estado novo `learn` (padrão: modo novo `duplo` = 2 piscadas curtas por ciclo lento): com o MIDI learn aberto, os escolhíveis piscam
  (os REC ARM reservados às cenas não); o do alvo armado fica aceso. Testes `t6_bank_escolhe_cena`, `t6_leds_mapeado_e_learn`.
- (mesmo dia, depois) "o MUTE da esquerda está piscando, o SEND ALL não" (o MUTE 1 era o botão da cena default): botão de CENA = ACESO
  (`air`/`cue` = aceso; migra uma vez `v6ledCenaAceso`); quem pisca com PRÓXIMA é o estado novo `go` (o botão do `cue:go`). Não sabemos
  se o SEND ALL do aparelho tem luz (ele não manda nota): **testar luzes** (Controle) varre as notas 0–47; a que acender vai em "luz do
  GO" (`LEDCFG.goNota`). "No aprender MIDI BANK e SEND ALL não devem piscar, são imutáveis; os com algo associado ficam acesos sem
  piscar; a piscada mais suave": `MIX_FIXOS` (o learn recusa no MIDI Mix), learn = mapeado aceso · livre pisca · fixo nada; modo novo
  `suave` (ciclo 2× o lento) = padrão do learn (migra `v6ledLearnSuave`); o desenho esmaece (transição .45 s).

### 2026-12-06 — envelope de botão ADSR; SEGURA nos envelopes; REC ARM = quem manda no fader (pedidos do usuário, via chat)
Pedidos: (sobre "um módulo ADSR vale a pena?" — recomendei NÃO um módulo novo: S e R só têm sentido com gatilho que dura) "faça o 1
e o segura nos envelopes" · "faça o rec arm ser uma espécie de mute no fader correspondente… com um modificador ligado no mesmo elemento
do fader, ao clicar no rec arm o fader para de mandar e o envelope manda; a luz vermelha ligada".
- BOTÃO = ADSR: `btn.d` (ASSENTA) e `btn.s` (NÍVEL); `s = 1` = o de antes (sem D). SEGURAR: sobe → assenta → fica → cai (o R inteiro
  a partir do nível de agora); DISPARAR: sobe → assenta → cai sozinho. 5 knobs (quanto, sobe, assenta, nível, cai). `btn_step` = `btnStepJs`.
- SEGURA = `env.h` (batidas no topo, AHD; `dash_data.env` h; escala junto com a FREQUÊNCIA). Knob na faixa do envelope (`EK`:
  frequência nos de relógio + segura em todo envelope de evento), paradas nada … 1 compasso; MIDI `hold:<id>`.
- REC ARM (MIDI Mix, fora do modo cenas, sem learn em cima) = `recmod:n`: alterna `mod.pausa` no alterador ligado no ALVO do fader n.
  Aceso = o alterador manda e o CC do fader é ignorado; apagado = pausado (o motor devolve o valor do knob = o fader manda; o knob da tela
  também gira). A pausa é da LIGAÇÃO (não viaja pelo mesmo id: entrou em `_MOV_FAIXA`/`INV_FAIXA`/`shareMv`). Testes
  `t6_envelope_de_botao_adsr`, `t6_rec_arm_quem_manda`; `t6_frequencia_do_tempo` cobre o SEGURA.

### 2026-12-06 — bug: o LFO "bugava" (pedido do usuário: "pq o lfo buga tanto?? ele não sobe e desce normal?")
Causa: o relógio dos LFOs (`Tempo.pos` = (t − t0) × BPM / 60) SALTAVA a cada reestimativa do BPM (1×/s): 0,1 BPM depois de 10 min =
1 batida de salto (num LFO de 1 compasso, ¼ de ciclo). Valia também pros contadores batida/compasso/frase. Conserto: `Tempo._set_bpm`
reancora o t0 mantendo a posição de agora (só a velocidade muda). O TAP continua redefinindo o "1" (gesto do usuário). Self-check em `ritmo.py`.
- (mesmo dia) "quando o fader está mutado a animação do fader não muda": com a ligação PAUSADA o controle da tela vira LIVRE (`liveMd`:
  desenha e gira o valor que o fader manda); a pausa entrou no `cvSig` (a tela refaz ao alternar).
- (mesmo dia) "rec arm ligado quando o fader está sincronizado e pisca (suavemente) quando o botão for clicado": LED do `recmod` =
  apagado (nada ligado) · ACESO = o fader manda (pausa) · PISCA no estado `alt` (padrão `suave`) = o alterador manda.
- (mesmo dia) "faça o send all, bank left e right não possíveis de deletar": camada `mixFixos()` POR CIMA de tudo no `midiMap` (MIDI
  Mix: 25 = `cue:prev`, 26 = `cue:next`, SEND ALL = `cue:go`); a lista mostra "fixo" no lugar do ×; "apagar todos" não os tira. A
  página dos REC ARM (`page:prev/next`) só por learn em outro botão.
- (mesmo dia) "ao apertar o botão ele dá uma piscadinha… arrume": "piscar ao apertar" (`LEDCFG.toque`) DESLIGADO por padrão (migra uma vez, `v6ledSemToque`); dá pra religar em Controle › LEDs.
- (mesmo dia) "ao fechar o prisma quero que as luzes do midi desliguem": `midiAllOff` (toda nota que o PRISMA acendeu + os 16 do MIDI Mix) no Esc segurado do painel (antes do `/quit`), no `pagehide` e quando a saída avisa que está fechando (`output.esc` ≥ 0,9; soltou antes = as luzes voltam).
- (mesmo dia) "ao clicar o rec arm pra mutar o fader ele comece a piscar já quando solta": o pisca do `recmod` parte da hora do aperto (`LED.ph`), pela parte APAGADA (`ledOffAt`), e a luz é reenviada ao soltar.

### 2026-12-06 — MIDI Mix: animação ao ligar; REC ARM sempre mutador; LFO contínuo (pedidos do usuário, via chat)
- "padrões interessantes quase infinitos com MUTE e REC ARM, BANK desligado, no máximo 1,5–2 s, depois as luzes de acordo com o PRISMA":
  `ledIntro` (uma vez por conexão do MIDI Mix, no `hook` do `midiInit`). Semente → 1 de 7 geradores (`INTRO_GEN`: onda, espelho, xadrez,
  autômato 1D regra 30/90/110/150/184/45, chuva com decaimento, Lissajous, vaivém) + parâmetros + espelho/inverte/troca de linha
  (`introFrames`); 60–80 ms por quadro até ~1,6 s, ~200 ms apagado, então `midiLeds(true)`. Trava `LED.intro`; só manda o que mudou;
  BANK/SOLO apagados; qualquer `midiMsg` interrompe; não roda com learn aberto. Caixa + "ver" em Controle › LEDs (`LEDCFG.intro`, padrão 1). Teste `t6_leds_intro`.
- "troquei a cena e o arm rec além de servir de botão não parece ligado no fader… que seja sempre o mutador, podendo vincular um fader
  clicando no arm rec": causas = o mapa do FADER é por cena (na outra cena, sem alvo) e o learn num REC ARM vencia o `recModAuto`.
  Agora `recModAuto` mora na camada FIXA de cima (`midiMap`: global, cena, `recAuto`, `recModAuto`, `mixFixos`; o "REC ARM = cenas"
  segue valendo quando ligado); o learn recusa REC ARM ("mutador do fader n"); mapas velhos neles saem uma vez (`recMutMigrate`,
  `v6midiRecMut`). Fader sem alvo: apertar o REC ARM = learn ao contrário (`MIDI.pickFor`; a barra pede o alvo; o REC ARM pisca);
  o 1º knob/fader clicado (`learnArm`, todos os cliques do learn passam por ele) vira o alvo na camada do `midiLayer`; Esc cancela.
  Fader com alvo sem alterador = apagado (o aparelho só tem aceso/apagado). Teste `t6_rec_arm_quem_manda` (troca de cena, recusa, vincular).
- "quando o mute do fader está ligado a animação do lfo para": o motor (`_mod_value`) saía cedo na ligação pausada e o `MV_OUT` (o
  osciloscópio) congelava. Agora calcula o sinal sempre e só não aplica no knob (também nos `mais`).
- "ao mexer na frequência do envelope ela altera o formato da onda… quero a onda contínua": a fase era `bpos / r` — trocar r saltava.
  `dash_data.fase_continua` (estado no `_MV` do movimento) reancora a fase ao mudar r, como o `Tempo._set_bpm`; vale pro LFO e pro
  envelope com FREQUÊNCIA (`env_ciclo(..., o)`). Troca: depois de mexer na frequência a onda não fica mais alinhada ao "1" do compasso.
- "quando um módulo vinculado é deletado deve ser deletado o atalho do midi junto; se o atalho já foi reatribuído e a pessoa dá ctrl z o
  atalho permanece na nova atribuição": `midiPoda` a cada `pushUndo` (inclusive o desfazer) — mapa da cena com alvo de módulo
  (`bar:`/`lay:`/`row:`) sem alvo (`midiAlvoExiste`: a fileira + o átomo) vai pra `MIDI.gone`; o alvo voltou e a tecla segue livre = volta;
  a tecla já tem outro alvo = fica o novo e o velho é esquecido. Teste `t6_midi_some_com_o_modulo`.
- "ao clicar em aprender midi está piscando o arm rec de um fader que está sendo usado… devem piscar apenas os botões livres e
  selecionáveis": resolvido pelo REC ARM fixo (no learn, fixo = apagado; só o REC ARM que abriu o "escolha o alvo" pisca).
- "ao ligar quero que antes de ficar as luzes que estão sendo usadas todas liguem e a animação ao desligar o prisma também" + "corrija o
  algoritmo pra animações sempre bonitas, pode limitar as variações, a saída sempre o contrário da entrada; o formato dos botões; balanço
  matemático e a ideia de conclusão": os 7 geradores sorteados saíram. Agora 2 tempos sobre a grade 2×8, sempre ESPELHADOS no meio
  (`ANEL` 0 = centro … 3 = borda): VARRE (`INTRO_VARRE`: ida_volta, zigue — um par espelhado) e ENCHE (`INTRO_ENCHE`: centro, bordas,
  cortina, xadrez — degraus iguais até as 16 acesas = a conclusão). 2 × 4 = 8 variações. Ligar: ~1,5 s + as 16 acesas 250 ms → o estado.
  Fechar (`ledOutro`, a MESMA variação de trás pra frente, `LED.seed`): começa no Esc segurado (painel ou saída) a 40% do anel (~1 s,
  termina apagada e travada em `LED.test`); soltar antes = `ledOutroCancel`. O `pagehide` (janela sumindo) só apaga: a página já morreu.

- "a animação do midi pode demorar mais e deve ter o mesmo tempo para abrir e para fechar" + "ao ligar ele acende tudo, pisca duas vezes e
  na terceira acende só o que está configurado": `ledSeq` = os quadros (`LED_ANIM_MS` 1,6 s) + `LED_FIM` (16 acesas 300 ms, apagadas 200,
  acesas 300, apagadas 200) → o estado. Fechar = a MESMA lista de trás pra frente (mesmo tempo, ~2,6 s). Pra caber, o Esc segurado
  passou de 2 s pra 3 s — DESFEITO logo depois (abaixo, "bem mais").
- "o arm rec piscar junto com o oscilador; ao acelerar ele pisca mais; envelope que demora muito pisca rapidamente às vezes":
  `recBlink` — com o alterador mandando, a luz = o sinal dele (SSE `mv`) acima da metade (liga > 0,6, apaga < 0,4); sem mudar há
  `REC_VIVO` (1,5 s) = apagado com uma piscada de 80 ms a cada 1,5 s. Sem o sinal do motor = o pisca fixo de antes (`LEDCFG.alt`).
  O SSE vem a 30 Hz: acima de ~7 Hz o LED não acompanha (serrilha).
- "quando o fader está mutado quero que ele passe a controlar o limite máximo de variação do envelope (em relação ao módulo)":
  entendido "mutado" = o fader parado porque o ALTERADOR manda (REC ARM piscando). Aí o fader grava o `hi` da LIGAÇÃO (0..1 do
  próprio controle; `lo` fica), ao vivo, gravando 300 ms depois (`midiRun`). Sem pegada (takeover): o teto salta pro fader.
- "faça piscar tudo duas vezes antes de desligar": FECHAR = os quadros de ligar de trás pra frente → o mesmo `LED_FIM` (16 acesas, apagadas,
  acesas, apagadas) → apagado. Deixa de ser o espelho exato da de ligar (que pisca 2× antes do estado), mas dura o mesmo.
- "pode demorar bem mais": `LED_ANIM_MS` 3 s (quadro de 100 ms) + `LED_FIM` 500/350/500/350 = ~4,7 s em cada sentido. Não cabe no Esc
  segurado, então o Esc volta a **2 s** e só CONFIRMA: depois vem a despedida e só então o `/quit` (`fechaComLuzes`). Pela saída o
  native fica com `output.esc = 1` e ESPERA o dash mandar o `/quit` (sem dash: fecha sozinho em `ESC_SEM_DASH_S` = 8 s); soltar o Esc
  depois de confirmado não cancela. Sem MIDI Mix o dash fecha na hora. O `/quit` direto (SIGTERM) segue imediato.
- "faça o prisma fechar instantâneo e sem esperar a animação, mas continue a animação": o Esc de 2 s fecha NA HORA (de volta ao de
  antes). A animação de fechar fica REGISTRADA no servidor (`luzesFimRegistra` → `/luzes-fim`); no `finally` do native,
  `dash_server.luzes_fim` → `plat.midi_despedida`: um `sh` SOLTO (sem pdeathsig) espera a porta crua `/dev/snd/midiC<n>D0` soltar (o
  navegador a prende com EBUSY até morrer) e toca. Linux só; Windows/sem a placa = o dash apaga (`ledsFechando`).
- "as duas piscadas finais com duração maior, diferente da animação": `LED_FIM` 800/500/800/500 (a animação anda a 100 ms).
- "faça com que não tenha as piscadas finais para fechar": fechar = só os quadros ao contrário → apagado (~3 s). Desfaz o "piscar tudo
  duas vezes antes de desligar" e o "mesmo tempo" (pedidos anteriores do mesmo dia).
- REC ARM: "parece que dá uma piscada a mais; a piscada rápida só quando o sinal fica bastante tempo sem ativar": a piscada de vivo
  apagava a luz no meio de um sinal ALTO parado (> 1,5 s). Agora alto = aceso; só APAGADO há `REC_VIVO` (3 s) pisca 80 ms a cada 3 s.
- "segurar o rec arm para trocar o fader entre controlar o máximo e o mínimo; segura um pouco e solta": toque = quem manda (agora no
  SOLTAR); segurou ≥ `REC_SEGURA` (500 ms) e soltou = `MIDI.lim[i]` alterna `hi`/`lo` (lembrado no navegador; aviso ao passar dos
  500 ms e ao trocar). Sem sinal no LED de qual dos dois está valendo (só o aviso).


### Rodada 2026-12-06 (3ª) — handoff aplicado sem perguntar (decisões pelo recomendado)
- BUG "a animação de fechar não funciona": a causa era o `sh` abrir a porta crua com `>>` — o rawmidi do ALSA recusa `O_APPEND`
  bloqueante (EINVAL), então o laço de espera nunca abria e saía em 6 s calado. Agora abre com `>` UMA vez (`exec 3>`) e escreve no fd
  3. A porta ocupada (navegador vivo) não dá EBUSY: o `open` BLOQUEIA até soltar — o `timeout` (8 s + a animação) põe um fim. O
  self-check do `dash_server` cobre registro → `luzes_fim` → `plat.midi_despedida`; o do `plat` proíbe `>>`.
- Learn × REC ARM: no learn o REC ARM = o FADER da coluna — fader ligado = aceso fixo, livre = pisca (como todo livre). Alvo BOTÃO
  escolhido na tela = os 8 acesos sem piscar (nenhum serve). Apertar um REC ARM no learn: com alvo CONTÍNUO escolhido = liga o fader
  da coluna nele (`recLearnPress` → `midiAssign`); sem alvo = "escolha o alvo do fader" (`recPick`, também pra TROCAR o alvo de um
  fader já ligado). Clicar no VAZIO (canvas ou fora de controle) = desfaz a escolha (`learnSolta`: o alvo armado sai e o learn segue;
  o "escolha o alvo" do REC ARM fecha o learn). Hover no learn = anel branco + fundo azul no alvo sob o mouse (`learnHov`) e mãozinha.
- REC ARM fora do learn: fader COM alvo = aceso mesmo sem alterador (antes: apagado); o alterador mandando = o sinal dele; sem alvo =
  apagado. SEGURANDO: passou do `REC_SEGURA` = pisca RÁPIDO (já trocou o limite, pode soltar); soltou = volta. O toast de "solte" saiu.
- Soft takeover na troca: trocar quem manda (toque no REC ARM) ou o limite (segurar) arma `MIDI.pega` no fader; ele só volta a mexer
  quando chega a 4% do valor atual ou o CRUZA (o valor atual = o knob, o `hi` ou o `lo` da ligação). Segue a chave "soft takeover" do
  Controle (desligada = salta como antes). Sem troca nenhuma, o fader no teto/piso segue mexendo direto (aprovado: "ficou perfeito").
- Mensagens do MIDI ("tudo mais intuitivo e simples"): cada toast = UMA ideia curta, sem parênteses explicativos (`PRÓXIMA: x`,
  `fader 1 manda`, `alterador manda · fader 1 = máximo`, `passe por 40% pra pegar …`); o "solte" do segurar virou luz. A barra do learn
  ficou menor (12,5 px, 1 linha, até 640 px) e diz UMA frase — o problema (⚠) SUBSTITUI a frase em vez de somar; saíram "onde ficou
  guardado" e a lista de aparelhos; "chegou: …" fica (diagnóstico).
- LFO rápido serrilhado: "⅛ bat" É o período (1 ciclo a cada ⅛ de batida = 16 Hz a 120 BPM — já é estrobo; o motor a 60 fps tem ~4
  quadros por ciclo). As paradas ficam (estrobo é escolha válida). O que mudou é o DESENHO: LFO puro (`lfoPuro`: só o relógio, sem
  disparo/botão/segue/quantidade) acima de 3 Hz desenha a onda pela FÓRMULA (`lfoNow` no `beatPos`), com a base de tempo encolhendo pra
  ~6 ciclos na telinha; abaixo disso segue o traço das amostras do motor. REC ARM com LFO acima de 6 Hz = pisca rápido fixo (o LED e o
  SSE não acompanham).
- Cabo do OUT: DESFEITO o "OUT = sempre cabo novo" (12-05). Puxar um OUT com cabo = pega a PONTA do último cabo dele (a do OUT, como no
  VCV: leva pra outro OUT; solta no vazio = tira; Ctrl+Z volta); OUT sem cabo = cabo novo. **Shift ou Ctrl** = cabo novo sempre — o
  Shift era o "pegar" e trocou de papel; Ctrl no OUT deixou de iniciar a cópia (Ctrl+arrastar o CORPO segue copiando).
- Jack de opacidade do átomo ("debaixo da telinha compartilhando o espaço com o fader"): entendido = o jack do ALTERADOR da opacidade
  (o `cvj` do `hfader`), que ficava na coluna das entradas. Agora fica na PONTA DIREITA do fader, embaixo da tela (o mesmo lugar do
  `cj` nas linhas do mixer: imagem entra à esquerda, alterador na ponta do fader). O fader encurta 26 px; o rótulo "opac" saiu.
- Módulo ADSR (decidido, NÃO feito nesta rodada — grande: contrato + motor + card + migração; vai pro BACKLOG com esta especificação):
  um módulo da família alterador com ENTRADA de sinal (∿) e SAÍDA de sinal, que se põe NO FIO entre o alterador e o alvo. Dispara pela
  BORDA do sinal de entrada (cruzou 0,5 subindo = aperto; descendo = soltar — o mesmo comparador do OUT ½), então serve pra QUALQUER
  sinal (botão, LFO, faixa de som, envelope). Knobs: sobe · assenta · nível · cai (os do `btn_step`, reaproveitado: o gate vem da
  borda em vez do `/btn`). O fader × sinal não muda (o `lo`/`hi` seguem na LIGAÇÃO, depois do ADSR). Com ele, o BOTÃO fica só com o
  botão, segurar/disparar e "quanto"; cena antiga com ADSR no botão (`btn.a/d/s/r` fora do padrão) migra pra um ADSR no fio com esses
  valores (o botão vira gate puro: sobe/cai instantâneos).
- Textos dos módulos ("às vezes é melhor evitar a informação do que entregar algo enigmático"): regra = cada texto no card responde
  "o que isto faz / o que eu mexo"; se não responde ou repete o que já está à vista, sai. A plaqueta-resumo virou UMA palavra
  (`modWord`): BOTÃO = nada (botão, segurar/disparar e "quanto" já estão à vista); LFO = a forma ("seno"); envelope = o que dispara
  ("kick"); som = a fonte; se a palavra já está no título, nada. Número cru só no knob/fader onde se mexe; frações como músico (⅛, ¹⁄₁₆,
  1 comp — o "1/16 bat" do SEGURA virou ¹⁄₁₆). "arraste o jack até um knob" fica só com o módulo SOLTO (como já era). O inspetor/lista
  segue com o texto longo (`modShort`): lá é a descrição, não o card.
- Estilo dos rótulos: SERIGRAFIA — o texto impresso direto no painel, sem plaqueta (como em módulo de hardware), 10,5 px, sombra de 1 px;
  a cor = a tinta da pele com MAIOR contraste sobre o painel (`labelInk`; o `skinContrast` agora confere "rótulo no painel" ≥ 4,5). A
  plaqueta fica SÓ no título (o nome do módulo). Na pele padrão (Hoje) idem: texto em relevo sem a caixinha. Antes/depois fotografado
  (vapor, padrão, grafite): `design/rotulos-12-06/`.

### 2026-12-06 — módulo ADSR no fio (pedido do usuário: "faça o módulo ADSR no fio")
- O ADSR é um ALTERADOR (`~ctl`) com `mod.sinal = {modo: 'adsr', ent: <id do alterador de entrada>, adsr: {a, d, s, r}}` — assim herda tudo
  do alterador (caixa, saída ∿/½, faixa por ligação, inverter, REC ARM/fader, duplicar, apagar). O knob ligado nele guarda essa receita
  (mesmo id); o motor acha a receita da ENTRADA na pilha `~ctl` (`native._ctl_recipe`) e calcula ela mesmo que não mova knob nenhum.
  Corrente de ADSRs vale (até 4); laço é recusado no dash (`adsrLoop`) e no motor fica com o gate fechado.
- GATE = o sinal da entrada passando de ½ com a histerese do OUT ½ (abre 0,6 · fecha 0,4); `dash_data.adsr_step` = `adsrStepJs`
  (reaproveita o `btn_step` em modo segurar: sobe → assenta → nível → cai do nível de agora). Padrão: sobe ~0,1 s, assenta ~0,37 s,
  nível 70%, cai ~0,65 s.
- Entrada: jack REDONDO à esquerda (onde o envelope tem o gatilho), rótulo "entra"; o cabo vem do ∿ de qualquer alterador (soltar no
  corpo do ADSR também liga). Apertar a entrada com cabo = pega a ponta (outro ADSR/knob ou o vazio = tira). Copiar o ADSR = sem entrada.
  Apagar o alterador de entrada = o ADSR fica sem entrada (gate fechado → o knob vai pro "de").
- BOTÃO = gate puro: só o botão, segurar/disparar e "quanto" (`BTN_PADRAO` a = d = r = 0, s = 1); disparar = um pulso de 10 ms (forma =
  ADSR no fio). Cena com botão que tinha forma: `migraBotaoAdsr` (no `graphFix`, 1ª vez que abre) cria o ADSR ao lado com os a/d/s/r dele,
  passa as ligações do botão pro ADSR e o "quanto" pra faixa (hi = lo + (hi − lo) × quanto). O motor segue lendo a/d/s/r de botão velho
  (cena nunca aberta toca igual). Atalho MIDI velho num knob sobe/assenta/nível/cai do botão se perde (o id `bk:<botão>:a` sumiu).
- Na roda: família Mão, "botão" (era "envelope de botão") e "ADSR". Menu do ADSR = enquadrar · duplicar · apagar (sem "sinal": a
  receita é a entrada + os 4 knobs). Teste `t6_adsr_no_fio`; contrato `MODULES['adsr']`.

### 2026-12-08 — mesmo botão MIDI em vários alvos; marca, ▶ e inverter no vídeo (pedidos do usuário, via chat)
Pedidos: "faça ser possível selecionar o mesmo botão do midi para mais de um elemento" · "o botão vai dar play no vídeo em uma parte da
duração escolhida — algo para arrastar e escolher a parte, como a barra de progresso de um player… o botão reinicia o player a partir do
momento que foi setado · ao lado um botão de inverter sentido do vídeo, também toggle; o vídeo deve inverter da parte que está · pode
remover o botão de velocidade do vídeo".
- MIDI: o valor de uma tecla numa camada = um alvo (string) OU uma lista. Aprender uma tecla com alvo SOMA (antes trocava); cada ALVO segue
  com uma tecla só (aprender outra tira ele da velha). As camadas cena + global SOMAM (antes a cena tapava a global; aprender já tirava a
  tecla das duas, então nada muda pra mapa velho). `midiMap()` = o 1º alvo (LEDs, desenho, rótulo); `midiRun` age em todos. Tirar UM:
  menu do controle › "tirar o MIDI" (novo) ou o × de cada linha da lista. MIDI Mix desenhado mostra "+n". Apagar módulo/Ctrl+Z: a regra
  de 12-06 segue (tecla reusada no meio = o velho é esquecido). Teste `t6_midi_mesmo_botao`.
- Vídeo (fonte de vídeo/GIF animado): BARRA embaixo da tela (agulha = onde está, pelo SSE `vpos` interpolado; marca âmbar = `o.ini`,
  arrastar/clicar marca, Ctrl+clique = 0), ▶ (`POST /vid` = recomeça na marca, no sentido de agora) e ◀ inverter (`o.rev`, toggle; inverte
  do ponto em que está). Coluna ▶/◀ no lugar do knob de velocidade (SAIU: `vel` no OVERLAYS é ignorado). MIDI learn: `vini:` (cont),
  `vgo:`, `vrev:` (trig; LED = ligado). Vídeo com 🔊 ou "rebater": sem marca/inverter (toast diz por quê).
- Motor: inverter = arquivo INVERTIDO pré-renderizado (cache `~/.cache/prisma/reverso`, igual ao rebate; `reverse` segura o clipe na RAM →
  ≤ 120 s e a resolução cai com a duração, `REV_RAM` 450 MB); a 1ª vez demora (tecla pisca, a barra diz "preparando o inverso…") e
  toca pra frente enquanto isso. Buscar = ffmpeg novo com `-ss` SEM `-stream_loop` (medido: com os dois o laço volta pra lugar errado);
  no fim recomeça do 0 em laço. Medido também: sem `-ss 0` o 1º laço de todo vídeo pulava ~0,5 s (fps=30 + atraso de B-frame) — o laço
  normal agora leva `-ss 0`. Posição = quadros lidos / 30 (confere ±1 quadro com um clipe numerado). Por ARQUIVO (a mesma fonte 2× segue
  a 1ª). Teste `t6_video_marca_inverter` (substitui `t6_velocidade_da_fonte`).
- Ficou de fora (não pedido): evento ligado no ▶ (ex.: a cada kick recomeça na marca) — anotado no BACKLOG.

### 2026-12-08 — stress `estado`: o modelo estava velho; a MESCLA perdia/misturava movimentos (handoff item 2, sem perguntar)
- O `/cue {take}` 400 e o "sem PRÓXIMA" depois do `/cue {step}` eram o MODELO do stress seguindo o "GO AVANÇA" de 12-02, revogado em
  12-06 ("que não tenha próxima cena até usar o bank"; BANK que cai na NO AR = sem PRÓXIMA). O servidor (`take_cue`/`set_cue`) estava
  certo: o modelo foi acertado (GO → sem PRÓXIMA; step na NO AR → ''); o GO DUPLO segue testado no caso real (BANK + 2º GO em 0,1 s).
  Idem o stress `midi` (uma PRÓXIMA antes de cada rajada de SEND ALL, esperando o dash vê-la; GO esperado pela regra exata do GO duplo)
  e o `monkey` (clique numa cena + tremido < 8 px na MESMA cena em < 450 ms = 2 cliques = no ar, como decidido em 26/11; não é
  "arrasto"). Nenhum limite mudou.
- Com outras sementes o `estado` achou 2 defeitos REAIS da MESCLA de duas abas (servidor): (1) um knob trocado de movimento numa aba
  enquanto a outra mudava a receita do velho virava um híbrido (o `id` de um com a receita do outro) → `merge3`: dict com `id` diferente
  = OUTRO objeto, entra inteiro; (2) o mesmo movimento em dois lugares mesclava cada lugar sozinho (a aba que religou a entrada do nó
  levava a pilha pra chave nova sem base) → `dash_data.um_movimento` depois da mescla: receita por `id` = merge3 das receitas, em todo
  lugar (lo/hi/mais/pausa de cada knob ficam). E (3) as duas abas criando o 1º alterador (`~ctl`) ao mesmo tempo: uma apagava a outra →
  pilha GLOBAL (`~…`) criada nas duas mescla item a item (pilha de NÓ não: a mesma chave = nós diferentes, quem separa é o `chaves_unicas`).

### 2026-12-08 — ao fechar, TODA luz do MIDI Mix apaga (pedido do usuário: "ao fechar o prisma não está desligando todos os botões do midi")
- A despedida (`/luzes-fim` → `plat.midi_despedida`) só levava os 16 MUTE/REC ARM; o BANK ◀ ▶ (aceso = mapeado) ficava ligado. Agora
  leva `MIX_APAGA` (notas 25/26/27: BANK e SOLO), apagados desde o 1º quadro, e o script termina com tudo apagado. Registrada SEMPRE
  que há um MIDI Mix: com a animação desligada = um quadro, tudo apagado. `midiAllOff` também apaga as três. Teste `t6_luzes_fim_tudo`.

### 2026-12-08 — EVENTO no ▶ do vídeo, PAUSA, marca/inverter com 🔊 (handoff item 3, pedido: "ataque o item 3 do handoff"; decisões pelo padrão)
- EVENTO NO ▶: o cabo de evento (relógio, pad, comparador) pode terminar no ▶ de uma fonte de vídeo = `acao.tocar` (verbo novo, contrato
  `MODULES['fonte'].recebe`); o motor soma no mesmo `state['vgo']` do `POST /vid`: a cada evento o vídeo recomeça na marca. Teste de
  motor `tests/video_motor.py` (pad → o vídeo pula pra marca, sem som e com 🔊).
- PAUSA = tecla ⏸ entre o ▶ e o ◀ (`o.pausa`, toggle; MIDI learn `vpau:` com LED). Congela no quadro de agora. **Escolhido pelo padrão
  (reverter se pedido):** o ▶ apertado à MÃO/MIDI tira a pausa e toca da marca (convenção de player); o EVENTO no ▶ não tira (a pausa
  da mão manda): pausado, ele leva pra marca e MOSTRA aquele quadro (como o CUE de um CDJ).
- Vídeo com 🔊 ganhou marca, ▶, pausa e inverter: o `-ss` do ffmpeg vale pro vídeo e o som juntos (o `audio_thread` se realinha quando
  nasce um ffmpeg novo); o invertido em cache agora leva o som (`areverse`, igualado à duração do vídeo antes; chave `rev2` = os
  invertidos antigos refazem uma vez). Pausa com 🔊 = o ffmpeg morre (parado no pipe, o `-re` correria pra alcançar depois) e renasce no
  ponto. Medido (clipe com o nº do quadro no brilho): pausa parada e retomada do ponto, ▶ pausado = o quadro da marca; com 🔊 o ffmpeg
  novo leva ~0,3 s pro 1º quadro (o `-re`). REBATER segue sem nada disso (já vai e volta).
    2026-12-15 (revisao do caminho da imagem, antes do show de 18/12): CAMERA PELO NOME. A cena aponta pra 'webcam:/dev/video0' e nesta
    maquina o video0 e' a webcam do notebook; o leitor reabria sempre o mesmo caminho. Escolhido: CAM_NAME no tuning.py = {id da fonte:
    pedaco do nome} (plat.find_cam / pick_cam), resolvido em native _cam_device a CADA abertura do ffmpeg. Por fonte e nao um nome
    global: um nome global mandaria TODA fonte de camera pra C922 (a 2a camera da cena seria sequestrada e as duas brigariam pelo
    mesmo device); a identidade da fonte (_video_from_id / _chkey / chave do _ovl) fica como esta', so' o device que o ffmpeg abre
    muda. Recusado o "sem achar, vale o caminho de hoje" quando ha' nome: com a C922 fora, cair no /dev/video0 abria a webcam do
    notebook no telao e, como ela entrega frame, o leitor nunca mais procurava a C922 — camera ausente = caminho que nao abre, o
    ffmpeg morre e o backoff tenta de novo ate' ela voltar. Sem CAM_NAME pra fonte = tudo como antes. Testes: plat.py (pick_cam),
    tests/leitor.py camera_pelo_nome_args e camera_volta_com_outro_numero.
  - 2026-12-15 — "↻ reabrir" na Saida: /output com again=1 → set_output marca state['output_force'], o laco GL reabre a janela mesmo
    com output_req == out_cfg (o HDMI caiu e voltou: o pedido e' o mesmo e nada reabria). O carimbo NAO entra no output_req (nao vai
    pro tuning nem pro SSE). Recolocar sozinho quando o HDMI volta = BACKLOG (precisa vigiar o xrandr fora do laco GL). Testes:
    tests/quadros.py reabre (pedido igual nao reabre; com again reabre 1x e a imagem e' a mesma), dash_gestos t6_saida_reabrir.

### 2026-12-09 — vídeo: inverter vídeo longo, ▶ liso, lugar atual arrastável e no MIDI (handoff 12-09 itens 1–3, pedidos do usuário)
- **INVERTER EM PEDAÇOS** ("o botão de reverse não funciona": os vídeos de 3, 5 e 27 min passavam do limite de 120 s e a recusa era um
  `print`). O `reverse` do ffmpeg segura na RAM tudo o que inverte → cada pedaço de 5 s (`REV_PIECE_S`, ≤ 1280×720 = o teto das texturas
  do motor, som FLAC: o AAC deixaria um buraquinho em cada emenda) vira um arquivo, 3 de cada vez (`REV_JOBS`), A PARTIR DO PEDAÇO DO
  LUGAR ATUAL e descendo (o que o invertido toca primeiro). O invertido é uma LISTA do concat do ffmpeg (sem juntar num arquivo: não
  dobra o disco); com o pedaço do ponto pronto já toca (lista parcial, o leitor pede a continuação no fim). Cada pedaço corta os quadros
  EXATOS antes do `reverse` (sem isso saía 1 quadro a mais: 164 pedaços = 5 s de desalinho). Conferido com o nº do quadro em binário:
  os 360 quadros de um clipe de 12 s exatos de trás pra frente, emendas inclusive (`tests/medir_video.py`).
  Medido (`tests/medir_inverso.py`, vídeos reais, 1080p): 3 min → ponto em 4,8 s, tudo em 60 s, 0,15 GB; 5 min (60 fps) → 4,1 s / 87 s /
  0,19 GB; **27 min → 2,7 s / 5 min 46 s / 1,0 GB**; pico de RAM ~1,9 GB (os 3 ffmpeg). Cache > `REV_CACHE_GB` (12) apaga os mais velhos.
- **A FALHA APARECE**: `vpos[5]` = o motivo (disco sem espaço, ffmpeg que falha 3× num pedaço, duração ilegível) → o dash avisa "não deu
  pra inverter: …" e APAGA o ◀ (no servidor também); apertar de novo tenta de novo. Preparando: `vpos[3]` = % pronto (a barra mostra).
  Teste `t6_video_inverter_falha`.
- **▶ LISO** ("dá uma pequena travada"): PRONTIDÃO = um 2º ffmpeg já parado na marca (no sentido de agora) com o 1º quadro na mão; o ▶
  só troca de leitor e nasce a próxima. Nasce 0,3 s depois da marca parar (arrastando a marca não nasce um por passo). Quem cria o ffmpeg
  é o LEITOR (thread longa): nascido numa thread curta, o `--pdeathsig` matava a prontidão logo depois do 1º quadro (achado medindo:
  2–3 quadros e um buraco de ~140 ms). **Só sem 🔊** — com som o `-re` correria pra alcançar o tempo parado no pipe; o vídeo com 🔊 segue
  como antes (busca a cada ▶).
- **LUGAR ATUAL** ("integrar o MIDI com o ponto de partida e o lugar atual; o ponto atual manipulável arrastando"). Perguntado ao
  usuário: arrastando, o vídeo **segue tocando dali** (pausado segue pausado, no quadro novo); na barra, **pegar a agulha = o lugar**
  (~10 px de tolerância; o resto da barra = a marca, como antes; na bandeirinha da marca, a marca); knob MIDI **absoluto com pegada**
  (`vpos:`; no MIDI learn, clicar na agulha arma o lugar, no resto da barra a marca). `POST /vid {file, t}` → `state['vseek']`; até
  10 pedidos/s + o último ao soltar; buscas seguidas esperam o 1º quadro da anterior (senão, arrastando, nenhuma mostrava quadro).
  A agulha segue a mão na hora (`VSEEK`). Teste `t6_video_lugar_atual`.

### 2026-12-15 — atraso câmera → saída: o quadro começa o mais tarde possível (pedido do usuário: "como podemos diminuir esse delay? nem que precisemos mudar muitas coisas na estrutura")
- **QUADRO TARDE** (`VSYNC`, `late_start`, `late_margin` no native). Antes: o quadro começava num prazo do relógio sem relação com o
  vblank e a troca ia pra fila do driver. Agora: vsync pedido na janela (escondida = sem), período do vblank medido ao abrir
  (`_vblank_period`: 14 trocas de preto, ~0,2 s), `glFinish` antes da troca (trabalho = CPU + GPU) e depois dela (= o vblank, nada na
  fila), e o próximo quadro só começa p90 do trabalho + folga antes do próximo vblank. A FOLGA SE AJUSTA: com 2 ms fixos o compositor
  do Cinnamon fazia 6% dos quadros perderem o vblank (o prazo é dele, alguns ms antes e variando) → +1,5 ms por quadro perdido,
  −0,002 ms por quadro bom (assentou em ~4 ms; 1 perdido em ~650). O fps pedido vira um número INTEIRO de vblanks (60 Hz: 24 → 30 fps;
  75 Hz com 60 → 75). Sem vsync (troca não espera: média < 0,25 ms) = o ritmo pelo relógio de antes. `tuning.QUADRO_TARDE = 0` desliga
  (vale na hora; o vsync pedido fica).
- **Medido** (webcam a 20 fps na saída, janela 1280×720 visível, `PRISMA_LAT=60`, mesma árvore, 2 rodadas de cada): VOLTA (quadro no
  leitor → tela) **25,1 → 17,5 ms** de média, pior **34 → 25 ms**; a parte "laço pegou → tela" 16,5 → 8,7 ms; 60 fps nos dois.
- **Medidor consertado**: no modo só-volta ele dormia 50–150 ms e media o quadro que JÁ estava no leitor (chegado até 1 quadro da
  câmera antes) → a "volta" saía com +20 ms de média. Agora espera um quadro novo.
- **Caminho rápido da câmera (cv2 lendo o v4l2 direto, sem ffmpeg) DESCARTADO pelo número**: medido nesta webcam, kernel → RGB pronto =
  6,7 ms no cv2 contra 8,6 ms no ffmpeg + pipe (2 rodadas cada, `-timestamps abs`). ~2 ms não pagam trocar o leitor da câmera (backoff,
  vigia, `CAM_NAME`, preset, Windows) a 3 dias do show.
- Achados fora do código: a webcam de testes (GENERAL WEBCAM) só faz 30 fps e cai pra ~20 no escuro (exposição automática, sem
  controle); a C922 do show sai do automático pelo `CAM_PRESET` (60 fps). O Cinnamon compõe até a tela cheia
  (`org.cinnamon.muffin unredirect-fullscreen-windows false`): ligar tira mais ~1 quadro (não mexido: é do sistema).

### 2026-12-16 — uma fonte = um arquivo (pedido: "no source da pra selecionar mais de um video, não quero isso, agora o source sera sempre um unico vídeo")
- SAÍRAM: a bandeja de cartuchos (`o.tray`), a tecla ▶▶, o verbo de evento `proximo`, o `/grid src_next`, e o POOL de vídeos quentes
  (`VIDEO_POOL`/`VIDEO_POOL_MAX`: a chave num `tuning.py` antigo não é mais lida). FICOU: "trocar a fonte ▾" (`srcPick` → `src_set`).
- **Cena antiga com bandeja** (decidido pelo padrão): ao normalizar fica o arquivo que tocava; a lista é largada. Nenhum arquivo é
  apagado (seguem em Equipamento › Arquivos). Evento ligado no ▶▶ e tecla MIDI `src:` saem junto.
- **A troca não passa pelo preto**: o último quadro do arquivo antigo fica até o 1º do novo (`_ponte_frame`, até `PONTE_S` = 3 s).
- **Medido** (`tests/medir_atraso.py`, 2 rodadas): só a câmera no ar, com 3 vídeos na bandeja: ffmpeg **116% → 0,1%** de CPU, motor 52 → 40%,
  tremido do quadro 1,2 → 0,4 ms. O CUSTO, aceito: a troca leva 10,8 → 287,8 ms (antes o vídeo já estava aberto, gastando CPU).
- Reverter: o commit "uma fonte = um arquivo" no branch `refatora-atraso`.

### 2026-12-16 — menos atraso e menos CPU (pedido: "diminua o delay e crie eficiencia para execução"); números em `design/refatora/MEDIDAS.md`
- **Som em blocos de 20 ms** (`parec --latency-msec`, era 50). Menos que isso não ganha: o bloco do PipeWire (~21 ms) é o piso.
- **Suavização dos knobs: `PARAM_SMOOTH_MS` = o tempo até CHEGAR**, como o comentário do `tuning.py` sempre disse (era usado como constante
  de tempo: 80 ms viravam ~240). O knob fica mais "duro"; quem quiser o deslize de antes põe `PARAM_SMOOTH_MS = 240`.
- **Painel: o 1º movimento sai na hora** (`aoVivo`; esperava 40 ms) e os seguintes a cada 25 ms (era 40).
- **Vídeo decodifica por vdpau, depois cuda, PELO NOME** (era `-hwaccel auto`, que no AV1 caía na CPU). O teste passou a exigir quadro vindo da
  placa: o vdpau num h264 4:4:4 dá erro e mesmo assim sai com código 0. O sucesso vale pelo FORMATO e é aquecido ao abrir. RISCO não testado:
  trocar de terminal (Ctrl+Alt+F) pode derrubar o vdpau; o vigia reabriria em até 8 s. Reverter: tirar `'vdpau'` da lista em `plat.hw_decode`.
- **`__GL_YIELD=USLEEP`**: a espera do QUADRO TARDE (`glFinish`) girava em falso no driver da NVIDIA. Só nela; outras placas ignoram.
- **TENTADO e revertido, sem ganho no número**: pipe de 1 MB entre ffmpeg e motor; `sys.setswitchinterval(1 ms)`.
- **Ordem das fases** (pelo padrão): o pedido do atraso passou na frente; a pesquisa ampla (fase 0) e o plano (fase 2) vêm depois.

### 2026-12-16 — som espiado entre os blocos e a PRÓXIMA cena já aberta (decidido pelo padrão, reverter se pedido); números em `design/refatora/MEDIDAS.md`
- **A análise continua em blocos de 1024**; entre eles, uma ESPIADA na janela mais nova adianta o kick e os níveis que sobem. Trocar o bloco por
  um menor foi descartado na simulação: o mesmo bumbo contava mais vezes e o BPM, a seção e os decaimentos teriam de mudar. Com os blocos
  inteiros, o resultado é idêntico ao de antes (música real: 2.583 blocos, 25 sinais, diferença 0).
- **A espiada do kick pede 10% a mais de grave** (`ESPIA_MARGEM = 1.1`): sem isso um rock ao vivo contava 25% mais batidas; com ela, até 4% em 6 músicas.
- **O que a espiada adiantou desce no ritmo da faixa**: caindo no bloco seguinte, o agudo tremia.
- **PRÓXIMA cena**: os vídeos dela abrem depois de 0,25 s marcada (o BANK passando por várias não abre todos) e param no 1º quadro. O vídeo entra
  no GO do começo. Vale também pra troca que espera a batida (`SCENE_QUANT`).
- **Câmera e vídeo com 🔊 da PRÓXIMA NÃO abrem antes**: câmera parada não existe (gastaria CPU e USB), e o 🔊 usa outro ffmpeg, com o pipe do som.
- Reverter: `git revert` de `e4725eb` (kick), `0270b77` (níveis), `1039987` (PRÓXIMA), do mais novo pro mais velho.

### 2026-12-17 — um bumbo conta UMA batida (pedido)
- O contador de batidas (evento `kick`, `u_beats`) subia em todo bloco com o grave alto: um bumbo valia de 2 a 4. Agora conta só o ATAQUE
  (`Kick._nova`): passados 4 blocos (93 ms) da última contada (`KICK_REFRATARIO`) e com o grave tendo caído e voltado a subir 50% (`KICK_REPIQUE`).
- **O resto não muda**: o pulso (`u_kick`), o BPM, a seção e os ataques saem idênticos bloco a bloco. Por isso o pulso não tem mais "1 por batida"
  obrigatório: num grave que treme ele pode voltar a 1.0 sem contar.
- **Efeito nas cenas**: o que anda por kick (contador, "a cada 4 bumbos", trocar de fonte, `Crescendo.frag`) fica de 2 a 4 vezes mais lento que
  antes. Cena ajustada pela contagem velha pode precisar de outro número.
- Limite: dois bumbos a menos de 93 ms contam como um. O bumbo que o detector já não pegava (baixo muito forte por baixo) segue sem contar.

### 2026-12-17 — MIDI: a luz que seguia acesa e a marca feia (pedidos)
- "removi uma conexão de um botão midi mas seguiu aceso": o módulo BOTÃO, os knobs dos envelopes e os controles do vídeo eram guardados como
  mapa GLOBAL; sem o módulo na cena a luz ficava acesa. Agora tudo que mora num módulo é DA CENA (`midiLayer`) e sai com ele (`midiPoda`).
  Mapa global antigo: só acende e só manda na cena que tem o módulo (`midiMapAll`); não é apagado, porque pode ser de outra cena.
  Troca: copiar uma cena não leva o mapa do BOTÃO, como já era com os knobs.
- "a marcação de botão que está no midi é muito feia": a bolinha saía cortada no BLACKOUT e ia pro canto da janela no TAP; no learn o selo se
  repetia em cada tecla de uma escolha e tampava os nomes. Agora: contorno azul na forma do controle, UM por controle, com UM selo da peça
  (`midiAlvos`/`learnMarks`/`farMidi`). O BOTÃO, os envelopes e a MÃO ganharam a marca. Teste `t6_midi_botao_da_cena`.

### 2026-12-17 — detector de tempo novo e o show neste PC (decidido pelo padrão, reverter se pedido); números em `design/refatora/MEDIDAS.md`
- **O BPM só troca se outro for 15% melhor por 4 s seguidos.** Custo: numa música nova o BPM velho segue por 7 a 10 s (antes, quando acertava, eram 3 a 4). Antes trocava à toa.
- **A fase desliza, no máximo 20% da velocidade, e nunca anda pra trás.** Andando pra trás, o mesmo compasso disparava duas vezes.
- **Confiança baixa depois de firmar = o relógio segue no que estava** (`Tempo.CONF = 0.42`, medido em 6 músicas e chiado). Num trecho sem
  ritmo ele vira metrônomo em vez de procurar.
- **O "1" e o TAP postos à mão mandam**: o automático só faz o ajuste fino da fase, até trocar de BPM ou voltar pro automático.
- **Dobro e metade contam como acerto por enquanto**: escolher entre eles é a etapa 3.
- **`show.sh --app`**: o show é neste PC, onde o repo está no branch da refatoração; sem `--app` o script abriria esse código e as cenas do repo.
- Reverter o detector: `git revert` do commit dele (só `ritmo.py` e o script de medida).

### 2026-12-17 — o "1", o dobro/metade e o contratempo por um MOLDE (decidido pelo padrão, reverter se pedido)
- **Um molde de 82 números em vez de regras ou rede neural** (`ritmo.Tempo.MOLDE`): quanto bumbo, caixa, prato e troca de acorde costumam cair em
  cada semicolcheia. A mesma nota decide andamento, contratempo e "1". Sem dependência nova; treino e prova em `tests/tempo_banco/`.
- **Bateristas separados**: 4 pro treino e pros ajustes, 6 só pra conferência final. Ajustar olhando a prova estraga a medida.
- **`conf` mudou de sentido**: agora é a chance de a batida estar certa (a tela mostra esse número). `conf1` = idem pro "1", ainda sem tela.
- **O "1" mora no `p0`**: compasso, frase, seção, grade "compasso" e `u_bar` contam a partir dele. `pos()` (batidas) não salta quando ele muda.
- **LFO e envelope de mais de 1 batida deslizam até o "1" corrigido** (`lfo_pos`, no máximo 20% da velocidade); os de até 1 batida nem mexem. Motivo:
  a queixa "pq o lfo buga tanto?", de 06/12.
- **O "1" só anda pra frente** (p0 + 1, 2 ou 3): assim o contador de compasso nunca dispara por causa da correção.
- O que segue a decisão de antes: o "1" e o TAP postos à mão mandam.

### 2026-12-17 — sem tempo firme, o que espera a batida vai no bumbo (decidido pelo padrão, reverter se pedido); números em `design/refatora/MEDIDAS.md`
- **"Tem tempo"** (`Tempo.tem`) = a confiança com folga: entra em 90%, sai abaixo de 60% por 3 segundos, e só entra com 8 ataques na janela de
  10 s. O posto à mão (TAP, ×2, ÷2) vale sempre. Uma pausa de até 10 s não derruba.
- **Sem tempo**, a GRADE e a troca de cena (na batida, no compasso ou na frase) vão no próximo bumbo, ou em 1 s se ele não vier
  (`SEM_TEMPO_S`). Antes obedeciam a um relógio que podia estar chutando: até 16 s de espera por uma frase que não existia.
- **Custo**: com o som parado desde a abertura a troca era na hora; agora leva 1 s (com a grade ligada). Shift segue na hora.
- **A tela avisa apagando**: sem tempo firme, o visor da barra mostra "—" no lugar do BPM e apaga os pontos da batida e a frase (a seção fica: ela vem
  da energia). O número e a confiança seguem no painel do tempo. Sem texto novo na barra.
- **O TAP saiu da barra** (pedido: "o TAP não é útil"): está no painel do visor, junto de ×2, ÷2 e "1", e em Equipamento › Entrada. O alvo do MIDI é o
  mesmo: o mapa de antes segue valendo, com tudo fechado. Aprender tecla nova: learn aberto, clicar no visor e no TAP.
- **O que NÃO mudou**: LFO, envelopes e eventos de relógio seguem no relógio mesmo sem tempo firme (parar os movimentos seria pior que andar fora).

### 2026-12-17 — caixa, chimbal e golpe também espiados entre os blocos (decidido pelo padrão, reverter se pedido); números em `design/refatora/MEDIDAS.md`
- **O bloco segue mandando**: a espiada compara a janela mais nova com o último bloco, com a média e o pico congelados. Quando ela conta, o bloco
  seguinte não conta de novo e assume a hora da batida (o intervalo mínimo entre duas segue o de antes).
- **Margem de 75%** (`ESPIA_ATAQUE = 1.75`; a do kick é 10%): sem ela a caixa repetia ~20% mais a mesma pancada. Com 1,5 o ganho era 0,9 ms maior
  e as repetições, o dobro.
- **Efeito colateral aceito**: cerca de 1% de pancadas fracas que o bloco perdia agora contam.
- Vídeo com 🔊 segue só nos blocos, como o kick.

### 2026-12-17 — Equipamento novo: desenho APROVADO pelo usuário em 17/12, com as respostas padrão (código feito no mesmo dia, 7 commits); inventário em `design/refatora/EQUIPAMENTO.md`
Antes × depois e protótipo clicável: `design/refatora/equipamento/index.html`. Escolhas feitas pelo padrão:
- **Lista à esquerda no lugar das 6 abas**, cada linha com uma luz e uma frase (pronto, falta algo, não funciona, não usa). Saída e Telão viram uma
  página só; Controle se divide em MIDI e Teclas; Câmera é página nova.
- **O que se mexe pouco fica fechado e mostra o valor de agora.** Renomear e apagar só na peça escolhida.
- **Arquivos**: efeitos em peças por família, com o pictograma da roda e busca; os 39 clássicos fechados no fim (15 aparecem em cena ou pilha guardada).
- **Lugar** junta casa e perfil de som. `CASAS` e `AUDIO_PERFIS` antigos continuam lidos.
- **Saem da tela** (a chave gravada segue valendo): análise de imagem, canais por instrumento, tempo e tom repetidos, ajustes gerais de
  grave/médio/agudo, "proteção ligada", calibração repetida por tela, gráfico de fps e tabela técnica, "recarregar".

### 2026-12-17 — um arquivo com todas as cenas (pedido; o que ficou em aberto foi decidido pelo padrão, reverter se pedido)
- **É CÓPIA**, não o documento do show: as cenas vivas seguem no `tuning.py`. Sem resposta à pergunta do `BACKLOG.md`, vale o que não arrisca nada.
- **Lugar na tela**: 4ª ficha de Equipamento › Arquivos ("Cenas"), e o botão "arquivo" embaixo da lista de cenas leva até lá.
- **`.prisma` = zip**: cenas na ordem, efeitos e transições usados, itens da mídia, mapas MIDI (moram no navegador: vão e voltam no pedido) e, marcado por
  padrão, os vídeos e imagens. Nunca: `CAM_NAME`, `SCREENS`, `PIXEL_MAP`, `SILENCIO`, `LUGARES`, master. A cena que usa câmera guarda o endereço dela.
- **Somar** = no fim da lista, o ar não muda; o mapa MIDI geral daqui fica, o de cada cena vem junto. **Trocar** = só as do arquivo, com confirmação; o
  mapa MIDI geral do arquivo entra se ele tiver um; o painel recarrega (o desfazer de cada cena recomeça).
- **Antes de abrir**, cópia automática em `cenas/copias/` (as 20 últimas): um `.prisma` sem vídeos + o `tuning.py` inteiro.
- **Nada é sobrescrito**: mesmo nome e outro conteúdo = entra com número no nome e a cena aponta pra ele. Efeito que veio com o app e mudou de versão =
  fica o daqui; efeito editado pela pessoa = entra com outro nome (`.entregue.json` diz qual é qual; rodando do repositório não dá pra saber).

### 2026-12-17 — a entrega no app saiu antes do show (decisão dele: "esqueça a ideia de depois de 19/12, é pra fazer tudo agora")
- O app recebeu o branch inteiro às 19h30, fechado, com as 5 cenas ensaiadas em cópia. Volta: `~/prisma-backup/2026-12-17-antes-da-entrega/VOLTAR.sh`.
- Fechamento da refatoração: pesquisa de síntese visual feita (`design/refatora/PESQUISA.md`), nenhum átomo dela construído: são três caminhos de tamanho
  muito diferente, e quem escolhe é ele. Saiu a dica errada do GO; "Conferido" sem resposta do motor não mostra mais um ✓ vazio.

### 2026-12-17 — 13 transições de cena, em 4 famílias (etapa 7; decidido pelo padrão, reverter se pedido)
- Novas: luz (Simples); íris, persiana, relógio (Cortina); empurrar, mergulho, redemoinho (Movimento); blocos, tinta, falha (Desmanchar).
- **A escolha não é uma lista**: no menu da cena aparecem as 4 famílias (com os nomes embaixo) e cada uma abre as dela; em Arquivos › Transições, peças
  animadas por família. Cada `.glsl` diz a família e a frase dele (`// cat:`, 1ª linha de comentário, `// nome:` com acento). Sem `cat` = "Outras".
- **Regra de toda transição** (`tests/transicoes.py`): no começo é exatamente a cena que sai, no fim exatamente a que entra, e não pisca (ela passa DEPOIS
  do anti-estrobo: ninguém a filtra). A `wipe` antiga dava um pulo de 6% da tela nas duas pontas: consertada.
- Todas são compiladas na abertura do app: compilar leva 4 a 40 ms, e na hora da troca isso era quadro perdido.
- Defeito achado no caminho: o botão "arquivo" da lista de cenas deixava a lista aberta por cima da página, e o clique no nome escolhia uma cena.

### 2026-12-17 — cabo do IN até um OUT (bug: "além de não conectar ele desconecta o IN")
- A ponta pega de um IN com cabo, solta num OUT, liga esse OUT naquele IN. Antes caía no corpo do módulo e o cabo ia pra entrada dele. Soltar no corpo
  ou noutro IN segue mudando o cabo de lugar; no vazio, tira. Cabo novo de um OUT solto noutro OUT não faz nada.

### 2026-12-17 — cabo do alterador com Shift: só o knob em que parou (bug: "às vezes ao ligar um gatilho num knob ele liga em vários")
- Arrastar com Shift ligava todo knob no caminho, mesmo de raspão. Agora entra o knob em que o cabo fica 300 ms parado, mais o do fim. Clique a clique
  com Shift não mudou. Sem Shift, 144 ligações testadas (inclusive nas cenas gravadas) deram sempre um knob só.
- Ligar num ADSR segue movendo tudo o que o ADSR já move: é a entrada dele.

### 2026-12-17 — frequência em Hz (pedido: "todas as frequências são baseadas em compasso; não é possível fazer baseada em frequência mesmo?")
- Tecla **bat | Hz** ao lado do knob FREQUÊNCIA (LFOs, acaso, gatilho ao acaso, envelope de batida/compasso). Em Hz o relógio é o segundo: o BPM não entra.
- Decidido pelo padrão (reverter se pedido): alterador novo continua nascendo em batidas; o knob anda em 40 paradas redondas de 0,05 a 15 Hz (valor exato
  no popover, 0,02 a 15); trocar a unidade mantém a velocidade e a onda; 2 cliques em Hz = 1 Hz. O teto é 15 porque a tela tem 60 quadros por segundo.

### 2026-12-17 — gatilho ao acaso (pedido: "dispara um sinal quadrado completo toda vez aleatoriamente, não que fique variando de nível")
- Alterador novo (forma `gat`), ao lado do `acaso`, que ficou como era: as cenas que o usam não mudam. O `acaso` sorteia um NÍVEL por ciclo, então o
  comparador (½) e o ADSR só viam disparo quando o nível cruzava a metade; o gatilho vai sempre de 0 a 1 e volta a 0 dentro do ciclo.
- Decidido pelo padrão (reverter se pedido): cai no ritmo (começo do ciclo, 1 batida; muda na FREQUÊNCIA), 40% de chance por ciclo, pulso de meio ciclo,
  e depois de 3 ciclos calados o próximo dispara sempre.

### 2026-12-17 — fundo da imagem: sem, claro ou escuro (pedido: "um botão para decidir se quero fundo preenchido ou não, claro ou escuro, na fonte")
- UMA tecla no módulo da fonte, ao lado do trocar, que anda sem → claro → escuro (`OVERLAYS[].fundo`). Dividiu a linha que já existia: o módulo não cresceu,
  nenhuma cena arrumada saiu do lugar. Vale para toda imagem, não só SVG (os logos são PNG para o motor); vídeo e câmera não têm.
- É de cada fonte em cada cena, não do arquivo: o mesmo logo pode ser claro numa cena e vazado em outra.
- Claro = branco puro, escuro = preto puro, cobrindo o quadro inteiro (as margens do encaixe também). Cor à escolha não foi pedida.
- O motor prepara as duas versões quando lê a imagem (+0,2 s por logo na abertura, fora do laço): trocar ao vivo não custa quadro. A cor é multiplicada
  pelo alfa antes de reduzir, senão sobrava um contorno escuro no branco.
- Fundo pintado DENTRO do desenho não sai: para o motor é desenho.

### 2026-12-17 — SVG, Multiplicar e Espelho duplo (pedidos; detalhes decididos pelo padrão, reverter se pedido)
- **SVG** vira PNG no próprio painel, ao enviar (2560 px no lado maior, transparente): o navegador já sabe desenhar SVG, igual no Linux e no Windows, e o
  motor não ganha dependência. Entra ENCAIXADO (`fit=fit`), porque logo esticado é defeito. SVG animado fica parado.
- **Multiplicar**: `quantos` 1 a 12 por lado, sempre a imagem inteira em cada casa; nasce parado (`velocidade` 0); no máximo, 1 altura de tela por segundo.
  O caminho é somado pelo motor (`// anda:`): mudar ângulo ou velocidade não dá salto.
  `distancia` (pedido): 0 = coladas; abrindo, cada cópia ENCOLHE na casa dela (a grade não muda de número nem emenda errado andando), vão transparente.
  Com ele são 4 knobs: o par do `anda` passou a contar como um no limite de 3.
- **Espelho duplo** é um átomo novo: o `Espelhar` (cada lado com metade da imagem) ficou como era, pra não mudar cena antiga. Padrão = proporção certa,
  cortando as laterais; `inteira` aperta a imagem toda em cada lado.

### 2026-12-17 — mais fontes = um mixer antes dos efeitos (pedido: "uma fonte é um arquivo só; se eu quiser mais fontes, ligo uma por uma num mixer")
- Saiu o resto morto da bandeja no `dash5.html`. Conferido: a SAÍDA já aceita UMA entrada (cabo novo troca) e cena antiga com várias vira mixer sozinha
  (`outOneInput`); não há outra porta que junte fontes sem mixer. O átomo com entrada B continua (é efeito que lê duas imagens).
- **Caminho curto** (decidido pelo padrão, reverter se pedido): cabo puxado de uma ENTRADA vazia e solto no vazio abre a lista, e o que nascer já entra
  nela (antes não fazia nada); num mixer, a lista abre nas Fontes. Fonte da lista solta em cima de um mixer entra no 1º jack livre. Um Ctrl+Z desfaz os dois.

### 2026-12-17 — Equipamento novo: escolhas do código (decididas pelo padrão, reverter se pedido); commits "equipamento 1/7" a "7/7"
- **Vermelho só pro que não funciona**: telão escolhido que sumiu, som que parou, câmera escolhida ausente. "Medir silêncio", "telão novo" e "a tela vai
  apagar" são amarelos. O que não se usa (sem luzes, sem controlador) fica apagado.
- **"A tela vai apagar?" é medido** (`plat.tela_apaga`: tempos da sessão, do X e se alguém está inibindo). "Segurar acesa" (`plat.segura_acesa`) vale
  enquanto o PRISMA está aberto e não muda a configuração do sistema. Fora do Linux com Cinnamon/GNOME a linha não aparece.
- **Escolher um monitor = tela cheia nele.** Com painéis no sinal, o sinal passa a ter o tamanho dele. O botão "pixel map" saiu: pôr ou tirar um painel
  do sinal liga e desliga; um mapa gravado desligado fica desligado, com aviso e botão.
- **"Proteção ligada" gravada em 0** abre com anti-estrobo e teto desligados; ligar um não traz o outro.
- **Transição**: o clique escolhe a padrão; apagar a padrão devolve a de antes. A peça roda o `.glsl` de verdade (WebGL).
- **Lugar não guarda master, efeitos nem teste**: abrir um lugar não apaga nem acende a tela. Se o monitor ou a entrada de som dele não estão
  ligados, o resto abre e um aviso diz o que faltou.
- **MIDI**: "trocar" tira o alvo antigo; "+ outro" soma (a regra de 12-08). Fixos e automáticos não oferecem nada.
- **A análise da imagem que sai foi removida do motor** (`OUT_ANALYSIS_ENABLED` é ignorado): nada usava, e rodava com o painel aberto.
- **Defeitos velhos consertados**: os 5 medidores do Som nunca apareciam (barra sem altura); a lista de mapas MIDI herdava o tracejado da máscara.

### 2026-12-18 — MIDI: a marca de quem está ligado aparece SEMPRE (pedido: "queria uma forma de identificar quais os elementos estão linkados no midi")
- Antes: só com o learn aberto ou de longe (zoom < 42%). Agora, também de perto: contorno azul fino no controle + o selo da peça (coluna e
  knob/fader/botão), menor e na borda de BAIXO, porque em cima tampava o nome do knob. No learn segue como era. Teste `t6_midi_marca_sempre`.

### 2026-12-18 — troca de cena: a que sai segue inteira, a que entra nasce pronta (pedido: "fica tudo preto", "as coisas estão erradas e se ajeitam")
- **Defeito**: só a cena no ar guardava as saídas dos módulos (`tap_tex`, marcas). No GO, a que saía perdia a fonte de todo módulo que lê outro e virava
  preto no 1º quadro: nenhuma transição tinha o que misturar. Agora ela leva as texturas (`grafo_passa`), os movimentos e os gatilhos dela (`mix_fora`).
- **Saiu o MORPH de 22/10**: camadas subiam de 0% e knobs vinham dos valores da outra cena durante a transição inteira. Cena nova nasce nos valores
  dela (`entra`); ADSR com o gate já aberto nasce assentado.
- A transição só começa a andar quando as fontes novas têm imagem (`TRANS_ESPERA_S`, no máximo 1,5 s): até lá a antiga segue inteira.
- **As 13 transições redesenhadas** (pedido: "muito secas"): borda larga, mistura em luz linear, começo e fim devagar, imagens que andam de leve. Os tempos
  próprios subiram (0,9 a 1,8 s); com a duração em batidas, valem as batidas.
- `tests/transicoes_motor.py` usa cenas com módulos encadeados e duas sondas (só a que sai, só a que entra): falha no motor de antes.

### 2026-12-18 — a cena volta como foi deixada (pedido: "ao mudar de cena muitas vezes as coisas não estão como eu deixei")
- **Defeito 1**: a troca não gravava a cena que saía. Fader do MIDI, roda e teclado só gravam 0,3 s depois de parar; trocar antes disso perdia a última
  mexida. Agora a cena que sai é fotografada no instante da troca (`_persist['sai']`) e vai pro disco junto com a troca.
- **Defeito 2**: logo depois da troca o painel podia ficar até 1 s com os módulos da cena velha, achando que eram os da nova; mexer nesse meio gravava
  a cena velha POR CIMA da nova. Agora ele só aceita mexer depois de receber a mesa nova (`mesaCena`), e o servidor a repete por 0,5 s.
- **Continua igual**: o que um evento da música muda (desligar módulo, trocar fonte) fica gravado na cena, e os faders M1–M4, o master e a
  calibração do telão são do show, não da cena. Teste `t6_cena_fica_como_deixei`.

### 2026-12-18 — pegada (soft takeover) na troca de cena (pedido: "quando trocar de cena quero soft switch também para ativar o knob ou fader do midi")
- Trocou a cena = TODO knob/fader do MIDI fica solto; cada alvo só anda quando o físico chega a 4% do valor da cena nova ou o cruza. Se o físico já
  está no valor, segue direto. Segue a chave "soft takeover" do Controle.
- **O que pulava**: (1) voltar pra uma cena que ficou como o fader a deixou, depois de mexer esse fader em outra cena (o painel achava que ele ainda
  mandava); (2) o teto/piso, quando o alterador manda, não tinha pegada na troca.
- Entre a troca e a chegada da mesa nova (até ~0,5 s), o fader de módulo não mexe em nada: mexeria na cena velha.
- Botões e encoders não mudam. Teste `t6_midi_pega_na_troca_de_cena`.

### 2026-12-18 — reabrir = tudo como estava (pedido: "lembre-se que tudo deve manter as configurações que estavam ao reabrir")
- **Passou a voltar**: o monitor, a tela cheia e o tamanho da saída (`SAIDA`); a entrada de som (`SOM_ENTRADA`); "segurar acesa" (`TELA_ACESA`); e o
  brilho de antes do BLACKOUT e dos EFEITOS 0% (reabrir no BLACKOUT e soltar voltava em 100%).
- **Monitor ou entrada fora do cabo**: abre numa janela comum / com o som do sistema; o guardado fica e volta na próxima abertura. Em tela cheia sem o
  monitor, a imagem cairia em cima do painel.
- A linha de comando (`show.sh --monitor`, `--audio`) manda no guardado e não grava por cima.
- **Não voltam, pelo padrão**: congelar movimentos (socorro), o BPM do TAP (é da música que tocava) e a PRÓXIMA marcada.
- Testes `tests/reabrir_motor.py` e `t6_reabrir_no_blackout`.

### 2026-12-18 — 8 efeitos novos (pedido: "faça efeitos novos")
- Linhas (o Rutt/Etra da pesquisa), Meio-tom, Vitral, Vidro canelado, Torcer, Infinito, Raios, Escorrer. Escolhidos por não repetirem os que havia.
- **Infinito** não tem velocidade própria: a `fase` fecha igual em 0 e 1, e quem anda é um movimento no knob.
- **Linhas** nasce com fundo preto: colorida por cima da própria imagem, quase não aparecia.
- Linha fina (Linhas, Vitral) é desenhada pela área que cobre do pixel: a mesma em qualquer resolução, sem cintilar.

### 2026-12-18 — girar sem fim (pedido: "o girar do polar com algum modulador seja capaz de girar infinito, ao invés de no máximo -100 e 100")
- Tecla **∞** na linha da ligação, ao lado da ↗/↘: o sinal vira velocidade e o motor soma, com qualquer alterador (LFO, som, botão, ADSR).
- **A faixa é a velocidade** (inteira = 1 volta/s) e a ↗/↘ é o lado: nenhum controle novo além da tecla. Sinal em zero = para onde está, não volta.
- Nasce apagada: ligar um alterador continua sendo vai e volta, e as cenas prontas não mudam.
- Só em knob que fecha a volta, declarado no átomo (`// volta: giro`). Por ora só o Polar.
- Testes `tests/gira_motor.py` e `t6_sem_fim`.

### 2026-12-18 — o fader do módulo é a força (pedido: "vamos mudar opacidade por força nos módulos que têm essa propriedade")
- **Menos em quem só mexe em luz ou cor** (Brilhar: "nesse não fazia sentido trocar"; depois, com o ok do usuário, Raios, Vinheta, Grão, Afiar,
  Paleta, Tingir, Níveis e Limiar): não há movimento pra parar, e com o som na força o fader ficava preso. `// fader: opacidade` no átomo.
- Por quê (palavras do usuário): "faz o movimento parar ao invés de sumir".
- **Regra**: filtro cujo principal é a `forca`, com 0 = nada, que entorta ou move a imagem (11 efeitos hoje). O knob da força sai da fileira: o fader é ele, com o nome escrito.
- **Seguem com a opacidade**: quem desenha ou gera (Linhas, Fluido, Reação, Movimento: força 0 ainda pinta) e o Torcer (força de dois lados: o "nada"
  fica no meio, e nos faders o "nada" é à esquerda).
- **Cena antiga não muda de imagem**: opacidade fora de 100%, com alterador ou com atalho MIDI aparece como knob; em 100% e solta, some. Não
  converti opacidade em força porque num efeito de forma as duas dão imagens diferentes (o Polar a 88% é um fantasma da imagem original).
- O motor não mudou. Teste `t6_forca_no_fader`.

### 2026-12-18 — o "disparar" do botão sai inteiro (pedido: "o disparar não funciona direito, meio que não sai quase nada")
- O pulso era de 10 ms, menos que um quadro (16,7 ms): o botão chegava a 11%, o knob andava 5% e um ADSR no fio nunca abria.
- **Agora dura 0,12 s** (`BTN_PULSO`, no motor e no dash): com a suavização dos knobs (80 ms) o knob chega a 98%. Mais longo = ADSR no fio.
- Botão antigo com forma própria mais longa que isso não muda.

### 2026-12-18 — mais 8 efeitos (pedido: "faça mais efeitos")
- Letras, Pintura, TV de tubo, Falha, Espelho quebrado, Bolha, Virar, Fractal. Escolhidos por fazerem o que nenhuma combinação dos outros faz.
- **Virar e Fractal** fecham a volta (`// volta: giro`): são os primeiros depois do Polar com a tecla ∞.
- **Falha** sorteia 10 vezes por segundo, sem knob de rapidez: o ritmo vem de um alterador na força.
- **Letras** leva um fundo fraco da própria cor: só com as letras, a imagem escurecia demais.
- **Bolha** tem a força de dois lados (incha | murcha), então o fader dela é a opacidade, como no Torcer.

### 2026-12-18 — a lista de disponíveis da cena saiu (pedido: "acabou de desconfigurar uma cena sozinha, isso nunca deve acontecer")
- Cada cena guardava uma lista do que estava disponível (`pool`), resto da bandeja antiga. Nenhuma tela mostrava, e o motor escondia calado o
  que não estivesse nela: o módulo e os cabos ficavam no lugar, sem efeito. Pôr outro módulo igual acrescentava o nome à lista, e "voltava".
- O dash gravou a lista de outra cena na The Bombers. Bandeira, Brilhar e Linhas pararam ali.
- **O que está na mesa funciona**: a lista saiu do motor, do servidor e do dash. Cena antiga que ainda a traz: ninguém lê, e ela some ao gravar.
- A cor da cena (`SCENE_GRADE`) podia vazar igual, mexida menos de 0,6 s depois da troca: a aba agora adota a da cena nova na hora.
  - 2026-12-18 — AS GRAVAÇÕES NÃO SE PERDEM (revisão pedida: "se as coisas feitas ficam realmente salvas"). 1) O motor relia o `tuning.py`
    a cada gravação, inclusive as do próprio app; no meio de uma troca de cena o nome da cena no ar voltava ao anterior com a mesa nova já
    posta e o auto-save gravava uma cena dentro da outra (provado: 8 em 300 com tudo colado; depois, 0). Agora só relê o que veio de fora
    (`le_tuning`). 2) Disco recusando = o painel avisa e tenta a cada 3 s com o valor de agora (`REENVIA`). 3) Fechar no meio do gesto
    grava o que estava só ao vivo (`_vivo` → `grava_ao_fechar`); um 2º app sem painel não grava por cima. Testes: self-check do
    `dash_server`, `tests/reabrir_motor.py`, gesto `t6_nao_salvou_avisa`.

### 2026-12-18 — mais 8 efeitos, tirados do que as cenas usam (pedido: "olhe as coisas que já construí até agora para entender o que tem funcionado")
- **O que as 8 cenas mostram**: logo ou desenho recortado, chapado e grande, sobre preto; repetido (Multiplicar, Espelho duplo), contornado (Contornar é
  um dos mais usados) e em poucas cores (Paleta, Matiz); os alteradores quase sempre em força, ângulo e espessura. Câmera e vídeo entram crus ou quase.
- **Pra logo e recorte**: Volume (o bloco do letreiro), Irradiar (o contorno em ondas), Fogo, Globo (bola ou anel), Poeira, Gravura, Amassar. Todos leem a
  transparência do PNG. **Pra câmera e vídeo**: Varredura (o slit-scan da pesquisa, sem memória nova no motor).
- Onde o "desenho" é o claro da imagem (Volume, Irradiar, Fogo), vídeo todo claro quase não mostra o efeito: recortar antes (máscara Assunto).
- **Com a tecla ∞**: giro do Globo e da Gravura, ângulo do Volume e da Poeira. A matriz agora confere que todo knob desses dá a mesma imagem em 0 e 1.
- Nenhum passa de 0,4 ms por quadro nesta placa (RTX 3060, 1280×720).

### 2026-12-18 — mais 9 efeitos (pedido: "faça mais efeitos")
- **Pra logo e recorte**: Neon, Choque, Cromar, Bordado, Xerox. **Pra qualquer imagem**: Túnel, Placas, Tremer. **Pra câmera e vídeo**: Vulto.
  Folha com as mídias das cenas: `design/efeitos/2026-12-18-serie-4.jpg`.
- Caleidoscópio ficou de fora: o Fatias já é um.
- **Neon e Choque trazem cor própria** (rosa e azul, azul de faísca), com a opção "da imagem": os logos das cenas são quase todos brancos, e na cor
  deles os dois sairiam brancos. Exceção à regra "cor é de átomo de cor", como no Fogo.
- **Neon com a imagem toda clara** = uma moldura de neon na beirada da tela, não uma tela preta.
- **Placas usa a entrada B como verso**: serve de passagem de uma imagem pra outra, tocada na mão ou na batida.
- O Vulto desconta a luz em volta, pra refletor que pisca não contar como gente andando.
- O mais caro é o Túnel, 0,44 ms por quadro (RTX 3060, 1280×720); os outros, até 0,30.
  - 2026-12-18 — O MAPA MIDI NUM ARQUIVO E VÁRIAS CÓPIAS (pedido: "corrige também o mapa MIDI e a cópia de segurança"). O `localStorage` só vai pro
    disco ~5 s depois (medido) e não tinha cópia: cada `LS.set` vai também, na hora, pro `tuning.painel.json` do lado do `tuning.py`, com a hora da
    mudança; ao abrir vale a mais nova de cada chave (o navegador que fechou cedo, o perfil novo e o recarregar logo depois ficam certos). Só de
    vista (câmera, seleção) fica no navegador. Cópias: `src/copias.py` e não o launcher (que é compilado: a correção exigiria refazer o binário e
    não valeria pro `show.sh` sem `--app`); confere EXECUTANDO e exige cenas; ficam as 15 últimas + a última de cada um de 30 dias.

### 2026-12-18 — mais 10 transições de cena, agora 23 (pedido: "faz mais algumas transições diferentes")
- Simples: contorno. Cortina: pano, pontos, scanner. Movimento: cubo, caleidoscópio, gota. Desmanchar: derreter, estilhaço, queimar. As famílias são as mesmas 4.
- Cada uma tem um movimento que as 13 não tinham; todas usam a mesma receita (luz linear, começo e fim devagar) e duram de 1,6 a 2 s.
- **Queimar traz cor própria** (a brasa), como o átomo Fogo. A mais cara é a estilhaço, perto de 0,9 ms por quadro (RTX 3060, 1280×720); as outras, até 0,2.
- Duas rodadas de `tests/transicoes_motor.py` ao mesmo tempo usam a mesma porta (8792) e uma fala com o motor da outra: rodar uma por vez.

### 2026-12-18 — mais 10 efeitos (pedido: "faça mais efeitos", a terceira leva do dia)
- **Pra logo e recorte**: Engordar, Cubo, Hipnose, Reflexo, Constelação. **Pra entrar e sair de cena**: Explodir, Queimar. **Pra qualquer imagem**: Colagem,
  Chuva. **Pra câmera e vídeo**: Eco. Folha com as mídias das cenas: `design/efeitos/2026-12-18-serie-5.jpg`.
- **Eco sem memória nova no motor**: 9 fotos de 640x360 dentro do buffer do próprio átomo. As poses são congeladas, não um rastro liso.
- **Queimar usa a entrada B** como o que aparece no buraco, como o verso das Placas.
- **Colagem não tem rapidez**: o `sorteio` troca a arrumação, e a batida vem de um alterador, como na Falha.
- **Engordar** lê o recorte do PNG quando há um, senão o claro: pelo claro, os traços escuros de dentro do desenho sumiam. Força de dois lados, então o
  fader dele é a opacidade.
- **Hipnose é preta e branca**: cor, com a Paleta ou o Tingir depois.
- O mais caro é o Explodir, 0,75 ms por quadro (RTX 3060, 1280x720); Colagem e Engordar, 0,5; os outros, até 0,3 (Chuva toda embaçada, 0,7).

### 2026-12-18 — a vista padrão é a do H (pedido: "os quadros nunca aparecem centralizados (...) que o centro fosse por padrão o resultado do comando da tecla H")
- Abrir, trocar de cena e mudar o tamanho da janela = caber tudo, centrado. A câmera guardada (`v6cam`) saiu: era ela que abria fora do lugar.
  Exceção pedida à regra "reabrir = como estava": a vista não volta, centra.
- Decidido pelo padrão (reverter se pedido): enquanto ninguém mexe na vista, o que nasce, sai ou cai fora dela recentra (voando); módulo arrastado e ainda à
  vista não mexe nela. Andar ou dar zoom com a mão solta, até o próximo H ou a próxima cena.
- H, andar, H = cabe tudo de novo (o 2º H voltava para a vista velha). H duas vezes seguidas continua indo e voltando.
- Código: `segueH`/`vistaCheia`/`solta` no `G6`. Testes `t6_vista_padrao_e_o_h`, `t6_vista_centra_na_cena`.

### 2026-12-18 — soltar o cabo e pôr módulo novo (bug: "volta e meia acontecem uns bugs na hora de soltar a cordinha ou de adicionar coisa nova")
- **OUT com cabo levado até um IN (ou o corpo) de outro módulo**: ligava a saída DO DESTINO no lugar da nossa, e a ligação antiga sumia. Agora o OUT puxado
  entra ali e o cabo antigo fica (decidido pelo padrão: somar, não mudar de lugar). Até outro OUT segue trocando quem manda; no vazio, tira.
- **O cabo volta pro lugar** quando o sistema corta o gesto (`pointercancel`), quando se solta em cima de um painel (monitor, pílula) ou de algo que não recebe
  cabo, com Ctrl+Z de cabo na mão e na troca de cena.
- **O canvas não tem borda**: posição negativa vale. Antes virava 0 (`snapXY`), e o módulo posto perto da beirada de cima ou da esquerda nascia longe do clique,
  empurrando o patch; e arrastar um módulo pra lá deslocava todos menos a MÃO (`normalize`, que saiu).
- Efeito ou receita arrastado da lista e solto no vazio nasce ali (não fazia nada, calado). Fonte nova não cobre outro módulo; alterador novo cai no lugar
  livre mais perto, sem empurrar ninguém (`livrePerto`).
- Testes `t6_out_com_cabo_ate_um_in`, `t6_cabo_volta_pro_lugar`, `t6_novo_nasce_onde_cliquei`, `t6_efeito_solto_no_vazio`.

### 2026-12-18 — mais 24 efeitos e 9 receitas, na linha da cena Zander (pedido: "MUITOS efeitos com várias alterações fodas nos knobs, veja o que eu fiz na cena zander com o logo")
- **O que a Zander mostra**: logo → Fluido (bumbo) → Contornar (espessura no agudo) → Paleta quente → Escorrer (botão). Fumaça enrolada na letra, traço que
  engorda até virar mancha, cor chapada, e cada knob muda o desenho inteiro. Os novos seguem isso: o desenho é a matéria, e quase todos têm 1 a 4
  ESCOLHAS (forma, cor, onde) além dos 3 knobs.
- **Em volta do desenho**: Fumaça, Óleo e água, Camadas, Correnteza, Raízes, Espinhos, Limalha, Holofote. **O próprio desenho**: Lava, Pingar, Pelúcia, Escamas, Escultura,
  Lâmpadas, Rabisco, Xadrez. **Cópias e cortes**: Fila, Roda, Roleta, Lâminas, Sanfona. **Com física**: Gelatina, Lagoa, Arrastar.
  Folhas: `design/efeitos/2026-12-18-serie-6.jpg` e `-receitas.jpg`.
- **Cor própria** em muitos (brasa, ácido, gelo), com "da imagem" como opção: os logos são brancos, e a cena dele é de cor chapada e quente.
- **Gelatina só treme quando a força muda**: é mola, não deformação; pede um disparo.
- **Roleta**: as tiras dão voltas inteiras, então um disparo de 1 a 0 sempre para com a imagem montada.
- **Arrastar** é o datamosh; o que arrasta é a entrada B (o vídeo da banda arrasta o logo).
- **Receitas**: 9 correntes com movimento, pra soltar e desmontar.
- Os mais caros: Correnteza 1,4 ms por quadro, Lava 1,05 e Rabisco 0,9 (RTX 3060, 1280x720); os outros, até 0,65.

### 2026-12-20 — o BOTÃO com a forma dentro (pedido: "UM módulo: o botão abre o gate e o próprio módulo tem os knobs A, D, S e R")
- O "botão" da roda nasce com cinco knobs: quanto, sobe, assenta, nível, cai. Segurar = fica no nível; soltar = cai. DISPARAR = a forma
  inteira de um toque. A saída vai direto no knob, sem o ADSR no fio no meio.
- **Sem motor novo**: a forma mora em `btn` (`a`/`d`/`s`/`r` + a marca `adsr: 1`) e a conta é o `btn_step` de sempre — o mesmo que o
  `adsr_step` usa por dentro e que já tocava os botões antigos com forma. O motor não mudou (só ganhou self-check).
- **Por que a marca**: sem ela, o botão gate de antes (sem forma) e um botão novo com a forma zerada seriam iguais e o desenho pularia de
  1 pra 5 knobs no meio do gesto. Com ela o módulo é o que nasceu.
- **Cenas velhas** (sem migração forçada): o botão gate e o ADSR no fio seguem como estão. O botão de antes de 12-06 que ainda tinha forma
  própria (a migração de 12-06 punha um ADSR no fio ao lado) agora só ganha a marca: mesmo id, mesmas ligações, mesma faixa, nada novo no canvas.
- **Teclado** (decidido pelo padrão, reverter se pedido): com o botão ESCOLHIDO, segurar B = apertar (o rótulo mostra "· B"). Não havia
  tecla por controle; B porque as letras só são da cena que as tem (a cena com B vem antes, como no H e no G).
- Testes: `tests/botao_motor.py` (no motor: o sinal e a saída seguem a curva; o gate e o ADSR no fio de antes iguais), self-check do
  native, `t6_botao_adsr` (ponteiro, disparar, nível na ligação, MIDI, B, `btnStepJs` = `btn_step`); `t6_envelope_de_botao` e
  `t6_adsr_no_fio` seguem testando os dois modos de antes.

### 2026-12-20 — a LISTA DA FONTE (pedido: "trocar a imagem da fonte com um botão; lista por fonte")
- `OVERLAYS[].lista` = os arquivos, na ordem em que foram marcados; o ▶▶ (`vnext:<id>`), o MIDI e o cabo de evento (`acao.proxima`) pedem
  `/grid {op: 'src_next'}`, que cai no `src_swap` de sempre: cabos, efeitos e MIDI da fonte ficam, e a ponte segura o último quadro (sem preto).
- **Por que não é a bandeja de volta**: a de antes de 12-16 mantinha todos os vídeos dela abertos e quentes (3 vídeos parados = ffmpeg a 116% de CPU). Aqui só o
  arquivo no ar tem leitor; os outros são nomes numa lista. "Uma fonte = um arquivo" segue valendo.
- O arquivo de agora fora da lista = o ▶▶ vai pro 1º. Lista com um arquivo só que já está no ar = nada acontece. Câmera não entra na lista.
- **Leitor que fecha rápido**: vídeo trocado levava ~3,5 s pra morrer (o ffmpeg preso escrevendo no pipe cheio). O `_pool_reader` agora fecha o pipe
  antes do `_kill`: ~0,5 s. Vale pra toda troca de fonte e de cena.
- Testes: `tests/lista_motor.py` (troca em 170–510 ms sem preto, um leitor só, gravada na cena), `t6_lista_da_fonte`.

### 2026-12-21 — MIDI learn: sessão e um tiro (pedido: "associar várias coisas seguidas e sair quando quiser" · "uma tecla arma o learn só pra ele")
- **Sessão**: Shift+M, "aprender" ou o SOLO do MIDI Mix. Faixa de lado a lado embaixo da barra, "MAPEANDO MIDI", com SAIR grande. Clicar no vazio só
  desfaz a escolha; atribuir deixa pronto pro próximo. Sai pelo SAIR, pelo SOLO ou por Esc.
- **Um tiro**: M = o controle embaixo do mouse, ou o último em que se mexeu; direito › aprender MIDI faz o mesmo. Mexeu no aparelho = "fader 3 → força do Neon"
  e acabou. M de novo desiste. Depois de 0,7 s parado num controle aparece a etiqueta "M = MIDI".
- **Cada alvo mostra a tecla que já tem**: no canvas (já mostrava) e nos controles da barra (selo por cima); a faixa diz "hoje: fader 2".
- **SOLO** (decidido pelo padrão): só se estiver livre; quem já tinha mapeado o SOLO fica com o mapa dele e escolhe outro em Equipamento › MIDI › "ligar por um
  botão". Age ao SOLTAR e só se nada foi apertado no meio: SOLO segurado + MUTE é outra função do aparelho. A luz do SOLO depende do aparelho.
- **Cena com a letra M**: tocar = um tiro, segurar = a cena (como toda letra de cena).
- Testes: `t6_learn_sessao`, `t6_learn_um_tiro`.

### 2026-12-21 — PRÉ: editar a PRÓXIMA sem tocar no ar (o desenho, escrito antes do código)

**Pedido.** MUTE 8 (e uma tecla) = o painel mostra e edita a PRÓXIMA; o telão segue na atual; o MIDI mexe só nela; o GO leva editada.

**O problema.** A mesa viva é sempre a cena no ar: `/mesa`, a grade, a imagem da cena e o auto-save leem e gravam `_state['overlays'/'bindings']`.
Rota paralela pra cada uma = duas cópias da mescla, das travas e das invariantes, e basta esquecer uma pra o gesto cair no ar.

**A escolha: o pedido diz em QUE CENA mexe, e o desvio mora embaixo de tudo.**
- O dash manda `X-Prisma-Cena: <cena>` em todo POST quando está no PRÉ (a cena da mesa que ele TEM na mão, não a que ele quer). O `do_POST`
  guarda em `_req.pre` (por thread), só nas rotas da mesa (`_PRE_ROTAS`). Quem lê e grava a mesa (`_current_layers`, `_current_bindings`,
  `_current_scene_grade`, `_set_layers`, `set_bindings`, `set_scene_grade`, `select_source`, `_grava_mesa`, `save_active_scene`) olha isso e
  vai pra mesa DAQUELA cena. `/mesa` com mescla e `/grid` funcionam sem mudar uma linha.
- A mesa de uma cena fora do ar mora em `_persist['sai'][cena]`, que já existia (a foto da cena que sai, até o disco ter) e que TODO MUNDO que
  lê cena já consulta (`_read_scenes`): o GO, a prévia, o fechar e a queda do disco funcionam sem caminho novo. Gravou → sai de lá.
- Travas: a foto muda sob a `_GRID_LOCK` (sem disco); o disco é `_grava_fora`, com `_SHOW_LOCK` antes. A ordem de sempre.
- Mescla entre abas: histórico próprio por cena (`_mesa['fora'][cena]`), com a mesma revisão que só sobe. Se a cena mudou por outro caminho
  (renomear mídia, sair do ar), `_fora_sync` põe a versão nova no histórico; entrou no ar = o histórico dela sai e vale a barreira (409).
- O pedido de uma cena que ENTROU no ar no meio do gesto cai no caminho vivo e a barreira devolve 409: a aba adota. Nunca vale pela metade.
- O que é de todas as cenas (M1–M4, enquadrar câmera, tocar vídeo, semear átomo, versões) o servidor RECUSA no PRÉ (`_PRE_NAO`): mexeria no ar.

**O dash** não ganha uma segunda mesa: o SSE manda a da PRÓXIMA ao lado (`pre`, `pre_cena`, `pre_mv`) e `process()` troca uma pela outra na entrada.
O resto (desfazer por cena, mapa MIDI por cena, pegada) vê uma troca de cena, que ele já sabe fazer. `activeScene` = a cena da MESA; `noAr` = a do telão.
A troca vale quando a mensagem traz a mesa inteira: mesa, cabeçalho e moldura mudam no mesmo quadro.

**O motor** já desenhava a prévia com os movimentos dela. Ganha os botões e pads dela (`pre_lv`: cenas duplicadas têm os mesmos ids, e o botão do PRÉ
apertava o do ar), o sinal vivo (`pre_mv`), as telinhas dos módulos (`fx` com `pre~`) e a câmera dela aberta enquanto o PRÉ está ligado.

**Decidido pelo padrão** (o pedido deixou em aberto):
- Sem PRÓXIMA marcada, o PRÉ marca a seguinte da lista (a mesma conta do BANK ▶). Com uma cena só, avisa e não entra.
- Tecla P. Cena com a letra P: tocar = PRÉ, segurar = a cena.
- Depois do GO não há PRÓXIMA (decisão de 12-06), então o PRÉ desliga sozinho.
- MUTE 8 é FIXO no MIDI Mix. Um mapa que já estava nele fica guardado, sem agir, e o painel avisa uma vez.
- MIDI no PRÉ: só a cena próxima, mais GO, BANK, o próprio PRÉ, o learn e o BLACKOUT (segurança do palco: não edita cena nenhuma). Botão de cena = marca a
  PRÓXIMA em vez de pôr no ar. MASTER, EFEITOS, TAP e M1–M4 esperam.
- Os vídeos da PRÓXIMA seguem parados no 1º quadro: o GO começa do começo, como hoje.

**O que o código ensinou** (feito no mesmo dia):
- A troca de mesa espera o fim de qualquer gesto (`preMesa`: arrasto, knob na mão, pedido sem resposta): no meio de um arrasto, o soltar gravaria uma cena na
  outra. Botão segurado na hora da troca é solto na mesa de onde veio.
- O cabeçalho leva a cena da mesa NA MÃO (`PRE.cena`), não a marcada: BANK no PRÉ troca as duas no mesmo quadro.
- BANK no PRÉ pula a cena que está no ar. Fora dele, parar nela = sem PRÓXIMA; aqui isso devolveria o MIDI ao telão sem ninguém pedir.
- Monitor recolhido abre ao entrar no PRÉ e volta ao que era ao sair. O pedido da prévia segue mesmo com ele fechado: é ele que mantém a câmera e os
  sinais dela vivos no motor (`pre_want`, 1,5 s).
- Átomos com memória (Feedback, Reação…) e os que andam rodam na prévia com um estado só dela; esse estado não vai junto no GO.
- `prevScene` ("voltar pra a de antes", no Socorro) agora é a que estava NO AR, não a última que o painel mostrou.
- Testes: `tests/pre_motor.py` (cenas duplicadas, o pior caso: a saída não muda um byte enquanto se edita; o GO entra com o valor editado; a que
  saiu volta igual), `t6_pre_edita_a_proxima`, `t6_pre_midi_so_na_proxima`, self-check do `dash_server` (mescla de duas abas, disco, 409).

### 2026-12-21 — painel novo: a fusão 2, "mapa com caixas" (pedido: "mapa com caixas é o escolhido ele tem melhor visibilidade do fluxo")

**Escolha do usuário** entre as três fusões da rodada 3 (a A da rodada 2 com a C). Artefato: <https://claude.ai/artifact/BWKuTvyunKwChdQu87vkMU>;
desenhos em `design/prototipos-painel/rodada3/` (`f2.js`); pesquisa em `design/prototipos-painel/PESQUISA_VJ_TMUX.md`. Eu tinha recomendado a 3
("o fio mora no título"); ele ficou com a 2 pela leitura do fluxo.
- **O que é:** as caixas da A soltas em zonas por nível (1 FONTE → 2 EFEITOS DA FAIXA → 3 MIX → 4 EFEITOS GERAIS → 5 SAÍDA), fio branco de
  imagem entre elas, o MIX no meio das faixas que entram nele. Quem mexe = plugue colorido do lado de fora da caixa, com fio curto até o
  controle. Lente (Z) abre embaixo na largura toda, com o mapa inteiro em cima. Quem mexe (Q) abre embaixo, um bloco por fonte de movimento.
- **O que a 2 ainda precisa resolver** (visto nas fotos da rodada 3): miniatura menor das três (128 px de largura em 1280×720); na cena grande
  cada etapa mostra um valor só, até a que está em foco; com Q aberto o fio amarelo cruza o branco; a ligação da lente cruza o fio da faixa B;
  a rolagem (mais de 6 faixas) não foi desenhada.
- **Ainda em aberto:** o jeito de mostrar a PRÉ (moldura roxa, negativo ou borda listrada). As tabelas de cores e de teclas da rodada 3 valem
  como proposta até ele ver no clicável.
- Próximo passo: o clicável (`PROMPT_DESIGN_1D_CLICAVEL.md`), depois `PROMPT_DESIGN_3_IMPLEMENTA.md`.

### 2026-12-21 — painel novo: o clicável aprovado e a PRÉ = moldura (pedido: "moldura, clicável ok" e "faça o caminho das setas mais limpo")

**OK do usuário** no clicável da fusão 2: `design/prototipos-painel/clicavel/`. No artefato <https://claude.ai/artifact/BWKuTvyunKwChdQu87vkMU>, o
`index.html` é o clicável e a `rodada3.html` é a página de antes.
- **PRÉ = moldura:** uma borda roxa de 4 px em volta do que a PRÉ vai mudar (fontes, efeitos, MIX, efeitos gerais). A SAÍDA fica de fora, porque
  segue no ar. No alto, a etiqueta "◆ PRÉ · editando <cena>"; embaixo, o aviso "a SAÍDA segue em <cena>". O negativo e a listra ficaram de fora.
- **O que o clicável resolveu da rodada 3:**
  - a miniatura passou de 128 para 156 px em 1280×720;
  - a etapa em foco e o MIX mostram todos os controles;
  - em Q, um número no alvo no lugar do fio amarelo;
  - na lente, um entalhe em cima da caixa em foco no lugar da linha;
  - o que não cabe vira a caixa "+N dobradas" (mais de 4 etapas) ou a tira "▲/▼ +N faixas dobradas", com aviso;
  - nenhuma tecla com dois donos (a tabela `TECLAS` do `app.js`).
  - As cores e as teclas valem como estão no clicável.
- **Os fios** (pedido junto com o OK):
  - uma altura de fio por faixa (o meio da parte que todas as miniaturas dela têm em comum): dentro da faixa, o fio é reto;
  - em cada vão, um trilho por origem: o que sai do mesmo lugar desce junto e abre num quadradinho branco;
  - a ordem que não cruza: quem desce leva o destino mais alto mais perto da caixa; quem sobe, o mais baixo mais perto;
  - dois trilhos nunca na mesma reta (pareceriam um fio só);
  - 14 px retos antes da seta; o vão do MIX cresce 6 px por entrada;
  - caixa no caminho = desvio logo acima ou logo abaixo dela, e as duas descidas do desvio entram na mesma ordem dos trilhos;
  - as caixas depois do MIX deixam 10 px de folga no topo, pra um desvio passar por cima;
  - a coluna empilha pela altura do fio que chega;
  - se sobrar cruzamento, uma busca local troca o vão ou a altura só dos fios que cruzam.
  - Resultado, nas 198 vistas (3 mesas × sem painel, com lente e com Q × cada etapa em foco): em 1920×1080, nenhuma vista com fio cruzando fio
    (antes eram 151); em 1280×720, 5 (antes 136: a lotada com a lente, com mapa de ~280 px). O `gestos.py` trava esses números.
    O layout leva de 5 a 8 ms (pior caso: 57 ms).
  - De quebra: a lotada com a lente, em 1280, não montava em foco nenhum. O último recurso agora é o MIX compacto.
- **Pro PROMPT 3:**
  - o `layout.js` já é o layout puro (grafo → caixas e o caminho de cada fio) e roda em node;
  - o `confere()` do `app.js` é o teste: acusa texto fora da caixa, cortado ou encavalado; fio sobre texto, por dentro de caixa ou cruzando fio;
    plugue sobre caixa; tecla com dois donos;
  - o `foto.py` faz 15 estados × 2 tamanhos;
  - o `gestos.py` tem 73 conferências pelo teclado e pelo mouse, incluindo os caminhos do show (GO, PRÉ, learn de um tiro, lista, botão com ADSR).
- Próximo passo: `PROMPT_DESIGN_3_IMPLEMENTA.md`, num chat novo.

### 2026-12-22 — painel novo: o inventário do canvas e o que cada gesto vira (pedido: "ok, siga as suas recomendações")

**OK do usuário** na tabela `design/painel-novo/INVENTARIO.md` (rodada 1 do `PROMPT_DESIGN_3_IMPLEMENTA.md`), com as 5 recomendações:
1. Alteradores, ADSR no fio, eventos do som e MÃO **saem do mapa** e moram no **Q** (um bloco por fonte de movimento); a lente (`Z`) num bloco
   abre os controles dele.
2. **Ligar um movimento** = `L` no controle em foco abre "quem mexe aqui" (os movimentos que existem e os novos: LFO, ADSR, som, MIDI, eventos
   com a ação). `Del` solta, `X` pausa. Letra de cena = tocar faz a função, segurar põe a cena (a regra do clicável).
3. **MÃO** = um bloco no Q, com os faders e os pads como linhas.
4. Teclas novas: `Shift+Del` apaga a etapa em foco, `Ctrl+D` duplica, `0` liga e desliga o efeito em foco.
5. **Na troca**, o mapa novo entra atrás do botão "mapa novo" na barra (gravado: reabrir = como estava); o canvas G6 só sai na rodada 5,
   quando o novo cobrir o inventário.
- Saem com o canvas: a câmera (andar, zoom, `H`, `G`, enquadrar), arrastar caixa, a seleção por retângulo, o desenho de metal e a cor dos cabos.
  Os fios de imagem saem da estrutura: o que entra numa etapa se escolhe na lente ("recebe de"); `Enter` liga um efeito depois, `Shift+Enter`
  em paralelo (cru); duplicar, soltar da corrente e máscara vão pro menu da caixa e pra paleta.
- Testes: dos 143 do `dash_gestos.py`, 70 seguem (com as consultas lendo os dados), 33 são portados, 24 trocam de gesto, 4 viram conferência
  (`confere()` e fps) e 12 saem com o gesto (a lista está no inventário).

### 2026-12-22 — painel novo, rodadas 2 e 3: o layout puro no dash e o mapa desenhado (pedido: "siga pra rodada 3")

- **Rodada 2 (layout puro):** o `layout.js` aprovado entrou no `dash5.html` (bloco `MAPA:início`…`MAPA:fim`, `MAPA.topo` lê a mesa viva);
  `tests/mapa_layout.py` roda em node as mesas de teste e trava os cruzamentos; `t6_mapa_topo` confere a mesa viva do dash.
- **Rodada 3 (desenho):** bloco `MAPAV` logo abaixo, num **Shadow DOM** (`#mapa`): o CSS do clicável entra inteiro sem colidir com as classes do
  dash5 (`.sw`, `.on`…) e usa as variáveis da pele (`--s1`, `--line2`, `--warn`, `--live`, `--pre`). Botão **"mapa novo"** na barra
  (`LS.mapaNovo`: reabrir = como estava). O canvas G6 continua montando escondido (os atalhos MIDI `bar:` dependem dele) até a rodada 5.
- **Redesenho**: a estrutura muda (assinatura sem valores) = refaz o HTML, no máximo a cada 100 ms; os valores andam NO LUGAR a cada quadro.
  Segurando uma barra, não refaz.
- **Gestos do mouse nesta rodada:** clique numa linha = foco nela; **2 cliques numa caixa = abre a lente DA CAIXA EM FOCO** (o 1º clique muda o foco
  e o mapa se rearruma: o 2º pode cair noutra caixa). Arrastar a barra muda o valor; com um movimento ligado, arrastar leva a FAIXA dele
  inteira (mantém a largura). Escolha = clicar a opção na lente, ou a linha alterna (Shift volta). No learn, clicar a linha arma o alvo.
- **Não coube:** primeiro a lente fica mais baixa (180 px); se ainda não couber, o mapa ganha altura e **rola** (a caixa em foco fica à vista); só
  sobra a mensagem "janela pequena" se nem o triplo da altura der.
- **Imagem em toda etapa = ATLAS no motor** (`which=atlas`): as caixas pedidas (até 25) vão numa imagem só, células de 192×108 em 5 colunas,
  8 vezes por segundo, UMA leitura (PBO) e UM pedido HTTP por ciclo (antes: uma leitura e um pedido por prévia). O dash recorta cada célula
  na sua caixa ("cobrir").
- **Medidas** (Intel RPL-U, máquina quente, 77 °C):
  - dash com a cena grande (38 caixas, `tests/medir_dash.py --mapa`, 1920×1080): **60 fps** parado e com a lente; refazer o desenho = 18 ms.
  - motor (`tests/medir_previas.py`): com 9 caixas, sem prévia 34,5 fps, uma prévia por caixa 32,2, atlas 28,7. O ruído da máquina
    (janelas "sem prévia" de 11,7 a 41 fps) é maior que a diferença.
  - O motor já não segura 60 fps com ~9 caixas mesmo SEM prévia: são ~5 passes de tela cheia por fileira na iGPU. Isso vem de antes do painel
    novo e precisa ser medido no notebook do show, frio.

### 2026-12-22 — juntar o trabalho dos dois PCs (pedido: "fiz mudanças em outro PC, concilie e consolide tudo")
- Os dois lados entraram inteiros: os 34 efeitos, as 9 receitas, as 23 transições, a vista do H e os cabos (daqui, 18/12) com os pedidos do show, o PRÉ
  e o painel novo rodadas 1 a 3 (do outro PC, 20 a 22/12). Nos dois conflitos do dash, a troca de mesa do PRÉ (`trocou`) também recentra a vista (`G6.centra`).
- **Botão "mapa novo"** em tela de até 1450 px mostra só "mapa": inteiro, empurrava o BLACKOUT pra fora da barra em 1366 (`t6_cenas_lista`,
  `t6_midi_cenas`, `t6_botoes_parados` falhavam desde a rodada 3 do painel novo).
- `tests/pre_motor.py` espera a saída assentar (até 15 s, não preta e dois quadros iguais) antes da 1ª foto: neste PC ela ainda subia nos 1,5 s fixos.

### 2026-12-22 — painel novo, rodada 4: o teclado do mapa (pedido: "vamos continuar a aplicação do novo design antes de publicar")
- **As teclas do clicável aprovado**, com o mapa ligado: setas (etapa e controle), `−` `=` (valor; Shift = 10), `1`–`5` (nível), `0` (liga/desliga), `Z` lente, `Q` quem mexe,
  `Enter` ligar depois, `Shift+Enter` em paralelo, `L` quem mexe aqui, `X` pausa, `Del` solta, `Shift+Del` apaga, `Ctrl+D` duplica, `Menu`/`Shift+F10` o menu da etapa, `B` segurado = o botão,
  `Ctrl+K` a paleta, `?` a lista. Espaço, P, M, Shift+M, ponto, Ctrl+Z e as letras de cena ficam no teclado de sempre. A lista confere: nenhuma tecla com dois donos.
- **Onde mora**: um `keydown` do `MAPAV` na captura da janela, que só age com o mapa ligado e para ali o que é dele. Com o mapa desligado, o canvas segue com as teclas de antes
  (`+` `−` zoom, `Enter` roda, 1–9 fileira, H/G).
- **Ligar depois** (decidido pelo padrão, reverter se pedido): o efeito novo nasce como NÓ PRÓPRIO no meio do fio que sai da etapa (quem lia a etapa passa a ler o novo), seguindo
  a regra NÓ = ÁTOMO; só entra na pilha quando a etapa já tem átomos depois dela (cena antiga). **Em paralelo** = um irmão: lê o mesmo que a etapa em foco (não vai pro ar até
  alguém ler ele). Mix: só depois; SAÍDA: nem depois nem em paralelo (é o fim).
- **`B`** no lugar do "J" do clicável: a letra própria de cada botão pede um dado novo na cena; enquanto não pedirem, `B` aperta o botão que mexe no controle em foco (ou o
  escolhido no Q), como o `B` de hoje com o botão escolhido no canvas.
- **Letra do mapa que também é de uma cena** (Z, Q, X): tocar = a função, segurar = a cena, como o P. `H` e `G` não fazem nada no mapa (não há vista); com cena na letra, segurar põe ela.
- **Paleta** (`Ctrl+K`): ações (com a tecla de cada uma), etapas, cenas (Enter = vira PRÓXIMA; segurar a letra = no ar) e, com uma fonte em foco, "trocar a fonte" (a lista da
  mídia) e "a próxima da lista".
- **Faixa de teclas** embaixo do mapa (como no clicável) só em janela com 720 px de altura ou mais: abaixo disso o mapa precisava rolar e a altura vai pra ele. As teclas seguem no
  `?` e nos botões Z, Q e Ctrl K da linha de cima; o número do nível aparece em cada zona e o clique nele pula pro nível.
- Teste `t6_mapa_teclado`: os caminhos do show pelo teclado (GO, PRÉ, learn de um tiro, trocar a imagem, botão) e o resto da tabela, conferindo nos dados.
- **`L` = quem mexe aqui** (recomendação aprovada no inventário): a paleta com os movimentos que já estão na cena, os novos da roda (LFO, envelopes, segue o som, imagem…)
  e o learn do aparelho; escolher liga no controle em foco pelo `linkMv` de sempre (o knob que já tinha outro SOMA, como o cabo). A entrada de um mix ainda não: avisa.
- Fica pra depois: `L` na entrada do mix, "recebe de" escolhível na lente, a letra própria de cada botão.

### 2026-12-22 — painel novo: o Q com os blocos de verdade, a MÃO no Q e o L com eventos (pedido: "comece pela seção Falta ANTES da rodada 5, na ordem")
- **O Q = um bloco por FONTE de movimento**, lido dos dados (não mais só das etiquetas dos controles do mapa): cada alterador da cena (também o
  que não move nada), o botão, o ADSR no fio, cada aparelho MIDI, cada EVENTO (kick, caixa… com as ações que ele dispara: moram no destino, `acao`)
  e a MÃO. Os blocos ficam numa fila que rola de lado; o escolhido segue pela identidade (a ordem muda quando a mesa muda). O bloco mostra o que é
  ("LFO seno · 1 compasso", "botão ADSR · segurar"), quantos alvos e o sinal vivo.
- **A lente do bloco** (`Z` no Q, ou 2 cliques no bloco) = as LINHAS dele, embaixo, na largura toda; o mapa segue em cima com os alvos numerados.
  `← →` troca de bloco sem fechar, `↑ ↓` a linha, `− =` muda, `Enter` vai até o alvo da linha (ou abre a lista), `Z`/`Esc` voltam pro Q.
  - alterador: o que faz (LFO, envelope, segue), a forma, a FREQUÊNCIA (as paradas de sempre; "conta em" batidas ↔ Hz), segura/sobe/cai do envelope,
    o que ele segue e a resposta, a quantidade; à esquerda, o TRAÇO do sinal (2,2 s).
  - botão: APERTA (ou `B` segurado), o jeito (segurar | disparar), a forma (só o aperto | com ADSR), quanto e sobe/assenta/nível/cai; à esquerda, a
    CURVA (a do clicável) com o ponto andando. ADSR no fio: a ENTRADA (lista com os alteradores que não fazem laço) e os quatro knobs, com a curva.
  - uma linha de FAIXA por alvo (todas as ligações, também as de etapas soltas ou dobradas): `− =` anda a faixa, **`[ ]` fecha e abre** em volta
    do meio (tecla nova; Shift = 10), ⇅ inverte só ela, ∞ (knob que fecha a volta), `X` pausa só ela, `Del` solta só ela. No mouse: perto de uma
    ponta arrasta aquela ponta; no meio, a faixa inteira.
  - evento: uma linha por ação ("C2 Contornar › LIGA"); a lista troca o evento (o bloco escolhido vai junto) e `Del` solta. MIDI: uma linha por alvo.
  - O MIDI learn (`M`) na lente pega a linha em foco (os ids de sempre: `frq:`, `hold:`, `bk:`, `btn:`, `macro:`, `pad:`).
- **A MÃO** (recomendação 3) = um bloco do Q: os 4 faders e os 4 pads como linhas (o pad BATE no clique ou no `Enter`) e a faixa de cada alvo dos
  faders; à esquerda, os faders e os pads acesos. Sem MÃO na cena, a paleta tem "pôr a MÃO nesta cena" (o `newMao` de sempre, sem o aviso do jack).
- **`Shift+Del` no Q tira o BLOCO** (decidido pelo padrão, reverter se pedido): o alterador e as ligações dele (`removeCtl`), ou a MÃO inteira; evento
  e MIDI = soltar tudo. No mapa segue apagando a etapa.
- **O `L` ganhou os EVENTOS e a entrada do mix**: kick, caixa, chimbal, golpe, batida, compasso, frase (e os pads, com a MÃO) → a ação de quem recebe:
  seletor = a próxima opção (`acao.opcao:<knob>`), knob = pula (o "pulsa" do cabo de evento), entrada do mix = entra e sai, a etapa sem controle =
  liga e desliga (`acao.alterna`), a fonte de arquivo = volta pra marca (▶) e a próxima da lista (▶▶). Na entrada de um mix/saída, o `L` liga um
  movimento na opacidade dela (`linkLayerMv`). Os faders da MÃO aparecem como "MÃO · fader M2".
- Testes `t6_mapa_q_blocos` e `t6_mapa_l_eventos` (com `FOTOQ=<pasta>`, o primeiro guarda as fotos de cada estado).
- Fica pra depois (a lista do HANDOFF_PAINEL.md): "recebe de" escolhível, MIX com uma linha por entrada, vídeo e fundo na lente, o menu da etapa pelo
  direito do mouse no mapa, medir o fps no PC de mesa.

### 2026-12-22 — painel novo: a lente da etapa (recebe de, mix, vídeo, fundo, a fonte), o menu pelo direito e a medida (pedido: "siga a seção Falta ANTES da rodada 5 a partir do item Lente")
- **A lente (`Z`) ganha linhas DEPOIS dos controles**, no mesmo foco (`↑ ↓` descem até elas; o foco também acha a caixa pela FILEIRA, porque religar a
  entrada ou trocar a fonte mudam a chave): `− =` mudam, `Enter` abre a lista da linha, `M` aprende a linha (os ids do canvas: `vini:`, `fundo:`).
  - **"recebe de"** (efeito que é nó, e a SAÍDA): a lista com as saídas que cabem ali — toda caixa que manda imagem, também a solta; não a saída
    nem ela mesma. O que vem DEPOIS dela aparece no fim, marcado "laço" ("lê o quadro anterior"), como o fio de laço do canvas (decidido pelo padrão:
    oferecer e marcar, em vez de esconder). "nada" tira a entrada. É o `plug`/`unplug` de sempre.
  - **MIX: uma linha por entrada** (a opacidade, que já era controle) com os botões "ligada/desligada", "mistura ▾" e "recebe de ▾"; `Enter` na entrada
    = a lista dela (desligar, as 5 misturas, de onde vem, tirar). **`0` numa entrada liga e desliga SÓ a entrada** (decidido pelo padrão: o mix sempre
    tem o foco numa entrada, então o `0` nunca desligaria o nó inteiro — o nó segue no menu "tirar do ar"). "+ entrada" no fim: o que entra numa
    entrada livre (mixer cheio = avisa).
  - **Fonte**: a linha "fonte" com o nome abre a lista (câmeras, telas, imagens e vídeos: o "trocar" do canvas; a paleta "trocar a fonte" também
    passou a ter as câmeras e telas); **vídeo** = a barra com a agulha (o lugar agora, que anda) e a MARCA do ▶ (arrastar põe a marca; perto da agulha,
    arrastar leva o vídeo pra lá), `− =` andam a marca, `Enter` = ▶ da marca, botões ▶ ‖ ⇄ (e ▶▶ com lista); **fundo** (imagem que pode ter vazio) =
    sem | claro | escuro.
- **Menu da etapa pelo direito** do mouse no mapa (antes só pela tecla Menu/Shift+F10): na caixa = o menu do módulo, com **"abrir na lente"** no lugar
  de "enquadrar" (o mapa não tem vista); numa linha = o menu do controle — "quem mexe aqui" (o `L`) no lugar do popover de movimento, a mistura da
  entrada, aprender/tirar o MIDI — com "o módulo ▸".
- **Os gestos do canvas viraram itens do menu** (e da paleta, `Ctrl+K`), valendo também no canvas: **"entrar no mix"** (era soltar no mixer; numa
  entrada livre), **"máscara"** (era soltar um átomo de máscara na zona: o nó de máscara de sempre, `maskNode`), **"soltar da corrente"** (era sacudir:
  a corrente se fecha em volta e ele vai pros SOLTOS).
- **Soltos**: a prateleira virou botões; **clicar num solto liga ele DEPOIS da etapa em foco** (no meio do fio que sai dela, como o `Enter` faz com um
  efeito novo); na paleta "ligar" (`Enter`) os soltos vêm primeiro. Etapa no meio de uma pilha antiga = avisa (escolher a última dela).
- **Medida** (PC de mesa, `design/refatora/MEDIDAS.md`): o dash fica em 60 fps com o mapa de 38 caixas, parado e com a lente; as 25 prévias não
  custam nada no motor (atlas = sem prévia). O motor sozinho faz 50 fps com 37 caixas (CPU, ~0,7 ms por caixa; a GPU a 35%) e 60 com 14.
- Testes `t6_mapa_lente` e `t6_mapa_menu` (com `FOTOL=<pasta>`, as fotos de cada estado).

### 2026-12-23 — painel novo, rodada 5: o canvas G6 sai; o mapa é a única vista (pedido: "pode cortar o G6, nos 3 passos")
- **O mapa ocupa a largura toda.** Saíram o canvas G6 e tudo que só morava nele: a roda, os cabos puxados, o arrasto da biblioteca com zonas, o
  zoom/enquadrar, a seleção por retângulo, o inspetor, o popover de movimento, a coluna CONTROLES, o PROGRAMA flutuante e a coluna da PRÓXIMA.
  Não ficou escondido como reserva (preferir tirar). O que eles faziam já tem lugar no mapa: o cabo virou a lente ("recebe de"), a paleta (`Ctrl+K`)
  e o `Enter`; o movimento virou o `L` e o `Q`; a PRÓXIMA, o GO e o PRÉ moram na barra do topo.
- **Gaveta Cenas** (escolhida entre as opções: "Gaveta Cenas (Recomendado)"): a coluna das cenas (a lista, arquivo, transição, cor da cena, criar e
  renomear) e as VARIAÇÕES viram uma gaveta que flutua embaixo do nome da cena. Ela abre pelo título **CENAS ▾** do mapa, pelo nome da cena no topo e
  pela paleta (`Ctrl+K` › "cenas").
- **A paleta (`Ctrl+K`) ganha o que era da roda:** fonte nova (câmeras, telas, imagens, vídeos), mixer, saída, as receitas (soltas, ou em "ligar"
  depois da etapa em foco), a gaveta das cenas e as peles. Com a mesa vazia, o aviso diz "Ctrl+K e escolha uma FONTE".
- **Os alvos do MIDI saem dos DADOS** (`regAlvos`, com os mesmos ids do canvas: o MIDI aprendido segue). O "sinal" do menu do alterador abre a
  lente do bloco no `Q` (`MAPAV.abreBloco`).
- **A família de um efeito = a COR PLANA dela** (`FAMHUE`, na lista de efeitos e nos chips das famílias). A textura de material saiu com o G6.
- **A janela fixada "por cima do PRISMA"** perdeu o lugar "PROGRAMA" (o painel saiu): fica num canto da janela do dash, e quem tinha
  "programa" guardado vai pro canto de cima à direita.


## 2026-12-23 — rodada 6b: caixa livre + soltar no fio (pedido dele; as escolhas recomendadas)
- **O dado**: `mp: [x, y]` (px do mapa no zoom 1). Mora no ÁTOMO (`u.it`, vai nas bindings: a pilha de uma fonte antiga tem uma caixa por átomo) ou
  na FILEIRA (fonte, mix, saída). Sem `mp` = o lugar automático. NÃO é o `xy` (era do canvas G6: as cenas velhas têm coordenadas de lá, e o
  canvas de antes punha `xy` em tudo). O servidor filtra chaves: `_mp` em `_norm_overlays` (fileiras e itens da pilha) e `_norm_node` (mix/saída),
  0..1e5, com self-check. O motor ignora. A cópia (Ctrl+D) nasce sem `mp` (no lugar automático, não em cima da original).
- **O layout**: depois de tudo posto, a caixa com `mp` vai pra lá (`b.solta`); o mapa cresce pra caber; a porta dela = o meio da prévia (a altura
  da faixa não vale pra ela). O resto NÃO desvia dela (ele escolheu o lugar; o soltar procura um lugar livre, descendo de 10 em 10). Os fios:
  quando os vãos das colunas não servem (caixa solta, fio que volta pra trás), `geral()` procura x nas bordas das caixas e, se precisar, um desvio
  por uma altura rente às caixas (também pra trás). `mapa_layout`: 5 casos de caixa movida (pra frente, pra trás, em cima de um vão, o mix
  embaixo, duas trocadas) montam sem caixa sobre caixa nem fio por dentro.
- **Arrastar pelo TÍTULO** (botão 0; até 8 px é clique: a regra do touchpad): a caixa anda (`(dx, dy)/zoom`), um pouco transparente, com o título
  neutro e os fios POR CIMA (senão ela cobre justo o fio que acende); na borda da vista a vista rola e o mapa cresce. A caixa arrastada fica em
  FOCO (como em todo editor de nós). O soltar não vira clique.
- **Soltar num FIO** (o ponteiro a ≤ 10 px de tela dele; só um efeito sozinho na caixa; o fio acende): `insereNoFio` muda SÓ aquele fio (o
  `poeDepois` muda todos os leitores da origem: não serve). Se a caixa já estava ligada, sai da corrente dela antes (`spliceOut`: a corrente se
  fecha). Origem = o fim daquela caixa (`refDe`); destino = a entrada do mix/saída, ou o efeito que lê pela fileira. Fio dentro de pilha antiga
  não acende. Um Ctrl+Z volta o religar e o lugar juntos (`umPasso`). O aviso usa os NOMES (os rótulos mudam ao religar).
- **Sem segurar o clique**: direito › **mover** (a caixa segue o mouse sem botão; o clique solta igual ao arrasto, também num fio; Esc ou o
  direito desistem); **Alt+setas** = 20 px (Shift = 100), sem procurar lugar livre. Direito › **lugar automático** (só com `mp`) e, na paleta,
  **arrumar o mapa** (tira todos). Os itens novos do menu estão no contrato `dash_data.MODULES` (fonte, átomo, mistura, saída).
- Armadilha que pegou: escrever no átomo que o grafo guardou (até 100 ms velho) perde o lugar quando o eco do servidor acabou de trocar os objetos
  da mesa → `empurra`/`lugarAuto` releem a mesa (`dados()`) antes de escrever (o `soltaMov` já relia).
- Teste novo `t6_mapa_arrasta` (`FOTOA=<pasta>` = as fotos do arrasto em cima do fio). Os 3 testes que a 6a deixou velhos (`_vista_padrao_e_o_h`,
  `_vista_centra_na_cena`, `_dentro_do_relevo`: mediam "fora" pela janela e acusavam o plugue da caixa cheia) medem pelo MAPA (commit da 6a).

## 2026-12-25 — revisão do mapa, fase 1: o fio nunca passa por cima de caixa (ele escolheu pelas fotos)
O plugue do movimento ocupa o vão inteiro antes da caixa. O vão em que um fio vira ao lado dele ganha 12 px (`K.PASSA`, `viradas` no `LY`), e o mapa fica até 36 px mais
largo nas mesas de teste. Os vãos sem fio virando não mudam. Fotos: `design/revisao-mapa/fotos/fase1/`. Os outros consertos (A2 a A8): `design/revisao-mapa/ACHADOS.md`.

## 2026-12-25 — rodada 6c: o cabeçalho em colunas (ele escolheu a C)
Das 3 versões do protótipo (artefato TYyn8NP31adHyc8BAAkmr8), a **C**: quatro colunas com o título de faixa do mapa — SOM · CENA · NÍVEIS · TELÃO.
- O passo é o do mapa (caixa 184 + vão = 208, `--passo` no `#top`; `round()` do CSS): as bordas batem com as das caixas em qualquer largura; a
  sobra da janela fica no TELÃO. De 1600 px pra cima o SOM ocupa 2 colunas e mostra o TOM (abaixo disso ele já não aparecia).
- Batida e frase subiram pra linha do título do SOM (a linha de baixo não comportava); Equipamento = só o ícone, como no protótipo; a marca PRISMA saiu.
- O cabeçalho usa as cores do mapa e NÃO muda mais com a pele (as regras `body.skinned #top…` saíram), igual ao mapa.
- `#mapa` com `min-width: 0`: abaixo de ~1227 px a página passava da janela e cortava o BLACKOUT (já era assim antes).
- Teste: `t6_cabecalho_colunas`.

## 2026-12-23 — rodada 6a: o mapa não comprime (pedido dele, depois da beta.20)
Ele, olhando o mapa no app: "não gostei das dobradas, prefiro que dê pra arrastar a tela ao invés de comprimir"; "não gosto de como os knobs só
expandem quando o módulo é selecionado"; "a lente pode ser um modal, quero evitar mexer no formato das coisas". Escolhas dele (as recomendadas):
caixa livre + soltar no fio (6b), toda caixa com as linhas com barra, cabeçalho por protótipo (6c, artefato TYyn8NP31adHyc8BAAkmr8).
- **Mapa SOLTO** (`LY.monta` com `livre`): uma montagem só, toda caixa CHEIA com a largura `K.WL` (184), todas as faixas (sem janela de 4 efeitos,
  sem tira de faixas dobradas), vão fixo entre faixas (`K.VAOL`). O mapa tem o tamanho do que mostra. O FOCO NÃO MOVE caixa (o layout não depende
  dele; `mapa_layout` trava). O código do "caber" (níveis, janela, tiras, caixa dobrada) ainda está lá, sem uso: sai quando ele aprovar a 6a.
- **A vista**: a `.rola` rola nos dois sentidos; arrastar o FUNDO move (só depois de 8 px: o tremido do touchpad; soltar não vira clique; a barra
  de rolagem é do navegador); botão do meio arrasta em qualquer lugar; Ctrl+roda/pinça = zoom em volta do mouse (`zoom` CSS, 35–160%); a roda
  sozinha só rola, nunca mexe em controle; `H` = vista inicial (100%, o começo); o zoom aparece na linha de cima. Refazer o mapa guarda a rolagem;
  a caixa em foco só é trazida à vista quando o FOCO muda. A vista não volta ao reabrir (pedido dele de 18/12).
- **Lente = modal**: janela no meio, por cima do mapa, com véu (clique fora fecha; `Z`/`Esc` também); a do bloco do Q também. O Q fica no rodapé,
  por cima, e o mapa ganha folga embaixo. Nenhum painel encolhe o mapa. 2 cliques numa caixa com a lente aberta: o 1º cai no véu (fecha), o 2º
  abre a lente daquela caixa (o duplo clique agora foca a caixa antes; podia, porque o foco não mexe no layout).
- **Faixas na ordem das entradas do mix** (`MAPA.topo`, sort estável pela 1ª entrada de cada faixa; depois a da saída; as letras seguem):
  fio cruzando nas cenas dele 309 → 116 vistas (sobra a faixa que entra 2× no mix, pela fonte direto e pelo fim). Ordenar pela entrada do FIM
  da faixa piorou (fio por dentro de caixa na Zander): descartado. Efeito colateral: ligar algo no mix pode mudar a letra de uma faixa (as
  letras sempre foram posicionais; os testes comparam pelo id do átomo).
- **Ctrl+K de novo fecha a paleta** (`7bfbcd3`).
- **A conta da bateria** (`tudo.sh --lento --stress`, 5 falhas): o stress `escala` pegou o preço de toda caixa cheia — refazer o mapa de 150
  caixas 1,9 s (trava 450 ms) e 2 fps com o foco andando. 97% era o LAYOUT, e nele o `cruzes` (todo fio × todo fio) e o `livre` (todo trecho ×
  ~400 obstáculos) num mapa de 17 mil px de altura. Consertos, com o MESMO resultado (conferido caixa a caixa e ponto a ponto contra o código de
  antes, nas 11 cenas dele e no show de 150, com e sem o Q): `cruzes` com o retângulo de cada fio e uma varredura pela borda esquerda; `livre` com
  os obstáculos em ordem de altura (busca binária). E o `refaz` REUSA o layout quando a forma não mudou (o mapa solto não depende do foco):
  refazer 1949 → 69 ms, foco andando 2,6 → 44 fps, abrir 3,0 → 1,2 s; montar do zero 1,9 s → 0,27–0,33 s (trava nova no stress, ≤ 450).
  Os testes que a 6a deixou velhos: `_F4_CABE` mede "fora" pelo MAPA (rola), não pela janela; `_F3_CONFERE` aceita o plugue da caixa cheia à
  esquerda (é o desenho) e confere que ele não cai em cima de outra caixa. `transicoes_motor` passa sozinha (a instabilidade conhecida); o
  `estado` do stress é a falha antiga do id repetido `k1` (já falhava no `488ccd4`; servidor).
- `tests/mapa_layout.py` acha o node também em `~/.local/node-*/bin` (estava pulando calado e FALHAVA desde antes: as vistas de 1280 da Garage
  Fuzz com fio por dentro de caixa, 309 vistas cruzando). Vistas agora = cada foco × (sem painel, Q) no mapa solto. Teste novo `t6_mapa_solto`.

## 2026-12-25 — o mixer não tem limite de entradas (pedido: "mixer não deve mais ter limite de entradas")
- `Ctrl+K` › **mixer** (um item só: saíram "de 2 / 4 / 8 entradas"). "+ entrada" e "entrar no mix" sempre aceitam mais uma; não existe mais "mixer cheio".
- Substitui as versões 2/4/8 de 17/11. Mixer de cena antiga também fica sem limite, sem migrar: `jacks` só MARCA o mixer (entradas em ordem de `slot`).
- Servidor: caíram os cortes de 32 camadas e de `slot` < 32. O motor não mudou: já desenhava um passe por camada, então o custo na placa cresce por entrada LIGADA.
- **Mixer em qualquer etapa** (pedido: "múltiplos mixers em diferentes etapas, por exemplo para cruzar duas imagens cruas"): "cruzar com outra imagem" no menu da etapa
  e no `Ctrl+K` (`cruza` → `poeDepois`) põe um mixer DEPOIS dela; ela é a entrada de cima, então a imagem não muda até abaixar a opacidade. "+ entrada" também
  traz fonte nova (nasce ligada) e não mostra quem já entra.

## 2026-12-25 — ligar imagem na própria caixa (pedido: "não consigo selecionar fontes para o mixer", "adicionar mix logo depois das fontes", "a saída está difícil")
- O caminho existia, mas só na lente, no menu do direito e no `Ctrl+K`: a caixa do mixer vazio era um quadro preto sem nada pra clicar (ele criou três, todos vazios).
- **`+` na borda direita** de fonte, efeito e mixer: clique = "manda pra…" (**mixer aqui** em 1º, efeito, mixers, saídas, efeitos); arrastar = o fio até a caixa, que
  acende. No mixer soma uma entrada; na saída e no efeito troca o que chega; fonte não recebe; `Esc` desiste. Revê a decisão da rodada 5 ("o cabo virou a lente"): a lente fica.
- **Mixer**: "+ entrada ▾" embaixo da caixa (vazio: "+ escolher imagem ▾"); o nome de uma entrada abre a lista dela. Mixer criado pelo `Ctrl+K` já pergunta o que entra.
- **Saída**: "← A3 Contornar ▾" embaixo da caixa diz quem está no ar e troca; a lista ganhou fonte nova. Teste `t6_ligar_na_caixa`.
