ESTADO: EM ANDAMENTO
FASE ATUAL: 3 — redução do atraso (3b: som e PRÓXIMA cena, fechada) · PRÓXIMO PASSO: item 4 do `design/refatora/PLANO.md` (espiada dos
ataques: caixa, chimbal, golpe). Antes, dar ao `medir_atraso.py` um caminho que meça esses eventos. Depois, fase 4 (Equipamento)

FEITO:
- Fase 1 (medidor + linha de base): `33f01c8`; números em `design/refatora/MEDIDAS.md`
- Pedido extra, uma fonte = um arquivo: `f53333a`
- Fase 2 (plano): `b150b26`
- Fase 3a: som `bec6e8b`, knobs `c70d624`, painel `46c9eb5`, vídeo na placa `f6d1aa1`, espera sem girar `aa9ce8a`
- Fase 3b: espiada do kick `e4725eb`, espiada dos níveis `0270b77`, PRÓXIMA cena já aberta `1039987`
- Pedido extra de 17/12: um bumbo = 1 batida (`ritmo.Kick`)
- Pedidos extras de 17/12 no MIDI: luz do BOTÃO que seguia acesa e a marca nova (`dash5.html`). No app só depois de 19/12
- `59c6e87` (QUADRO TARDE) era trabalho pronto sem commit de outra sessão; o `roda-painel` não tem

NÃO FEITO: fase 0 (pesquisa), 4–6 (Equipamento, docs finais)

ATRASO (ms, mesma máquina, mediana; início → agora, medidos em sessões diferentes): knob até 90% 195 → 63 · kick 50 → 25 · grave 62 → 45 ·
câmera sem ganho (varia de 7 a 19 entre sessões) · trocar de vídeo na cena 11 → ~180, sem preto (custo aceito) · GO com PRÓXIMA 219 → 32
(só nesta sessão; no corte seco havia 186 ms de preto) · CPU dos ffmpeg depois de uma transição 64 → 30%

DECISÕES PELO PADRÃO: `DECISOES.md`, as três entradas de 2026-12-16 (a última: margem da espiada; câmera e 🔊 da PRÓXIMA não abrem antes)

TESTES: verdes — `tudo.sh --lento` inteiro (108 gestos) e `quadros.py --contra 18f6d39`. NÃO rodados: `--stress`, Windows (CI), o notebook
do show

ARMADILHAS:
- Show em 18/12: nada vai pro app, pro `roda-painel` nem pro remoto antes de 19/12. Branch `refatora-atraso`, sem push
- `medir_atraso.py` copia `src/` a cada rodada: não editar durante a medida. Pra editar enquanto mede, rodar numa `git worktree`
- Nada mais rodando durante a medida: um teste em paralelo somou 3 ms no kick. `MEDIR_VISIVEL=1` abre uma janela na tela
- `ritmo.py` e `native_synth.py` só valem reabrindo o app (na entrega: os dois + `dash_server.py` juntos)
- Desde 17/12 um bumbo conta 1 batida (`Kick._nova`, a pedido): cena que anda por kick fica 2 a 4 vezes mais lenta que no app de hoje. Avisar na entrega
- GO antes de 0,25 s de PRÓXIMA marcada, ou 2 cliques direto na cena = o vídeo abre na hora, como antes
- O texto do botão GO no `dash5.html` diz que a seguinte vira a próxima; desde 06/12 fica sem PRÓXIMA (a wiki foi corrigida, o dash não)
- Medir no notebook antes de entregar (outra placa = outro caminho de decodificação); vdpau com Ctrl+Alt+F não foi testado
