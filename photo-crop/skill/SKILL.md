---
name: photo-crop
description: Use when the user has a batch of raw photos to crop, straighten, flip and file the way they already do it by hand. Learns from their own finished examples, always works on copies, never touches the colour, and shows one sheet to check before anything is filed.
---

# photo-crop: raw photos -> cropped copies -> one sheet to check -> filed

The user has a batch of photos that always get the same treatment. This skill runs `crop_photos.py`, looks at the result, fixes what is off and files the copies once the user says yes.

## Five things this skill never does

1. **It never changes, moves or deletes an original.** Everything happens on copies.
2. **It never writes over a file that exists.** If the destination already has files, stop and ask.
3. **It never touches colour, brightness or sharpness.** It crops, turns, straightens and flips. Nothing else.
4. **It never guesses who or what a photo belongs to.** The user says it. Do not try to recognise a person from a face.
5. **It never files anything before the user has seen the sheet and said yes.**

## Fill these in before the first run

- **Where the raw photos arrive:** `YOUR FOLDER` (for example Downloads)
- **Where the finished ones go:** `YOUR FOLDER`, and how a folder is named (for example `Client name / 1. Start`)
- **How files are named:** for example `01.jpg`, `02.jpg`, always in the same order
- **The kinds of photo in one batch, in order:** for example "front, left side, right side, detail"

## First run: learn from the user's own examples

Do not ask the user to explain the rules. Ask for **at least five finished examples of each kind of photo**, together with the originals they came from.

1. Run `learn` with each pair: `python3 crop_photos.py learn --settings my-settings.json ORIGINAL=FINISHED:VIEW ...`. It finds each finished photo inside its original and prints how it was turned, whether it was flipped, and where the crop sits.
2. Look at the examples as well, next to those numbers. Write down in plain words what stays the same in all of them: what sits in the centre, how much room is left on each side, what is always cut away, which line is always level. Show that list to the user and ask what is wrong with it.
3. Save the agreed list at the end of this file, under "My rules".
4. Test on a sixth photo the user has already cropped by hand, and compare the two.

The views are `any`, plus six for photos of teeth: `front`, `open`, `right`, `left`, `upper`, `lower`. For anything that is not teeth, use `any`. With `any`, the program repeats one usual crop. If `learn` says that the crops move around, one box is not enough: choose a box for each photo (Step 3).

## Step 1. See which photo is which

Make one page of small copies and look at that page, not at the full-size photos:

`python3 crop_photos.py contact --out contact.jpg PHOTOS`

Match each photo to a kind. If two batches are mixed, separate them by file number and time, and show the user the split. If a photo is unclear, ask.

## Step 2. Copy the originals somewhere safe

Before any crop, copy every original, untouched and with its own name, to an `Originals` folder next to the destination. Check that the number of files and their sizes match. If a crop turns out badly in six months, it can be redone from there.

## Step 3. Crop

`python3 crop_photos.py crop --settings my-settings.json --out TEMPORARY_FOLDER --sheet sheet.jpg PHOTO:VIEW=NEWNAME ...`

- The program refuses to write over files, so use a new temporary folder and a new sheet name for each try.
- When a photo is tilted and there is no reliable automatic angle, run `grid` with three angles (`--angles=-2,0,2`), pick the level one, narrow it down, and pass it with `--angle`.
- When the crop is off, read the corners on a `grid` picture and pass `--box`.
- A photo turned by a few degrees has to be saved again, at quality 100. A photo that is only cropped, flipped or turned by 90 degrees is cut without loss when `jpegtran` is installed. The program says which one happened.

## Step 4. Look at the sheet

Each row shows the original with the crop in green, next to the result under a grid. Go row by row, against "My rules":

- Is the line that should be level parallel to the grid?
- Is the thing that should be in the centre on the red line?
- Is anything cut off that should be there? Is anything in the picture that should not be?
- Is every photo under the right name?

Red text is a warning from the program. Fix what is wrong and make a new sheet. Do not show the user a sheet with a mistake you have already seen.

## Step 5. Ask, then file

Show the sheet and a short table: original name, new name, kind of photo, anything unusual. Say exactly which folder the photos will go to. Wait for the yes.

Then check once more that the destination is empty, copy the files, and confirm that the number is right and that each one opens. Leave the originals where they are and tell the user which folder they can clear.

## When the user corrects something

This is the part that makes it better. When the user says a photo is wrong, or crops one by hand:

1. If they cropped it by hand, run `learn` on that pair into a new settings file, only to measure the difference in angle and position.
2. Say in one sentence what was different.
3. Turn it into a rule and add it below with the date. A rule says what to do and how to check it. "Be more careful" is not a rule.

## My rules

(Empty on purpose. Yours go here.)

---

## If the photos are of teeth

The six tooth views look for the teeth in the photo and choose the angle and the crop on their own. They are a starting point, not an answer.

- `upper` and `lower` are for photos taken in a mirror. The program flips them top to bottom, so the front teeth end up at the top in `upper` and at the bottom in `lower`. Use `--no-flip` for a photo taken without a mirror.
- These two fail the most. Always check the angle with `grid`: the midline must be vertical and in the centre, and the whole arch has to be in the picture. Expect to pass `--box` by hand.
- With braces, the automatic angle is unreliable. Use `grid`.
- In side views, level the camera, not the bite. If the grid asks for more than about 4 degrees, check whether the whole photo is tilted (lips, nose). If it is not, use 0.
- Do not force the usual proportions if that cuts off teeth.
- These are health records. Keep them on the computer and in the folders where they already belong, and never put a patient's name in a file you share.
