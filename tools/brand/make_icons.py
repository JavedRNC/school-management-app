"""Draw the VidyaMesh logo and write every icon file the app, portal and website use.

The mark is a "V" (Vidya, knowledge) built from connected points (a mesh: everyone in the school linked).
Run from the repo root:  python3 tools/brand/make_icons.py   (needs: pip install cairosvg pillow)
"""
import io
from pathlib import Path

import cairosvg
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
BLUE_TOP, BLUE_BOTTOM, BLUE_FLAT = "#2447A8", "#132A6E", "#16307A"
GOLD_TOP, GOLD_BOTTOM = "#FFC531", "#F09A00"

# Points of the mark on a 512 grid.
L, R, B = (150, 146), (362, 146), (256, 376)
ML, MR, T = (203, 261), (309, 261), (256, 200)


def mark(color_v="url(#gold)", color_mesh="#FFFFFF", color_node="#FFFFFF", mono=False) -> str:
    """The V-mesh glyph, without a background."""
    line = lambda a, b: f'<path d="M{a[0]} {a[1]}L{b[0]} {b[1]}"/>'
    mesh = "".join(line(a, b) for a, b in [(L, T), (T, R), (ML, T), (T, MR), (ML, MR)])
    op = "1" if mono else ".78"
    v = f'M{L[0]} {L[1]}L{ML[0]} {ML[1]}L{B[0]} {B[1]}L{MR[0]} {MR[1]}L{R[0]} {R[1]}'
    nodes_gold = "".join(f'<circle cx="{x}" cy="{y}" r="25" fill="{color_v}"/>' for x, y in (L, R, B))
    nodes_white = "".join(f'<circle cx="{x}" cy="{y}" r="17" fill="{color_node}"/>' for x, y in (ML, MR))
    top = (f'<circle cx="{T[0]}" cy="{T[1]}" r="22" fill="{color_node}"/>'
           + ("" if mono else f'<circle cx="{T[0]}" cy="{T[1]}" r="10" fill="{color_v}"/>'))
    return (f'<g fill="none" stroke="{color_mesh}" stroke-width="11" stroke-linecap="round" opacity="{op}">{mesh}</g>'
            f'<path d="{v}" fill="none" stroke="{color_v}" stroke-width="34" stroke-linecap="round" stroke-linejoin="round"/>'
            f'{nodes_gold}{nodes_white}{top}')


DEFS = (f'<defs><radialGradient id="bg" cx="50%" cy="28%" r="78%"><stop offset="0" stop-color="{BLUE_TOP}"/>'
        f'<stop offset="1" stop-color="{BLUE_BOTTOM}"/></radialGradient>'
        f'<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GOLD_TOP}"/>'
        f'<stop offset="1" stop-color="{GOLD_BOTTOM}"/></linearGradient></defs>')


def svg(body: str, bg: str = "", scale: float = 1.0, rx: int = 116) -> str:
    """A 512×512 SVG. bg='rounded' | 'square' | ''. scale shrinks the mark around the centre (for safe zones)."""
    back = {"rounded": f'<rect width="512" height="512" rx="{rx}" fill="url(#bg)"/>',
            "square": '<rect width="512" height="512" fill="url(#bg)"/>', "": ""}[bg]
    off = 256 * (1 - scale)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">{DEFS}{back}'
            f'<g transform="translate({off:.1f},{off - 6 * scale:.1f}) scale({scale})">{body}</g></svg>')


def png(svg_text: str, size: int, mode: str = "RGBA") -> Image.Image:
    im = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg_text.encode(), output_width=size, output_height=size)))
    return im.convert(mode)


def main() -> None:
    logo = svg(mark(), "rounded")
    for p in ["website/assets/logo.svg", "website/favicon.svg", "portal/public/logo.svg"]:
        (ROOT / p).write_text(logo + "\n")

    a = ROOT / "mobile/assets"
    png(svg(mark(), "square"), 1024, "RGB").save(a / "icon.png")                       # store/launcher icon (full bleed)
    png(svg("", "square"), 1024, "RGB").save(a / "android-icon-background.png")        # adaptive background
    png(svg(mark(), "", scale=0.8), 1024).save(a / "android-icon-foreground.png")      # inside the 66% safe zone
    mono = svg(mark("#FFFFFF", "#FFFFFF", "#FFFFFF", mono=True), "", scale=0.8)
    png(mono, 1024).save(a / "android-icon-monochrome.png")                             # themed icons + notifications
    png(svg(mark(), "", scale=0.9), 1024).save(a / "splash-icon.png")                   # on the splash background
    png(logo, 96).save(a / "favicon.png")

    i = ROOT / "mobile/public/icons"
    png(logo, 192).save(i / "icon-192.png")
    png(logo, 512).save(i / "icon-512.png")
    png(svg(mark(), "square", scale=0.8), 512).save(i / "icon-512-maskable.png")        # maskable: 80% safe circle
    png(svg(mark(), "square", scale=0.86), 180).save(i / "apple-touch-icon.png")
    png(svg(mark(), "square", scale=0.86), 180).save(ROOT / "website/apple-touch-icon.png")
    print("icons written")


if __name__ == "__main__":
    main()
