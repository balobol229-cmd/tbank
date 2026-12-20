"""Parse generated Barsik assets into presentation-ready transparent PNGs.

Sources (already transparent PNGs, grey in previews is the viewer compositing):
  ~/Downloads/barsik.png                -> hero, single full-body
  ~/Downloads/barsik-wave.png           -> wave pose, single full-body
  ~/Downloads/barsik_directions.png     -> 3x3 head directions sheet
  ~/Downloads/barsik_reactions.png      -> 3x3 expressions sheet

Sheets are split by connected-component clustering (each blob assigned to its
grid cell by centroid), NOT by equal thirds: ear tips cross the nominal third
boundaries in rows 2-3, and a blind third-split would slice them.

Outputs (all RGBA, padded to square, bottom-centred):
  ../characters/barsik/{directions,reactions}.png   originals, skill build.py input
  ../characters/barsik/sources/*                    untouched copies from Downloads
  ../assets/barsik-hero.png, barsik-wave.png
  ../assets/cells/directions/dir-NN-<slug>.png      9 cells
  ../assets/cells/reactions/react-NN-<slug>.png     9 cells
  ../assets/_contact-sheet.png                      QA preview on checkerboard
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]           # presentation/mascot
DOWNLOADS = Path.home() / "Downloads"
CHARS = ROOT / "characters" / "barsik"
ASSETS = ROOT / "assets"

ALPHA_T = 16        # above this counts as painted
MIN_BLOB = 60       # ignore specks smaller than this (px, at 2048px source)
CELL_PAD = 36       # px margin kept around each clustered cell before padding

DIR_SLUGS = ["up-left", "up", "up-right", "left", "front", "right",
             "down-left", "down", "down-right"]
REACT_SLUGS = ["closed", "heart", "sparkles", "surprise", "starstruck",
               "blush", "sleepy", "dizzy", "grin"]


def load_rgba(path: Path) -> Image.Image:
    return Image.open(path).convert("RGBA")


def trim(im: Image.Image) -> Image.Image:
    a = np.array(im)[:, :, 3]
    ys, xs = np.where(a > ALPHA_T)
    return im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))


def pad_square(im: Image.Image, size: int) -> Image.Image:
    """Scale to fit (size*0.92) keeping aspect, paste bottom-centred on transparent."""
    w, h = im.size
    scale = (size * 0.92) / max(w, h)
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    resized = im.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(resized, ((size - nw) // 2, size - nh), resized)
    return canvas


def cluster_cells(im: Image.Image) -> list[Image.Image]:
    """Split a 3x3 sheet into 9 cells by connected-component centroid."""
    a = np.array(im)[:, :, 3]
    mask = a > ALPHA_T
    lab, n = ndimage.label(mask)
    objs = ndimage.find_objects(lab)
    H, W = a.shape
    groups: dict[int, list[tuple[int, int, int, int]]] = {}
    for i, sl in enumerate(objs, start=1):
        if sl is None:
            continue
        area = int((lab[sl] == i).sum())
        if area < MIN_BLOB:
            continue
        cy = (sl[0].start + sl[0].stop) / 2
        cx = (sl[1].start + sl[1].stop) / 2
        cell = min(2, int(cy / (H / 3))) * 3 + min(2, int(cx / (W / 3)))
        groups.setdefault(cell, []).append(
            (sl[1].start, sl[0].start, sl[1].stop, sl[0].stop))
    cells = []
    for c in range(9):
        boxes = groups.get(c)
        assert boxes, f"no blobs found for cell {c}"
        x0 = max(0, min(b[0] for b in boxes) - CELL_PAD)
        y0 = max(0, min(b[1] for b in boxes) - CELL_PAD)
        x1 = min(W, max(b[2] for b in boxes) + CELL_PAD)
        y1 = min(H, max(b[3] for b in boxes) + CELL_PAD)
        cells.append(trim(im.crop((x0, y0, x1, y1))))
    return cells


def checker(size: int, cell: int = 32) -> Image.Image:
    base = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    dark = Image.new("RGBA", (size, size), (190, 190, 190, 255))
    for y in range(0, size, cell):
        for x in range(0, size, cell):
            if ((x // cell) + (y // cell)) % 2:
                base.paste(dark.crop((x, y, x + cell, y + cell)), (x, y))
    return base


def main() -> None:
    (CHARS / "sources").mkdir(parents=True, exist_ok=True)
    (ASSETS / "cells" / "directions").mkdir(parents=True, exist_ok=True)
    (ASSETS / "cells" / "reactions").mkdir(parents=True, exist_ok=True)

    src = {
        "hero": load_rgba(DOWNLOADS / "barsik.png"),
        "wave": load_rgba(DOWNLOADS / "barsik-wave.png"),
        "directions": load_rgba(DOWNLOADS / "barsik_directions.png"),
        "reactions": load_rgba(DOWNLOADS / "barsik_reactions.png"),
    }
    for name, fname in [("hero", "barsik.png"), ("wave", "barsik-wave.png"),
                        ("directions", "barsik_directions.png"),
                        ("reactions", "barsik_reactions.png")]:
        shutil.copy2(DOWNLOADS / fname, CHARS / "sources" / fname)
    src["directions"].save(CHARS / "directions.png")
    src["reactions"].save(CHARS / "reactions.png")

    outputs: list[tuple[str, Image.Image]] = []
    for key, out_name in [("hero", "barsik-hero.png"), ("wave", "barsik-wave.png")]:
        out = pad_square(trim(src[key]), 1600)
        out.save(ASSETS / out_name)
        outputs.append((out_name, out))
        print(f"{out_name}: {out.size} alpha_cov={np.mean(np.array(out)[:,:,3]>16):.2f}")

    for key, slugs, prefix in [("directions", DIR_SLUGS, "dir"),
                               ("reactions", REACT_SLUGS, "react")]:
        for i, (slug, cell) in enumerate(zip(slugs, cluster_cells(src[key])), 1):
            out = pad_square(cell, 900)
            name = f"{prefix}-{i:02d}-{slug}.png"
            out.save(ASSETS / "cells" / key / name)
            outputs.append((name, out.resize((360, 360))))
        print(f"{key}: 9 cells -> assets/cells/{key}/")

    # QA contact sheet: checkerboard cells, then same grid on T-Bank yellow/black.
    cols, rows, tw = 5, 4, 360
    for bg_name, bg_rgb in [("checker", None), ("yellow", (255, 221, 45, 255)),
                            ("black", (17, 17, 17, 255))]:
        sheet = checker(cols * tw, cell=36).resize((cols * tw, rows * tw)) \
            if bg_rgb is None else Image.new("RGBA", (cols * tw, rows * tw), bg_rgb)
        for i, (_, thumb) in enumerate(outputs):
            sheet.paste(thumb, ((i % cols) * tw, (i // cols) * tw), thumb)
        path = ASSETS / f"_contact-sheet-{bg_name}.png"
        sheet.save(path)
        print(f"QA sheet: {path}")


if __name__ == "__main__":
    main()
