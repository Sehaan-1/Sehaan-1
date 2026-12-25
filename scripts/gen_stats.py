#!/usr/bin/env python3
"""Generate GitHub profile stat SVGs for Sehaan-1.

Produces:
  stats/overview.svg   - profile stats table (NO star/fork counts)
  stats/languages.svg  - language usage bar chart

Data is fetched live from the GitHub API using `gh`. The script is
self-contained so it can also run inside a scheduled GitHub Action
using the repository GITHUB_TOKEN.
"""
import json
import os
import subprocess
import sys
from collections import defaultdict

USER = "Sehaan-1"
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "stats")


def gh_api(path, params=None, headers=None, method=None):
    cmd = ["gh", "api"]
    if params:
        from urllib.parse import urlencode
        path = f"{path}?{urlencode(params)}"
    cmd += [path]
    if method:
        cmd += ["-X", method]
    if headers:
        for h in headers:
            cmd += ["-H", h]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"gh api failed for {path}: {res.stderr.strip()}")
    return json.loads(res.stdout)


def get_stats():
    user = gh_api(f"users/{USER}")
    commits = gh_api(
        "search/commits",
        {"q": f"author:{USER}"},
        headers=["Accept: application/vnd.github.cloak-preview"],
        method="GET",
    )["total_count"]
    prs = gh_api("search/issues", {"q": f"author:{USER} type:pr"}, method="GET")["total_count"]
    issues = gh_api("search/issues", {"q": f"author:{USER} type:issue"}, method="GET")["total_count"]
    return {
        "repositories": user.get("public_repos", 0),
        "commits": commits,
        "pull_requests": prs,
        "issues": issues,
        "followers": user.get("followers", 0),
        "following": user.get("following", 0),
    }


def get_languages():
    repos = gh_api(f"users/{USER}/repos", {"per_page": "100", "type": "owner"})
    totals = defaultdict(int)
    for r in repos:
        if not r.get("language") and r.get("size", 0) == 0:
            continue
        try:
            langs = gh_api(f"repos/{USER}/{r['name']}/languages")
        except RuntimeError:
            continue
        for lang, bytes_ in langs.items():
            totals[lang] += bytes_
    return dict(totals)


# --- SVG helpers ---------------------------------------------------------

LANG_COLORS = {
    "Python": "#3572A5", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "Java": "#b07219", "C#": "#178600", "C++": "#f34b7d", "C": "#555555",
    "Go": "#00ADD8", "Ruby": "#701516", "PHP": "#4F5D95", "Rust": "#dea584",
    "Shell": "#89e051", "HTML": "#e34c26", "CSS": "#563d7c", "Vue": "#41b883",
    "Jupyter Notebook": "#DA5B0B", "Swift": "#F05138", "Kotlin": "#A97BFF",
    "Dart": "#00B4AB", "Lua": "#000080", "Scala": "#c22d40", "R": "#198CE7",
    "PowerShell": "#012456", "Dockerfile": "#384d54", "Makefile": "#427819",
    "Cuda": "#3A4E3A", "Jupyter": "#DA5B0B",
}
DEFAULT_COLOR = "#8b949e"


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def overview_svg(stats):
    rows = [
        ("Repositories", stats["repositories"], "#79c0ff"),
        ("Commits", stats["commits"], "#3fb950"),
        ("Pull Requests", stats["pull_requests"], "#d29922"),
        ("Issues", stats["issues"], "#db61a2"),
        ("Followers", stats["followers"], "#a371f7"),
        ("Following", stats["following"], "#56d4dd"),
    ]
    W, H = 360, 60 + len(rows) * 26 + 16
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-label="GitHub overview stats">',
        f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" '
        f'fill="#161b22" stroke="#30363d" stroke-width="1"/>',
        f'<text x="18" y="34" font-family="Segoe UI, Helvetica, Arial, '
        f'sans-serif" font-size="16" font-weight="700" fill="#c9d1d9">'
        f'Overview</text>',
        f'<text x="18" y="50" font-family="Segoe UI, Helvetica, Arial, '
        f'sans-serif" font-size="11" fill="#8b949e">GitHub activity summary'
        f'</text>',
    ]
    y = 78
    for label, value, color in rows:
        parts.append(
            f'<rect x="18" y="{y-11}" width="12" height="12" rx="3" '
            f'fill="{color}"/>'
        )
        parts.append(
            f'<text x="40" y="{y}" font-family="Segoe UI, Helvetica, Arial, '
            f'sans-serif" font-size="13" fill="#c9d1d9">{esc(label)}</text>'
        )
        parts.append(
            f'<text x="{W-18}" y="{y}" text-anchor="end" '
            f'font-family="Segoe UI, Helvetica, Arial, sans-serif" '
            f'font-size="13" font-weight="700" fill="{color}">{value}</text>'
        )
        y += 26
    parts.append('</svg>')
    return "\n".join(parts)


def languages_svg(langs):
    if not langs:
        langs = {"Other": 1}
    total = sum(langs.values())
    # sort by bytes desc, keep top 8, bucket the rest into "Other"
    items = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)
    top = items[:8]
    rest = sum(v for _, v in items[8:])
    if rest > 0:
        top = top + [("Other", rest)]
    top = [(name, val, round(100 * val / total, 1)) for name, val in top]

    W, H = 360, 60 + 22 + len(top) * 20 + 10
    bar_y, bar_h = 58, 12
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-label="Most used languages">',
        f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" '
        f'fill="#161b22" stroke="#30363d" stroke-width="1"/>',
        f'<text x="18" y="34" font-family="Segoe UI, Helvetica, Arial, '
        f'sans-serif" font-size="16" font-weight="700" fill="#c9d1d9">'
        f'Most Used Languages</text>',
    ]
    # stacked bar
    x = 18
    bar_w = W - 36
    for name, val, pct in top:
        seg = bar_w * val / total
        color = LANG_COLORS.get(name, DEFAULT_COLOR)
        parts.append(
            f'<rect x="{x:.1f}" y="{bar_y}" width="{seg:.1f}" height="{bar_h}" '
            f'fill="{color}"/>'
        )
        x += seg
    # legend
    ly = bar_y + bar_h + 22
    for name, val, pct in top:
        color = LANG_COLORS.get(name, DEFAULT_COLOR)
        parts.append(
            f'<rect x="18" y="{ly-9}" width="10" height="10" rx="2" '
            f'fill="{color}"/>'
        )
        parts.append(
            f'<text x="34" y="{ly}" font-family="Segoe UI, Helvetica, Arial, '
            f'sans-serif" font-size="12" fill="#c9d1d9">{esc(name)}</text>'
        )
        parts.append(
            f'<text x="{W-18}" y="{ly}" text-anchor="end" '
            f'font-family="Segoe UI, Helvetica, Arial, sans-serif" '
            f'font-size="12" font-weight="700" fill="{color}">{pct}%</text>'
        )
        ly += 20
    parts.append('</svg>')
    return "\n".join(parts)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print("Fetching profile stats...", file=sys.stderr)
    stats = get_stats()
    print("Fetching language data...", file=sys.stderr)
    langs = get_languages()
    ov = overview_svg(stats)
    lg = languages_svg(langs)
    with open(os.path.join(OUT_DIR, "overview.svg"), "w") as f:
        f.write(ov)
    with open(os.path.join(OUT_DIR, "languages.svg"), "w") as f:
        f.write(lg)
    print("Wrote stats/overview.svg and stats/languages.svg", file=sys.stderr)
    print(f"stats={stats}", file=sys.stderr)
    print(f"top_langs={sorted(langs.items(), key=lambda kv: -kv[1])[:8]}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
