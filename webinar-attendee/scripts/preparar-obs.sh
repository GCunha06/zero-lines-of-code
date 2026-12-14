#!/bin/bash
# Prepara o OBS uma vez: controlo remoto (obs-websocket), perfil e cenas "Webinar"
# (captura da app Zoom no ecrã principal + som do sistema, 1080p30, MP4 híbrido em ~/Movies/Webinars).
# Correr a partir do Claude (contexto com acesso ao ecrã), com o OBS fechado.
D="$HOME/Library/Application Support/webinar-attendee"
PASTA="$HOME/Movies/Webinars"
CFG="$HOME/Library/Application Support/obs-studio/plugin_config/obs-websocket/config.json"
obs() { /usr/bin/python3 "$D/obsctl.py" "$@" 2>&1; }
val() { /usr/bin/python3 -c 'import json,sys
try: print(json.load(sys.stdin)["responseData"][sys.argv[1]])
except Exception: print("")' "$1"; }
mkdir -p "$PASTA"

pgrep -x OBS >/dev/null && { echo "Fecha o OBS primeiro"; exit 1; }
mkdir -p "$(dirname "$CFG")"
[ -f "$CFG" ] || echo '{}' > "$CFG"
cp "$CFG" "$CFG.gcbak"
/usr/bin/python3 - "$CFG" <<'EOF'
import json, sys, secrets
p = sys.argv[1]
c = json.load(open(p))
c["server_enabled"] = True
c.setdefault("server_port", 4455)
c["auth_required"] = True
if not c.get("server_password"):
    c["server_password"] = secrets.token_urlsafe(12)
c.setdefault("alerts_enabled", False)
c["first_load"] = False
json.dump(c, open(p, "w"), indent=4)
EOF
echo "websocket activo"

UUID=$(osascript -l JavaScript -e 'ObjC.import("CoreGraphics"); ObjC.import("ColorSync"); ObjC.unwrap(ObjC.castRefToObject($.CFUUIDCreateString(null,$.CGDisplayCreateUUIDFromDisplayID($.CGMainDisplayID()))))' 2>/dev/null)
echo "ecrã principal: ${UUID:-?}"

mkdir -p "$HOME/Library/Caches/webinar-attendee/sentinel-antigos"
mv "$HOME/Library/Application Support/obs-studio/.sentinel/"run_* "$HOME/Library/Caches/webinar-attendee/sentinel-antigos/" 2>/dev/null
open -a /Applications/OBS.app --args --disable-shutdown-check
obs wait 60 >/dev/null
for i in $(seq 1 30); do obs req GetVersion >/dev/null && break; sleep 2; done

PREV_PROF=$(obs req GetProfileList | val currentProfileName)
PREV_COLL=$(obs req GetSceneCollectionList | val currentSceneCollectionName)
PROFS=$(obs req GetProfileList | val profiles)
COLLS=$(obs req GetSceneCollectionList | val sceneCollections)

# perfil
if echo "$PROFS" | grep -q "'Webinar'"; then
  obs req SetCurrentProfile '{"profileName":"Webinar"}' >/dev/null
else
  obs req CreateProfile '{"profileName":"Webinar"}' >/dev/null
fi
sleep 2
for kv in "Output Mode Simple" "SimpleOutput RecFormat2 hybrid_mp4" "SimpleOutput RecQuality Stream" \
          "SimpleOutput VBitrate 2500" "SimpleOutput StreamEncoder apple_h264"; do
  set -- $kv
  obs req SetProfileParameter "{\"parameterCategory\":\"$1\",\"parameterName\":\"$2\",\"parameterValue\":\"$3\"}" >/dev/null
done
obs req SetProfileParameter '{"parameterCategory":"Output","parameterName":"FilenameFormatting","parameterValue":"Webinar %CCYY-%MM-%DD %hh-%mm"}' >/dev/null
obs req SetRecordDirectory "{\"recordDirectory\":\"$PASTA\"}" >/dev/null
obs req SetVideoSettings '{"baseWidth":1920,"baseHeight":1080,"outputWidth":1920,"outputHeight":1080,"fpsNumerator":30,"fpsDenominator":1}' >/dev/null
echo "perfil Webinar pronto"

# cenas
if echo "$COLLS" | grep -q "'Webinar'"; then
  obs req SetCurrentSceneCollection '{"sceneCollectionName":"Webinar"}' >/dev/null
  sleep 3
else
  obs req CreateSceneCollection '{"sceneCollectionName":"Webinar"}' >/dev/null
  sleep 3
  CENA=$(obs req GetSceneList | val currentProgramSceneName)
  obs req CreateInput "{\"sceneName\":\"$CENA\",\"inputName\":\"Zoom\",\"inputKind\":\"screen_capture\",\"inputSettings\":{\"type\":2,\"application\":\"us.zoom.xos\",\"show_cursor\":false,\"hide_obs\":true}}" >/dev/null
  obs req CreateInput "{\"sceneName\":\"$CENA\",\"inputName\":\"Som do sistema\",\"inputKind\":\"sck_audio_capture\",\"inputSettings\":{\"type\":0}}" >/dev/null
  ID=$(obs req GetSceneItemId "{\"sceneName\":\"$CENA\",\"sourceName\":\"Zoom\"}" | val sceneItemId)
  obs req SetSceneItemTransform "{\"sceneName\":\"$CENA\",\"sceneItemId\":$ID,\"sceneItemTransform\":{\"positionX\":0,\"positionY\":0,\"alignment\":5,\"boundsType\":\"OBS_BOUNDS_SCALE_INNER\",\"boundsWidth\":1920,\"boundsHeight\":1080,\"boundsAlignment\":0}}" >/dev/null
fi
[ ${#UUID} -eq 36 ] && obs req SetInputSettings "{\"inputName\":\"Zoom\",\"inputSettings\":{\"type\":2,\"application\":\"us.zoom.xos\",\"display_uuid\":\"$UUID\"}}" >/dev/null
echo "cenas Webinar prontas"

# repõe o que estava e fecha
[ -n "$PREV_COLL" ] && [ "$PREV_COLL" != "Webinar" ] && obs req SetCurrentSceneCollection "{\"sceneCollectionName\":\"$PREV_COLL\"}" >/dev/null
sleep 3
[ -n "$PREV_PROF" ] && [ "$PREV_PROF" != "Webinar" ] && obs req SetCurrentProfile "{\"profileName\":\"$PREV_PROF\"}" >/dev/null
sleep 2
pkill -x OBS
echo "OBS preparado e fechado"
