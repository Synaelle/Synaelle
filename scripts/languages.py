#!/usr/bin/env python3
"""Draw the "Most used languages" picture for the profile README.

Reads the languages of every repository the token can see, adds up their
bytes and writes assets/languages-dark.svg and assets/languages-light.svg,
each with a -narrow version for phones. Only the Python standard library is
used.

Hearts float beside Synaelle. The area of each one is the share of its
language, in the colour GitHub gives it.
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
ART = OUT / "synaelle.gif"

LINGUIST = "https://raw.githubusercontent.com/github-linguist/linguist/main/lib/linguist/languages.yml"
OWNER = os.environ.get("OWNER", "Synaelle")
TOKEN = os.environ.get("GH_TOKEN", "")

# Settings
SHOWN = 5            # languages listed before the rest becomes "Other"
HIDE = set()         # languages to leave out, like {"HTML", "CSS"}
SKIP = set()         # repositories to leave out, like {"synaweb"}
TITLE = "Most used languages"
CREDIT = "art by Paccha"

# Ficelle tokens
THEMES = {
    "dark": {"line": "#423B38", "text": "#E6DFD8", "muted": "#9A918A"},
    "light": {"line": "#CBC6BC", "text": "#161413", "muted": "#5E5853"},
}
INK, PAPER = "#161413", "#FFFFFF"

# x, y and width of the art, then the box the hearts go in (left, top, right, bottom)
# and the spot in it each heart aims for, biggest first, as parts of its width and height
SHAPES = {
    "": {"size": (846, 312), "art": (22, 32, 257), "line": (0, 300), "box": (314, 8, 846, 284), "unit": 28.5,
         "aims": ((0.2, 0.52), (0.58, 0.22), (0.85, 0.46), (0.57, 0.68), (0.57, 0.92), (0.87, 0.88))},
    "-narrow": {"size": (400, 528), "art": (90, 4, 220), "line": (50, 350), "box": (4, 258, 396, 520), "unit": 23.5,
                "aims": ((0.25, 0.4), (0.72, 0.2), (0.84, 0.6), (0.15, 0.92), (0.5, 0.95), (0.85, 0.95))},
}
ART_RATIO = 300 / 303

HEART = ("M12 21.5C5 16.5 1 12.6 1 7.6 1 4 3.7 1.2 7 1.2c2.1 0 3.8 1 5 2.8"
         "C13.2 2.2 14.9 1.2 17 1.2c3.3 0 6 2.8 6 6.4 0 5-4 8.9-11 13.9Z")
TILTS = (-7, 8, -5, 9, -10, 7)
GAP = 10             # between two hearts, so they never touch while floating
INSIDE_MIN = 13      # the smallest name written inside a heart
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


def measure(rows, unit):
    """[(heart size, name size, box width, box height)]. A name size of 0 puts the name beside the heart."""
    boxes = []
    for name, percent in rows:
        size = unit * math.sqrt(percent)
        inside = min(size * 0.2, size * 0.74 / (LETTER * len(name)))
        if inside >= INSIDE_MIN:
            boxes.append((size, inside, size, size))
        else:
            boxes.append((size, 0, size + 8 + max(len(name) * LETTER * 16, 36), max(size, 38)))
    return boxes


def place(boxes, box, aims):
    """The top left corner of each heart, at the free spot nearest its aim, or None when they do not fit."""
    left, top, right, bottom = box
    placed = []
    for i, (_, _, w, h) in enumerate(boxes):
        across, down = aims[i % len(aims)]
        aim = left + across * (right - left), top + down * (bottom - top)
        spots = [(x, y) for y in range(top, int(bottom - h) + 1, 4) for x in range(left, int(right - w) + 1, 4)
                 if all(x + w + GAP <= px or px + pw + GAP <= x or y + h + GAP <= py or py + ph + GAP <= y
                        for px, py, pw, ph in placed)]
        if not spots:
            return None
        x, y = min(spots, key=lambda spot: math.dist(aim, (spot[0] + w / 2, spot[1] + h / 2)))
        placed.append((x, y, w, h))
    return [(x, y) for x, y, _, _ in placed]


def render(rows, theme, shape, face, art, marks):
    c, s = THEMES[theme], SHAPES[shape]
    width, height = s["size"]
    unit = s["unit"]
    boxes = measure(rows, unit)
    while (spots := place(boxes, s["box"], s["aims"])) is None:
        unit *= 0.96
        boxes = measure(rows, unit)

    hearts = []
    for i, ((name, percent), (size, inside, _, h), (x, y)) in enumerate(zip(rows, boxes, spots)):
        colour = marks.get(name, c["muted"])
        share = f"{percent:.1f}%" if percent >= 0.1 else "&lt;0.1%"
        if inside:
            ink = ink_on(colour)
            middle, line = x + size / 2, y + size * 0.47
            small = max(inside * 0.6, 12)
            words = (f'<text x="{middle:.1f}" y="{line:.1f}" font-size="{inside:.1f}" fill="{ink}" text-anchor="middle">{escape(name)}</text>'
                     f'<text x="{middle:.1f}" y="{line + small * 1.25:.1f}" font-size="{small:.1f}" fill="{ink}" text-anchor="middle" class="share">{share}</text>')
        else:
            side, line = x + size + 8, y + h / 2
            words = (f'<text x="{side:.1f}" y="{line - 2:.1f}" font-size="16" fill="{c["text"]}">{escape(name)}</text>'
                     f'<text x="{side:.1f}" y="{line + 15:.1f}" font-size="14" fill="{c["muted"]}" class="share">{share}</text>')
        hearts.append(
            f'<g class="heart" style="animation-delay: {-0.7 * i:.1f}s">'
            f'<path transform="translate({x} {y + (h - size * 0.92) / 2:.1f}) rotate({TILTS[i % len(TILTS)]} {size / 2:.1f} {size / 2:.1f}) '
            f'scale({size / 24:.3f})" d="{HEART}" fill="{colour}"/>{words}</g>'
        )

    ax, ay, aw = s["art"]
    floor = ay + aw * ART_RATIO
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
<image href="{art}" x="{ax}" y="{ay}" width="{aw}" height="{aw * ART_RATIO:.1f}"/>
<path d="M{s["line"][0]} {floor:.1f}H{s["line"][1]}" stroke="{c["line"]}" stroke-width="2"/>
<text x="{sum(s["line"]) / 2:.0f}" y="{floor + 20:.1f}" font-size="14" fill="{c["muted"]}" text-anchor="middle" class="share">{CREDIT}</text>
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
    art = data_uri(ART, "image/gif")
    for theme in THEMES:
        for shape in SHAPES:
            (OUT / f"languages-{theme}{shape}.svg").write_text(render(rows, theme, shape, face, art, marks), encoding="utf-8")
    print(", ".join(f"{name} {percent:.1f}%" for name, percent in rows))


if __name__ == "__main__":
    main()
