"""Generate the animated SVG cards and README for the GitHub profile.

Profile content lives in profile.json; live numbers (stars, repos, followers,
contributions) come from GitHub. Standard library only. Set GITHUB_TOKEN to
raise API rate limits.
"""
from __future__ import annotations

import base64
import html
import json
import os
import random
import re
import urllib.request
from pathlib import Path

USERNAME = "aryandogra2003"

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
PROFILE = json.loads((Path(__file__).parent / "profile.json").read_text(encoding="utf-8"))

MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,sans-serif"


# ---------- data ----------

def _get(url: str, accept: str = "application/vnd.github+json") -> bytes:
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "profile-readme-generator"})
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def api(path: str):
    return json.loads(_get(f"https://api.github.com{path}"))


def fetch_contributions() -> tuple[list[list[int]], int]:
    """Return (weeks -> 7 levels, total contributions in the last year) from the public calendar."""
    page = _get(f"https://github.com/users/{USERNAME}/contributions", accept="text/html").decode()
    cells = re.findall(r'data-date="[^"]+" id="contribution-day-component-(\d+)-(\d+)" data-level="(\d)"', page)
    weeks = max(int(w) for _, w, _ in cells) + 1
    grid = [[-1] * 7 for _ in range(weeks)]
    for row, week, level in cells:
        grid[int(week)][int(row)] = int(level)
    total = sum(int(n) for n in re.findall(r">(\d+) contributions? on ", page))
    return grid, total


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def wrap(text: str, width: int, lines: int) -> list[str]:
    words, out, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) > width:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][: width - 1].rstrip() + "…"
    return out


# ---------- shared svg pieces ----------

STYLE = """
  @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: .25; } }
  @keyframes blink { 0%,49% { opacity: 1; } 50%,100% { opacity: 0; } }"""


def glass_defs(uid: str, h: int) -> str:
    return f"""
  <linearGradient id="{uid}-border" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#58a6ff" stop-opacity=".75"/>
    <stop offset=".5" stop-color="#30363d" stop-opacity=".6"/>
    <stop offset="1" stop-color="#a371f7" stop-opacity=".7"/>
  </linearGradient>
  <radialGradient id="{uid}-gb"><stop offset="0" stop-color="#2f81f7" stop-opacity=".55"/><stop offset="1" stop-color="#2f81f7" stop-opacity="0"/></radialGradient>
  <radialGradient id="{uid}-gg"><stop offset="0" stop-color="#3fb950" stop-opacity=".35"/><stop offset="1" stop-color="#3fb950" stop-opacity="0"/></radialGradient>
  <radialGradient id="{uid}-gp"><stop offset="0" stop-color="#a371f7" stop-opacity=".45"/><stop offset="1" stop-color="#a371f7" stop-opacity="0"/></radialGradient>
  <clipPath id="{uid}-clip"><rect x="1" y="1" width="878" height="{h - 2}" rx="22"/></clipPath>"""


def glows(uid: str, w: int, h: int) -> str:
    """Three soft drifting colour blobs, like frosted glass lit from behind."""
    return f"""
  <g clip-path="url(#{uid}-clip)">
    <ellipse cx="{w * .22:.0f}" cy="{min(h * .1, 40):.0f}" rx="{w * .22:.0f}" ry="{min(h * .55, 160):.0f}" fill="url(#{uid}-gb)">
      <animateTransform attributeName="transform" type="translate" values="0 0;40 12;0 0" dur="11s" repeatCount="indefinite"/>
    </ellipse>
    <ellipse cx="{w * .62:.0f}" cy="{h * .35:.0f}" rx="{w * .2:.0f}" ry="{min(h * .5, 160):.0f}" fill="url(#{uid}-gg)">
      <animateTransform attributeName="transform" type="translate" values="0 0;-30 10;0 0" dur="13s" repeatCount="indefinite"/>
    </ellipse>
    <ellipse cx="{w * .58:.0f}" cy="{h * .95:.0f}" rx="{w * .22:.0f}" ry="{min(h * .35, 110):.0f}" fill="url(#{uid}-gp)">
      <animateTransform attributeName="transform" type="translate" values="0 0;30 -8;0 0" dur="9s" repeatCount="indefinite"/>
    </ellipse>
  </g>"""


def frame(uid: str, h: int, body: str, extra_defs: str = "", w: int = 880, inner_pad: int = 26) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs>{glass_defs(uid, h)}{extra_defs}
</defs>
<style>{STYLE}
</style>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="22" fill="#0d1117" stroke="url(#{uid}-border)" stroke-width="1.5"/>
{glows(uid, w, h)}
<rect x="{inner_pad}" y="{inner_pad}" width="{w - 2 * inner_pad}" height="{h - 2 * inner_pad}" rx="18" fill="#0d1117" fill-opacity=".55" stroke="#3d5a80" stroke-opacity=".7"/>
{body}
</svg>
"""


def pill(x: float, y: float, text: str, font: str = SANS, size: float = 12, h: float = 26,
         stroke: str = "#58a6ff", fill: str = "#161b22", color: str = "#f0f6fc", cw: float = 7.2,
         weight: int = 600) -> tuple[str, float]:
    w = len(text) * cw + 26
    svg = (f'<rect x="{x:.1f}" y="{y}" width="{w:.0f}" height="{h}" rx="{h / 2}" fill="{fill}" stroke="{stroke}" stroke-opacity=".75"/>'
           f'<text x="{x + w / 2:.1f}" y="{y + h / 2 + size * .36:.1f}" text-anchor="middle" font-family="{font}" '
           f'font-size="{size}" font-weight="{weight}" fill="{color}">{esc(text)}</text>')
    return svg, w


def section_title(x: float, y: float, label: str, cmd: str, right: str, w: int = 880) -> str:
    return f"""
<text x="{x}" y="{y}" font-family="{MONO}" font-size="13" font-weight="700" letter-spacing="2.5" fill="#58a6ff">{label}</text>
<text x="{x + len(label) * 10.4 + 20:.0f}" y="{y}" font-family="{MONO}" font-size="12" fill="#8b949e">{esc(cmd)}</text>
<rect x="{x + len(label) * 10.4 + 20 + len(cmd) * 7.25 + 8:.0f}" y="{y - 11}" width="8" height="14" fill="#58a6ff" style="animation:blink 1.1s step-end infinite"/>
<text x="{w - x}" y="{y}" text-anchor="end" font-family="{MONO}" font-size="12" fill="#8b949e">{esc(right)}</text>
<rect x="{x}" y="{y + 12}" width="{w - 2 * x}" height="1.2" fill="#58a6ff" fill-opacity=".45"/>"""


# ---------- cards ----------

def header_svg(user: dict, avatar_b64: str, stars: int) -> str:
    h = 310
    name = (user.get("name") or USERNAME).upper()
    name_size = 50 if len(name) <= 14 else max(30, int(50 * 14 / len(name)))

    pills, x = [], 186
    for label in PROFILE["header_pills"]:
        svg, pw = pill(x, 226, label)
        pills.append(svg)
        x += pw + 10

    body = f"""
<circle cx="112" cy="132" r="58" fill="none" stroke="#58a6ff" stroke-width="2" stroke-dasharray="6 10" opacity=".55">
  <animateTransform attributeName="transform" type="rotate" from="0 112 132" to="360 112 132" dur="24s" repeatCount="indefinite"/>
</circle>
<image x="60" y="80" width="104" height="104" clip-path="url(#av)" preserveAspectRatio="xMidYMid slice" href="data:image/jpeg;base64,{avatar_b64}" xlink:href="data:image/jpeg;base64,{avatar_b64}"/>
<circle cx="112" cy="132" r="52" fill="none" stroke="#58a6ff" stroke-width="3"/>
<circle cx="150" cy="172" r="7" fill="#3fb950" stroke="#0d1117" stroke-width="3" style="animation:pulse 2.4s ease-in-out infinite"/>

<path d="M184 90 Q 300 60 410 98" fill="none" stroke="#8b949e" stroke-opacity=".5" stroke-width="1.2"/>
<text x="188" y="88" font-family="{MONO}" font-size="14" font-weight="700" letter-spacing="1.5" fill="#8b949e">@{esc(USERNAME)}</text>
<text x="184" y="142" font-family="{SANS}" font-size="{name_size}" font-weight="900" letter-spacing="1" fill="#f0f6fc">{esc(name)}</text>
<text x="188" y="172" font-family="{SANS}" font-size="15.5" fill="#c9d1d9">{esc(PROFILE['headline'])}</text>
<text x="188" y="198" font-family="{MONO}" font-size="12" fill="#8b949e"><tspan fill="#3fb950">▸</tspan> {esc(PROFILE['role'])}</text>
{''.join(pills)}

<circle cx="812" cy="74" r="4" fill="#58a6ff" style="animation:pulse 2.4s ease-in-out infinite"/>
<text x="752" y="134" text-anchor="middle" font-family="{SANS}" font-size="46" font-weight="800" fill="#58a6ff">{stars}</text>
<text x="752" y="160" text-anchor="middle" font-family="{SANS}" font-size="10.5" font-weight="700" letter-spacing="2.5" fill="#8b949e">TOTAL STARS</text>"""
    return frame("hd", h, body, extra_defs='\n  <clipPath id="av"><circle cx="112" cy="132" r="52"/></clipPath>')


def projects_header_svg(count: int) -> str:
    w, h = 880, 64
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<style>{STYLE}
</style>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="16" fill="#0d1117" stroke="#3d5a80" stroke-opacity=".7"/>
{section_title(26, 36, "PROJECTS.LIST", "./projects.sh --all", f"{count} projects")}
</svg>
"""


def project_svg(p: dict, idx: int) -> str:
    w, h = 430, 210
    accent = p.get("accent", "#58a6ff")
    live = bool(p.get("link"))
    desc = wrap(p["summary"], 52, 3)
    uid = f"p{idx}"

    tech, x = [], 20.0
    for t in p["tech"]:
        svg, tw = pill(x, 142, t, font=MONO, size=10.5, h=20, stroke=accent, fill="#0d1117", color="#c9d1d9", cw=6.5, weight=500)
        if x + tw > w - 20:
            break
        tech.append(svg)
        x += tw + 7

    badge_w = len(p["outcome"]) * 6.6 + 22
    desc_svg = "".join(
        f'<text x="20" y="{90 + i * 17}" font-family="{MONO}" font-size="11.5" fill="#8b949e">{esc(line)}</text>'
        for i, line in enumerate(desc))
    link = p.get("link_label") or ""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs>
  <radialGradient id="{uid}-g"><stop offset="0" stop-color="{accent}" stop-opacity=".3"/><stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>
  <radialGradient id="{uid}-b"><stop offset="0" stop-color="#2f81f7" stop-opacity=".28"/><stop offset="1" stop-color="#2f81f7" stop-opacity="0"/></radialGradient>
  <clipPath id="{uid}-c"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="14"/></clipPath>
</defs>
<style>{STYLE}
</style>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="14" fill="#0d1117"/>
<g clip-path="url(#{uid}-c)">
  <ellipse cx="{w * .15:.0f}" cy="10" rx="160" ry="90" fill="url(#{uid}-b)"/>
  <ellipse cx="{w * .85:.0f}" cy="{h}" rx="170" ry="100" fill="url(#{uid}-g)">
    <animateTransform attributeName="transform" type="translate" values="0 0;-25 -6;0 0" dur="{9 + idx}s" repeatCount="indefinite"/>
  </ellipse>
</g>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="14" fill="none" stroke="#3d5a80" stroke-width="1.3"/>
<circle cx="20" cy="18" r="2.5" fill="{accent}"/>
<text x="30" y="22" font-family="{MONO}" font-size="11" fill="#8b949e">{esc(p['tag'])}</text>
<circle cx="{w - 20}" cy="18" r="4" fill="{'#3fb950' if live else '#6e7681'}"{' style="animation:pulse 2s ease-in-out infinite"' if live else ''}/>
<line x1="1" y1="34" x2="{w - 1}" y2="34" stroke="#3d5a80" stroke-opacity=".8"/>
<text x="20" y="66" font-family="{MONO}" font-size="18" font-weight="700" fill="#f0f6fc">{esc(p['name'])}<tspan dx="6" fill="{accent}" style="animation:blink 1.1s step-end infinite">_</tspan></text>
<rect x="{w - 20 - badge_w:.0f}" y="50" width="{badge_w:.0f}" height="22" rx="11" fill="{accent}" fill-opacity=".14" stroke="{accent}" stroke-opacity=".8"/>
<text x="{w - 20 - badge_w / 2:.0f}" y="65" text-anchor="middle" font-family="{SANS}" font-size="11" font-weight="700" fill="{accent}">{esc(p['outcome'])}</text>
{desc_svg}
{''.join(tech)}
<text x="20" y="184" font-family="{MONO}" font-size="11.5" fill="#8b949e"><tspan fill="{accent}">{'↗' if live else '●'}</tspan> {esc(link)}</text>
<text x="{w - 20}" y="184" text-anchor="end" font-family="{MONO}" font-size="11.5" fill="#6e7681">{esc(p['year'])}</text>
</svg>
"""


def stack_svg() -> str:
    colors = ["#58a6ff", "#39c5cf", "#a371f7", "#3fb950", "#f0883e", "#d29922"]
    x_label, x0, x_max = 50, 170, 830
    y, rows = 104, []
    for i, (area, items) in enumerate(PROFILE["stack"]):
        color = colors[i % len(colors)]
        rows.append(f'<text x="{x_label}" y="{y + 17}" font-family="{MONO}" font-size="12" font-weight="700" fill="{color}">{esc(area.lower())}:</text>')
        x = x0
        for item in items:
            width = len(item) * 6.9 + 26
            if x + width > x_max:
                x, y = x0, y + 32
            svg, pw = pill(x, y, item, size=11.5, stroke=color, fill="#161b22", color="#e6edf3", cw=6.9, h=25)
            rows.append(svg)
            x += pw + 8
        y += 40
    h = y + 26
    count = sum(len(items) for _, items in PROFILE["stack"])
    body = f"""
{section_title(50, 66, "STACK.JSON", "cat ~/.stack", f"{count} tools")}
{''.join(rows)}"""
    return frame("sk", h, body)


def contrib_svg(grid: list[list[int]]) -> str:
    cell, gap = 13, 3
    step = cell + gap
    weeks = len(grid)
    x0 = (880 - weeks * step + gap) / 2
    y0 = 24
    w, h = 880, 230
    rocket_y = y0 + 7 * step + 50
    dur = 14.0
    t_start, t_end = 0.04, 0.84
    shades = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]

    def frac(col: int) -> float:
        return t_start + (t_end - t_start) * col / max(1, weeks - 1)

    rnd = random.Random(7)
    stars = "".join(
        f'<circle cx="{rnd.uniform(6, w - 6):.0f}" cy="{rnd.uniform(6, h - 6):.0f}" r="{rnd.choice([0.8, 1, 1.3])}" fill="#8b949e">'
        f'<animate attributeName="opacity" values=".15;.8;.15" dur="{rnd.uniform(2.5, 6):.1f}s" begin="{rnd.uniform(0, 4):.1f}s" repeatCount="indefinite"/></circle>'
        for _ in range(26))

    base, fx = [], []
    for c, week in enumerate(grid):
        cx = x0 + c * step
        for r, level in enumerate(week):
            if level < 0:
                continue
            cy = y0 + r * step
            base.append(f'<rect x="{cx:.1f}" y="{cy}" width="{cell}" height="{cell}" rx="2.5" fill="{shades[level]}"/>')
            if level == 0:
                continue
            mx, my = cx + cell / 2, cy + cell / 2
            a = frac(c)
            b = a + 0.004 * (7 - r)  # bullet travel time grows with distance
            kt_b = f"0;{a - .001:.4f};{a:.4f};{b:.4f};{b + .001:.4f};1"
            fx.append(
                f'<circle cx="{mx:.1f}" r="2.2" fill="#7ee787" opacity="0">'
                f'<animate attributeName="cy" values="{rocket_y - 18};{rocket_y - 18};{rocket_y - 18};{my};{my};{my}" keyTimes="{kt_b}" dur="{dur}s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{kt_b}" dur="{dur}s" repeatCount="indefinite"/></circle>')
            kt_h = f"0;{b:.4f};{b + .012:.4f};.95;.97;1"
            fx.append(
                f'<rect x="{cx:.1f}" y="{cy}" width="{cell}" height="{cell}" rx="2.5" fill="#39d353" opacity="0">'
                f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{kt_h}" dur="{dur}s" repeatCount="indefinite"/></rect>'
                f'<circle cx="{mx:.1f}" cy="{my}" r="11" fill="none" stroke="#3fb950" stroke-width="2" opacity="0">'
                f'<animate attributeName="opacity" values="0;0;1;.75;0;0" keyTimes="{kt_h}" dur="{dur}s" repeatCount="indefinite"/>'
                f'<animate attributeName="r" values="5;5;11;11;11;5" keyTimes="{kt_h}" dur="{dur}s" repeatCount="indefinite"/></circle>')

    rx0, rx1 = x0 + cell / 2, x0 + (weeks - 1) * step + cell / 2
    rocket = f"""
<g>
  <animateTransform attributeName="transform" type="translate"
    values="{rx0:.1f} {rocket_y};{rx0:.1f} {rocket_y};{rx1:.1f} {rocket_y};{rx1:.1f} {rocket_y}"
    keyTimes="0;{t_start};{t_end};1" dur="{dur}s" repeatCount="indefinite"/>
  <animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;.03;.9;.95;1" dur="{dur}s" repeatCount="indefinite"/>
  <path d="M0 22 L-4 32 L4 32 Z" fill="#f0883e">
    <animateTransform attributeName="transform" type="scale" values="1 1;1 1.35;1 1" dur=".25s" repeatCount="indefinite"/>
  </path>
  <path d="M0 -20 C 8 -10 9 4 7 20 L -7 20 C -9 4 -8 -10 0 -20 Z" fill="#58a6ff"/>
  <path d="M-7 8 L-15 22 L-7 20 Z M7 8 L15 22 L7 20 Z" fill="#1f6feb"/>
  <circle cy="-3" r="3.2" fill="#cae8ff"/>
</g>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<rect width="{w}" height="{h}" rx="16" fill="#0d1117"/>
{stars}
{''.join(base)}
{''.join(fx)}
{rocket}
</svg>
"""


def stats_svg(stats: list[tuple[str, int, str, int]]) -> str:
    w, h = 880, 250
    pad, gap = 46, 14
    tile_w = (w - 2 * pad - 3 * gap) / 4
    tiles = []
    for i, (label, value, color, goal) in enumerate(stats):
        x = pad + i * (tile_w + gap)
        bar_w = tile_w - 40
        fill_w = max(6, bar_w * min(1, value / goal))
        tiles.append(f"""
<rect x="{x:.1f}" y="104" width="{tile_w:.1f}" height="106" rx="16" fill="#0d1117" fill-opacity=".75" stroke="#3d5a80"/>
<text x="{x + 20:.1f}" y="134" font-family="{SANS}" font-size="12" font-weight="700" letter-spacing=".5" fill="#c9d1d9">{label}</text>
<text x="{x + 20:.1f}" y="174" font-family="{SANS}" font-size="32" font-weight="800" fill="{color}">{value:,}</text>
<rect x="{x + 20:.1f}" y="188" width="{bar_w:.1f}" height="6" rx="3" fill="#21262d"/>
<rect x="{x + 20:.1f}" y="188" width="{fill_w:.1f}" height="6" rx="3" fill="{color}">
  <animate attributeName="width" from="0" to="{fill_w:.1f}" dur="1.4s" begin="{.3 + i * .12:.2f}s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/>
</rect>""")
    body = f"""
<text x="{pad}" y="70" font-family="{SANS}" font-size="26" font-weight="800" fill="#f0f6fc">Profile Signal</text>
<text x="{pad + 2}" y="90" font-family="{SANS}" font-size="12.5" font-weight="600" fill="#8b949e">Live GitHub stats · refreshed daily</text>
<circle cx="{w - 70}" cy="64" r="3.5" fill="#58a6ff" style="animation:pulse 2.4s ease-in-out infinite"/>
{''.join(tiles)}"""
    return frame("st", h, body)


def social_svg(kind: str, handle: str, letter: str, color: str) -> str:
    h = 58
    w = int(max(len(kind), len(handle)) * 7.4 + 92)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs><linearGradient id="b" x1="0" x2="1"><stop offset="0" stop-color="#58a6ff"/><stop offset=".5" stop-color="#c9d1d9"/><stop offset="1" stop-color="#a371f7"/>
<animateTransform attributeName="gradientTransform" type="rotate" values="0 .5 .5;360 .5 .5" dur="6s" repeatCount="indefinite"/></linearGradient></defs>
<rect x="2" y="2" width="{w - 4}" height="{h - 4}" rx="{(h - 4) / 2}" fill="#161b22" stroke="url(#b)" stroke-width="2"/>
<circle cx="30" cy="{h / 2}" r="14" fill="#21262d" stroke="{color}" stroke-opacity=".8"/>
<text x="30" y="{h / 2 + 4.5}" text-anchor="middle" font-family="{SANS}" font-size="{14 if len(letter) == 1 else 11}" font-weight="800" fill="{color}">{esc(letter)}</text>
<text x="56" y="{h / 2 - 5}" font-family="{SANS}" font-size="10.5" font-weight="700" fill="#8b949e">{esc(kind)}</text>
<text x="56" y="{h / 2 + 12}" font-family="{SANS}" font-size="13.5" font-weight="800" fill="#f0f6fc">{esc(handle)}</text>
</svg>
"""


def readme() -> str:
    def img(src: str, alt: str, link: str | None, attr: str = 'width="100%"') -> str:
        tag = f'<img src="assets/{src}" {attr} alt="{esc(alt)}"/>'
        return f'<a href="{esc(link)}">{tag}</a>' if link else tag

    projects = PROFILE["projects"]
    rows = []
    for i in range(0, len(projects), 2):
        pair = [img(f"project-{j + 1}.svg", p["name"], p.get("link"), 'width="49%"')
                for j, p in enumerate(projects[i:i + 2], start=i)]
        rows.append('<p align="center">\n  ' + "\n  ".join(pair) + "\n</p>")
    socials = "\n  ".join(
        img(f"social-{k.lower().replace('é', 'e')}.svg", k, url, 'height="46"')
        for k, _, _, _, url in PROFILE["socials"])

    return f"""<!-- Generated by scripts/generate.py from scripts/profile.json. Edit those, not this file. -->
<p align="center">
  {img("header.svg", "Aryan Dogra — " + PROFILE["headline"], f"https://github.com/{USERNAME}")}
</p>

<p align="center">
  {img("projects-header.svg", "Projects", None)}
</p>
{chr(10).join(rows)}

<p align="center">
  {img("stack.svg", "Tech stack: " + "; ".join(f"{a}: {', '.join(i)}" for a, i in PROFILE["stack"]), None)}
</p>

<p align="center">
  {img("contributions.svg", "Contribution graph", None)}
</p>

<p align="center">
  {img("stats.svg", "GitHub stats", None)}
</p>

<p align="center">
  {socials}
</p>
"""


# ---------- main ----------

def main() -> None:
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()

    user = api(f"/users/{USERNAME}")
    repos = api(f"/users/{USERNAME}/repos?per_page=100")
    stars = sum(r["stargazers_count"] for r in repos)
    avatar = base64.b64encode(_get(f"{user['avatar_url']}&s=220", accept="image/*")).decode()
    grid, contributions = fetch_contributions()

    files = {
        "header.svg": header_svg(user, avatar, stars),
        "projects-header.svg": projects_header_svg(len(PROFILE["projects"])),
        "stack.svg": stack_svg(),
        "contributions.svg": contrib_svg(grid),
        "stats.svg": stats_svg([
            ("Stars", stars, "#58a6ff", 50),
            ("Contributions", contributions, "#39c5cf", 365),
            ("Repos", user["public_repos"], "#a371f7", 100),
            ("Followers", user["followers"], "#3fb950", 100),
        ]),
    }
    for i, p in enumerate(PROFILE["projects"], 1):
        files[f"project-{i}.svg"] = project_svg(p, i)
    for kind, handle, letter, color, _ in PROFILE["socials"]:
        files[f"social-{kind.lower().replace('é', 'e')}.svg"] = social_svg(kind, handle, letter, color)

    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8")
    (ROOT / "README.md").write_text(readme(), encoding="utf-8")
    print(f"wrote {len(files)} svgs + README.md: stars={stars} contributions={contributions}")


if __name__ == "__main__":
    main()
