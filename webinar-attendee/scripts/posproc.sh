#!/bin/bash
# Pós-processamento: corte do silêncio, transcrição (whisper.cpp) e capturas dos diapositivos.
# Uso: posproc.sh [AAAA-MM-DD] [pasta_origem]   (por omissão: dia do INICIO e ~/Movies/Webinars)
# Move "Webinar AAAA-MM-DD*.mp4" para "~/Movies/Webinars/<NOME> AAAA-MM-DD/" e cria lá (no fim, a pasta vai para $ARQUIVO):
#   <NOME> AAAA-MM-DD.mp4 (cortado), transcricao-N.txt/.srt, transcricao-limpa-N.txt ([h:mm:ss] texto),
#   diapositivos-N/*.jpg, diapositivos-N.tempos.txt; o original fica em "gravacao-completa (pode apagar)/"
. "$HOME/Library/Application Support/webinar-attendee/comum.sh"
export PATH=/opt/homebrew/bin:$PATH
DIA="${1:-$DIA}"
ORIG="${2:-$PASTA}"
MODELO="$D/modelos/ggml-large-v3-turbo.bin"
TMP="$HOME/Library/Caches/webinar-attendee"
OUT="$PASTA/$NOME $DIA"
COMPLETA="$OUT/gravacao-completa (pode apagar)"
plog() { log "posproc: $*"; }

mkdir -p "$OUT" "$TMP"
shopt -s nullglob
VIDS=("$ORIG/Webinar $DIA"*.mp4)
[ ${#VIDS[@]} -eq 0 ] && { plog "nenhum vídeo de $DIA em $ORIG"; exit 1; }
plog "início, ${#VIDS[@]} vídeo(s)"

N=0
for V in "${VIDS[@]}"; do
  N=$((N + 1))
  SUF=""; [ ${#VIDS[@]} -gt 1 ] && SUF="-$N"
  mkdir -p "$COMPLETA"
  mv "$V" "$COMPLETA/" && V="$COMPLETA/$(basename "$V")"

  # 1. corte: tira o silêncio do início (sala de espera) e do fim (depois de o webinar acabar)
  ffmpeg -nostdin -i "$V" -vn -af silencedetect=noise=-50dB:d=30 -f null - 2> "$TMP/silencio-$N.txt"
  DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$V")
  read C_INI C_FIM <<< "$(/usr/bin/python3 - "$TMP/silencio-$N.txt" "${DUR:-0}" <<'EOF'
import re, sys
t = open(sys.argv[1], errors='replace').read()
dur = float(sys.argv[2] or 0)
st = [float(x) for x in re.findall(r'silence_start: (-?[\d.]+)', t)]
en = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', t)]
ini, fim = 0.0, dur
if st and st[0] <= 1 and en:
    ini = max(0.0, en[0] - 5)
if st and (len(st) > len(en) or en[-1] >= dur - 1):   # o ffmpeg novo fecha o último silêncio no fim do ficheiro
    fim = min(dur, st[-1] + 5)
print('%.1f %.1f' % (ini, fim))
EOF
)"
  CORTADO="$OUT/$NOME $DIA$SUF.mp4"
  if /usr/bin/python3 -c "import sys; sys.exit(0 if float('$C_FIM') - float('$C_INI') >= 600 else 1)" 2>/dev/null; then
    ffmpeg -nostdin -loglevel error -y -ss "$C_INI" -to "$C_FIM" -i "$V" -c copy "$CORTADO" \
      && plog "vídeo $N cortado: ${C_INI}s a ${C_FIM}s de ${DUR}s" \
      || { cp "$V" "$CORTADO"; plog "corte $N falhou: fica o vídeo completo"; }
  else
    cp "$V" "$CORTADO"
    plog "vídeo $N sem corte (parte útil < 10 min ou silêncio não detectado: ${C_INI}-${C_FIM} de ${DUR}s)"
  fi
  V="$CORTADO"

  # 2. áudio para o whisper
  WAV="$TMP/audio-$DIA-$N.wav"
  ffmpeg -nostdin -loglevel error -y -i "$V" -vn -ac 1 -ar 16000 -c:a pcm_s16le "$WAV" \
    && plog "áudio $N extraído"

  # 3. diapositivos: mudança de cena nos fotogramas-chave, no máximo 1 a cada 30 s
  mkdir -p "$OUT/diapositivos-$N"
  ffmpeg -nostdin -skip_frame nokey -i "$V" -an \
    -vf "select='gt(scene,0.08)*(isnan(prev_selected_t)+gte(t-prev_selected_t,30))',showinfo,scale=1280:-2" \
    -fps_mode vfr -strict unofficial -q:v 3 "$OUT/diapositivos-$N/%03d.jpg" 2> "$TMP/showinfo-$N.txt"
  grep -o 'n: *[0-9]* .*pts_time:[0-9.]*' "$TMP/showinfo-$N.txt" \
    | sed -E 's/n: *([0-9]+) .*pts_time:([0-9.]+)/\1 \2/' \
    | awk '{printf "%03d.jpg  %02d:%02d:%02d\n", $1+1, $2/3600, ($2%3600)/60, $2%60}' \
    > "$OUT/diapositivos-$N.tempos.txt"
  plog "diapositivos $N: $(ls "$OUT/diapositivos-$N" | wc -l | tr -d ' ')"

  # 4. transcrição (+ versão limpa com tempos, relativos ao vídeo cortado)
  if [ -f "$MODELO" ] && command -v whisper-cli >/dev/null; then
    if caffeinate -i whisper-cli -m "$MODELO" -l "${LINGUA:-auto}" -mc 0 -t 8 -f "$WAV" -otxt -osrt \
         -of "$OUT/transcricao-$N" > "$TMP/whisper-$N.log" 2>&1; then
      tr -d '\r' < "$OUT/transcricao-$N.srt" | awk 'BEGIN{RS=""; FS="\n"}
        NF >= 3 { split($2, a, " --> "); split(a[1], t, ":");
                  printf "[%d:%s:%s]", t[1] + 0, t[2], substr(t[3], 1, 2);
                  for (i = 3; i <= NF; i++) printf " %s", $i; printf "\n" }' \
        > "$OUT/transcricao-limpa-$N.txt"
      plog "transcrição $N feita ($(wc -w < "$OUT/transcricao-$N.txt" | tr -d ' ') palavras)"
    else
      plog "ERRO na transcrição $N (ver $TMP/whisper-$N.log)"
    fi
  else
    plog "whisper ou modelo em falta: transcrição $N não feita"
  fi
done
# 5. arquivo: se houver $ARQUIVO (settings.conf), a pasta vai para lá (ex.: uma pasta no Ambiente de trabalho).
#    Só no fim e de uma vez: o macOS não deixa os jobs do launchd listar o Ambiente de trabalho,
#    mas deixa mover para lá uma pasta criada por eles.
if [ -n "$ARQUIVO" ] && [ -d "$ARQUIVO" ] && [ ! -e "$ARQUIVO/$NOME $DIA" ]; then
  if mv "$OUT" "$ARQUIVO/"; then plog "pasta movida para $ARQUIVO/$NOME $DIA"
  else plog "ERRO ao mover para $ARQUIVO: a pasta ficou em $OUT"; fi
else
  plog "a pasta ficou em $OUT (arquivo em falta ou já há lá uma pasta $NOME $DIA)"
fi
plog "fim"
exit 0
