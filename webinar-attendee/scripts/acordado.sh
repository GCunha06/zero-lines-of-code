#!/bin/bash
# Mantém o Mac acordado para a gravação: sistema acordado desde que arranca até FIM+15 min;
# ecrã ligado e sem bloqueio a partir de 12 h antes do INICIO (cobre a noite antes dos da manhã).
. "$HOME/Library/Application Support/webinar-attendee/comum.sh"
ATE=$(( T_FIM + 900 ))
ECRA=$(( T_INI - 43200 ))
[ "$(now)" -ge "$ATE" ] && exit 0
log "acordado: Mac mantido acordado até $(date -r "$ATE" '+%F %T')"
caffeinate -ims -t $(( ATE - $(now) )) &
ECRA_ON=0
while [ "$(now)" -lt "$ATE" ]; do
  if [ "$(now)" -ge "$ECRA" ]; then
    if [ "$ECRA_ON" = 0 ]; then
      caffeinate -d -t $(( ATE - $(now) )) &
      ECRA_ON=1
      log "acordado: ecrã mantido ligado"
    fi
    caffeinate -u -t 2
  fi
  sleep 45
done
log "acordado: terminado"
exit 0
