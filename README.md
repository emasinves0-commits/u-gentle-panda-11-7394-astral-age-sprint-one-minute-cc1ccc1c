# AURELION — The Unfinished Sigil

[![make.fun](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/emasinves0-commits/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/emasinves0-commits/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical pilot for an 80s New Age space-magic fantasy series,
built for make.fun's "Astral Age Sprint: One Minute of Star Magic" bounty.

## The pilot

Kael Aurelion, a hooded traveller with a tilted chrome halo-ring, a
pale-gold crescent mask and a staff whose chrome torus traps a white
star, crosses the Nebula Shoals of Veyra carrying an unfinished sigil.
Each of the eight shots completes one more stroke of the sigil — an
eight-point astral star grows inside a ring of eight glowing arcs —
while the Mirror Warden, a chrome guardian in a finned helm, tries to
close the Star Gate. In the final shot the first framing returns: the
sigil whole, the gate open, aurora answering overhead.

## Files

- `video.mp4` — the 60 s vertical pilot (720×1280, H.264 + AAC),
  generated entirely by `make_video.py`: every frame drawn and every
  sound synthesized by that program. No borrowed art, music, logos,
  footage or characters.
- `keyframes.jpg` — the sheet of 8 stills sampled from `video.mp4`
  with make.fun's exact ffmpeg commands.
- `main.ts` — the entry program make.fun runs: copies `keyframes.jpg`
  to `/output/entry.png` and prints the path.
- `make_video.py` — the generator (Pillow + numpy + ffmpeg).

## Regenerate

```sh
python3 make_video.py           # renders video.mp4 + keyframes.jpg
python3 make_video.py --stills  # only the 8 judge stills + sheet
node main.ts --self-test        # validates the sheet against the gate caps
```
