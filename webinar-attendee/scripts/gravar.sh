#!/bin/bash
# Gravação automática de um webinar Zoom (configurado em webinar.conf)
# Uso: gravar.sh            -> modo real: entra ~10 min antes do INICIO e grava até ao fim do webinar (máx. FIM)
#      gravar.sh teste 75   -> ensaio: grava 75 segundos agora
. "$HOME/Library/Application Support/webinar-attendee/comum.sh"
[ "${PLATAFORMA:-zoom}" = "teams" ] && exec /bin/bash "$D/gravar-teams.sh" "$@"
ZOOM_APP="$HOME/Applications/zoom.us.app"
[ -d "$ZOOM_APP" ] || ZOOM_APP="/Applications/zoom.us.app"
obs() { /usr/bin/python3 "$D/obsctl.py" "$@" 2>&1; }
val() { /usr/bin/python3 -c 'import json,sys
try: print(json.load(sys.stdin)["responseData"][sys.argv[1]])
except Exception: print("")' "$1"; }
# traz o Zoom para a frente SEM "open -a": com a app já aberta, o open -a manda o evento
# "reopen" e o Zoom mostra a janela principal por cima dos diapositivos
zoom_frente() { osascript -e 'tell application id "us.zoom.xos" to activate' >/dev/null 2>&1; }
# o que o Zoom está a mostrar, lido por OCR da fonte "Zoom" do OBS:
#   previa (ecrã de pré-visualização: não entra sem clique) | audio (pede para ligar o áudio)
#   espera (sala de espera / à espera do anfitrião) | reuniao | outro
zoom_estado() {
  local img="$HOME/Library/Caches/webinar-attendee/estado.jpg" txt
  /usr/bin/python3 "$D/shot.py" Zoom "$img" 1280 >/dev/null 2>&1 || { echo outro; return; }
  txt=$("$D/ocr" "$img" 2>/dev/null | tr '\n' ' ')
  case "$txt" in
    *"prévia ao entrar"*|*"previa ao entrar"*|*"Always show this preview"*|*"Iniciar vídeo"*"Microfone"*) echo previa ;;
    *"áudio do computador"*|*"Computer Audio"*) echo audio ;;
    *"agendado"*|*"aguarde"*|*"Aguarde"*|*"anfitrião"*|*"will begin"*|*"waiting for the host"*) echo espera ;;
    *"Participantes"*|*"Participants"*) echo reuniao ;;
    *) echo outro ;;
  esac
}
# tenta carregar em "Ingressar" / "Entrar com o áudio do computador" pelo System Events.
# Do launchd só funciona se o osascript tiver Acessibilidade (Definições > Privacidade); sem ela
# falha logo com -1719 e fica registado. Corre em segundo plano e é morto ao fim de 15 s.
zoom_clica() {
  local out="$HOME/Library/Caches/webinar-attendee/clica.out"
  ( osascript -e 'tell application "System Events" to tell process "zoom.us"
      set r to "nada para clicar"
      repeat with w in windows
        set els to entire contents of w
        repeat with e in els
          try
            if (role of e) is "AXCheckBox" and (description of e) is in {"Sempre mostre essa prévia ao entrar", "Always show this preview when joining"} and (value of e) is 1 then click e
          end try
        end repeat
        repeat with e in els
          try
            if (role of e) is "AXButton" and (description of e) is in {"Ingressar", "Join", "Entrar com o áudio do computador", "Join with Computer Audio"} then
              click e
              set r to "clicado: " & (description of e)
            end if
          end try
        end repeat
      end repeat
      return r
    end tell' > "$out" 2>&1 ) &
  local p=$!
  for i in $(seq 1 15); do kill -0 $p 2>/dev/null || break; sleep 1; done
  kill -0 $p 2>/dev/null && { kill $p 2>/dev/null; echo "sem resposta ao fim de 15 s" > "$out"; }
  tr '\n' ' ' < "$out"
}
# entra no webinar pelo link; se o Zoom estiver fechado, o próprio link abre a app
zoom_entra() {
  open "$ZOOM_URL"
  for i in $(seq 1 20); do pgrep -x zoom.us >/dev/null && return 0; sleep 1; done
  open -a "$ZOOM_APP"; sleep 8; open "$ZOOM_URL"
}

MODE="${1:-real}"
if [ "$MODE" = "teste" ]; then
  FIM_S=$(( $(now) + ${2:-60} ))
  REENTRA_DE=$(( $(now) + 40 )); REENTRA_ATE=$FIM_S
else
  FIM_S=$T_FIM
  REENTRA_DE=$(( T_INI + 120 )); REENTRA_ATE=$(( T_INI + 2400 ))
fi
FIM_DETECTA=$(( T_INI + 1200 ))   # só procura o fim a partir de INICIO + 20 min
SILENCIO_FIM=480                  # 8 min seguidos sem som (depois de já ter havido som) = acabou
[ "$(now)" -ge "$FIM_S" ] && { log "fora de horas, nada a fazer"; exit 0; }

log "=== início ($MODE, $NOME), fim máximo $(date -r "$FIM_S" '+%F %T') ==="
caffeinate -dimsu -t $(( FIM_S - $(now) + 600 )) &
CAF=$!

# 1. Zoom: entra no webinar (a janela de espera entra sozinha à hora)
zoom_entra
log "Zoom: link do webinar aberto"
sleep 12

# 2. OBS: abre, espera que esteja pronto, muda para o perfil e cenas "Webinar"
SENT="$HOME/Library/Application Support/obs-studio/.sentinel"
limpa_sentinelas() { mkdir -p "$HOME/Library/Caches/webinar-attendee/sentinel-antigos"; mv "$SENT"/run_* "$HOME/Library/Caches/webinar-attendee/sentinel-antigos/" 2>/dev/null; }
abre_obs() { limpa_sentinelas; open -a /Applications/OBS.app --args --disable-shutdown-check; }
obs_pronto() { for i in $(seq 1 ${1:-45}); do obs req GetVersion >/dev/null && return 0; sleep 2; done; return 1; }
pgrep -x OBS >/dev/null || abre_obs
if ! obs_pronto 45; then
  log "OBS não respondeu: a forçar reinício"
  pkill -9 -x OBS; sleep 3; abre_obs
  obs_pronto 60 || log "ERRO: OBS continua sem responder"
fi
PREV_PROF=$(obs req GetProfileList | val currentProfileName)
PREV_COLL=$(obs req GetSceneCollectionList | val currentSceneCollectionName)
log "OBS pronto (perfil anterior: $PREV_PROF / cenas: $PREV_COLL)"
[ "$PREV_PROF" != "Webinar" ] && { obs req SetCurrentProfile '{"profileName":"Webinar"}' >/dev/null; sleep 3; }
[ "$PREV_COLL" != "Webinar" ] && { obs req SetCurrentSceneCollection '{"sceneCollectionName":"Webinar"}' >/dev/null; sleep 4; }
# captura da app Zoom no ecrã principal actual (se não o conseguir ler, fica o da preparação)
UUID=$(osascript -l JavaScript -e 'ObjC.import("CoreGraphics"); ObjC.import("ColorSync"); ObjC.unwrap(ObjC.castRefToObject($.CFUUIDCreateString(null,$.CGDisplayCreateUUIDFromDisplayID($.CGMainDisplayID()))))' 2>/dev/null)
if [ ${#UUID} -eq 36 ]; then
  obs req SetInputSettings "{\"inputName\":\"Zoom\",\"inputSettings\":{\"type\":2,\"application\":\"us.zoom.xos\",\"display_uuid\":\"$UUID\"}}" >/dev/null
  log "captura do Zoom no ecrã $UUID"
else
  obs req SetInputSettings '{"inputName":"Zoom","inputSettings":{"type":2,"application":"us.zoom.xos"}}' >/dev/null
  log "ecrã não lido: fica o da preparação"
fi
# som: tira o mute e garante volume audível; repõe no fim
VOL_ANT=$(osascript -e 'output volume of (get volume settings)' 2>/dev/null)
MUTE_ANT=$(osascript -e 'output muted of (get volume settings)' 2>/dev/null)
osascript -e 'set volume output volume 30 without output muted' 2>/dev/null
log "volume: era $VOL_ANT (mute $MUTE_ANT), agora 30"
sleep 2

# 3. Grava e traz o Zoom para a frente
obs start >> "$LOG"
sleep 2
zoom_frente
log "gravação iniciada"
# o que o Zoom mostra logo à entrada (o ecrã de pré-visualização custou 28 min a 28/10/2026)
sleep 5
EST=$(zoom_estado); log "Zoom ao entrar: $EST"
if [ "$EST" = "previa" ] || [ "$EST" = "audio" ]; then
  log "BLOQUEADO no ecrã de $EST: a tentar clicar ($(zoom_clica))"
  sleep 5; log "Zoom depois do clique: $(zoom_estado)"
fi

# 4. Vigia até ao fim: gravação activa, Zoom aberto, utilizador "activo";
#    entre REENTRA_DE e REENTRA_ATE, se não houver som, volta a abrir o link;
#    no modo real, a partir de FIM_DETECTA, 8 min seguidos sem som (depois de já ter havido som) = webinar acabou
ULT_REENTRA=0; ULT_NIVEL=0; SOM_VISTO=0; SILENCIO_DESDE=0
while [ "$(now)" -lt "$FIM_S" ]; do
  caffeinate -u -t 2
  if ! pgrep -x zoom.us >/dev/null; then
    zoom_entra; log "Zoom estava fechado: reaberto"
  fi
  if ! obs status | grep -q '"outputActive": true'; then
    obs start >> "$LOG"; log "gravação estava parada: reiniciada"
  fi
  T=$(now)
  if [ "$T" -ge "$REENTRA_DE" ] && [ "$T" -lt "$REENTRA_ATE" ] && [ $(( T - ULT_REENTRA )) -ge 150 ]; then
    NV=$(obs nivel "Som do sistema" 8); NV=${NV%%.*}
    if [ "${NV:--120}" -lt -60 ]; then
      EST=$(zoom_estado)
      if [ "$EST" = "previa" ] || [ "$EST" = "audio" ]; then
        # reabrir o link não resolve: volta ao mesmo ecrã. Só um clique resolve.
        log "sem som (${NV} dB) e BLOQUEADO no ecrã de $EST: $(zoom_clica)"
      elif [ "$EST" = "reuniao" ]; then
        log "sem som (${NV} dB): já dentro da reunião, a aguardar som"
      elif [ "$EST" = "espera" ] && [ "$T" -lt $(( T_INI + 600 )) ]; then
        log "sem som (${NV} dB): Zoom na sala de espera, a aguardar"
      else
        open "$ZOOM_URL"
        log "sem som (${NV} dB), Zoom em '$EST': link do webinar reaberto"
      fi
      ULT_REENTRA=$(now)
    else
      log "som presente (${NV} dB)"; REENTRA_ATE=0; SOM_VISTO=1
    fi
  fi
  if [ "$MODE" != "teste" ] && [ "$T" -ge "$FIM_DETECTA" ]; then
    NV=$(obs nivel "Som do sistema" 6); NV=${NV%%.*}
    if [ "${NV:--120}" -ge -60 ]; then
      SOM_VISTO=1; SILENCIO_DESDE=0
    else
      [ "$SILENCIO_DESDE" = 0 ] && SILENCIO_DESDE=$T
      if [ "$SOM_VISTO" = 1 ] && [ $(( T - SILENCIO_DESDE )) -ge "$SILENCIO_FIM" ]; then
        log "fim detectado: $(( SILENCIO_FIM / 60 )) min seguidos sem som"
        break
      fi
    fi
  fi
  if [ $(( T - ULT_NIVEL )) -ge 600 ]; then
    log "nível de som: $(obs nivel "Som do sistema" 5) dB"; ULT_NIVEL=$(now)
  fi
  REST=$(( FIM_S - $(now) ))
  [ "$REST" -gt 30 ] && sleep 30 || sleep "$(( REST > 0 ? REST : 0 ))"
done

# 5. Pára, repõe o OBS e o volume, fecha tudo
obs stop >> "$LOG"
sleep 6
[ -n "$PREV_COLL" ] && [ "$PREV_COLL" != "Webinar" ] && obs req SetCurrentSceneCollection "{\"sceneCollectionName\":\"$PREV_COLL\"}" >/dev/null
[ -n "$PREV_PROF" ] && [ "$PREV_PROF" != "Webinar" ] && obs req SetCurrentProfile "{\"profileName\":\"$PREV_PROF\"}" >/dev/null
sleep 3
[ -n "$VOL_ANT" ] && osascript -e "set volume output volume $VOL_ANT" 2>/dev/null
[ "$MUTE_ANT" = "true" ] && osascript -e 'set volume with output muted' 2>/dev/null
pkill -x zoom.us
pkill -x OBS
for i in $(seq 1 10); do pgrep -x OBS >/dev/null || break; sleep 1; done
pgrep -x OBS >/dev/null && { pkill -9 -x OBS; sleep 1; limpa_sentinelas; log "OBS fechado à força"; }
kill "$CAF" 2>/dev/null
log "=== fim da gravação ($MODE) ==="

if [ "$MODE" != "teste" ]; then
  /bin/bash "$D/depois.sh" lancar
  log "fila: transcrição e próximo webinar entregues ao depois.sh"
fi
exit 0
