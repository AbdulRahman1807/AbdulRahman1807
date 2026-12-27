"""Generates every SVG in ../assets.

All text is converted to Fira Code glyph outlines, so the images render the
same on every OS without depending on installed fonts.

    python3 scripts/build.py
"""
import math
import random
from pathlib import Path

from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
FONT_DIR = Path.home() / "Library" / "Fonts"

# Base palettes per GitHub theme. INK is the page background (GitHub's own), used only to
# knock out shapes behind others.
THEMES = {
    "dark": dict(INK="#0D1117", LINE="#30363D", BONE="#EDEAE3", MUTED="#8C8C94", DIM="#5A5F69",
                 PORTRAIT=["#4A4741", "#7C776F", "#B5B0A6", "#EDEAE3"], PANEL="#161B22"),
    "light": dict(INK="#FFFFFF", LINE="#D1D9E0", BONE="#1F2328", MUTED="#59636E", DIM="#8C959F",
                  PORTRAIT=["#C4BFB6", "#8F8A81", "#57534D", "#1F2328"], PANEL="#F6F8FA"),
}
# Accent schemes override the base palette per theme. HUE is the ramp used in the hospital card.
ACCENTS = {
    "orange": {
        "dark": dict(SIGNAL="#FF5A1F", HUE=("#EDEAE3", "#F3C8A8", "#F8A57A", "#FB8150")),
        "light": dict(SIGNAL="#FF5A1F", HUE=("#1F2328", "#B5542A", "#D9541F", "#F0561E")),
    },
    "chartreuse": {
        "dark": dict(SIGNAL="#D4FF00", BONE="#EDEDE8", MUTED="#8E8E8A", DIM="#5C5C58",
                     PORTRAIT=["#464644", "#787874", "#B4B4AE", "#EDEDE8"],
                     HUE=("#EDEDE8", "#E4F5A8", "#DCFA6A", "#D8FD33")),
        "light": dict(SIGNAL="#86AD00", PORTRAIT=["#C2C2BC", "#8C8C86", "#545450", "#1F2328"],
                      HUE=("#1F2328", "#4F6600", "#6C8C00", "#7DA100")),
    },
}
ACCENT = "chartreuse"
THEME = "dark"


def set_theme(name, accent=None):
    global THEME, ACCENT, INK, LINE, BONE, MUTED, DIM, PORTRAIT, HUE, SIGNAL, PANEL
    THEME, ACCENT = name, accent or ACCENT
    t = {**THEMES[name], **ACCENTS[ACCENT][name]}
    INK, LINE, BONE, MUTED, DIM = t["INK"], t["LINE"], t["BONE"], t["MUTED"], t["DIM"]
    PORTRAIT, HUE, SIGNAL, PANEL = t["PORTRAIT"], t["HUE"], t["SIGNAL"], t["PANEL"]


set_theme("dark")

random.seed(7)


# ── fonts ──────────────────────────────────────────────────────────────
class Face:
    def __init__(self, weight, prefix):
        f = TTFont(FONT_DIR / f"FiraCode-{weight}.ttf")
        self.gs, self.cmap, self.hmtx = f.getGlyphSet(), f.getBestCmap(), f["hmtx"]
        self.upm, self.cap, self.prefix = f["head"].unitsPerEm, f["OS/2"].sCapHeight, prefix

    def name(self, ch):
        return self.cmap[ord(ch)]

    def adv(self, ch):
        return self.hmtx[self.name(ch)][0]

    def d(self, ch):
        pen = SVGPathPen(self.gs)
        self.gs[self.name(ch)].draw(pen)
        return pen.getCommands()

    def inside(self, ch, x, y):
        pen = PointInsidePen(self.gs, (x, y))
        self.gs[self.name(ch)].draw(pen)
        return pen.getResult()


FACES = {"R": Face("Regular", "r"), "M": Face("Medium", "m"), "B": Face("Bold", "b"), "L": Face("Light", "l")}


def text_width(s, size, face="R", ls=0.0):
    F = FACES[face]
    return sum(F.adv(c) for c in s) * size / F.upm + ls * (len(s) - 1)


# ── svg document ───────────────────────────────────────────────────────
class SVG:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.glyphs, self.defs, self.css, self.body = {}, [], [], []

    def glyph(self, face, ch):
        F = FACES[face]
        gid = f"{F.prefix}{ord(ch):x}"
        if gid not in self.glyphs:
            self.glyphs[gid] = F.d(ch)
        return gid

    def text(self, s, x, y, size, face="R", fill=None, anchor="start", ls=0.0, attrs="", wrap=None):
        """Returns (markup, width). `wrap(i, ch, use_markup, char_x)` can wrap each glyph."""
        F = FACES[face]
        fill = fill or BONE
        k = size / F.upm
        w = text_width(s, size, face, ls)
        x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
        parts, cx = [], x
        for i, ch in enumerate(s):
            if ch != " ":
                use = f'<use href="#{self.glyph(face, ch)}" transform="translate({cx:.2f} {y:.2f}) scale({k:.5f} {-k:.5f})"/>'
                parts.append(wrap(i, ch, use, cx) if wrap else use)
            cx += F.adv(ch) * k + ls
        return f'<g fill="{fill}"{attrs}>{"".join(parts)}</g>', w

    def add(self, *m):
        self.body.extend(m)

    def render(self, name, label):
        glyphs = "".join(f'<path id="{k}" d="{v}"/>' for k, v in self.glyphs.items())
        css = "\n".join(self.css) + "\n@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{label}">'
            f"<title>{label}</title><style>{css}</style>"
            f'<defs>{glyphs}{"".join(self.defs)}</defs>{"".join(self.body)}</svg>'
        )
        name = name.replace(".svg", f"-{THEME}.svg")
        (OUT / name).write_text(svg)
        print(f"{name:28s} {len(svg) / 1024:6.1f} KB")


def panel(s, rx=12):
    """Hairline outline on a transparent background, like GitHub's own cards."""
    s.add(f'<rect x=".5" y=".5" width="{s.w - 1}" height="{s.h - 1}" rx="{rx}" fill="none" stroke="{LINE}"/>')


def edge_fade(s, mid="m", w=None, h=None, inset=0.1):
    """Mask that fades content out at the left and right edges."""
    w, h = w or s.w, h or s.h
    s.defs.append(f'<linearGradient id="{mid}g"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="{inset}" stop-color="#fff"/>'
                  f'<stop offset="{1 - inset}" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                  f'<mask id="{mid}"><rect width="{w}" height="{h}" fill="url(#{mid}g)"/></mask>')


# ── hero ───────────────────────────────────────────────────────────────
def ascii_portrait(cols, rows):
    """Returns a rows×cols grid of (ramp_index or None) from the avatar and its subject mask."""
    from PIL import Image, ImageFilter, ImageOps
    import numpy as np
    src = ROOT / "scripts" / "src"
    img = Image.open(src / "pfp.png").convert("L").filter(ImageFilter.UnsharpMask(3, 160, 2))
    img = ImageOps.autocontrast(img, cutoff=1)
    lum = np.asarray(img.resize((cols, rows), Image.BOX), dtype=float) / 255
    mask = np.asarray(Image.open(src / "pfp-mask.png").convert("L").resize((cols, rows), Image.BOX), dtype=float) / 255
    inside = mask > 0.5
    lo, hi = np.percentile(lum[inside], [3, 99])
    v = np.clip((lum - lo) / (hi - lo), 0, 1) ** 1.25
    return v, inside


def mask_spans(w, h):
    """Row spans of the subject mask sampled on a w×h grid."""
    from PIL import Image
    import numpy as np
    m = np.asarray(Image.open(ROOT / "scripts" / "src" / "pfp-mask.png").convert("L").resize((w, h), Image.BILINEAR)) > 127
    out = []
    for r in range(h):
        c = 0
        while c < w:
            if m[r, c]:
                c0 = c
                while c < w and m[r, c]:
                    c += 1
                out.append((r, c0, c))
            c += 1
    return out


def hero():
    s = SVG(900, 620)
    W, H = s.w, s.h
    s.defs.append(f'<radialGradient id="gfade" cx="450" cy="330" r="430" gradientUnits="userSpaceOnUse"><stop offset=".3" stop-color="#fff"/>'
                  f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient><mask id="gm"><rect width="{W}" height="{H}" fill="url(#gfade)"/></mask>'
                  f'<radialGradient id="halo" cx="450" cy="380" r="330" gradientUnits="userSpaceOnUse">'
                  f'<stop offset="0" stop-color="{SIGNAL}" stop-opacity=".22"/><stop offset=".55" stop-color="{SIGNAL}" stop-opacity=".06"/>'
                  f'<stop offset="1" stop-color="{SIGNAL}" stop-opacity="0"/></radialGradient>'
                  f'<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="{LINE}" stroke-width=".6"/></pattern>')
    s.add('<g>',
          f'<rect width="{W}" height="{H}" fill="url(#grid)" opacity=".7" mask="url(#gm)"/>',
          f'<rect width="{W}" height="{H}" fill="url(#halo)"><animate attributeName="opacity" values=".7;1;.7" dur="5s" repeatCount="indefinite"/></rect>')

    # giant type, behind the portrait
    size = 218
    F = FACES["B"]
    k = size / F.upm
    lines = [("ABDUL", 40, 258, "start", BONE, "dA"), ("RAHMAN", W - 40, 470, "end", SIGNAL, "dB")]
    s.css.append("@keyframes rise{from{transform:translateY(240px)}}"
                 "@keyframes dA{50%{transform:translateX(-10px)}}@keyframes dB{50%{transform:translateX(10px)}}"
                 ".dA{animation:dA 9s ease-in-out infinite}.dB{animation:dB 9s ease-in-out infinite}")
    back, front = [], []
    for li, (word, x, base, anchor, col, drift) in enumerate(lines):
        top = base - F.cap * k
        s.defs.append(f'<clipPath id="ln{li}"><rect x="0" y="{top - 6:.0f}" width="{W}" height="{base - top + 12:.0f}"/></clipPath>')

        def wrap(i, ch, u, cx, li=li):
            return f'<g style="animation:rise 1.1s {0.15 + li * 0.25 + i * 0.07:.2f}s cubic-bezier(.16,1,.3,1) both">{u}</g>'

        m, _ = s.text(word, x, base, size, "B", col, anchor, wrap=wrap)
        back.append(f'<g clip-path="url(#ln{li})"><g class="{drift}">{m}</g></g>')
        o, _ = s.text(word, x, base, size, "B", "none", anchor, wrap=wrap,
                      attrs=f' stroke="{col}" stroke-opacity=".6" stroke-width="{1.2 / k:.1f}"')
        front.append(f'<g clip-path="url(#ln{li})"><g class="{drift}">{o}</g></g>')
    s.add(*back)

    # ascii portrait
    cols, rows = 100, 59
    fs = 9.0
    R = FACES["R"]
    cw, lh = R.adv("a") * fs / R.upm, 9.4
    pw, ph = cols * cw, rows * lh
    px, py = 450 - pw / 2, H - ph + 6
    ramp = ".:-=+*#%@"
    kk = fs / R.upm
    for i, ch in enumerate(ramp):
        s.defs.append(f'<path id="a{i}" transform="scale({kk:.5f} {-kk:.5f})" d="{R.d(ch)}"/>')
    v, inside = ascii_portrait(cols, rows)
    tiers = list(zip(PORTRAIT, (0.0, 0.3, 0.52, 0.74))) + [(SIGNAL, 9)]
    for t, (col, _) in enumerate(tiers):
        s.defs.append(f'<linearGradient id="sc{t}" gradientUnits="userSpaceOnUse" x1="0" y1="-160" x2="0" y2="-40">'
                      f'<stop offset="0" stop-color="{col}"/><stop offset=".5" stop-color="{SIGNAL}"/><stop offset="1" stop-color="{col}"/>'
                      f'<animate attributeName="y1" values="{py - 160:.0f};{H + 40};{H + 40}" keyTimes="0;.55;1" dur="6s" begin="3s" repeatCount="indefinite"/>'
                      f'<animate attributeName="y2" values="{py - 40:.0f};{H + 160};{H + 160}" keyTimes="0;.55;1" dur="6s" begin="3s" repeatCount="indefinite"/></linearGradient>')
    s.defs.append(f'<linearGradient id="fadeG" x1="0" y1="0" x2="0" y2="1"><stop offset=".8" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                  f'<mask id="pfade"><rect x="0" y="{py:.0f}" width="{W}" height="{H - py:.0f}" fill="url(#fadeG)"/></mask>')
    s.css.append("@keyframes rv{from{opacity:0;transform:translateX(var(--j))}}"
                 "@keyframes nz{0%{opacity:0}15%{opacity:1}100%{opacity:0}}"
                 ".rv{animation:rv .55s cubic-bezier(.16,1,.3,1) both}.nz{opacity:0;animation:nz .7s linear both}"
                 "@keyframes float{50%{transform:translateY(-5px)}}.fl{animation:float 6s ease-in-out 2.6s infinite}")
    rnd = random.Random(11)
    occl, real_rows, noise_rows = [], [], []
    for r in range(rows):
        y = py + r * lh
        per_tier = [[] for _ in tiers]
        noise = []
        for c in range(cols):
            if not inside[r, c]:
                continue
            val = v[r, c]
            edge = not all(inside[rr, cc] for rr in (r - 1, r, r + 1) for cc in (c - 1, c, c + 1)
                           if 0 <= rr < rows and 0 <= cc < cols)
            if val < 0.13 and not edge:
                continue
            idx = min(int(val * len(ramp)), len(ramp) - 1)
            t = max(i for i, (_, th) in enumerate(tiers[:-1]) if val >= th)
            if not all(inside[rr, cc] for rr in (r - 1, r, r + 1) for cc in (c - 1, c, c + 1)
                       if 0 <= rr < rows and 0 <= cc < cols):
                t, idx = len(tiers) - 1, max(idx, 4)
            per_tier[t].append(f'<use href="#a{idx}" x="{c * cw:.1f}"/>')
            if rnd.random() < 0.55:
                noise.append(f'<use href="#a{rnd.randrange(len(ramp))}" x="{c * cw:.1f}"/>')
        if not any(per_tier):
            continue
        d = 0.9 + r * 0.032 + rnd.random() * 0.12
        body = "".join(f'<g fill="url(#sc{t})">{"".join(p)}</g>' for t, p in enumerate(per_tier) if p)
        real_rows.append(f'<g transform="translate({px:.1f} {y:.1f})"><g class="rv" style="--j:{rnd.choice([-1, 1]) * rnd.uniform(8, 36):.0f}px;animation-delay:{d:.2f}s">{body}</g></g>')
        noise_rows.append(f'<g transform="translate({px:.1f} {y:.1f})" fill="{SIGNAL}"><g class="nz" style="animation-delay:{d - 0.35:.2f}s">{"".join(noise)}</g></g>')
    g = 3.0
    for r, c0, c1 in mask_spans(int(pw / g), int(ph / g)):
        occl.append(f"M{px + c0 * g:.0f} {py - lh + r * g:.0f}h{(c1 - c0) * g:.0f}v{g:.0f}h{-(c1 - c0) * g:.0f}z")
    s.add(f'<g mask="url(#pfade)"><g class="fl">'
          f'<path d="{"".join(occl)}" fill="{INK}" class="rv" style="--j:0px;animation-delay:.85s"/>'
          f'{"".join(noise_rows)}{"".join(real_rows)}</g></g>')
    s.add(*front)

    # product callouts
    def at(sx, sy):  # source-image pixel (460×460) → hero coordinates
        return px + sx / 460 * pw, py + sy / 460 * ph - lh / 2

    callouts = [
        ("01", "AGENTIC SYSTEMS", at(300, 118), (860, 296), "end", 3.0),
        ("02", "DATA PIPELINES", at(60, 330), (40, 560), "start", 3.3),
        ("03", "APPLIED ML", at(330, 300), (860, 560), "end", 3.6),
    ]
    s.css.append("@keyframes dr{from{stroke-dashoffset:var(--L)}}@keyframes fi{from{opacity:0}}")
    for num, label, (ax, ay), (lx, ly), anchor, t0 in callouts:
        ex = lx if anchor == "start" else lx
        elbow = (ax + (ex - ax) * 0.35, ly - 14) if ly > ay else (ax + (ex - ax) * 0.25, ly - 14)
        pts = [(ax, ay), elbow, (ex, ly - 14)]
        L = sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(2))
        s.add(f'<path d="M{pts[0][0]:.1f} {pts[0][1]:.1f}L{pts[1][0]:.1f} {pts[1][1]:.1f}L{pts[2][0]:.1f} {pts[2][1]:.1f}" fill="none" stroke="{BONE}" stroke-opacity=".55" '
              f'stroke-dasharray="{L:.0f}" style="--L:{L:.0f};animation:dr .9s {t0:.1f}s cubic-bezier(.65,0,.35,1) both"/>'
              f'<g style="animation:fi .3s {t0:.1f}s both"><circle cx="{ax:.1f}" cy="{ay:.1f}" r="3.2" fill="{SIGNAL}"/>'
              f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="4" fill="none" stroke="{SIGNAL}"><animate attributeName="r" values="4;14" dur="2s" repeatCount="indefinite"/>'
              f'<animate attributeName="opacity" values="1;0" dur="2s" repeatCount="indefinite"/></circle></g>')
        n, nw = s.text(num, ex, ly + 4, 11, "M", SIGNAL, anchor)
        lab_x = ex + nw + 10 if anchor == "start" else ex
        lab, lw = s.text(label, lab_x, ly + 4, 11, "M", BONE, anchor, ls=2)
        if anchor == "end":
            n, _ = s.text(num, ex - lw - 10, ly + 4, 11, "M", SIGNAL, "end")
        s.add(f'<g style="animation:fi .5s {t0 + 0.7:.1f}s both">{n}{lab}</g>')

    # HUD
    s.css.append(".hud{animation:fi .8s .2s both}")
    tl, _ = s.text("AR—1807", 40, 48, 11, "B", BONE, ls=2)
    tm, _ = s.text("AI & DATA ENGINEER", 450, 48, 11, "M", MUTED, "middle", ls=2)
    tr, _ = s.text("INDIA · 2026", W - 40, 48, 11, "M", MUTED, "end", ls=2)
    s.add(f'<g class="hud">{tl}{tm}{tr}<path d="M40 62.5H{W - 40}" stroke="{LINE}"/></g>')
    s.add("</g>")
    s.render("hero.svg", "Abdul Rahman — AI and data engineer")


# ── section headers (light + dark) ─────────────────────────────────────
def header(idx, label, slug, total="06"):
    s = SVG(900, 88)
    s.css.append("@keyframes draw{from{transform:scaleX(0)}}.ln{transform-origin:0 0;animation:draw 1.4s cubic-bezier(.16,1,.3,1) .2s both}"
                 "@keyframes rise{from{opacity:0;transform:translateY(14px)}}")
    F = FACES["B"]
    size = 60
    k = size / F.upm
    num, nw = s.text(idx, 0, 70, size, "B", "none", attrs=f' stroke="{SIGNAL}" stroke-width="{1.3 / k:.1f}"',
                     wrap=lambda i, ch, u, x: f'<g style="animation:rise .7s {0.1 + i * 0.08:.2f}s cubic-bezier(.16,1,.3,1) both">{u}</g>')
    lab, lw = s.text(label, nw + 22, 68, 15, "B", BONE, ls=3.5,
                     wrap=lambda i, ch, u, x: f'<g style="animation:rise .6s {0.25 + i * 0.03:.2f}s cubic-bezier(.16,1,.3,1) both">{u}</g>')
    meta, mw = s.text(f"{idx} / {total}", 900, 68, 10, "M", DIM, "end", ls=2)
    lx = nw + 22 + lw + 24
    rx = 900 - mw - 20
    s.add(num, lab, meta,
          f'<rect class="ln" x="{lx:.1f}" y="63" width="{rx - lx:.1f}" height="1" fill="{LINE}"/>',
          f'<rect x="{lx:.1f}" y="60.5" width="6" height="6" fill="{SIGNAL}"><animate attributeName="x" values="{lx:.1f};{rx - 6:.1f};{lx:.1f}" dur="9s" repeatCount="indefinite" calcMode="spline" keySplines=".6 0 .4 1;.6 0 .4 1"/></rect>')
    s.render(f"h-{slug}.svg", f"{idx} {label}")


# ── terminal intro ─────────────────────────────────────────────────────
def terminal():
    lines = [
        ("$", "whoami"),
        ("", "abdul rahman. ai & data engineer, india."),
        ("$", "cat what-i-build.txt"),
        ("→", "agents that show their evidence and leave the risky calls to a person"),
        ("→", "data pipelines that hold up on messy, real-world data"),
        ("→", "models compared with real statistics, not a single lucky score"),
        ("$", ""),
    ]
    s = SVG(900, 290)
    panel(s)
    s.add(f'<path d="M1 46.5H899" stroke="{LINE}"/>')
    for i, c in enumerate((DIM, DIM, SIGNAL)):
        s.add(f'<circle cx="{28 + i * 18}" cy="23.5" r="5" fill="{c}"/>')
    t, _ = s.text("zsh — ~/abdulrahman1807", 450, 28, 11.5, "R", DIM, "middle")
    s.add(t)
    s.css.append("@keyframes on{from{opacity:0}to{opacity:1}}.k{animation:on .01s both}")
    fs, cw = 14.5, text_width("a", 14.5)
    clock = 0.6
    for li, (sym, body) in enumerate(lines):
        y = 88 + li * 28
        x = 34
        if sym:
            m, _ = s.text(sym, x, y, fs, "B", SIGNAL if sym == "$" else MUTED,
                          attrs=f' class="k" style="animation-delay:{clock:.2f}s"')
            s.add(m)
            x += cw * 2
        typed = sym == "$"
        color = BONE if typed or sym == "" else BONE
        if sym == "→":
            color = BONE
        if sym == "":
            color = MUTED
        start = clock
        speed = 0.045 if typed else 0.012

        def wrap(i, ch, u, cx, start=start, speed=speed):
            return f'<g class="k" style="animation-delay:{start + i * speed:.3f}s">{u}</g>'

        m, w = s.text(body, x, y, fs, "M" if typed else "R", color, wrap=wrap)
        s.add(m)
        end = start + len(body) * speed
        if li == len(lines) - 1:
            s.add(f'<rect x="{x:.1f}" y="{y - 12.5:.1f}" width="9" height="17" fill="{SIGNAL}" class="k cur" '
                  f'style="animation:on .01s {end:.2f}s both,blink 1s steps(1) {end:.2f}s infinite"/>')
        elif typed and body:
            xs = ";".join(f"{x + j * cw:.1f}" for j in range(len(body) + 1))
            s.add(f'<rect y="{y - 12.5:.1f}" width="9" height="17" fill="{SIGNAL}" x="{x:.1f}" opacity="0">'
                  f'<animate attributeName="x" values="{xs}" calcMode="discrete" begin="{start:.2f}s" dur="{end - start + 0.001:.3f}s" fill="freeze"/>'
                  f'<set attributeName="opacity" to="1" begin="{start:.2f}s" dur="{end - start + 0.35:.2f}s"/></rect>')
        clock = end + (0.45 if typed else 0.18)
    s.css.append("@keyframes blink{50%{opacity:0}}")
    s.render("terminal.svg", "whoami: Abdul Rahman, AI and data engineer")


# ── project cards ──────────────────────────────────────────────────────
def card(idx, title, desc, metric, tags, viz, slug):
    s = SVG(440, 270)
    panel(s, 14)
    s.css.append("@keyframes up{from{opacity:0;transform:translateY(6px)}}.u{animation:up .7s cubic-bezier(.16,1,.3,1) both}")
    n, nw = s.text(idx, 26, 40, 11, "M", SIGNAL)
    arrow, _ = s.text("↗", 414, 42, 15, "M", DIM, "end")
    t, _ = s.text(title, 26, 70, 20, "B", BONE)
    s.add(n, arrow, f'<g class="u" style="animation-delay:.1s">{t}</g>')
    for i, line in enumerate(desc):
        d, _ = s.text(line, 26, 94 + i * 18, 11.5, "R", MUTED)
        s.add(f'<g class="u" style="animation-delay:{0.2 + i * 0.08:.2f}s">{d}</g>')
    s.add(f'<path d="M26 {132 + 18 * (len(desc) - 2)}.5H414" stroke="{LINE}" stroke-dasharray="2 4"/>')
    viz(s, 26, 150, 388, 62)
    s.add(f'<path d="M26 220.5H414" stroke="{LINE}"/>')
    m, _ = s.text(metric, 26, 242, 11.5, "M", SIGNAL)
    tg, _ = s.text("  ·  ".join(tags), 26, 259, 10, "R", DIM)
    s.add(m, tg)
    s.render(f"p-{slug}.svg", title)


def viz_orca(s, x, y, w, h):
    cx, cy = x + 32, y + 30
    rings = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{LINE}"/>' for r in (10, 20, 30))
    s.defs.append(f'<linearGradient id="sweep" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{SIGNAL}" stop-opacity="0"/>'
                  f'<stop offset="1" stop-color="{SIGNAL}" stop-opacity=".55"/></linearGradient>')
    a = math.radians(50)
    wedge = (f'<path d="M{cx} {cy}L{cx + 30} {cy}A30 30 0 0 0 {cx + 30 * math.cos(a):.2f} {cy - 30 * math.sin(a):.2f}Z" fill="url(#sweep)"/>'
             f'<path d="M{cx} {cy}H{cx + 30}" stroke="{SIGNAL}" stroke-width="1.2"/>')
    s.add(rings, f'<g>{wedge}<animateTransform attributeName="transform" type="rotate" from="360 {cx} {cy}" to="0 {cx} {cy}" dur="3s" repeatCount="indefinite"/></g>')
    for bx, by, b in ((cx + 14, cy - 17, 0.4), (cx - 21, cy + 8, 1.6), (cx + 8, cy + 22, 2.3)):
        s.add(f'<circle cx="{bx}" cy="{by}" r="2" fill="{BONE}" opacity="0"><animate attributeName="opacity" values="0;1;0" dur="3s" begin="{b}s" repeatCount="indefinite"/></circle>')
    labels = ["PLAN", "FIND", "GEO", "RISK", "REPORT"]
    x0, x1 = x + 96, x + w - 14
    ny = y + 24
    s.add(f'<path d="M{x0} {ny}H{x1}" stroke="{LINE}" stroke-width="1.5"/>')
    dur = 4.0
    for i, lab in enumerate(labels):
        nx = x0 + i * (x1 - x0) / 4
        t0 = i / 5
        s.add(f'<circle cx="{nx:.1f}" cy="{ny}" r="5" fill="{INK}" stroke="{DIM}" stroke-width="1.5">'
              f'<animate attributeName="stroke" values="{DIM};{SIGNAL};{DIM}" keyTimes="0;{max(t0, .001):.3f};1" dur="{dur}s" repeatCount="indefinite" calcMode="discrete"/></circle>')
        t, _ = s.text(lab, nx, ny + 26, 9.5, "M", MUTED, "middle", ls=1)
        s.add(t)
    s.add(f'<circle r="3" fill="{SIGNAL}"><animateMotion path="M{x0} {ny}H{x1 + 60}" dur="{dur}s" repeatCount="indefinite"/></circle>')


def viz_wdig(s, x, y, w, h):
    steps = [("PUTAWAY", "ok"), ("MOVED", "gap"), ("PICK", "fail"), ("TRACE", "ok"), ("HUMAN", "ok")]
    ny = y + 22
    xs = [x + 18 + i * (w - 36) / 4 for i in range(5)]
    for i in range(4):
        if i == 0:
            s.add(f'<path d="M{xs[0]:.1f} {ny}H{xs[1]:.1f}" stroke="{SIGNAL}" stroke-width="1.5" stroke-dasharray="3 4">'
                  f'<animate attributeName="stroke-dashoffset" values="14;0" dur=".8s" repeatCount="indefinite"/></path>')
        else:
            s.add(f'<path d="M{xs[i]:.1f} {ny}H{xs[i + 1]:.1f}" stroke="{DIM}" stroke-width="1.5"/>')
    for i, (lab, kind) in enumerate(steps):
        X = xs[i]
        if kind == "fail":
            s.add(f'<circle cx="{X:.1f}" cy="{ny}" r="9" fill="none" stroke="{SIGNAL}"><animate attributeName="r" values="5;13" dur="1.6s" repeatCount="indefinite"/>'
                  f'<animate attributeName="opacity" values="1;0" dur="1.6s" repeatCount="indefinite"/></circle>')
            m, _ = s.text("×", X, ny + 4.5, 13, "B", SIGNAL, "middle")
            s.add(f'<circle cx="{X:.1f}" cy="{ny}" r="7" fill="{INK}" stroke="{SIGNAL}" stroke-width="1.5"/>', m)
        elif kind == "gap":
            m, _ = s.text("?", X, ny + 4.5, 12, "B", SIGNAL, "middle")
            s.add(f'<circle cx="{X:.1f}" cy="{ny}" r="7" fill="{INK}" stroke="{SIGNAL}" stroke-width="1.5" stroke-dasharray="2 2.4"/>', m)
        else:
            fill = SIGNAL if lab == "HUMAN" else INK
            s.add(f'<circle cx="{X:.1f}" cy="{ny}" r="6" fill="{fill}" stroke="{BONE if lab != "HUMAN" else SIGNAL}" stroke-width="1.5"/>')
        t, _ = s.text(lab, X, ny + 28, 9.5, "M", MUTED, "middle", ls=1)
        s.add(t)
    # tracer: a magnifier ring travelling back along the trail from TRACE to PUTAWAY and returning
    s.add(f'<circle r="11" fill="none" stroke="{BONE}" stroke-opacity=".7"><animateMotion path="M{xs[3]:.1f} {ny}H{xs[0]:.1f}H{xs[3]:.1f}" dur="5s" repeatCount="indefinite" '
          f'calcMode="spline" keyTimes="0;.5;1" keyPoints="0;.5;1" keySplines=".6 0 .4 1;.6 0 .4 1"/></circle>')


def viz_rst5(s, x, y, w, h):
    # csv rows
    for i in range(4):
        s.add(f'<rect x="{x}" y="{y + 6 + i * 11}" width="54" height="6" rx="1" fill="{DIM}" opacity="{0.9 - i * 0.15:.2f}"/>')
    c, _ = s.text("CSV", x + 27, y + 62, 9.5, "M", MUTED, "middle", ls=1)
    # kafka log
    kx = x + 120
    s.defs.append(f'<clipPath id="log"><rect x="{kx}" y="{y + 12}" width="110" height="18"/></clipPath>')
    cells = "".join(f'<rect x="{kx + i * 14}" y="{y + 14}" width="11" height="14" rx="1.5" fill="none" stroke="{DIM}"/>' for i in range(10))
    s.add(f'<g clip-path="url(#log)"><g>{cells}<animateTransform attributeName="transform" type="translate" values="0 0;-14 0" dur=".7s" repeatCount="indefinite"/></g></g>'
          f'<rect x="{kx - .5}" y="{y + 11.5}" width="111" height="19" rx="3" fill="none" stroke="{LINE}"/>')
    k, _ = s.text("KAFKA", kx + 55, y + 62, 9.5, "M", MUTED, "middle", ls=1)
    # graph
    gx, gy = x + w - 70, y + 24
    nodes = [(0, 0), (-38, -12), (-30, 18), (22, -16), (34, 10), (8, 26), (-6, -24)]
    edges = [(0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (2, 5)]
    for j, (a, b) in enumerate(edges):
        (ax, ay), (bx, by) = nodes[a], nodes[b]
        L = math.hypot(bx - ax, by - ay)
        s.add(f'<path d="M{gx + ax} {gy + ay}L{gx + bx} {gy + by}" stroke="{DIM}" stroke-dasharray="{L:.1f}" stroke-dashoffset="{L:.1f}">'
              f'<animate attributeName="stroke-dashoffset" values="{L:.1f};0;0;{L:.1f}" keyTimes="0;.3;.85;1" dur="6s" begin="{j * 0.25:.2f}s" repeatCount="indefinite"/></path>')
    for j, (a, b) in enumerate(nodes):
        r = 4.5 if j == 0 else 3
        s.add(f'<circle cx="{gx + a}" cy="{gy + b}" r="{r}" fill="{SIGNAL if j == 0 else BONE}"/>')
    g, _ = s.text("NEO4J", gx, y + 62, 9.5, "M", MUTED, "middle", ls=1)
    s.add(c, k, g)
    path = f"M{x + 56} {y + 21}H{kx + 110}L{gx - 4} {gy}"
    for i in range(4):
        s.add(f'<rect x="-2.5" y="-2.5" width="5" height="5" fill="{SIGNAL}"><animateMotion path="{path}" dur="2.4s" begin="{i * 0.6}s" repeatCount="indefinite"/></rect>')


def viz_inquire(s, x, y, w, h):
    pairs = [("who are our top 5 customers?", "SELECT name, SUM(total) ... LIMIT 5"),
             ("revenue by region last quarter", "SELECT region, SUM(amount) ... GROUP BY 1")]
    T = 10
    s.defs.append(f'<clipPath id="iq"><rect x="{x}" y="{y - 4}" width="{w}" height="50"/></clipPath>')
    for p, (q, sql) in enumerate(pairs):
        a0 = p * 50
        s.css.append(f"@keyframes ph{p}{{0%,{a0}%{{opacity:0}}{a0 + 2}%,{a0 + 46}%{{opacity:1}}{a0 + 49}%,100%{{opacity:0}}}}"
                     f".ph{p}{{animation:ph{p} {T}s infinite}}")
        qm, qw = s.text(q, x + 18, y + 12, 11.5, "R", BONE)
        sm, sw = s.text(sql, x + 18, y + 40, 11, "M", SIGNAL)
        cover_q = (f'<rect x="{x + 16}" y="{y}" width="{qw + 14:.0f}" height="17" fill="{INK}" '
                   f'style="animation:cq{p} {T}s steps({len(q)}) infinite"/>')
        cover_s = (f'<rect x="{x + 16}" y="{y + 28}" width="{sw + 14:.0f}" height="17" fill="{INK}" '
                   f'style="animation:cs{p} {T}s steps({len(sql)}) infinite"/>')
        s.css.append(f"@keyframes cq{p}{{0%,{a0 + 2}%{{transform:translateX(0)}}{a0 + 16}%,100%{{transform:translateX({qw + 14:.0f}px)}}}}"
                     f"@keyframes cs{p}{{0%,{a0 + 20}%{{transform:translateX(0)}}{a0 + 30}%,100%{{transform:translateX({sw + 14:.0f}px)}}}}")
        s.add(f'<g class="ph{p}" clip-path="url(#iq)">{qm}{cover_q}{sm}{cover_s}</g>')
    gt, _ = s.text(">", x, y + 12, 11.5, "B", MUTED)
    eq, _ = s.text("=", x, y + 40, 11.5, "B", SIGNAL)
    s.add(gt, eq)
    badge, bw = s.text("ROLE CHECK ✓  READ-ONLY", x + 18, y + 62, 9.5, "M", BONE, ls=1)
    s.add(f'<rect x="{x + 12}" y="{y + 50}" width="{bw + 12:.0f}" height="17" rx="3" fill="none" stroke="{DIM}"/>', badge)


def viz_carty(s, x, y, w, h):
    """One codebase fanning out to separately branded client stores."""
    cy = y + 27
    s.add(f'<rect x="{x}" y="{cy - 17}" width="66" height="34" rx="6" fill="{INK}" stroke="{BONE}" stroke-width="1.4"/>')
    core, _ = s.text("carty/", x + 33, cy + 4, 10.5, "B", BONE, "middle")
    cl, _ = s.text("1 CODEBASE", x + 33, y + 62, 8.5, "M", DIM, "middle", ls=1)
    s.add(core, cl)
    brands = [SIGNAL, BONE, MUTED]
    fx0, fw, fh = x + 150, 62, 46
    for i in range(3):
        fx = fx0 + i * 86
        fy = y + 4
        bus = y - 7  # shared line above the stores, with a drop into each
        path = f"M{x + 66} {cy}H{x + 96}Q{x + 104} {cy} {x + 104} {cy - 8}V{bus + 8}Q{x + 104} {bus} {x + 112} {bus}H{fx + fw / 2 - 6}Q{fx + fw / 2} {bus} {fx + fw / 2} {bus + 6}V{fy}"
        s.add(f'<path d="{path}" fill="none" stroke="{LINE}" stroke-width="1.3"/>'
              f'<rect x="-2.5" y="-2.5" width="5" height="5" fill="{SIGNAL}"><animateMotion path="{path}" dur="2.4s" begin="{i * 0.8:.1f}s" repeatCount="indefinite"/></rect>')
        cycle = ";".join(brands[(i + j) % 3] for j in range(4))
        s.add(f'<rect x="{fx}" y="{fy}" width="{fw}" height="{fh}" rx="4" fill="{INK}" stroke="{LINE}"/>'
              f'<path d="M{fx} {fy + 8}.5h{fw}" stroke="{LINE}"/>'
              + "".join(f'<circle cx="{fx + 5 + d * 4}" cy="{fy + 4.5}" r="1.2" fill="{DIM}"/>' for d in range(3))
              + f'<rect x="{fx + 5}" y="{fy + 12}" width="{fw - 10}" height="6" rx="1.5" fill="{brands[i]}">'
              f'<animate attributeName="fill" values="{cycle}" dur="7.5s" begin="{i * 0.8:.1f}s" calcMode="discrete" repeatCount="indefinite"/></rect>'
              + "".join(f'<rect x="{fx + 5 + k * 18}" y="{fy + 23}" width="15" height="17" rx="1.5" fill="none" stroke="{DIM}"/>' for k in range(3)))
        lab, _ = s.text(f"CLIENT {'ABC'[i]}", fx + fw / 2, y + 62, 8.5, "M", DIM, "middle", ls=1)
        s.add(lab)


def viz_hospital(s, x, y, w, h):
    rng = random.Random(3)
    cols = list(HUE) + [SIGNAL]
    for c in range(5):
        cx = x + 30 + c * (w - 60) / 4
        cy = y + 22 + (8 if c % 2 else -4)
        pts = []
        for j in range(16):
            a, r = rng.random() * 6.283, rng.random() ** 0.6 * 17
            px, py = cx + math.cos(a) * r, cy + math.sin(a) * r * 0.7
            pts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="1.8" style="animation:j 3s {-rng.random() * 3:.2f}s ease-in-out infinite alternate"/>')
        s.add(f'<g fill="{cols[c]}" opacity=".9">{"".join(pts)}</g>')
        s.add(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="23" ry="17" fill="none" stroke="{DIM}" stroke-dasharray="2 3">'
              f'<animate attributeName="rx" values="23;25;22;23" dur="2.2s" begin="{c * 0.3:.1f}s" repeatCount="indefinite"/></ellipse>')
    s.css.append("@keyframes j{from{transform:translate(-1px,0)}to{transform:translate(1px,1px)}}")
    s.defs.append(f'<linearGradient id="mort"><stop offset="0" stop-color="{BONE}"/><stop offset="1" stop-color="{SIGNAL}"/></linearGradient>')
    s.add(f'<rect x="{x}" y="{y + 52}" width="{w}" height="3" rx="1.5" fill="url(#mort)"/>')
    a, _ = s.text("MORTALITY 0.7%", x, y + 66, 9, "M", MUTED, ls=1)
    b, _ = s.text("71.0%", x + w, y + 66, 9, "M", SIGNAL, "end", ls=1)
    s.add(a, b)


# ── stack ticker ───────────────────────────────────────────────────────
def ticker():
    rows = [
        ["Python", "PyTorch", "scikit-learn", "XGBoost", "LightGBM", "SHAP", "Optuna", "pandas", "NumPy", "SciPy", "LangGraph", "LangChain", "ChromaDB", "Groq"],
        ["FastAPI", "Pydantic", "PostgreSQL", "Neo4j", "Kafka", "SQLAlchemy", "Alembic", "Docker", "Next.js", "React", "TypeScript", "Streamlit", "Firebase", "Godot"],
    ]
    s = SVG(900, 150)
    edge_fade(s, "m", inset=0.14)
    fs = 15
    out = []
    for r, items in enumerate(rows):
        y = 64 + r * 44
        parts, cx = [], 0.0
        for rep in range(2):
            for it in items:
                m, w = s.text(it, cx, y, fs, "M", BONE if r == 0 else MUTED)
                parts.append(m)
                cx += w + 22
                parts.append(f'<rect x="{cx - 2:.1f}" y="{y - 7}" width="4" height="4" fill="{SIGNAL}" transform="rotate(45 {cx:.1f} {y - 5})"/>')
                cx += 22
            if rep == 0:
                period = cx
        d = period / 38
        direction = "normal" if r == 0 else "reverse"
        s.css.append(f"@keyframes t{r}{{to{{transform:translateX({-period:.1f}px)}}}}")
        out.append(f'<g style="animation:t{r} {d:.1f}s linear infinite {direction}">{"".join(parts)}</g>')
    s.add(f'<g mask="url(#m)">{"".join(out)}</g>')
    l1, _ = s.text("ML / DATA", 2, 26, 9, "M", DIM, ls=2)
    l2, _ = s.text("SYSTEMS / PRODUCT", 898, 26, 9, "M", DIM, "end", ls=2)
    s.add(l1, l2)
    s.render("stack.svg", "Stack: Python, PyTorch, scikit-learn, XGBoost, LangGraph, FastAPI, PostgreSQL, Neo4j, Kafka, Docker, Next.js, React, TypeScript")


# ── contact buttons ────────────────────────────────────────────────────
def button(label, slug):
    w = 18 + text_width(label + "  ↗", 11.5, "M", 1.6) + 30
    s = SVG(round(w), 40)
    s.add(f'<rect x=".5" y=".5" width="{s.w - 1}" height="39" rx="8" fill="none" stroke="{LINE}"/>'
          f'<circle cx="18" cy="20" r="3" fill="{SIGNAL}"/>')
    t, _ = s.text(label + "  ↗", 30, 24.2, 11.5, "M", BONE, ls=1.6)
    s.add(t)
    s.render(f"btn-{slug}.svg", label)


# ── footer ─────────────────────────────────────────────────────────────
def footer():
    s = SVG(900, 250)
    edge_fade(s, "fc", inset=0.12)
    a, _ = s.text("ABDUL RAHMAN", 2, 24, 12, "B", BONE, ls=3)
    b, _ = s.text("AI & DATA ENGINEER · INDIA", 898, 24, 11, "R", MUTED, "end", ls=1.5)
    s.add(a, b, f'<path d="M0 40.5H900" stroke="{LINE}"/>')
    # giant scrolling name: ABDUL outlined, RAHMAN filled
    size, F = 112, FACES["B"]
    k = size / F.upm
    parts, cx = [], 0.0
    period = None
    for rep in range(3):
        for word, filled in (("ABDUL", False), ("RAHMAN", True)):
            attrs = "" if filled else f' stroke="{SIGNAL}" stroke-width="{1.4 / k:.1f}"'
            m, w = s.text(word, cx, 158, size, "B", SIGNAL if filled else "none", attrs=attrs)
            parts.append(m)
            cx += w + 34
            parts.append(f'<rect x="{cx - 4:.1f}" y="104" width="14" height="14" fill="{BONE}" transform="rotate(45 {cx + 3:.1f} 111)"/>')
            cx += 44
        if rep == 0:
            period = cx
    s.css.append(f"@keyframes big{{to{{transform:translateX({-period:.1f}px)}}}}")
    s.add(f'<g mask="url(#fc)"><g style="animation:big {period / 45:.1f}s linear infinite">{"".join(parts)}</g></g>')
    P = 180
    lines = []
    for i in range(5):
        amp, yb = 4 + i * 1.6, 198 + i * 9
        pts = " ".join(f"{-P + xx:.0f},{yb + amp * math.sin((xx / P) * 2 * math.pi + i * 0.55):.1f}" for xx in range(0, 900 + 2 * P + 1, 6))
        col = SIGNAL if i == 2 else BONE
        op = 0.8 if i == 2 else 0.1 + i * 0.04
        lines.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-opacity="{op:.2f}" stroke-width="{1.4 if i == 2 else 1}" '
                     f'style="animation:fl {5 + i * 0.7:.1f}s linear infinite"/>')
    s.css.append(f"@keyframes fl{{to{{transform:translateX({P}px)}}}}")
    s.add(f'<g mask="url(#fc)">{"".join(lines)}</g>')
    s.render("footer.svg", "Abdul Rahman · AI and data engineer · India")


# ── featured: Flickoff ─────────────────────────────────────────────────
def flickoff():
    import base64
    s = SVG(900, 668)
    W = s.w
    img = base64.b64encode((ROOT / "scripts" / "src" / "flickoff-preview.jpg").read_bytes()).decode()
    iy, iw, ih = 34, 900, 472.5  # 1200×630 shown at 0.75

    def at(px, py):  # point in the 1200×630 picture → banner coordinates
        return px * 0.75, iy + py * 0.75

    # picture with every edge fading into the page, so there is no box
    s.defs.append(
        '<linearGradient id="fx"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".1" stop-color="#fff"/>'
        '<stop offset=".9" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        '<linearGradient id="fy" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".08" stop-color="#fff"/>'
        '<stop offset=".62" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        f'<mask id="fxm"><rect x="0" y="{iy}" width="{iw}" height="{ih}" fill="url(#fx)"/></mask>'
        f'<mask id="fym"><rect x="0" y="{iy}" width="{iw}" height="{ih}" fill="url(#fy)"/></mask>'
    )
    s.add(f'<g mask="url(#fym)"><g mask="url(#fxm)"><image href="data:image/jpeg;base64,{img}" x="0" y="{iy}" width="{iw}" height="{ih}" preserveAspectRatio="xMidYMid slice"/></g></g>')

    # a paper football flicked from the pinned ball up through the finger goal, then GOAL
    bx, by = at(600, 392)
    gx, gy = at(600, 150)
    path = f"M{bx:.0f} {by:.0f}C{bx + 40:.0f} {by - 90:.0f} {gx + 30:.0f} {gy + 40:.0f} {gx:.0f} {gy:.0f}L{gx - 6:.0f} {gy - 70:.0f}"
    T = 4.2
    s.add(f'<path d="{path}" fill="none" stroke="{SIGNAL}" stroke-width="2" stroke-dasharray="3 6" stroke-linecap="round" opacity="0">'
          f'<animate attributeName="opacity" values="0;.9;.9;0;0" keyTimes="0;.05;.45;.6;1" dur="{T}s" repeatCount="indefinite"/></path>'
          f'<g><path d="M0 -9L9 7H-9Z" fill="{SIGNAL}" stroke="{INK}" stroke-width="1.2" stroke-linejoin="round"/>'
          f'<animateMotion path="{path}" dur="{T}s" keyTimes="0;.42;1" keyPoints="0;1;1" calcMode="spline" keySplines=".2 .7 .3 1;0 0 1 1" repeatCount="indefinite" rotate="auto"/>'
          f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.44;.5;1" dur="{T}s" repeatCount="indefinite"/></g>')
    goal, gw = s.text("GOAL", gx, gy - 52, 46, "B", SIGNAL, "middle", ls=6)
    s.add(f'<g opacity="0" style="transform-box:fill-box">{goal}'
          f'<animate attributeName="opacity" values="0;0;1;1;0" keyTimes="0;.44;.5;.82;.92" dur="{T}s" repeatCount="indefinite"/></g>')

    # top row
    s.css.append("@keyframes blink{50%{opacity:.2}}@keyframes ring{from{transform:scale(1);opacity:.9}to{transform:scale(1.12,1.35);opacity:0}}")
    s.add(f'<circle cx="6" cy="16" r="5" fill="{SIGNAL}" style="animation:blink 1.2s steps(1) infinite"/>')
    live, lw = s.text("NOW LIVE", 20, 21, 13, "B", SIGNAL, ls=3.5)
    side, _ = s.text("FREE · IN YOUR BROWSER · DESKTOP AND MOBILE", W, 21, 10.5, "M", MUTED, "end", ls=2)
    s.add(live, side)

    # title, call to action, copy
    t, tw = s.text("FLICKOFF", 0, 566, 92, "B", BONE, ls=2)
    s.add(t)
    cta_label = "PLAY NOW  ↗"
    cw = text_width(cta_label, 19, "B", 2.5) + 48
    cx0, cy0, ch = W - cw - 24, 500, 62
    s.add(f'<rect x="{cx0:.1f}" y="{cy0}" width="{cw:.1f}" height="{ch}" rx="31" fill="none" stroke="{SIGNAL}" stroke-width="2" '
          f'style="transform-origin:{cx0 + cw / 2:.1f}px {cy0 + ch / 2}px;animation:ring 1.8s ease-out infinite"/>'
          f'<rect x="{cx0:.1f}" y="{cy0}" width="{cw:.1f}" height="{ch}" rx="31" fill="{SIGNAL}"/>')
    c, _ = s.text(cta_label, cx0 + cw / 2, cy0 + 38, 19, "B", INK, "middle", ls=2.5)
    s.add(c)
    d1, _ = s.text("Flick a paper football across a school desk and kick it through your", 0, 604, 15.5, "R", MUTED)
    d2, _ = s.text("opponent's fingers. Play against the AI or a friend, free in your browser.", 0, 628, 15.5, "R", MUTED)
    tags, _ = s.text("THREE.JS  ·  RAPIER PHYSICS  ·  TYPESCRIPT  ·  CLOUDFLARE WORKERS", 0, 660, 10.5, "M", DIM, ls=2)
    url, _ = s.text("flickoff.back-bench.workers.dev", W, 660, 11, "M", SIGNAL, "end")
    s.add(d1, d2, tags, url)
    s.render("flickoff.svg", "Flickoff, now live. Paper football on a school desk: play against the AI or a friend, free in your browser")


# ── crossed tape ───────────────────────────────────────────────────────
def tape():
    s = SVG(900, 180)

    def band(words, y, h, angle, fill, txt, face, size, speed, reverse, outline=None):
        parts, cx, period = [], 0.0, None
        base = y + h / 2 + size * 0.36
        for rep in range(4):
            for wd in words:
                m, w = s.text(wd, cx, base, size, face, txt, ls=2)
                parts.append(m)
                cx += w + 22
                parts.append(f'<rect x="{cx - 4:.1f}" y="{y + h / 2 - 4:.1f}" width="8" height="8" fill="{txt}" transform="rotate(45 {cx:.1f} {y + h / 2:.1f})"/>')
                cx += 22
            if rep == 0:
                period = cx
        stroke = f' stroke="{outline}"' if outline else ""
        s.css.append(f"@keyframes tp{int(y)}{{to{{transform:translateX({-period:.1f}px)}}}}")
        return (f'<g transform="rotate({angle} 450 {y + h / 2})"><rect x="-150" y="{y}" width="1200" height="{h}" fill="{fill}"{stroke}/>'
                f'<g transform="translate(-150 0)"><g style="animation:tp{int(y)} {period / speed:.1f}s linear infinite {"reverse" if reverse else "normal"}">'
                f'{"".join(parts)}</g></g></g>')

    back = band(["ABDUL RAHMAN", "AI & DATA ENGINEER", "AR—1807"], 64, 40, 2.6, PANEL, SIGNAL, "M", 15, 30, True, outline=LINE)
    front = band(["AGENTIC SYSTEMS", "DATA PIPELINES", "APPLIED ML", "HONEST EVALUATION"], 70, 50, -3.2, SIGNAL, INK, "B", 22, 42, False)
    s.add(back, front)
    s.render("tape.svg", "Agentic systems, data pipelines, applied ML, honest evaluation")


# ── numbers ────────────────────────────────────────────────────────────
def numbers():
    stats = [("530", "OFFLINE TESTS", "ORCA"), ("22", "DESIGN DOCS", "ORCA"),
             ("14,399", "ADMISSIONS MODELED", "HOSPITAL ANALYTICS"), ("5.1×", "INGEST SPEEDUP", "CSV → KAFKA → NEO4J")]
    s = SVG(900, 170)
    F = FACES["B"]
    size = 48
    k = size / F.upm
    L = size * 1.2
    s.css.append("@keyframes roll{from{transform:translateY(var(--t))}}@keyframes grow{from{transform:scaleX(0)}}")
    col_w = 900 / 4
    for i, (num, label, src) in enumerate(stats):
        x0 = i * col_w + (0 if i == 0 else 22)
        if i:
            s.add(f'<path d="M{i * col_w:.1f} 24V146" stroke="{LINE}"/>')
        cap, _ = s.text(src, x0, 34, 9.5, "M", SIGNAL, ls=2)
        lab, _ = s.text(label, x0, 140, 10.5, "M", MUTED, ls=2)
        s.add(cap, lab)
        base, cx = 106, x0
        for j, ch in enumerate(num):
            adv = F.adv(ch) * k
            if ch.isdigit():
                d = int(ch)
                n = 10 + d
                cid = f"od{i}{j}"
                s.defs.append(f'<clipPath id="{cid}"><rect x="{cx:.1f}" y="{base - size * 0.78:.1f}" width="{adv:.1f}" height="{size * 0.86:.1f}"/></clipPath>')
                strip = "".join(s.text(str((d - m) % 10), cx, base - m * L, size, "B", BONE)[0] for m in range(n + 1))
                delay = 0.3 + i * 0.25 + j * 0.12
                s.add(f'<g clip-path="url(#{cid})"><g style="--t:{n * L:.1f}px;animation:roll {1.6 + j * 0.15:.2f}s {delay:.2f}s cubic-bezier(.15,.85,.2,1) both">{strip}</g></g>')
            else:
                m, _ = s.text(ch, cx, base, size, "B", SIGNAL if ch == "×" else BONE)
                s.add(m)
            cx += adv
        s.add(f'<rect x="{x0}" y="118" width="{cx - x0:.1f}" height="3" fill="{SIGNAL}" '
              f'style="transform-origin:{x0}px 0;animation:grow 1s {1.2 + i * 0.25:.2f}s cubic-bezier(.16,1,.3,1) both"/>')
    s.render("numbers.svg", "530 offline tests and 22 design docs (ORCA), 14,399 admissions modeled, 5.1x ingest speedup")


# ── how I build ────────────────────────────────────────────────────────
def pipeline():
    s = SVG(900, 250)
    stages = [
        ("INGEST", "Kafka · Parquet", "ERDDAP · CSV", "ingest"),
        ("STORE", "PostgreSQL · Neo4j", "ChromaDB · SQLite", "store"),
        ("MODEL", "XGBoost · PyTorch", "scikit-learn · SHAP", "model"),
        ("REASON", "LangGraph", "LangChain · Groq", "reason"),
        ("REVIEW", "human-in-the-loop", "audit trail", "review"),
        ("SERVE", "FastAPI · Pydantic", "Next.js · React", "serve"),
    ]
    xs = [75 + i * 150 for i in range(6)]
    y, half = 118, 28
    dur = 6.0
    # feedback loop: SERVE back to MODEL
    s.defs.append(f'<marker id="ah" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                  f'<path d="M0 1L8 5L0 9" fill="none" stroke="{MUTED}" stroke-width="1.5"/></marker>')
    loop = f"M{xs[5]} {y - half - 4}C{xs[5]} {y - 96} {xs[2]} {y - 96} {xs[2]} {y - half - 6}"
    s.add(f'<path d="{loop}" fill="none" stroke="{DIM}" stroke-dasharray="3 5" marker-end="url(#ah)"/>')
    lt, _ = s.text("EVALUATE  ·  ITERATE", (xs[2] + xs[5]) / 2, y - 80, 9.5, "M", MUTED, "middle", ls=2)
    s.add(f'<rect x="{(xs[2] + xs[5]) / 2 - 78}" y="{y - 92}" width="156" height="17" fill="{INK}"/>', lt)
    s.add(f'<circle r="3" fill="{SIGNAL}"><animateMotion path="{loop}" dur="4s" begin="2s" repeatCount="indefinite" keyPoints="0;1" keyTimes="0;1"/>'
          f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.1;.9;1" dur="4s" begin="2s" repeatCount="indefinite"/></circle>')
    # connectors
    for i in range(5):
        a, b = xs[i] + half + 4, xs[i + 1] - half - 4
        s.add(f'<path d="M{a} {y}H{b}" stroke="{LINE}" stroke-width="1.5"/>'
              f'<path d="M{a} {y}H{b}" stroke="{SIGNAL}" stroke-width="1.5" stroke-dasharray="2 9" opacity=".8">'
              f'<animate attributeName="stroke-dashoffset" values="22;0" dur=".9s" repeatCount="indefinite"/></path>')
    s.add(f'<circle r="4.5" fill="{SIGNAL}"><animateMotion path="M{xs[0]} {y}H{xs[5]}" dur="{dur}s" repeatCount="indefinite"/></circle>')

    def icon(kind, cx, cy):
        st = f'fill="none" stroke="{BONE}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"'
        if kind == "ingest":
            return (f'<path d="M{cx - 13} {cy - 8}h12M{cx - 13} {cy}h18M{cx - 13} {cy + 8}h10" {st}/>'
                    f'<path d="M{cx + 6} {cy - 5}l6 5-6 5" fill="none" stroke="{SIGNAL}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>')
        if kind == "store":
            return (f'<ellipse cx="{cx}" cy="{cy - 9}" rx="11" ry="4" {st}/><path d="M{cx - 11} {cy - 9}v18a11 4 0 0 0 22 0v-18M{cx - 11} {cy}a11 4 0 0 0 22 0" {st}/>')
        if kind == "model":
            pts = [(cx + dx, cy + dy) for dx in (-10, 0, 10) for dy in (-9, 0, 9)]
            lines = "".join(f"M{cx - 10} {cy + a}L{cx} {cy + b}M{cx} {cy + b}L{cx + 10} {cy + c}" for a, b, c in ((-9, 0, 9), (9, 0, -9), (0, -9, 0)))
            dots = "".join(f'<circle cx="{px}" cy="{py}" r="2.2" fill="{SIGNAL if (px, py) == (cx, cy) else BONE}"/>' for px, py in pts)
            return f'<path d="{lines}" stroke="{DIM}" stroke-width="1"/>{dots}'
        if kind == "reason":
            return (f'<path d="M{cx} {cy - 10}L{cx - 9} {cy}L{cx} {cy + 10}M{cx} {cy - 10}L{cx + 9} {cy}L{cx} {cy + 10}" {st}/>'
                    f'<circle cx="{cx}" cy="{cy - 10}" r="2.6" fill="{SIGNAL}"/><circle cx="{cx - 9}" cy="{cy}" r="2.4" fill="{BONE}"/>'
                    f'<circle cx="{cx + 9}" cy="{cy}" r="2.4" fill="{BONE}"/><circle cx="{cx}" cy="{cy + 10}" r="2.6" fill="{BONE}"/>')
        if kind == "review":
            return (f'<circle cx="{cx - 3}" cy="{cy - 6}" r="4.5" {st}/><path d="M{cx - 12} {cy + 11}c0-6 4-9 9-9s9 3 9 9" {st}/>'
                    f'<path d="M{cx + 5} {cy - 3}l3 3 6-7" fill="none" stroke="{SIGNAL}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>')
        return (f'<path d="M{cx - 6} {cy - 9}l-7 9 7 9M{cx + 6} {cy - 9}l7 9-7 9" {st}/>'
                f'<path d="M{cx + 2} {cy - 10}l-4 20" fill="none" stroke="{SIGNAL}" stroke-width="1.8" stroke-linecap="round"/>')

    for i, (label, t1, t2, kind) in enumerate(stages):
        x = xs[i]
        t0 = i / 5
        # node lights up only while the travelling dot sits on it
        on, off = max(t0 - 0.02, 0.0), min(t0 + 0.1, 0.99)
        kt = f"0;{max(on - 0.001, 0):.3f};{on + 0.001:.3f};{off:.3f};{off + 0.001:.3f};1" if i else f"0;{off:.3f};{off + 0.001:.3f};1"
        vals = f"{LINE};{LINE};{SIGNAL};{SIGNAL};{LINE};{LINE}" if i else f"{SIGNAL};{SIGNAL};{LINE};{LINE}"
        s.add(f'<rect x="{x - half}" y="{y - half}" width="{half * 2}" height="{half * 2}" rx="12" fill="{INK}" stroke="{LINE}" stroke-width="1.5">'
              f'<animate attributeName="stroke" values="{vals}" keyTimes="{kt}" dur="{dur}s" repeatCount="indefinite"/></rect>',
              icon(kind, x, y))
        n, _ = s.text(f"0{i + 1}", x - half, y - half - 10, 9, "M", DIM, ls=1)
        lab, _ = s.text(label, x, y + half + 30, 12, "B", BONE, "middle", ls=2.5)
        a, _ = s.text(t1, x, y + half + 50, 9.5, "R", MUTED, "middle")
        b, _ = s.text(t2, x, y + half + 64, 9.5, "R", DIM, "middle")
        s.add(n, lab, a, b)
    s.render("pipeline.svg", "How I build: ingest, store, model, reason, human review, serve, with an evaluate-and-iterate loop")


# ── in the lab ─────────────────────────────────────────────────────────
def lab():
    rows = [
        ("ORCA", "Marine reasoning layer (SIH/ISRO) · RAG, API, frontend next", 0.70, "~70%", "BACKEND LOGIC"),
        ("Carty", "Web store and admin shipped (35 PRs) · mobile app next", 0.75, "~75%", "WEB SHIPPED"),
        ("Hospital Analytics", "Patient analytics build · Level 2 next", 1 / 3, "1 / 3", "LEVELS COMPLETE"),
        ("DS2", "Supply-chain bottlenecks · ML & telemetry ingestion", None, "STAGE 01", "IN PROGRESS"),
        ("flowstate", "Momentum racing game in Godot · movement first", None, "PRE-PROTOTYPE", "IN PROGRESS"),
    ]
    s = SVG(900, 34 + (len(rows) - 1) * 66 + 46)
    bx, bw = 470, 290
    s.defs.append(f'<pattern id="stripes" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                  f'<rect width="5" height="12" fill="{SIGNAL}"/>'
                  f'<animateTransform attributeName="patternTransform" type="translate" from="0 0" to="12 0" additive="sum" dur=".8s" repeatCount="indefinite"/></pattern>'
                  f'<linearGradient id="shine"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/>'
                  f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    s.css.append("@keyframes fillx{from{transform:scaleX(0)}}@keyframes shine{from{transform:translateX(-60px)}to{transform:translateX(360px)}}"
                 "@keyframes pulse{50%{opacity:.25}}")
    for i, (name, status, pct, big, small) in enumerate(rows):
        y = 34 + i * 66
        if i:
            s.add(f'<path d="M0 {y - 32.5}H900" stroke="{LINE}" stroke-dasharray="2 4"/>')
        s.add(f'<circle cx="5" cy="{y - 5}" r="4" fill="{SIGNAL}" style="animation:pulse 1.6s {i * 0.3:.1f}s infinite"/>')
        n, _ = s.text(name, 20, y, 16, "B", BONE)
        st, _ = s.text(status, 20, y + 20, 10.5, "R", MUTED)
        s.add(n, st)
        by = y - 8
        s.add(f'<rect x="{bx}" y="{by}" width="{bw}" height="8" rx="4" fill="{LINE}"/>')
        cid = f"bar{i}"
        if pct is not None:
            w = bw * pct
            s.defs.append(f'<clipPath id="{cid}"><rect x="{bx}" y="{by}" width="{w:.1f}" height="8" rx="4"/></clipPath>')
            s.add(f'<g clip-path="url(#{cid})"><rect x="{bx}" y="{by}" width="{w:.1f}" height="8" fill="{SIGNAL}" '
                  f'style="transform-origin:{bx}px 0;animation:fillx 1.4s {0.3 + i * 0.2:.1f}s cubic-bezier(.16,1,.3,1) both"/>'
                  f'<rect x="{bx}" y="{by}" width="60" height="8" fill="url(#shine)" style="animation:shine 2.6s {1.8 + i * 0.4:.1f}s ease-in-out infinite"/></g>'
                  f'<rect x="{bx + w - 1:.1f}" y="{by - 5}" width="2" height="18" fill="{BONE}" '
                  f'style="animation:fillx .01s {1.5 + i * 0.2:.1f}s both"/>')
        else:
            s.defs.append(f'<clipPath id="{cid}"><rect x="{bx}" y="{by}" width="{bw}" height="8" rx="4"/></clipPath>')
            s.add(f'<g clip-path="url(#{cid})"><rect x="{bx}" y="{by}" width="{bw}" height="8" fill="url(#stripes)" opacity=".85"/></g>')
        bg, _ = s.text(big, 900, y, 15, "B", SIGNAL if pct is not None else BONE, "end")
        sm, _ = s.text(small, 900, y + 18, 9, "M", DIM, "end", ls=1.5)
        s.add(bg, sm)
    s.render("lab.svg", "In progress: ORCA ~70% of backend, Carty ~75% (web shipped, mobile app next), Hospital Analytics level 1 of 3, DS2 stage 01, flowstate pre-prototype")


def build_all():
    hero()
    terminal()
    for idx, label, slug in (("01", "WHOAMI", "about"), ("02", "HOW I BUILD", "build"), ("03", "SELECTED WORK", "work"),
                             ("04", "IN THE LAB", "lab"), ("05", "STACK", "stack"), ("06", "CONTACT", "contact")):
        header(idx, label, slug)
    tape()
    flickoff()
    numbers()
    pipeline()
    lab()
    card("01 / AGENTS", "ORCA",
         ["Multi-agent reasoning layer over marine data from", "INCOIS, CMEMS, NOAA and MarineRegions (SIH, ISRO)."],
         "530 offline tests · 5 live data sources", ["LangGraph", "FastAPI", "Python"], viz_orca, "orca")
    card("02 / AGENTS", "Where Did It Go?",
         ["Agentic investigator for failed warehouse picks. It", "cites evidence and hands risky calls to a person."],
         "Human-in-the-loop · 5 behaviour eval cases", ["LangGraph", "ChromaDB", "FastAPI", "Next.js"], viz_wdig, "wdig")
    card("03 / DATA", "CSV → Kafka → Neo4j",
         ["Streams arbitrary CSVs into a knowledge graph, with", "profiling and a chat that answers from Cypher."],
         "5.1× ingestion throughput (63 → 323 rows/s)", ["Kafka", "Neo4j", "FastAPI", "Docker"], viz_rst5, "rst5")
    card("04 / DATA", "Inquire",
         ["Natural language to SQL with role-based access", "rules enforced before any query runs."],
         "NL2SQL · RBAC · audit logs", ["FastAPI", "PostgreSQL", "React", "SQLAlchemy"], viz_inquire, "inquire")
    card("05 / PRODUCT", "Carty",
         ["Reusable ecommerce platform: one codebase, a", "separately branded store deployed per client."],
         "SSR storefront · ≤200 KB JS per page · exact money", ["Rails 8", "React Router", "PostgreSQL", "Razorpay"], viz_carty, "carty")
    card("06 / ML", "Hospital Analytics",
         ["Patient segmentation and resource analytics on", "14,399 admissions, validated in PostgreSQL."],
         "5 segments · bootstrap ARI 0.977", ["PostgreSQL", "K-Means", "SQL", "pandas"], viz_hospital, "hospital")
    ticker()
    for label, slug in (("LINKEDIN", "linkedin"), ("EMAIL", "email"), ("PORTFOLIO", "portfolio"), ("DISCORD", "discord")):
        button(label, slug)
    footer()


if __name__ == "__main__":
    import sys
    # usage: build.py [accent] [out_dir]
    if len(sys.argv) > 1:
        ACCENT = sys.argv[1]
    if len(sys.argv) > 2:
        OUT = Path(sys.argv[2])
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    for name in THEMES:
        set_theme(name, ACCENT)
        random.seed(7)
        build_all()
