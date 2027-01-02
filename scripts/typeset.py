"""Typeset the profile README as outlined SVGs and write README.md.

The page is one poster cut into full-width slices that touch each other, so each
title can be its own link while the fog runs behind all of them. Every slice comes
in a wide and a phone layout, each in black and white.

Setup:  pip install fonttools brotli uharfbuzz numpy pillow
        npm i @fontsource/jost @fontsource/shippori-antique
Usage:  python scripts/typeset.py <path to node_modules>
"""
import base64, glob, html, io, math, re, sys, urllib.request
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from fog import Fog

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "type"
# (text, page). The page color is painted into every slice and matches GitHub's own,
# so it is normally invisible. Some GitHub settings show a white page but ask for the
# dark images; then the profile reads as a dark poster instead of white on white.
MODES = {"light": ("#000000", "#FFFFFF"), "dark": ("#FFFFFF", "#0D1117")}
GAP = 0.2  # space between Japanese and Latin, in em


class Font:
    def __init__(self, path):
        f = TTFont(path)
        f.flavor = None
        b = io.BytesIO()
        f.save(b)
        self.tt, self.hb = f, hb.Font(hb.Face(b.getvalue()))
        self.cmap, self.order, self.glyphs = f.getBestCmap(), f.getGlyphOrder(), f.getGlyphSet()
        self.upem = f["head"].unitsPerEm


files = Path(sys.argv[1]) / "@fontsource"
JOST = {w: Font(files / f"jost/files/jost-latin-{w}-normal.woff2") for w in (400, 500)}
KANA = [Font(p) for p in sorted(glob.glob(str(files / "shippori-antique/files/*japanese-400-normal*.woff2")), key=len)]


# Shippori Antique has no arrow, so this one is drawn by hand (x, y in em, y up).
ARROW = [(0.1, 0.35), (0.78, 0.35), (0.6, 0.17), (0.65, 0.12), (0.91, 0.38),
         (0.65, 0.64), (0.6, 0.59), (0.78, 0.41), (0.1, 0.41)]


def is_jp(c):
    return ord(c) >= 0x2E80 or c in "—→"


def runs(text, weight):
    # Spaces at a Japanese/Latin boundary are replaced by GAP.
    text = "".join(
        c for i, c in enumerate(text)
        if not (c == " " and 0 < i < len(text) - 1 and is_jp(text[i - 1]) != is_jp(text[i + 1]))
    )
    out = []
    for c in text:
        jp = is_jp(c)
        if c == "→":
            out.append([None, c, jp])
            continue
        font = JOST[weight]
        if jp:
            font = next((f for f in KANA if ord(c) in f.cmap), None)
        if font is None or ord(c) not in font.cmap:
            raise SystemExit(f"no glyph for {c!r} in {text!r}")
        if out and out[-1][0] is font:
            out[-1][1] += c
        else:
            out.append([font, c, jp])
    return out


def draw(text, x, y, size, weight=400, track=0.0):
    paths, prev, first = [], None, True
    for font, chars, jp in runs(text, weight):
        if prev is not None and prev != jp:
            x += GAP * size
        prev = jp
        if font is None:
            paths.append("M" + "L".join(f"{x + a * size:.2f},{y - b * size:.2f}" for a, b in ARROW) + "Z")
            x += size
            continue
        k = size / font.upem
        buf = hb.Buffer()
        buf.add_str(chars)
        buf.guess_segment_properties()
        hb.shape(font.hb, buf, {"kern": True, "palt": jp})
        for g, p in zip(buf.glyph_infos, buf.glyph_positions):
            name = font.order[g.codepoint]
            if first:  # flush the ink, not the side bearing, to the left edge
                b = BoundsPen(font.glyphs)
                font.glyphs[name].draw(b)
                x -= (b.bounds[0] + p.x_offset) * k
                first = False
            pen = SVGPathPen(font.glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
            font.glyphs[name].draw(TransformPen(pen, (k, 0, 0, -k, x + p.x_offset * k, y)))
            paths.append(pen.getCommands())
            x += p.x_advance * k + (0.03 if jp else track) * size
    return "".join(paths), x


INTRO = [
    ("Engineering", "CTO at Rakbil.", "Backend, frontend, mobile, infrastructure."),
    ("Design", "Logos, motion, and characters.", "Web and graphics."),
    ("Music", "Originals, remixes, a cappella.", "And a soft spot for music theory."),
]
SOCIAL = [
    ("X", "https://x.com/music_shio"),
    ("YouTube", "https://www.youtube.com/@music_shio"),
    ("Instagram", "https://www.instagram.com/music_shio/"),
    ("Facebook", "https://www.facebook.com/musicshio"),
    ("Rakbil", "https://rakbil.com/"),
]
ICONS = [
    ("Languages", "ts,graphql,kotlin,dart,rust,py", "TypeScript, GraphQL, Kotlin, Dart, Rust, Python"),
    ("Frameworks & Libraries", "nestjs,nodejs,prisma,apollo,nextjs,vercel,react,flutter,jest",
     "NestJS, Node.js, Prisma, Apollo, Next.js, Vercel, React, Flutter, Jest"),
    ("Platforms & Databases", "aws,gcp,firebase,mysql,postgres,docker,kubernetes,terraform,linux,ubuntu",
     "AWS, Google Cloud, Firebase, MySQL, PostgreSQL, Docker, Kubernetes, Terraform, Linux, Ubuntu"),
    ("Tools", "github,githubactions", "GitHub, GitHub Actions"),
    ("Design", "ai,ps,pr,ae,blender,figma", "Illustrator, Photoshop, Premiere Pro, After Effects, Blender, Figma"),
]
NOTE = "https://note.com/music_shio/n/"
ZENN = "https://zenn.dev/music_shio/articles/"
ARTICLES = [
    ("Hackathon", [
        ("hackday-2019", NOTE + "n24d621d10eb5", "Hack Dayで三冠するためにやったこと", "Yahoo! JAPAN Hack Day 2019 参加記"),
        ("hackday-2021", NOTE + "n4d7fee947d2f", "Hack Dayで三冠したチームが|もう一度四冠するまでにやったこと", "Yahoo! JAPAN Hack Day 2021 参加記"),
        ("digital-hackday-2021", NOTE + "nee548f748eb3", "Hack Dayで三冠→四冠したチームが|もう一度優勝はできなかった", "Digital Hack Day 2021 参加記"),
    ]),
    ("Tech", [
        ("stamina-taro", ZENN + "5de4f35b726f0f", "すたみな太郎に行きたくなった時のために"),
        ("gke-cloud-sql", ZENN + "f2fb2e60e1ba15", "GKEからCloud SQLに接続"),
        ("homography", "https://qiita.com/music_shio/items/8db4a047f3e62ab0ca07", "射影変換って結局なにすればええんや"),
        ("firestore-crud", ZENN + "ddc46e0bb7bce0", "Firestore Node.js SDKの|CRUDをWrapして安全にする"),
    ]),
    ("Music Theory", [
        ("utonality", "https://youtu.be/aqEWus3q_mU", "UtonalityとNegative Harmonyに見る|下方倍音領域のクオリア"),
        ("xenrhythmic", "https://youtu.be/29T9H3LyvFo", "フレージング&ポリリズムの視点で考える|Xenrhythmicなグルーヴ分析"),
        ("harmonic-entropy", ZENN + "79f86f0c9c8e34", "DyadにおけるHarmonic Entropy"),
    ]),
]
ARTICLES.append(("Speculative Realism", [
    ("wrist-cut", NOTE + "nbd65ed983b10", "精神的リストカットと緩やかな自殺"),
    ("kotatsu", NOTE + "ne77c48c6f2d0", "炬燵、贖宥、猫とパンダ、|ナンセンス文学、（父性）"),
]))


COLUMNS = 60  # fog samples across the page; slices are cut on this grid
SNS_COLUMNS = (7, 13, 14, 14, 12)


def fetch_icons(icons):
    req = urllib.request.Request(f"https://skillicons.dev/icons?i={icons}", headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=30).read()
    w, h = re.search(rb'<svg width="([\d.]+)" height="([\d.]+)"', raw).groups()
    return raw, float(w) / float(h)


ICON_FILES = {}


class Layout:
    """Collects slices for one page width. Coordinates are local to each slice."""

    def __init__(self, name, width):
        self.name, self.w, self.cell = name, width, width // COLUMNS
        self.sp = name == "sp"
        self.pad = 2 * self.cell  # keeps text off the edge of the painted page
        self.y, self.slices = 0, []

    def add(self, name, height, items=(), images=(), x=0, w=None, advance=True):
        """items: (text, x, baseline, size, weight, underline)"""
        height = math.ceil(height / self.cell) * self.cell
        w = w or self.w
        body = ""
        for text, tx, ty, size, weight, line in items:
            d, end = draw(text, tx, ty, size, weight, -0.01 if size > 30 else 0.005)
            if end + self.pad > w:
                raise SystemExit(f"{self.name}/{name}: {text!r} is {end:.0f}px wide, only {w - self.pad}px available")
            body += f'<path d="{d}"/>'
            if line:
                body += f'<path d="M{tx} {ty + size * 0.25:.1f}H{end:.1f}v1H{tx}z"/>'
        body += "".join(images)
        self.slices.append((name, x, self.y, w, height, body))
        if advance:
            self.y += height

    def write(self):
        fog = Fog(COLUMNS, self.y // self.cell, self.cell)
        for mode, (ink, page) in MODES.items():
            for name, x, y, w, h, body in self.slices:
                back = fog.slice(x, y, w, h, ink, 0.065 if mode == "dark" else 0.05)
                for suffix, layer in (("", back), ("-still", "")):  # still: for reduced motion
                    (OUT / f"{name}-{self.name}-{mode}{suffix}.svg").write_text(
                        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
                        f'fill="{ink}"><path fill="{page}" d="M0 0H{w}V{h}H0z"/>{layer}'
                        f'<g transform="translate({self.pad})">{body}</g></svg>\n')


def icon_row(icons, x, y, size, room):
    """Returns the row as an <image>, shrunk to fit when it is wider than the room."""
    raw, ratio = ICON_FILES[icons]
    size = min(size, room / ratio)
    uri = base64.b64encode(raw).decode()
    return (f'<image x="{x:g}" y="{y:g}" width="{size * ratio:.2f}" height="{size:.2f}" preserveAspectRatio="xMinYMin" '
            f'href="data:image/svg+xml;base64,{uri}"/>'), size


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def build(L):
    sp = L.sp
    # Intro
    items = [("shio", 0, 104 if sp else 142, 104 if sp else 136, 500, False)]
    y, size, col = (156, 14, 82) if sp else (226, 22, 176)
    for a, b, c in INTRO:
        items += [(a, 0, y, size, 500, False), (b, col, y, size, 400, False),
                  (c, col, y + size * 1.4, size, 400, False)]
        y += size * 3.55
    L.add("intro", y - size * 0.6, items)
    # Social links
    x = 0
    for (t, _), n in zip(SOCIAL, SNS_COLUMNS):
        w = n * L.cell
        L.add("sns-" + slug(t), 48 if sp else 56, [(t, 0, 27 if sp else 30, 14.5 if sp else 20, 500, True)],
              x=x, w=w, advance=False)
        x += w
    L.y += L.slices[-1][4]
    # Tech stack
    big, small, icon = (32, 15, 36) if sp else (40, 17, 40)
    y = big * 1.7
    items, images = [("Tech Stack", 0, y, big, 500, False)], []
    y += big * 0.55
    for t, icons, _ in ICONS:
        y += small * 1.3
        items.append((t, 0, y, small, 400, False))
        y += small * 0.55
        left = 0
        if t == "Tools":
            tile = base64.b64encode((ROOT / "assets/claude.svg").read_bytes()).decode()
            images.append(f'<image y="{y:g}" width="{icon * 300 / 256:g}" height="{icon}" preserveAspectRatio="xMinYMin" '
                          f'href="data:image/svg+xml;base64,{tile}"/>')
            left = icon * 300 / 256
        image, used = icon_row(icons, left, y, icon, L.w - 2 * L.pad - left)
        images.append(image)
        y += used + small * 0.7
    L.add("tech", y, items, images)
    # Articles
    title, note, sub = (17, 13, 19) if sp else (18, 15, 21)
    for i, (t, links) in enumerate(ARTICLES):
        items, y = [], 0
        if i == 0:
            y = big * 1.7
            items.append(("Articles & Videos", 0, y, big, 500, False))
        y += sub * (1.9 if i else 2.0)
        items.append((t, 0, y, sub, 500, False))
        L.add("g-" + slug(t), y + sub * 0.5, items)
        for name, _, text, *rest in links:
            lines = text.split("|") if sp else [text.replace("|", "")]
            items, y = [], title * 1.35
            for line in lines:
                items.append((line, 0, y, title, 400, sp))
                y += title * 1.7
            if rest:
                y -= title * 0.3
                items.append((rest[0], 0, y, note, 400, False))
                y += note * 1.6
            L.add("a-" + name, y - title * 0.75, items)
    y = big * 1.7
    L.add("stats", y + big * 0.45, [("GitHub Stats", 0, y, big, 500, False)])
    L.write()


def picture(name, alt, share=100, url=""):
    # GitHub's stylesheet hides links ending in these fragments according to the theme
    # the reader picked. <picture> with prefers-color-scheme needs GitHub's script to
    # follow that setting, and it did not on iPhone, so <picture> only picks the layout.
    out, wide, still = [], "(min-width: 600px)", "(prefers-reduced-motion: reduce)"
    for mode in MODES:
        f = f"./assets/type/{name}"
        out.append(f'<a href="{url}#gh-{mode}-mode-only"><picture><source\n'
                   f'    media="{still} and {wide}" srcset="{f}-pc-{mode}-still.svg"><source\n'
                   f'    media="{still}" srcset="{f}-sp-{mode}-still.svg"><source\n'
                   f'    media="{wide}" srcset="{f}-pc-{mode}.svg"><img\n'
                   f'    src="{f}-sp-{mode}.svg" align="top" width="{share:.4g}%"\n'
                   f'    alt="{html.escape(alt)}"></picture></a>')
    return "<!--\n-->".join(out)


def stats_card():
    # Live numbers, drawn in the same type by https://github.com/musicshio/readme-stats
    out = []
    for mode in MODES:
        url = f"https://readme-stats-seven-iota.vercel.app/api/?username=musicshio&amp;theme={mode}"
        out.append(f'<a href="#gh-{mode}-mode-only"><picture><source\n'
                   f'    media="(min-width: 600px)" srcset="{url}&amp;layout=pc"><img\n'
                   f'    src="{url}&amp;layout=sp" align="top" width="100%"\n'
                   f'    alt="shio\'s GitHub stats"></picture></a>')
    return "<!--\n-->".join(out)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    for _, icons, _ in ICONS:
        ICON_FILES[icons] = fetch_icons(icons)
    build(Layout("pc", 840))
    build(Layout("sp", 360))

    # Whitespace between the slices would open gaps in the poster, so lines only
    # break inside tags and comments.
    out = [picture("intro", "shio. " + " ".join(f"{a}: {b} {c}" for a, b, c in INTRO))]
    for (t, url), n in zip(SOCIAL, SNS_COLUMNS):
        out.append(picture("sns-" + slug(t), t, n * 100 / COLUMNS, url))
    out.append(picture("tech", "Tech Stack. " + " ".join(
        f"{t}: {'Claude, ' if t == 'Tools' else ''}{alt}." for t, _, alt in ICONS)))
    for i, (t, links) in enumerate(ARTICLES):
        out.append(picture("g-" + slug(t), t if i else "Articles & Videos: " + t))
        for name, url, text, *rest in links:
            alt = text.replace("|", "") + (f" ——{rest[0]}" if rest else "")
            out.append(picture("a-" + name, alt, url=url))
    out.append(picture("stats", "GitHub Stats"))
    out.append(stats_card())
    (ROOT / "README.md").write_text(
        "<p><!--\n-->" + "<!--\n-->".join(out) + "</p>\n")


main()
