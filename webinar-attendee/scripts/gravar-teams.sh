#!/bin/bash
# Gravação automática de um webinar Microsoft Teams (PLATAFORMA="teams" no webinar.conf; chamado pelo gravar.sh)
# Entra pelo Chrome for Testing comandado pelo teams.py: link pessoal -> check-in -> "continuar no browser"
# -> nome -> micro e câmara desligados -> "Participar agora". O OBS grava essa app e o som do sistema.
# Uso: gravar-teams.sh                 -> modo real: entra ~10 min antes do INICIO e grava até ao fim do webinar (máx. FIM)
#      gravar-teams.sh teste 75 [URL]  -> ensaio: entra no URL (por omissão o TEAMS_URL) e grava 75 segundos
. "$HOME/Library/Application Support/webinar-attendee/comum.sh"
APP_ID="com.google.chrome.for.testing"
obs() { /usr/bin/python3 "$D/obsctl.py" "$@" 2>&1; }
t() { /usr/bin/python3 "$D/teams.py" "$@" 2>&1 | tail -1; }
val() { /usr/bin/python3 -c 'import json,sys
try: print(json.load(sys.stdin)["responseData"][sys.argv[1]])
except Exception: print("")' "$1"; }
frente() { osascript -e "tell application id \"$APP_ID\" to activate" >/dev/null 2>&1; }

MODE="${1:-real}"
URL="$TEAMS_URL"
if [ "$MODE" = "teste" ]; then
  FIM_S=$(( $(now) + ${2:-60} ))
  [ -n "$3" ] && URL="$3"
else
  FIM_S=$T_FIM
fi
FIM_DETECTA=$(( T_INI + 1200 ))   # só procura o fim a partir de INICIO + 20 min
SILENCIO_FIM=480                  # 8 min seguidos sem som (depois de já ter havido som) = acabou
[ "$(now)" -ge "$FIM_S" ] && { log "fora de horas, nada a fazer"; exit 0; }
[ -z "$URL" ] && { log "ERRO: TEAMS_URL vazio no webinar.conf"; exit 1; }

log "=== início Teams ($MODE, $NOME), fim máximo $(date -r "$FIM_S" '+%F %T') ==="
caffeinate -dimsu -t $(( FIM_S - $(now) + 600 )) &
CAF=$!

# 1. Teams: abre o Chrome for Testing e entra (cada passo fica no log como "teams: …")
log "Teams ao entrar: $(t entrar "$URL")"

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
# a fonte "Zoom" passa a capturar o Chrome for Testing (reposta no fim, para o fluxo Zoom)
UUID=$(osascript -l JavaScript -e 'ObjC.import("CoreGraphics"); ObjC.import("ColorSync"); ObjC.unwrap(ObjC.castRefToObject($.CFUUIDCreateString(null,$.CGDisplayCreateUUIDFromDisplayID($.CGMainDisplayID()))))' 2>/dev/null)
if [ ${#UUID} -eq 36 ]; then
  obs req SetInputSettings "{\"inputName\":\"Zoom\",\"inputSettings\":{\"type\":2,\"application\":\"$APP_ID\",\"display_uuid\":\"$UUID\"}}" >/dev/null
  log "captura do Chrome for Testing no ecrã $UUID"
else
  obs req SetInputSettings "{\"inputName\":\"Zoom\",\"inputSettings\":{\"type\":2,\"application\":\"$APP_ID\"}}" >/dev/null
  log "ecrã não lido: fica o da preparação"
fi
# som: tira o mute e garante volume audível; repõe no fim
VOL_ANT=$(osascript -e 'output volume of (get volume settings)' 2>/dev/null)
MUTE_ANT=$(osascript -e 'output muted of (get volume settings)' 2>/dev/null)
osascript -e 'set volume output volume 30 without output muted' 2>/dev/null
log "volume: era $VOL_ANT (mute $MUTE_ANT), agora 30"
sleep 2

# 3. Grava e traz o Chrome for Testing para a frente
obs start >> "$LOG"
sleep 2
frente
log "gravação iniciada"

# 4. Vigia até ao fim: gravação activa, Teams dentro (sala ou reunião), utilizador "activo".
#    Fora disso volta a entrar (a sala do Teams expira ao fim de ~15 min sem ninguém admitir).
#    Fim: o Teams diz que a reunião acabou, ou 8 min seguidos sem som depois de INICIO + 20 min.
ULT_ENTRA=$(now); ULT_SOM=0; ULT_NIVEL=$(now); SOM_VISTO=0; SILENCIO_DESDE=0; EST_ANT=""
while [ "$(now)" -lt "$FIM_S" ]; do
  caffeinate -u -t 2
  if ! obs status | grep -q '"outputActive": true'; then
    obs start >> "$LOG"; log "gravação estava parada: reiniciada"
  fi
  T=$(now)
  EST=$(t estado)
  [ "$EST" != "$EST_ANT" ] && { log "Teams: $EST"; EST_ANT=$EST; }
  case "$EST" in
    sala|reuniao) ;;
    fim|recusado)
      if [ "$MODE" != "teste" ] && [ "$SOM_VISTO" = 1 ] && [ "$T" -ge "$FIM_DETECTA" ]; then
        log "fim detectado: o Teams diz '$EST'"; break
      fi
      if [ $(( T - ULT_ENTRA )) -ge 60 ]; then
        log "Teams em '$EST': a voltar a entrar ($(t entrar "$URL"))"; frente; ULT_ENTRA=$(now)
      fi ;;
    *)
      if [ $(( T - ULT_ENTRA )) -ge 30 ]; then
        log "Teams em '$EST': a voltar a entrar ($(t entrar "$URL"))"; frente; ULT_ENTRA=$(now)
      fi ;;
  esac
  if [ "$SOM_VISTO" = 0 ] && [ $(( T - ULT_SOM )) -ge 90 ]; then
    NV=$(obs nivel "Som do sistema" 6); NV=${NV%%.*}
    if [ "${NV:--120}" -ge -60 ]; then log "som presente (${NV} dB)"; SOM_VISTO=1
    else log "sem som (${NV} dB), Teams em '$EST'"; fi
    ULT_SOM=$(now)
  fi
  if [ "$MODE" != "teste" ] && [ "$SOM_VISTO" = 1 ] && [ "$T" -ge "$FIM_DETECTA" ]; then
    NV=$(obs nivel "Som do sistema" 6); NV=${NV%%.*}
    if [ "${NV:--120}" -ge -60 ]; then
      SILENCIO_DESDE=0
    else
      [ "$SILENCIO_DESDE" = 0 ] && SILENCIO_DESDE=$T
      if [ $(( T - SILENCIO_DESDE )) -ge "$SILENCIO_FIM" ]; then
        log "fim detectado: $(( SILENCIO_FIM / 60 )) min seguidos sem som"; break
      fi
    fi
  fi
  if [ $(( T - ULT_NIVEL )) -ge 600 ]; then
    log "nível de som: $(obs nivel "Som do sistema" 5) dB"; ULT_NIVEL=$(now)
  fi
  REST=$(( FIM_S - $(now) ))
  [ "$REST" -gt 30 ] && sleep 30 || sleep "$(( REST > 0 ? REST : 0 ))"
done

# 5. Pára, repõe a fonte, o OBS e o volume, fecha tudo
obs stop >> "$LOG"
sleep 6
obs req SetInputSettings '{"inputName":"Zoom","inputSettings":{"type":2,"application":"us.zoom.xos"}}' >/dev/null
[ -n "$PREV_COLL" ] && [ "$PREV_COLL" != "Webinar" ] && obs req SetCurrentSceneCollection "{\"sceneCollectionName\":\"$PREV_COLL\"}" >/dev/null
[ -n "$PREV_PROF" ] && [ "$PREV_PROF" != "Webinar" ] && obs req SetCurrentProfile "{\"profileName\":\"$PREV_PROF\"}" >/dev/null
sleep 3
[ -n "$VOL_ANT" ] && osascript -e "set volume output volume $VOL_ANT" 2>/dev/null
[ "$MUTE_ANT" = "true" ] && osascript -e 'set volume with output muted' 2>/dev/null
t fechar >/dev/null
pkill -x OBS
for i in $(seq 1 10); do pgrep -x OBS >/dev/null || break; sleep 1; done
pgrep -x OBS >/dev/null && { pkill -9 -x OBS; sleep 1; limpa_sentinelas; log "OBS fechado à força"; }
kill "$CAF" 2>/dev/null
log "=== fim da gravação Teams ($MODE) ==="

if [ "$MODE" != "teste" ]; then
  /bin/bash "$D/depois.sh" lancar
  log "fila: transcrição e próximo webinar entregues ao depois.sh"
fi
exit 0
