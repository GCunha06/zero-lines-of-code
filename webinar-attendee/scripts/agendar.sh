#!/bin/bash
# Cria e carrega os agendamentos do webinar configurado em webinar.conf.
# Uso: agendar.sh            -> agenda (acordado: INICIO-36h; gravar: INICIO-10min)
#      agendar.sh retirar    -> retira os agendamentos (não voltam a correr)
#      agendar.sh estado     -> mostra o que está agendado
. "$HOME/Library/Application Support/webinar-attendee/comum.sh"
U=$(id -u)
LA="$HOME/Library/LaunchAgents"
USADOS="$HOME/Library/Caches/webinar-attendee/agendamentos-usados"

plist() {  # nome hora_epoch run_at_load
  local n="$1" t="$2" ral="$3"
  cat > "$LA/local.webinar-attendee.$n.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>Label</key><string>local.webinar-attendee.$n</string>
	<key>ProgramArguments</key>
	<array><string>/bin/bash</string><string>$D/$n.sh</string></array>
	<key>StartCalendarInterval</key>
	<dict>
		<key>Month</key><integer>$(date -r "$t" +%-m)</integer>
		<key>Day</key><integer>$(date -r "$t" +%-d)</integer>
		<key>Hour</key><integer>$(date -r "$t" +%-H)</integer>
		<key>Minute</key><integer>$(date -r "$t" +%-M)</integer>
	</dict>
	<key>RunAtLoad</key><$ral/>
	<key>StandardOutPath</key><string>$PASTA/launchd-$n.log</string>
	<key>StandardErrorPath</key><string>$PASTA/launchd-$n.log</string>
</dict>
</plist>
EOF
  plutil -lint "$LA/local.webinar-attendee.$n.plist" >/dev/null || echo "ERRO no plist $n"
}

case "${1:-agendar}" in
  retirar)
    mkdir -p "$USADOS"
    mv "$LA"/local.webinar-attendee.acordado.plist "$LA"/local.webinar-attendee.gravar.plist "$USADOS/" 2>/dev/null
    echo "agendamentos retirados (os que estão a correr terminam sozinhos)"
    ;;
  estado)
    for n in acordado gravar; do
      launchctl print "gui/$U/local.webinar-attendee.$n" 2>/dev/null | grep -E 'state =' | sed "s/^/$n: /" || echo "$n: não carregado"
    done
    ls "$LA"/local.webinar-attendee.*.plist 2>/dev/null
    ;;
  agendar)
    mkdir -p "$LA"
    [ "$(now)" -ge "$T_FIM" ] && { echo "ERRO: FIM ($FIM) já passou"; exit 1; }
    T_ACORD=$(( T_INI - 129600 ))
    T_GRAV=$(( T_INI - 600 ))
    RAL_A=false; [ "$(now)" -ge "$T_ACORD" ] && RAL_A=true
    RAL_G=false; [ "$(now)" -ge "$T_GRAV" ] && RAL_G=true
    plist acordado "$T_ACORD" "$RAL_A"
    plist gravar "$T_GRAV" "$RAL_G"
    for n in acordado gravar; do
      launchctl bootout "gui/$U/local.webinar-attendee.$n" 2>/dev/null
      launchctl bootstrap "gui/$U" "$LA/local.webinar-attendee.$n.plist" || echo "ERRO a carregar $n"
    done
    echo "$NOME: acordado a partir de $(date -r "$T_ACORD" '+%a %d/%m %H:%M'), entra no ${PLATAFORMA:-zoom} às $(date -r "$T_GRAV" '+%a %d/%m %H:%M'), grava até $(date -r "$T_FIM" '+%a %d/%m %H:%M')"
    log "agendado: $NOME, $INICIO → $FIM"
    ;;
esac
