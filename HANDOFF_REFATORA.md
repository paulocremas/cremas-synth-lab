ESTADO: EM ANDAMENTO
FASE ATUAL: 3 — redução do atraso (3a fechada) · PRÓXIMO PASSO: fase 2 curta (`design/refatora/PLANO.md`: o que sobra em cada caminho, em
ms) e daí 3b, começando pelo som (bloco da FFT: 1024 amostras = 23 ms) e pela abertura do vídeo da PRÓXIMA cena

FEITO:
- Fase 1 (medidor + linha de base): `33f01c8`; números em `design/refatora/MEDIDAS.md`
- Pedido extra, uma fonte = um arquivo: `f53333a`
- Fase 3a: som `bec6e8b`, knobs `c70d624`, painel `46c9eb5`, vídeo na placa `f6d1aa1`, espera sem girar `aa9ce8a`
- `59c6e87` (QUADRO TARDE) era trabalho pronto sem commit de outra sessão; testado e commitado neste branch; o `roda-painel` não tem

NÃO FEITO: fase 0 (pesquisa; o pedido do atraso passou na frente), fase 2 (plano), 4–6 (Equipamento, docs finais)

ATRASO (ms, mesma máquina, mediana): knob até 90% 195 → 63 · kick 50 → 35 · grave 62 → 55 · câmera 7 → 10 (dentro da variação, sem ganho) ·
trocar de vídeo 11 → 168, sem preto (custo aceito) · CPU do motor com vsync 121 → 55%, dos ffmpeg 119 → 63%

DECISÕES PELO PADRÃO: `DECISOES.md`, as duas entradas de 2026-12-16 (bandeja de cena antiga é largada; suavização; vdpau e o risco dele;
ordem das fases)

TESTES: verdes — `tudo.sh`, gestos (108), `quadros.py --contra cc6f7da` (0 de diferença), `leitor`, `video_motor`, `escurece_motor`,
`fechar_motor`. NÃO rodados: `--stress`, Windows (CI), o notebook do show

ARMADILHAS:
- Show em 18/12: nada vai pro app, pro `roda-painel` nem pro remoto antes de 19/12. Branch `refatora-atraso`, sem push
- `medir_atraso.py` copia `src/` a cada rodada: não editar durante a medida. `MEDIR_VISIVEL=1` abre uma janela na tela
- A câmera varia 10–18 ms entre sessões com o mesmo código: só comparar com `--contra`, 4+ rodadas
- Medir no notebook antes de entregar (outra placa = outro caminho de decodificação)
- vdpau: trocar de terminal (Ctrl+Alt+F) não foi testado
