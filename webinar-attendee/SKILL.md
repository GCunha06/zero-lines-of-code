---
name: webinar-attendee
description: Use when the user wants their Mac to join Zoom or Microsoft Teams webinars by itself, record them, transcribe them on the machine and get a short summary, a study document or a listen-later version of each one. Covers first-time setup (starts with a short interview), adding webinars to the queue, checking a recording and writing the study material.
---

# Webinar attendee

The user's Mac keeps a **queue of webinars**. At the scheduled time it joins by itself (Zoom through the Zoom app, Teams through Chrome for Testing driven over the debugging port), records the window and the system sound with OBS, detects the end, schedules the next webinar in the queue and transcribes the recording locally with whisper.cpp. Everything on the Mac runs under launchd. Your part as the assistant: set it up, put webinars in the queue, check that each recording worked, and write the study material from the transcript.

Why it is built this way: an attendee gets no record button, so the Mac records its own screen and sound.

You need a way to run shell commands on the user's Mac. If you don't have one, say so before anything else: without it you can only write study material from a transcript the user gives you.

Recordings are the user's personal study copy. Queue only webinars the user is registered for, and never upload or share a recording.

## Start here

Look for `~/Library/Application Support/webinar-attendee/profile.md`.

- **It exists:** read it, don't ask those questions again, and go to the task (usually "Add a webinar").
- **It doesn't exist:** this is the first run. Ask the interview below in one message, in the user's language, before installing or changing anything.

### First-run interview

1. Which computer will do the recording: a Mac (Apple Silicon or Intel? which macOS version?) or Windows?
2. At webinar time, is it on, plugged in, logged in and unlocked? Lid open, or closed with an external display?
3. Which platforms are your webinars on: Zoom, Microsoft Teams, or both? (Other platforms are not supported.)
4. Where do the registration confirmations arrive? Can I read that mailbox, or will you paste or forward each confirmation?
5. What name should appear when the Mac joins a Teams meeting as a guest?
6. Which languages are the webinars in?
7. What do you want after each webinar? Pick any: (a) a 5-minute summary, (b) a study document, 15 to 20 minutes of reading, (c) a listen version, up to 30 minutes, for a text-to-speech app, (d) only the recording and the transcript. In which language?
8. In two lines: what do you do, and what do you want to get out of these webinars? (This drives the "what this means for you" part.)
9. Where should each webinar's folder end up, and where should listen versions go so your phone can reach them? (Default: everything stays in `~/Movies/Webinars`.)
10. Which webinars go in first? Send the confirmations or the name, date, time and link of each.

Then:

- **Windows:** go to "Windows" at the end. Tell the user plainly that it is untested there.
- **Mac:** run "Install from scratch", write the answers to `profile.md` (questions 1 to 9) and to `settings.conf` (name and archive folder), do the rehearsal, and only then queue the first webinars.

## How it works

| When | What |
|---|---|
| always (every 15 min and at login) | watcher `local.webinar-attendee.fila` (`fila.sh vigiar`): moves the queue on when the webinar in `webinar.conf` is over, and starts the `acordado` or `gravar` job if it didn't start (for example after a restart) |
| INICIO − 36 h | `acordado.sh`: the Mac stops going to sleep until FIM + 15 min |
| INICIO − 12 h | display kept on and unlocked (a locked screen records as black) |
| INICIO − 10 min | `gravar.sh` (Zoom) or, with `PLATAFORMA="teams"`, `gravar-teams.sh`: joins, switches OBS to the "Webinar" profile and scenes, records, un-mutes and sets the volume to 30 |
| joining (Teams) | `teams.py entrar` reaches the pre-join screen, fills the name, turns camera and microphone off and clicks "Join now". If the meeting isn't open yet the click hangs: after 60 s without getting in it opens the pre-join screen again in a fresh tab and clicks again. Each call lasts up to 4 min; `gravar-teams.sh` calls it again 30 s later |
| joining (Zoom) | `gravar.sh` opens the `zoommtg://` link, reads what Zoom shows by OCR and, if it is stuck on the preview or the audio prompt, clicks through with System Events. With no sound between INICIO + 2 min and INICIO + 40 min it reopens the link |
| during | joins again if it drops out; measures the sound level. End = Teams says the meeting ended, or 8 minutes of continuous silence after INICIO + 20 min, or FIM |
| end | restores OBS and the volume, closes everything, `depois.sh lancar`: isolates this webinar's videos, marks it done, schedules the next one and only then runs `posproc.sh` in a separate launchd job |
| after | `posproc.sh`: trims the silence at both ends, transcribes, captures the slides, and moves the folder to the archive if one is set |

Folders on the Mac:

- scripts: `~/Library/Application Support/webinar-attendee/`
- log and working area: `~/Movies/Webinars/` (`gravacao.log` is the log)
- result of each webinar: `~/Movies/Webinars/<NOME> YYYY-MM-DD/`, or the same folder inside `ARQUIVO` when `settings.conf` sets one. It holds the trimmed video, `transcricao-N.txt` and `.srt`, `transcricao-limpa-N.txt` (lines of `[h:mm:ss] text`), `diapositivos-N/` (slide captures) with `diapositivos-N.tempos.txt` (the time of each), and `gravacao-completa (pode apagar)/` (the untrimmed original, safe to delete)
- caches, rehearsals' output and backups: `~/Library/Caches/webinar-attendee/`

Disk: the speech model is 1.62 GB, and a 90-minute webinar takes about 3.6 GB of video (original plus trimmed).

### The queue

`fila.tsv` is TAB-separated, one webinar per line, in the Mac's local time, ordered by INICIO. Lines starting with `#` are comments. See `fila.example.tsv`.

```
NOME	INICIO	FIM	LINGUA	PLATAFORMA	URL
```

- `fila-feitos.txt` keeps the ones already recorded, one per line (`NOME|INICIO`).
- `fila.sh proximo` writes the first pending webinar whose FIM hasn't passed into `webinar.conf` and runs `agendar.sh`.
- Commands: `fila.sh ver` (show), `fila.sh link NOME URL` (replace a link), `fila.sh feito NOME "INICIO"` (mark done), `fila.sh instalar` (load the watcher), `agendar.sh estado` (what is scheduled), `agendar.sh retirar` (unschedule).

## Add a webinar

Read the confirmation and build one line per webinar.

**Teams, direct link.** A link with `teams.microsoft.com/l/meetup-join/…` goes in the URL column as it is.

**Teams through an event-registration page (Microsoft Dynamics 365).** The personal "join" link looks like `https://…mkt.dynamics.com/…/eventmanagement/checkin/stream?eventRegistrationId=…&redirectUri=<encoded Teams link>`. Put the whole check-in URL in the queue: at recording time `teams.py` follows it, which registers the check-in, and lands in the Teams meeting. If the URL ends in `redirectUri=` with nothing after it, the organiser hasn't created the meeting yet. Queue the line anyway, tell the user, and when the reminder email arrives replace the link with `fila.sh link NOME 'URL'`.

**Zoom.** Confirmations usually come from `no-reply@zoom.us`. Convert the link for the app:

- webinar `https://usXXweb.zoom.us/w/<ID>?tk=<TK>&pwd=<PWD>` becomes `zoommtg://usXXweb.zoom.us/join?action=join&confno=<ID>&tk=<TK>&pwd=<PWD>`
- meeting `…/j/<ID>?pwd=<PWD>` becomes the same without `tk`
- copy `tk` and `pwd` from the email text, never from a screenshot (l/I and 0/O get swapped)

**Every line:**

- Times: the email often states an offset such as "(GMT+01:00)". That is the real offset on that date. Convert to the Mac's local time with code, never by adding hours by hand.
- FIM = INICIO + announced duration + 45 min. With no announced duration, INICIO + 2 h 15.
- LINGUA is the language spoken in the session (`en`, `es`, `pt`, `fr`, `it`, `de`…; `auto` when unsure).
- NOME in ASCII, no spaces or slashes: `Organiser-Speaker-Topic`.
- A session already published as a video is a download, not a recording. Platforms other than Zoom and Teams: say this flow doesn't cover them.
- A mailbox thread with many confirmations is long: extract the fields with a short script, don't read it by eye.

### Queue it and validate

1. Add the lines to `fila.tsv` in order of INICIO, without duplicating what is there (`fila.sh ver`).
2. Teams: `python3 teams.py directo "<URL>"` must print the `meetup-join` link (`None` means there is no Teams link in it yet).
3. Rehearsal without joining: `ensaiar.sh` opens every queued Teams meeting up to the "Join now" button and stops there. About 15 s per link.
   - Warn the user first: Chrome for Testing windows will open for a few minutes; don't touch them.
   - Run it with `mkdir -p ~/Library/Caches/webinar-attendee/fila-pacote; nohup /bin/bash "$HOME/Library/Application Support/webinar-attendee/ensaiar.sh" &` and read `~/Library/Caches/webinar-attendee/fila-pacote/ensaios.txt`.
   - Expected on every line: `previa (ensaio, nao entrei; botao activo)`.
   - It uses the direct Teams link, never the check-in link, because the check-in registers attendance.
4. If the first webinar in the queue changed and nothing is recording, run `fila.sh proximo`. Confirm with `agendar.sh estado` and `fila.sh ver`.

## Rules for working on the Mac

- **Never run `fila.sh proximo` or `agendar.sh` while a recording is running** (`pgrep -fl webinar-attendee/gravar`). `proximo` refuses by itself; `agendar.sh` doesn't.
- Anything that takes long (model download, rehearsals, transcription) goes in `nohup … > log 2>&1 &`; check on it with short commands.
- Scripts assume Homebrew on Apple Silicon (`/opt/homebrew/bin`). On an Intel Mac change that path in `posproc.sh` and `teste-captura.sh` to `/usr/local/bin`.
- Before changing an installed script: copy the current one to `~/Library/Caches/webinar-attendee/backup-YYYYMMDD-HHMM/`, change it, check it with `bash -n` or `python3 -m py_compile`, then rehearse.
- Script comments, log lines, commands and file names are in Portuguese. Don't translate them: the scripts read each other's output. The glossary is at the end.
- Install nothing without the user's yes: say the name, where it comes from and the size.

## What the user has to do

Give them only the lines that apply:

1. Mac plugged in, logged in and **unlocked** when they leave. Nothing in full screen. Lid closed is fine as long as an external display stays on (it is the main display and the one recorded); with no external display, lid open.
2. System Settings › Battery › Options: "Prevent automatic sleeping on power adapter when the display is off". launchd doesn't wake a sleeping Mac: if it sleeps, the next recording fails.
3. After any restart: log in. The watcher picks the queue up by itself.
4. No macOS or OBS updates without telling you: after each one, run the capture test ("After a macOS or OBS update").
5. The display stays on all night before a morning webinar. That is on purpose. Brightness can go to minimum; it doesn't affect the recording.
6. While recording, the Mac un-mutes and sets the volume to 30, then restores what was there.

## Checks

If your environment can schedule a follow-up, schedule these two for each webinar in the next day or two. If it can't, tell the user the checks happen the next time they talk to you.

- **INICIO + 6 min:** `grep -v '^{' ~/Movies/Webinars/gravacao.log | tail -40`. Look for `Teams: sala` or `Teams: reuniao` (for Zoom, `Zoom ao entrar: reuniao` or `espera`), `gravação iniciada` and `som presente`. Lines saying `sem entrar 60 s depois de "Participar agora"` before the start time are normal: the meeting wasn't open yet. If it failed: `teams.py mostrar` and `teams.py estado`, then fix it.
- **FIM + 30 to 45 min:** confirm `depois: terminado` and `posproc: transcrição N feita`, and that the webinar's folder has `transcricao-limpa-N.txt`. With an archive folder set, also `posproc: pasta movida para …`; if the log says `a pasta ficou em …`, move it yourself. Check the transcript for one sentence repeated for minutes (see "Study material"). If post-processing hasn't finished, check again 15 minutes later. Then write the study material without asking again, and send a short message: useful duration, what the material covers, what went wrong in the recording, if anything.

## Install from scratch

Check what is there first:

```bash
sw_vers; uname -m; xcode-select -p
ls -d /Applications/OBS.app ~/Applications/zoom.us.app /Applications/zoom.us.app "$HOME/Applications/Google Chrome for Testing.app" 2>&1
PATH=/opt/homebrew/bin:/usr/local/bin:$PATH; command -v brew ffmpeg whisper-cli pandoc
ls -la "$HOME/Library/Application Support/webinar-attendee/" 2>&1
```

List what is missing with name, source and size, get one yes, then:

1. **Xcode Command Line Tools** (`xcode-select --install`): the scripts call `/usr/bin/python3`, and `swiftc` builds the OCR helper.
2. **Scripts:** copy everything in `scripts/` to `~/Library/Application Support/webinar-attendee/`, `chmod +x *.sh`, `mkdir modelos`.
3. **Settings:** copy `settings.example.conf` to `settings.conf` and fill in `TEAMS_NOME` (interview question 5) and, if the user wants one, `ARQUIVO` (question 9; the folder must already exist). Create `fila.tsv` with the header line from `fila.example.tsv`. Write `profile.md`.
4. **whisper.cpp and ffmpeg:** `brew install whisper-cpp ffmpeg`. Add `pandoc` if the user wants listen versions.
5. **Speech model** (1.62 GB, in nohup): `curl -sL -o "$HOME/Library/Application Support/webinar-attendee/modelos/ggml-large-v3-turbo.bin" https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin`
6. **Chrome for Testing** (Teams only): stable channel for the Mac's architecture from the official endpoint `googlechromelabs.github.io/chrome-for-testing`, installed as `~/Applications/Google Chrome for Testing.app`. `teams.py` creates its own profile in `~/Library/Caches/webinar-attendee/chrome-perfil` with microphone and camera blocked (the meeting's sound still plays) and uses debugging port 9333. Confirm with `python3 teams.py abrir` and `python3 teams.py fechar`.
7. **Zoom** (Zoom only): the Zoom desktop app, in `/Applications` or `~/Applications`. Check the installer's signature with `pkgutil --check-signature` before installing.
8. **OCR helper** (Zoom only): the package ships the source, not the binary. `swiftc -O ocr.swift -o ocr` in the scripts folder, then run `./ocr` on any screenshot with text to confirm it prints the text. Recognition languages are set in `ocr.swift` (Portuguese, Spanish, English).
9. **OBS:** see the version note under "After a macOS or OBS update". Only the user can grant "Screen & System Audio Recording" to OBS in System Settings › Privacy & Security. Then, with OBS closed, run `preparar-obs.sh` once, in nohup, from a context that has access to the screen. It turns on OBS's websocket (port 4455, with a generated password), creates the "Webinar" profile (1080p30, hybrid MP4, saved to `~/Movies/Webinars` as `Webinar YYYY-MM-DD hh-mm`) and the "Webinar" scenes with two sources: "Zoom" (application capture) and "Som do sistema" (system sound). `gravar-teams.sh` points the "Zoom" source at Chrome for Testing and puts it back at the end. Don't rename the sources: the scripts use those names.
10. **Accessibility** (Zoom only): the click that gets Zoom past its preview screen goes through System Events and needs Accessibility permission for `osascript`. Without it the click fails with error −1719 and the log says so.
11. **Watcher:** `fila.sh instalar`, then `fila.sh proximo` once there is a line in the queue.

**Rehearsal of a real recording** (after installing or changing any script), with the user at the Mac:

- Run it from launchd, not from your own shell, because permissions differ by context: a test plist in `~/Library/Caches/webinar-attendee/` with `RunAtLoad` that calls `gravar-teams.sh teste 75 <a "Meet now" link from the user's own Teams>` (or `gravar.sh teste 75` for Zoom, which uses the Zoom link of the webinar currently in `webinar.conf`).
- Ask the user to talk so there is sound.
- Log: `gravação iniciada`, `som presente`, `fim da gravação`.
- Picture: `ffmpeg -i <mp4> -vf fps=0.5,signalstats,metadata=print:key=lavfi.signalstats.YAVG -an -f null -` gives YAVG around 25 to 40. 16 is black.
- Sound: `volumedetect` shows a peak above −40 dB.
- Move the test mp4 to `~/Movies/Webinars/ensaios/`.

## After a macOS or OBS update

An update can break recording without any sign. After each one:

1. Check `sw_vers`, `uptime`, the jobs (`launchctl print gui/$(id -u)/local.webinar-attendee.fila`, `.acordado`, `.gravar`), `pmset -g` and the main display.
2. Run `teste-captura.sh` from a test plist with `RunAtLoad`. It opens the first meeting in `fila.tsv` up to "Join now" without joining, records 15 s with OBS and writes to `~/Library/Caches/webinar-attendee/teste-captura.txt` whether OBS started, the picture level (YAVG) and the system sound level.
3. If OBS never gets to `obs pronto`, look for crash reports in `~/Library/Logs/DiagnosticReports/OBS-*.ips` and search for that crash.
4. Known case (October 2026): on macOS 27.2, OBS 32.2.2 crashed on every launch on the Mac this was built on (the crash is inside Qt, setting the cursor). OBS 32.1.2 from the official GitHub releases works. It was installed with automatic updates off (`EnableAutoUpdates=false` in OBS's `global.ini` and `user.ini`, and `SUEnableAutomaticChecks` and `SUAutomaticallyUpdate` set to false in `com.obsproject.obs-studio`). Check whether a later OBS release has fixed it before choosing a version, and run this test after installing.
5. `teste-dialogo.sh` tests the Teams launcher dialog (see "Lessons learned"): it opens the launcher on purpose and confirms that `teams.py` reaches the pre-join screen in a fresh tab, with a single tab left at the end. Its OCR check only counts if the Chrome window is in the active Space.

## Study material

For every recorded webinar, produce what the user chose in the interview. Don't ask again each time.

**Getting the material:**

1. Read `transcricao-limpa-N.txt` in blocks. Drop the sentences whisper invents during silence (subtitle credits, "thanks for watching" and similar).
2. **Check whether whisper got stuck:** one identical sentence for minutes, covering real speech. `posproc.sh` already runs with `-mc 0`, which prevents most of it. If it happens: find where there is speech, cut that stretch with `ffmpeg -ss <start> -to <end> -vn -ac 1 -ar 16000`, run `whisper-cli -m <model> -l <language> -mc 0 -t 8 -osrt` on it, add the start offset to the times, merge into the clean transcript (keep the original as `transcricao-limpa-N.original.txt`) and remove duplicates.
3. Slides: instead of opening the images one by one, run `ocr` over `diapositivos-N/*.jpg` into one text file with the time of each slide (from `diapositivos-N.tempos.txt`), and drop the interface text (browser, Teams or Zoom chrome). Open only the images you need.
4. The transcript mangles brand names and jargon. Correct them by meaning, using the slides.

**5-minute summary.** What was said that matters, in the order it was said, readable in five minutes. Facts from the webinar only.

**Study document (15 to 20 minutes of reading).** A study document, not a recap:

1. header and contents
2. "What's missing": minutes not recorded (late entry), stretches of transcript that were redone, warnings about quality
3. quick summary (5 minutes)
4. sections by topic, in the webinar's order, with the minute of the trimmed video (`0:12:34`) beside each claim so the user can go and watch
5. "What this means for you": apply it to what the user said they do (interview question 8). Mark your own opinion and your own sums as yours. When a number is missing, say it is missing and who would have it. Never estimate it
6. "Worth rewatching?" with the key minutes
7. closing note: source, date, automatic transcript

Only facts said in the webinar. Odd numbers from the speaker stay as said, with a note. Two to four visuals or tables when they help. Save it in the webinar's folder.

**Listen version (30 minutes at most, so 4,500 words at about 150 words a minute).** Written from the study document, for the ear:

- Running prose. No tables, lists, code, emojis or arrows. Tables become sentences.
- No video minutes, except in the last chapter, rounded and in words ("from minute 36").
- Numbers written the way they are spoken, rounded: "plus 26 percent", "millimetres", "times".
- One chapter per section: Before we start (what's missing, who is speaking, what is your opinion) → The essentials in five minutes → the webinar's sections → What this means for you → Worth rewatching? → "End of the listen version."
- Write it in Markdown with `title`, `subtitle`, `author` and `lang` in the front matter and one `#` per chapter, then build the EPUB: `pandoc listen.md -o "Listen - <Topic> - <Speaker>.epub" --split-level=1`. No `--toc`, or the voice reads the contents page. Check the word count.
- Put the EPUB where the user's phone can reach it (interview question 9), with a copy in the webinar's folder. Any text-to-speech reader that opens EPUB works; this was built around ElevenReader.

## Cancel or clean up

- **One webinar:** `fila.sh feito NOME "INICIO"`. If it was the scheduled one and nothing is recording, run `fila.sh proximo`.
- **Everything:** `launchctl bootout gui/$(id -u)/local.webinar-attendee.fila`, then `agendar.sh retirar`, then `launchctl bootout` for `.acordado` and `.gravar`, and delete any follow-ups you scheduled.
- What stays installed: Zoom, Chrome for Testing, OBS's "Webinar" profile and scenes, and the scripts folder with the 1.6 GB model. Remove them only if the user asks.

## Lessons learned

From real recordings in October 2026: Apple Silicon (M1), macOS 27.2, OBS 32.1.2, Zoom 7.2, Chrome for Testing 156, with the Teams and Zoom interfaces in Portuguese.

**Capture and OBS**

- **Spaces:** application capture (ScreenCaptureKit) only sees windows in the active Space. With any app in full screen the video comes out black (YAVG 16). A launchd job can't switch Space.
- Application capture ignores windows on top of the captured app (notifications, other apps).
- A locked screen also records as black. That is why the display is kept on from INICIO − 12 h.
- An empty `display_uuid` breaks the capture; the scripts read it at recording time. Never ask OBS for `GetInputPropertiesListPropertyItems` on `display_uuid`: it crashed OBS 32.
- An OBS crash leaves `obs-studio/.sentinel/run_*` files and the next launch stops at a "safe mode" dialog. The scripts move those files away and use `kill -9`.
- Zoom's "preview before joining" screen doesn't go away by itself; one real webinar lost 28 minutes on it. The script now reads the screen by OCR and clicks through.

**Teams**

- The Teams launcher page triggers Chrome's "Open Microsoft Teams?" dialog. That dialog blocks clicks sent over the debugging port, and excluding the URL schemes in the profile isn't enough. So `teams.py` goes straight to the web version (`https://teams.microsoft.com/_#/l/meetup-join/…&anon=true`), clicks with `element.click()` in JavaScript, and fills the name with the native `value` setter plus `input` and `change` events.
- **That dialog belongs to the tab** where the launcher opened. Clicks and navigation don't remove it, and it stays on top of the recording to the end. When `teams.py` lands on the launcher it opens the web version in a fresh tab and closes the others.
- Personal `teams.live.com` links: click the `joinOnWeb` button in JavaScript.
- **Check-in links:** `teams.py` follows the redirects and stops at `teams.microsoft.com`. If the check-in fails it uses the direct link taken from `redirectUri`, already in the web version. That fallback only applies before the launcher or the pre-join screen has been reached; applied later, it pulled the browser out of a meeting that was opening.
- **"Join now" clicked before the meeting opens just hangs:** the button goes inactive and the page doesn't move on when the meeting opens. Two webinars were joined about 3 minutes late because of it. The fix (pre-join screen again after 60 s, retry every 30 s) was added on 30 October 2026: check the entry time in the log to confirm it holds.
- Organisers often record and transcribe these meetings themselves and Teams says so at the top, but they don't always share the recording afterwards.

**launchd and the queue**

- `launchctl bootout` of a job kills its whole process group. Never `bootout` or `bootstrap` the `gravar` job from inside itself. That is why `depois.sh` runs in a separate job with its own label and why `proximo` refuses to run during a recording.
- `posproc.sh` picks up every `Webinar DATE*.mp4`. With two webinars on the same day it would mix them, so `depois.sh lancar` isolates the videos first and hands post-processing a copy of the conf (`GCW_CONF`).
- **Privacy protection (TCC) and protected folders:** launchd jobs can't list `~/Desktop` or folders that were already there, but they can create a folder elsewhere and move it in. So `posproc.sh` does all its work in `~/Movies/Webinars` and moves the finished folder to `ARQUIVO` in one step; if a folder with that name is already there, it leaves it in the working area and logs it. No listing of `ARQUIVO` inside the scripts.
- launchd only fires calendar jobs when the Mac is awake. Without `acordado.sh` and the Battery setting, the Mac sleeps through the webinar.

**Transcription**

- whisper.cpp with Metal on an M1 runs at roughly 10 times real time: 89 minutes transcribed in 12, 44 minutes in 9.
- In silence it invents sentences. Ignore them in the study material.
- Without `-mc 0` it carries the previous text as context and can get stuck repeating an invented sentence over real speech (8 minutes lost in one webinar).

## Windows

Nothing here has been run on Windows. Say that to the user before starting.

The 12 shell scripts are macOS-only: they depend on launchd, `caffeinate`, `osascript`, ScreenCaptureKit and Apple's Vision OCR. What carries over is the design in this document and two files written with only Python's standard library: `obsctl.py` (OBS's websocket is the same on Windows) and most of `teams.py` (the debugging-port logic is the same; the paths, `open` and `pkill` calls are not).

On Windows, treat this document as the specification and rebuild each piece: Task Scheduler for launchd, a keep-awake setting or tool for `caffeinate`, OBS for Windows with window capture and desktop audio, whisper.cpp for Windows, and a different way to read the Zoom window. Build and rehearse one piece at a time, starting with a 75-second test recording, and expect it to take several sessions.

## Glossary

| In the scripts | Means |
|---|---|
| `fila`, `fila-feitos` | queue, done list |
| `proximo`, `feito`, `ver`, `vigiar`, `instalar` | next, done, show, watch, install |
| `agendar`, `retirar`, `estado` | schedule, unschedule, status |
| `acordado` | awake (the keep-awake job) |
| `gravar`, `gravação` | record, recording |
| `depois`, `posproc` | afterwards (the post-recording job), post-processing |
| `ensaiar`, `ensaio`, `teste` | rehearse, rehearsal, test |
| `abrir`, `fechar`, `entrar`, `mostrar`, `clicar`, `foto`, `directo` | open, close, join, show, click, screenshot, direct link |
| `previa`, `sala`, `reuniao`, `recusado`, `fim`, `outro` | pre-join screen, lobby, in the meeting, denied, ended, other |
| `espera`, `audio` (Zoom) | waiting room, audio prompt |
| `som presente`, `sem som` | sound detected, no sound |
| `fim detectado` | end detected |
| `fila esgotada` | queue empty |
| `a pasta ficou em` | the folder stayed in (not moved to the archive) |
| `transcricao-limpa`, `diapositivos`, `modelos` | clean transcript, slides, models |
| `Som do sistema` | "System sound", the OBS audio source |
| `NOME`, `INICIO`, `FIM`, `LINGUA`, `PLATAFORMA` | name, start, end, language, platform |

## Files

| File | Role |
|---|---|
| `settings.conf` | the user's settings: `TEAMS_NOME` (name shown when joining Teams) and `ARQUIVO` (optional final folder) |
| `profile.md` | the interview answers; read it at the start of every session |
| `webinar.conf` | the webinar being handled, written by `fila.sh` (see `webinar.example.conf`) |
| `comum.sh` | shared variables and functions; reads `settings.conf` and `${GCW_CONF:-webinar.conf}` |
| `fila.tsv`, `fila-feitos.txt`, `fila.sh` | queue, done list, and `proximo`, `feito`, `vigiar`, `ver`, `link`, `instalar` |
| `agendar.sh` | launchd jobs for `acordado` (INICIO − 36 h) and `gravar` (INICIO − 10 min); `retirar`, `estado` |
| `acordado.sh` | `caffeinate` until FIM + 15 min; display on from INICIO − 12 h |
| `gravar.sh` | Zoom flow; hands over to `gravar-teams.sh` when `PLATAFORMA="teams"` |
| `gravar-teams.sh` | Teams flow; `teste N URL` for a rehearsal |
| `teams.py` | `abrir`, `estado`, `entrar URL [ensaio]`, `mostrar`, `clicar`, `foto`, `fechar`, `directo URL` |
| `depois.sh` | `lancar`, and `correr CONF DIR LABEL` |
| `posproc.sh` | silence trim, whisper (`-mc 0`), clean transcript, slides; moves the folder to `ARQUIVO` at the end |
| `obsctl.py`, `shot.py`, `preparar-obs.sh` | OBS websocket client, screenshot of an OBS source, one-time OBS setup |
| `ocr.swift`, `janelas.js` | OCR helper (compile it), and a diagnostic that lists Zoom's windows |
| `ensaiar.sh` | rehearsal of every Teams link in the queue |
| `teste-captura.sh`, `teste-dialogo.sh` | 15-second capture test after updates; test of the Teams launcher dialog |
