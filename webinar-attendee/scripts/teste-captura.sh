#!/bin/bash
# Teste rápido de captura depois de uma actualização do macOS: abre a reunião seguinte da fila até ao
# ecrã "Participar agora" (sem entrar), grava 15 s com o OBS a capturar o Chrome for Testing e mede a imagem.
D="$HOME/Library/Application Support/webinar-attendee"
R="$HOME/Library/Caches/webinar-attendee/teste-captura.txt"
export PATH=/opt/homebrew/bin:$PATH
APP_ID="com.google.chrome.for.testing"
obs() { /usr/bin/python3 "$D/obsctl.py" "$@" 2>&1; }
t() { /usr/bin/python3 "$D/teams.py" "$@" 2>&1 | tail -1; }
val() { /usr/bin/python3 -c 'import json,sys
try: print(json.load(sys.stdin)["responseData"][sys.argv[1]])
except Exception: print("")' "$1"; }
r() { echo "$(date '+%T') $*" >> "$R"; }
: > "$R"
M=$(t directo "$(grep -v '^#' "$D/fila.tsv" | head -1 | cut -f6)")
r "teams: $(t entrar "$M" ensaio)"
SENT="$HOME/Library/Application Support/obs-studio/.sentinel"
mkdir -p "$HOME/Library/Caches/webinar-attendee/sentinel-antigos"; mv "$SENT"/run_* "$HOME/Library/Caches/webinar-attendee/sentinel-antigos/" 2>/dev/null
pgrep -x OBS >/dev/null || open -a /Applications/OBS.app --args --disable-shutdown-check
OK=0; for i in $(seq 1 45); do obs req GetVersion >/dev/null && { OK=1; break; }; sleep 2; done
r "obs pronto: $OK"
PREV_PROF=$(obs req GetProfileList | val currentProfileName)
PREV_COLL=$(obs req GetSceneCollectionList | val currentSceneCollectionName)
[ "$PREV_PROF" != "Webinar" ] && { obs req SetCurrentProfile '{"profileName":"Webinar"}' >/dev/null; sleep 3; }
[ "$PREV_COLL" != "Webinar" ] && { obs req SetCurrentSceneCollection '{"sceneCollectionName":"Webinar"}' >/dev/null; sleep 4; }
UUID=$(osascript -l JavaScript -e 'ObjC.import("CoreGraphics"); ObjC.import("ColorSync"); ObjC.unwrap(ObjC.castRefToObject($.CFUUIDCreateString(null,$.CGDisplayCreateUUIDFromDisplayID($.CGMainDisplayID()))))' 2>/dev/null)
obs req SetInputSettings "{\"inputName\":\"Zoom\",\"inputSettings\":{\"type\":2,\"application\":\"$APP_ID\",\"display_uuid\":\"$UUID\"}}" >/dev/null
r "ecrã $UUID"
sleep 2
osascript -e "tell application id \"$APP_ID\" to activate" >/dev/null 2>&1
r "start: $(obs start | tr -d '\n' | cut -c1-120)"
sleep 15
NV=$(obs nivel "Som do sistema" 3)
OUT=$(obs stop | val outputPath)
r "stop: $OUT (som do sistema: $NV dB)"
sleep 5
obs req SetInputSettings '{"inputName":"Zoom","inputSettings":{"type":2,"application":"us.zoom.xos"}}' >/dev/null
[ -n "$PREV_COLL" ] && [ "$PREV_COLL" != "Webinar" ] && obs req SetCurrentSceneCollection "{\"sceneCollectionName\":\"$PREV_COLL\"}" >/dev/null
[ -n "$PREV_PROF" ] && [ "$PREV_PROF" != "Webinar" ] && obs req SetCurrentProfile "{\"profileName\":\"$PREV_PROF\"}" >/dev/null
sleep 3
pkill -x OBS; t fechar >/dev/null
for i in $(seq 1 10); do pgrep -x OBS >/dev/null || break; sleep 1; done
pgrep -x OBS >/dev/null && { pkill -9 -x OBS; mv "$SENT"/run_* "$HOME/Library/Caches/webinar-attendee/sentinel-antigos/" 2>/dev/null; }
if [ -f "$OUT" ]; then
  Y=$(ffmpeg -nostdin -i "$OUT" -vf fps=0.5,signalstats,metadata=print:key=lavfi.signalstats.YAVG -an -f null - 2>&1 | grep -o 'YAVG=[0-9.]*' | cut -d= -f2 | tr '\n' ' ')
  r "YAVG: $Y"
  mkdir -p "$HOME/Movies/Webinars/ensaios"; mv "$OUT" "$HOME/Movies/Webinars/ensaios/"
else
  r "sem ficheiro gravado"
fi
r "FIM"
