# The Legend of Dragoon (PSX) Background Extractor

Extracts the pre-rendered submap backgrounds from The Legend of Dragoon PSX discs to PNG.

No game data is included: you need your own copy of The Legend of Dragoon (PSX) to
use the extractor.

```
python extract_backgrounds.py                                           # dialogs: pick source + output folder
python extract_backgrounds.py "The Legend of Dragoon.cue"              # -> backgrounds/ next to the disc
python extract_backgrounds.py "<game folder or disc>" backgrounds
python extract_backgrounds.py "<game folder>" backgrounds --only 11,12,18    # decimal cut ids
python extract_backgrounds.py "<game folder>" backgrounds --no-foregrounds
python test_extract.py                                                  # synthetic self-check (no game data)
```

Needs Python 3 only: the decoder is pure standard library, and the dialogs use Tk
(included with python.org installers; on Linux it may be a separate package such as
`python3-tk`). No pip packages.

The source can be a disc image (`.cue`/`.bin`/`.iso`), a disc folder, or a game folder
holding the disc folders/images; every disc found is extracted. Output:
`backgrounds/Disc N/cut_NNN.png` (cut id 000..1023) at native canvas size, opaque RGB.
The Japanese/Asia 4-disc release gives 1277 maps - Disc 1 456, Disc 2 356, Disc 3 148,
Disc 4 317 - across 11 canvas sizes from 384x256 (most common) up to 640x512 (widest
768x256). Slots with no map data are skipped and listed in `extract_log.txt` in the
output folder.

Run with no arguments for a small GUI: pick the disc image or game folder, then the
output folder; a progress bar shows the extraction and skipped slots go to `extract_log.txt`.

## Quick start

Get the files (clone the repo or download the zip from the Releases page) and keep the
launchers next to `extract_backgrounds.py` and `lodlib.py`.

### Windows

1. Install Python 3 from [python.org](https://www.python.org/downloads/) (tick **Add
   python.exe to PATH**). No extra packages are needed.
2. Double-click **`Extract LoD Backgrounds.bat`** (or run `python extract_backgrounds.py`).
3. Pick your Legend of Dragoon game folder (with the disc folders/images) or a disc
   image, then the output folder.
4. Wait for the progress bar. The backgrounds are saved as `Disc N/cut_NNN.png`; skipped
   slots are listed in `extract_log.txt` in the output folder.

You can also drag the game folder or a disc image (`.cue` / `.bin` / `.iso`) onto the
`.bat`: it extracts straight to a `backgrounds` folder next to it (inside the folder for a
folder, next to the file for a disc image). The `.bat` starts the script with `pythonw`
so no console window stays open; if Python is not found it prints a message instead.

### macOS

1. Install Python 3 from [python.org](https://www.python.org/downloads/) (includes Tk).
2. Double-click **`Extract LoD Backgrounds.command`** (or run
   `python3 extract_backgrounds.py`). If macOS blocks the unsigned script the first time,
   right-click it and choose **Open**.
3. Pick the source and output folder. Dragging a folder or disc image onto the `.command`
   extracts to `backgrounds/` next to it.

### Linux

```
./"Extract LoD Backgrounds.sh"          # or: python3 extract_backgrounds.py
python3 extract_backgrounds.py "<game folder or disc>" backgrounds   # CLI args
```

The `.sh` launcher opens the same dialogs + progress window; make it executable if
needed (`chmod +x`). Dragging a folder or disc image onto it (or passing it as an
argument) extracts to `backgrounds/` next to it. On Linux Tk is usually a separate package
(e.g. `sudo apt install python3-tk`); without Tk, pass the source and output folder as
arguments.

## What is extracted

The Legend of Dragoon stores submap backgrounds as layered 2D art, not as single
pictures; this tool assembles the complete canvas the way the game draws it at cut
load (with no scrolling):

- **Disc layout**: `SUBMAP/NEWROOT.RDT` holds 1024 cut records (early map and late
  chapter 2+ variant, each a DRGN disc index + submap directory index).
  `SECT/DRGN21.BIN` .. `SECT/DRGN24.BIN` are sector-aligned MRG archives; on each disc
  the cuts belonging to that disc are extracted (456 / 356 / 148 / 317), the same map the
  game loads on that disc.
- **Cut directory**: an MRG archive holding the environment file (camera, projection
  distance, tile list), collision data, a flat TMD collision model and 8bpp TIM
  textures with 256-colour CLUTs.
- **Composition**: background tiles (tile type `0x4e`) are copied from the TIM selected
  by texture page at their offsets; the following foreground cutout tiles are drawn on
  top at their offsets with colour 0 transparent. The cutouts exactly cover the
  placeholder holes (e.g. `0x7fe0` cyan or `0x03e0` green) of the tiles, giving the full
  painted canvas. Canvas bounds are the union of the background tile rectangles, so
  the PNG is larger than the 384x240 in-game window where the game scrolls (e.g.
  640x384, 512x512). `--no-foregrounds` skips the cutouts, leaving the placeholder
  holes visible.

## Known limits

- Tested with the Japanese/Asia 4-disc release (SCPS_101.19/101.20 and Discs 3-4);
  other regional releases use the same formats but were not tested.
- A handful of placeholder pixels remain in three cuts after compositing (cuts 190,
  665, 718; 1-3 pixels each - the art itself has them). They are left as drawn.
- Foreground cutouts are baked at their table positions (the static composite). In
  game, scripts can move them per frame and the screen scrolls across the canvas; the
  extracted PNG is the unscrolled full canvas.
- Cameras and collision are not extracted here; use the Legend of Dragoon Submap Importer
  for Blender.

## License

GPL-3.0 - see [LICENSE](LICENSE).

The submap formats (NEWROOT cut table, DRGN2x MRG archives, environment tile metrics,
TIM layout) were worked out with reference to the Legend of Dragoon decompilation
[Legend-of-Dragoon-Modding/Severed-Chains](https://github.com/Legend-of-Dragoon-Modding/Severed-Chains)
and the file tooling in
[Legend-of-Dragoon-Modding/lodmods](https://github.com/Legend-of-Dragoon-Modding/lodmods)
(GPL-3.0); this tool is an independent Python implementation.

The Legend of Dragoon is a trademark of Sony Interactive Entertainment. This project
is not affiliated with or endorsed by Sony Interactive Entertainment and ships no game
data.
