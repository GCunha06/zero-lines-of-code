#!/usr/bin/env python3
"""Cliente mínimo obs-websocket v5 (só stdlib). Uso:
  obsctl.py wait [segundos]          espera até o OBS aceitar ligação
  obsctl.py req Tipo '{json}'        pedido genérico, imprime JSON
  obsctl.py start | stop | status    gravação
  obsctl.py nivel "Fonte" [segundos] pico de áudio da fonte (dBFS)
"""
import sys, os, socket, base64, hashlib, json, struct, time

CFG = os.path.expanduser('~/Library/Application Support/obs-studio/plugin_config/obs-websocket/config.json')
HOST = '127.0.0.1'


class WS:
    def __init__(self, timeout=10, events=0):
        cfg = json.load(open(CFG))
        self.port = cfg.get('server_port', 4455)
        self.pw = cfg.get('server_password', '') if cfg.get('auth_required', False) else None
        self.s = socket.create_connection((HOST, self.port), timeout=timeout)
        self.buf = b''
        key = base64.b64encode(os.urandom(16)).decode()
        req = ('GET / HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
               'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n'
               'Sec-WebSocket-Protocol: obswebsocket.json\r\n\r\n') % (HOST, self.port, key)
        self.s.sendall(req.encode())
        while b'\r\n\r\n' not in self.buf:
            c = self.s.recv(4096)
            if not c:
                raise ConnectionError('handshake fechado')
            self.buf += c
        head, self.buf = self.buf.split(b'\r\n\r\n', 1)
        if b' 101 ' not in head.split(b'\r\n')[0]:
            raise ConnectionError(head[:200].decode(errors='replace'))
        hello = self.recv()
        ident = {'rpcVersion': 1, 'eventSubscriptions': events}
        auth = hello['d'].get('authentication')
        if auth:
            pw = self.pw or ''
            secret = base64.b64encode(hashlib.sha256((pw + auth['salt']).encode()).digest()).decode()
            ident['authentication'] = base64.b64encode(
                hashlib.sha256((secret + auth['challenge']).encode()).digest()).decode()
        self.send({'op': 1, 'd': ident})
        r = self.recv()
        if r.get('op') != 2:
            raise ConnectionError('identify falhou: %r' % r)

    def _exact(self, n):
        while len(self.buf) < n:
            c = self.s.recv(65536)
            if not c:
                raise ConnectionError('ligação fechada')
            self.buf += c
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _frame(self, op, data):
        hdr = bytearray([0x80 | op])
        n = len(data)
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr.append(0x80 | 126)
            hdr += struct.pack('!H', n)
        else:
            hdr.append(0x80 | 127)
            hdr += struct.pack('!Q', n)
        mask = os.urandom(4)
        hdr += mask
        self.s.sendall(bytes(hdr) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def send(self, obj):
        self._frame(1, json.dumps(obj).encode())

    def recv(self):
        msg = b''
        while True:
            b1, b2 = self._exact(2)
            op, fin, n = b1 & 0x0F, b1 & 0x80, b2 & 0x7F
            if n == 126:
                n = struct.unpack('!H', self._exact(2))[0]
            elif n == 127:
                n = struct.unpack('!Q', self._exact(8))[0]
            mask = self._exact(4) if b2 & 0x80 else None
            payload = self._exact(n)
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if op == 8:
                raise ConnectionError('OBS fechou a ligação')
            if op == 9:
                self._frame(10, payload)
                continue
            if op == 10:
                continue
            msg += payload
            if fin:
                return json.loads(msg.decode())

    def req(self, rtype, data=None):
        rid = '%s-%f' % (rtype, time.time())
        d = {'requestType': rtype, 'requestId': rid}
        if data:
            d['requestData'] = data
        self.send({'op': 6, 'd': d})
        while True:
            m = self.recv()
            if m.get('op') == 7 and m['d'].get('requestId') == rid:
                return m['d']

    def close(self):
        try:
            self._frame(8, b'')
            self.s.close()
        except Exception:
            pass


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    if a[0] == 'wait':
        limit = float(a[1]) if len(a) > 1 else 60
        t0 = time.time()
        while time.time() - t0 < limit:
            try:
                w = WS(timeout=3)
                w.close()
                print('ok')
                return 0
            except Exception:
                time.sleep(1)
        print('timeout')
        return 1
    if a[0] == 'nivel':
        import math
        fonte = a[1]
        dur = float(a[2]) if len(a) > 2 else 5
        w = WS(events=1 << 16)
        w.s.settimeout(2)
        pico = 0.0
        t0 = time.time()
        try:
            while time.time() - t0 < dur:
                try:
                    m = w.recv()
                except socket.timeout:
                    continue
                if m.get('op') != 5 or m['d'].get('eventType') != 'InputVolumeMeters':
                    continue
                for inp in m['d']['eventData'].get('inputs', []):
                    if inp.get('inputName') == fonte:
                        for ch in inp.get('inputLevelsMul') or []:
                            if len(ch) > 1:
                                pico = max(pico, ch[1])
        finally:
            w.close()
        print('%.1f' % (20 * math.log10(pico) if pico > 0 else -120.0))
        return 0
    w = WS()
    try:
        if a[0] == 'req':
            data = json.loads(a[2]) if len(a) > 2 else None
            r = w.req(a[1], data)
        elif a[0] == 'start':
            r = w.req('StartRecord')
        elif a[0] == 'stop':
            r = w.req('StopRecord')
        elif a[0] == 'status':
            r = w.req('GetRecordStatus')
        else:
            print(__doc__)
            return 2
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r.get('requestStatus', {}).get('result') else 1
    finally:
        w.close()


if __name__ == '__main__':
    sys.exit(main())
