#!/bin/bash
# Ensaio de todos os links da fila: abre cada reunião no Teams até ao ecrã "Participar agora", sem entrar.
D="$HOME/Library/Application Support/webinar-attendee"
R="$HOME/Library/Caches/webinar-attendee/fila-pacote/ensaios.txt"
cd "$D" || exit 1
: > "$R"
grep -v '^#' fila.tsv | cut -f1,6 | while IFS=$'\t' read -r n u; do
  m=$(/usr/bin/python3 teams.py directo "$u" </dev/null 2>&1 | tail -1)
  if [ "$m" = "None" ]; then echo "$n | sem link do Teams" >> "$R"; continue; fi
  r=$(/usr/bin/python3 teams.py entrar "$m" ensaio </dev/null 2>&1 | tail -1)
  echo "$n | $r" >> "$R"
done
/usr/bin/python3 teams.py fechar </dev/null >/dev/null 2>&1
echo "FIM" >> "$R"
