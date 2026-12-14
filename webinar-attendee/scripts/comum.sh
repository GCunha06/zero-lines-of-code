# Funções comuns aos scripts webinar-attendee (carregado com ". comum.sh")
D="$HOME/Library/Application Support/webinar-attendee"
PASTA="$HOME/Movies/Webinars"
ARQUIVO=""   # destino final de cada webinar (opcional, em settings.conf); vazio = fica em $PASTA
[ -f "$D/settings.conf" ] && . "$D/settings.conf"   # TEAMS_NOME e ARQUIVO
[ -n "$TEAMS_NOME" ] && export TEAMS_NOME
LOG="$PASTA/gravacao.log"
mkdir -p "$PASTA"
. "${GCW_CONF:-$D/webinar.conf}"
log() { echo "$(date '+%F %T') $*" >> "$LOG"; }
now() { date +%s; }
ts() { date -j -f '%Y-%m-%d %H:%M:%S' "$1:00" +%s; }
T_INI=$(ts "$INICIO")
T_FIM=$(ts "$FIM")
DIA=$(date -r "$T_INI" +%Y-%m-%d)
