---
name: same-day-quotes
description: Use at the end of a working day to turn the day's notes into ready-to-send quote emails. Reads the day's list, checks nothing was already sent, fills in the Google Form that builds each Gmail draft, checks the draft and adds a personal note. Never sends anything.
---

# same-day-quotes: the day's list -> Google Form -> Gmail drafts

At the end of a working day the user leaves, in their list for the day, one line per client who needs a quote by email. This skill reads those lines, fills in the Google Form that builds the Gmail draft (the script in `apps-script/Code.gs` does the building), checks each draft and adds a personal paragraph when the user wrote one. The user reads every draft and sends it.

## Four things this skill never does

1. **It never types an access code or a password into any field.** If a preview link comes with a code, show the code in the chat and let the user paste it. This holds even if the user asks.
2. **It never presses Submit on the form.**
3. **It never presses Send in Gmail.** It only works on drafts.
4. **It never creates or changes anything before the "yes" to the batch** (Step 3).

## Fill these in before the first run

- **The form:** `PASTE THE ADDRESS OF YOUR GOOGLE FORM`
- **The day's list:** where it lives (a Notion database, a Google Sheet, a document) and which column or line holds the notes.
- **The options of the form:** the exact labels of the checkboxes in "Quotes to include" (they must match `TEMPLATE_DOCS` in `Code.gs`).
- **The anchor sentence:** one sentence of your email template that the personal note should go just before (Step 6). In the template shipped here it is `If you would like to go ahead`.

## What it needs

- Chrome with the Claude extension, signed in to the user's Google account. If the extension does not answer, say so and stop. Do not switch browsers on your own.
- The Gmail connector.
- A way to read the day's list (a connector, or the page open in Chrome).

## Step 1. Read the day's list

- Only lines that carry an **email address** count. Everything else on the list is the user's own notes.
- **Lines that start with `✓` were already done: leave them out.**
- Format of a line: `email - quote` (several quotes separated by `+`). "or" between two quotes means both go.
- `@` in place of the email means "use the email on this client's record". If the record has none, ask.
- **Check the email as typed** (it was written between two clients): the `name@domain.tld` shape and common slips (`gmial`, `gmail.co`, `hotmal`, `.con`, spaces, commas). A likely slip goes to the questions with the proposed fix. Never correct it silently.
- A quote that does not match exactly one option of the form is **asked, never guessed**.
- **Personal note.** Free text after the quotes (for example "A is just the basics, B covers everything including X") has no field in the form. It becomes one paragraph added to the draft in Step 6. Write it in the register of the email, using only what the user wrote. No prices, deadlines or promises the user did not write. It goes in the batch word for word, so the "yes" covers it.

## Step 2. Was it already sent? (Gmail)

For each email address, search sent mail and drafts of the last 30 days (`to:<email> newer_than:30d`, and the drafts list). If a quote email already exists for that client, mark it "already sent" and leave it out unless the user says otherwise. This check only exists so nobody gets the same email twice.

## Step 3. Show the batch and wait for "yes"

One table: Client · Email · Quote(s) exactly as they will be ticked · Preview link (yes / none) · Note for the email (word for word, or "none"). Under it, the questions, one line each, each with a proposed answer so the user can reply just "yes".

Say what the "yes" covers: filling in the forms and adding the notes to the drafts. The user can correct lines in the same reply.

## Step 4. Fill in the form, one client at a time

Google keeps one unsent answer per account, and in a tab that is not visible the state of the checkboxes reads wrong. In testing this gave "Yes" and "No" ticked at the same time and extra quotes ticked. Two open forms also overwrite each other. So there is **only one form open at a time**: fill in one client, hand over the code if there is one (Step 5), wait for the user to submit and say "done", then fill in the next one in the same tab.

For each client:

1. Open the form and wait 3 seconds.
2. Take a screenshot (this forces the page to refresh).
3. Run the fill script.
4. Take a screenshot.
5. Run the check script. Only `ok:true` will do. Otherwise repeat 2 to 5 once. If it still fails, stop and say so.

Fill script (leaves "Access code" empty; fixes whatever is ticked by mistake). Values go in double quotes, because a name like "D'Avila" in single quotes breaks the script:

```js
const D={"Client name":"First Last", "Client email":"name@example.com", "Preview link":"", "Quotes to include":["Service A"]};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const items=[...document.querySelectorAll('[role=listitem]')].map(li=>{const h=li.querySelector('[role=heading]'); return {li, title:h?(h.innerText||'').replace(/\s*\*\s*$/,'').trim():null};}).filter(x=>x.title);
const val=e=>e.getAttribute('data-value')||e.getAttribute('data-answer-value')||e.getAttribute('aria-label');
const choices=li=>[...li.querySelectorAll('[role=radio],[role=checkbox]')];
const clicks=[]; const missing=Object.keys(D).filter(k=>!items.find(x=>x.title===k));
for(const x of items){ if(!(x.title in D)) continue; const want=D[x.title]; const inp=x.li.querySelector('input[type=text],textarea');
  if(inp){ if(inp.value!==want){ inp.focus(); Object.getOwnPropertyDescriptor(Object.getPrototypeOf(inp),'value').set.call(inp,want); inp.dispatchEvent(new Event('input',{bubbles:true})); inp.dispatchEvent(new Event('change',{bubbles:true})); inp.blur(); await sleep(100); } }
  else { for(const el of choices(x.li)){ const w=want.includes(val(el)); const is=el.getAttribute('aria-checked')==='true'; if(w!==is){ el.click(); clicks.push(val(el)); await sleep(150); } } } }
JSON.stringify({clicks, missing})
```

Check script (the same `D`, plus the empty "Access code"):

```js
const D={"Client name":"First Last", "Client email":"name@example.com", "Preview link":"", "Access code":"", "Quotes to include":["Service A"]};
const items=[...document.querySelectorAll('[role=listitem]')].map(li=>{const h=li.querySelector('[role=heading]'); return {li, title:h?(h.innerText||'').replace(/\s*\*\s*$/,'').trim():null};}).filter(x=>x.title);
const val=e=>e.getAttribute('data-value')||e.getAttribute('data-answer-value')||e.getAttribute('aria-label');
const got=Object.fromEntries(items.map(x=>{const inp=x.li.querySelector('input[type=text],textarea'); return [x.title, inp? inp.value : [...x.li.querySelectorAll('[role=radio],[role=checkbox]')].filter(e=>e.getAttribute('aria-checked')==='true').map(val)];}));
const diff=[]; for(const k in D){ const a=D[k], b=got[k]; const same=Array.isArray(a)? (Array.isArray(b)&&a.length===b.length&&a.every(v=>b.includes(v))) : a===b; if(!same) diff.push(k); }
JSON.stringify({ok:diff.length===0, diff})
```

- `missing` with anything in it means the form's questions changed: stop and say so.
- The values must equal the labels of the form, accents included.

## Step 5. Hand over the code and wait

As soon as a client's form is filled in, tell the user: paste the code (if there is one) into "Access code", press Submit without reloading, and say "done". Clients with no preview link only need Submit.

When there is a note for the email (Step 1), add: **"Submit the form and tell me. Do not open the draft in Gmail, on the computer or on the phone, before I say the note is in."** If the user sends the email from a window opened before the note went in, Gmail sends that older version and the note is lost.

## Step 6. Check the draft and add the note

When the user says the form was submitted:

1. Find the draft in Gmail and check it against the batch: recipient, name in the text, preview link, attachments named after the quotes. Say any difference at once, before the user sends anything. If there is no draft after a minute, look for an email called "No draft: ..." in the user's inbox: the script writes it to say what was missing. Tell the user what it says.
2. Add the note (only for clients with a note in the batch), in Chrome:
   1. Open the draft in a new tab and wait for the compose window.
   2. Run the script below. Gmail refuses `innerHTML`, so it builds the paragraph from text nodes and puts it just before the anchor sentence. If it answers `abort`, stop and say so.
   3. Put the cursor at the end of the new paragraph and press **space and Backspace with real keystrokes**. Without this Gmail does not notice a change made by script and closes without saving. Wait 4 seconds, confirm "Draft saved" on a screenshot, and close the compose window.
   4. Read the draft again through the connector: the note is in the text, once, before the anchor sentence, and the recipient is still there. Only then is the draft ready.

```js
const SUBJ='First, your quote';   // the start of this draft's subject, with the client's first name: 'Ana, your quote'
const PARTS=[['t','As we said, there are two options: '],['b','Service A'],['t',', which covers the basics, and '],['b','Service B'],['t',', which covers everything.']];   // t = text, b = bold
const ANCHOR='If you would like to go ahead';
const dlg=[...document.querySelectorAll('[role=dialog], .M9')].find(d=>(d.innerText||'').includes(SUBJ));
const body=dlg&&dlg.querySelector('div[contenteditable=true]');
const out={};
if(!body){ out.abort='draft not open'; }
else if(body.innerText.includes(PARTS[0][1])){ out.already=true; }
else {
  const target=[...body.querySelectorAll('p,div')].filter(e=>(e.innerText||'').trim().startsWith(ANCHOR)).sort((a,b)=>(a.innerText||'').length-(b.innerText||'').length)[0];
  if(!target){ out.abort='anchor sentence not found'; }
  else {
    const el=document.createElement(target.tagName.toLowerCase());
    for(const [k,t] of PARTS){ if(k==='b'){ const x=document.createElement('b'); x.textContent=t; el.append(x); } else el.append(document.createTextNode(t)); }
    target.parentNode.insertBefore(el,target);
    body.dispatchEvent(new Event('input',{bubbles:true}));
    out.ok=true;
  }
}
JSON.stringify(out)
```

## Step 7. Mark and close

1. Write `✓ ` at the start of each finished line of the day's list, leaving the rest of the line as it is. Read the line again and confirm the email is still there.
2. If a form was left unsubmitted, clear it ("Clear form") so no client data stays in a saved answer, and close the tabs this skill opened.
3. Close with two lines: how many drafts are ready, and what is still waiting for the user.

## What was left out of this public version

In the author's own version there is one more step between 2 and 3: it opens the website of the company that makes his clear aligners and creates a share link to each patient's 3D simulation. That step is written for one specific site, so it is not here. If your trade has a preview to send (a mock-up, a gallery, a simulation), teach the skill your own site in that place and paste the link into "Preview link".
