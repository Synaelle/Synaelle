#!/usr/bin/env python3
"""Draw the "Most used languages" picture for the profile README.

Reads the languages of every repository the token can see, adds up their
bytes and writes a dark and a light picture in assets, and a wide one of each
for computers.
Only the Python standard library is used.

The area of each heart is the share of its language, in the colour GitHub
gives it.
"""

import argparse
import base64
import json
import math
import os
import sys
import urllib.error
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets"

LINGUIST = "https://raw.githubusercontent.com/github-linguist/linguist/main/lib/linguist/languages.yml"
OWNER = os.environ.get("OWNER", "Synaelle")
TOKEN = os.environ.get("GH_TOKEN", "")

# Settings
SHOWN = 5            # languages listed before the rest becomes "Other"
HIDE = set()         # languages to leave out, like {"HTML", "CSS"}
SKIP = set()         # repositories to leave out, like {"synaweb"}
TITLE = "Most used languages"

# Ficelle tokens
THEMES = {
    "dark": {"text": "#E6DFD8", "muted": "#9A918A"},
    "light": {"text": "#161413", "muted": "#5E5853"},
}
INK, PAPER = "#161413", "#FFFFFF"

WIDTH, HEIGHT = 416, 210
# where the hearts go (left, top, right, bottom) and the spot in it each one
# aims for, biggest first, as parts of its width and height
BOX = (6, 4, 410, 206)
AIMS = ((0.2, 0.5), (0.58, 0.22), (0.86, 0.42), (0.58, 0.62), (0.58, 0.92), (0.88, 0.92))
UNIT = 22            # the size of a heart of 1%

# the wide picture, as wide as the README on a 1080p screen
WIDE_WIDTH, WIDE_TALLEST = 846, 270
WIDE_EDGE = 8        # room around the hearts for their float
WIDE_GAPS = 20, 64   # between a heart and the next, at least and at most
WIDE_SWING = 40      # how far up or down from the middle a heart goes
WIDE_INSIDE_MIN = 14 # the smallest name written inside a heart

HEART = ("M12 21.5C5 16.5 1 12.6 1 7.6 1 4 3.7 1.2 7 1.2c2.1 0 3.8 1 5 2.8"
         "C13.2 2.2 14.9 1.2 17 1.2c3.3 0 6 2.8 6 6.4 0 5-4 8.9-11 13.9Z")
TILTS = (-7, 8, -5, 9, -10, 7)
GAP = 8              # between two hearts, so they never touch while floating
INSIDE_MIN = 11      # the smallest name written inside a heart
LETTER = 0.56        # the width of an average Fredoka letter, in ems


def get(url):
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "profile-languages",
        **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
    })
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def pages(url):
    page = 1
    while True:
        batch = get(f"{url}{'&' if '?' in url else '?'}per_page=100&page={page}")
        yield from batch
        if len(batch) < 100:
            return
        page += 1


def repositories():
    """Private ones too when the token is a personal one, public ones otherwise."""
    try:
        return list(pages("https://api.github.com/user/repos?affiliation=owner"))
    except urllib.error.HTTPError as error:
        if error.code not in (401, 403, 404):
            raise
        return list(pages(f"https://api.github.com/users/{OWNER}/repos?type=owner"))


def language_colours():
    """{language: colour} from linguist, the list GitHub colours its language bars from."""
    request = urllib.request.Request(LINGUIST, headers={"User-Agent": "profile-languages"})
    with urllib.request.urlopen(request, timeout=30) as response:
        lines = response.read().decode().splitlines()
    colours, name = {}, None
    for line in lines:
        if line and line[0] not in " #-" and line.endswith(":"):
            name = line[:-1].strip('"')
        elif name and line.startswith("  color:"):
            colours[name] = line.split(":", 1)[1].strip().strip('"')
    return colours


def fetch():
    totals = {}
    for repo in repositories():
        if repo["fork"] or repo["name"] in SKIP or repo["owner"]["login"].lower() != OWNER.lower():
            continue
        for language, size in get(repo["languages_url"]).items():
            totals[language] = totals.get(language, 0) + size
    return totals


def shares(totals):
    """[(name, percent)] for the top languages, then Other for what is left."""
    kept = sorted(((n, s) for n, s in totals.items() if n not in HIDE and s > 0),
                  key=lambda item: -item[1])
    total = sum(size for _, size in kept)
    if not total:
        sys.exit("no languages found")
    rows = [(name, 100 * size / total) for name, size in kept[:SHOWN]]
    rest = 100 - sum(percent for _, percent in rows)
    if len(kept) > SHOWN and rest > 0:
        rows.append(("Other", rest))
    return rows


def data_uri(path, kind):
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"


def font_face():
    return (f'@font-face {{ font-family: "Fredoka"; font-weight: 500 600; '
            f'src: url({data_uri(FONTS / "Fredoka.woff2", "font/woff2")}) format("woff2"); }}')


def ink_on(colour):
    """The text colour that reads best on a heart."""
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels)
    # above this luminance dark text has the better contrast
    return INK if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.19 else PAPER


def measure(rows, unit, smallest=INSIDE_MIN):
    """[(heart size, name size, box width, box height)]. A name size of 0 puts the name beside the heart."""
    boxes = []
    for name, percent in rows:
        size = unit * math.sqrt(percent)
        inside = min(size * 0.2, size * 0.74 / (LETTER * len(name)))
        if inside >= smallest:
            boxes.append((size, inside, size, size))
        else:
            boxes.append((size, 0, size + 7 + max(len(name) * LETTER * 15, 34), max(size, 34)))
    return boxes


def place(boxes):
    """The top left corner of each heart, at the free spot nearest its aim, or None when they do not fit."""
    left, top, right, bottom = BOX
    placed = []
    for i, (_, _, w, h) in enumerate(boxes):
        across, down = AIMS[i % len(AIMS)]
        aim = left + across * (right - left), top + down * (bottom - top)
        spots = [(x, y) for y in range(top, int(bottom - h) + 1, 4) for x in range(left, int(right - w) + 1, 4)
                 if all(x + w + GAP <= px or px + pw + GAP <= x or y + h + GAP <= py or py + ph + GAP <= y
                        for px, py, pw, ph in placed)]
        if not spots:
            return None
        x, y = min(spots, key=lambda spot: math.dist(aim, (spot[0] + w / 2, spot[1] + h / 2)))
        placed.append((x, y, w, h))
    return [(x, y) for x, y, _, _ in placed]


def outline(box, tilt):
    """Points around a heart and the name beside it as render draws them, from the corner of their box."""
    size, inside, w, h = box
    right = (((12, 4), (13.2, 2.2), (14.9, 1.2), (17, 1.2)), ((17, 1.2), (20.3, 1.2), (23, 4), (23, 7.6)),
             ((23, 7.6), (23, 12.6), (19, 16.5), (12, 21.5)))
    points = []
    for curve in right:
        for step in range(21):
            t = step / 20
            weights = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
            x, y = (sum(weight * point[axis] for weight, point in zip(weights, curve)) for axis in (0, 1))
            points += [(x - 12, y - 12), (12 - x, y - 12)]
    cos, sin = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    scale = size / 24
    shape = [(size / 2 + scale * (x * cos - y * sin), h / 2 + size * 0.04 + scale * (x * sin + y * cos)) for x, y in points]
    if not inside:
        shape += [(x, h / 2 + y) for x in (size + 7, w) for y in range(-14, 19, 4)]
    return shape


def nest(rows, unit, gap):
    """The boxes of measure, the corner of each and the size of the picture.

    Each heart goes high or low in turn, then slides left until it is a gap from the others.
    """
    boxes = measure(rows, unit, WIDE_INSIDE_MIN)
    placed, spots = [], []
    for i, box in enumerate(boxes):
        side = 0 if i == 0 else 1 if i % 2 == 0 else -1
        y = side * WIDE_SWING - box[3] / 2
        shape = [(px, py + y) for px, py in outline(box, TILTS[i % len(TILTS)])]
        x = max((ox - px + math.sqrt(gap ** 2 - (oy - py) ** 2)
                 for ox, oy in placed for px, py in shape if abs(oy - py) < gap), default=0)
        placed += [(px + x, py) for px, py in shape]
        spots.append((x, y))
    left, top = min(x for x, _ in placed), min(y for _, y in placed)
    return (boxes, [(round(x - left + WIDE_EDGE, 1), round(y - top + WIDE_EDGE, 1)) for x, y in spots],
            max(x for x, _ in placed) - left + 2 * WIDE_EDGE, max(y for _, y in placed) - top + 2 * WIDE_EDGE)


def most(low, high, fits):
    """The highest value between low and high that fits."""
    if fits(high):
        return high
    for _ in range(12):
        middle = (low + high) / 2
        low, high = (middle, high) if fits(middle) else (low, middle)
    return low


def wide_layout(rows):
    """The biggest hearts that fit the wide picture, then the widest gap between them that does."""
    def fits(unit, gap):
        _, _, width, height = nest(rows, unit, gap)
        return width <= WIDE_WIDTH and height <= WIDE_TALLEST

    unit = most(0, WIDE_TALLEST, lambda unit: fits(unit, WIDE_GAPS[0]))
    gap = most(*WIDE_GAPS, lambda gap: fits(unit, gap))
    boxes, spots, width, height = nest(rows, unit, gap)
    return boxes, spots, math.ceil(width), math.ceil(height)


def layout(rows):
    unit = UNIT
    boxes = measure(rows, unit)
    while (spots := place(boxes)) is None:
        unit *= 0.96
        boxes = measure(rows, unit)
    return boxes, spots, WIDTH, HEIGHT


def render(rows, theme, face, marks, wide=False):
    c = THEMES[theme]
    if wide:
        rows = sorted(rows, key=lambda row: -row[1])
    boxes, spots, width, height = wide_layout(rows) if wide else layout(rows)

    hearts = []
    for i, ((name, percent), (size, inside, _, h), (x, y)) in enumerate(zip(rows, boxes, spots)):
        colour = marks.get(name, c["muted"])
        share = f"{percent:.1f}%" if percent >= 0.1 else "&lt;0.1%"
        if inside:
            ink = ink_on(colour)
            middle, line = x + size / 2, y + size * 0.47
            small = max(inside * 0.6, 11)
            words = (f'<text x="{middle:.1f}" y="{line:.1f}" font-size="{inside:.1f}" fill="{ink}" text-anchor="middle">{escape(name)}</text>'
                     f'<text x="{middle:.1f}" y="{line + small * 1.25:.1f}" font-size="{small:.1f}" fill="{ink}" text-anchor="middle" class="share">{share}</text>')
        else:
            side, line = x + size + 7, y + h / 2
            words = (f'<text x="{side:.1f}" y="{line - 1:.1f}" font-size="15" fill="{c["text"]}">{escape(name)}</text>'
                     f'<text x="{side:.1f}" y="{line + 14:.1f}" font-size="13" fill="{c["muted"]}" class="share">{share}</text>')
        hearts.append(
            f'<g class="heart" style="animation-delay: {-0.7 * i:.1f}s">'
            f'<path transform="translate({x} {y + (h - size * 0.92) / 2:.1f}) rotate({TILTS[i % len(TILTS)]} {size / 2:.1f} {size / 2:.1f}) '
            f'scale({size / 24:.3f})" d="{HEART}" fill="{colour}"/>{words}</g>'
        )

    summary = ", ".join(f"{name} {percent:.1f}%" for name, percent in rows)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="t d">
<title id="t">{escape(TITLE)}</title>
<desc id="d">{escape(summary)}</desc>
<style>
{face}
text {{ font-family: "Fredoka", system-ui, sans-serif; font-weight: 600; }}
.share {{ font-weight: 500; }}
.heart {{ animation: float 4.2s ease-in-out infinite; }}
@keyframes float {{ 50% {{ transform: translateY(-5px); }} }}
@media (prefers-reduced-motion: reduce) {{ .heart {{ animation: none; }} }}
</style>
{"".join(hearts)}
</svg>
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-json", help="a file of {language: bytes}, to draw without the API")
    args = parser.parse_args()

    totals = json.loads(Path(args.from_json).read_text()) if args.from_json else fetch()
    rows = shares(totals)
    marks = language_colours()
    face = font_face()
    for theme in THEMES:
        (OUT / f"languages-{theme}.svg").write_text(render(rows, theme, face, marks), encoding="utf-8")
        (OUT / f"languages-wide-{theme}.svg").write_text(render(rows, theme, face, marks, wide=True), encoding="utf-8")
    print(", ".join(f"{name} {percent:.1f}%" for name, percent in rows))


if __name__ == "__main__":
    main()
