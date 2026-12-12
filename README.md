# Watch Dogs (2014) — ultrawide FOV fix + centered HUD

![Before / after](screenshot.gif)

Watch Dogs renders **Vert-** at aspect ratios wider than 16:9 with a fixed
FOV: on a 32:9 monitor it does not show more of the world, it crops the top
and bottom. That is the "zoomed" look. On top of that, the game has no HUD
safe-frame option like Watch Dogs 2 or Legion, so the minimap stays at 84% of
the **full** screen width, well outside the centered 16:9 area.

This repo fixes both: wider FOV and the HUD moved back into the 16:9 box.
Tested at **5120x1440** (Samsung 32:9) on Watch Dogs `v1.06.329`.

## How it works

Watch Dogs 1 has no native equivalent of `MultimonitorHUD`, so a profile-only
fix is not possible. The repo installs **[Lyall's
WatchDogsFix](https://codeberg.org/Lyall/WatchDogsFix)** (MIT), an ASI plugin
built for this game, and configures the profile around it:

| What | Where | Value |
|---|---|---|
| `Fix FOV` | `bin/WatchDogsFix.ini` | `true` |
| `Fix HUD` | `bin/WatchDogsFix.ini` | `true` |
| `ResolutionX` / `ResolutionY` | `GamerProfile.xml` | current desktop resolution |
| `WindowMode` | `GamerProfile.xml` | `1` (borderless fullscreen) |
| `Force16_9` | `GamerProfile.xml` | `0` (letterbox off) |
| `WidescreenFOV` | `GamerProfile.xml` | `0` (the plugin handles the FOV) |
| `AspectRatio` | `GamerProfile.xml` | `0` (auto) |

The plugin (`WatchDogsFix.asi`, loaded through `winmm.dll`) corrects the
Vert- FOV at wider aspect ratios and fixes the HUD elements that are wrong on
ultrawide: minimap position and icon scale, weapon-wheel position and FOV,
phone camera FOV, and interaction markers.

At 5120x1440 the minimap moves from x≈4300 (84% of the full screen) to x≈3430,
inside the centered 16:9 box (x=1280…3840). The world still renders across the
full 5120 px.

## Requirements

- Windows
- Python 3.8+ (only for the helper script; no pip packages)
- Watch Dogs launched at least once (so `GamerProfile.xml` exists)
- Internet the first time `apply.py` runs (it downloads the official plugin
  release, 705 KiB)

## Usage

Close the game, then:

```bash
python apply.py            # install the fix + configure the profile
python apply.py --status   # show the current state
python apply.py --restore  # remove the fix + restore the original profile
```

If the game is installed in a non-standard folder:

```bash
python apply.py --game-dir "D:\Juegos\Watch_Dogs"
```

The script finds the profile at:

```
%USERPROFILE%\Documents\My Games\Watch_Dogs\<user-id>\GamerProfile.xml
```

The original profile is copied to `backup/GamerProfile.orig.xml` the first
time you apply the fix, and the plugin files are backed up in `backup/bin/`.
`--restore` puts everything back.

### Manual installation

1. Download `WatchDogsFix_0.0.1.zip` from the [official
   release](https://codeberg.org/Lyall/WatchDogsFix/releases/tag/0.0.1).
2. Extract it into the game folder (the one containing `bin\`).
3. In `bin\WatchDogsFix.ini`, leave `Fix FOV` and `Fix HUD` enabled.
4. In `GamerProfile.xml`, set:
   `ResolutionX`/`ResolutionY` to your resolution, `WindowMode="1"`,
   `Force16_9="0"`, `WidescreenFOV="0"`, `AspectRatio="0"`.

## Will the game overwrite it?

The profile values survive normal graphics/audio/control changes, but the
in-game **Window Mode** and **Widescreen Letterbox** options rewrite them. If
you change either, close the game and run `python apply.py` again.

Do **not** make the profile read-only: the game would be unable to save any
setting. Re-running the script is the safe option.

## Why not Flawless Widescreen?

FWS does have a Watch Dogs module, but it is the fragile one: it relies on
memory signatures and its HUD override often fails at 32:9. Lyall's plugin is
built specifically for this game, hooks the FOV and the affected HUD elements
directly, and does not need FWS running in the background. This repo does not
touch your FWS installation or its custom plugins.

## Verification

Real in-game captures at 5120x1440:

- `shots/before.jpg` — Vert- FOV (zoomed) and minimap pinned to the far right
- `shots/after.jpg` — corrected FOV and minimap inside the 16:9 box

The GIF above alternates both frames.

## Known limits

- This is not a full Watch Dogs 2-style HUD re-layout. The plugin fixes the
  elements listed above; HUD pieces the game anchors to the far edges can
  still sit outside the 16:9 box.
- The main menu is left-anchored on ultrawide. Cosmetic only.
- Pre-rendered FMVs keep their original aspect ratio (pillarboxed). Rendered
  cutscenes are Hor+ and use the full width.
- The profile resolution is set to the current desktop resolution. Override it
  with `--width` / `--height` if you want something else.

## Uninstall

```bash
python apply.py --restore
```

This removes `WatchDogsFix.asi`, `WatchDogsFix.ini` and the bundled
`winmm.dll` from `bin\`, restores any file that was there before, and puts the
original profile back.

## Credits

- [Lyall's WatchDogsFix](https://codeberg.org/Lyall/WatchDogsFix) — FOV and
  HUD fixes (MIT).
- [Ultimate ASI Loader](https://github.com/ThirteenAG/Ultimate-ASI-Loader) —
  ASI loading (MIT).
- See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

MIT — see [LICENSE](LICENSE). The downloaded plugin keeps its own MIT license.
