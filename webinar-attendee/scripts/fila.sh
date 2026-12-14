#!/bin/bash
# Fila de webinars: fila.tsv (TAB: NOME INICIO FIM LINGUA PLATAFORMA URL, hora local do Mac, por ordem de INICIO).
# Uso: fila.sh proximo            -> escreve no webinar.conf o próximo por fazer cujo FIM ainda não passou e agenda-o
#      fila.sh feito NOME INICIO  -> marca como feito (chamado pelo depois.sh)
#      fila.sh vigiar             -> vigia (launchd, de 15 em 15 min e no login): avança a fila quando o webinar do
#                                    webinar.conf já acabou e arranca o acordado/gravar que não arrancaram (Mac reiniciado)
#      fila.sh ver                -> mostra a fila
#      fila.sh link NOME URL      -> troca o link de um webinar
#      fila.sh instalar           -> carrega o vigia (local.webinar-attendee.fila)
D="$HOME/Library/Application Support/webinar-attendee"
F="$D/fila.tsv"
FEITOS="$D/fila-feitos.txt"
PASTA="$HOME/Movies/Webinars"
LOG="$PASTA/gravacao.log"
LA="$HOME/Library/LaunchAgents"
U=$(id -u)
mkdir -p "$PASTA"; touch "$FEITOS"
log() { echo "$(date '+%F %T') fila: $*" >> "$LOG"; }
now() { date +%s; }
ts() { date -j -f '%Y-%m-%d %H:%M:%S' "$1:00" +%s 2>/dev/null; }
linhas() { grep -v '^#' "$F" | grep -v '^[[:space:]]*$'; }
conf() { ( . "$D/webinar.conf" 2>/dev/null; eval echo "\$$1" ); }
corre() { pgrep -f "webinar-attendee/$1" >/dev/null; }

escrever() {  # NOME INICIO FIM LINGUA PLATAFORMA URL
  local tmp="$D/webinar.conf.novo"
  {
    echo "# Configuração do próximo webinar (escrita por fila.sh a partir de fila.tsv)"
    echo "NOME=\"$1\""
    echo "INICIO=\"$2\""
    echo "FIM=\"$3\""
    echo "LINGUA=\"$4\""
    echo "PLATAFORMA=\"$5\""
    if [ "$5" = "teams" ]; then echo "TEAMS_URL='$6'"; echo "ZOOM_URL=''"
    else echo "TEAMS_URL=''"; echo "ZOOM_URL='$6'"; fi
  } > "$tmp" && mv "$tmp" "$D/webinar.conf"
}

proximo() {
  local agora tf N I FM L P URL
  corre gravar && { log "proximo recusado: há uma gravação a correr"; echo "a gravar agora: não mexo no agendamento"; return 2; }
  agora=$(now)
  while IFS=$'\t' read -r N I FM L P URL; do
    grep -qxF "$N|$I" "$FEITOS" && continue
    tf=$(ts "$FM"); [ -z "$tf" ] && { log "linha com data inválida: $N"; continue; }
    [ "$agora" -ge "$tf" ] && continue
    escrever "$N" "$I" "$FM" "$L" "$P" "$URL"
    log "próximo: $N ($I → ${FM#* })"
    case "$URL" in *redirectUri=) log "AVISO: $N ainda sem link do Teams no email (só o check-in)";; esac
    /bin/bash "$D/agendar.sh" </dev/null
    return 0
  done < <(linhas)
  log "fila esgotada: nada mais para agendar"
  return 1
}

arranca() {
  launchctl kickstart "gui/$U/local.webinar-attendee.$1" 2>/dev/null && return 0
  [ -f "$LA/local.webinar-attendee.$1.plist" ] && launchctl bootstrap "gui/$U" "$LA/local.webinar-attendee.$1.plist" 2>/dev/null
  launchctl kickstart "gui/$U/local.webinar-attendee.$1" 2>/dev/null || /bin/bash "$D/agendar.sh" </dev/null >/dev/null
}

vigiar() {
  { corre gravar || corre depois.sh; } && return 0
  local ti tf T
  tf=$(ts "$(conf FIM)")
  if [ -z "$tf" ] || [ "$(now)" -ge $(( tf + 600 )) ]; then
    log "vigia: o webinar do webinar.conf já acabou ($(conf NOME)): a avançar"
    proximo || return 0
    tf=$(ts "$(conf FIM)")
  fi
  ti=$(ts "$(conf INICIO)"); T=$(now)
  grep -qxF "$(conf NOME)|$(conf INICIO)" "$FEITOS" && return 0
  if [ "$T" -ge $(( ti - 129600 )) ] && [ "$T" -lt $(( tf + 900 )) ] && ! corre acordado.sh; then
    log "vigia: acordado não estava a correr: arrancado"; arranca acordado
  fi
  if [ "$T" -ge $(( ti - 600 )) ] && [ "$T" -lt $(( tf - 300 )) ] && ! corre gravar; then
    log "vigia: gravação não estava a correr: arrancada"; arranca gravar
  fi
}

ver() {
  local agora cur e N I FM L P URL
  agora=$(now); cur="$(conf NOME)|$(conf INICIO)"
  while IFS=$'\t' read -r N I FM L P URL; do
    e="por fazer"
    grep -qxF "$N|$I" "$FEITOS" && e="feito"
    [ "$e" != "feito" ] && [ "$agora" -ge "$(ts "$FM")" ] && e="passou sem gravar"
    [ "$N|$I" = "$cur" ] && e="AGENDADO"
    case "$URL" in *redirectUri=) e="$e, ainda sem link do Teams";; esac
    printf '%s-%s  %s  %s  (%s)\n' "$I" "${FM#* }" "$L" "$N" "$e"
  done < <(linhas)
}

instalar() {
  local P="$LA/local.webinar-attendee.fila.plist"
  mkdir -p "$LA"
  cat > "$P" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>Label</key><string>local.webinar-attendee.fila</string>
	<key>ProgramArguments</key>
	<array><string>/bin/bash</string><string>$D/fila.sh</string><string>vigiar</string></array>
	<key>StartInterval</key><integer>900</integer>
	<key>RunAtLoad</key><true/>
	<key>StandardOutPath</key><string>$PASTA/launchd-fila.log</string>
	<key>StandardErrorPath</key><string>$PASTA/launchd-fila.log</string>
</dict>
</plist>
EOF
  plutil -lint "$P" >/dev/null || { echo "ERRO no plist da fila"; return 1; }
  launchctl bootout "gui/$U/local.webinar-attendee.fila" 2>/dev/null
  launchctl bootstrap "gui/$U" "$P" && echo "vigia da fila carregado (15 em 15 min e no login)"
}

case "$1" in
  proximo) proximo ;;
  feito) grep -qxF "$2|$3" "$FEITOS" || echo "$2|$3" >> "$FEITOS"; log "feito: $2 ($3)" ;;
  vigiar) vigiar ;;
  ver) ver ;;
  instalar) instalar ;;
  link)
    /usr/bin/python3 - "$F" "$2" "$3" <<'EOF'
import sys
f, n, u = sys.argv[1:4]
L = open(f).read().split('\n'); k = 0
for i, l in enumerate(L):
    c = l.split('\t')
    if len(c) == 6 and c[0] == n:
        c[5] = u; L[i] = '\t'.join(c); k += 1
open(f, 'w').write('\n'.join(L))
print('linhas alteradas: %d' % k)
EOF
    ;;
  *) sed -n '2,9p' "$0" ;;
esac
