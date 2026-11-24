"""
Stamp artwork URLs in the profile and performance page with asset fingerprints.

    python assets/fingerprint.py

File names outlive their contents. A rebuild rewrites an image in place, and
anything that cached the old one by URL - a phone, GitHub's camo proxy - goes
on drawing it: once that was a stale repo button spliced onto a new card. So
each URL carries ?v=<first 8 hex of the file's sha1>, and new contents are a new
cache key. Normalizing SVG line endings keeps Windows and CI hashes consistent.

The daily workflows run this after updating the contribution graph or project
metadata, so the README always references the current artwork.
"""
import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = re.compile(r'(?P<attribute>(?:src|srcset)=")(?P<path>[\w./-]+[.](?:svg|webp|avif))(?:[?]v=[0-9a-f]+)?(?=")')


def digest(path: pathlib.Path) -> str:
    data = path.read_bytes()
    if path.suffix == '.svg':
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha1(data).hexdigest()[:8]


def main() -> int:
    documents = (ROOT / "README.md", ROOT / "assets/v5/performance.md")
    missing = set()
    updates = []

    for document in documents:
        if not document.exists():
            continue
        def stamp(match: re.Match) -> str:
            local_path = match['path']
            asset = document.parent / local_path
            if not asset.is_file():
                missing.add(local_path)
                return match[0]
            return f"{match['attribute']}{local_path}?v={digest(asset)}"

        current = document.read_text(encoding="utf-8")
        proposed, count = URL.subn(stamp, current)
        updates.append((document, current, proposed, count))

    if missing:
        print("missing: " + ", ".join(sorted(missing)), file=sys.stderr)
        return 1

    for document, current, proposed, count in updates:
        if proposed != current:
            document.write_text(proposed, encoding="utf-8", newline="\n")
        changed = sum(a != b for a, b in zip(current.splitlines(), proposed.splitlines()))
        print(f"  {document.name}: {count} URLs stamped, {changed} lines changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
