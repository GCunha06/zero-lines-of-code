#!/usr/bin/env python3
"""Entra num webinar/reuniao Microsoft Teams pelo Chrome for Testing, comandado pela porta de depuracao (CDP).
So usa a biblioteca padrao. Uso:
  teams.py abrir                abre o Chrome for Testing (perfil e porta proprios) se ainda nao estiver aberto
  teams.py estado               fechado | checkin | launcher | previa | sala | reuniao | recusado | fim | outro
  teams.py entrar URL [ensaio]  abre o URL e trata de tudo ate entrar (com "ensaio" para antes de "Participar agora")
  teams.py mostrar              url, titulo, botoes, campos e inicio do texto da pagina (diagnostico)
  teams.py clicar "regex"       clica no primeiro botao visivel cujo texto bate com a regex
  teams.py foto ficheiro.jpg    captura da pagina
  teams.py fechar               fecha o Chrome for Testing
"""
import sys, os, re, json, time, base64, socket, struct, subprocess
import urllib.request, urllib.parse

APP = os.path.expanduser('~/Applications/Google Chrome for Testing.app')
PERFIL = os.path.expanduser('~/Library/Caches/webinar-attendee/chrome-perfil')
LOG = os.path.expanduser('~/Movies/Webinars/gravacao.log')
FOTOS = os.path.expanduser('~/Library/Caches/webinar-attendee')
PORTA = 9333
DEFINICOES = os.path.expanduser('~/Library/Application Support/webinar-attendee/settings.conf')


def _nome():
    """Nome com que entra na reuniao: variavel TEAMS_NOME, senao a linha TEAMS_NOME="..." do settings.conf."""
    n = os.environ.get('TEAMS_NOME', '').strip()
    if n:
        return n
    try:
        with open(DEFINICOES, encoding='utf-8') as f:
            for linha in f:
                m = re.match(r'\s*TEAMS_NOME=(["\']?)(.*?)\1\s*(#.*)?$', linha)
                if m and m.group(2).strip():
                    return m.group(2).strip()
    except Exception:
        pass
    return 'Guest'


NOME = _nome()

R_LAUNCHER = (r'continu\w* (on|in|neste|nesta|no|na|com|via) (this |o |a |este |esta )?(browser|navegador|web)'
              r'|use (the )?web app|usar a (aplica\w+|app) (web|no browser)|join on the web|participar (na|pela) web'
              r'|participar no (browser|navegador)|watch on the web|ver na web')
R_SEM_AUDIO = r'continu\w* (sem|without) (o )?(audio|áudio|v[ií]deo)'
R_ENTRAR = r'^(join now|participar agora|entrar agora|aderir agora|participar já|join meeting)$'
R_RECUSADO = (r'no one responded|ningu[eé]m respondeu|denied access|acesso (foi )?negado|negou o acesso'
              r'|you can\'?t join|n[aã]o (pode|consegue|[eé] poss[ií]vel) participar|couldn\'?t join|lobby (timed out|expirou)')
R_FIM = (r'meeting (has )?ended|(reuni[aã]o|webinar|evento) (terminou|foi terminad|acabou)|the call (has )?ended'
         r'|chamada terminou|you(\'ve| have) been removed|foi removid|you left the meeting|saiu da reuni[aã]o'
         r'|\brejoin\b|voltar a participar|participar novamente|thanks for (joining|attending)|obrigado por participar')
R_SALA = (r'let you in soon|deixar[aá]? entrar|admit you|admiti[rd]|\blobby\b|sala de espera|when the meeting starts'
          r'|quando a reuni[aã]o (come[cç]ar|iniciar)|waiting for (others|the|someone)|[aà] espera d|aguard'
          r'|hasn\'?t started|ainda n[aã]o (come[cç]ou|iniciou)|will (begin|start) soon|vai come[cç]ar')
R_SAIR = r'^(leave|sair|abandonar|hang ?up|desligar)\b'
R_DISPOSITIVO = r'c[aâ]mara|camera|microfone|microphone|^micro\b'
R_AUDIO_PC = r'computer audio|[aá]udio do computador'


def log(msg):
    try:
        with open(LOG, 'a') as f:
            f.write('%s teams: %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg))
    except Exception:
        pass


class WS:
    def __init__(self, url, timeout=15):
        u = urllib.parse.urlparse(url)
        self.s = socket.create_connection((u.hostname, u.port), timeout=timeout)
        self.buf = b''
        self.n = 0
        key = base64.b64encode(os.urandom(16)).decode()
        req = ('GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
               'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n') % (u.path, u.hostname, u.port, key)
        self.s.sendall(req.encode())
        while b'\r\n\r\n' not in self.buf:
            c = self.s.recv(4096)
            if not c:
                raise ConnectionError('handshake fechado')
            self.buf += c
        head, self.buf = self.buf.split(b'\r\n\r\n', 1)
        if b' 101 ' not in head.split(b'\r\n')[0]:
            raise ConnectionError(head[:200].decode(errors='replace'))

    def _exact(self, n):
        partes, tem = [self.buf], len(self.buf)
        while tem < n:
            c = self.s.recv(262144)
            if not c:
                raise ConnectionError('ligacao fechada')
            partes.append(c)
            tem += len(c)
        tudo = b''.join(partes)
        out, self.buf = tudo[:n], tudo[n:]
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
                raise ConnectionError('o Chrome fechou a ligacao')
            if op == 9:
                self._frame(10, payload)
                continue
            if op == 10:
                continue
            msg += payload
            if fin:
                return json.loads(msg.decode())

    def cmd(self, method, params=None, timeout=30):
        self.n += 1
        mid = self.n
        self._frame(1, json.dumps({'id': mid, 'method': method, 'params': params or {}}).encode())
        t0 = time.time()
        while True:
            m = self.recv()
            if m.get('id') == mid:
                if 'error' in m:
                    raise RuntimeError('%s: %s' % (method, m['error'].get('message')))
                return m.get('result', {})
            if time.time() - t0 > timeout:
                raise TimeoutError(method)

    def js(self, expr):
        r = self.cmd('Runtime.evaluate', {'expression': expr, 'returnByValue': True, 'awaitPromise': True})
        if 'exceptionDetails' in r:
            raise RuntimeError('js: %s' % r['exceptionDetails'].get('text'))
        return r.get('result', {}).get('value')

    def close(self):
        try:
            self._frame(8, b'')
            self.s.close()
        except Exception:
            pass


def http(path, method='GET'):
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (PORTA, path), method=method)
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode())


def aberto():
    try:
        http('/json/version')
        return True
    except Exception:
        return False


def pagina_info():
    ps = [t for t in http('/json/list') if t.get('type') == 'page']
    if not ps:
        return http('/json/new?about:blank', 'PUT')
    for t in ps:
        if 'teams.' in t.get('url', ''):
            return t
    return ps[0]


def pagina():
    return WS(pagina_info()['webSocketDebuggerUrl'])


def aba_nova(url):
    """Abre o URL num separador novo e fecha os outros. O aviso do Chrome "Quer abrir Microsoft Teams?"
    pertence ao separador do launcher: so desaparece fechando esse separador."""
    novo = http('/json/new?about:blank', 'PUT')
    for t in http('/json/list'):
        if t.get('type') == 'page' and t.get('id') != novo.get('id'):
            try:
                http('/json/close/' + t['id'])
            except Exception:
                pass
    time.sleep(1)
    w = WS(novo['webSocketDebuggerUrl'])
    w.cmd('Page.navigate', {'url': url})
    return w


def maximizar():
    try:
        b = WS(http('/json/version')['webSocketDebuggerUrl'])
        w = b.cmd('Browser.getWindowForTarget', {'targetId': pagina_info()['id']})
        b.cmd('Browser.setWindowBounds', {'windowId': w['windowId'], 'bounds': {'windowState': 'normal'}})
        b.cmd('Browser.setWindowBounds', {'windowId': w['windowId'], 'bounds': {'windowState': 'maximized'}})
        b.close()
    except Exception as e:
        log('maximizar falhou: %s' % e)


def abrir():
    if aberto():
        return 'ja aberto'
    if not os.path.isdir(APP):
        return 'ERRO: falta %s' % APP
    pd = os.path.join(PERFIL, 'Default')
    if not os.path.isdir(pd):
        os.makedirs(pd)
        prefs = {
            'protocol_handler': {'excluded_schemes': {'msteams': True, 'ms-teams': True}},
            'profile': {'default_content_setting_values': {
                'media_stream_mic': 2, 'media_stream_camera': 2, 'notifications': 2, 'geolocation': 2}},
            'browser': {'has_seen_welcome_page': True, 'check_default_browser': False},
            'translate': {'enabled': False},
        }
        with open(os.path.join(pd, 'Preferences'), 'w') as f:
            json.dump(prefs, f)
    # um Chrome for Testing que ficou aberto sem a porta prende o perfil: fecha-o antes
    if subprocess.run(['pkill', '-f', 'webinar-attendee/chrome-perfil']).returncode == 0:
        time.sleep(3)
    subprocess.run(['open', '-na', APP, '--args',
                    '--user-data-dir=' + PERFIL, '--remote-debugging-port=%d' % PORTA,
                    '--no-first-run', '--no-default-browser-check', '--disable-search-engine-choice-screen',
                    '--autoplay-policy=no-user-gesture-required', '--disable-backgrounding-occluded-windows',
                    '--disable-renderer-backgrounding', '--disable-background-timer-throttling',
                    '--disable-features=Translate,MediaRouter,GlobalMediaControls',
                    '--window-size=1600,1000', 'about:blank'])
    for _ in range(40):
        if aberto():
            time.sleep(2)
            maximizar()
            return 'aberto'
        time.sleep(1)
    return 'ERRO: o Chrome for Testing nao abriu'


def fechar():
    try:
        b = WS(http('/json/version')['webSocketDebuggerUrl'])
        b._frame(1, json.dumps({'id': 1, 'method': 'Browser.close', 'params': {}}).encode())
        b.close()
    except Exception:
        pass
    time.sleep(3)
    subprocess.run(['pkill', '-f', 'remote-debugging-port=%d' % PORTA])
    return 'fechado'


JS_OLHAR = r'''(() => {
  const docs = [[document, 0, 0]];
  for (const f of document.querySelectorAll('iframe')) {
    try { if (f.contentDocument && f.contentDocument.body) { const r = f.getBoundingClientRect(); docs.push([f.contentDocument, r.left, r.top]); } } catch (e) {}
  }
  const vis = e => { const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return false;
    const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0'; };
  const txt = e => ((e.getAttribute('aria-label') || '') + ' ' + (e.innerText || e.title || '')).replace(/\s+/g, ' ').trim();
  const out = { url: location.href, titulo: document.title, botoes: [], campos: [], tids: [], texto: '' };
  for (const [d] of docs) {
    for (const e of d.querySelectorAll('button,[role=button],a,[role=switch],[role=checkbox],[role=radio],[role=menuitemradio],input,[data-tid]')) {
      if (!vis(e)) continue;
      const tag = e.tagName.toLowerCase();
      const tid = e.getAttribute('data-tid') || '';
      if (tag === 'input' && !['checkbox','radio'].includes(e.type)) {
        out.campos.push({ tipo: e.type, ph: e.placeholder || '', aria: e.getAttribute('aria-label') || '', valor: e.value || '', tid: tid }); continue; }
      const role = e.getAttribute('role') || tag;
      if (['button','a','switch','checkbox','radio','menuitemradio','input'].includes(role) || tag === 'button') {
        const t = txt(e);
        if (t || tid) out.botoes.push({ t: t.slice(0, 90), tid: tid, role: role,
          on: e.getAttribute('aria-checked') || e.getAttribute('aria-pressed') || (e.checked === undefined ? '' : String(e.checked)),
          dis: !!(e.disabled || e.getAttribute('aria-disabled') === 'true') });
      } else if (tid) out.tids.push(tid);
    }
    out.texto += ' ' + (d.body ? d.body.innerText : '');
  }
  out.texto = out.texto.replace(/\s+/g, ' ').trim().slice(0, 3000);
  out.botoes = out.botoes.slice(0, 80); out.tids = [...new Set(out.tids)].slice(0, 100);
  return JSON.stringify(out);
})()'''

JS_ACHAR = r'''(() => {
  const A = %s;
  const docs = [[document, 0, 0]];
  for (const f of document.querySelectorAll('iframe')) {
    try { if (f.contentDocument && f.contentDocument.body) { const r = f.getBoundingClientRect(); docs.push([f.contentDocument, r.left, r.top]); } } catch (e) {}
  }
  const vis = e => { const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return false;
    const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0'; };
  const txt = e => ((e.getAttribute('aria-label') || '') + ' ' + (e.innerText || e.title || '')).replace(/\s+/g, ' ').trim();
  const re = A.re ? new RegExp(A.re, 'i') : null;
  for (const [d, ox, oy] of docs) {
    for (const e of d.querySelectorAll(A.sel)) {
      if (!vis(e)) continue;
      if (A.tid && e.getAttribute('data-tid') !== A.tid) continue;
      if (re && !(re.test(txt(e)) || re.test((e.innerText || '').trim()) || re.test(e.getAttribute('aria-label') || '') || re.test(e.placeholder || ''))) continue;
      if (A.on !== undefined && A.on !== null) { const v = e.getAttribute('aria-checked') || e.getAttribute('aria-pressed') || ''; if (v !== A.on) continue; }
      if (e.disabled || e.getAttribute('aria-disabled') === 'true') continue;
      e.scrollIntoView({ block: 'center', inline: 'center' });
      if (A.focar) { e.focus(); if (e.select) e.select(); }
      if (A.js) { e.click(); }
      const r = e.getBoundingClientRect();
      return JSON.stringify({ x: ox + r.left + r.width / 2, y: oy + r.top + r.height / 2, t: txt(e).slice(0, 60), valor: e.value || '' });
    }
  }
  return '';
})()'''

BOTOES = 'button,[role=button],a,[role=switch],[role=checkbox],[role=radio],[role=menuitemradio]'


def olhar(w):
    return json.loads(w.js(JS_OLHAR))


def achar(w, sel=BOTOES, re_=None, tid=None, on=None, focar=False, js=False):
    v = w.js(JS_ACHAR % json.dumps({'sel': sel, 're': re_, 'tid': tid, 'on': on, 'focar': focar, 'js': js}))
    return json.loads(v) if v else None


def clicar_em(w, el):
    for tipo in ('mouseMoved', 'mousePressed', 'mouseReleased'):
        p = {'type': tipo, 'x': el['x'], 'y': el['y']}
        if tipo != 'mouseMoved':
            p.update({'button': 'left', 'clickCount': 1})
        w.cmd('Input.dispatchMouseEvent', p)
    return el.get('t', '')


def clicar(w, js=False, **kw):
    """js=True: clique por JavaScript (element.click()). Passa mesmo com um aviso do Chrome por cima
    da pagina, que bloqueia os cliques de rato; usar so em botoes, nunca em interruptores."""
    el = achar(w, js=js, **kw)
    if not el:
        return None
    if js:
        return (el.get('t', '') or '(sem texto)') + ' [js]'
    return clicar_em(w, el) or '(sem texto)'


def classificar(o):
    u = o.get('url', '')
    t = o.get('texto', '')
    bts = o.get('botoes', [])
    tids = set(o.get('tids', [])) | {b['tid'] for b in bts}
    if u.startswith('about:') or not u:
        return 'outro'
    if 'dynamics.com' in u or 'marketingusercontent' in u:
        return 'checkin'
    if re.search(R_RECUSADO, t, re.I):
        return 'recusado'
    if re.search(R_FIM, t, re.I) and not any(re.search(R_SAIR, b['t'], re.I) for b in bts):
        return 'fim'
    entrar = 'prejoin-join-button' in tids or any(re.search(R_ENTRAR, b['t'], re.I) for b in bts)
    if re.search(R_SALA, t, re.I) and not entrar:
        return 'sala'
    if tids & {'hangup-main-btn', 'hangup-button', 'call-hangup', 'hangup-leave-button'} or \
            (not entrar and any(re.search(R_SAIR, b['t'], re.I) for b in bts)):
        return 'reuniao'
    if entrar:
        return 'previa'
    if 'launcher' in u or any(re.search(R_LAUNCHER, b['t'], re.I) for b in bts):
        return 'launcher'
    return 'outro'


def teams_directo(url):
    """Tira do link do check-in (Dynamics) o link directo do Teams, para o caso de o check-in falhar."""
    u = url
    for _ in range(8):
        m = re.search(r'https://teams\.microsoft\.com/l/meetup-join/[^"\s]+?context=(%7[bB]|\{).*?(%7[dD]|\})', u)
        if m:
            return m.group(0)
        u2 = urllib.parse.unquote(u)
        if u2 == u:
            break
        u = u2
    return None


class _Chegou(Exception):
    def __init__(self, url):
        Exception.__init__(self, url)
        self.url = url


class _ParaNoTeams(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        if 'teams.microsoft.com' in newurl:
            raise _Chegou(newurl)
        return urllib.request.HTTPRedirectHandler.redirect_request(self, req, fp, code, msg, hdrs, newurl)


def resolver(url):
    """Segue os redireccionamentos do link pessoal (rastreio + check-in do organizador, que regista a presenca)
    e devolve o link do Teams, sem o abrir no browser."""
    if 'teams.microsoft.com/l/meetup-join/' in url:
        return url
    try:
        op = urllib.request.build_opener(_ParaNoTeams)
        op.addheaders = [('User-Agent', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
                                        '(KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36')]
        op.open(url, timeout=25).read(200000)
        log('check-in: sem redireccionamento para o Teams')
    except _Chegou as e:
        log('check-in feito')
        return e.url
    except Exception as e:
        log('check-in falhou: %s' % e)
    return teams_directo(url)


def web_url(meetup):
    """Converte o link teams.microsoft.com/l/meetup-join/... no da versao web, que nao passa pela
    pagina launcher (e pelo aviso do Chrome "Quer abrir Microsoft Teams?")."""
    if not meetup:
        return None
    i = meetup.find('/l/meetup-join/')
    if i < 0:
        return None
    resto = meetup[i:]
    if '?' in resto:
        cam, q = resto.split('?', 1)
        resto = urllib.parse.unquote(cam) + '?' + q
    else:
        resto = urllib.parse.unquote(resto)
    if 'anon=true' not in resto:
        resto += ('&' if '?' in resto else '?') + 'anon=true'
    return 'https://teams.microsoft.com/_#' + resto


JS_NOME = r'''(() => {
  const N = %s;
  const e = document.querySelector('input[data-tid="prejoin-display-name-input"]') ||
    [...document.querySelectorAll('input[type=text],input:not([type])')].find(i => /name|nome/i.test((i.placeholder || '') + (i.getAttribute('aria-label') || '')));
  if (!e) return 'sem campo de nome';
  if (e.value.trim()) return 'nome ja preenchido: ' + e.value;
  const S = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
  e.focus(); S.call(e, N);
  e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true }));
  return 'nome preenchido [js]: ' + e.value;
})()'''


def entrar_activo(w):
    o = olhar(w)
    return any(b['tid'] == 'prejoin-join-button' and not b['dis'] for b in o['botoes'])


def web_do_launcher(u):
    """Na pagina launcher do Teams, o link da versao web vem no parametro url; abri-lo directamente
    evita o aviso do Chrome "Quer abrir Microsoft Teams?", que bloqueia os cliques na pagina."""
    try:
        alvo = urllib.parse.parse_qs(urllib.parse.urlparse(u).query).get('url', [''])[0]
        if alvo.startswith('/'):
            p = urllib.parse.urlparse(u)
            return p.scheme + '://' + p.netloc + alvo
    except Exception:
        pass
    return None


def foto(w, ficheiro):
    r = w.cmd('Page.captureScreenshot', {'format': 'jpeg', 'quality': 70})
    with open(ficheiro, 'wb') as f:
        f.write(base64.b64decode(r['data']))
    return ficheiro


def preencher_nome(w):
    r = w.js(JS_NOME % json.dumps(NOME))
    time.sleep(1)
    if r.startswith('nome ja') or entrar_activo(w):
        return r
    el = achar(w, sel='input', tid='prejoin-display-name-input', focar=True) or \
        achar(w, sel='input[type=text],input:not([type])', re_=r'name|nome', focar=True)
    if not el:
        return r
    # o valor posto por JavaScript nao foi aceite: escreve-o como teclado (por cima do seleccionado)
    w.js("(() => { const e = document.activeElement; if (e && e.select) e.select(); })()")
    w.cmd('Input.insertText', {'text': NOME})
    return 'nome preenchido (teclado)'


def desligar_dispositivos(w):
    feitos = []
    for _ in range(3):
        t = clicar(w, sel='[role=switch],[role=checkbox],button[aria-pressed],input[type=checkbox]', re_=R_DISPOSITIVO, on='true')
        if not t:
            break
        feitos.append(t)
        time.sleep(1)
    t = clicar(w, sel='[role=radio],[role=menuitemradio],input[type=radio],button', re_=R_AUDIO_PC, on='false')
    if t:
        feitos.append(t)
    return ', '.join(feitos) or 'nada a desligar'


def entrar(url, ensaio=False):
    r = abrir()
    if r.startswith('ERRO'):
        log(r)
        return r
    directo = teams_directo(url)
    alvo = resolver(url)
    web = web_url(alvo) or web_url(directo)
    w = pagina()
    w.cmd('Page.navigate', {'url': web or url})
    log('link aberto%s%s' % (' (versao web)' if web else ' (original)', ' (ensaio)' if ensaio else ''))
    t0 = time.time()
    ult = None
    nome = disp = None
    tentou_directo = False
    tentou_web = False
    passou = False   # ja chegou ao launcher ou a pre-visualizacao
    t_clique = None  # quando carregou em "Participar agora" sem ter entrado
    recarga = web or url
    while time.time() - t0 < 240:
        time.sleep(2.5)
        try:
            o = olhar(w)
        except Exception:
            try:
                w.close()
                time.sleep(2)
                w = pagina()
            except Exception:
                pass
            continue
        e = classificar(o)
        if e != ult:
            log('estado: %s (%s)' % (e, o['url'][:90]))
            ult = e
        if e in ('sala', 'reuniao'):
            w.close()
            return e
        if e in ('recusado', 'fim'):
            w.close()
            return e
        t = clicar(w, js=True, sel='button,[role=button]', re_=R_SEM_AUDIO)
        if t:
            log('clicado: %s' % t)
            continue
        if t_clique and e in ('previa', 'outro') and time.time() - t_clique > 60:
            log('sem entrar 60 s depois de "Participar agora" (estado %s): pre-visualizacao de novo' % e)
            w.close()
            w = aba_nova(recarga)
            t_clique = None
            nome = disp = None
            continue
        if e in ('checkin', 'outro') and not passou and time.time() - t0 > 45 and directo and not tentou_directo:
            log('check-in parado: a abrir o link directo do Teams (versao web)')
            recarga = web_url(directo) or directo
            w.cmd('Page.navigate', {'url': recarga})
            tentou_directo = True
            continue
        if e == 'launcher':
            passou = True
            lw = web_do_launcher(o['url'])
            lw = (web_url(lw) or lw) if lw and 'teams.microsoft.com' in lw else None
            if lw and not tentou_web:
                log('launcher: versao web num separador novo (fecha o aviso do Chrome)')
                w.close()
                recarga = lw
                w = aba_nova(lw)
                tentou_web = True
                continue
            t = clicar(w, js=True, sel='button,[role=button],a', tid='joinOnWeb') or \
                clicar(w, js=True, sel='button,[role=button],a', re_=R_LAUNCHER)
            if t:
                log('clicado: %s' % t)
                time.sleep(2)
            continue
        if e == 'previa':
            passou = True
            if nome is None:
                nome = preencher_nome(w)
                log(nome)
                time.sleep(1)
            if disp is None:
                disp = desligar_dispositivos(w)
                log('micro/camara: %s' % disp)
                time.sleep(1)
            if ensaio:
                f = foto(w, os.path.join(FOTOS, 'teams-previa.jpg'))
                activo = entrar_activo(w)
                log('ensaio: parado antes de "Participar agora" (botao %s; %s)' % ('activo' if activo else 'INACTIVO', f))
                w.close()
                return 'previa (ensaio, nao entrei; botao %s)' % ('activo' if activo else 'INACTIVO')
            t = clicar(w, js=True, sel='button,[role=button]', tid='prejoin-join-button') or \
                clicar(w, js=True, sel='button,[role=button]', re_=R_ENTRAR)
            if t:
                log('clicado: %s' % t)
                t_clique = time.time()
                time.sleep(4)
    try:
        foto(w, os.path.join(FOTOS, 'teams-erro.jpg'))
        w.close()
    except Exception:
        pass
    log('ERRO: nao entrou em 4 min (ultimo estado: %s)' % ult)
    return 'ERRO: nao entrou (ultimo estado: %s)' % ult


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    c = a[0]
    if c == 'abrir':
        print(abrir())
    elif c == 'fechar':
        print(fechar())
    elif c == 'entrar':
        print(entrar(a[1], len(a) > 2 and a[2] == 'ensaio'))
    elif c == 'directo':
        print(teams_directo(a[1]))
    elif not aberto():
        print('fechado')
    elif c == 'estado':
        w = pagina()
        try:
            print(classificar(olhar(w)))
        except Exception:
            print('outro')
        w.close()
    elif c == 'mostrar':
        w = pagina()
        o = olhar(w)
        o['estado'] = classificar(o)
        print(json.dumps(o, ensure_ascii=False, indent=1))
        w.close()
    elif c == 'clicar':
        w = pagina()
        print(clicar(w, re_=a[1]) or 'nada encontrado')
        w.close()
    elif c == 'foto':
        w = pagina()
        print(foto(w, a[1]))
        w.close()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
