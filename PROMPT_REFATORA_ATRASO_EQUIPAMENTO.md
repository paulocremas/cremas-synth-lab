# PROMPT — menos ATRASO (refatoração de fundo) + EQUIPAMENTO repensado + pesquisa de síntese visual (autopiloto)

HANDOFF: HANDOFF_REFATORA.md

<!-- COMO RODAR (sugestão de esforço):
     fases 0–2 (pesquisa, medida, plano: decidem todo o resto) no esforço máximo, poucas sessões:
       EFFORT=max   MODEL=claude-fable-5-2 ./rodar_prompt.sh PROMPT_REFATORA_ATRASO_EQUIPAMENTO.md 4
     depois as fases 3–6 (implementar, provar, entregar) em xhigh, o mesmo comando continua pelo handoff:
       EFFORT=xhigh MODEL=claude-fable-5-2 ./rodar_prompt.sh PROMPT_REFATORA_ATRASO_EQUIPAMENTO.md 30
     (high só se o limite de uso apertar: a fase 3 mexe no motor e precisa de raciocínio longo pra não quebrar o show.) -->

Responda sempre em pt-BR. Repo `cremas-synth-lab`. Leia antes de tudo: `CLAUDE.md`, `DECISOES.md` ("O que vale hoje"), o fim do
`BACKLOG.md` (em especial **"Caminho da imagem — depois do show de 18/12/2026"** e a revisão de design), `design/revisao-design/ARQUITETURA.md`,
`design/revisao-design/PESQUISA.md` (o que já foi pesquisado: não repita, aprofunde) e a memória do projeto (`MEMORY.md`: visão "super
sintetizador de imagem", estética vem do canvas, notebook com TOUCHPAD, peles todas escuras, **preferir tirar a acrescentar**, modo único).
Se o arquivo de HANDOFF existir, ele manda: continue de onde parou.

## O pedido do usuário (nas palavras dele)
1. "**Refatoração completa** [...] em relação a **diminuir o delay**, podendo mudar até coisas principais do projeto se necessário."
2. "**Pesquise a fundo referências de sintetização visual.**" (+ "pesquisa para upgrade")
3. "**Review de usabilidade e disposição das informações da parte de EQUIPAMENTOS**. Quero que fique tudo **mais simples e intuitivo** e
   **coisas inúteis sejam removidas**, pode **repensar o design** dessa parte."

## O SHOW VEM PRIMEIRO (18/12/2026) — limites que não se negociam
- O show é em **18/12/2026**, **nesta máquina** (mudou em 17/12: não haverá notebook), com o app instalado. **Nada deste trabalho chega lá antes de
  19/12/2026** (confira `date`): trabalhe no branch **`refatora-atraso`** (crie a partir do `roda-painel` na 1ª sessão), **sem push**,
  sem tag/release, **sem entrega no app** (`dist/prisma/`, `~/.local/share/prisma/`) antes de 19/12. Depois de 19/12, entrega só no fim
  de fase com tudo verde. Merge no `roda-painel`/`master` é do usuário.
- O app do usuário pode estar ABERTO (porta 8765). Nunca mexa no dash aberto dele (arrastar GRAVA no `tuning.py` vivo), nunca troque a cena
  dele, nunca mate o processo dele. Motor inteiro só numa CÓPIA com `PRISMA_PORT`, HOME próprio e `--screen` (modelo:
  `tests/escurece_motor.py`); nunca `--device /dev/video0` (prende a câmera do show).
- Dados do usuário são sagrados: cenas, bancos, `tuning.py`, CASAS (`/casa`), mídia, mapas MIDI do localStorage, perfis de áudio.
  Formato novo = migração que lê o velho (modelo: `migrate_graph`/`migrateGraph`). Backup no scratchpad antes de mexer em formato.
- **Pare** (handoff `ESTADO: PRECISA DO USUÁRIO` + motivo) só se: uma mudança puder PERDER trabalho dele sem volta; os testes ficarem
  vermelhos sem causa achada depois de 3 tentativas honestas; ou a fase 2 concluir que o ganho exige trocar a LINGUAGEM/o motor inteiro
  (ex.: sair do Python no caminho quente) — aí entregue o plano com números e espere.
- Fora isso: **decida pelo melhor padrão da pesquisa**, registre em `DECISOES.md` como "decidido pelo padrão (reverter se pedido)" e siga.
- Regras do CLAUDE.md valem todas (plat.py, travas na ordem, `_tx`, contrato `dash_data.MODULES` antes de controle novo, `if False:` do
  `launcher.py`, hot-reload, 60 fps, nada de análise no laço GL). Limites do `tests/stress.py escala` = TRAVA CONTRA PIORA: não afrouxar.

## Modo de trabalho: UMA FASE (ou sub-fase) POR SESSÃO + HANDOFF
Cada sessão é nova (o `rodar_prompt.sh` chama de novo). Faça uma fase (divida as grandes: 3a, 3b…) → testes verdes → commit (pt-BR, com a
linha de co-autoria do sistema) → **atualize o HANDOFF** → resumo de 5 linhas. A cada passo que valha não refazer: handoff + commit
`wip: …` (o LIMITE DE USO corta no meio de um comando). Início de sessão: `git status` — trabalho sem commit de sessão que caiu é PRA
CONTINUAR (nunca checkout/reset/stash por cima). HANDOFF curto (histórico longo em `design/refatora/DIARIO.md`):
```
ESTADO: EM ANDAMENTO | FEITO | PRECISA DO USUÁRIO (motivo)
FASE ATUAL: <n — nome> · PRÓXIMO PASSO: <o 1º a fazer na próxima sessão>
FEITO: <fases fechadas, com o commit>
ATRASO (ms, mesma máquina): <tabela curta: caminho · antes · agora>
DECISÕES PELO PADRÃO: <lista curta, onde estão no DECISOES.md>
TESTES: <o que roda, o que falha e por quê>
ARMADILHAS: <o que a próxima sessão precisa saber>
```
Só escreva `ESTADO: FEITO` quando a fase 6 fechar.

## Fases

### Fase 0 — PESQUISA A FUNDO (antes de mudar qualquer coisa)
WebSearch "extended" quando o "standard" vier raso; vá às FONTES (manual, código, palestra, paper), não ao resumo. Saída:
`design/refatora/PESQUISA.md`: por referência, o que ela faz, a fonte (link) e **o que serve pro PRISMA** (ou por que não).
- **Síntese visual (o "upgrade")**:
  - Sintetizadores de vídeo analógicos/modulares: LZX Industries (Visionary, Expedition/Gen3: TBC2, Memory Palace, Vidiot), Sandin Image
    Processor, Rutt/Etra, Paik/Abe, Critter & Guitari (EYESY/ETC), Erogenous Tones (Structure), Sleepy Circuits (Hypno). Como pensam
    oscilador/rampa/chave/keyer/feedback como SINAL — compare com o vocabulário do CLAUDE.md (onda/sinal) e os átomos (`shaders/ATOMO.md`).
  - Software: TouchDesigner (TOPs/CHOPs, cook por demanda, `Perform mode`), Resolume Arena/Wire, VDMX, Notch, vvvv gamma, Max/Jitter,
    Hydra, cables.gl, Synesthesia, Isadora, NestDrop/MilkDrop. O que eles fazem pra ter POUCO atraso e o que oferecem que falta aqui.
- **Atraso (o "delay")** — técnicas com número, de fonte:
  - GPU: upload sem cópia (PBO, buffers mapeados persistentes), dupla × tripla bufferização, vsync × `glFinish`, ritmo de quadro (frame
    pacing, prazo absoluto), `GL_ARB_sync`, leitura de volta assíncrona; moderngl × PyOpenGL (custo por chamada no Python).
  - Vídeo/câmera: v4l2 direto (mmap) × ffmpeg em pipe, flags de baixo atraso do ffmpeg (`-fflags nobuffer`, `-flags low_delay`,
    `-probesize`, `-analyzeduration`), decodificar MJPEG na GPU (NVDEC/nvjpeg/VAAPI), GStreamer `appsink` (`sync=false`, `drop=true`),
    tamanho de buffer do pipe, quantos quadros cada fila segura.
  - Áudio → imagem: tamanho de janela e salto da FFT, PipeWire quantum/latência (`PIPEWIRE_LATENCY`), parec `--latency-msec`, detecção de
    ataque com pouco atraso (fluxo espectral, janela curta só pro ataque), suavização que não atrasa (One Euro, previsão).
  - Controle → imagem: MIDI/knob → POST → estado → quadro; WebMIDI direto × servidor; o `_smooth` (quanto atraso ele mete) .
  - Python: GIL, threads × processos + memória compartilhada, onde um módulo nativo (C/Rust/Cython) se paga.
- **Equipamento / configuração** (usabilidade): Resolume "Advanced Output", MadMapper, TouchDesigner (Window COMP, Perform), QLab (Video
  Outputs/Surfaces), Millumin, Ableton/Bitwig (preferências de áudio/MIDI, controller scripts), VCV Rack, OBS (configurações → fontes).
  Padrões: assistente "chegou no lugar" × abas soltas; detecção automática × formulário; o que fica escondido até precisar; como mostram
  que algo está CERTO (verde) sem encher a tela.

### Fase 1 — MEDIR o atraso (linha de base; nada muda antes disso)
Um medidor único, reproduzível e sem câmera do show: `tests/medir_atraso.py`, que roda o native INTEIRO numa cópia (`PRISMA_HIDDEN=1`,
`--screen`, porta própria) e mede, em ms (média, mediana, p95, pior), cada CAMINHO de ponta a ponta:
1. **controle → imagem**: um POST de knob (como o dash/MIDI manda) até o 1º quadro com o valor novo no `flip` (carimbe no quadro);
2. **som → imagem**: um ataque sintético entrando na captura (um sink nulo/loopback do PipeWire tocando um clique) até o quadro que reage;
3. **câmera/fonte → imagem**: quadro carimbado (nº em binário, como `tests/medir_video.py`) do ffmpeg até o `flip`;
4. **vídeo ▶ → quadro** (`tests/medir_play.py` já existe: reaproveite) e **troca de cena** (pedido → quadro novo);
5. fps da saída, ms/quadro, tremido (desvio do intervalo) — com a cena mais pesada das cenas de teste.
O `PRISMA_LAT` (câmera apontada pra tela) continua sendo a prova FÍSICA final; o medidor novo é o que roda em toda mudança. Rode a linha
de base 3× (a máquina carregada mexe no número) e grave em `design/refatora/MEDIDAS.md`. O script precisa rodar no NOTEBOOK também
(é a máquina do show): sem caminho fixo, sem GPU específica.

### Fase 2 — DIAGNÓSTICO + PLANO
Para cada caminho da fase 1: liste TODA fila, buffer, `sleep`, espera de ritmo, suavização e cópia entre a origem e o `flip` (com arquivo
e função), e o orçamento em ms de cada um (medido, não chutado). Depois o PLANO (`design/refatora/PLANO.md`): cada mudança com ganho
esperado em ms, risco, como provar, e ordem por (ms ganhos ÷ risco). **Pode propor mudar coisas principais** (processo separado pro
caminho quente, leitor de câmera sem ffmpeg, moderngl, PBO, outra arquitetura de threads, FFT em outro tamanho, menos suavização) — o
usuário autorizou; troca de LINGUAGEM do motor = parar e perguntar (ver limites). Encaixe aqui o "Refatorar o `main()`" e o
"Desempenho" do BACKLOG (Caminho da imagem): o que deles reduz atraso vem antes.

### Fase 3 — REFATORAÇÃO do atraso (sub-fases, uma mudança por commit)
Cada mudança: medir ANTES e DEPOIS **na mesma sessão** (`tests/medir_atraso.py`, várias amostras); `tests/quadros.py --anterior` igual
pixel a pixel quando a imagem não devia mudar (diferença esperada = explicar e regravar a referência); `tests/leitor.py`, self-checks,
`tests/tudo.sh`; stress sem afrouxar. Ganho que não aparece no número = reverter (não deixe código "mais rápido" que não é).
Atenção ao que o CLAUDE.md fixa e que você pode precisar mudar: `pace_t`, `_smooth`, `fps=30` antes do `scale`, `CONTENT_RES`, o
`_pool_reader`, a FFT curta/longa do `ritmo.py` — mudou um fundamento = atualize o CLAUDE.md e a wiki no mesmo commit.

### Fase 4 — EQUIPAMENTO: inventário + nova disposição (desenho antes do código)
Hoje (`dash5.html`, `#eq`, abas `Entrada · Saída · Telão · Luzes · Arquivos · Controle`; `EQ_GROUP`; caixas: Áudio, Tempo e tom,
Canais por instrumento, Mais ajustes, Entrada, Saída, Janela de saída, Proteção, Calibração do telão, Telas do palco, Calibração por
tela, Rede, Mapear com a câmera, Mapa do palco, Aparelhos, Mídia, Módulos, Transições, MIDI, Teclas).
1. **Inventário** (`design/refatora/EQUIPAMENTO.md`): CADA controle — o que faz, rota/chave do `tuning` que mexe, quando se usa
   (preparo no lugar × ao vivo × nunca), quem mais chega nele (atalho, toast, menu), e veredito **fica / junta / some** com a
   evidência (grep de uso, se a chave é lida no native, se o resultado aparece na tela). Inútil = nada lê, duplicado, ou só faz sentido
   pra quem escreveu o código.
2. **Disposição nova**: pense o Equipamento pelo que o usuário FAZ, não por subsistema. Sugestão a testar contra a pesquisa: um fluxo
   "**chegou no lugar**" (telão → som → câmera → luzes → salvar a CASA) com cada passo dizendo se está CERTO, e o resto (arquivos, MIDI,
   teclas) fora do caminho. Aproveite o que já existe e prova coisas: `tests/ficha_hdmi.py` (EDID, modo, espelhado, faixa de cor,
   protetor, replug) pode virar o passo "telão" dentro do app; CALIBRAR SILÊNCIO e os perfis de áudio, o passo "som".
3. **Desenhos** (HTML estático no estilo do book de `design/revisao-design/index.html`: antes × depois, com as peças do canvas — a
   estética vem do canvas, peles escuras, legível no notebook, gesto sem arrastar obrigatório). Decida pelo padrão e registre.

### Fase 5 — EQUIPAMENTO: implementar
Contrato `dash_data.MODULES` primeiro (`t6_contrato_dos_modulos`), depois o dash. Tudo que sai: a chave do `tuning` continua sendo lida
(ou migrada), nada some do disco do usuário. Cada bug/gesto novo vira teste em `tests/dash_gestos.py`; rode a suíte de gestos (`--lento`)
antes de fechar. Fotos antes/depois (`tests/paineis_foto.py`, `tests/estetica.py`). Medir o dash (`tests/medir_dash.py`): o Equipamento
aberto não pode baixar o fps do canvas.

### Fase 6 — revisão final de usabilidade + docs
Percorra o fluxo "chegou no lugar" do zero como o usuário (notebook, touchpad, sem ler código) e anote o que ainda trava; corrija o que
for pequeno, o resto vai pro BACKLOG. Atualize: verbetes da `docs/wiki.html` que mudaram, `docs/index.html` (glossário/`linkify`),
`DECISOES.md`, `BACKLOG.md`, CLAUDE.md (enxuto). Entrega no app só se a data ≥ 19/12/2026 e tudo verde. Handoff `ESTADO: FEITO` com a
tabela final de atraso (antes × depois, por caminho) e a lista do que foi removido do Equipamento.
