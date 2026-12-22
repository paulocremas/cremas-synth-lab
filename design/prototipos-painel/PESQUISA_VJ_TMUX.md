# Pesquisa da rodada 3: terminal, VJ, switcher e envelope

Feita em 21/12/2026. Complementa `design/revisao-design/PESQUISA.md` (VCV, TouchDesigner, Resolume, Bitwig, Ableton e QLab já estavam lá; aqui só entra o que faltava).

**Como ler:** `lido` = abri a página ou o código e a frase está lá. `busca` = só vi o resumo na busca, não confirmei. A coluna "entra no desenho" é sempre conclusão minha.

## 1. Terminal: painéis, foco e teclas

| O que faz | Fonte | Entra no desenho |
|---|---|---|
| tmux: a mesma tecla (`prefix z`) abre e fecha o zoom, e a janela ganha a marca `Z` na linha de status. O zoom do tmux ocupa a janela inteira e esconde os outros painéis. | lido: [tmux.1](https://raw.githubusercontent.com/tmux/tmux/master/tmux.1) | Z abre e fecha a lente, com aviso fixo no alto. As vizinhas encolhem, não somem: esconder tudo foi o defeito da D. |
| tmux: `prefix q` mostra o número de cada painel e o dígito pula pra ele. | lido: [tmux.1](https://raw.githubusercontent.com/tmux/tmux/master/tmux.1) | Todo lugar tem coordenada (A3, M, G1) e 1 a 5 pula de nível. |
| tmux: painel ativo com borda de outra cor e, se quiser, setas. Cada tecla tem uma frase de explicação e `prefix ?` lista todas. | lido: [options-table.c](https://raw.githubusercontent.com/tmux/tmux/master/options-table.c), [key-bindings.c](https://raw.githubusercontent.com/tmux/tmux/master/key-bindings.c) | Foco = borda laranja + título invertido (dois sinais, não só a cor). `?` lista as teclas. |
| Zellij: painéis empilhados mostram "só a linha do título" de todos menos um. | lido: [stacked panes](https://zellij.dev/news/stacked-panes-swap-layouts/) | Cena grande: faixa sem foco dobra. No nosso caso ficam também a imagem, quem mexe e o valor. |
| Zellij: a barra do pé troca as teclas mostradas conforme o modo. | busca: [tutorial](https://zellij.dev/tutorials/basic-functionality/) | Linha de teclas muda com o contexto (Z vira "fecha a lente"). |
| Zellij: predefinição "Unlock-First" pra não disputar teclas com os programas. | lido: [FAQ](https://zellij.dev/documentation/faq.html) | Conferi as teclas do painel de hoje antes de propor (tabela no fim da página da rodada 3). |
| lazygit: `1` a `5` pula de painel, `+` e `_` trocam o tamanho, o painel em foco pode crescer sozinho ("accordion"). | lido: [Config.md](https://raw.githubusercontent.com/jesseduffield/lazygit/master/docs/Config.md) | A faixa em foco fica aberta e as outras dobram sozinhas. |
| btop: teclas ligam e desligam cada caixa; todo botão com a letra destacada também aceita clique; tela pequena demais avisa e diz o tamanho que precisa. | lido: [README](https://raw.githubusercontent.com/aristocratos/btop/main/README.md), [btop.cpp](https://raw.githubusercontent.com/aristocratos/btop/main/src/btop.cpp) | Q abre e fecha "quem mexe". Teclado e mouse fazem o mesmo. O que não cabe dobra e avisa, nunca corta calado. |
| k9s: caminho de onde você está ("breadcrumbs") e `?` com as teclas da hora. | lido: [README](https://raw.githubusercontent.com/derailed/k9s/master/README.md) | Rodapé com "faixa A › 2 efeitos da faixa › neon › espessura 62 ← F7". |

## 2. Programas de VJ

| O que faz | Fonte | Entra no desenho |
|---|---|---|
| Resolume: a primeira camada é a de baixo, cada uma tem seu modo de mistura ("Add" de fábrica). Efeito da composição entra "depois que as camadas foram misturadas". | lido: [layers](https://resolume.com/support/en/layers), [effects](https://resolume.com/support/en/effects) | Os cinco níveis com nome: efeito da faixa e efeito geral são colunas diferentes, com o MIX no meio. |
| Resolume: no modo de atalhos a tela muda de cor conforme o protocolo; há lista de todos os atalhos, com repetidos em vermelho. | lido: [midi-shortcuts](https://resolume.com/support/en/midi-shortcuts) | "Quem mexe" (Q) é essa lista, mas da cena toda: MIDI, alterador, som e tecla. |
| TouchDesigner: cada nó mostra o ícone ou a própria imagem; a cor do campo diz se o valor é fixo, expressão, exportado ou ligado. | lido: [Node Viewer](https://docs.derivative.ca/Node_Viewer), [Parameter Dialog](https://derivative.ca/UserGuide/Parameter_Dialog) | Imagem de cada etapa sempre visível. A cor da barra diz quem mexe. |
| VDMX: inspetor que segue o que está escolhido; botão "Detect" pra achar o controle. Não achei nele uma lista geral de ligações. | lido: [inspectors](https://docs.vidvox.net/vdmx/vdmx_inspectors), [data io](https://docs.vidvox.net/vdmx/vdmx_data_io) | O rodapé segue o foco. |
| Synesthesia: três bancos (da cena, os que valem pra tudo, e mídia). O Master não é gravado no preset. | lido: [controls](https://app.synesthesia.live/docs/manual/controls.html) | Mesma separação entre faixa e geral; master na SAÍDA. |
| Fóruns do Resolume: fader que pula, pedido de "pick-up", mapa MIDI que sumiu. | busca (o fórum recusou a leitura): [72483](https://resolume.com/forum/viewtopic.php?p=72483), [91250](https://www.resolume.com/forum/viewtopic.php?p=91250) | A pegada aparece no próprio controle, com o lado pra onde mexer. |

MadMapper e Modul8: não achei página que servisse. Smode: só o resumo da busca.

## 3. Switcher de vídeo

| O que faz | Fonte | Entra no desenho |
|---|---|---|
| ATEM: verde é o que está em preparo, vermelho é o que está no ar. CUT troca na hora; AUTO fica vermelho enquanto a transição dura; PREV TRANS mostra a transição antes. | lido: [manual ATEM Mini](https://documents.blackmagicdesign.com/UserManuals/ATEM_Mini_Manual.pdf) | **É o contrário do nosso** (aqui verde = no ar). Mantive o verde, que você já decidiu, mas "NO AR" vai sempre escrito junto. |

## 4. Quem mexe e envelope

| O que faz | Fonte | Entra no desenho |
|---|---|---|
| Bitwig: o valor de agora aparece mesmo com modulação; ao ligar, os destinos possíveis acendem; uma aba lista cada parâmetro com quem mexe nele e quanto. | lido: [modulation system](https://www.bitwig.com/userguide/latest/the_unified_modulation_system/) | Barra com a faixa, o traço branco no valor de agora e a etiqueta de quem mexe. Escolher um em Q acende os alvos. |
| Bitwig: no takeover, branco é o valor do programa e a cor é onde a mão está; quando se encontram, os dois ficam da cor. | lido: [manual em PDF](https://downloads.bitwig.com/documentation/Bitwig%20Studio%20User%20Guide%20English.pdf) | É o desenho da pegada: traço branco em 62, traço azul em 31. |
| Ableton 12: takeover "None / Pick-Up / Value Scaling" e lista de mapeamentos com mínimo e máximo. O manual não mostra nenhum sinal de pegada na tela. | lido: [MIDI remote](https://www.ableton.com/en/live-manual/12/midi-and-key-remote-control/) | Mostrar já é ganho. |
| Dirtywave M8: envelope inteiro como valores com nome, editado só com setas (vertical = passo grande, horizontal = pequeno) e ajuda no pé da tela. | lido: [manual do M8](https://cdn.shopify.com/s/files/1/0455/0485/6229/files/m8_operation_manual_v20230630.pdf) | Os cinco valores do ADSR escritos nos três lugares; a curva ajuda, não substitui. |

Não achei manual que mostre o **lado** pra onde mexer o fader, nem o **ponto andando** na curva. Os dois são ideia minha (o ponto, sua, no prompt).

## 5. Os sete princípios (conclusão minha)

1. **A mesma tecla entra e sai**, e um aviso fixo diz que está ligado. (tmux)
2. **Encolher não é esconder.** A vizinha perde barra e tamanho, nunca o valor nem quem mexe. (contra o zoom do tmux)
3. **Todo lugar tem endereço** escrito na tela (A3, M, G1) e uma tecla que pula pra lá. (tmux, lazygit)
4. **A mistura é um lugar que se vê**, e a ordem das faixas na tela é a ordem das camadas. (Resolume)
5. **Quem mexe está no próprio controle, com caminho de volta.** Escolher quem mexe acende tudo que ele move, com a contagem. (Bitwig)
6. **O valor do programa e a posição da mão são duas marcas**, com o lado pra onde mexer. (Bitwig, mais a direção)
7. **Cor nunca sozinha, e nada cortado calado.** O nome vai junto; o que não cabe dobra e avisa. (btop, ATEM)
