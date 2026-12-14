#!/bin/bash
# Depois de cada gravação real (chamado no fim do gravar.sh e do gravar-teams.sh):
#   depois.sh lancar               -> isola os vídeos deste webinar e corre o resto num job launchd à parte
#   depois.sh correr CONF DIR [L]  -> marca como feito, agenda o próximo da fila e só então transcreve (posproc)
. "$HOME/Library/Application Support/webinar-attendee/comum.sh"
U=$(id -u)
C="$HOME/Library/Caches/webinar-attendee/fila"
case "$1" in
  lancar)
    mkdir -p "$C"
    ID="$(date +%Y%m%d-%H%M%S)"
    CONF="$C/conf-$ID.conf"; cp "$D/webinar.conf" "$CONF"
    ORIG="$C/videos-$ID"; mkdir -p "$ORIG"
    shopt -s nullglob
    for V in "$PASTA/Webinar $DIA"*.mp4; do mv "$V" "$ORIG/"; done
    L="local.webinar-attendee.depois-$ID"
    P="$C/$L.plist"
    cat > "$P" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>Label</key><string>$L</string>
	<key>ProgramArguments</key>
	<array><string>/bin/bash</string><string>$D/depois.sh</string><string>correr</string><string>$CONF</string><string>$ORIG</string><string>$L</string></array>
	<key>RunAtLoad</key><true/>
	<key>StandardOutPath</key><string>$PASTA/launchd-depois.log</string>
	<key>StandardErrorPath</key><string>$PASTA/launchd-depois.log</string>
</dict>
</plist>
EOF
    if launchctl bootstrap "gui/$U" "$P"; then
      log "depois: lançado à parte ($NOME, vídeos em $ORIG)"
    else
      log "depois: o launchd recusou; a correr destacado"
      /usr/bin/python3 -c 'import os, sys
if os.fork() == 0:
    os.setsid(); os.execv("/bin/bash", ["/bin/bash"] + sys.argv[1:])' "$D/depois.sh" correr "$CONF" "$ORIG" "" </dev/null >/dev/null 2>&1
    fi
    ;;
  correr)
    CONF="$2"; ORIG="$3"; L="$4"
    sleep 20
    N_F=$( . "$CONF"; echo "$NOME" ); I_F=$( . "$CONF"; echo "$INICIO" )
    /bin/bash "$D/fila.sh" feito "$N_F" "$I_F"
    /bin/bash "$D/fila.sh" proximo; R=$?
    if [ "$R" -eq 1 ]; then
      launchctl bootout "gui/$U/local.webinar-attendee.acordado" 2>/dev/null
      launchctl bootout "gui/$U/local.webinar-attendee.gravar" 2>/dev/null
      /bin/bash "$D/agendar.sh" retirar >/dev/null
    fi
    log "depois: a transcrever $N_F"
    GCW_CONF="$CONF" caffeinate -ims /bin/bash "$D/posproc.sh" "" "$ORIG"
    rmdir "$ORIG" 2>/dev/null
    log "depois: terminado ($N_F)"
    [ -n "$L" ] && { rm -f "$C/$L.plist"; launchctl remove "$L" 2>/dev/null; }
    ;;
  *) sed -n '2,4p' "$0" ;;
esac
exit 0
