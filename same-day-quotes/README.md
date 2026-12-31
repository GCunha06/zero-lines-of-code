# Same-day quotes

The files behind the article "Your price quotes aren’t unique. A dozen PDFs cover almost all of mine." from [Zero Lines of Code](https://zerolinesofcode.substack.com).

I'm an orthodontist and I can't code. Claude wrote all of this. With it, the price can be on paper before a patient leaves my room, and a personal email with the same quote is in my Gmail drafts the same day.

## The quick way: paste this into your AI

ChatGPT, Claude or Grok. A free ChatGPT or Claude account is enough.

```
Read everything in this folder: https://github.com/GCunha06/zero-lines-of-code/tree/main/same-day-quotes
If that link won't open, start with this page: https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/same-day-quotes/README.md
If neither opens, say so. Don't guess what's inside.

I want the same thing for my own quotes. I'm not a programmer. Use the files that are there instead of writing new ones.

1. Ask me which quotes I give most often, and how I send them today.
2. Then set it up with me in my Google account, one step at a time, and wait for me after each one. If you can use my browser, do the steps yourself and ask me before any permission. If you can't, tell me exactly where to click and what to paste.
3. Test it with a made-up client and my own email address.

Nothing is ever sent to a client without me pressing Send.
```

<details>
<summary>For the AI: the same files as plain text</summary>

- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/same-day-quotes/apps-script/Code.gs
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/same-day-quotes/apps-script/Paper.gs
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/same-day-quotes/apps-script/PaperPage.html
- https://raw.githubusercontent.com/GCunha06/zero-lines-of-code/main/same-day-quotes/skill/SKILL.md

</details>

## Start here, before any file

Write down every quote you gave in the last month. Then count how many **different** ones there are.

Mine were about a dozen. If yours are too, make each one once as a one-page Google Doc, and write `{{CLIENT_NAME}}` and `{{DATE}}` where the name and the date go. That list and those pages are the real work. Everything below only moves them around faster.

If you stop here and print the right page by hand before the person leaves, you already have most of the benefit.

## What is in this folder

| File | What it does |
| --- | --- |
| `apps-script/Code.gs` | One Google Form answer in, one Gmail draft out, with the chosen quotes attached as PDFs. It never sends anything to a client. |
| `apps-script/Paper.gs` and `apps-script/PaperPage.html` | A private page with big buttons: type the name, tap the quotes, print. |
| `skill/SKILL.md` | Instructions for Claude: read my list for the day, fill in the form, check each draft, add a personal note. |

The first two work on their own, with nothing but a Google account. The skill is optional.

The skill was written for Claude. I showed this folder to ChatGPT, on a free account, and to Grok, and asked: "Can you turn this into something you can do too?" Both said yes, doing some steps their own way, and both left the quote in my Gmail drafts.

This is the email half, from a test with a made-up client:

| You fill in this form | This is waiting in your Gmail drafts |
| --- | --- |
| <img src="images/google-form.png" alt="A Google Form called Quotes. Client name: Ana Example. Client email: ana@example.com. Two quotes are ticked: Aligners 20, one arch, and Retainers." width="320"> | <img src="images/gmail-draft.png" alt="A Gmail draft to ana@example.com with the subject Ana, your quote. It has a short personal text and two PDFs attached: Aligners 20, one arch, and Retainers." width="320"> |

And this is the print page, with example quotes:

![The print page with big buttons](images/buttons-page.png)

Here it is in real time, in one take: [two quotes in 40 seconds](images/print-in-real-time.mp4). I added the clock and blurred my browser tabs.

How the two halves fit together:

<img src="images/steps.png" alt="What I do and what Claude does, step by step: in the room, under a minute; after the visit, 30 to 60 seconds of my time" width="480">

Without the skill, you fill in the form yourself and the script still makes the draft.

## What you need

- A Google account (Forms, Sheets, Docs, Drive and Gmail).
- A printer where you see your clients, for the paper part.
- For the skill only: Claude with its Chrome extension and the Gmail connector, or another assistant that can use a browser and reach your Gmail.

It is the same on Windows and on Mac. Everything happens in Chrome and inside your Google account. Nothing is installed on the computer.

## Set it up

You do not need to understand the code. If a step is unclear, paste this README and the file into Claude or ChatGPT and ask it to walk you through it.

### The email half

1. Create a Google Form with these questions, spelled exactly like this:
   - `Client name` and `Client email`: short answer, required.
   - `Quotes to include`: checkboxes, one option per quote, plus `None`.
   - `Preview link` and `Access code`: short answer, not required. Leave both out if you have nothing to preview.

   Press **Publish**, and then **Manage** in the window that opens. Under *General access*, change **Responder view** from *Anyone with the link* to **Restricted** (the option may be called *Remove link*). Press **Done**, then **Publish**. You can still answer the form, and nobody else can. That matters: anyone who can answer it can put drafts in your Gmail.
2. In the form, open **Responses** and link it to a new Google Sheet.
3. In that Sheet, open **Extensions > Apps Script**. There is one file there, called `Code.gs` or the same word in your language. Replace everything in it with the `Code.gs` from the `apps-script/` folder.
4. In `Code.gs`, fill in `BUSINESS` and `TEMPLATE_DOCS`. `TEMPLATE_DOCS` has one line per quote. On the left, the option, spelled exactly like in the form. On the right, the ID of its Google Doc: the long code in the address of the Doc, between `/d/` and `/edit`. Keep the quotation marks and the commas.

   ```js
   var TEMPLATE_DOCS = {
     "Logo, one version": "1AbCdEf...",
     "Logo, three versions": "1GhIjKl..."
   };
   ```
5. Rewrite the email text inside `processNewResponse` in your own words. Keep the sentence that starts with "If you would like to go ahead" if you plan to use the skill. Save.
6. At the top, next to **Run**, choose the function `createTrigger`. Press **Run** and accept the permissions.
   - Google warns you that it hasn't verified this app. That is expected: the app is the script you have just pasted, and only you use it. Press **Advanced**, then **Go to ... (unsafe)**.
   - The permissions cover all of your Gmail and Drive. The script only makes drafts, emails you when something is missing, and bins its own temporary copies. Before you accept, you can paste the file into Claude or ChatGPT and ask what it does.
   - If Google says *This app is blocked* and shows no **Advanced**, that account cannot run it. It happens with some company accounts and a few personal ones. Use another Google account.
7. Submit the form with a made-up client and **your own email address**. Within a minute there should be a draft in your Gmail with the PDFs attached. Open them and check the name and the date. If something is missing there is no draft, and you get an email that says what to fix.

### The print page

8. In Apps Script, press **+** next to *Files*, choose **Script** and call it `Paper`. Press **+** again, choose **HTML** and call it `PaperPage`. Google adds the `.gs` and the `.html` by itself. Paste in the two files with those names.
9. In `Paper.gs`, change `PAPER_KEY` to a long random string and put your most common quotes in `PAPER_MAIN`. Save.
10. Press **Deploy > New deployment**. Press the gear next to *Select type* and choose **Web app**. Execute as: **Me**. Who has access: **Only myself**.
11. Google gives you an address that ends in `/exec`. Add `?k=` and your key, and save it as a bookmark:

    `https://script.google.com/macros/s/.../exec?k=your-long-random-string`

    It opens on any computer, phone or tablet where you are signed in to that same Google account. Add `&preview=1` to see the pages on screen before printing.

## Later

- **A price changed?** Edit the Google Doc. Nothing else.
- **You changed the code?** Save it. For the print page, also open **Deploy > Manage deployments**, press **Edit**, choose a new version and press **Deploy**. The address stays the same.
- **Files called `TEMP_` in the bin of your Drive?** Those are the copies the script fills in and throws away.

## What this does not do

- It does not send anything to your clients. It prepares drafts, and you send them. The only emails it sends are to you, when it could not make a draft.
- It does not write your prices or your quotes. Those live in your Google Docs.
- It does not create the preview link. In my case that is a 3D simulation on the site of the company that makes the aligners, and that step is specific to that site, so I left it out.

## What I took out of my own version

My clinics, my prices and my email texts. The line about payment plans. The part that swaps one clinic's address for another. A few internal notifications. The follow-up emails, which will get their own article.

## How far this version was tested

The script I use every week is in Portuguese and has all of the above inside it. This is that script, trimmed and translated by Claude.

On 28 December 2026 this version ran inside a real Google account, with made-up clients:

- **The email.** One answer to the form, with two quotes ticked, became one Gmail draft in about ten seconds. Both PDFs were right, one in A4 and one in US Letter, with the client's name and the date filled in. One of the quotes had a comma in its name, which the first version of this script got wrong.
- **The mistakes.** A quote without a Google Doc, and a Doc with the wrong ID, made no draft. Each time an email said what to fix.
- **The print page.** It put the pages on screen in five to seven seconds. On 29 December 2026 it also went to paper, on a home laser printer: two quotes, 40 seconds from the first key to both pages in hand.

Step 7 above is still your own test: do it with a made-up client and your own address before you use it with anyone.

## Licence

MIT, like the rest of this repository. Take it, change it, use it.
