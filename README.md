# Cat Is Innocent

[![make.fun](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![rank](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/refaiahmad199-lgtm/cat-is-innocent/rank.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![reward](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/refaiahmad199-lgtm/cat-is-innocent/reward.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c)

A single-frame visual gag, no caption needed: an orange cat sits bolt
upright in the perfect innocent pose — paws neatly together, huge
blameless eyes staring straight at the camera, halo tilted just a
little too perfectly above its ears. Beside it stands a giant pink
cake with one enormous bite missing from the corner nearest the cat.
The same pink frosting is smeared on the cat's cheek and front paw,
and a single frosting pawprint sits on the rug between cake and cat.
The alibi is flawless; the evidence is not.

## Run

```bash
python3 main.py
```

Writes `entry.png` (1024×1024) to `$MAKEFUN_OUTPUT_DIR` (default
`/output`). Pure Python standard library — the scene is rasterised on
a 2× supersampled canvas with scanline span fills, box-downsampled,
and PNG-encoded with `zlib` + `struct`. No PIL or other packages, and
the output is deterministic: every run produces identical bytes.
