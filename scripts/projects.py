#!/usr/bin/env python3
"""Draw the projects of the profile README, one picture each so each can be a link.

Reads the icons in assets/projects/icons and writes a dark and a light
picture per project in assets/projects. Run it after changing PROJECTS, then
add the project to the README. Only the Python standard library is used.
"""

from html import escape

from languages import OUT, THEMES, data_uri, font_face

# repository, name, use, icon file, the share of the tile its shape fills, and
# whether the tile is dark, which needs a rim to show on a dark page. An icon
# that is its own tile has no share
PROJECTS = [
    ("ficelle", "Ficelle", "Notes app", "ficelle.svg", 0.72, True),
    ("lapinette", "Lapinette", "Reminders app", "lapinette.png", None, False),
]

FOLDER = OUT / "projects"
KINDS = {".svg": "image/svg+xml", ".png": "image/png"}
TILES = {
    "dark": {"fill": "#1B1817", "rim": "#38312E"},
    "light": {"fill": "#0F0F10", "rim": "#2A2829"},
}

# three fit on a line of the README, with a space between them
WIDTH, HEIGHT = 272, 80
SIZE, RADIUS = 60, 14.4
LEFT, TOP = 2, 10


def render(name, use, icon, share, dark, theme, face):
    c, tile = THEMES[theme], TILES[theme]
    side = SIZE * (share or 1)
    inset = (SIZE - side) / 2
    path = FOLDER / "icons" / icon
    ground = f'<rect x="{LEFT}" y="{TOP}" width="{SIZE}" height="{SIZE}" rx="{RADIUS}" fill="{tile["fill"]}"/>' if share else ""
    rim = (f'<rect x="{LEFT + 0.5}" y="{TOP + 0.5}" width="{SIZE - 1}" height="{SIZE - 1}" rx="{RADIUS - 0.5}" '
           f'fill="none" stroke="{tile["rim"]}"/>') if dark else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="t">
<title id="t">{escape(name)}, {escape(use)}</title>
<style>
{face}
text {{ font-family: "Fredoka", system-ui, sans-serif; }}
.name {{ font-size: 20px; font-weight: 600; fill: {c["text"]}; }}
.use {{ font-size: 15px; font-weight: 500; fill: {c["muted"]}; }}
</style>
<clipPath id="tile"><rect x="{LEFT}" y="{TOP}" width="{SIZE}" height="{SIZE}" rx="{RADIUS}"/></clipPath>
{ground}<g clip-path="url(#tile)"><image href="{data_uri(path, KINDS[path.suffix])}" x="{LEFT + inset:.1f}" y="{TOP + inset:.1f}" width="{side:.1f}" height="{side:.1f}"/></g>{rim}
<text x="76" y="37" class="name">{escape(name)}</text>
<text x="76" y="58" class="use">{escape(use)}</text>
</svg>
'''


def main():
    face = font_face()
    for repo, name, use, icon, share, dark in PROJECTS:
        for theme in THEMES:
            (FOLDER / f"{repo}-{theme}.svg").write_text(render(name, use, icon, share, dark, theme, face), encoding="utf-8")
        print(name)


if __name__ == "__main__":
    main()
