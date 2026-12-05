#!/usr/bin/env bash
# AUTOPILOTO: roda um PROMPT_*.md sem interrupções, UMA SESSÃO NOVA DO CLAUDE CODE POR FASE, passando o bastão pelo arquivo de
# HANDOFF que o prompt nomeia (linha "HANDOFF: <arquivo>"). Cada sessão começa com o contexto limpo, lê o handoff, faz uma fase,
# atualiza o handoff e sai; o laço chama a próxima.
#
#   ./rodar_prompt.sh PROMPT_REVISAO_DESIGN.md          # até 15 sessões
#   ./rodar_prompt.sh PROMPT_REVISAO_DESIGN.md 30       # até 30
#   EFFORT=max MODEL=opus ./rodar_prompt.sh PROMPT_...  # esforço/modelo
#   DRY=1 ./rodar_prompt.sh PROMPT_...                  # só mostra o que faria
#   PERM=bypassPermissions ./rodar_prompt.sh ...        # sem NENHUMA checagem (por sua conta; o padrão "auto" já não pergunta)
#
# Para quando: o handoff diz "ESTADO: FEITO" ou "ESTADO: PRECISA DO USUÁRIO", 2 sessões seguidas dão erro, o handoff não muda em
# 2 sessões seguidas, ou acabam as sessões.
# LIMITE DE USO ("hit your 5-hour limit · resets 1:30am") não conta como erro: espera até o horário da volta e segue
# (4 limites seguidos = para). Ctrl+C para na hora. Logs: ~/.cache/prisma-autopiloto/<prompt>-<data>/sessao-N.log
set -u
cd "$(dirname "$0")"
P=${1:?uso: ./rodar_prompt.sh PROMPT_X.md [max_sessoes]}
MAX=${2:-15}
[ -f "$P" ] || { echo "não achei $P"; exit 1; }
H=$(sed -n 's/^HANDOFF: *//p' "$P" | head -1 | tr -d '\r '); H=${H:-HANDOFF.md}
CL=$(command -v claude || ls -d "$HOME"/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude 2>/dev/null | sort -V | tail -1)
[ -n "$CL" ] && [ -x "$CL" ] || { echo "não achei o executável do claude (instale o Claude Code ou abra no VS Code)"; exit 1; }
LOG=${XDG_CACHE_HOME:-$HOME/.cache}/prisma-autopiloto/$(basename "$P" .md)-$(date +%Y%m%d-%H%M)
mkdir -p "$LOG"
trap 'echo; echo "parado (Ctrl+C). Retome com o mesmo comando: o handoff guarda onde parou."; exit 130' INT
echo "prompt: $P · handoff: $H · claude: $CL · logs: $LOG"
erros=0; parado=0
for i in $(seq 1 "$MAX"); do
  estado=$(grep -m1 '^ESTADO:' "$H" 2>/dev/null | cut -d: -f2- | sed 's/^ *//')
  case "$estado" in FEITO*|PRECISA*) echo "o handoff diz: $estado — fim."; break;; esac
  antes=$(md5sum "$H" 2>/dev/null || echo nada)
  msg="$(cat "$P")

---
AUTOPILOTO — sessão $i de no máximo $MAX, sem ninguém pra responder (não pergunte nada: decida e registre).
Leia $H (se existir) e continue de onde parou. Faça UMA fase (ou a próxima sub-fase), deixe os testes verdes, commit,
entregue, ATUALIZE $H e termine com um resumo de 5 linhas."
  echo "== sessão $i — $(date '+%d/%m %H:%M') — $LOG/sessao-$i.log"
  if [ -n "${DRY:-}" ]; then echo "$CL -p <prompt de $(echo "$msg" | wc -l) linhas> --permission-mode ${PERM:-auto} --effort ${EFFORT:-high} ${MODEL:+--model $MODEL}"; break; fi
  "$CL" -p "$msg" --permission-mode "${PERM:-auto}" --effort "${EFFORT:-high}" ${MODEL:+--model "$MODEL"} > "$LOG/sessao-$i.log" 2>&1
  rc=$?
  tail -n 8 "$LOG/sessao-$i.log"
  # LIMITE DE USO ("hit your 5-hour limit · resets 1:30am"): nao e' erro — espera o horario da volta (+2 min) e segue.
  # Sem horario legivel = 30 min. 4 limites seguidos sem sessao boa no meio = para (limite semanal?).
  if grep -qiE "hit your .*limit|out of usage" "$LOG/sessao-$i.log"; then
    esperas=$((${esperas:-0} + 1))
    [ $esperas -ge 4 ] && { echo "4 limites de uso seguidos — parei. Retome depois com o mesmo comando."; break; }
    volta=$(grep -oiE "resets [0-9]{1,2}(:[0-9]{2})? ?[ap]m" "$LOG/sessao-$i.log" | head -1 | sed -E 's/^resets //I')
    agora=$(date +%s); alvo=$(date -d "$volta" +%s 2>/dev/null || echo 0)
    if [ -z "$volta" ] || [ "$alvo" -eq 0 ]; then alvo=$((agora + 1800)); elif [ "$alvo" -le "$agora" ]; then alvo=$((alvo + 86400)); fi
    alvo=$((alvo + 120))
    echo "(limite de uso: esperando até $(date -d "@$alvo" '+%d/%m %H:%M'))"
    sleep $((alvo - agora))
    continue
  fi
  esperas=0
  if [ $rc -ne 0 ]; then erros=$((erros + 1)); echo "(saiu com erro $rc)"; else erros=0; fi
  [ $erros -ge 2 ] && { echo "2 sessões seguidas com erro — parei. Veja os logs."; break; }
  if [ "$(md5sum "$H" 2>/dev/null || echo nada)" = "$antes" ]; then parado=$((parado + 1)); else parado=0; fi
  [ $parado -ge 2 ] && { echo "o handoff não mudou em 2 sessões — parei pra não girar em falso. Veja os logs."; break; }
done
echo "fim. Estado: $(grep -m1 '^ESTADO:' "$H" 2>/dev/null || echo 'sem handoff')"
