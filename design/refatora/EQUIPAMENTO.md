# Equipamento: inventário e disposição nova (fase 4, 17/12/2026)

FEITO em 17/12 (7 commits, "equipamento 1/7" a "7/7"); as escolhas do código estão no `DECISOES.md`. Abaixo, o desenho como foi aprovado. Para ver: abrir `design/refatora/equipamento/index.html` no navegador (antes × depois, com um protótipo que
clica). Aprovado pelo usuário em 17/12, com as respostas padrão.

**Como foi levantado.** Leitura do `dash5.html` (`#eq`), das rotas do `dash_server.py` e de quem lê cada chave no motor. "Uso" = o que está gravado em
13 cópias do `tuning.py` desta máquina (10 na pasta do app, entre a atual e as antigas, 2 no backup de 17/12 e a do repo). Isso prova o que foi
**salvo**, não o que foi só olhado. O que mora no navegador (mapas MIDI, LEDs, teclas) não foi lido.

## O problema em números (janela 1366×768)

| Aba hoje | Telas de rolagem | Controles à vista | Palavras |
|---|---|---|---|
| Entrada, simples | 2,9 | 23 | 209 |
| Entrada, avançado | 4,1 | 123 | 399 |
| Saída | 1,8 | 37 | 150 |
| Telão (3 vistas) | 1,8 a 2,0 | 40 a 45 | 199 a 247 |
| Luzes | 1,4 | 9 | 113 |
| Arquivos | 6,2 | 193 | 305 |
| Controle | 3,1 | 35 | 540 |

No protótipo: Telão 1,4 telas e 15 controles (hoje Saída + Telão = 82); Som 1,0 e 12; Efeitos 2,7 e 66; as outras, até 1,1.
São números do desenho, não do programa pronto.

## A ideia

As abas são os subsistemas do código. No lugar do show a pergunta é outra: **o que falta pra funcionar aqui?** As abas viram um **trilho à esquerda**
(igual ao da roda de módulos), e cada linha tem uma **luz** e uma frase curta: Telão, Som, Câmera, MIDI, Luzes. Abrir a gaveta já responde. O que não é do lugar
(Arquivos, Teclas) fica embaixo, sem luz.

1. **A luz**: verde = pronto; amarela = falta você fazer algo; vermelha = não funciona; apagada = não usa. Sempre com a frase, nunca só a cor.
2. **Linha que dobra**: o que se mexe pouco fica fechado e mostra o valor de agora ("Proteção: anti-estrobo desligado").
3. **Ação só no escolhido**: renomear e apagar aparecem na peça clicada, não em 88 linhas.
4. **Lugar**: um nome guarda telão + som + câmera + luzes. Junta as duas listas de hoje, "casa" e "perfil".

Referências: no Resolume a lista de telas fica à esquerda e o detalhe à direita, e o padrão de teste é um item só
([Advanced Output](https://resolume.com/article/21), [Output Setup](https://resolume.com/article/20)). O QLab 5 junta os avisos numa lista, incluindo
configurações que pedem atenção ([5.0](https://hn.jakechampion.name/reader/https://qlab.app/release-notes/5.0)). Esconder o raro atrás de um 2º nível:
[NN/g](https://www.nngroup.com/articles/progressive-disclosure/). Lido por trecho de busca, não pela página inteira.

## Inventário

Quando: **L** = ao chegar no lugar · **V** = ao vivo · **R** = raro · **N** = nenhum uso achado. Veredito: **fica**, **junta** (com outro), **dobra** (fechado, com o valor à vista), **some** (da tela; a chave gravada segue
sendo lida).

### Entrada → Som
| Controle | Chave / rota | Quando | Veredito | Evidência |
|---|---|---|---|---|
| fonte de áudio | `/input` | L | fica | ganha o medidor ao lado |
| recarregar | `loadInputs` | R | some | recarrega ao abrir a página; o Socorro também tem "recarregar listas" |
| calibrar silêncio + estado | `SILENCIO`, `/silencio` | L | fica | é ele que acende a luz do Som |
| simples / avançado | navegador | – | some | vira a linha "As 8 faixas" |
| volume, kick, grave, médio, agudo + 1 knob cada | `AMP_SCALE`, `KICK_THRESHOLD`, `BAND_GATE` | L, V | fica | é a parte boa da aba |
| auto-ganho | `BAND_PEAK_DECAY` | L | fica | o app está em "rápido" |
| selo "comprimida / muito baixo" | – | V | fica | vira o aviso da página |
| perfil: abrir, salvar, apagar | `AUDIO_PERFIS` | N | junta em "Lugar" | 0 de 13 arquivos |
| faixas ativas (geral) | `BANDS_ENABLED` | N | some | 13 de 13 no padrão; cada faixa já tem o seu liga |
| sobreposição | `HZ_OVERLAP` | N | some | 13 de 13 no padrão |
| espectro com as bordas | `FREQ_BAND_HZ` | R | dobra | mexido no app |
| 8 colunas (liga, limiar, ativa/teto, Hz, solta, ataque, memória) | `BANDS_OFF`, `BAND_GATE`, `BAND_*` | R | dobra, **uma faixa por vez** | hoje são 10 colunas com rolagem lateral e nomes um por cima do outro |
| volume: solta, ataque | `AMP_SMOOTHING`, `AMP_ATTACK_RATIO` | R | dobra | "volume" é a 1ª ficha das faixas |
| kick: pulso, piso, decay mín, máx | `KICK_DECAY_*`, `KICK_FADE_FLOOR` | R | dobra ("Como o kick apaga") | o app tem valores próprios |
| kick: decay fixo, aquecimento | `KICK_DECAY`, `KICK_WARMUP_CHUNKS` | N | some | só valem nos primeiros instantes depois de abrir |
| grave ×, médio ×, agudo ×, os 2 cortes | `*_SCALE`, `*_HZ` | N | some | só alimentam `u_bass/u_mid/u_treble`, lidos por `image.frag` e 7 clássicos; nenhum átomo |
| ataque, soltura, memória gerais | `ATTACK_RATIO`, `SMOOTHING`, `PEAK_DECAY` | N | some | os mesmos 3 sinais, o desenho do espectro e a análise de imagem; cada faixa tem os seus |
| canais por instrumento | `CHANNELS`, `/channels` | N | some | nenhum com fonte nos 13; `u_chan` só no `image.frag`. **Funciona** (um canal pode mandar no kick) |
| TAP, ×2, ÷2, "1", automático, BPM, tom | `/tap`, `/tempo-cmd` | V | some daqui | iguais no painel do visor. O alvo MIDI do TAP hoje é registrado neste botão: mudar antes |
| cor do tom | `KEY_COLORS` | R | junta em Luzes | pinta o visor, as luzes em "tom" e 1 clássico (Tonalidade) |
| **Imagem, entrada e saída**: 2 prévias, 16 mapas, 26 leituras | `/out-analysis`, `/frame` | N | **some** | 64% da altura da aba; não controla nada. "Luz" e "movimento", que movem knobs, seguem calculados |
| analisar a saída | `OUT_ANALYSIS_ENABLED` | N | some, passa a 0 | ligado nos 13: o motor copia a saída da placa 15 vezes por segundo mesmo sem ninguém olhando. Ganho ainda não medido |

### Saída + Telão → Telão
| Controle | Chave / rota | Quando | Veredito | Evidência |
|---|---|---|---|---|
| monitor | `/output` | L | fica, em cartões | o nome que o telão declara ajuda mais que "DP-1" |
| detectar telão, aviso "mapear agora" | `/detect-output`, `/outputs` | L | junta no cartão ("novo: usar") | já é consultado a cada 2 s |
| ↻ reabrir | `/output again` | L, V | fica | pedido de 15/12 |
| tela cheia | `/output` | L | some | escolher um monitor já é tela cheia |
| tamanho, = mídia, fixar em, P/M/G | `/output` | R | junta em "numa janela" | só valem sem monitor |
| fps 24/30/50/60 | `OUTPUT_FPS` | R | dobra | 60 nos 13 |
| gráfico do fps, tabela (render, janela, mistura, shader, monitores) | – | N | some | o fps já está no PROGRAMA; erro de shader e fps baixo, no Socorro |
| anti-estrobo, força | `LIMITS` | L | dobra | desligado no app. A força aparece com ele ligado |
| proteção ligada | `LIMITS.on` | N | some | duplica os dois de baixo. Quem tem `on = 0` abre com os dois desligados |
| a partir de N flashes/s | `LIMITS.limiar` | N | some | 3 em todos |
| brilho máximo | `LIMITS.bright` | R | dobra | 100% em todos |
| webcam virtual (3 controles) | `VCAM` | N | dobra | nunca gravada |
| calibração do telão, 16 knobs | `OUTPUT_GRADE` | L | 4 à vista, 12 dobrados | 7 fora do neutro no app |
| calibração **ligada** | `OUTPUT_GRADE.on` | R | some | "zerar" + desfazer |
| padrão de teste **e** teste por bloco | `OUTPUT_GRADE.test`, `/map-test` | L | junta num só | com painéis = por bloco; sem = o geral. Sai do ar ao deixar a página |
| calibração por tela, 16 knobs repetidos | `SCREENS[].grade` | N | junta | vira "vale pra: telão inteiro / painel 1" |
| palco, raster, saídas no palco | `SCREENS`, `PIXEL_MAP` | L | dobra ("Vários painéis") | vazio no app. Abre sozinha se houver painel. O editor é o mesmo |
| pixel map (liga) | `PIXEL_MAP.on` | L | some | ligado = existe painel no sinal. Painel só em metros segue como hoje |
| + coluna, faixa, 16:9, painel, desenhar | `/screens` | L | junta em "+ painel ▾" | 5 botões |
| dividir em grade, desenhar bloco, tabelas de números | `/screens` | L | fica, no editor | – |
| identificar, exportar PNG | `/map-test` | L | fica, no editor | – |
| casa: abrir, salvar, apagar | `CASAS`, `/casa` | N | junta em "Lugar" | 0 de 13 |
| **novo:** a tela vai apagar sozinha? | – | L | entra | hoje só `tests/ficha_hdmi.py` confere. A luz vem da inibição medida, não só do tempo no Cinnamon |

### Câmera (página nova, com o que já existe)
Hoje a câmera pelo nome só se escolhe editando o `tuning.py` (`CAM_NAME`). A página mostra a imagem, o nome, o modo e se ela sumiu. É a única página a mais.

### Luzes
| Controle | Quando | Veredito | Evidência |
|---|---|---|---|
| procurar na rede, mapear com a câmera, + aparelho | L | fica: 3 botões na página vazia | 0 luz nos 13 |
| universos, canais, espera | R | dobra dentro de "achar com a câmera" | – |
| mapa do palco, lista, IP, luzes seguindo a saída | L | fica; só aparece com a 1ª luz | hoje são 4 caixas vazias |

### Arquivos
| Controle | Quando | Veredito | Evidência |
|---|---|---|---|
| lista de 89 linhas | R | **vira peças por família, com o pictograma e a busca** | o material e o desenho já são os da roda |
| 39 clássicos no meio da lista | N | dobra no fim | a roda não oferece nenhum; 15 aparecem em cena ou pilha guardada |
| `image.frag`, Fundo, Luma | N | some da lista | internos; não dá pra apagar o 1º |
| "não roda" e "⚠" | R | fica, no topo da lista | nenhum hoje |
| renomear, apagar × 88 | R | só na peça escolhida | eram 176 botões. Diz em quantas cenas está |
| mídia, enviar, soltar | L | fica, em peças | "+ enviar" é a última |
| transições, a padrão | R | peças que **mostram** a passagem; clique = padrão | serve pra etapa 7 |
| criar novo `.frag` / `.glsl` | R | um botão no fim | – |
| recarregar × 3 | R | some | relê ao abrir a página |

### Controle → MIDI e Teclas
| Controle | Quando | Veredito | Evidência |
|---|---|---|---|
| desenho do MIDI Mix | L, V | fica, **e passa a ser clicável** | clicar = o que faz, trocar, tirar |
| aprender, soft takeover | L | fica | a frase "soft takeover" sai |
| REC ARM = cenas, cenas no MIDI | L | dobra ("Cenas nos botões") | sem o MIDI Mix continua sendo o caminho |
| LEDs: 9 estados, 2 velocidades, nota do GO, testes, animação | R | dobra, sem cortar | são todos pedidos dele |
| listas de mapas, apagar todos | R | dobra ("Todos os mapas") | é a lista que sobra pra outro controlador |
| 24 linhas de teclas | R | página própria, em 3 grupos | gesto de mouse sai: está na wiki |
| números: 1–9, F, Num | R | dobra | – |

## Defeitos achados no caminho (consertar junto)
- A linha de cada mapa MIDI herda um tracejado roxo: a classe `.mk` é também a da máscara do módulo (`dash5.html`, `hwTag`).
- Avisos citam abas que não existem mais: "Equipamento › Áudio" (Socorro) e "Equipamento › Telas" (telão detectado).
- Saída e Telão usam o mesmo ícone.

## O que não pode quebrar
- Chave que some da tela **continua lida**: o som das cenas dele não muda. `CASAS` e `AUDIO_PERFIS` antigos abrem como Lugar (a casa só mexe no telão; o perfil, só no som).
- Links que abrem uma aba: aviso da proteção, Socorro, painel do tempo, menu da saída ("posição no palco"), toast do telão. `EQ_GROUP` já traduz nomes velhos.
- Testes que usam os elementos de hoje: `t6_equipamento_abas`, `t6_entrada_simples`, `t6_telao`, `t6_midi_botao_da_cena` e os do TAP.
- Gaveta ≤ 640 px, o canvas à vista, tudo com clique (sem arrastar obrigatório).

## Ordem do código (um commit por passo)
1. Trilho com as luzes, por cima das páginas de hoje. 2. Arquivos (a queixa dele). 3. Som: tira Imagem, Tempo e tom e os ajustes mortos; faixa por vez. 4. Telão = Saída + Telão.
5. MIDI clicável e Teclas. 6. Lugar (junta casa e perfil). 7. Câmera. Medir a cada passo: `tests/medir_dash.py`, gestos, e o motor antes × depois do passo 3.
