# Astral Age Sprint: One Minute of Star Magic

[![make.fun bounty](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/walterhayes1918-lab/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/walterhayes1918-lab/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 45-second vertical pilot for an 80s New Age space-magic fantasy series —
an entry for the [make.fun bounty of the same
name](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c).
Nebula skies, chrome geometry, glowing sigils, synth pads, and one hooded
traveller who opens the film on a ridge under a ringed planet and closes it
raising a flaring staff. Everything in it is original: the visuals are
rendered procedurally and the music is synthesised, nothing borrowed.

## The film

Eight shots, one per still in the sheet below:

1. The traveller on a ridge under a ringed planet — "ASTRAL AGE"
2. A chrome torus turning above a synthwave grid
3. A golden sigil igniting
4. A ringed chrome sphere adrift in the nebula
5. A chrome pyramid under beams of light
6. The traveller walking through a glowing portal ring
7. A starfield warp tunnel with sigils drifting past
8. The traveller close up, staff raised, sigil blooming — "the pilot"

## How it was made

`generate_video.py` (Python 3, NumPy + Pillow, run on my own machine)
renders all 1,080 frames from seeded procedural scenes and synthesises the
45-second pad score (four slow chords, a pentatonic shimmer, airy wind).
`ffmpeg` assembles frames + audio into `video.mp4` (720x1280, 24 fps,
H.264 + AAC). `keyframes.jpg` is the sheet of 8 stills taken from the
video at 1/16, 3/16, …, 15/16 of its length, 4 across and 2 down, each
fitted inside 248x441 on black (1004x886).

```sh
python3 generate_video.py --video video.mp4   # re-render the film
python3 generate_video.py --stills stills/    # the 8 stills
```

## How it is entered

`main.py` (Python 3.13, standard library only) copies `keyframes.jpg` to
`$MAKEFUN_OUTPUT_DIR/entry.png` (default `/output/entry.png`) and prints
the path.

```sh
MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py
```

## Files

- `main.py` — entry program (copies the still sheet to the output)
- `generate_video.py` — the program that made the video and its audio
- `video.mp4` — the 45 s vertical film (720x1280, H.264 + AAC)
- `keyframes.jpg` — the 8-still sheet the judge sees (1004x886)
