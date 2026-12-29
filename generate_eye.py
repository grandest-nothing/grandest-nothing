#!/usr/bin/env python3
"""Generates an SVG "Most Used Languages" card where an eye is colored by language share."""
import base64, json, math, os, sys, urllib.request

USER = os.environ.get("GH_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
EXCLUDE_REPOS = set(filter(None, os.environ.get("EXCLUDE_REPOS", "").split(",")))
EXCLUDE_LANGS = {s.lower() for s in filter(None, os.environ.get("EXCLUDE_LANGS", "").split(","))}
MAX_LANGS = int(os.environ.get("MAX_LANGS", "5"))
OUT = os.environ.get("OUT", "languages.svg")
FONT_BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/almendra/"
FONT_FILES = {("400", "normal"): "Almendra-Regular.ttf", ("700", "normal"): "Almendra-Bold.ttf", ("400", "italic"): "Almendra-Italic.ttf"}
FALLBACK_FONT = "Georgia,'Times New Roman',serif"

COLORS = {  # GitHub linguist colors
    "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "CSS": "#663399", "HTML": "#e34c26",
    "Python": "#3572A5", "Shell": "#89e051", "Java": "#b07219", "C": "#555555", "C++": "#f34b7d",
    "C#": "#178600", "Go": "#00ADD8", "Rust": "#dea584", "PHP": "#4F5D95", "Ruby": "#701516",
    "Lua": "#000080", "Vue": "#41b883", "SCSS": "#c6538c", "Dockerfile": "#384d54",
    "Jupyter Notebook": "#DA5B0B", "Kotlin": "#A97BFF", "Swift": "#F05138", "Dart": "#00B4AB",
    "PLpgSQL": "#336790", "Makefile": "#427819", "Svelte": "#ff3e00", "Astro": "#ff5a03",
}
FALLBACK = ["#8b949e", "#58a6ff", "#f778ba", "#d29922", "#3fb950", "#bc8cff"]


def api(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "eye-langs"})
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def fetch_languages():
    totals, page = {}, 1
    while True:
        repos = api(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}&type=owner")
        if not repos:
            break
        for repo in repos:
            if repo["fork"] or repo["name"] in EXCLUDE_REPOS:
                continue
            for lang, n in api(repo["languages_url"]).items():
                if lang.lower() not in EXCLUDE_LANGS:
                    totals[lang] = totals.get(lang, 0) + n
        page += 1
    return totals


def top(totals):
    items = sorted(totals.items(), key=lambda kv: -kv[1])[:MAX_LANGS]
    s = sum(v for _, v in items) or 1
    return [(k, v / s * 100) for k, v in items]


def color_for(name, i):
    return COLORS.get(name, FALLBACK[i % len(FALLBACK)])


def eye_paths(cx, cy, s):
    """Returns SVG path data for lid, lower lid, iris ring, pupil and rays."""
    a = 40 * s
    def lid(sign, k):
        pts = []
        for i in range(61):
            x = -a + 2 * a * i / 60
            y = sign * k * (1 - (x / a) ** 2)
            pts.append(f"{cx + x:.1f},{cy + y:.1f}")
        return "M" + " L".join(pts)
    parts = [lid(-1, 22 * s), lid(1, 18 * s)]
    rays = []
    for i in range(-5, 6):
        ang = math.radians(90 + i * 16)
        for top_ in (1, -1):
            k = (24 if top_ == 1 else 20) * s
            rx, ry, L = 46 * s, k + 5 * s, 10 * s
            x0, y0 = cx + rx * math.cos(ang), cy - top_ * ry * math.sin(ang)
            x1 = cx + (rx + L * 1.1) * math.cos(ang)
            y1 = cy - top_ * (ry + L) * math.sin(ang)
            rays.append(f"M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f}")
    return parts, rays


def font_faces(*variants):
    """Downloads Almendra from Google Fonts and returns base64 @font-face rules to embed in the SVG."""
    out = ""
    for weight, style in variants:
        fn = FONT_FILES[(weight, style)]
        try:
            req = urllib.request.Request(FONT_BASE + fn, headers={"User-Agent": "eye-langs"})
            data = base64.b64encode(urllib.request.urlopen(req, timeout=30).read()).decode()
        except Exception as e:
            print("font download failed:", fn, e)
            continue
        out += (f"@font-face{{font-family:'Almendra';font-weight:{weight};font-style:{style};"
                f"src:url(data:font/ttf;base64,{data}) format('truetype')}}")
    return out


FONT = f"'Almendra',{FALLBACK_FONT}"
LIGHT = "@media (prefers-color-scheme: light){.t,.s{fill:#1f2328}.p{fill:#59636e}}"


def render(langs):
    W = 868
    s = 3.6
    cx, cy = W / 2, 285
    ex0, ex1 = cx - 57 * s, cx + 57 * s
    total = sum(p for _, p in langs) or 1
    stops, pos, span = [], ex0, ex1 - ex0
    for i, (name, pct) in enumerate(langs):
        c = color_for(name, i)
        end = pos + span * pct / total
        f0, f1 = (pos - ex0) / span * 100, (end - ex0) / span * 100
        stops += [f'<stop offset="{f0:.3f}%" stop-color="{c}"/>', f'<stop offset="{f1:.3f}%" stop-color="{c}"/>']
        pos = end
    lids, rays = eye_paths(cx, cy, s)
    r_iris, r_pupil = 13 * s, 6 * s
    n = len(langs)
    spacing = min(190, 620 / max(n, 1))
    base, depth, half = cy + 35 * s + 38, 34, 330
    legend = []
    for i, (name, pct) in enumerate(langs):
        dx = (i - (n - 1) / 2) * spacing
        y = base + depth * (1 - (dx / half) ** 2)
        x = cx + dx
        legend.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="{color_for(name, i)}"/>'
            f'<text x="{x:.1f}" y="{y + 38:.1f}" text-anchor="middle" class="t">{name}</text>'
            f'<text x="{x:.1f}" y="{y + 64:.1f}" text-anchor="middle" class="p">{pct:.2f}%</text>')
    H = int(base + depth + 64 + 40)
    faces = font_faces(("400", "normal"), ("700", "normal"))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="{ex0:.1f}" y1="0" x2="{ex1:.1f}" y2="0">{''.join(stops)}</linearGradient></defs>
<style>{faces}.t{{font:700 26px {FONT};fill:#fff}}.p{{font:400 23px {FONT};fill:#b8bac6}}
.h{{font:700 46px {FONT};fill:#ff6e96}}
.l{{fill:none;stroke:url(#g);stroke-width:6;stroke-linecap:round}}
.l path,.l circle{{vector-effect:non-scaling-stroke}}
.eye{{transform-origin:{cx}px {cy}px;animation:blink 3s ease-in-out infinite}}
@keyframes blink{{0%,90%,100%{{transform:scaleY(1)}}95%{{transform:scaleY(0.04)}}}}
@media (prefers-reduced-motion: reduce){{.eye{{animation:none}}}}
{LIGHT}</style>
<text x="{cx}" y="92" text-anchor="middle" class="h">Most Used Languages</text>
<g class="l">{''.join(f'<path d="{p}"/>' for p in rays)}</g>
<g class="eye">
<g class="l">{''.join(f'<path d="{p}"/>' for p in lids)}
<circle cx="{cx}" cy="{cy}" r="{r_iris}"/></g>
<circle cx="{cx}" cy="{cy}" r="{r_pupil}" fill="url(#g)"/>
</g>
{''.join(legend)}
</svg>"""


def render_header():
    faces = font_faces(("700", "normal"), ("400", "italic"))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="868" height="170" viewBox="0 0 868 170">
<style>{faces}.h{{font:700 78px {FONT};fill:#ff6e96;letter-spacing:6px}}.s{{font:italic 400 38px {FONT};fill:#fff}}{LIGHT}</style>
<text x="434" y="88" text-anchor="middle" class="h">DOOM AGENT</text>
<text x="434" y="144" text-anchor="middle" class="s">Designing Life</text>
</svg>"""


def render_tagline():
    faces = font_faces(("400", "italic"))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="868" height="80" viewBox="0 0 868 80">
<style>{faces}.s{{font:italic 400 40px {FONT};fill:#fff}}{LIGHT}</style>
<text x="434" y="54" text-anchor="middle" class="s">Tech lover and eternal apprentice</text>
</svg>"""


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--demo":
        langs = [("TypeScript", 54.86), ("JavaScript", 25.95), ("CSS", 10.80), ("HTML", 8.39)]
    else:
        if not USER:
            sys.exit("Set GH_USER")
        langs = top(fetch_languages())
    open(OUT, "w", encoding="utf-8").write(render(langs))
    open("header.svg", "w", encoding="utf-8").write(render_header())
    open("tagline.svg", "w", encoding="utf-8").write(render_tagline())
    print("wrote", OUT, "header.svg tagline.svg", langs)
