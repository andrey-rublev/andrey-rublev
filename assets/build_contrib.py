"""Render the GitHub contribution calendar and its accessible README summary.

    python assets/build_contrib.py                 # GitHub token or gh session
    python assets/build_contrib.py response.json   # recorded GraphQL response
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from html import escape

HERE = pathlib.Path(__file__).resolve().parent
LOGIN = os.environ.get("GH_LOGIN", "andrey-rublev")
QUERY = """query($login: String!) { user(login: $login) {
  contributionsCollection {
    contributionCalendar { totalContributions weeks { contributionDays { contributionCount date weekday } } }
    commitContributionsByRepository(maxRepositories: 100) {
      repository { primaryLanguage { name } } contributions { totalCount } }
    totalCommitContributions totalIssueContributions totalPullRequestContributions
    totalPullRequestReviewContributions totalRepositoryContributions }
  repositories(first: 100, ownerAffiliations: OWNER) { nodes { forkCount stargazerCount } } } }"""

TYPES = [
    ("Commits", "totalCommitContributions"),
    ("Issues", "totalIssueContributions"),
    ("Pull requests", "totalPullRequestContributions"),
    ("Reviews", "totalPullRequestReviewContributions"),
    ("Repositories", "totalRepositoryContributions"),
]

THEMES = {
    "dark": {
        "surface": "#18213f", "border": "#424b69", "text": "#f4f1e5",
        "muted": "#bdc9e4", "cells": ("#303957", "#435b93", "#5979c6", "#92b1f5", "#d6e3ff"),
    },
    "light": {
        "surface": "#f4f1e5", "border": "#d0d0c2", "text": "#18213f",
        "muted": "#495369", "cells": ("#dcdfd6", "#c2cde7", "#91a8d7", "#5b78ba", "#2b46a0"),
    },
}

SUMMARY_MARKERS = re.compile(r"<!-- contribution-summary:start -->.*?<!-- contribution-summary:end -->", re.S)
GRAPH_ALT = re.compile(r'(<img src="[^"]*/contrib-dark[.]svg(?:[?]v=[0-9a-f]+)?" alt=")[^"]*(")')


def fetch(login: str) -> dict:
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
            headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                     "User-Agent": "andrey-rublev-profile"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = json.load(r)
    else:
        # Locally, borrow the GitHub CLI's own sign-in.
        out = subprocess.run(["gh", "api", "graphql", "-f", f"login={login}", "-f", f"query={QUERY}"],
                             capture_output=True, text=True, check=True)
        body = json.loads(out.stdout)
    if body.get("errors"):
        raise RuntimeError(body["errors"][0]["message"])
    return body


def summarise(body: dict) -> dict:
    user = body["data"]["user"]
    cc = user["contributionsCollection"]
    weeks = [[(d["weekday"], d["contributionCount"], d["date"]) for d in w["contributionDays"]]
             for w in cc["contributionCalendar"]["weeks"]]
    langs = {}
    for repo in cc["commitContributionsByRepository"]:
        lang = repo["repository"]["primaryLanguage"]
        if lang:
            langs[lang["name"]] = langs.get(lang["name"], 0) + repo["contributions"]["totalCount"]
    days = [d for w in weeks for d in w]
    return {
        "weeks": weeks,
        "total": cc["contributionCalendar"]["totalContributions"],
        "types": [(label, cc[key]) for label, key in TYPES],
        "langs": sorted(langs.items(), key=lambda kv: -kv[1]),
        "stars": sum(n["stargazerCount"] for n in user["repositories"]["nodes"]),
        "forks": sum(n["forkCount"] for n in user["repositories"]["nodes"]),
        "first": days[0][2], "last": days[-1][2],
    }


def level(count: int, thresholds: list[int]) -> int:
    if not count:
        return 0
    return 1 + sum(count > threshold for threshold in thresholds)


def display_date(value: str) -> str:
    day = date.fromisoformat(value)
    return f"{day:%b} {day.day}, {day.year}"


def css_variables(theme: dict) -> str:
    properties = ";".join(f"--{name}:{theme[name]}" for name in ("surface", "border", "text", "muted"))
    colors = ";".join(f"--cell-{index}:{color}" for index, color in enumerate(theme["cells"]))
    return f":root{{{properties};{colors}}}"


def chart(data: dict, compact: bool, theme: dict) -> str:
    width, pad = (400, 22) if compact else (846, 29)
    styles = css_variables(theme)
    if compact:
        # GitHub rewrites theme source queries when a visitor picks a site
        # theme. Keep the breakpoint here and resolve the colors in the SVG.
        styles += f'@media (prefers-color-scheme: light){{{css_variables(THEMES["light"])}}}'
    weeks = data["weeks"]
    split = (len(weeks) + 1) // 2
    sections = [weeks[:split], weeks[split:]] if compact else [weeks]
    gap = 3 if compact else 4
    cell = (width - 2 * pad + gap) / len(sections[0]) - gap
    step = cell + gap
    text = "var(--text)"
    muted = "var(--muted)"
    fills = [f"var(--cell-{index})" for index in range(len(theme["cells"]))]
    counts = sorted(count for week in weeks for _, count, _ in week if count)
    cutoffs = [counts[(len(counts) - 1) * q // 100] for q in (40, 70, 90)] if counts else []
    top = 122
    body = [
        f'<text x="{pad}" y="63" fill="{text}" font-size="46" font-weight="750" letter-spacing="-2">{data["total"]:,}</text>',
        f'<text x="{pad}" y="88" fill="{muted}" font-size="16">contributions in the last year</text>',
    ]

    for section in sections:
        last_month = ""
        last_label_x = -999
        for column, week in enumerate(section):
            x = pad + column * step
            month = week[0][2][:7]
            if month != last_month and x - last_label_x >= 34 and x < width - pad - 18:
                month_name = date.fromisoformat(week[0][2]).strftime("%b")
                body.append(f'<text x="{x:.2f}" y="{top - 8:.2f}" fill="{muted}" font-size="13">{month_name}</text>')
                last_label_x = x
                last_month = month
            for weekday, count, day in week:
                y = top + weekday * step
                fill = fills[level(count, cutoffs)]
                body.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{cell:.2f}" height="{cell:.2f}" rx="1.9" fill="{fill}"><title>{day}: {count}</title></rect>')
        top += step * 7 + 30

    legend_x = width - pad - 160
    legend_y = top - 10
    legend_unit = 17
    body.append(f'<text x="{legend_x}" y="{legend_y + 11:.2f}" fill="{muted}" font-size="13">Less</text>')
    for index, fill in enumerate(fills):
        x = legend_x + 35 + index * legend_unit
        body.append(f'<rect x="{x}" y="{legend_y:.2f}" width="13" height="13" rx="2" fill="{fill}"/>')
    body.append(f'<text x="{width - pad}" y="{legend_y + 11:.2f}" fill="{muted}" text-anchor="end" font-size="13">More</text>')

    height = round(legend_y + 13 + pad)
    label = f'{data["total"]:,} contributions between {data["first"]} and {data["last"]}.'
    elements = "\n".join(body)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="{label}" font-family="system-ui, sans-serif">\n'
        f'<title>{label}</title>\n<style>{styles}</style>\n'
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="5" '
        f'fill="var(--surface)" stroke="var(--border)"/>\n{elements}\n</svg>\n'
    )


def update_summary(data: dict) -> str:
    first, last = display_date(data["first"]), display_date(data["last"])
    repo_total = f'{data["stars"]:,}&nbsp;stars · {data["forks"]:,}&nbsp;forks'
    activity = " · ".join(f"{count:,} {escape(label.lower())}" for label, count in data["types"])
    languages = " · ".join(f"{escape(language)} {count:,}" for language, count in data["langs"])
    summary = (
        '<!-- contribution-summary:start -->\n'
        f'<p>{first} – {last} &nbsp;·&nbsp; {repo_total}</p>\n\n'
        '<details>\n<summary>Contribution types and commit languages</summary>\n'
        f'<p><strong>Activity</strong><br />{activity}</p>\n'
        f'<p><strong>Commits by language</strong><br />{languages or "No language data"}</p>\n'
        '</details>\n'
        '<!-- contribution-summary:end -->'
    )
    readme = (HERE.parent / "README.md").read_text(encoding="utf-8")
    readme, count = SUMMARY_MARKERS.subn(lambda _: summary, readme)
    if count != 1:
        raise RuntimeError("README must contain one contribution summary marker block")
    alt = escape(f'{data["total"]:,} GitHub contributions from {first} to {last}.')
    readme, count = GRAPH_ALT.subn(lambda match: f"{match[1]}{alt}{match[2]}", readme)
    if count != 1:
        raise RuntimeError("README must contain one contribution calendar image")
    return readme


def main() -> int:
    response = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")) if len(sys.argv) > 1 else fetch(LOGIN)
    data = summarise(response)
    readme = update_summary(data)
    graphs = {
        "contrib-dark.svg": chart(data, False, THEMES["dark"]),
        "contrib-light.svg": chart(data, False, THEMES["light"]),
        "contrib-m.svg": chart(data, True, THEMES["dark"]),
    }
    for svg in graphs.values():
        ET.fromstring(svg)
    for filename, svg in graphs.items():
        (HERE / filename).write_text(svg, encoding="utf-8", newline="\n")
        print(f"{filename} ({len(svg) / 1024:.1f} KB)")
    (HERE.parent / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
