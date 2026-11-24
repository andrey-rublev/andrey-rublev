"""Refresh the README project list and repository metadata from GitHub.

Run with python assets/build_project_cards.py. Project descriptions, technology
labels, screenshots, and destinations are maintained here.
"""
import http.client
import json
import os
import pathlib
import re
import sys
import urllib.request
from html import escape

HERE = pathlib.Path(__file__).resolve().parent
README = HERE.parent / "README.md"
ASSET_BASE = "assets/v2/"
MARKERS = re.compile(r"<!-- projects:start -->.*?<!-- projects:end -->", re.S)

PROJECT_GROUPS = {
    "Applied machine learning": [
        {
            "name": "GeoGuessr AI",
            "repo": "andrey-rublev/geoguessr-AI",
            "blurb": "Self-trained geolocation model that plays OpenGuessr from screen pixels and drops its own pins.",
            "stack": ["PyTorch", "CLIP"],
            "evaluation": {
                "result": "Right country on <strong>82 of 100 guesses</strong> in one run, with a mean error of <strong>302 km</strong>.",
                "image": "geoguessr.svg",
                "alt": "OpenGuessr results map with guesses and actual locations plotted across the world.",
            },
        },
        {
            "name": "SAP-AI",
            "repo": "andrey-rublev/SAP-AI",
            "blurb": "A Super Auto Pets desktop agent with an offline reinforcement learning lab.",
            "stack": ["Python", "OCR", "Gymnasium"],
        },
        {
            "name": "Cadence",
            "repo": "andrey-rublev/cadence",
            "blurb": "A sign-in prototype that learns from typing and clicks and asks for a follow-up check when unsure.",
            "stack": ["scikit-learn", "FastAPI"],
        },
    ],
    "Web applications": [
        {
            "name": "Vigil",
            "repo": "seno3/vigil",
            "blurb": "Maps community safety reports and escalates incidents when nearby reports corroborate them.",
            "stack": ["Next.js", "Mapbox", "MongoDB", "Gemini"],
        },
        {
            "name": "Raize",
            "repo": "JuliusZhou124/raize",
            "site": "https://raize-psi.vercel.app",
            "source_label": "Raize source",
            "blurb": "Reconstruction planning tool that maps UNOSAT building damage in navigable 3D.",
            "stack": ["Three.js", "Gemini", "Next.js"],
        },
        {
            "name": "nikhilkolli.com",
            "repo": "andrey-rublev/NK-Portfolio-Poker",
            "site": "https://nikhilkolli.com",
            "source_label": "Portfolio source",
            "blurb": "My portfolio, dealt as a poker table.",
            "stack": ["TypeScript", "React"],
        },
    ],
}


def live(repo: str) -> dict:
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "andrey-rublev-readme"},
    )
    if token := os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", f"Bearer {token}")

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.load(response)
    except (OSError, http.client.HTTPException, ValueError) as error:
        print(f"{repo}: live data unavailable ({error})", file=sys.stderr)
        return {}


def project_html(project: dict, data: dict) -> str:
    name = escape(project["name"])
    repository = f'https://github.com/{project["repo"]}'
    heading_url = project.get("site") or repository
    heading_action = "live site" if project.get("site") else "repository"
    title = f'<strong><a href="{heading_url}" title="{name} {heading_action}">{name}</a></strong>'
    technologies = project["stack"].copy()
    if (language := data.get("language")) and language not in project["stack"]:
        technologies.append(language)
    metadata = [f'<code>{escape(" · ".join(technologies))}</code>']
    if stars := data.get("stargazers_count"):
        metadata.append(f'{stars:,}&nbsp;{"star" if stars == 1 else "stars"}')
    if forks := data.get("forks_count"):
        metadata.append(f'{forks:,}&nbsp;{"fork" if forks == 1 else "forks"}')
    if project.get("site"):
        metadata.append(f'<strong><a href="{repository}">{escape(project["source_label"])}</a></strong>')

    blurb = escape(project["blurb"])
    info = " &middot; ".join(metadata)

    lines = [f'<li>{title} &middot; {blurb}<br />']
    if evaluation := project.get("evaluation"):
        lines.append(f'{evaluation["result"]}<br />')
    lines.append(info)
    if evaluation:
        image = f'{ASSET_BASE}{evaluation["image"]}'
        lines += [
            '<details>',
            '<summary>GeoGuessr AI evaluation map</summary>',
            f'<p><img src="{image}" alt="{escape(evaluation["alt"])}" width="480" /></p>',
            '</details>',
        ]
    lines.append("</li>")
    return "\n".join(lines)


COVER_KEYS = {
    "GeoGuessr AI": "geo", "SAP-AI": "sap", "Cadence": "cadence",
    "Vigil": "vigil", "Raize": "raize", "nikhilkolli.com": "portfolio",
}
COVER_BASE = ASSET_BASE.replace("/v2/", "/v5/")
SMALL = "(max-width: 495.98px), (min-width: 768px) and (max-width: 785.98px)"


def cover(project: dict, featured=False) -> str:
    key = COVER_KEYS[project["name"]]
    name = escape(project["name"], quote=True)
    url = project.get("site") or f'https://github.com/{project["repo"]}'
    action = "Open site" if project.get("site") else "Open repository"
    alt = f'{name}. {escape(project["blurb"], quote=True)} {action}.'
    wide = "feature" if featured else "regular"
    return (
        f'<a href="{url}" title="{action} — {name}"><picture>'
        f'<source media="{SMALL}" width="846" srcset="{COVER_BASE}{key}-narrow.svg" />'
        f'<source media="(max-width: 1278.98px)" width="846" srcset="{COVER_BASE}{key}-medium.svg" />'
        f'<img src="{COVER_BASE}{key}-{wide}.svg" width="{846 if featured else 420}" alt="{alt}" />'
        '</picture></a>'
    )


def main() -> int:
    readme = README.read_text(encoding="utf-8")
    groups = []
    for heading, projects in PROJECT_GROUPS.items():
        featured = next(p for p in projects if COVER_KEYS[p["name"]] in ("geo", "portfolio"))
        pair = [p for p in projects if p is not featured]
        band = "<p>" + cover(featured, featured=True) + "</p>"
        companions = "<p>" + " ".join(cover(p) for p in pair) + "</p>"
        images = [band, companions] if COVER_KEYS[featured["name"]] == "geo" else [companions, band]
        items = "\n".join(project_html(project, live(project["repo"])) for project in projects)
        notes = f'<details>\n<summary>Source links and project notes</summary>\n<ul>\n{items}\n</ul>\n</details>'
        groups.append("\n\n".join([f"## {heading}", *images, notes]))
    listing = "\n\n".join(groups)
    block = f"<!-- projects:start -->\n\n{listing}\n\n<!-- projects:end -->"
    result, count = MARKERS.subn(lambda _: block, readme)
    if count != 1:
        raise RuntimeError("README must contain one project marker block")
    README.write_text(result, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
