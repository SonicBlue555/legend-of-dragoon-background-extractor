#!/usr/bin/env python3
"""Extract The Legend of Dragoon (PSX) submap backgrounds to PNG.

Usage:
    python extract_backgrounds.py                 (no arguments: dialogs pick the source + output folder)
    python extract_backgrounds.py <disc-or-folder>
                                               (drag onto a launcher: extracts to backgrounds/ next to it)
    python extract_backgrounds.py <disc-or-folder> <output_folder> [--only 11,12,18] [--no-foregrounds]

<disc-or-folder> can be a disc image (.cue/.bin/.iso), a disc folder, or a game
folder holding the disc folders/images. Every disc found is extracted into
<output_folder>/Disc N/cut_NNN.png (composite canvas, native size, opaque RGB).

Submap background format (see lodlib.py and the Legend of Dragoon decompilation
Severed Chains): each cut's directory in SECT/DRGN2x.BIN holds an environment
file and TIM textures. Background tiles (tile type 0x4e) are placed at their
offsets; the remaining foreground cutout tiles are drawn on top at their
offsets with colour 0 transparent, filling the placeholder holes of the tiles.
--no-foregrounds skips the cutouts (leaving the placeholder holes visible).

Only Python 3 is needed (Tk for the dialogs comes with python.org installers).
No game data is included.
"""
import os
import struct
import sys
import zlib

import lodlib

TITLE = "The Legend of Dragoon Background Extractor"


def write_png(path, w, h, rgba):
    """Write top-first RGBA bytes as an opaque RGB PNG."""
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)  # filter type 0
        row = rgba[y * stride:(y + 1) * stride]
        rgb = bytearray(w * 3)
        rgb[0::3] = row[0::4]
        rgb[1::3] = row[1::4]
        rgb[2::3] = row[2::4]
        raw += rgb

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(bytes(raw), 6)))
        f.write(chunk(b"IEND", b""))


def extract(source, out_dir, only=None, foregrounds=True, progress=None, quiet=False):
    """Extract every submap cut under `source` to `out_dir`.

    Writes extract_log.txt. Returns (extracted, skipped, log_path).
    """
    found = lodlib.find_discs(source)
    if not found:
        raise ValueError("no Legend of Dragoon discs found in %s "
                         "(need SUBMAP/NEWROOT.RDT and SECT/DRGN21..24.BIN)" % source)
    os.makedirs(out_dir, exist_ok=True)
    discs = []
    try:
        for meta in found:
            discs.append((meta, lodlib.Disc(meta["path"])))
        total = 0
        for meta, disc in discs:
            total += sum(1 for cut in disc.cuts() if only is None or cut in only)
        ok = skipped = done = 0
        log = []
        for meta, disc in discs:
            label = "Disc %d" % (disc.raw + 1)
            disc_dir = os.path.join(out_dir, label)
            for cut in disc.cuts():
                if only is not None and cut not in only:
                    continue
                line = None
                data = None
                try:
                    data = disc.load_cut(cut)
                except Exception as e:
                    line = "%s cut %03d skipped: %r" % (label, cut, e)
                if data is None:
                    skipped += 1
                    if line is None:
                        line = "%s cut %03d skipped: no map data (empty slot)" % (label, cut)
                else:
                    bg = None
                    try:
                        bg = lodlib.compose_background(data["env"], data["tims"],
                                                       foregrounds=foregrounds)
                    except Exception as e:
                        line = "%s cut %03d skipped: %r" % (label, cut, e)
                    if bg is None:
                        skipped += 1
                        if line is None:
                            line = "%s cut %03d skipped: no background tiles" % (label, cut)
                    else:
                        os.makedirs(disc_dir, exist_ok=True)
                        write_png(os.path.join(disc_dir, "cut_%03d.png" % cut),
                                  bg["w"], bg["h"], bg["rgba"])
                        ok += 1
                        if bg["missing"]:
                            line = "%s cut %03d note: %d tile(s) had no matching texture" % (
                                label, cut, len(bg["missing"]))
                if line is not None:
                    log.append(line)
                    if not quiet:
                        print(line)
                done += 1
                if progress is not None:
                    progress(done, total, "%s cut %03d" % (label, cut))
    finally:
        for meta, disc in discs:
            disc.close()
    summary = "extracted %d backgrounds (%d skipped) -> %s" % (ok, skipped, out_dir)
    log.append(summary)
    log_path = os.path.join(out_dir, "extract_log.txt")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n")
    return ok, skipped, log_path


def _ask_paths():
    """Tk dialogs for the source and output folder; (None, None) if cancelled."""
    import tkinter as tk
    from tkinter import filedialog, ttk
    root = tk.Tk()
    root.title(TITLE)
    root.resizable(False, False)
    choice = {"src": None}
    ttk.Label(root, text="Select your Legend of Dragoon game data:", padding=(14, 10, 14, 6)).pack()
    row = ttk.Frame(root, padding=(14, 0, 14, 12))
    row.pack()

    def pick_image():
        p = filedialog.askopenfilename(
            parent=root, title="Select a disc image (.cue, .bin or .iso)",
            filetypes=[("PSX disc image", "*.cue *.bin *.iso"), ("All files", "*.*")])
        if p:
            choice["src"] = p
            root.quit()

    def pick_folder():
        p = filedialog.askdirectory(
            parent=root, title="Select the game folder (with the discs) or a disc folder")
        if p:
            choice["src"] = p
            root.quit()

    ttk.Button(row, text="Disc image...", command=pick_image).pack(side="left", padx=4)
    ttk.Button(row, text="Game folder...", command=pick_folder).pack(side="left", padx=4)
    ttk.Button(row, text="Cancel", command=root.quit).pack(side="left", padx=4)
    root.mainloop()
    src = choice["src"]
    if not src:
        root.destroy()
        return None, None
    out = filedialog.askdirectory(parent=root, title="Select the output folder for the backgrounds")
    root.destroy()
    return src, out or None


def _message(text, error=False):
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        try:
            (messagebox.showerror if error else messagebox.showinfo)(TITLE, text)
        finally:
            root.destroy()
    except Exception:
        print(text)


def _progress_ui():
    """Progress window for the GUI run; returns (root, progress callback)."""
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
    root.title(TITLE)
    root.resizable(False, False)
    label = ttk.Label(root, text="Extracting...", padding=(14, 10))
    label.pack()
    bar = ttk.Progressbar(root, maximum=1, length=380, mode="determinate")
    bar.pack(padx=14, pady=(0, 14))

    def progress(done, total, what):
        bar["maximum"] = max(total, 1)
        bar["value"] = done
        label.config(text="Extracting %d / %d  (%s)" % (done, total, what))
        try:
            root.update()
        except Exception:
            pass

    return root, progress


def main(argv):
    args, only, foregrounds = [], None, True
    i = 1
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help"):
            print(__doc__)
            return 0
        if a == "--only" and i + 1 < len(argv):
            try:
                only = {int(x) for x in argv[i + 1].split(",")}
            except ValueError:
                print("--only needs decimal cut ids, e.g. --only 11,12,18")
                return 1
            i += 2
            continue
        if a.startswith("--only="):
            try:
                only = {int(x) for x in a.split("=", 1)[1].split(",")}
            except ValueError:
                print("--only needs decimal cut ids, e.g. --only 11,12,18")
                return 1
        elif a == "--no-foregrounds":
            foregrounds = False
        elif a.startswith("--"):
            print("Unknown option: %s" % a)
            print(__doc__)
            return 1
        else:
            args.append(a)
        i += 1
    gui = False
    if not args:
        if len(argv) > 1:
            print(__doc__)
            return 1
        try:
            source, out_dir = _ask_paths()
        except Exception as e:
            print("Cannot open dialogs (%s); pass <disc-or-folder> [<output_folder>]." % e)
            print(__doc__)
            return 1
        if not source or not out_dir:
            return 0
        gui = True
    elif len(args) == 1:
        source = args[0]
        base = os.path.abspath(source)
        if os.path.isdir(base):
            out_dir = os.path.join(base, "backgrounds")
        else:
            out_dir = os.path.join(os.path.dirname(base), "backgrounds")
        gui = True
    elif len(args) == 2:
        source, out_dir = args[0], args[1]
    else:
        print(__doc__)
        return 1
    if gui:
        try:
            root, progress = _progress_ui()
        except Exception:
            root, progress = None, None
        try:
            ok, skipped, log_path = extract(source, out_dir, only, foregrounds,
                                         progress=progress, quiet=True)
        except Exception as e:
            if root is not None:
                root.destroy()
            _message("Extraction failed:\n%s" % e, error=True)
            return 1
        if root is not None:
            root.destroy()
        _message("Extracted %d backgrounds (%d skipped)\nLog: %s" % (ok, skipped, log_path))
        return 0
    try:
        ok, skipped, log_path = extract(source, out_dir, only, foregrounds)
    except Exception as e:
        print("Error: %s" % e)
        return 1
    print("extracted %d backgrounds (%d skipped) -> %s" % (ok, skipped, out_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
