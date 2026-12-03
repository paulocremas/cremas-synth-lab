# Inventário — o painel do duplo clique e as cenas/bancos (fase 0, 2026-12-03)

Fotos em `antes/` (`tests/estetica.py` = todas as superfícies; `tests/paineis_foto.py` = o painel de CADA tipo + cenas com bancos).
Código: `renderCtl` → `renderModCtl` (átomo) · `renderSrcCtl` (fonte e "o nó") · `renderMixCtl` (mistura/saída) · `renderCtlNode`
(alterador) · `layerCtl`/`layerMovSection` (cada entrada) · `knobRows`/`modEditor`/`presetBox` (movimento). Abre com 2 cliques no corpo,
direito parado no corpo, ou direito num controle › "abrir o painel".

Legenda da coluna **leigo?**: ✓ entende pelo rótulo · ~ entende lendo o `title` · ✗ só lendo o código / o histórico.
Coluna **destino** = proposta do [PLANO.md](PLANO.md) (fase 1/2).

## A. Achados gerais (o que a foto mostra)
1. **O painel repete o módulo.** O fader de OPACIDADE, o OLHO (liga/desliga a entrada), o LIGA do átomo e o lixo já estão no módulo
   no canvas; no painel aparecem de novo, maiores (o fader verde de 100% domina a foto da fonte e da mistura).
2. **A fonte que vai pra 3 lugares = 3 blocos iguais** (`p1-fonte`: "Vai para" × 3, cada um com mistura, olho, fader, 3 movimentos,
   "entra em", "sai em") → painel de 700 px de altura com rolagem pra uma CÂMERA.
3. **O átomo tem DOIS cabeçalhos** (o do átomo + o "o nó" embaixo, com nº, nome, olho e lixo de novo).
4. **Evento (RELÓGIO E SOM) e MÃO: o duplo clique não faz nada** (`p6-evento`, `p7-mao`) — gesto inconsistente.
5. **Frases longas** no painel (alterador: 4 linhas de explicação; saída: 3 linhas) — contra a regra "rótulos curtos".
6. **Ícone sem texto** no cabeçalho do átomo (espelho, variações) — só o `title` diz o que é.
7. **Legado à vista**: "lê a fonte crua → ler o fio A", "só na batida", "região (v4)" — botões de cena antiga, nomes de versões velhas.
8. Painel de **cenas**: transição/grade/dura (o RARO) estão NO TOPO, antes do banco e da lista (o FREQUENTE); o nome do banco na barra
   de cima fica cortado ("SHOW SEX… M…" em `p8`); cada linha tem PRÓX + ⚙ + tag (NO AR/PRÓXIMA) + R-n — o nome da PRÓXIMA vira "M…"
   (`p10`); a ⚙ abre o editor EMBAIXO da lista, fora da vista com 10 cenas (`p9`); **clicar numa cena PÕE NO AR na hora** (o erro mais
   caro num show — Ableton/QLab separam escolher de disparar).

## B. Painel do ÁTOMO (`p2-atomo`, `05-painel`)
| Controle | O que faz | Já existe em | Leigo? | Destino |
|---|---|---|---|---|
| nº + ícone + NOME | identifica; `title` = descrição | plaqueta do módulo | ✓ | sai (o módulo já diz) |
| ícone ESPELHO | nó novo com o MESMO átomo (knobs compartilhados) | Alt+Shift+arrastar | ✗ | menu do direito: "espelhar (mesmos knobs)" |
| ícone VARIAÇÕES | 4 mutações fora do ar (`openVariants`) | — | ✗ | menu do direito: "variações (4 sugestões)" |
| ícone LIXO | tira o átomo, a corrente se fecha | Delete | ✓ | menu do direito: "apagar" |
| ×  | fecha | Esc / clicar fora | ✓ | some com o painel |
| declaração ♪/vê | o átomo usa som / imagem | — | ~ | some (o pictograma já diz) |
| ENTRADA B: fonte crua / ↺ 1 quadro atrás | o que a B lê sem cabo | — (o cabo na B) | ~ | menu: "entrada B sem cabo: fonte crua / quadro anterior" (✓) |
| MEMÓRIA: semear/limpar agora, semeia em, limpa em | átomo com estado | — | ✗ | menu: "semear agora", "limpar agora"; o evento = cabo do RELÓGIO E SOM (já é o padrão "evento vira cabo") |
| MOVIMENTO: lista knob → "parado/pulsa…" | qual knob tem movimento | tampa acesa + alterador no canvas | ~ | sai: popover NO KNOB (direito no knob › "movimento…") |
| modEditor (presets, tirar, só neste, abrir…: modo/forma/ciclo/fase/passos/evento/ataque/queda/fontes) | edita o movimento | o ALTERADOR (corpo no canvas, mesmo `mod.sinal`) | ✗ (o "abrir…") | popover ancorado no knob/alterador: presets à vista, "ajustar…" com o resto |
| mistura (normal/soma/tela/multiplicar/clarear) | blend do átomo | — | ✓ | menu: "mistura ▸" (submenu com ✓) |
| "lê a fonte crua → ler o fio A" | legado | — | ✗ | migração automática (some) |
| "só na batida" | legado (= movimento pulsa) | alterador | ✗ | migração automática (some) |
| dispara (`on_*`) | liga/desliga de átomo | SELETOR no módulo (tecla) | ✓ | sai (já está no módulo) |
| "região (v4) → máscara" | legado | — | ✗ | migração automática (some) |
| "o nó" (= painel da fonte inteiro) | ver C | — | — | ver C |

## C. Painel da FONTE / "o nó" (`p1-fonte`)
| Controle | O que faz | Já existe em | Leigo? | Destino |
|---|---|---|---|---|
| OLHO do cabeçalho | liga/desliga em todas as saídas | olho de cada entrada na mistura/saída | ~ | menu: "tirar do ar / pôr no ar" |
| LIXO | tira a caixa | Delete | ✓ | menu: "apagar" |
| vem de: ir / desligar | vai até a origem; corta o fio A | clicar no fio; direito no fio › ir à origem / tirar | ~ | sai (o fio já faz) |
| VAI PARA × N: botão do destino | vai até a mistura | direito no fio › ir ao destino | ✓ | sai (o fio já faz) |
| … nº + nome da entrada | ir até o nó | o cabo | ✓ | sai |
| … mistura `<select>` | blend da ENTRADA (camada) | — | ✓ | menu do direito NA LINHA da entrada no mixer/saída: "mistura ▸" |
| … OLHO | liga/desliga a entrada | olho do mixer/saída | ✓ | sai (duplicado) |
| … fader OPACIDADE | opacidade da entrada | fader do mixer/saída | ✓ | sai (duplicado) |
| … abaixa no kick / pulsa / respira | movimento na opacidade | alterador no jack "opac"/fader | ~ | popover do fader (direito › "movimento…") |
| … entra em / sai em | evento liga/desliga a camada (`acao`) | cabo verde do RELÓGIO E SOM no fader/olho (`acao alterna`) | ✗ | popover do fader: "entra em ▸ / sai em ▸" (mantém o dado `acao.liga/desliga`) |
| fonte: preencher | encaixe na saída | — | ~ | menu: "preencher a tela ✓" |
| fonte: auto-nível | brilho constante | — | ~ | menu: "auto-nível ✓" |
| fonte: rebate (vídeo) | vai e volta | — | ✓ | menu: "rebater (vai e volta) ✓" |
| fonte: som do vídeo | o som do vídeo move os átomos | — | ~ | menu: "usar o som deste vídeo ✓" |
| SÓ ONDE (máscara): fora dela passa / recortar | o que passa fora da máscara | — | ✗ | menu (só com máscara): "fora da máscara ▸ passa a entrada / recorta" |
| … juntar e / ou | 2+ máscaras | — | ✗ | menu (só com 2+): "máscaras ▸ onde todas / onde qualquer uma" |
| … chips das máscaras | ir até cada máscara | o próprio módulo de máscara | ✓ | sai |

## D. Painel da MISTURA / SAÍDA (`p3-mistura`, `p4-saida`)
| Controle | O que faz | Já existe em | Leigo? | Destino |
|---|---|---|---|---|
| nome (campo) | renomear | — | ✓ | menu: "renomear…" (campo no próprio menu) |
| LIXO | apagar | Delete | ✓ | menu: "apagar" |
| no palco (é uma saída / mistura) + 3 linhas de texto | mistura ↔ saída | roda (escolher saída/mixer) | ~ | menu: "virar saída / virar mistura" |
| ENTRADAS × N (= C, cada linha) | blend, olho, fader, movimento, entra/sai | linhas do mixer/saída no canvas | — | direito na LINHA da entrada (ver C) |
| Átomos depois da mistura (texto) | dica | — | ~ | sai |
| No palco: palco inteiro / tela N | onde a saída fica no palco | Equipamento › TELÃO | ~ | menu: "no palco ▸ inteiro / tela N"; "posição e tamanho…" abre o TELÃO |

## E. Painel do ALTERADOR (`p5-alterador`, `06-painel-alterador`)
| Controle | O que faz | Já existe em | Leigo? | Destino |
|---|---|---|---|---|
| nome + "alterador · move N knob" | identifica | plaqueta | ✓ | sai |
| parágrafo de 4 linhas | explica o que é | — | ~ | 1 linha no menu ("Alterador: um sinal que mexe knobs") |
| LIXO / × | apagar / fechar | Delete | ✓ | menu "apagar" |
| move: knob × | vai até o knob / solta | os cabos âmbar | ✓ | sai (o cabo já mostra e tira) |
| SINAL: presets + "abrir…" | a receita | o osciloscópio + seletor no corpo | ~ | popover ancorado no alterador (o mesmo do knob) |

## F. RELÓGIO E SOM, MÃO
Duplo clique não abre nada (inconsistente). Destino: duplo clique = enquadrar, igual a todos.

## G. CENAS E BANCOS (`07-cenas`, `p8`, `p9`, `p10`)
| Controle | O que faz | Já existe em | Leigo? | Destino (fase 2) |
|---|---|---|---|---|
| barra: ◀ [banco › cena ▾] ▶ | anda no banco; abre o painel | MIDI BANK/teclas | ~ (nome cortado) | banco e cena em 2 linhas legíveis; ◀ ▶ ficam |
| barra: PRÓX nome · GO | standby + disparar | espaço, SEND ALL | ✓ | GO diz "→ nome" |
| ☀ (imagem da cena) | SCENE_GRADE | — | ✗ | menu da cena: "cor da cena…" |
| + (nova cena) | cena com o estado atual | — | ✓ | fica, com texto "+ cena" |
| grade / dura / entra com | quantização, duração, transição | — | ~ | seção "TRANSIÇÃO" recolhida embaixo |
| BANCO DE CENAS `<select>` | escolher banco | BANK ◀ ▶ | ✓ | ABAS (fichas) de banco |
| + / ⚙ do banco | criar / renomear-apagar | — | ~ | "+ banco" na fila de abas; renomear/apagar no direito da aba |
| REC ARM = cenas 1–8 (página) ‹ › | página dos REC ARM | SOLO+BANK | ~ | a GRADE de 8 é a página |
| linha da cena: clique | PÕE NO AR | tecla, MIDI | ✓ mas perigoso | clique = PRÓXIMA; ▶ da linha ou duplo = no ar |
| linha: direito / segurar | PRÓXIMA | — | ✗ (só `title`) | direito = menu da cena |
| linha: PRÓX | marca PRÓXIMA | direito/segurar | ✓ | sai (o clique faz) |
| linha: ⚙ (renomear, tecla, tirar do banco, apagar) | edita a cena | — | ~ (abre fora da vista) | menu do direito da cena, ancorado |
| linha: tag NO AR / PRÓXIMA, R-n | estado + REC ARM | LED do MIDI Mix | ✓ | estado = a COR/LED da ficha (igual ao aparelho) |
| arrastar a linha | ordem | — | ✓ | fica |
| "pôr neste banco: + X" | cenas fora do banco | — | ~ | BIBLIOTECA ("todas as cenas") à parte, "+" ou arrastar pro banco |
