# Same-day quotes

The files behind the article "I got so fast at sending quotes that I now delay them on purpose" from [Zero Lines of Code](https://zerolinesofcode.substack.com).

I'm an orthodontist and I can't code. Claude wrote all of this. With it, the price can be on paper before a patient leaves my room, and a personal email with the same quote is in my Gmail drafts the same day.

## Start here, before any file

Write down every quote you gave in the last month. Then count how many **different** ones there are.

Mine were about a dozen. If yours are too, make each one once as a one-page Google Doc, and write `{{CLIENT_NAME}}` and `{{DATE}}` where the name and the date go. That list and those pages are the real work. Everything below only moves them around faster.

If you stop here and print the right page by hand before the person leaves, you already have most of the benefit.

## What is in this folder

| File | What it does |
| --- | --- |
| `apps-script/Code.gs` | One Google Form answer in, one Gmail draft out, with the chosen quotes attached as PDFs. It never sends anything. |
| `apps-script/Paper.gs` and `apps-script/PaperPage.html` | A private page with big buttons: type the name, tap the quotes, print. |
| `skill/SKILL.md` | Instructions for Claude: read my list for the day, fill in the form, check each draft, add a personal note. |

The first two work on their own, with nothing but a Google account. The skill is optional and needs Claude working in your browser.

The print page, with example quotes:

![The print page with big buttons](images/buttons-page.png)

How the two halves fit together:

<img src="images/steps.png" alt="What I do and what Claude does, step by step: in the room, under a minute; after the visit, 30 to 60 seconds of my time" width="480">

## What you need

- A Google account (Forms, Sheets, Docs, Drive and Gmail).
- A printer where you see your clients, for the paper part.
- For the skill only: Claude with its Chrome extension and the Gmail connector.

It is the same on Windows and on Mac. Everything happens in Chrome and inside your Google account. Nothing is installed on the computer.

## Set it up

You do not need to understand the code. If a step is unclear, paste this README and the file into Claude or ChatGPT and ask it to walk you through it.

1. Create a Google Form with these questions, spelled exactly like this: `Client name`, `Client email`, `Preview link` (not required), `Access code` (not required), and `Quotes to include` as checkboxes, one per quote, plus `None`.
2. In the form, open **Responses** and link it to a new Google Sheet.
3. In that Sheet, open **Extensions > Apps Script**. Create three files and paste in the three files from `apps-script/`: `Code.gs`, `Paper.gs`, and an HTML file named `PaperPage`.
4. In `Code.gs`, fill in `BUSINESS` and `TEMPLATE_DOCS`. Each key of `TEMPLATE_DOCS` must be spelled exactly like the checkbox in the form. Check that `RESPONSES_SHEET` is the name of the tab with the answers. Google names that tab in the language of your account: in my Portuguese account it was "Respostas do Formulário 1", not "Form Responses 1".
5. Rewrite the email text inside `processNewResponse` in your own words. Keep the sentence that starts with "If you would like to go ahead" if you plan to use the skill.
6. Choose the function `createTrigger`, press **Run** and accept the permissions Google asks for.
7. Submit the form with a made-up client and **your own email address**. Within a minute there should be a draft in your Gmail with the PDFs attached.

For the print page:

8. In `Paper.gs`, change `PAPER_KEY` to a long random string and put your most common quotes in `PAPER_MAIN`.
9. Press **Deploy > New deployment > Web app**. Execute as: **Me**. Who has access: **Only myself**.
10. Open the address Google gives you with `?k=` and your key at the end. Save it as a bookmark. Add `&preview=1` to see the pages on screen before printing.

## What this does not do

- It does not send emails. It prepares drafts, and you send them.
- It does not write your prices or your quotes. Those live in your Google Docs.
- It does not create the preview link. In my case that is a 3D simulation on the site of the company that makes the aligners, and that step is specific to that site, so I left it out.

## What I took out of my own version

My clinics, my prices and my email texts. The line about payment plans. The part that swaps one clinic's address for another. A few internal notifications. The follow-up emails, which will get their own article.

## How far this version was tested

The script I use every week is in Portuguese and has all of the above inside it. This is that script, trimmed and translated by Claude.

`Code.gs` was run inside a real Google account on 18 December 2026, exactly as it is in this folder, with only the template IDs and the name of the answers tab filled in. One answer to a test form, with two quotes ticked, produced one Gmail draft in about ten seconds. Both PDFs were attached, with the client's name and the date filled in. The test form was created by a small helper script, with the five questions spelled as in step 1.

The print page (`Paper.gs` and `PaperPage.html`) has only passed a dry run on a computer, with pretend versions of Google's services. It has **not** yet been run inside a real Google account in this trimmed form. The page I print from is the Portuguese original.

Step 7 above is still your own test: do it with a made-up client and your own address before you use it with anyone.

## Licence

MIT, like the rest of this repository. Take it, change it, use it.
