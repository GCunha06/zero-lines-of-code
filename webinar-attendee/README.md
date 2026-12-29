# Webinar attendee

My Mac joins the Zoom and Teams webinars I register for, records them and transcribes them on the machine. Then Claude turns each one into a 5-minute summary, a study document, and a version I can listen to in the car.

I'm an orthodontist, not a developer. Claude wrote every script in this folder. The story, the numbers and what broke are in the post: [My Mac attended 19 webinars for me. I wasn't at any of them.](https://zerolinesofcode.substack.com/p/my-mac-attended-19-webinars-for-me)

## The quick way: paste this into your AI

It doesn't have to be Claude. ChatGPT and Grok can work on your computer too. With ChatGPT's desktop app you can start on a free account, with limits. Claude and Grok need a paid plan for this. I've only run it with Claude. That's why step 1 asks your AI if it can.

```
Read everything in this folder: https://github.com/GCunha06/zero-lines-of-code/tree/main/webinar-attendee
If that link won't open, start with this page: https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/README.md
If neither opens, say so. Don't guess what's inside.

I want my computer to attend webinars for me too. I'm not a programmer. Use the files that are there instead of writing new ones.

1. Tell me first whether you can work on this computer. If you can't, tell me what I need.
2. Ask me the first-run questions in SKILL.md.
3. Then set it up with me, one step at a time. Ask me before you install anything or accept any permission.
4. Do the 75-second test recording with me before we trust it with a real webinar.
```

<details>
<summary>For the AI: the same files as plain text</summary>

- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/SKILL.md
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/acordado.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/agendar.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/comum.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/depois.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/ensaiar.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/fila.example.tsv
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/fila.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/gravar-teams.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/gravar.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/janelas.js
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/obsctl.py
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/ocr.swift
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/posproc.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/preparar-obs.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/settings.example.conf
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/shot.py
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/teams.py
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/teste-captura.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/teste-dialogo.sh
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/webinar-attendee/scripts/webinar.example.conf

</details>

Only have a free chat in your browser? Use the second half today: paste a transcript and ask for the 5-minute version.

## What's in the folder

- `SKILL.md`: the instructions for the AI assistant. On the first run it asks you ten short questions (Mac or Windows, Zoom or Teams, which summaries you want, which webinars go first) and sets everything up from your answers.
- `scripts/`: 15 scripts (shell and Python, standard library only), two small helpers, and three example files.

## What you need

- A Mac that is on, plugged in, logged in and unlocked at webinar time. Lid closed is fine with an external display.
- An AI assistant that can run commands on that Mac. I use Claude.
- Free programs, installed during setup and only with your yes: OBS, Zoom, Chrome for Testing, whisper.cpp, ffmpeg.
- Disk space: 1.6 GB for the speech model, and about 3.6 GB of video for a 90-minute webinar.

## How to use it

1. Give this folder to your assistant. In Claude, add it as a skill. With another assistant, paste `SKILL.md` into the conversation and give it access to `scripts/`.
2. Say: "Set up the webinar attendee."
3. Answer its questions.
4. Do the 75-second test recording it proposes before trusting it with a real webinar.

After that, the normal request is one line: "Put this webinar in the queue", with the confirmation email.

## Honest status

- Built and used on one Mac: Apple Silicon (M1), macOS 27.2, OBS 32.1.2, Zoom 7.2, Chrome for Testing 156, October 2026.
- **This copy was cleaned for publishing.** My name, my folders and my webinar links were removed. The install folder and the background jobs were renamed. Two settings (the name shown in Teams and the archive folder) moved to a settings file. The cleaned copy passed syntax checks, and those two changes were tested on their own, but the cleaned copy has not recorded a webinar. Expect your assistant to fix small things during the test recording.
- **Not tested on Windows.** The shell scripts only run on macOS. `SKILL.md` says what carries over and what has to be rebuilt.
- The queue this was built for was all Teams webinars. The Zoom path has had fewer real runs.
- Teams and Zoom screens are recognised in Portuguese and English. Only the Portuguese interface has been through real webinars.
- Script comments, log messages and file names are in Portuguese. Leave them: the scripts read each other's output. `SKILL.md` has a glossary.
- A macOS or OBS update can break recording without any sign. Run the capture test after every update.

## Keep it to yourself

The recording is a study copy. Record only webinars you are registered for, don't share the recordings, and check the organiser's terms.
