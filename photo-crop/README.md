# Photo crop

The files behind the article "Claude helped prove the Riemann hypothesis. I use it to crop photos." from [Zero Lines of Code](https://zerolinesofcode.substack.com).

I'm an orthodontist and I can't code. Claude wrote all of this. It crops, straightens and flips a batch of photos the way I used to do it by hand, and shows me one sheet to check.

## The quick way: paste this into your AI

It doesn't have to be Claude. ChatGPT and Grok can work on your computer too. With ChatGPT's desktop app you can start on a free account, with limits. Claude and Grok need a paid plan for this. I've only run it with Claude. That's why step 1 asks your AI if it can.

```
Read everything in this folder: https://github.com/GCunha06/zero-lines-of-code/tree/main/photo-crop
If you can't open it, say so. Don't guess what's inside.

I want the same thing for my own photos. I'm not a programmer. Use the files that are there instead of writing new ones.

1. Tell me first whether you can work on this computer. If you can't, tell me what I need.
2. Ask me for five photos I've already cropped by hand, and the five originals. Work only on copies.
3. Tell me in plain words what rules you learned from them, and let me correct you.
4. Then crop a sixth photo I've already done by hand, so I can compare.
```

## Start here, before any file

Find **five photos you have already cropped by hand, and the five originals they came from**. Same kind of photo, all finished the way you like them.

Those five pairs are the real work. I never managed to explain my rules in words. I showed finished examples, and Claude worked the rules out from them.

If you do several kinds of photo (front, side, detail), find five pairs of each.

## What is in this folder

| File | What it does |
| --- | --- |
| `crop_photos.py` | The program. Makes cropped copies and a sheet to check them. It never changes an original. |
| `skill/SKILL.md` | Instructions for Claude: learn from the examples, crop, look at the sheet, fix, ask, file. |

There are no photos in this folder, mine or anyone else's.

## What you need

- **Claude on your computer**, able to open a folder and run a program: Claude Code or the Claude desktop app. The chat in your browser is not enough.
- Python 3 with three free libraries: `opencv-python`, `numpy` and `pillow`. Claude can install them for you. Photos in the iPhone's `.heic` format also need `pillow-heif`.
- Optional: `jpegtran`, a small free tool that is part of libjpeg-turbo. With it, a photo that only needs cropping is cut without losing any quality. Without it, the photo is saved again at quality 100.

## Set it up

1. Put this folder on your computer, and your five pairs in a folder next to it.
2. Open the folder in Claude and paste this:

```
Read README.md and skill/SKILL.md in this folder. I'm not a programmer.
Check that crop_photos.py runs on this computer and install what is missing, asking me first.
Then do the "First run" with my examples. They are in the folder: [NAME OF YOUR FOLDER]
Work only on copies. Tell me in plain words what rules you learned, and let me correct them.
```

3. Give it a sixth photo that you have already cropped by hand, and compare.
4. When it gets one wrong, say what is wrong and ask Claude to add the rule to `SKILL.md`. That is where most of the improvement comes from.

**On Windows:** I have not tested this version there. Ask Claude: "Check whether this runs on Windows, and fix what does not, without changing what it does to the photos."

## What this does not do

- It does not know your rules. The settings inside are round starting values, not the ones I use.
- It does not find the subject of any photo. For most photos it repeats your usual crop. If your subject moves around the frame, Claude has to look at each photo and choose the crop, which the instructions tell it to do. Only the six views for photos of teeth look for something in the picture.
- It does not correct colour, brightness or sharpness. That is on purpose.
- It is not right every time. I still look at the sheet, and I still correct a photo now and then. The hardest ones are the photos taken in a mirror.

## What I took out of my own version

My clinics, my patients and my folders. The part that files the photos in the patient's record. The part that crops faces. The names of the platforms I send photos to. The settings measured on my own photos: they would not fit yours.

## How far this version was tested

The program I use is in Portuguese and has all of the above inside it. This is that program, trimmed and translated by Claude, with one new part: the `learn` command, which measures your examples. In my version Claude did that measuring by hand.

On 22 December 2026 this version was run on Linux, not on a Mac, on four free sample pictures and four drawings of teeth:

- `learn` found the crop, the angle and the flip of all four examples.
- The photos that only needed cropping came out identical to the original, pixel by pixel. The tilted ones were straightened and saved at quality 100.
- The part that finds teeth gave the same answers as my own program on the drawings.
- The originals were unchanged at the end.

It has **not** yet been run on real photos of teeth in this trimmed form. Your sixth photo in step 3 is the real test.

## Licence

MIT, like the rest of this repository. Take it, change it, use it.
