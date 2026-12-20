# Keycap Playground Multicolour

A parametric OpenSCAD keycap generator for keycaps of all shapes, sizes and profiles.

This is a personal fork of [Riskable's Keycap Playground](https://github.com/riskable/keycap_playground). It is **not a separate project**: the Keycap Playground is Riskable's work and **all copyright is held by Riskable**. The changes here were made to add features for my own use: Windows support (while keeping Linux and macOS working), single-file multi-color rendering, more documented options, and fixes for bugs that were still open in the original.

The original repository has no license file, so no license is granted here either. If you want to reuse the code, refer to the [original repository](https://github.com/riskable/keycap_playground) and its author.

For an introduction to the playground itself, see Riskable's video: [Keycap Playground Alpha Demo](https://www.youtube.com/watch?v=WDlRZMvisA4).

## Changes in this fork

- **Windows, Linux and macOS**: the Python scripts build the right OpenSCAD command line for your OS (CMD on Windows, sh/bash elsewhere).
- **Documented options**: `keycap_playground.scad` starts with a quick-start guide and has cheat sheets for profiles, key sizes, print orientation (measured side-printing angles), stem fit, homing dots and legend positions, so you don't have to find everything out by trial and error.
- **Example keycap**: the default is a GEM key with legends A-I in every top and side position, so you can see where each one goes. Built-in stem supports are off by default (do a test print first; a well-tuned printer often doesn't need them).
- **Multi-material in one render**: the keycap+stem and the legends come out as two separately colored objects in a single `.3mf`, so colorscad is no longer needed.
- **More render choices**: `WHAT_TO_RENDER` adds `stem`, `keycap+stem row`, `legends row` and `see-through keycap`, and `xda` is in the `KEY_PROFILE` list.
- **Fixes**:
  - keycaps came out flat when OpenSCAD's `lazy-union` feature was on
  - keycap tops were too thin, and stems poked through, on steeply tilted dishes (e.g. DCS row 4)
  - `riskeycap_full.py` didn't work on Python 3.11+
  - `--legends` didn't render the legends correctly
  - multi-material legends were cut off or misshapen on DSS, KAT and tall DCS rows
  - the GEM "print on the left side" angle (251.4, not 252.4, which only touched the bed along a thin strip)
  - legends in the default layout overlapped each other
  - the DCS profile was mirrored front-to-back compared to real DCS keycaps (the steep wall is now at the back)
- **Upstream fixes merged**: the open pull requests on the original repository that still applied (see [Upstream pull requests](#upstream-pull-requests)).

The full list is in the CHANGELOG at the bottom of `keycap_playground.scad`.

## Prerequisites

### OpenSCAD

https://openscad.org/downloads.html#snapshots

Use a development snapshot. The last stable release (2021.01) is very slow and has no `manifold` backend.

### Python (only needed for the batch scripts)

Python 3.9 or newer: https://www.python.org/downloads/ (Linux and macOS usually have it already).

The scripts also need [Colorama](https://pypi.org/project/colorama/):

```
pip install colorama
```

## Multi-material keycaps

1. In OpenSCAD, go to Preferences → Features and enable `lazy-union`. Also enable `manifold` if it's listed; newer snapshots use it by default.
2. In `keycap_playground.scad`, set `WHAT_TO_RENDER = "multi-material"`. Use `"multi-material row"` to render everything in `ROW`.
3. Render (F6) and export as `.3mf`. The file contains two objects, the keycap+stem and the legends. Their colors come from `MULTI_MATERIAL_BODY_COLOR` and `MULTI_MATERIAL_LEGEND_COLOR`.
4. In OrcaSlicer, answer "yes" when asked whether to load the file as a single object with multiple parts, then assign a filament to each part.

## Generating a whole set with the scripts

Each script defines a full set of keycaps:

| Script | Profile |
| --- | --- |
| `scripts/gem_full.py` | GEM |
| `scripts/riskeycap_full.py` | Riskeycap (renders 8 keycaps in parallel) |
| `scripts/riskeyboard_70.py` | GEM, Riskeyboard 70 layout |

Before you run one, check the settings at the top of the script:

- `OPENSCAD_PATH`: on Windows the default is `C:/Program Files/OpenSCAD (Nightly)/openscad.exe`. On Linux and macOS it's found automatically when `openscad` (or `openscad-nightly`) is on your `$PATH`; otherwise point it at your OpenSCAD binary or AppImage.
- `OPENSCAD_ARGS` (optional): extra OpenSCAD options. `--backend=manifold` makes 2024+ development snapshots much faster.
- `COLORSCAD_PATH` (optional, Linux/macOS only): path to [colorscad](https://github.com/jschobben/colorscad)'s `colorscad.sh`, to get one multi-material file per keycap from the scripts.

On Windows, open CMD in the `scripts` directory. On Linux/macOS, open a terminal there (`python3` instead of `python`). To list the options and every keycap a script can render:

```
python gem_full.py
```

To render every keycap, plus a separate legends `.stl` for each, into a `generated` folder:

```
python gem_full.py --legends --out generated
```

To render only specific keycaps:

```
python gem_full.py --out generated tilde 1 2 3
```

## How it works

### keycap_playground.scad

The OpenSCAD library that does the heavy lifting. Open it on its own to get "the playground": change the parameters at the top of the file, or use OpenSCAD's Customizer.

Start with the **QUICK START** comment at the top of the file. It lists the handful of settings most people need, in order. Each one has a cheat sheet next to it with ready-made values to uncomment:

| Cheat sheet | Next to | What it covers |
| --- | --- | --- |
| Profile | `KEY_PROFILE` | Every profile, its rows (including the DCS and DSS row order), and which settings a profile overrides |
| Size | `KEY_LENGTH` | 1U to 7U keys, with the matching stabilizer positions |
| Print orientation | `KEY_ROTATION` | Side-printing angles for riskeycap, GEM and each DCS row, plus the matching `STEM_SIDE_SUPPORTS` if your stem needs support |
| Stem | `STEM_TYPE` | Which switches each stem fits, and how to fix a stem that's too tight or too loose |
| Legend positions | `LEGEND_ROTATION2` | Values for every spot on the top and sides, plus common layouts (letters, number row, F-keys) and placements for short DCS back walls |

### The scripts (e.g. gem_full.py)

These hold the definitions for every keycap to generate. Use one as the starting point for a set of your own. To understand the parameters, try them out in `keycap_playground.scad` first.

Here's an example line:

```python
gem_double_legends(name="quote", legends=["'", "", '\\u0022']),
```

- `gem_double_legends` is the keycap class. A change to the class applies to every keycap that uses it.
- `name="quote"` is the keycap's name, which is also its output filename.
- `legends=["'", "", '\\u0022']` sets the legends. Some characters, such as `"`, have to be written as their Unicode escape. [BabelStone's "What Unicode character is this?"](https://www.babelstone.co.uk/Unicode/whatisit.html) can find the code for a character.

## Known issues

### Backslash legends don't work from the scripts on Windows

On Linux and macOS the backslash keycaps are generated normally. On Windows, a backslash has to be escaped with another backslash, but CMD treats `\\` as the start of a UNC path, which breaks the command-line argument. The scripts therefore skip the backslash keycaps on Windows. As a workaround, render them manually in `keycap_playground.scad`.

## Upstream pull requests

The original repository had open pull requests that were never merged. Here is what happened to each in this fork:

| PR | What it does | Status in this fork |
| --- | --- | --- |
| [riskable/keycap_playground#7](https://github.com/riskable/keycap_playground/pull/7) | XDA tweaks, extra stem locations, `.gitignore` | Partly merged: the typo fix, the stem location examples and a `.gitignore`. The XDA dimension changes (marked "untested" by their author) and personal defaults were left out. |
| [riskable/keycap_playground#13](https://github.com/riskable/keycap_playground/pull/13) | Link to the YouTube video in the README | Covered: this README links the video. |
| [riskable/keycap_playground#14](https://github.com/riskable/keycap_playground/pull/14) | Minor Python cleanup | Merged. |
| [riskable/keycap_playground#15](https://github.com/riskable/keycap_playground/pull/15) | `asyncio.coroutine` removed in Python 3.11 | Merged, then replaced with a working `async`/`await` version (the PR's shim never ran the render queue). |
| [riskable/keycap_playground#19](https://github.com/riskable/keycap_playground/pull/19) | Script docs and colorscad flags | Docstring fix merged. The restored Linux/macOS colorscad support also leaves out the `-p` flag, as the PR suggested. |
| [riskable/keycap_playground#21](https://github.com/riskable/keycap_playground/pull/21) | Unicode legends broken by `json.dumps` | Not needed: the rewritten `keycap.py` no longer uses `json.dumps` for legends. |
| [riskable/keycap_playground#24](https://github.com/riskable/keycap_playground/pull/24) | Embossed (raised) legends | Not merged yet. Its "flat top" check treats XDA as flat, but XDA has a spherical dish, and it bypasses the new multi-material render path. It could be reworked later. |
| [riskable/keycap_playground#26](https://github.com/riskable/keycap_playground/pull/26) | Default stem `box_cherry` → `round_cherry` | Not merged: `box_cherry` was chosen deliberately as the default upstream. |

## Credits and copyright

The Keycap Playground is by [Riskable](https://github.com/riskable), who holds all copyright. This fork only adds changes on top of it. Thanks also to everyone who sent pull requests to the original repository: Evils, joncrall, Stephen, Rajiv Tyagi and robinbosch69-boop.

### Why this fork is published

The original repository has no license, so this fork does not claim one. It is published in good faith, for these reasons:

- Riskable released the keycaps he made with the Keycap Playground on Printables as his own original work, under [Creative Commons Attribution-NonCommercial 4.0](https://creativecommons.org/licenses/by-nc/4.0/), with remixing allowed: [Complete Cherry MX stem keycap set optimized for 3D printing (GEM profile, multi-material)](https://www.printables.com/model/399607-complete-cherry-mx-stem-keycap-set-optimized-for-3), described as "generated using the Keycap Playground". I take that, and his public support for free and open-source software, as a sign that he welcomes people building on his work.
- This fork follows the spirit of that license: Riskable is credited throughout, and it is free and non-commercial.

This is my reasoning, not a license. That Printables license covers the files in that upload, not the code in this repository. All copyright stays with Riskable, and I will take this fork down if he asks.
