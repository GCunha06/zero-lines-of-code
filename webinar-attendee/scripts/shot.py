#!/usr/bin/env python3
# Guarda um screenshot de uma fonte do OBS: shot.py <fonte> <ficheiro.jpg> [largura]
import sys, os, json, base64
sys.path.insert(0, os.path.expanduser('~/Library/Application Support/webinar-attendee'))
from obsctl import WS
src, out = sys.argv[1], sys.argv[2]
w = int(sys.argv[3]) if len(sys.argv) > 3 else 960
ws = WS()
r = ws.req('GetSourceScreenshot', {'sourceName': src, 'imageFormat': 'jpg', 'imageWidth': w, 'imageCompressionQuality': 70})
ws.close()
if not r['requestStatus']['result']:
    print(json.dumps(r)); sys.exit(1)
data = r['responseData']['imageData'].split(',', 1)[1]
open(out, 'wb').write(base64.b64decode(data))
print('ok', out)
