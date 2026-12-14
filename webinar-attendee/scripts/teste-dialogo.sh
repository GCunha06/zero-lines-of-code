#!/bin/bash
# Teste das correcções de 30/10: o launcher do Teams abre o aviso "Quer abrir Microsoft Teams?";
# o teams.py tem de o fechar (separador novo) e chegar à pré-visualização. Confirma por OCR da captura do OBS.
D="$HOME/Library/Application Support/webinar-attendee"
R="$HOME/Library/Caches/webinar-attendee/teste-dialogo.txt"
C="$HOME/Library/Caches/webinar-attendee"
APP_ID="com.google.chrome.for.testing"
obs() { /usr/bin/python3 "$D/obsctl.py" "$@" 2>&1; }
val() { /usr/bin/python3 -c 'import json,sys
try: print(json.load(sys.stdin)["responseData"][sys.argv[1]])
except Exception: print("")' "$1"; }
r() { echo "$(date '+%T') $*" >> "$R"; }
: > "$R"
SENT="$HOME/Library/Application Support/obs-studio/.sentinel"
mkdir -p "$C/sentinel-antigos"; mv "$SENT"/run_* "$C/sentinel-antigos/" 2>/dev/null
pgrep -x OBS >/dev/null || open -a /Applications/OBS.app --args --disable-shutdown-check
for i in $(seq 1 45); do obs req GetVersion >/dev/null && break; sleep 2; done
PREV_PROF=$(obs req GetProfileList | val currentProfileName)
PREV_COLL=$(obs req GetSceneCollectionList | val currentSceneCollectionName)
[ "$PREV_PROF" != "Webinar" ] && { obs req SetCurrentProfile '{"profileName":"Webinar"}' >/dev/null; sleep 3; }
[ "$PREV_COLL" != "Webinar" ] && { obs req SetCurrentSceneCollection '{"sceneCollectionName":"Webinar"}' >/dev/null; sleep 4; }
UUID=$(osascript -l JavaScript -e 'ObjC.import("CoreGraphics"); ObjC.import("ColorSync"); ObjC.unwrap(ObjC.castRefToObject($.CFUUIDCreateString(null,$.CGDisplayCreateUUIDFromDisplayID($.CGMainDisplayID()))))' 2>/dev/null)
obs req SetInputSettings "{\"inputName\":\"Zoom\",\"inputSettings\":{\"type\":2,\"application\":\"$APP_ID\",\"display_uuid\":\"$UUID\"}}" >/dev/null
r "obs pronto, ecrã $UUID"
# 1. abre o link do Teams sem conversão: cai no launcher, que dispara o aviso
LAUNCH=$(cd "$D" && /usr/bin/python3 - "$(grep -v '^#' fila.tsv | head -1 | cut -f6)" <<'PY'
import sys, time
sys.path.insert(0, '.')
import teams
teams.abrir()
d = teams.teams_directo(sys.argv[1])
w = teams.pagina()
w.cmd('Page.navigate', {'url': d})
time.sleep(8)
print(teams.pagina_info()['url'])
w.close()
PY
)
r "launcher: ${LAUNCH:0:90}"
osascript -e "tell application id \"$APP_ID\" to activate" >/dev/null 2>&1; sleep 2
/usr/bin/python3 "$D/shot.py" Zoom "$C/dialogo-antes.jpg" 1280 >/dev/null 2>&1
A=$("$D/ocr" "$C/dialogo-antes.jpg" 2>/dev/null | grep -c -i 'quer abrir')
r "antes da correcção, aviso visível: $A"
# 2. o teams.py novo trata o launcher (ensaio: pára antes de "Participar agora")
RES=$(cd "$D" && /usr/bin/python3 teams.py entrar "$LAUNCH" ensaio 2>&1 | tail -1)
r "teams.py: $RES"
osascript -e "tell application id \"$APP_ID\" to activate" >/dev/null 2>&1; sleep 3
/usr/bin/python3 "$D/shot.py" Zoom "$C/dialogo-depois.jpg" 1280 >/dev/null 2>&1
B=$("$D/ocr" "$C/dialogo-depois.jpg" 2>/dev/null | grep -c -i 'quer abrir')
r "depois da correcção, aviso visível: $B"
r "separadores: $(curl -s http://127.0.0.1:9333/json/list | /usr/bin/python3 -c 'import json,sys; print(len([t for t in json.load(sys.stdin) if t["type"]=="page"]))')"
# 3. arruma
obs req SetInputSettings '{"inputName":"Zoom","inputSettings":{"type":2,"application":"us.zoom.xos"}}' >/dev/null
[ -n "$PREV_COLL" ] && [ "$PREV_COLL" != "Webinar" ] && obs req SetCurrentSceneCollection "{\"sceneCollectionName\":\"$PREV_COLL\"}" >/dev/null
[ -n "$PREV_PROF" ] && [ "$PREV_PROF" != "Webinar" ] && obs req SetCurrentProfile "{\"profileName\":\"$PREV_PROF\"}" >/dev/null
sleep 3; pkill -x OBS; /usr/bin/python3 "$D/teams.py" fechar >/dev/null 2>&1
for i in $(seq 1 10); do pgrep -x OBS >/dev/null || break; sleep 1; done
pgrep -x OBS >/dev/null && { pkill -9 -x OBS; mv "$SENT"/run_* "$C/sentinel-antigos/" 2>/dev/null; }
r "FIM"
