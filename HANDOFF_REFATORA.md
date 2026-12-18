ESTADO: EM ANDAMENTO (código pronto e entregue; o painel que não respondia foi consertado e entregue em 17/12 às 21h09; falta conferir o app com ele, item por item)
FASE ATUAL: etapas 1 a 8 feitas; o app instalado = este branch desde 17/12 · PRÓXIMO PASSO: o passo 2 abaixo, com ele (nenhum item foi confirmado por ele ainda)

## 17/12, 21h: "os botões não funcionam" (ACHADO E CONSERTADO)
- Causa: o mapa MIDI GLOBAL dele (`localStorage` `v2midiMap`, no perfil `~/.config/prisma/dash-browser`) tem `note/1/1 → btn:<id>`. Na abertura, o fader
  de Efeitos se desenha (`fader` → `reg` → `paintMidiMark` → `midiKeyOf` → `midiMapAll` → `midiAlvoExiste`, novo de 17/12) e lia `ctlStore`, declarado
  mais abaixo no script: ReferenceError no topo = o script do `dash5.html` morria na linha 3202 (sem cenas, sem mesa, sem clique)
- Os gestos não pegaram porque abrem com `localStorage` VAZIO. Teste novo: `t6_midi_mapa_de_modulo_abre` (falha no painel de `03e2c1f`, passa no de agora)
- Conserto: `midiAlvoExiste` responde "não" pra alvo de módulo até `MIDI.pronto` (última linha do script); `midiPoda` não poda antes disso
- Conferido com CÓPIA do perfil dele (pasta `Local Storage` + servidor numa cópia do app na porta 8765, PRISMA fechado): antes quebrava, agora abre com
  as 5 cenas, sem erro, e o mapa dele intacto. Entregue com ele fechado; `tuning.py` e painel antigos em `~/prisma-backup/2026-12-17-2109-antes-do-conserto-midi/`
- Às 21h16, já com o painel novo, saiu da Idle o alterador "respira" `vd1fy7w` (ligado no ângulo do Separar). Não se sabe se foi ele; está no backup acima

## 17/12, 22h: tecla FUNDO na fonte de imagem (pedido dele)
- Sem fundo → claro → escuro, ao lado do "trocar" no módulo (`OVERLAYS[].fundo`, `native._still_fundo`). Testes: `t6_fundo_da_imagem`, prova `fundo` do `quadros.py`
- Entregue SÓ em `dist/prisma/` (o PRISMA estava aberto): vale quando ele fechar e abrir. Os arquivos de antes: `~/prisma-backup/2026-12-17-2200-antes-do-fundo/`

## 17/12, 22h15: "adiciono um módulo e vem mais de um" e "liguei num knob e ligou em dois" (CONSERTADOS, só no `dash5.html`)
- Módulo a mais: a pilha mora na chave do que o módulo lê (`@-`, `@<id>#2`). Apagar pelo botão direito, ou vários com Delete, deixava a pilha
  cheia lá, e o próximo módulo que caía na chave nascia com os efeitos velhos. As cenas dele Zander e Seaport têm sobras assim gravadas: não
  precisa limpar, quem nasce em cima delas nasce limpo (`entraNo`, `semDono`). Teste: `t6_um_modulo_por_vez`
- Knob errado: soltar o cabo do alterador a poucos px de um knob ligava no PRINCIPAL do módulo, calado; a 2ª tentativa somava outro. Agora liga
  no mais perto (`knobTarget`, `zones`). Teste: `t6_cabo_no_knob_mais_perto`. O par dele (olho + distancia da Lente) não foi reproduzido num gesto só
- Entregue às 22h31 no `dist/prisma/` e na pasta de dados (o painel aberto recarregou sozinho). Antes: `~/prisma-backup/2026-12-17-2231-antes-modulo-unico/`
- Suíte de gestos: 123 ok, 1 falha que JÁ existia no commit `8def2e7` (`t6_cena_segurar`: tocar a letra de uma cena não mostra o aviso "segure Q"). Nada commitado

## 18/12: "ao conectar um novo módulo os knobs do MIDI desconectaram" (CONSERTADO, só no `dash5.html`)
- O alvo do MIDI leva a chave do módulo (= o que ele lê): um módulo novo no meio do fio mudava a chave e a `midiPoda` tomava por apagado. Agora
  `midiSegue`/`midiOnde` procuram o alvo antes de podar (knob = id do átomo; fader da mistura = o mesmo jack). Teste: `t6_midi_segue_o_modulo`
- Entregue no `dist/prisma/` e na pasta de dados. Antes: `/home/karma/prisma-backup/2026-12-18-0023-antes-midi-segue/`

## 18/12, 2h: "a mudança de cena é bugada, fica tudo preto, se ajeita depois" (CONSERTADO, `native_synth.py` + as 13 `transitions/`)
- Causa e escolhas: última entrada do `DECISOES.md`. Medido com as cenas dele numa cópia (Pre-Fuzz → Pre-Seaport → Seaport)
- Entregue no `dist/prisma/` e na pasta de dados com o app ABERTO: o motor só vale quando ele fechar e abrir. Antes: `~/prisma-backup/2026-12-18-antes-da-transicao/`
- `escurece_motor` falhava por causa do palco do repo (imagem em 44% da largura): o teste agora usa o palco inteiro e passa. `anda_motor` ("anda pra direita":
  metade da velocidade esperada) já falhava no `77f3d8d`, falta olhar

## PRÓXIMO PASSO: entregar o software FUNCIONANDO (ele fechou o PRISMA em 17/12 à noite e pediu isto; o show é 18/12, neste PC)
Não há código novo a escrever: é conferir, com ele na frente da tela, e consertar o que aparecer.
1. **Antes de ele abrir** (FEITO em 17/12 às 21h: app igual ao repo, suíte lenta rodada, ver TESTES) (PRISMA fechado; nada na porta 8765): `git status` limpo; o app igual ao repo
   (`for f in src/*.py dash5.html; do [ $f = src/tuning.py ] || cmp $f dist/prisma/$f; done`, e `diff -rq shaders dist/prisma/shaders`, idem `transitions`);
   `tests/tudo.sh` (1 min). Se a última linha de `/tmp/claude-1000/s/124040188298/scratchpad/lento3.log` não for "tudo ok" (ou o arquivo sumiu), rodar
   `tests/tudo.sh --lento` (15 min) e resolver o que falhar antes de seguir.
2. **Pedir pra ele abrir o PRISMA** (ícone, ou `./show.sh --app --monitor <saída>`) e ir um por um, ele dizendo o que vê. Parar no primeiro que falhar:
   a. abre, e as 5 cenas estão lá (Idle, Seaport, The Bombers, Zander, Garage Fuzz; as três últimas estão sem fonte ligada na saída: saem pretas, já era assim)
   b. Equipamento › Câmera mostra a imagem; › Som mexe com a música; › Telão acha a saída da processadora (`DP-n`); › MIDI vê o controlador e os botões
      dele seguem valendo
   c. trocar de cena com GO; botão direito numa cena › transição de entrada › escolher uma nova (ex.: íris) e trocar
   d. Equipamento › Arquivos › Mídia: enviar um SVG dele (transparente, proporção certa, sem esticar)
   e. roda de efeitos: Multiplicar (subir a velocidade) e Espelho duplo
   f. Equipamento › Arquivos › Cenas: salvar um arquivo com as cenas de agora (é a cópia de segurança do show)
3. **Conserto**: no repo, com teste; depois pro app com ele FECHADO: `src/*.py` (menos `tuning.py`) pra `dist/prisma/src/` e `~/.local/share/prisma/src/`,
   `dash5.html` pros dois, `shaders/` e `transitions/` só pro `dist/prisma/` (o app sincroniza ao abrir). `native_synth.py`, `ritmo.py` e
   `dash_server.py` só valem reabrindo. Antes de mexer: copiar `~/.local/share/prisma/src/tuning.py` pra `~/prisma-backup/<data-hora>/`.
4. **Se a versão nova atrapalhar o show**: fechar o PRISMA e rodar `~/prisma-backup/2026-12-17-antes-da-entrega/VOLTAR.sh` (testado numa cópia; as
   cenas ficam, o programa volta ao de antes). Perde: SVG, transições novas, Multiplicar, Espelho duplo, Equipamento novo.
5. Com o show rodando: não rodar teste, suíte nem motor em cópia neste PC. Push, release e merge são dele: perguntar, não fazer.

## A ENTREGA (a regra "nada antes de 19/12" caiu: ele, em 17/12, "é pra fazer tudo agora")
- Ensaio antes de entregar, com o executável e as 5 cenas dele em cópia, versão velha e nova lado a lado: mesma imagem, 0 diferença nas cenas, 60 fps,
  log limpo. NÃO ensaiado: câmera (a cópia nunca abre `/dev/video*`), telão e MIDI de verdade
- Backup inteiro em `~/prisma-backup/2026-12-17-antes-da-entrega/` (`dist-prisma/`, `dados/`, `VOLTAR.sh`)
- Mudou pra ele: Equipamento inteiro (lista com luzes); um bumbo = 1 batida (cena que anda pelo kick fica 2 a 4 vezes mais lenta) e o BPM detectado muda;
  o TAP é um clique no visor da música; com a grade ligada e nenhum som a troca leva 1 s; a bandeja de fontes sumiu (mais fontes = mixer)

FEITO:
- Fase 1 (medidor + linha de base): `33f01c8`; números em `design/refatora/MEDIDAS.md`
- Pedido extra, uma fonte = um arquivo: `f53333a`
- Fase 2 (plano): `b150b26`
- Fase 3a: som `bec6e8b`, knobs `c70d624`, painel `46c9eb5`, vídeo na placa `f6d1aa1`, espera sem girar `aa9ce8a`
- Fase 3b: espiada do kick `e4725eb`, espiada dos níveis `0270b77`, PRÓXIMA cena já aberta `1039987`
- Pedidos de 17/12: um bumbo = 1 batida `1dcaf89`; MIDI `1d69b22`
- 17/12, etapas 1 e 2: suíte inteira verde no `8f5a3e0`; detector de tempo novo (`ritmo.Tempo`); `show.sh --app`
- 17/12, etapa 3, 1ª metade: o "1", dobro/metade e contratempo (`Tempo.MOLDE`, `tests/tempo_banco/`)
- 17/12, etapa 3, 2ª metade: sem tempo firme a grade vai no bumbo `8509dd7`; o visor apaga `294b2ad`; o TAP saiu da barra `7d58355`
- 17/12, etapa 4: o medidor ganhou o caminho `ataque` (`b9b48ae`); caixa, chimbal e golpe espiados entre os blocos (o commit seguinte)
- `59c6e87` (QUADRO TARDE): o `roda-painel` não tem
- 17/12, etapa 5: o Equipamento inteiro, commits "equipamento 1/7" a "7/7" (lista com luzes, Arquivos, Som, Telão, MIDI/Teclas/Luzes, Lugar, Câmera) +
  documentação + conserto da prévia velha (abaixo). Escolhas no `DECISOES.md` (última entrada de 12-17)
- 17/12, fim do multisource: `f852c88` (mais fontes = um mixer; cabo puxado de entrada vazia e solto no vazio abre a lista)
- 17/12, etapa 6: `bf72f91` (`src/arquivo_cenas.py`, rotas `/cenas-*`, ficha "Cenas" em Equipamento › Arquivos, `tests/cenas_motor.py`)
- 17/12, pedidos: SVG como fonte (`svgPng` no `dash5.html`), átomos Multiplicar e Espelho duplo (`Duplo.frag`), `// anda:` no motor
  (`dash_data.anda_passo`, `tests/anda_motor.py`)
  Commit `daff1cf`
- 17/12, etapa 7: 13 transições em 4 famílias, compiladas na abertura; `tests/transicoes.py` e `transicoes_motor.py`; a lista de cenas fecha quando o
  botão "arquivo" abre a página
- 17/12, etapa 8: pesquisa de síntese visual em `design/refatora/PESQUISA.md` (3 propostas no `BACKLOG.md`, nenhuma construída); revisão de uso por
  foto: saíram a dica errada do GO e o ✓ vazio em Telão › Conferido

NÃO FEITO: conferir no equipamento de verdade; os 3 caminhos da pesquisa; o resto do `BACKLOG.md`

ESPERA O USUÁRIO: o arquivo de cenas é cópia (padrão) ou o documento do show? · qual caminho da pesquisa construir · push, release e merge

SHOW (18/12, NESTE PC, com o app instalado = este branch desde 17/12, 19h30; não haverá notebook; ele ainda não conseguiu ligar no telão):
- Processadora: Grecko, "LED video processor" de 1U (foto de 17/12). Entradas DVI, HDMI1 (a acesa), HDMI2, VGA, USB, SDI. Os números da telinha não dão
  pra ler. No rack há uma caixa com antenas, pelo texto um extensor HDMI sem fio
- A placa tem 1 HDMI (ocupada pelo monitor) e 3 DisplayPort livres: telão + monitor pede adaptador DP → HDMI. A saída nova deve aparecer como `DP-n`
- Abrir com `./show.sh --app --monitor <saída>` ou pelo ícone. **Sem `--app` o `show.sh` abre este branch, com as cenas do repo**
- O app não tem telas em Equipamento › Telão (`SCREENS` vazio): a saída ocupa o quadro inteiro e a processadora é que encaixa no LED
- Protetor, bloqueio e apagar a tela estão ligados no Cinnamon (15 e 30 min); o código do app não os desliga
- Cenas do app: ele as esvaziou de propósito em 17/12. Cópia das cheias em `~/prisma-backup/2026-12-17/`, se um dia quiser

ATRASO (ms, mesma máquina, mediana; início → agora, medidos em sessões diferentes): knob até 90% 195 → 63 · kick 50 → 21 a 30 · grave 62 → 41 a 52 ·
caixa 35 → 31 (média 36 → 28) · chimbal 35 → 24 · golpe 36 → 24 ·
câmera sem ganho (varia de 7 a 19 entre sessões) · trocar de vídeo na cena 11 → ~180, sem preto (custo aceito) · GO com PRÓXIMA 219 → 32
(só nesta sessão; no corte seco havia 186 ms de preto) · CPU dos ffmpeg depois de uma transição 64 → 30%

DECISÕES PELO PADRÃO: `DECISOES.md`, as entradas de 2026-12-16 e 12-17

TESTES: 17/12, 21h, `tudo.sh --lento`: self-checks e todos os testes de motor verdes; gestos 118 de 120. Dos 2, `cabo_clique_clique` passa sozinho; `t6_telao`
("um padrão de teste") falha sozinho, IGUAL com o painel de `03e2c1f`: a máquina estava com carga 19 (o PRISMA dele aberto + um render de vídeo de outra
conversa); o teste põe `lastPM` sem enviar e o SSE o desfaz depois de `TOUCH_MS`. REPETIR com a máquina livre: `tests/dash_gestos.py t6_telao`.
Os 8 gestos de MIDI passam, com o novo. Antes, no `ad2945a`: tudo verde menos 1 gesto de 120, corrigido
NÃO testado: telão, MIDI Mix e câmera de verdade; arquivo de cenas grande (1 GB); Windows (CI); `--stress`. As fotos e os testes usam monitores e
controlador de mentira

ARMADILHAS:
- Os gestos abrem com perfil de navegador NOVO; o dele guarda mapa MIDI, pele e ajustes. Defeito que "só acontece com ele" = repetir com cópia do perfil
- Prévia da saída: o motor só lê a tela enquanto alguém pede. O 1º `/frame?which=out` depois de uma pausa vem vazio (204) e o de verdade chega em ~0,15 s;
  antes vinham 2 quadros velhos (o `escurece_motor.py` acusou como anti-estrobo quebrado; o filtro estava certo)
- Duas suítes ao mesmo tempo: portas 8799/9333 são fixas no `dash_gestos.py`; numa `git worktree` trocar as duas e copiar a `media/` (fora do git)
- Branch `refatora-atraso`, sem push
- `medir_atraso.py` copia `src/` a cada rodada: não editar durante a medida. Pra editar enquanto mede, rodar numa `git worktree`
- Nada mais rodando durante a medida: um teste em paralelo somou 3 ms no kick. `MEDIR_VISIVEL=1` abre uma janela na tela
- `ritmo.py` e `native_synth.py` só valem reabrindo o app (na entrega: os dois + `dash_server.py` juntos)
- Espiada dos ataques: mexeu na margem (`ritmo.ESPIA_ATAQUE`) = conferir as repetições com os bateristas do banco, não só o atraso (`MEDIDAS.md`)
- Mudou pra ele com a entrega: o Equipamento mudou inteiro (`dash5.html`, `dash_server.py`, `native_synth.py` e `plat.py` juntos, reabrindo o app); um bumbo conta 1 batida (cena que anda por kick fica 2 a 4 vezes mais lenta) e o BPM vai mudar (antes errava na maioria:
  LFO e envelope ajustados de ouvido com o BPM errado andam noutra velocidade). E mais duas: o TAP mudou de lugar (clique no visor), e com a grade
  ligada e nenhum som a troca leva 1 s (era na hora)
- `Tempo.tem` = "dá pra confiar no relógio"; `conf` sozinha engana no silêncio digital (1 bumbo dava 1,0). Quem decidir algo pela batida usa `tem`
- O banco do tempo mora em `~/.cache/prisma-tempo/` (1,2 GB, refeito por `tests/tempo_banco/banco.py`). Ajustar só com `nota.py`; `--prova` é a
  conferência final
- `medir_tempo.py` nas músicas dele não serve de alvo: três delas ficam no acaso em qualquer versão, e não se sabe o BPM certo da "musica lua"
- GO antes de 0,25 s de PRÓXIMA marcada, ou 2 cliques direto na cena = o vídeo abre na hora, como antes
- O texto do botão GO no `dash5.html` diz que a seguinte vira a próxima; desde 06/12 fica sem PRÓXIMA (a wiki foi corrigida, o dash não)
- vdpau com Ctrl+Alt+F não foi testado
